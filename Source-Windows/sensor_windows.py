"""Native Qt window in which weight, emptied volume and outlet pressure share one time axis and one CSV."""
from collections import deque
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
import csv
import time
from PySide6.QtCore import QObject, Signal, Qt, QPointF, QRectF, QTimer
from PySide6.QtGui import QPainter, QPainterPath, QPen, QColor
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel as PlainLabel,
    QFileDialog,QFormLayout,QDoubleSpinBox)
from i18n import QLabel, QPushButton, QCheckBox, QComboBox, QDialog, tr
from sensors import SensorSettings, CSV_FIELDS, csv_row
from PySide6.QtGui import QPalette
from theme import ACCENT

TARE_TIP = ('Tare resets weight, both charts and elapsed time. Pressure values are unchanged. '
            'Active CSV recording continues in a new file.')


def cycle_text(sample, fresh=True):
    if not fresh or sample is None:
        return tr('Cycles: no fresh data')
    if 'run_id' not in sample:
        return tr('Cycle counter requires V1 firmware')
    count=sample['completed_cycles']
    count='—' if count=='' else str(count)
    return (tr('Completed cycles')+f": {count}  ·  "+tr('Run')+
            f" {sample['run_id']} / {sample['run_mode']}  ·  {sample['run_elapsed_s']:.1f} s  ·  "+tr(sample['cycle_phase']))


class SensorHub(QObject):
    changed=Signal()
    error=Signal(str)

    def __init__(self,parent=None):
        super().__init__(parent)
        self.settings=SensorSettings()
        self.latest=None
        self.latest_at=0.
        self.started=time.monotonic()
        self.records=deque(maxlen=36000) # ~2 hours at the 5 Hz telemetry rate.
        self.file=None
        self.writer=None
        self.path=''
        self.recording_base=None
        self.recording_segment=0

    def reset_after_tare(self):
        """Begin a new acquisition only after the Mega confirms TARE_DONE."""
        self.records.clear()
        self.latest=None
        self.latest_at=0.
        self.started=None  # The first post-tare sample defines t = 0 for both charts and CSV.
        if not self.file:
            self.changed.emit()
            return

        # Keep previous files intact, even after another session used the same base name.
        base=self.recording_base
        self.stop_recording()
        while True:
            self.recording_segment+=1
            name=f'{base.stem}_tare_{self.recording_segment:03d}{base.suffix or ".csv"}'
            try:
                self._open_recording(base.with_name(name), 'x')
                return
            except FileExistsError:
                continue
            except OSError as error:
                self.error.emit('CSV recording stopped: '+str(error))
                return

    def accept(self,sample):
        if sample is None:
            self.latest=None
            self.latest_at=0.
            self.changed.emit()
            return
        sample=dict(sample)
        sample['utc']=datetime.now(timezone.utc).isoformat()
        self.latest=sample
        self.latest_at=time.monotonic()
        if sample['taring']:
            # Show live tare progress without mixing calibration samples into either run.
            self.changed.emit()
            return
        if self.started is None:
            self.started=self.latest_at
        elapsed=self.latest_at-self.started
        snapshot=replace(self.settings)
        self.records.append((elapsed,dict(sample),snapshot))
        if self.writer:
            try:
                self.writer.writerow(csv_row(sample,elapsed,snapshot))
                self.file.flush()
            except OSError as error:
                self.stop_recording()
                self.error.emit('CSV recording stopped: '+str(error))
        self.changed.emit()

    @property
    def fresh(self):
        return self.latest is not None and time.monotonic()-self.latest_at<=1

    def start_recording(self,path):
        self.stop_recording()
        self.recording_base=Path(path)
        self.recording_segment=0
        self._open_recording(path, 'w')

    def _open_recording(self, path, mode):
        stream = open(path, mode, newline='', encoding='utf-8-sig')
        try:
            writer = csv.writer(stream)
            writer.writerow(CSV_FIELDS)
            stream.flush()
        except OSError:
            stream.close()
            raise
        self.file = stream
        self.writer = writer
        self.path=str(path)
        self.changed.emit()

    def stop_recording(self):
        stream=self.file
        self.file=self.writer=None
        if stream:
            try:stream.close()
            except OSError as error:self.error.emit('CSV close error: '+str(error))
        self.changed.emit()

    def export(self,path):
        with open(path,'w',newline='',encoding='utf-8-sig') as stream:
            writer=csv.writer(stream)
            writer.writerow(CSV_FIELDS)
            for elapsed,sample,settings in self.records:
                writer.writerow(csv_row(sample,elapsed,settings))


