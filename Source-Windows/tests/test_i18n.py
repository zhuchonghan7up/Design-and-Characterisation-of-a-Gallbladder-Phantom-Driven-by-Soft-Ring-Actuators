"""Language changes must preserve running controls, samples and protocol bytes."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tempfile
import unittest
from unittest.mock import Mock
from PySide6.QtCore import QSettings, QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QLabel
from storage import SettingsStore
from window import MainWindow
from sensor_windows import SensorSettingsDialog
from sensors import parse_sensor_line, csv_row
from i18n import language, tr


class LanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = SettingsStore(QSettings(str(Path(self.tmp.name)/'settings.ini'), QSettings.IniFormat))
        self.w = MainWindow(store=self.store, load_3d=False)
        self.w.timer.stop()
        self.w.controller.timer.stop()

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        language.set('en')
        self.tmp.cleanup()

    def test_default_english_and_persistence(self):
        self.assertEqual(self.w.start_button.text(), 'Start / Apply')
        self.w.language_combo.setCurrentIndex(1)
        self.assertEqual(self.w.start_button.text(), '开始 / 应用')
        self.assertEqual(self.store.language(), 'zh')
        other = MainWindow(store=self.store, load_3d=False)
        self.assertEqual(other.start_button.text(), '开始 / 应用')
        other.close(); other.deleteLater()

    def test_switch_preserves_hardware_parameters_and_curves(self):
        w = self.w
        w.select_mode('N')
        w.inputs[7].setValue(65)
        w.tube_checks[2].setChecked(True)
        original = list(w.settings['N'])
        spin = w.inputs[7]
        state = dict(mode='N', stage=0, targets=[0,0,65,0], raw=[0,0,86,0], elapsed=500, mask=15)
        w.accept_state(state)
        sample = parse_sensor_line('SENS,2000,1,-406000,1000,97,-68,7,10000,0,0')
        w.sensor_hub.accept(sample)
        sample = w.sensor_hub.latest
        rows = list(w.sensor_hub.records)
        before_csv = csv_row(sample, 2, w.sensor_hub.settings)
        w.controller.send = Mock()
        w.show_sensor_window()
        w.show_sensor_window()
        weight = w.sensor_windows['combined']
        weight.quantity.setCurrentIndex(0)
        for index in (1,0,1):
            w.language_combo.setCurrentIndex(index)
            w.sync_buttons(); weight.refresh()
        self.assertIs(w.inputs[7], spin)
        self.assertEqual(w.settings['N'], original)
        self.assertEqual(w.current, state)
        self.assertEqual(list(w.sensor_hub.records), rows)
        self.assertEqual(weight.quantity.currentData(), 'volume')
        self.assertEqual(weight.quantity.currentText(), '排液量 / mL')
        self.assertEqual(weight.windowTitle(), '重量 / 排液量与压力')
        self.assertEqual(w.sensor_windows['combined'].windowTitle(), '重量 / 排液量与压力')
        self.assertEqual(before_csv, csv_row(sample, 2, w.sensor_hub.settings))
        w.controller.send.assert_not_called()

    def test_calibration_errors_and_tare_gate_follow_language(self):
        w = self.w
        dialog = SensorSettingsDialog(w)
        w.language_combo.setCurrentIndex(1)
        self.assertEqual(dialog.windowTitle(), '传感器校准')
        self.assertIn('液体密度 / g/mL', [x.text() for x in dialog.findChildren(QLabel)])
        self.assertFalse(w.tare_button.isEnabled())
        self.assertIn('连接', w.tare_button.toolTip())
        w.error_label.setText('Maximum target PWM is 120 (about 71 kPa).')
        self.assertIn('约 71 kPa', w.error_label.text())
        w.language_combo.setCurrentIndex(0)
        self.assertEqual(dialog.windowTitle(), 'Sensor settings')
        self.assertIn('Maximum target PWM', w.error_label.text())
        self.assertFalse(w.tare_button.isEnabled())
        w.error_label.clear()
        w.language_combo.setCurrentIndex(1)
        self.assertEqual(w.error_label.text(), '')
        dialog.deleteLater()

    def test_default_english_has_no_mixed_chinese_labels(self):
        w = self.w
        for mode in 'PSGN':
            w.select_mode(mode)
            for widget in w.findChildren(QLabel):
                self.assertFalse(any('\u4e00' <= c <= '\u9fff' for c in widget.text()), widget.text())
        self.assertEqual(tr('重量 1.00 g  ·  GB 出液压力 0.500 kPa  ·  未去皮'),
                         'Weight 1.00 g  ·  GB outlet pressure 0.500 kPa  ·  Not tared')
