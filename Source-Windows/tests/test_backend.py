"""No hardware needed: an in-memory virtual serial port simulates the Mega (works on Windows, macOS and Linux)."""
from pathlib import Path
import queue
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from protocol import DEFAULTS, run_command, validate, validate_command
from serial_backend import SerialBackend
from virtual_serial import VirtualLink


class ProtocolTests(unittest.TestCase):
    def test_all_modes_and_commands(self):
        for mode, values in DEFAULTS.items():
            with self.subTest(mode=mode):
                self.assertEqual(validate(mode, values, 15), values)
                self.assertTrue(run_command(mode, values).startswith('RUN '+mode+' '))

    def test_reject_invalid_and_injected_commands(self):
        for text in ['STOP\nRUN P 80', 'STOP\r', 'RUN X 1 0', 'RUN P 999 1 2 3 4 5 6 0',
                     'RUN N 0 80 1000 1000 80 1000 1000 80 1000 1000 80 1000 1000 15',
                     'RUN P nan 1000 2000 0 500 1000 1500 15', 'DELETE', 'PING extra',
                     'RUN P ٨٠ 1000 2000 0 500 1000 1500 15']:
            with self.subTest(command=text):
                self.assertRaises(ValueError, validate_command, text)

    def test_boundaries(self):
        for mode, values in DEFAULTS.items():
            for index in range(len(values)):
                bad = list(values)
                bad[index] = -1
                with self.subTest(mode=mode, index=index):
                    self.assertRaises(ValueError, validate, mode, bad)
        for mask in (0, 1, 15):
            with self.subTest(mask=mask):
                values = [120, 1000, 2000, 0, 500, 1000, 1500]
                self.assertEqual(validate('P', values, mask), values)
                values[0] = 121
                self.assertRaises(ValueError, validate, 'P', values, mask)
        self.assertRaises(ValueError, validate, 'P', [True,1000,2000,0,500,1000,1500], 0)


class SerialIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.link = VirtualLink()
        self.events = queue.Queue()
        self.backend = SerialBackend(self.events.put, factory=self.link, lease_seconds=0.6)
        self.backend.submit('open', 'open', 'COM9')
        self.assertFalse(self.reply('open')['error'])
        # 9600 8N1, no flow control; exclusive is set only on POSIX.
        self.assertEqual({k: self.link.options[k] for k in ('port', 'baudrate', 'bytesize', 'parity', 'stopbits')},
                         dict(port='COM9', baudrate=9600, bytesize=8, parity='N', stopbits=1))
        self.assertEqual('exclusive' in self.link.options, sys.platform != 'win32')

    def tearDown(self):
        self.assertTrue(self.backend.shutdown())

    def reply(self, request_id):
        deadline = time.monotonic()+2
        while time.monotonic()<deadline:
            packet = self.events.get(timeout=2)
            if packet.get('id') == request_id:
                return packet
        self.fail('No API reply')

    def read_wire(self, timeout=1):
        return self.link.read(timeout)

    def test_command_bytes_and_mega_status(self):
        command = run_command('N', DEFAULTS['N'])
        self.backend.submit('run', 'write', command)
        self.assertFalse(self.reply('run')['error'])
        self.assertEqual(self.read_wire(), (command+'\n').encode())
        status = b'FIRMWARE PUMP_UI_3\nSTATE,N,0,80,0,0,0,108,0,0,0,25,15\n'
        self.link.write(status)
        actual = b''
        while len(actual)<len(status):
            packet = self.events.get(timeout=2)
            if packet['type']=='data':
                actual += bytes(packet['bytes'])
        self.assertEqual(actual, status)

    def test_invalid_command_never_reaches_device(self):
        self.backend.submit('invalid', 'write', 'STOP\nRUN P 80')
        self.assertTrue(self.reply('invalid')['error'])
        self.assertEqual(self.read_wire(timeout=0.1), b'')

    def test_close_and_shutdown_send_stop(self):
        self.backend.submit('close', 'close')
        self.assertFalse(self.reply('close')['error'])
        self.assertEqual(self.read_wire(), b'STOP\n')
        self.backend.submit('late', 'write', 'KEEPALIVE')
        self.assertTrue(self.reply('late')['error'])

    def test_shutdown_sends_stop(self):
        self.assertTrue(self.backend.shutdown())
        self.assertEqual(self.read_wire(), b'STOP\n')

    def test_ui_heartbeat_expiry(self):
        packet = self.events.get(timeout=2)
        self.assertEqual(packet['type'], 'disconnected')
        self.assertIn('heartbeat', packet['error'])
        self.assertEqual(self.read_wire(), b'STOP\n')

    def test_keepalive_extends_lease(self):
        for index in range(4):
            time.sleep(0.2)
            self.backend.submit(str(index), 'write', 'KEEPALIVE')
            self.assertFalse(self.reply(str(index))['error'])
            self.assertEqual(self.read_wire(), b'KEEPALIVE\n')
        self.assertIsNotNone(self.backend.connection)


if __name__ == '__main__':
    unittest.main()