class SensorChart(QWidget):
    """Two panels share one record snapshot and one horizontal time transform."""
    def __init__(self, hub, kind='volume', parent=None):
        super().__init__(parent)
        self.hub = hub
        self.kind = kind
        self.span = 60
        self.setMinimumSize(500, 360)

    def value(self, sample, settings, kind=None):
        kind = self.kind if kind is None else kind
        if kind == 'pressure':
            return sample['pressure_kpa'] if sample['pressure_valid'] else None
        if not sample['weight_valid'] or not sample['zero_valid']:
            return None
        return sample['mass_g'] / (settings.density_g_ml if kind == 'volume' else 1)

    def time_bounds(self, records):
        end = max(self.span or 1, records[-1][0] if records else 0)
        start = max(0, end-self.span) if self.span else 0
        return start, end

    def panel_rects(self):
        left, right = 76, self.width()-24
        top, bottom, gap = 30, self.height()-46, 42
        height = (bottom-top-gap)/2
        return (QRectF(left, top, right-left, height),
                QRectF(left, top+height+gap, right-left, height))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor('#fafafb'))
        records = list(self.hub.records)
        start, end = self.time_bounds(records)
        visible = [record for record in records if start <= record[0] <= end]
        upper, lower = self.panel_rects()
        self.draw_panel(painter, upper, self.kind, visible, start, end)
        self.draw_panel(painter, lower, 'pressure', visible, start, end)
        painter.setPen(QColor('#657284'))
        for index in range(6):
            x = lower.left()+index/5*lower.width()
            painter.drawText(QRectF(x-34, lower.bottom()+5, 68, 20), Qt.AlignCenter,
                             f'{start+index/5*(end-start):.1f}')
        painter.drawText(QRectF(lower.left(), self.height()-21, lower.width(), 20),
                         Qt.AlignCenter, tr('Elapsed time / s'))
        painter.end()

    def draw_panel(self, painter, rect, kind, records, start, end):
        points = [(t, self.value(sample, settings, kind)) for t, sample, settings in records]
        values = [value for _, value in points if value is not None]
        low, high = (min([0, *values]), max([0, *values])) if values else (0, 1)
        margin = max((high-low)*.12, .02 if kind == 'pressure' else .2)
        low, high = low-margin, high+margin
        titles = {'volume': 'Discharged volume / mL', 'weight': 'Net weight / g',
                  'pressure': 'GB outlet liquid pressure / kPa'}
        color = QColor('#467baf' if kind == 'pressure' else '#278474')
        painter.setPen(color)
        painter.drawText(QPointF(rect.left(), rect.top()-10), tr(titles[kind]))
        for index in range(6):
            y = rect.bottom()-index/5*rect.height()
            x = rect.left()+index/5*rect.width()
            painter.setPen(QPen(QColor('#dde2e9'), 1))
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            painter.setPen(QColor('#657284'))
            painter.drawText(QRectF(0, y-10, rect.left()-8, 20),
                             Qt.AlignRight | Qt.AlignVCenter, f'{low+index/5*(high-low):.2f}')
        path = QPainterPath()
        active = False
        previous = None
        for t, value in points:
            if value is None:
                active = False
                previous = t
                continue
            point = QPointF(rect.left()+(t-start)/max(end-start, .001)*rect.width(),
                            rect.bottom()-(value-low)/(high-low)*rect.height())
            if active and previous is not None and t-previous <= 1:
                path.lineTo(point)
            else:
                path.moveTo(point)
            active = True
            previous = t
        painter.save()
        painter.setClipRect(rect)
        painter.setPen(QPen(color, 2))
        painter.drawPath(path)
        painter.restore()
        if not values:
            painter.setPen(QColor('#7b8591'))
            message = 'No valid pressure samples' if kind == 'pressure' else 'No valid weight samples — check tare'
            if not records:
                message = 'Waiting for live Mega sensor data'
            painter.drawText(rect, Qt.AlignCenter, tr(message))


