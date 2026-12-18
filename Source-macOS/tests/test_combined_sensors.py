"""The common axis and combined CSV use the same acquisition timestamps."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import csv
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QSettings, QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from window import MainWindow
from storage import SettingsStore
from sensors import parse_sensor_line


class CombinedSensorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        store = SettingsStore(QSettings(str(Path(self.tmp.name)/'settings.ini'), QSettings.IniFormat))
        self.w = MainWindow(store=store, load_3d=False)
        self.w.timer.stop()
        self.w.controller.timer.stop()
        self.w.show_sensor_window()
        self.win = self.w.sensor_windows['combined']
        self.hub = self.w.sensor_hub

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.tmp.cleanup()

    def accept(self, sequence, mass, pressure, flags=7):
        self.hub.accept(parse_sensor_line(
            f'SENS,{sequence*200},{sequence},-406000,{mass},100,{pressure},{flags},0,0,0'))

    def test_one_window_and_shared_axis_for_both_quantities(self):
        self.accept(1, 14600, 100)
        self.win.refresh()
        self.w.show_sensor_window()
        self.assertEqual(len(self.w.sensor_windows), 1)
        self.assertIs(self.w.sensor_windows['combined'], self.win)
        self.assertIn('14.60 g', self.win.current.text())
        self.assertIn('0.100 kPa', self.win.pressure_current.text())
        chart = self.win.chart
        for span in (30, 60, 300, 0):
            self.win.span.setCurrentIndex(self.win.span.findData(span))
            self.assertEqual(chart.span, span)
            before = chart.time_bounds(list(self.hub.records))
            self.win.quantity.setCurrentIndex(self.win.quantity.findData('weight'))
            self.assertEqual(chart.time_bounds(list(self.hub.records)), before)
            upper, lower = chart.panel_rects()
            self.assertEqual(upper.left(), lower.left())
            self.assertEqual(upper.width(), lower.width())
            self.assertFalse(chart.grab().isNull())
        self.win.close()
        self.w.show_sensor_window()
        self.assertIs(self.w.sensor_windows['combined'], self.win)
        self.assertEqual(len(self.hub.records), 1)

    def test_pressure_still_available_without_tare_and_density_snapshot(self):
        self.accept(1, 14600, 100, flags=5)
        sample = self.hub.latest
        chart = self.win.chart
        self.assertIsNone(chart.value(sample, self.hub.settings))
        self.assertEqual(chart.value(sample, self.hub.settings, 'pressure'), .1)
        self.hub.settings = replace(self.hub.settings, density_g_ml=1.2)
        self.accept(2, 12000, 200)
        _, sample, settings = self.hub.records[-1]
        self.hub.settings = replace(self.hub.settings, density_g_ml=1)
        self.assertEqual(chart.value(sample, settings, 'volume'), 10)
        self.assertEqual(chart.value(sample, settings, 'weight'), 12)

    def test_record_and_export_one_file_with_aligned_rows(self):
        live = str(Path(self.tmp.name)/'live.csv')
        with patch('sensor_windows.QFileDialog.getSaveFileName', return_value=(live, 'CSV')):
            self.win.record_csv()
        self.accept(1, 14600, 100)
        # Recording continues when the window closes.
        self.win.close()
        self.accept(2, 20000, 250)
        self.accept(3, 0, 300, flags=4)
        self.win.record_csv()
        with open(live, encoding='utf-8-sig') as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 3)
        self.assertEqual(float(rows[0]['mass_g']), 14.6)
        self.assertEqual(float(rows[0]['volume_ml']), 14.6)
        self.assertEqual(float(rows[0]['pressure_kpa']), .1)
        self.assertEqual(rows[2]['volume_ml'], '')
        self.assertEqual(float(rows[2]['pressure_kpa']), .3)
        for row, (elapsed, sample, _) in zip(rows, self.hub.records):
            self.assertEqual(row['elapsed_s'], f'{elapsed:.3f}')
            self.assertEqual(int(row['sequence']), sample['seq'])
        exported = str(Path(self.tmp.name)/'history.csv')
        with patch('sensor_windows.QFileDialog.getSaveFileName', return_value=(exported, 'CSV')):
            self.win.export_csv()
        with open(exported, encoding='utf-8-sig') as stream:
            self.assertEqual(list(csv.DictReader(stream)), rows)

    def test_cycles_in_live_csv_and_export(self):
        line='SENS,2400,1,-406000,2000,100,100,7,0,0,0,3,P,2000,1,cycling'
        sample=parse_sensor_line(line)
        path=Path(self.tmp.name)/'live.csv'
        self.hub.start_recording(path)
        self.hub.accept(sample)
        self.win.refresh()
        self.assertIn('1',self.win.cycle_label.text())
        self.assertIn('1',self.w.cycle_label.text())
        self.hub.accept(parse_sensor_line(line.replace(',2000,1,cycling',',2500,1,stopped')))
        self.hub.stop_recording()
        with path.open(encoding='utf-8-sig') as stream:
            rows=list(csv.DictReader(stream))
        self.assertEqual(rows[0]['completed_cycles'],'1')
        self.assertEqual(rows[1]['run_elapsed_s'],'2.5')
        self.assertEqual(rows[1]['cycle_phase'],'stopped')
        export=Path(self.tmp.name)/'export.csv';self.hub.export(export)
        with export.open(encoding='utf-8-sig') as stream:
            self.assertEqual(list(csv.DictReader(stream)),rows)
        old=parse_sensor_line('SENS,1,1,0,0,100,0,7,0,0,0')
        self.assertNotIn('completed_cycles',old)
        for invalid in (line.replace(',1,cycling',',-1,cycling'),line.replace(',3,P,',',3,X,'),line.replace(',1,cycling',',1,bad')):
            with self.assertRaises(ValueError):parse_sensor_line(invalid)

    def test_confirmed_configuration_stays_with_each_sample(self):
        c=self.w.controller;c.ready=True
        path=Path(self.tmp.name)/'configured.csv';self.hub.start_recording(path)
        c.on_line('RCFG,1,0,0,RUNR P 120 2000 4000 0 1000 2000 3000 15 40 5 100 1')
        c.on_line('SENS,100,1,0,0,100,0,7,0,0,0,1,P,100,0,cycling')
        # Edits in the UI never replace the firmware-confirmed snapshot.
        self.w.settings['P'][0]=60
        c.on_line('SENS,200,2,0,0,100,0,7,0,0,0,1,P,200,0,cycling')
        c.on_line('RCFG,2,1,12000,RUNH S 40 40 100 5 500 0 0')
        c.on_line('SENS,300,3,0,0,100,0,7,0,0,0,2,S,100,0,holding')
        c.on_line('SENS,400,4,0,0,100,0,7,0,0,0,2,S,100,0,stopped')
        # Unconfirmed run must remain unavailable, never inherit last run.
        c.on_line('SENS,500,5,0,0,100,0,7,0,0,0,3,G,100,0,cycling')
        self.hub.stop_recording()
        with path.open(encoding='utf-8-sig') as stream:rows=list(csv.DictReader(stream))
        self.assertEqual(rows[0]['config_target_pwm'],'120')
        self.assertEqual(rows[1]['config_target_pwm'],'120')
        self.assertEqual(rows[0]['config_tube4_start_ms'],'3000')
        self.assertEqual(rows[0]['config_hold_cycle'],'1')
        self.assertEqual(rows[0]['config_ramp_step_ms'],'100')
        self.assertEqual(rows[2]['config_mode_name'],'Tonic')
        self.assertEqual(rows[3]['config_auto_stop_target_g'],'12.0')
        self.assertEqual(rows[4]['config_status'],'unavailable')
        self.assertEqual(rows[4]['config_target_pwm'],'')
        export=Path(self.tmp.name)/'history.csv';self.hub.export(export)
        with export.open(encoding='utf-8-sig') as stream:self.assertEqual(list(csv.DictReader(stream)),rows)
        c.reset_connection();self.assertEqual(c.run_configurations,{})

    def test_all_mode_configuration_fields(self):
        from run_metadata import parse_run_config
        _,mode,g=parse_run_config('RCFG,4,0,0,RUN G 40 120 10 200 3000 2000 15')
        self.assertEqual(mode,'G');self.assertEqual(g['config_channel_interval_ms'],200)
        self.assertEqual(g['config_peak_hold_ms'],3000);self.assertEqual(g['config_recovery_ms'],2000)
        _,_,n=parse_run_config('RCFG,5,0,0,RUN N 5 40 100 200 50 300 400 60 500 600 70 700 800 4')
        self.assertEqual(n['config_tube_selection_mask'],5)
        self.assertEqual(n['config_tube4_target_pwm'],70)
        self.assertEqual(n['config_tube4_off_ms'],800)
        self.assertEqual(n['config_compensation_mask'],4)
        for bad in ('RCFG,0,0,0,RUN P 80 1000 2000 0 500 1000 1500 15','RCFG,1,0,0,STOP','RCFG,1,0,0,RUN X 1'):
            with self.assertRaises(ValueError):parse_run_config(bad)
