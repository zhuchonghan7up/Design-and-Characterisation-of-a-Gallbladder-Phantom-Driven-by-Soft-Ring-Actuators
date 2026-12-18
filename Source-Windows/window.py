"""Lessons 3–4: native widgets and layout. UI text, parameter fields and button connections live here.
The window does no serial I/O and no GLB maths; those belong to Controller and Assembly.
"""
import time
from dataclasses import replace
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QPalette, QDesktopServices
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QSpinBox,
    QScrollArea, QInputDialog, QPlainTextEdit, QFrame, QDoubleSpinBox)
from protocol import DEFAULTS, MAX_TARGET_PWM, validate, run_command
from serial_backend import available_ports
from controller import Controller, PROGRESSIVE_UPDATE
from motion import pressure_text, pressure_value, pwm_for_pressure, PRESSURE_MAX, MotionTrace, CALIBRATED_CHANNELS
from model_data import Assembly
from viewer import ModelView
from chart import Timeline
from storage import SettingsStore
from theme import COLORS, CHART_COLORS, ACCENT, MUTED, text_color, font
from sensor_windows import SensorHub, SensorWindow, SensorSettingsDialog, cycle_text, TARE_TIP
# Translating widget subclasses (same names as the Qt widgets they replace); switching language only updates the displayed text.
from i18n import (QLabel, QPushButton, QCheckBox, QComboBox, QMainWindow, QDialog, QAction, language, tr)

ROOT = Path(__file__).resolve().parent
NAMES = {'P':'Peristaltic','S':'Tonic','G':'Progressive','N':'Individual','I':'Stopped'}
FIELDS = {
 'P':['Target PWM','Run duration / ms','Cycle duration / ms','Tube 1 Start / ms',
      'Tube 2 Start / ms','Tube 3 Start / ms','Tube 4 Start / ms'],
 'S':['Starting target PWM','Maximum target PWM','PWM increment','Step duration / ms','Off interval / ms'],
 'G':['Starting target PWM','Maximum target PWM','PWM increment','Channel interval / ms','Peak hold / ms','Exh recovery / ms']}
PRESSURE_TIP = 'Enter a pressure to set the nearest PWM from the shared calibration table. Target PWM is limited to 120 (about 71 kPa). Estimate only, not live pressure.'
PRESSURE_OFF_TIP = 'Pressure entry needs voltage correction; the calibration table does not apply to direct PWM.'
DESCRIPTIONS = {
 'P':'Channels follow their own start offsets and may overlap across cycles. Default: Tube 1 and Tube 4 start together. Run ≤ Cycle; each Start < Cycle.',
 'S':'All channels ramp together from the starting PWM to the maximum and back, repeating until stopped. Off interval 0 keeps output continuous. Set the starting PWM equal to the maximum for a fixed level.',
 'G':'Tube 1 → 2 → 3 → 4 reach each PWM level in order. At maximum: hold, switch off, recover, then repeat.',
 'N':'Checked tubes repeat independently. On = inflation; Exh = PWM 0. Exh 0 = continuous on. Hardware requires PUMP_UI_3.'}


def label(text,size=12,color=None,bold=False):
    widget = QLabel(text)
    widget.setFont(font(size,bold))
    if color:
        text_color(widget,color)
    return widget


def button(text, callback):
    widget = QPushButton(text)
    widget.setMinimumHeight(30)
    widget.clicked.connect(callback)
    return widget


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear_layout(item.layout())