class SensorWindow(QDialog):
    def __init__(self, owner):
        super().__init__(owner, Qt.Window)
        self.owner = owner
        self.hub = owner.sensor_hub
        self.setWindowTitle('Weight / Volume & Pressure')
        self.resize(980, 800)
        layout = QVBoxLayout(self)
        # Start / Stop here as well, so a run can be controlled without returning to the main window.
        run_row = QHBoxLayout()
        self.start = QPushButton('Start / Apply')
        self.start.setMinimumHeight(30)
        palette = self.start.palette()
        palette.setColor(QPalette.Button, QColor(ACCENT))
        palette.setColor(QPalette.ButtonText, QColor('white'))
        self.start.setPalette(palette)
        self.start.setToolTip('Starts the protocol selected in the main window with its current parameters (same as Start / Apply there).')
        self.start.clicked.connect(owner.start_hardware)
        self.stop = QPushButton('Stop all')
        self.stop.setMinimumHeight(30)
        self.stop.clicked.connect(owner.controller.stop)
        run_row.addWidget(self.start)
        run_row.addWidget(self.stop)
        self.run_status = QLabel('')
        self.run_status.setWordWrap(True)
        run_row.addWidget(self.run_status, 1)
        layout.addLayout(run_row)
        readouts = QHBoxLayout()
        for title, current_name, status_name in (
                ('Weight & Volume', 'current', 'status'),
                ('GB outlet liquid pressure', 'pressure_current', 'pressure_status')):
            column = QVBoxLayout()
            column.addWidget(QLabel(title))
            current = QLabel('—')
            current.setStyleSheet('font-size:22px;font-weight:600;padding:4px')
            current.setWordWrap(True)
            status = QLabel('Waiting for sensors')
            status.setWordWrap(True)
            column.addWidget(current)
            column.addWidget(status)
            readouts.addLayout(column, 1)
            setattr(self, current_name, current)
            setattr(self, status_name, status)
        layout.addLayout(readouts)
        self.cycle_label=QLabel('Cycles: no fresh data')
        self.cycle_label.setWordWrap(True)
        layout.addWidget(self.cycle_label)
        self.chart = SensorChart(self.hub)
        layout.addWidget(self.chart, 1)
        row = QHBoxLayout()
        self.quantity = QComboBox()
        self.quantity.addItem('Discharged volume / mL', 'volume')
        self.quantity.addItem('Net weight / g', 'weight')
        self.quantity.currentIndexChanged.connect(self.change_quantity)
        row.addWidget(self.quantity)
        self.span = QComboBox()
        for title, value in [('Last 30 s',30), ('Last 60 s',60), ('Last 5 min',300), ('All buffered',0)]:
            self.span.addItem(title, value)
        self.span.setCurrentIndex(1)
        self.span.currentIndexChanged.connect(lambda:self.set_span(self.span.currentData()))
        row.addWidget(self.span)
        export = QPushButton('Export CSV')
        export.clicked.connect(self.export_csv)
        row.addWidget(export)
        self.record = QPushButton('Start CSV recording')
        self.record.clicked.connect(self.record_csv)
        row.addWidget(self.record)
        layout.addLayout(row)
        # Localize the status separately so filenames remain verbatim in every language.
        self.recording_status = PlainLabel()
        self.recording_status.setTextFormat(Qt.PlainText)
        self.recording_status.setWordWrap(True)
        layout.addWidget(self.recording_status)
        history = QLabel('History: up to 36000 samples (~2 h). Start CSV recording for a longer experiment.')
        history.setWordWrap(True)
        layout.addWidget(history)
        actions = QHBoxLayout()
        self.tare = QPushButton('Tare empty container')
        self.tare.clicked.connect(owner.tare_weight)
        actions.addWidget(self.tare)
        settings = QPushButton('Sensor settings')
        settings.clicked.connect(owner.show_sensor_settings)
        actions.addWidget(settings)
        layout.addLayout(actions)
        self.tare_hint = QLabel()
        self.tare_hint.setWordWrap(True)
        layout.addWidget(self.tare_hint)
        instruction = QLabel(TARE_TIP)
        instruction.setWordWrap(True)
        layout.addWidget(instruction)
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()

    def change_quantity(self):
        self.chart.kind = self.quantity.currentData()
        self.chart.update()

    def showEvent(self, event):
        self.timer.start()
        self.refresh()
        super().showEvent(event)

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)

    def set_span(self, value):
        self.chart.span = value
        self.chart.update()

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, tr('Export sensor history'), 'GB-sensors.csv', 'CSV (*.csv)')
        if path:
            try:
                self.hub.export(path)
            except OSError as error:
                self.owner.error_label.setText(str(error))

    def record_csv(self):
        if self.hub.file:
            self.hub.stop_recording()
            return
        path, _ = QFileDialog.getSaveFileName(self, tr('Record live sensor data'), 'GB-sensors-live.csv', 'CSV (*.csv)')
        if path:
            try:
                self.hub.start_recording(path)
            except OSError as error:
                self.owner.error_label.setText(str(error))

    def refresh(self):
        self.start.setEnabled(self.owner.start_button.isEnabled())
        self.stop.setEnabled(self.owner.stop_button.isEnabled())
        status = self.owner.motion_label._source.get('setText', '')
        self.run_status.setText('Selected protocol: ' + self.owner.selected_name() + '  ·  ' + status)
        sample = self.hub.latest
        self.cycle_label.setText(cycle_text(sample,self.hub.fresh))
        controller = self.owner.controller
        if controller.ready and self.hub.started is None and sample is None:
            self.current.setText('—')
            self.pressure_current.setText('—')
            self.status.setText('Waiting for live Mega sensor data')
            self.pressure_status.setText('Waiting for live Mega sensor data')
        elif not self.hub.fresh:
            self.current.setText('— · no fresh sensor data')
            self.pressure_current.setText('— · no fresh sensor data')
            message = 'Upload PUMP_UI_4 and connect Mega.' if controller.version < 4 else 'Disconnected / sensor telemetry stale'
            self.status.setText(message)
            self.pressure_status.setText(message)
        else:
            valid = sample['weight_valid'] and sample['zero_valid']
            self.current.setText(
                f"{sample['mass_g']:.2f} g   ·   {sample['mass_g']/self.hub.settings.density_g_ml:.2f} mL"
                if valid else '— · tare required / invalid weight')
            weight_state = ('Taring… keep container still' if sample['taring'] else
                            'No valid tare' if not sample['zero_valid'] else
                            'Armed for target stop' if sample['armed'] else
                            'Tare complete · ready' if sample['reason_code'] == 0 else sample['reason'])
            self.status.setText(f"Raw {sample['raw']} · " + weight_state)
            self.pressure_current.setText(
                f"{sample['pressure_kpa']:.3f} kPa" if sample['pressure_valid'] else '— · invalid / out of range')
            volts = sample['adc']/1023*self.hub.settings.reference_v
            pressure_state = 'Below nominal zero; verify calibration' if sample['pressure_kpa'] < 0 else sample['reason']
            self.pressure_status.setText(f"GB outlet liquid · ADC {sample['adc']} · {volts:.4f} V · " + pressure_state)
        problem = self.owner.tare_problem()
        self.tare.setEnabled(not problem)
        self.tare.setToolTip(problem or TARE_TIP)
        hint = problem or ('Place the empty container and press Tare; the net weight trace starts after about 2 seconds.'
                           if not sample['zero_valid'] else 'Zero established; add a test weight or collect liquid.')
        error = self.owner.error_label._source.get('setText', '')
        self.tare_hint.setText(hint + ('\n'+error if error else ''))
        self.record.setText('Stop CSV recording' if self.hub.file else 'Start CSV recording')
        self.record.setToolTip(self.hub.path)
        status = (tr('Recording combined CSV')+' · '+Path(self.hub.path).name if self.hub.file
                  else tr('One CSV includes time, weight, volume and outlet pressure.'))
        if self.hub.fresh:
            config_note = 'Run configuration confirmed' if sample.get('config_status')=='firmware_confirmed' else 'Run configuration unavailable; use V1 firmware and start a run'
            status += ' · '+tr(config_note)
        self.recording_status.setText(status)
        self.recording_status.setToolTip(self.hub.path)
        self.chart.update()


