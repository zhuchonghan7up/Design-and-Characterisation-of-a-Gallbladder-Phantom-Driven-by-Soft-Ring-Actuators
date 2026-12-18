"""PUMP_UI_4 traffic over a virtual serial port; no real Mega is connected (works on Windows, macOS and Linux)."""
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import sys
import time
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from controller import Controller
from protocol import DEFAULTS
from virtual_serial import VirtualLink


class SensorSerialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.link=VirtualLink()
        self.c=Controller(factory=self.link)
        self.commands=[]
        self.buffer=b''
        self.mode='I'
        self.reject_arm=False
        self.c.connect_port('COM9',9600)
        self.drive(lambda:self.c.ready)

    def tearDown(self):
        self.c.shutdown()
        self.c.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)

    def send(self,text):self.link.write(text+'\n')

    def drive(self,condition,timeout=4):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            self.app.processEvents()
            # Take the bytes the program has sent and answer line by line as the firmware would.
            self.buffer+=self.link.read(0)
            while b'\n' in self.buffer:
                raw,self.buffer=self.buffer.split(b'\n',1)
                command=raw.decode().strip()
                self.commands.append(command)
                if command=='PING':self.send('FIRMWARE PUMP_UI_4\nSCFG,412680,5000,500,4500')
                elif command=='STOP':
                    self.mode='I'
                    self.send('OK,STOP\nSTATE,I,0,0,0,0,0,0,0,0,0,0,15')
                elif command.startswith('ARM '):
                    self.send('ERR,ARM_CHECK_TARE_SENSORS_TARGET' if self.reject_arm else 'OK,ARM')
                elif command.startswith('SENSORCFG '):self.send('OK,SENSORCFG\nSCFG,412680,5000,500,4500')
                elif command=='TARE':self.send('OK,TARE\nEVENT,TARE_DONE')
                elif command=='DISARM':self.send('OK,DISARM')
                elif command.startswith('RUNH '):
                    self.mode='S'
                    self.send('OK,RUNH,S\nSTATE,S,2,60,60,60,60,60,60,60,60,500,0')
                elif command.startswith('RUN '):
                    self.mode='P'
                    self.send('OK,RUN,P\nSTATE,P,0,80,0,0,80,108,0,0,108,50,15')
            if condition():return
            time.sleep(.003)
        self.fail(str(self.commands))

    def test_real_serial_calibration_tare_arm_run_target_event(self):
        readings=[]
        events=[]
        self.c.sensor.connect(readings.append)
        self.c.sensor_event.connect(events.append)
        self.assertEqual(self.c.baudrate,9600)
        self.c.sensor_command('SENSORCFG 412680 5000 500 4500')
        self.drive(lambda:self.c.pending is None)
        self.c.sensor_command('TARE')
        self.drive(lambda:'TARE_DONE' in events)
        self.send('SENS,2000,1,-406455,0,97,-68,7,0,0,0')
        self.drive(lambda:bool(readings))
        self.c.run('P',DEFAULTS['P'],15,10000)
        self.drive(lambda:self.mode=='P' and self.c.pending is None)
        arm=self.commands.index('ARM 10000')
        run=next(i for i,v in enumerate(self.commands) if v.startswith('RUN '))
        self.assertLess(arm,run)
        self.send('EVENT,TARGET_REACHED\nSENS,2500,2,-402328,10000,97,-68,39,10000,1,0')
        self.drive(lambda:'TARGET_REACHED' in events and readings[-1]['latched'])
        self.assertFalse(self.c.motion_running)
        self.assertEqual(readings[-1]['mass_g'],10)

    def test_hold_capability_and_real_serial_ack(self):
        with self.assertRaisesRegex(ValueError, 'V1 firmware and reconnect to use maximum PWM hold'):
            self.c.run('S', [40,40,60,10,100,0], 0, hold_max=True)
        self.send('CAPS,TONIC_HOLD')
        self.drive(lambda:self.c.tonic_hold_supported)
        self.send('SENS,2000,1,-406455,0,97,-68,7,0,0,0')
        self.drive(lambda:self.c.latest_sensor is not None)
        self.c.run('S', [40,40,60,10,100,0], 0, target_mg=10000, hold_max=True)
        self.drive(lambda:self.mode=='S' and self.c.pending is None)
        self.assertIn('RUNH S 40 40 60 10 100 0 0', self.commands)
        self.assertLess(self.commands.index('ARM 10000'),
                        self.commands.index('RUNH S 40 40 60 10 100 0 0'))
        self.assertTrue(self.c.motion_running)
        self.c.stop()
        # A late RUNH acknowledgement must not cancel a pending STOP.
        self.c.on_line('OK,RUNH,S')
        self.assertEqual(self.c.pending, 'STOP')
        self.drive(lambda:self.mode=='I' and self.c.pending is None)
        self.c.reset_connection()
        self.assertFalse(self.c.tonic_hold_supported)

    def test_rejected_arm_never_sends_run(self):
        self.send('SENS,2000,1,-406455,0,97,-68,7,0,0,0')
        self.drive(lambda:self.c.latest_sensor is not None)
        self.reject_arm=True
        self.c.run('P',DEFAULTS['P'],15,10000)
        self.drive(lambda:'ARM 10000' in self.commands and self.c.pending is None)
        self.assertFalse(any(v.startswith('RUN ') for v in self.commands))
        self.assertEqual(self.mode,'I')


if __name__=='__main__':unittest.main()
