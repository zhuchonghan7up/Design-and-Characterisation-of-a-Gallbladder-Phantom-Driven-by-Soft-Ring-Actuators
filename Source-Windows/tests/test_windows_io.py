"""Exercise Windows-facing I/O paths without opening a physical serial port."""
import io
import queue
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QSettings
from serial import SerialException
from serial.tools.list_ports_common import ListPortInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from protocol import DEFAULTS
from pwm_console import build, pick_port, run_console
from serial_backend import SerialBackend, available_ports
from storage import SettingsStore


class SerialPortTests(unittest.TestCase):
    def test_windows_port_labels_and_natural_order(self):
        com2 = ListPortInfo('COM2')
        com2.vid = 0x2341
        com2.description = 'Arduino Mega'
        com10 = ListPortInfo('COM10')
        com10.vid = 0x2341
        com10.description = None
        bluetooth = ListPortInfo('COM1')
        bluetooth.description = 'Bluetooth'
        with patch('serial_backend.list_ports.comports', return_value=[com10, bluetooth, com2]):
            self.assertEqual(available_ports(), [
                {'device': 'COM2', 'description': 'Arduino Mega'},
                {'device': 'COM10', 'description': 'Serial port'},
                {'device': 'COM1', 'description': 'Bluetooth'},
            ])
            with patch('pwm_console.sys.platform', 'win32'), redirect_stdout(io.StringIO()):
                with patch('builtins.input', side_effect=['-1', 'not a number', '1']):
                    self.assertEqual(pick_port(), 'COM10')

    def test_backend_recovers_if_unplug_prevents_stop_and_close(self):
        class UnpluggedPort:
            in_waiting = 0

            def read(self, size):
                time.sleep(0.01)
                return b''

            def write(self, data):
                raise SerialException('device removed')

            def close(self):
                raise OSError('device removed')

        events = queue.Queue()
        backend = SerialBackend(events.put, factory=lambda **options: UnpluggedPort())
        self.addCleanup(backend.shutdown)
        backend.submit('open', 'open', 'COM10')
        self.assertIsNone(events.get(timeout=2)['error'])
        backend.submit('close', 'close')
        self.assertIn('STOP could be sent', events.get(timeout=2)['error'])
        self.assertEqual(events.get(timeout=2)['type'], 'disconnected')
        backend.submit('reopen', 'open', 'COM10')
        self.assertIsNone(events.get(timeout=2)['error'])

    def test_console_preserves_pwm_commands_and_sends_stop_on_quit(self):
        class RecordingPort:
            def __init__(self):
                self.commands = []

            def readline(self):
                time.sleep(0.01)
                return b''

            def write(self, data):
                self.commands.append(data)
                return len(data)

        port = RecordingPort()
        with redirect_stdout(io.StringIO()), patch('builtins.input', side_effect=['all 77', 'q']):
            run_console(port)
        self.assertEqual(port.commands[0], b'PING\n')
        self.assertEqual(port.commands[-1], b'STOP\n')
        self.assertIn(b'RUN S 77 77 77 0 600000 0 15\n', port.commands)
        self.assertEqual(build('2', 120), 'RUN N 2 120 600000 0 120 600000 0 120 600000 0 120 600000 0 15')
        with self.assertRaises(ValueError):
            build('all', 121)


class SettingsPathTests(unittest.TestCase):
    def test_settings_round_trip_in_a_non_ascii_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '胆囊 仿体' / '用户设置.ini'
            path.parent.mkdir()
            settings = SettingsStore(QSettings(str(path), QSettings.IniFormat))
            settings.save('N', DEFAULTS, True)
            settings.save_language('zh')
            self.assertTrue(path.is_file())
            restored = SettingsStore(QSettings(str(path), QSettings.IniFormat))
            selected, params, locked = restored.load()
            self.assertEqual((selected, params, locked), ('N', DEFAULTS, True))
            self.assertEqual(restored.language(), 'zh')
