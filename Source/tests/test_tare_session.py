"""Tare starts a new measured-data session after the firmware confirms success."""
import csv
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QCoreApplication, QEvent, QSettings
from PySide6.QtWidgets import QApplication
from i18n import language
from sensor_windows import cycle_text
from sensors import parse_sensor_line
from storage import SettingsStore
from window import MainWindow


def read_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


class TareSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        store = SettingsStore(QSettings(str(self.folder/'prefs.ini'), QSettings.IniFormat))
        self.w = MainWindow(store=store, load_3d=False)
        self.w.timer.stop()
        self.c = self.w.controller
        self.c.timer.stop()
        self.sent = []
        self.c.send = self.sent.append
        self.c.connected = self.c.ready = True
        self.c.version = 4
        self.hub = self.w.sensor_hub
        self.w.show_sensor_window()
        self.dialog = self.w.sensor_windows['combined']
        self.dialog.timer.stop()

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        language.set('en')
        self.tmp.cleanup()

    def sample(self, sequence, mg, flags=7):
        self.c.on_line(f'SENS,{sequence*200},{sequence},-12345,{mg},150,567,{flags},0,0,0,3,G,1350,2,stopped')

    def test_both_buttons_wait_for_success_and_restart_the_shared_time_axis(self):
        self.sample(100, 10000)
        self.dialog.refresh()
        self.dialog.tare.click()
        self.assertEqual(self.sent, ['TARE'])
        self.c.on_line('OK,TARE')
        self.sample(101, 0, flags=13)
        self.assertEqual(len(self.hub.records), 1)
        self.c.on_line('EVENT,TARE_DONE')
        self.dialog.refresh()
        self.assertFalse(self.hub.records)
        self.assertIsNone(self.hub.latest)
        self.assertNotIn('10.00 g', self.dialog.current.text())
        self.assertEqual(self.dialog.chart.time_bounds(self.hub.records), (0, 60))
        self.sample(110, 0)
        self.assertEqual(self.hub.records[0][0], 0)
        self.sample(111, 20)
        self.w.tare_button.click()
        self.assertEqual(self.sent, ['TARE', 'TARE'])
        self.c.on_line('OK,TARE')
        self.c.on_line('EVENT,TARE_DONE')
        self.sample(121, 0)
        self.assertEqual(len(self.hub.records), 1)
        self.assertEqual(self.hub.records[0][0], 0)

    def test_unsolicited_and_duplicate_success_cannot_clear_new_samples(self):
        self.sample(20, 1234)
        self.c.on_line('EVENT,TARE_DONE')
        self.assertEqual(len(self.hub.records), 1)
        self.w.tare_button.click()
        self.c.on_line('OK,TARE')
        self.assertFalse(self.w.start_button.isEnabled())
        self.c.on_line('EVENT,TARE_DONE')
        self.assertFalse(self.hub.records)
        self.sample(21, 100)
        self.c.on_line('EVENT,TARE_DONE')
        self.assertEqual(len(self.hub.records), 1)
        self.assertEqual(self.hub.records[0][1]['seq'], 21)

    def test_failed_or_rejected_tare_keeps_previous_data_and_active_recording(self):
        path = self.folder/'measure.csv'
        self.hub.start_recording(path)
        self.sample(100, 10000)
        prior = list(self.hub.records)
        self.w.tare_button.click()
        self.c.on_line('ERR,WEIGHT_NOT_READY')
        self.assertEqual(list(self.hub.records), prior)
        self.c.on_line('OK,STOP')
        self.w.tare_button.click()
        self.assertEqual(self.sent[-1], 'TARE')
        self.c.on_line('OK,TARE')
        self.sample(101, 0, flags=13)
        self.c.on_line('EVENT,TARE_FAILED')
        self.assertEqual(list(self.hub.records), prior)
        self.assertEqual(Path(self.hub.path), path)
        self.assertFalse(self.hub.file.closed)
        self.assertEqual(len(read_rows(path)), 1)

    def test_rotation_skips_existing_files_and_csv_matches_chart_after_reset(self):
        path = self.folder/'Tare.csv'
        occupied = self.folder/'Tare_tare_001.csv'
        occupied.write_bytes(b'untouched')
        self.hub.start_recording(path)
        self.sample(100, 10000)
        before = path.read_bytes()
        self.hub.reset_after_tare()
        self.sample(101, 0, flags=13)
        self.hub.accept(None)
        self.assertFalse(self.hub.records)
        with patch('sensor_windows.time.monotonic', return_value=900.0):
            self.sample(110, 0)
        with patch('sensor_windows.time.monotonic', return_value=900.25):
            self.sample(111, 1250)
        self.assertEqual([r[0] for r in self.hub.records], [0, .25])
        _, sample, settings = self.hub.records[0]
        self.assertEqual(self.dialog.chart.value(sample, settings, 'pressure'), .567)
        self.assertEqual(self.dialog.chart.value(sample, settings, 'weight'), 0)
        active = self.folder/'Tare_tare_002.csv'
        self.assertEqual(Path(self.hub.path), active)
        language.set('zh')
        self.dialog.refresh()
        self.assertIn(active.name, self.dialog.recording_status.text())
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(occupied.read_bytes(), b'untouched')
        rows = read_rows(active)
        exported = self.folder/'export.csv'
        self.hub.export(exported)
        self.assertEqual(read_rows(exported), rows)
        self.assertEqual([r['elapsed_s'] for r in rows], ['0.000', '0.250'])
        self.assertEqual(rows[0]['mega_ms'], '22000')
        self.assertEqual(rows[0]['sequence'], '110')
        self.assertEqual(rows[0]['run_elapsed_s'], '1.35')
        self.assertEqual(rows[0]['pressure_kpa'], '0.567')
        self.assertEqual(rows[1]['volume_ml'], '1.25')
        self.hub.reset_after_tare()
        self.assertEqual(Path(self.hub.path), self.folder/'Tare_tare_003.csv')
        self.assertEqual(read_rows(active), rows)

    def test_failed_rotation_reports_error_and_keeps_collecting_in_memory(self):
        path = self.folder/'recording.csv'
        self.hub.start_recording(path)
        self.sample(10, 10000)
        before = path.read_bytes()
        with patch('sensor_windows.open', side_effect=PermissionError('read only')):
            self.hub.reset_after_tare()
        self.assertIsNone(self.hub.file)
        self.assertIn('CSV recording stopped', self.w.error_label.text())
        self.sample(20, 0)
        self.assertEqual(self.hub.records[0][0], 0)
        self.assertEqual(path.read_bytes(), before)

    def test_individual_hold_does_not_invent_a_cycle_count(self):
        sample = parse_sensor_line('SENS,800,4,-12345,0,100,300,7,0,0,0,2,N,400,-1,holding')
        self.assertIn('holding', cycle_text(sample))
        self.assertEqual(sample['completed_cycles'], '')