class SensorSettingsDialog(QDialog):
    def __init__(self,owner):
        super().__init__(owner)
        self.setWindowTitle('传感器校准 / Sensor settings')
        layout=QVBoxLayout(self)
        form=QFormLayout()
        layout.addLayout(form)
        settings=owner.saved_sensor_settings
        self.inputs={}
        for key,title,lo,hi,dec in [
            ('counts_per_g','HX711 counts / g',1,1000000,3),
            ('reference_v','Mega ADC reference / V',4,5.5,3),
            ('zero_v','Pressure 0 kPa output / V',0,1.5,3),
            ('full_v','Pressure 10 kPa output / V',1,5,3),
            ('density_g_ml','Liquid density / g per mL',.1,5,4),
            ('target_ml','Target discharged volume / mL',.01,5000,2)]:
            spin=QDoubleSpinBox()
            spin.setRange(lo,hi);spin.setDecimals(dec);spin.setValue(getattr(settings,key))
            self.inputs[key]=spin
            form.addRow(QLabel(title),spin)
        note=QLabel('HX711: SCL/CLK=D22, DAT=D24 · Pressure=A0\n'
            '412.68 counts/g: calibrated with a 100 g reference mass. Pressure zero: 0.500 V nominal (data sheet).\n'
            'Applying clears tare. Stop pump, apply, then tare the empty container.\n'
            'Sensor range is 0–10 kPa gauge; total platform load must fit the scale.')
        note.setWordWrap(True)
        layout.addWidget(note)
        self.error=QLabel('')
        layout.addWidget(self.error)
        apply=QPushButton('Apply calibration / 应用校准（随后点去皮）')
        layout.addWidget(apply)
        def submit():
            try:
                candidate=SensorSettings(**{k:v.value() for k,v in self.inputs.items()}).validate()
                owner.apply_sensor_settings(candidate)
                self.accept()
            except ValueError as error:self.error.setText(str(error))
        apply.clicked.connect(submit)
