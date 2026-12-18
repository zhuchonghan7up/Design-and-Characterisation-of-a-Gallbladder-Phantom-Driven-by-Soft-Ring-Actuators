from PySide6.QtCore import QCoreApplication, QEvent
import csv
from dataclasses import replace
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
import sys
import tempfile
import time
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sensors import SensorSettings,parse_sensor_line,CSV_FIELDS,csv_row
from protocol import validate_command,DEFAULTS
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from storage import SettingsStore
from window import MainWindow


def packet(flags=7,mg=1000,pa=-68,seq=1):
    return parse_sensor_line(f'SENS,2000,{seq},-406000,{mg},97,{pa},{flags},10000,0,0')


class SensorDataTests(unittest.TestCase):
    def test_configuration_and_mass_target(self):
        s=SensorSettings()
        self.assertEqual(s.command(),'SENSORCFG 412680 5000 500 4500')
        self.assertEqual(s.target_mass_mg,10000)
        self.assertEqual(replace(s,density_g_ml=1.2).target_mass_mg,12000)
        for fields in [dict(counts_per_g=0),dict(zero_v=4),dict(density_g_ml=float('nan')),
                       dict(target_ml=5000,density_g_ml=5)]:
            self.assertRaises(ValueError,replace(s,**fields).validate)

    def test_sensor_commands(self):
        for command in ['TARE','DISARM','ARM 10000','SENSORCFG 412680 5000 500 4500']:
            self.assertEqual(validate_command(command),command)
        for command in ['ARM 0','ARM -1','ARM 99999999','ARM 10 extra',
                        'SENSORCFG 0 5000 500 4500','SENSORCFG 412680 5000 500 7000','TARE\nRUN P']:
            self.assertRaises(ValueError,validate_command,command)

    def test_telemetry_validity_and_units(self):
        p=packet()
        self.assertEqual(p['mass_g'],1)
        self.assertEqual(p['pressure_kpa'],-.068)
        self.assertTrue(p['weight_valid'] and p['zero_valid'] and p['pressure_valid'])
        self.assertTrue(packet(flags=9)['taring'])
        self.assertTrue(packet(flags=39)['latched'])
        self.assertFalse(packet(flags=0)['pressure_valid'])
        for line in ['SENS,1','SENS,2000,1,-406000,1000,1024,0,7,10000,0,0',
                     'SENS,2000,1,-406000,1000,97,nan,7,10000,0,0',
                     'SENS,2000,1,-406000,1000,97,0,64,10000,0,0']:
            self.assertRaises(ValueError,parse_sensor_line,line)

    def test_csv_invalid_data_is_not_zero(self):
        row=csv_row(packet(flags=0),1,SensorSettings())
        self.assertEqual(len(row),len(CSV_FIELDS))
        self.assertEqual(row[CSV_FIELDS.index('mass_g')],'')
        self.assertEqual(row[CSV_FIELDS.index('pressure_kpa')],'')


class SensorWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        store=SettingsStore(QSettings(str(Path(self.tmp.name)/'test.ini'),QSettings.IniFormat))
        self.w=MainWindow(load_3d=False,store=store)
        c=self.w.controller
        c.timer.stop()
        c.connected=c.ready=True
        c.version=4
        self.sent=[]
        c.send=self.sent.append
        c.last_state=c.last_ping=time.monotonic()
        c.sensor.emit(packet())

    def tearDown(self):
        self.w.close();self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        self.app.processEvents();self.tmp.cleanup()

    def apply(self):
        self.w.apply_sensor_settings(SensorSettings())
        self.w.controller.on_line('OK,SENSORCFG')
        self.w.controller.on_line('SCFG,412680,5000,500,4500')
        self.w.controller.sensor.emit(packet())

    def test_combined_measured_window_and_paint(self):
        self.w.show_sensor_window()
        self.w.show_sensor_window()
        self.assertEqual(len(self.w.sensor_windows),1)
        for window in self.w.sensor_windows.values():
            self.assertTrue(window.isWindow())
            self.assertFalse(window.chart.grab().isNull())
        self.assertIn('1.00 g',self.w.sensor_windows['combined'].current.text())
        self.assertIn('-0.068',self.w.sensor_windows['combined'].pressure_current.text())

    def test_tare_requires_apply_and_stopped_pump(self):
        self.assertTrue(self.w.can_tare())
        self.apply()
        self.assertTrue(self.w.can_tare())
        self.w.tare_button.click()
        self.assertEqual(self.sent[-1],'TARE')
        self.w.controller.on_line('OK,TARE')
        self.assertFalse(self.w.can_tare())
        self.w.controller.on_line('EVENT,TARE_DONE')
        self.w.controller.sensor.emit(packet())
        self.assertTrue(self.w.can_tare())
        self.w.controller.motion_running=True
        self.w.sync_buttons()
        self.assertFalse(self.w.tare_button.isEnabled())

    def test_auto_run_waits_for_arm_ack(self):
        self.apply()
        c=self.w.controller
        c.on_line('SENS,2000,1,-406000,0,97,-68,7,0,0,0')
        self.w.auto_stop.setChecked(True)
        self.w.start_hardware()
        self.assertEqual(self.sent[-1],'ARM 10000')
        self.assertFalse(any(x.startswith('RUN') for x in self.sent))
        c.on_line('OK,ARM')
        self.assertTrue(self.sent[-1].startswith('RUN P '))
        c.on_line('OK,RUN,P')
        self.assertFalse(self.w.can_tare())
        c.on_line('EVENT,TARGET_REACHED')
        c.on_line('SENS,3000,2,-402000,10010,97,-68,39,10000,1,0')
        self.assertFalse(c.motion_running)
        self.assertIn('Target reached',self.w.auto_status.text())

    def test_failed_arm_and_stop_race_never_send_run(self):
        self.apply()
        c=self.w.controller
        c.on_line('SENS,2000,1,-406000,0,97,-68,7,0,0,0')
        c.run('P',DEFAULTS['P'],15,target_mg=10000)
        c.stop()
        c.on_line('OK,ARM') # late ACK must not release queued RUN
        self.assertEqual(c.pending,'STOP')
        self.assertFalse(any(x.startswith('RUN') for x in self.sent))

    def test_csv_records_at_acquisition_and_exports(self):
        path=Path(self.tmp.name)/'live.csv'
        self.w.sensor_hub.start_recording(path)
        self.w.controller.sensor.emit(packet(mg=2500,seq=2))
        timestamp=self.w.sensor_hub.records[-1][1]['utc']
        self.w.sensor_hub.stop_recording()
        with path.open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
        self.assertEqual(rows[-1]['utc'],timestamp)
        self.assertEqual(float(rows[-1]['volume_ml']),2.5)
        export=Path(self.tmp.name)/'export.csv'
        self.w.sensor_hub.export(export)
        with export.open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
        self.assertEqual(rows[-1]['utc'],timestamp)

    def test_legacy_firmware_keeps_manual_but_blocks_sensors(self):
        c=self.w.controller
        c.version=3
        self.assertFalse(self.w.can_tare())
        self.assertRaises(ValueError,c.sensor_command,'TARE')
        self.assertRaises(ValueError,c.run,'P',DEFAULTS['P'],15,10000)
        c.run('P',DEFAULTS['P'],15)
        self.assertTrue(self.sent[-1].startswith('RUN P '))

    def test_first_connection_tare_without_calibration_draws_weight(self):
        # Reproduce a first connection: raw samples present, no saved zero or user calibration.
        self.assertFalse(self.w.calibration_confirmed)
        c=self.w.controller
        c.on_line('SENS,2000,1,-409914,0,97,-68,5,0,0,0')
        self.w.show_sensor_window()
        win=self.w.sensor_windows['combined']
        win.refresh()
        self.assertTrue(win.tare.isEnabled())
        self.assertIn('tare required',win.current.text())
        win.tare.click()
        self.assertEqual(self.sent[-1],'TARE')
        c.on_line('OK,TARE')
        c.on_line('SENS,2200,2,-409914,0,97,-68,13,0,0,0')
        win.refresh()
        self.assertFalse(win.tare.isEnabled())
        c.on_line('EVENT,TARE_DONE')
        c.on_line('SENS,4200,3,-409914,0,97,-68,7,0,0,0')
        c.on_line('SENS,4400,4,-368646,100000,97,-68,7,0,0,0')
        win.refresh()
        self.assertIn('100.00 g',win.current.text())
        self.assertTrue(win.tare.isEnabled())
        valid=[p for _,p,_ in self.w.sensor_hub.records if p['weight_valid'] and p['zero_valid']]
        self.assertGreaterEqual(len(valid),2)
        self.assertEqual(valid[-1]['mass_g'],100)
        self.assertFalse(win.chart.grab().isNull())
        self.assertIn('Apply calibration',self.w.auto_problem())

    def test_tare_disabled_reason_visible_in_weight_window(self):
        self.w.show_sensor_window()
        win=self.w.sensor_windows['combined']
        self.w.controller.motion_running=True
        win.refresh()
        self.assertFalse(win.tare.isEnabled())
        self.assertIn('Stop all',win.tare_hint.text())
        self.w.controller.motion_running=False
        self.w.controller.sensor.emit(packet(flags=4))
        win.refresh()
        self.assertFalse(win.tare.isEnabled())
        self.assertIn('HX711',win.tare_hint.text())

    def test_no_measurements_are_created_while_disconnected(self):
        self.w.sensor_hub.accept(None)
        count=len(self.w.sensor_hub.records)
        self.w.controller.connected=self.w.controller.ready=False
        self.w.frame()
        self.assertIsNone(self.w.sensor_hub.latest)
        self.assertEqual(len(self.w.sensor_hub.records),count)


if __name__=='__main__':unittest.main()
