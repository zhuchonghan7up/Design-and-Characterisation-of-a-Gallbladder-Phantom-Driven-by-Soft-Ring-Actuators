"""Check the Qt controller's handshake, run acknowledgement, stop and disconnect through a virtual serial port.
No device is connected; works on Windows, macOS and Linux.
"""
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import sys
import time
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from controller import Controller
from protocol import DEFAULTS
from virtual_serial import VirtualLink


class ControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.link=VirtualLink()
        self.c=Controller(factory=self.link)
        self.errors=[]
        self.states=[]
        self.commands=[]
        self.buffer=b''
        self.c.error.connect(self.errors.append)
        self.c.state.connect(self.states.append)
        self.c.connect_port('COM9')

    def tearDown(self):
        self.c.shutdown()
        self.c.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)

    def spin_until(self,condition,timeout=4,respond=True):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            self.app.processEvents()
            self.buffer+=self.link.read(0)
            while b'\n' in self.buffer:
                line,self.buffer=self.buffer.split(b'\n',1)
                cmd=line.decode().strip()
                self.commands.append(cmd)
                if respond:
                    if cmd=='PING':
                        self.link.write(b'FIRMWARE PUMP_UI_3\nPONG\n')
                    elif cmd.startswith('RUN '):
                        self.link.write(b'OK,RUN,P\nSTATE,P,0,80,0,0,80,108,0,0,108,50,15\n')
                    elif cmd=='STOP':
                        self.link.write(b'OK,STOP\nSTATE,I,0,0,0,0,0,0,0,0,0,0,0\n')
            if condition():return
            time.sleep(.005)
        self.fail('Timed out: '+repr(self.commands)+' '+repr(self.errors))

    def test_full_handshake_run_and_stop(self):
        self.spin_until(lambda:self.c.ready)
        self.assertEqual(self.commands[:2],['STOP','PING'])
        self.assertEqual(self.c.version,3)
        self.c.run('P',DEFAULTS['P'],15)
        self.spin_until(lambda:self.c.pending is None and any(s and s['mode']=='P' for s in self.states))
        self.assertIn('RUN P 77 1000 2000 0 500 1000 1500 15',self.commands)
        self.c.stop()
        self.spin_until(lambda:self.c.pending is None and self.states[-1]['mode']=='I')
        self.c.disconnect()
        self.spin_until(lambda:not self.c.connected)
        self.assertFalse(self.errors)

    def test_no_status_requests_stop_and_disconnect(self):
        self.spin_until(lambda:self.c.ready)
        self.c.last_state=time.monotonic()-4.1
        self.c.tick()
        self.spin_until(lambda:not self.c.connected)
        self.assertTrue(any('No Mega status' in e for e in self.errors))
        self.assertGreaterEqual(self.commands.count('STOP'),2)

    def test_incompatible_firmware_never_enables_start(self):
        self.spin_until(lambda:self.c.connected,respond=False)
        self.link.write(b'FIRMWARE OTHER\n')
        self.spin_until(lambda:not self.c.connected,respond=False)
        self.assertFalse(self.c.ready)
        self.assertTrue(any('Incompatible' in e for e in self.errors))

    def test_missing_ack_stops_connection(self):
        self.spin_until(lambda:self.c.ready)
        self.c.run('P',DEFAULTS['P'],15)
        self.c.pending_at=time.monotonic()-3.1
        self.c.tick()
        self.spin_until(lambda:not self.c.connected,respond=False)
        self.assertTrue(any('acknowledgement' in e for e in self.errors))


if __name__=='__main__':unittest.main()