class MainWindow(QMainWindow):
    def __init__(self, *, store=None, controller=None, load_3d=True):
        super().__init__()
        self.setWindowTitle('Phantom Gallbladder Control v1.0')
        self.resize(1440,1000)
        # On Windows, taskbar and display scaling can leave <720 logical pixels.
        # The original scroll area keeps every control accessible at smaller sizes.
        self.setMinimumSize(780,520)
        self.store = store or SettingsStore()
        language.set(self.store.language())
        self.selected, self.settings, self.locked = self.store.load()
        self.mask = 15
        self.hold_max = self.store.tonic_hold()
        self.hold_cycle = self.store.peristaltic_hold()
        self.trace = MotionTrace()
        self.current = None
        self.controller = controller or Controller(self)
        self.sensor_hub=SensorHub(self)
        self.saved_sensor_settings=self.store.sensor_settings()
        self.sensor_hub.settings=replace(self.saved_sensor_settings)
        self.calibration_confirmed=False
        self.pending_sensor_settings=None
        self.sensor_windows={}
        self._last_mesh_frame = None
        self.assembly = Assembly(ROOT/'assets/GallbladderDT.glb') if load_3d else None
        self.viewer = ModelView(self.assembly) if load_3d else None
        self.logs = QPlainTextEdit()
        self.logs.setReadOnly(True)
        self.logs.document().setMaximumBlockCount(200)
        self.build_ui()
        self.build_menu()
        if self.viewer:
            self.viewer.labels = self.store.labels()
            self.viewer.labels_changed.connect(self.store.save_labels)
            self.viewer.selected_part.connect(self.part_label.setText)
        self.controller.changed.connect(self.sync_buttons)
        self.controller.state.connect(self.accept_state)
        self.controller.error.connect(self.error_label.setText)
        self.controller.log.connect(self.log)
        self.controller.acknowledged.connect(self.acknowledged)
        self.controller.sensor.connect(self.sensor_hub.accept)
        self.controller.sensor_event.connect(self.sensor_event)
        self.controller.sensor_config.connect(self.accept_sensor_config)
        self.sensor_hub.changed.connect(self.sync_sensor_controls)
        self.sensor_hub.error.connect(self.error_label.setText)
        self.render_fields()
        self.sync_buttons()
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.frame)
        self.timer.start()

    def build_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.setCentralWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        page = QVBoxLayout(content)
        page.setContentsMargins(30,24,30,20)
        page.setSpacing(18)
        header = QHBoxLayout()
        header.addWidget(label('Phantom Gallbladder Control',25,bold=True))
        header.addStretch()
        self.language_combo = QComboBox()
        self.language_combo.addItem('English', 'en')
        self.language_combo.addItem('简体中文', 'zh')
        self.language_combo.setCurrentIndex(1 if language.code == 'zh' else 0)
        self.language_combo.currentIndexChanged.connect(self.change_language)
        header.addWidget(self.language_combo)
        self.connection_label = label('Disconnected',10,MUTED)
        header.addWidget(self.connection_label)
        self.connect_button = button('Connect Mega',self.connect_port)
        self.disconnect_button = button('Disconnect',self.controller.disconnect)
        header.addWidget(self.connect_button)
        header.addWidget(self.disconnect_button)
        page.addLayout(header)
        columns = QHBoxLayout()
        columns.setSpacing(36)
        left,right = QVBoxLayout(),QVBoxLayout()
        columns.addLayout(left,10)
        columns.addLayout(right,11)
        page.addLayout(columns)
        controls = QHBoxLayout()
        for name in ('Default','Front','Side','Top'):
            controls.addWidget(button('Default view' if name=='Default' else name,
                                      lambda checked=False,n=name:self.viewer and self.viewer.set_view(n)))
        controls.addWidget(button('Reset labels',lambda:self.viewer and self.viewer.reset_labels()))
        left.addLayout(controls)
        if self.viewer:
            left.addWidget(self.viewer,1)
        else:
            placeholder = label('3D view is off. Controls and sensor recording remain available.',12,MUTED)
            placeholder.setAlignment(Qt.AlignCenter)
            placeholder.setWordWrap(True)
            for index in range(controls.count()):
                controls.itemAt(index).widget().setEnabled(False)
            placeholder.setMinimumHeight(350)
            left.addWidget(placeholder)
        self.part_label = label('Drag to rotate · Scroll to zoom' if self.viewer else '',10,MUTED)
        left.addWidget(self.part_label)
        actions = QHBoxLayout()
        self.start_button = button('Start / Apply',self.start_hardware)
        palette = self.start_button.palette()
        palette.setColor(QPalette.Button,QColor(ACCENT))
        palette.setColor(QPalette.ButtonText,QColor('white'))
        self.start_button.setPalette(palette)
        self.stop_button = button('Stop all',self.controller.stop)
        actions.addWidget(self.start_button)
        actions.addWidget(self.stop_button)
        left.addLayout(actions)
        left.addWidget(label('▰  Motion protocol',14,bold=True))
        modes = QHBoxLayout()
        self.mode_buttons = {}
        for mode,subtitle in zip('PSGN',['Overlapping pulses','Synchronous ramp','Sequential inflation','Select tubes']):
            b = button(NAMES[mode]+'\n'+subtitle,lambda checked=False,m=mode:self.select_mode(m))
            b.setCheckable(True)
            b.setMinimumHeight(63)
            modes.addWidget(b)
            self.mode_buttons[mode] = b
        left.addLayout(modes)
        self.motion_label = label('Run status: Stopped',11)
        self.source_label = label('Connect Mega to receive live status',10,MUTED)
        left.addWidget(self.motion_label)
        left.addWidget(self.source_label)
        self.cycle_label = label('Cycles: no fresh data',10,MUTED)
        self.cycle_label.setWordWrap(True)
        left.addWidget(self.cycle_label)
        left.addStretch()
        right.addWidget(label('▰  Channel monitoring',14,bold=True))
        cards = QGridLayout()
        cards.setHorizontalSpacing(30)
        self.readouts = []
        for i in range(4):
            box = QVBoxLayout()
            box.addWidget(label(f'Tube {i+1}',25,COLORS[i]))
            pwm,pressure = label('PWM    —',16),label('Pressure    — kPa',13,MUTED)
            box.addWidget(pwm)
            box.addWidget(pressure)
            cards.addLayout(box,i//2,i%2)
            self.readouts.append((pwm,pressure))
        right.addLayout(cards)
        row = QHBoxLayout()
        row.addWidget(label('▰  Run parameters',14,bold=True))
        row.addStretch()
        self.lock_checkbox = QCheckBox('Lock parameters')
        self.lock_checkbox.setChecked(self.locked)
        self.lock_checkbox.toggled.connect(self.set_locked)
        row.addWidget(self.lock_checkbox)
        self.restore_button = button('Restore Default',self.restore)
        row.addWidget(self.restore_button)
        right.addLayout(row)
        self.parameter_title = label('',11,MUTED)
        right.addWidget(self.parameter_title)
        self.fields_layout = QGridLayout()
        self.fields_layout.setHorizontalSpacing(15)
        right.addLayout(self.fields_layout)
        self.description = label('',10,MUTED)
        self.description.setWordWrap(True)
        right.addWidget(self.description)
        self.hold_checkbox = QCheckBox('Hold at maximum PWM')
        self.hold_checkbox.setChecked(self.hold_max)
        self.hold_checkbox.setToolTip('Tonic: ramp up, then hold the maximum continuously until stopped. Applies on Start / Apply. Requires V1 firmware.')
        self.hold_checkbox.toggled.connect(self.set_hold_max)
        right.addWidget(self.hold_checkbox)
        self.progressive_hold_checkbox = QCheckBox('Hold at maximum PWM')
        self.individual_hold_checkbox = QCheckBox('Hold selected tubes at their target PWM')
        self.target_hold_boxes = {'G': self.progressive_hold_checkbox, 'N': self.individual_hold_checkbox}
        for mode, box in self.target_hold_boxes.items():
            box.setChecked(self.store.target_hold(mode))
            box.setToolTip('Applies on Start / Apply. Stop all or a protection stop ends the hold.')
            box.toggled.connect(lambda checked, m=mode: self.set_target_hold(m, checked))
            right.addWidget(box)
        self.hold_notice = label(PROGRESSIVE_UPDATE, 10, '#b05050')
        self.hold_notice.setWordWrap(True)
        right.addWidget(self.hold_notice)
        self.cycle_hold_checkbox = QCheckBox('After one cycle, hold all tubes')
        self.cycle_hold_checkbox.setChecked(self.hold_cycle)
        self.cycle_hold_checkbox.setToolTip('At Cycle time, all four tubes hold the target PWM until stopped. Applies on Start / Apply. Requires V1 firmware.')
        self.cycle_hold_checkbox.toggled.connect(self.set_hold_cycle)
        right.addWidget(self.cycle_hold_checkbox)
        self.ramp_panel = QWidget()
        ramp_layout = QGridLayout(self.ramp_panel)
        self.ramp_checkbox = QCheckBox('Ramped inflation')
        ramp_layout.addWidget(self.ramp_checkbox,0,0,1,3)
        self.ramp_spins = []
        for col,(text,value,low,high) in enumerate((('Initial PWM',40,0,MAX_TARGET_PWM),('PWM step',5,1,MAX_TARGET_PWM),('Step duration / ms',50,10,600000))):
            ramp_layout.addWidget(label(text,10,MUTED),1,col)
            spin = QSpinBox(); spin.setRange(low,high); spin.setValue(value)
            ramp_layout.addWidget(spin,2,col); self.ramp_spins.append(spin)
        self.ramp_checkbox.toggled.connect(lambda _: self.update_description())
        right.addWidget(self.ramp_panel)

        self.error_label = label('',11,'#b05050')
        self.error_label.setWordWrap(True)
        right.addWidget(self.error_label)
        hint = label('Edits apply when Start is pressed. Selecting a protocol does not change an active hardware run.',10,MUTED)
        hint.setWordWrap(True)
        right.addWidget(hint)
        right.addStretch()
        sensor_row=QHBoxLayout()
        sensor_row.addWidget(button('Weight / Volume && Pressure',self.show_sensor_window))
        self.tare_button=button('去皮 / Tare',self.tare_weight)
        self.tare_button.setToolTip(TARE_TIP)
        sensor_row.addWidget(self.tare_button)
        self.sensor_settings_button=button('传感器设置 / Calibration',self.show_sensor_settings)
        sensor_row.addWidget(self.sensor_settings_button)
        page.addLayout(sensor_row)
        self.sensor_summary=label('传感器：等待 PUMP_UI_4 · SCL=D22 · DAT=D24 · Pressure=A0',11,MUTED)
        self.sensor_summary.setWordWrap(True)
        page.addWidget(self.sensor_summary)
        auto_row=QHBoxLayout()
        self.auto_stop=QCheckBox('达到排液量停止 / Stop at target volume')
        self.auto_stop.toggled.connect(self.sync_buttons)
        auto_row.addWidget(self.auto_stop)
        self.target_volume=QDoubleSpinBox()
        self.target_volume.setDecimals(2)
        self.target_volume.setRange(.01,5000)
        self.target_volume.setSuffix(' mL')
        self.target_volume.setValue(self.saved_sensor_settings.target_ml)
        self.target_volume.valueChanged.connect(self.sync_buttons)
        auto_row.addWidget(self.target_volume)
        self.auto_status=label('先应用校准，再给空收集容器去皮。',10,MUTED)
        self.auto_status.setWordWrap(True)
        auto_row.addWidget(self.auto_status,1)
        page.addLayout(auto_row)
        chart_head = QHBoxLayout()
        chart_head.addWidget(label('▰  Inflation timeline',14,bold=True))
        chart_head.addStretch()
        self.elapsed_label = label('Ready',10,MUTED)
        chart_head.addWidget(self.elapsed_label)
        page.addLayout(chart_head)
        self.chart_source = label('Waiting for a run · Illustrative motion / %',10,MUTED)
        page.addWidget(self.chart_source)
        self.chart = Timeline(self.trace)
        page.addWidget(self.chart)
        legend = QHBoxLayout()
        for i,color in enumerate(CHART_COLORS):
            legend.addWidget(label(f'● Tube {i+1}',10,color))
        legend.addStretch()
        legend.addWidget(label('│ Current time',10,MUTED))
        page.addLayout(legend)
        page.addWidget(label('3D / channel pressure labels are PWM estimates. The combined sensor window displays measured GB outlet pressure.',10,MUTED))
        page.addWidget(label('PUMP_UI_4 sensors: 9600 baud · Outputs off on power-up · Firmware timeout: 5 s',10,MUTED))

    def build_menu(self):
        help_menu = self.menuBar().addMenu(tr('Help'))
        self.help_menu = help_menu
        for title,path in [('User guide','User_Guide.html'),('Learning guide','Learning_Guide.html'),('Release notes','Release_Notes.html')]:
            action = QAction(title,self)
            action.triggered.connect(lambda checked=False,p=path:QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT/p))))
            help_menu.addAction(action)
        action = QAction('Serial log',self)
        action.triggered.connect(self.show_log)
        help_menu.addAction(action)
        advanced = self.menuBar().addMenu(tr('Advanced'))
        self.advanced_menu = advanced
        correction = QAction('Voltage correction…',self)
        correction.triggered.connect(self.choose_correction)
        advanced.addAction(correction)

    def change_language(self):
        # Only display strings change: do not rebuild controls or resend commands.
        language.set(self.language_combo.currentData())
        self.store.save_language(language.code)
        self.help_menu.setTitle(tr('Help'))
        self.advanced_menu.setTitle(tr('Advanced'))
        for window in self.sensor_windows.values():
            window.chart.update()
        if self.viewer:
            self.viewer.update()

    def show_log(self):
        dialog = QDialog(self)
        dialog.setWindowTitle('Serial log')
        dialog.resize(750,400)
        layout = QVBoxLayout(dialog)
        view = QPlainTextEdit(self.logs.toPlainText())
        view.setReadOnly(True)
        layout.addWidget(view)
        dialog.exec()

    def log(self,text):
        self.logs.appendPlainText(time.strftime('%H:%M:%S')+'  '+text)

    def render_fields(self):
        clear_layout(self.fields_layout)
        self.inputs = {}
        self.pressure_inputs = {}
        self.tube_checks = []
        for mode, box in self.target_hold_boxes.items():
            box.setVisible(self.selected == mode)
            box.setEnabled(not self.locked)
        self.hold_checkbox.setVisible(self.selected == 'S')
        self.hold_checkbox.setEnabled(not self.locked)
        self.ramp_panel.setVisible(self.selected == 'P')
        self.ramp_panel.setEnabled(not self.locked)
        self.cycle_hold_checkbox.setVisible(self.selected == 'P')
        self.cycle_hold_checkbox.setEnabled(not self.locked)
        self.parameter_title.setText(NAMES[self.selected]+' parameters')
        self.update_description()
        self.restore_button.setEnabled(not self.locked)
        for mode,b in self.mode_buttons.items():
            b.setChecked(mode==self.selected)
        # Equal-width parameter columns; the PWM + pressure pair must not widen its column.
        for col in range(5):
            self.fields_layout.setColumnStretch(col,0)
        for col in (range(1,5) if self.selected=='N' else range(2)):
            self.fields_layout.setColumnStretch(col,1)
        if self.selected=='N':
            for c,text in enumerate(('Tube','Target PWM','≈ Pressure / kPa','On / ms','Exh / ms')):
                self.fields_layout.addWidget(label(text,10,MUTED),0,c)
            for i in range(4):
                check = QCheckBox(f'Tube {i+1}')
                check.setChecked(bool(self.settings['N'][0]&(1<<i)))
                check.setEnabled(not self.locked)
                check.toggled.connect(lambda on,c=i:self.set_tube(c,on))
                self.tube_checks.append(check)
                self.fields_layout.addWidget(check,i+1,0)
                for k in range(3):
                    index = 1+i*3+k
                    spin = self.make_spin(index,MAX_TARGET_PWM if k==0 else 600000)
                    spin.setEnabled(not self.locked and check.isChecked())
                    self.fields_layout.addWidget(spin,i+1,k+1 if k==0 else k+2)
                    if k==0:
                        self.fields_layout.addWidget(self.make_pressure(index),i+1,2)
        else:
            for i,text in enumerate(FIELDS[self.selected]):
                index = i+1 if self.selected=='S' else i
                box = QVBoxLayout()
                box.addWidget(label(text,10,MUTED))
                spin = self.make_spin(index,MAX_TARGET_PWM if 'PWM' in text else 600000)
                if 'PWM' in text and 'increment' not in text:
                    pair = QHBoxLayout()
                    pair.addWidget(spin,3)
                    pair.addWidget(self.make_pressure(index),2)
                    box.addLayout(pair)
                else:
                    box.addWidget(spin)
                self.fields_layout.addLayout(box,i//2,i%2)
        self.sync_hold_fields()
        self.sync_buttons()

    def update_description(self):
        text = DESCRIPTIONS[self.selected]
        if self.selected == 'S' and len(set(self.settings['S'][:3])) == 1:
            text = 'Fixed level: all channels hold the target PWM for the step duration, switch off for the off interval, and repeat until Stop or the target volume. Off interval 0 keeps the level on continuously.'
        if self.selected == 'S' and self.hold_max:
            text = 'All channels ramp to the maximum, then hold continuously. Off intervals apply only during the ramp. Stop or target-stop ends the hold.'
        if self.selected == 'P' and self.hold_cycle:
            text = 'Run one Cycle, then hold all four tubes at target PWM until Stop or a protection stop. No second cycle.'
        if self.selected == 'P' and self.ramp_checkbox.isChecked():
            text = 'Each tube ramps from Initial PWM. Ramp time must be shorter than On time. With cycle hold, all tubes continue ramping to target after Cycle.'
        if self.selected == 'G' and self.progressive_hold_checkbox.isChecked():
            text = 'Tubes 1 to 4 step up in sequence. Once all four reach maximum PWM, they hold without cycling.'
        if self.selected == 'N' and self.individual_hold_checkbox.isChecked():
            text = 'Each selected tube stays at its own target PWM. Unselected tubes stay off. On and exhaust times are ignored.'
        self.description.setText(text)

    def target_hold_enabled(self):
        if self.selected == 'S':
            return self.hold_max
        box = self.target_hold_boxes.get(self.selected)
        return box is not None and box.isChecked()

    def set_target_hold(self, mode, enabled):
        self.store.save_target_hold(mode, enabled)
        if self.selected == mode:
            self.sync_hold_fields()
            self.update_description()
            self.sync_buttons()

    def sync_hold_fields(self):
        if self.selected not in self.target_hold_boxes:
            return
        hold = self.target_hold_enabled()
        for index, spin in self.inputs.items():
            if self.selected == 'N':
                channel, offset = divmod(index - 1, 3)
                selected = self.tube_checks[channel].isChecked()
                timing = offset != 0
                if not timing:
                    self.pressure_inputs[index].setEnabled(selected and not self.locked and bool(self.mask))
            else:
                selected, timing = True, index in (4, 5)
            # An invalid duration must not block Start while its editor is disabled.
            if hold and timing and spin.value() < 10:
                zero_allowed = index == 4 if self.selected == 'G' else index % 3 == 0
                if spin.value() or not zero_allowed:
                    spin.setValue(10)
            spin.setEnabled(selected and not self.locked and not (hold and timing))

    def set_hold_cycle(self, enabled):
        self.hold_cycle = enabled
        self.store.save_peristaltic_hold(enabled)
        self.update_description()

    def set_hold_max(self, enabled):
        self.hold_max = enabled
        self.store.save_tonic_hold(enabled)
        self.update_description()

    def make_spin(self,index,maximum):
        spin = QSpinBox()
        spin.setRange(0,maximum)
        spin.setValue(self.settings[self.selected][index])
        if spin.value() != self.settings[self.selected][index]:
            self.set_value(index,spin.value())   # a saved value above the PWM limit is brought down to it
        spin.setMinimumHeight(30)
        spin.setEnabled(not self.locked)
        spin.valueChanged.connect(lambda value,j=index:self.set_value(j,value))
        self.inputs[index] = spin
        return spin

    def make_pressure(self,index):
        """Pressure box paired with a target-PWM box; both edit the same PWM setting."""
        box = QDoubleSpinBox()
        box.setDecimals(2)
        box.setRange(-1.0,pressure_value(MAX_TARGET_PWM))   # -1 shows '—'; top = pressure at the PWM limit
        box.setSpecialValueText('—')
        box.setSingleStep(0.5)
        box.setPrefix('≈ ')
        box.setSuffix(' kPa')
        box.setKeyboardTracking(False)       # convert after Enter / focus change, not per keystroke
        box.setMinimumHeight(30)
        box.setToolTip(tr(PRESSURE_TIP if self.mask else PRESSURE_OFF_TIP))
        box.setEnabled(self.inputs[index].isEnabled() and bool(self.mask))
        self.pressure_inputs[index] = box
        self.sync_pressure(index)
        self.inputs[index].valueChanged.connect(lambda _value,j=index:self.sync_pressure(j))
        box.valueChanged.connect(lambda kpa,j=index:self.set_pressure(j,kpa))
        return box

    def sync_pressure(self,index):
        """Show the table pressure of the current PWM without feeding back into the PWM."""
        box,spin = self.pressure_inputs.get(index),self.inputs.get(index)
        if box is None or spin is None:
            return
        value = pressure_value(spin.value())
        box.blockSignals(True)
        box.setValue(-1.0 if value is None else value)
        box.blockSignals(False)

    def set_pressure(self,index,kpa):
        """Pressure typed by the user → nearest PWM; the box then shows that PWM's pressure."""
        pwm = pwm_for_pressure(kpa) if kpa >= 0 else None
        if pwm is not None and index in self.inputs:
            self.inputs[index].setValue(pwm)
        self.sync_pressure(index)

    def set_value(self,index,value):
        self.settings[self.selected][index] = value
        if self.selected=='S' and index==1:
            self.settings['S'][0] = value
        if self.selected=='S' and index in (1,2):
            self.update_description()

    def set_tube(self,channel,on):
        v = self.settings['N']
        v[0] = v[0]|(1<<channel) if on else v[0]&~(1<<channel)
        self.sync_hold_fields()

    def commit_inputs(self):
        for box in getattr(self,'pressure_inputs',{}).values():
            box.interpretText()               # a typed pressure updates its PWM first
        for spin in self.inputs.values():
            spin.interpretText()

    def select_mode(self,mode):
        self.commit_inputs()
        self.selected = mode
        self.error_label.clear()
        self.render_fields()
        if self.locked:
            self.persist(True)

    def restore(self):
        if self.locked:
            return
        self.settings[self.selected] = list(DEFAULTS[self.selected])
        if self.selected in self.target_hold_boxes:
            self.target_hold_boxes[self.selected].setChecked(False)
        if self.selected == 'S':
            self.hold_checkbox.setChecked(False)
        if self.selected == 'P':
            self.cycle_hold_checkbox.setChecked(False)
            self.ramp_checkbox.setChecked(False)
        self.render_fields()
        self.error_label.clear()

    def persist(self,locked):
        try:
            self.store.save(self.selected,self.settings,locked)
            return True
        except (ValueError,OSError) as error:
            self.error_label.setText('Could not save parameters: '+str(error))
            return False

    def set_locked(self,on):
        self.commit_inputs()
        if self.persist(on):
            self.locked = on
            self.error_label.clear()
        self.lock_checkbox.blockSignals(True)
        self.lock_checkbox.setChecked(self.locked)
        self.lock_checkbox.blockSignals(False)
        self.render_fields()

    def choose_correction(self):
        choices = [tr(x) for x in ['Valve 1 curve · all four channels','Valve 1 curve · Tube 1 only','Off · direct target PWM']]
        text,ok = QInputDialog.getItem(self,tr('Voltage correction'),tr('Applied on next Start:'),choices,[15,1,0].index(self.mask),False)
        if ok:
            self.mask = [15,1,0][choices.index(text)]
            self.render_fields()

    def validated_values(self):
        self.commit_inputs()
        values = validate(self.selected,self.settings[self.selected],self.mask)
        run_command(self.selected,values,self.mask)  # Individual mode needs at least one tube selected.
        return values

    def connect_port(self):
        self.error_label.clear()
        try:
            ports = available_ports()
            if not ports:
                self.error_label.setText('No serial ports found. Connect the Mega with a USB data cable.')
                return
            choices = [p['device']+' — '+p['description'] for p in ports]
            text,ok = QInputDialog.getItem(self,tr('Connect Mega'),tr('Serial port:'),choices,0,False)
            if ok:
                self.controller.connect_port(ports[choices.index(text)]['device'],9600)
        except Exception as error:
            self.error_label.setText(str(error))

    def start_hardware(self):
        self.error_label.clear()
        try:
            target=None
            if self.auto_stop.isChecked():
                problem=self.auto_problem()
                if problem:raise ValueError(problem)
                target=round(self.target_volume.value()*self.sensor_hub.settings.density_g_ml*1000)
            self.saved_sensor_settings.target_ml=self.target_volume.value()
            self.store.save_sensor_settings(self.saved_sensor_settings)
            self.controller.run(self.selected,self.validated_values(),self.mask,target_mg=target,
                                hold_max=self.target_hold_enabled(),
                                hold_cycle=self.selected == 'P' and self.hold_cycle,
                                ramp=[s.value() for s in self.ramp_spins] if self.selected == 'P' and self.ramp_checkbox.isChecked() else None)
        except (ValueError,OSError) as error:
            self.error_label.setText(str(error))

    def acknowledged(self,command):
        if command=='RUN':
            self.trace.clear()
        elif command=='SENSORCFG' and self.pending_sensor_settings:
            self.sensor_hub.settings=replace(self.pending_sensor_settings)
            self.saved_sensor_settings=replace(self.pending_sensor_settings)
            self.pending_sensor_settings=None
            self.calibration_confirmed=True
            self.controller.latest_sensor=None
            self.controller.last_sensor=0.
            self.sensor_hub.accept(None)
            self.target_volume.setValue(self.saved_sensor_settings.target_ml)
            try:self.store.save_sensor_settings(self.saved_sensor_settings)
            except OSError as error:self.error_label.setText(str(error))
            self.log('Sensor calibration applied. Tare the empty container before automatic emptying.')
        self.sync_sensor_controls()

    def show_sensor_window(self):
        if 'combined' not in self.sensor_windows:
            self.sensor_windows['combined'] = SensorWindow(self)
        window = self.sensor_windows['combined']
        window.show();window.raise_();window.activateWindow()

    def show_sensor_settings(self):
        SensorSettingsDialog(self).exec()

    def apply_sensor_settings(self,settings):
        if self.controller.motion_running:raise ValueError('Stop the pump before calibration.')
        self.pending_sensor_settings=replace(settings)
        try:self.controller.sensor_command(settings.command())
        except ValueError:
            self.pending_sensor_settings=None
            raise

    def accept_sensor_config(self,settings):
        self.sensor_hub.settings=replace(self.sensor_hub.settings,**settings)
        self.sync_sensor_controls()

    def tare_problem(self):
        c=self.controller
        sample=self.sensor_hub.latest
        if not c.ready or c.version<4:return '连接 PUMP_UI_4 后可去皮 / Connect Mega first.'
        if c.closing:return '正在断开连接 / Disconnecting.'
        if c.motion_running:return '先按 Stop all 停止泵，再去皮 / Stop pump first.'
        if c.pending:return '等待指令确认 / Waiting for command acknowledgement.'
        if not self.sensor_hub.fresh:return '等待新的 HX711 数据 / Waiting for live weight data.'
        if c.tare_in_progress or sample['taring']:return '正在去皮，请保持空容器静止 / Taring…'
        if not sample['weight_valid']:return 'HX711 数据无效，请检查接线 / Check HX711 signal.'
        if sample['armed']:return '先按 Stop all 取消目标停机，再去皮 / Stop to disarm.'
        return ''

    def can_tare(self):
        # Tare establishes a raw-count offset; it does not require a gain calibration.
        return not self.tare_problem()

    def tare_weight(self):
        self.error_label.clear()
        try:
            problem=self.tare_problem()
            if problem:raise ValueError(problem)
            self.controller.sensor_command('TARE')
        except ValueError as error:self.error_label.setText(str(error))

    def auto_problem(self):
        c=self.controller
        s=self.sensor_hub.latest
        if not c.ready or c.version<4:return '需要连接 PUMP_UI_4 固件。'
        if not self.calibration_confirmed:return '先应用传感器校准 / Apply calibration first.'
        if not self.sensor_hub.fresh:return '没有新鲜传感器数据 / Sensor data stale.'
        if not s['weight_valid'] or not s['zero_valid'] or s['taring'] or c.tare_in_progress:return '先给空容器去皮 / Tare required.'
        if not s['pressure_valid']:return '出液压力信号无效或超量程 / Check pressure signal.'
        target=self.target_volume.value()*self.sensor_hub.settings.density_g_ml
        if not .01<=target<=5000:return '目标质量需在 0.01–5000 g，且总负载不得超过秤的量程。'
        if s['mass_g']>=target:return '当前净质量已达到目标；先停止并检查容器、去皮与目标。'
        return ''

    def sensor_event(self,event):
        if event == 'TARE_DONE':
            self.sensor_hub.reset_after_tare()
        messages={'TARE_DONE':'去皮完成 / Tare complete','TARE_FAILED':'去皮失败，请检查称重接线与信号 / Tare failed',
            'TARGET_REACHED':'达到目标，四路 PWM 已停止 / Target reached — outputs off',
            'WEIGHT_FAULT':'称重信号失效，自动运行已停止 / Weight sensor fault',
            'PRESSURE_FAULT':'压力信号失效或超量程，自动运行已停止 / Pressure fault'}
        self.log(messages.get(event,event))
        self.auto_status.setText(messages.get(event,event))
        if event in ('TARE_FAILED','WEIGHT_FAULT','PRESSURE_FAULT'):self.error_label.setText(messages[event])

    def sync_sensor_controls(self):
        c=self.controller
        if not hasattr(self,'tare_button'):return
        missing_hold = (self.selected == 'G' and self.target_hold_enabled()
                        and c.ready and not c.progressive_hold_supported)
        self.hold_notice.setVisible(missing_hold)
        self.start_button.setEnabled(c.ready and not c.pending and not c.closing
                                     and not c.tare_in_progress and not missing_hold)
        if not c.connected:
            self.calibration_confirmed=False
            self.pending_sensor_settings=None
        self.tare_button.setEnabled(self.can_tare())
        self.tare_button.setToolTip(self.tare_problem() or TARE_TIP)
        editable=not c.motion_running and not c.pending and not c.closing and not c.tare_in_progress
        self.sensor_settings_button.setEnabled(editable)
        self.target_volume.setEnabled(editable)
        self.auto_stop.setEnabled(editable)
        s=self.sensor_hub.latest
        self.cycle_label.setText(cycle_text(s,self.sensor_hub.fresh))
        if self.sensor_hub.fresh:
            mass=f"{s['mass_g']:.2f} g / {s['mass_g']/self.sensor_hub.settings.density_g_ml:.2f} mL" if s['weight_valid'] and s['zero_valid'] else '未去皮/称重无效'
            pressure=f"{s['pressure_kpa']:.3f} kPa" if s['pressure_valid'] else '无效/超量程'
            state='正在去皮…保持空容器静止' if s['taring'] else '目标停机已锁定' if s['latched'] else '目标停机已启用' if s['armed'] else '手动运行 · 未启用目标停机' if c.motion_running else '去皮完成' if s['zero_valid'] else '未去皮'
            self.sensor_summary.setText(f'重量 {mass}  ·  GB 出液压力 {pressure}  ·  {state}')
        else:self.sensor_summary.setText('等待实测数据 / PUMP_UI_4 · HX711 SCL=D22 DAT=D24 · Pressure=A0')
        if self.sensor_hub.file:
            self.sensor_summary.setText(self.sensor_summary.text()+' · CSV 正在录制')
            self.sensor_summary.setToolTip(self.sensor_hub.path)
        if s and s['latched']:self.auto_status.setText('已停止：'+s['reason']+' · 重新运行需明确按 Start；建议先检查并去皮。')
        elif s and s['taring']:self.auto_status.setText('正在采集 20 个新样本去皮…')
        else:self.auto_status.setText(self.auto_problem() or f'密度 {self.sensor_hub.settings.density_g_ml:.4f} g/mL · Mega 本地判断目标停机')
        if self.auto_stop.isChecked() and (self.auto_problem() or c.motion_running):
            self.start_button.setEnabled(False)

    def selected_name(self):
        return NAMES[self.selected]

    def sync_buttons(self):
        c = self.controller
        busy = c.connected or c.opening or c.closing
        self.connect_button.setEnabled(not busy)
        self.disconnect_button.setEnabled(c.connected and not c.closing)
        self.stop_button.setEnabled(c.ready and not c.closing)
        self.connection_label.setText('Closing…' if c.closing else 'Mega connected' if c.ready else
            f'{c.baudrate} · Initializing…' if c.connected else 'Opening…' if c.opening else 'Disconnected')
        self.sync_sensor_controls()

    def accept_state(self,state):
        self.current = state
        now = time.monotonic()*1000
        targets = [None]*4 if state is None else state['targets']
        if state is None:
            self.trace.clear()
            self.motion_label.setText('Run status: Stopped')
            self.source_label.setText('Connect Mega to receive live status')
        else:
            self.trace.accept(state['mode'],state['elapsed'],targets,False,now)
            phase = {'P':['Peristaltic cycle','Peristaltic cycle','Holding all tubes after one cycle'],'G':['Channel step','Peak hold','Exh recovery','Holding maximum PWM'],
                     'N':['', '', 'Holding selected tubes at target PWM'],
                     'S':['Synchronous output','Off interval','Holding maximum PWM']}.get(state['mode'],[])
            step = phase[state['stage']] if state['stage'] < len(phase) else ''
            suffix = ' · ' + step if step else ''
            self.motion_label.setText('Run status: '+NAMES[state['mode']]+suffix)
            self.source_label.setText('Mega status'+f" · {state['elapsed']/1000:.1f} s")
        for i,(pwm,pressure) in enumerate(self.readouts):
            pwm.setText('PWM    '+('—' if targets[i] is None else str(targets[i])))
            pressure.setText('Est. pressure    '+pressure_text(targets[i], channel=i+1)+' kPa')
            pressure.setToolTip('Shared calibration table; target PWM limited to 120 (about 71 kPa). PWM-based estimate, not live pressure.')
            pwm.setToolTip('Target PWM' if state is None else f"Target PWM: {targets[i]} · Raw output PWM: {state['raw'][i]}")
        if self.viewer:
            self.viewer.targets = list(targets)
        self.sync_sensor_controls()

    def frame(self):
        now = time.monotonic()
        levels = self.trace.snapshot(now*1000)
        reference = 30  # Fixed illustrative deformation scale; not measured outlet pressure.
        if self.assembly:
            key = (self.trace.mode, tuple(levels), reference, tuple(self.viewer.targets))
            if key != self._last_mesh_frame:
                self.assembly.deform(self.trace.mode,levels,reference)
                self.viewer.update()
                self._last_mesh_frame = key
        self.chart.update()
        self.elapsed_label.setText('Ready' if self.trace.mode=='I' else f'{self.trace.elapsed/1000:.2f} s')
        source = 'Waiting for a run' if self.trace.mode=='I' else 'Waiting for Mega status · motion paused' if now*1000-self.trace.at>800 else 'Live Mega status'
        self.chart_source.setText(source+' · Illustrative motion / %')

    def closeEvent(self,event):
        self.timer.stop()
        if self.controller.shutdown():
            self.sensor_hub.stop_recording()
            for window in self.sensor_windows.values():window.close()
            event.accept()
        else:
            self.error_label.setText('Serial worker is still closing; retry closing the window.')
            self.timer.start()
            event.ignore()
