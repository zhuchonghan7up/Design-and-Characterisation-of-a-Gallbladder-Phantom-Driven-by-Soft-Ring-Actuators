import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import csv
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tempfile
import unittest
from unittest.mock import Mock
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings, QCoreApplication, QEvent
from window import MainWindow
from storage import SettingsStore
from protocol import DEFAULTS, run_command, validate_command


class TonicHoldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = SettingsStore(QSettings(str(Path(self.tmp.name)/'test.ini'), QSettings.IniFormat))
        self.w = MainWindow(store=self.store, load_3d=False)
        self.w.timer.stop()
        self.w.controller.timer.stop()

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.tmp.cleanup()

    def test_target_hold_protocol_and_limits(self):
        for mode, target in [('S', 2), ('G', 1), ('N', 1)]:
            values = DEFAULTS[mode].copy()
            values[target] = 120
            command = run_command(mode, values, 5, hold_max=True)
            self.assertEqual(command, f"RUNH {mode} {' '.join(map(str, values))} 5")
            self.assertEqual(validate_command(command), command)
            self.assertTrue(run_command(mode, values).startswith(f'RUN {mode} '))
            with self.assertRaises(ValueError):
                validate_command(command+' 1')
            values[target] = 121
            with self.assertRaises(ValueError):
                run_command(mode, values, 0, hold_max=True)
        with self.assertRaises(ValueError):
            run_command('P', DEFAULTS['P'], hold_max=True)
        with self.assertRaises(ValueError):
            run_command('N', [0] + DEFAULTS['N'][1:], hold_max=True)

    def test_target_holds_are_independent_saved_and_applied_only_on_start(self):
        w = self.w
        w.controller.run = Mock()
        for mode, box, other in [('G', w.progressive_hold_checkbox, w.individual_hold_checkbox),
                                 ('N', w.individual_hold_checkbox, w.progressive_hold_checkbox)]:
            w.select_mode(mode)
            self.assertFalse(box.isHidden())
            self.assertTrue(other.isHidden())
            self.assertFalse(box.isChecked())
            box.setChecked(True)
            w.lock_checkbox.setChecked(True)
            self.assertFalse(box.isEnabled())
            w.lock_checkbox.setChecked(False)
            w.controller.run.assert_not_called()
            w.start_hardware()
            w.controller.run.assert_called_once()
            self.assertEqual(w.controller.run.call_args.args[0], mode)
            self.assertTrue(w.controller.run.call_args.kwargs['hold_max'])
            w.controller.run.reset_mock()
        w.select_mode('S')
        w.start_hardware()
        self.assertFalse(w.controller.run.call_args.kwargs['hold_max'])
        w.select_mode('N')
        w.restore()
        other = MainWindow(store=self.store, load_3d=False)
        try:
            self.assertTrue(other.progressive_hold_checkbox.isChecked())
            self.assertFalse(other.individual_hold_checkbox.isChecked())
        finally:
            other.close()
            other.deleteLater()

    def test_hold_disables_only_unused_timings_and_keeps_saved_values(self):
        w = self.w
        w.select_mode('G')
        w.inputs[4].setValue(1234)
        w.progressive_hold_checkbox.setChecked(True)
        self.assertEqual([w.inputs[i].isEnabled() for i in range(6)], [True]*4 + [False]*2)
        w.progressive_hold_checkbox.setChecked(False)
        self.assertTrue(w.inputs[4].isEnabled() and w.inputs[5].isEnabled())
        self.assertEqual(w.inputs[4].value(), 1234)
        w.select_mode('N')
        w.inputs[3].setValue(567)
        w.individual_hold_checkbox.setChecked(True)
        w.tube_checks[2].setChecked(True)
        for channel in range(4):
            i = 1 + 3*channel
            self.assertEqual(w.inputs[i].isEnabled(), channel in (0, 2))
            self.assertEqual(w.pressure_inputs[i].isEnabled(), channel in (0, 2))
            self.assertFalse(w.inputs[i+1].isEnabled() or w.inputs[i+2].isEnabled())
        w.individual_hold_checkbox.setChecked(False)
        self.assertEqual(w.inputs[3].value(), 567)
        for i in (2, 3, 8, 9):
            self.assertTrue(w.inputs[i].isEnabled())
        self.assertFalse(w.inputs[5].isEnabled())

    def test_progressive_hold_requires_capability_before_arming(self):
        c = self.w.controller
        c.ready = True
        c.version = 4
        c.send = Mock()
        c.on_line('CAPS,TONIC_HOLD')
        c.on_line('CAPS,INDIVIDUAL_HOLD')
        c.on_line('SENS,100,1,0,0,100,0,7,0,0,0')
        with self.assertRaises(ValueError):
            c.run('G', DEFAULTS['G'], 15, target_mg=10000, hold_max=True)
        c.send.assert_not_called()
        c.on_line('CAPS,PROGRESSIVE_HOLD')
        c.run('G', DEFAULTS['G'], 15, target_mg=10000, hold_max=True)
        c.send.assert_called_once_with('ARM 10000')
        c.on_line('OK,ARM')
        c.send.assert_called_with('RUNH G 40 77 10 200 3000 2000 15')
        c.on_line('OK,RUNH,G')
        self.assertIsNone(c.pending)
        self.assertTrue(c.motion_running)
        c.reset_connection()
        c.ready = True
        c.version = 4
        with self.assertRaises(ValueError):
            c.run('G', DEFAULTS['G'], 15, hold_max=True)

    def test_individual_hold_legacy_fallback_preserves_user_timings(self):
        c = self.w.controller
        c.ready = True
        c.version = 4
        c.sequence = Mock()
        values = [5, 40, 100, 200, 50, 300, 400, 120, 500, 600, 70, 700, 800]
        original = values.copy()
        c.run('N', values, 4, hold_max=True)
        cmd = c.sequence.call_args.args[0][-1]
        self.assertTrue(cmd.startswith('RUN N 5 '))
        actual = list(map(int, validate_command(cmd).split()[2:]))
        self.assertEqual(actual, [5, 40, 100, 0, 50, 300, 400, 120, 500, 0, 70, 700, 800, 4])
        self.assertEqual(values, original)
        c.on_line('CAPS,INDIVIDUAL_HOLD')
        c.run('N', values, 4, hold_max=True)
        self.assertEqual(c.sequence.call_args.args[0][-1], run_command('N', values, 4, hold_max=True))

    def test_native_hold_telemetry_language_and_csv(self):
        w = self.w
        c = w.controller
        c.ready = True
        c.version = 4
        for run, (mode, stage, cycles, box) in enumerate([
                ('G', 3, 0, w.progressive_hold_checkbox),
                ('N', 2, -1, w.individual_hold_checkbox)], 1):
            w.select_mode(mode)
            levels = '77,77,77,77' if mode == 'G' else '77,0,0,0'
            c.on_line(f'STATE,{mode},{stage},{levels},{levels},1234,0')
            self.assertEqual((w.current['mode'], w.current['stage']), (mode, stage))
            self.assertIn('hold', w.motion_label.text().lower())
            self.assertIn('hold', box.text().lower())
            w.language_combo.setCurrentIndex(1)
            self.assertIn('保持', box.text())
            self.assertIn('保持', w.motion_label.text())
            w.language_combo.setCurrentIndex(0)
            cmd = run_command(mode, DEFAULTS[mode], 0, hold_max=True)
            c.on_line(f'RCFG,{run},0,0,{cmd}')
            c.on_line(f'SENS,{run*200},{run},0,0,100,0,7,0,0,0,{run},{mode},1234,{cycles},holding')
        path = Path(self.tmp.name)/'hold.csv'
        w.sensor_hub.export(path)
        with path.open(encoding='utf-8-sig') as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([row['run_mode'] for row in rows], ['G', 'N'])
        for row in rows:
            self.assertEqual(row['config_hold_max'], '1')
            self.assertEqual(row['cycle_phase'], 'holding')

    def test_checkbox_applies_on_start_and_persists(self):
        w = self.w
        self.assertFalse(w.hold_max)
        self.assertTrue(w.hold_checkbox.isHidden())
        w.select_mode('S')
        self.assertFalse(w.hold_checkbox.isHidden())
        w.controller.run = Mock()
        w.hold_checkbox.setChecked(True)
        w.controller.run.assert_not_called()
        self.assertTrue(self.store.tonic_hold())
        w.start_hardware()
        self.assertTrue(w.controller.run.call_args.kwargs['hold_max'])
        w.select_mode('P')
        w.start_hardware()
        self.assertFalse(w.controller.run.call_args.kwargs['hold_max'])
        w.select_mode('S')
        w.lock_checkbox.setChecked(True)
        self.assertFalse(w.hold_checkbox.isEnabled())
        w.lock_checkbox.setChecked(False)
        w.restore()
        self.assertFalse(w.hold_max)
        self.assertFalse(self.store.tonic_hold())

    def test_language_and_live_hold_status(self):
        w = self.w
        w.select_mode('S')
        w.language_combo.setCurrentIndex(1)
        self.assertEqual(w.hold_checkbox.text(), '达到最大 PWM 后保持')
        w.accept_state(dict(mode='S', stage=2, targets=[60]*4, raw=[60]*4, elapsed=500, mask=0))
        self.assertIn('保持最大 PWM', w.motion_label.text())
        w.language_combo.setCurrentIndex(0)
        self.assertIn('Holding maximum PWM', w.motion_label.text())

    def test_peristaltic_protocol_and_checkbox(self):
        command = run_command('P', DEFAULTS['P'], hold_cycle=True)
        self.assertTrue(command.startswith('RUNP P '))
        self.assertEqual(validate_command(command), command)
        for mode in 'SGN':
            with self.assertRaises(ValueError):
                run_command(mode, DEFAULTS[mode], hold_cycle=True)
        with self.assertRaises(ValueError):
            run_command('P', DEFAULTS['P'], hold_cycle=True, hold_max=True)
        w = self.w
        w.select_mode('P')
        self.assertFalse(w.hold_cycle)
        self.assertFalse(w.cycle_hold_checkbox.isHidden())
        w.controller.run = Mock()
        w.cycle_hold_checkbox.setChecked(True)
        w.controller.run.assert_not_called()
        self.assertTrue(self.store.peristaltic_hold())
        w.start_hardware()
        self.assertTrue(w.controller.run.call_args.kwargs['hold_cycle'])
        w.select_mode('S')
        self.assertTrue(w.cycle_hold_checkbox.isHidden())
        w.start_hardware()
        self.assertFalse(w.controller.run.call_args.kwargs['hold_cycle'])
        w.select_mode('P')
        w.language_combo.setCurrentIndex(1)
        self.assertIn('四路保持', w.cycle_hold_checkbox.text())
        w.accept_state(dict(mode='P', stage=2, targets=[60]*4, raw=[60]*4, elapsed=2500, mask=0))
        self.assertIn('四路保持', w.motion_label.text())
        w.lock_checkbox.setChecked(True)
        self.assertFalse(w.cycle_hold_checkbox.isEnabled())
        w.lock_checkbox.setChecked(False)
        w.restore()
        self.assertFalse(self.store.peristaltic_hold())

    def test_peristaltic_requires_capability(self):
        c = self.w.controller
        c.ready = True
        c.version = 4
        c.sequence = Mock()
        with self.assertRaisesRegex(ValueError, 'V1 firmware'):
            c.run('P', DEFAULTS['P'], 0, hold_cycle=True)
        c.sequence.assert_not_called()
        c.on_line('CAPS,PERISTALTIC_HOLD')
        c.run('P', DEFAULTS['P'], 0, hold_cycle=True)
        self.assertTrue(c.sequence.call_args.args[0][-1].startswith('RUNP P '))

    def test_ramp_validation_ui_and_capability(self):
        values = [77,500,1000,0,200,400,600]
        command=run_command('P',values,0,ramp=[40,10,100],hold_cycle=True)
        self.assertEqual(command, 'RUNR P 77 500 1000 0 200 400 600 0 40 10 100 1')
        self.assertEqual(validate_command(command),command)
        for ramp in ([90,10,100],[40,0,100],[40,10,200]):
            with self.assertRaises(ValueError):run_command('P',values,0,ramp=ramp)
        w=self.w
        w.select_mode('P');w.controller.run=Mock()
        w.ramp_checkbox.setChecked(True);w.controller.run.assert_not_called()
        w.start_hardware()
        self.assertEqual(w.controller.run.call_args.kwargs['ramp'],[40,5,50])
        w.select_mode('S');w.start_hardware()
        self.assertIsNone(w.controller.run.call_args.kwargs['ramp'])
        self.assertTrue(w.ramp_panel.isHidden())
        w.language_combo.setCurrentIndex(1)
        self.assertEqual(w.ramp_checkbox.text(),'渐升充气')
