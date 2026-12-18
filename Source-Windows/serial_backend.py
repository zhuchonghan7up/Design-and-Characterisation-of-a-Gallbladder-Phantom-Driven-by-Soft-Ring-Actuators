"""Python serial backend: every open, read, write and close happens on one worker thread."""
import queue
import sys
import threading
import time

import serial
from serial.tools import list_ports

from protocol import validate_command


def available_ports():
    # pySerial's port objects sort naturally, so COM2 comes before COM10.
    ports = sorted(list_ports.comports(), key=lambda port: (port.vid is None, port))
    return [{'device': port.device,
             'description': port.description or 'Serial port'} for port in ports]


class SerialBackend:
    def __init__(self, emit, factory=serial.Serial, lease_seconds=4.0):
        self.emit = emit
        self.factory = factory
        self.lease_seconds = lease_seconds
        self.requests = queue.Queue(maxsize=64)
        self.stopping = threading.Event()
        self.connection = None
        self.last_heartbeat = 0.0
        self.thread = threading.Thread(target=self._loop, name='Mega serial', daemon=True)
        self.thread.start()

    def submit(self, request_id, action, payload=None):
        if self.stopping.is_set():
            self._reply(request_id, error='Serial backend is closing.')
            return
        try:
            self.requests.put_nowait((request_id, action, payload))
        except queue.Full:
            self._reply(request_id, error='Serial command queue is full.')

    def _reply(self, request_id, result=None, error=None):
        self.emit({'type': 'reply', 'id': request_id, 'result': result, 'error': error})

    def _close(self):
        connection, self.connection = self.connection, None
        if connection is None:
            return True
        try:
            return connection.write(b'STOP\n') == len(b'STOP\n')
        except OSError:
            return False  # The Mega's own 5 s watchdog still applies.
        finally:
            try:
                connection.close()
            except OSError:
                pass  # Removing a USB device must not terminate the worker.

    def _execute(self, request_id, action, payload):
        try:
            if action == 'open':
                if self.connection is not None:
                    raise ValueError('A serial port is already open.')
                device=payload['device'] if isinstance(payload,dict) else payload
                baud=payload['baudrate'] if isinstance(payload,dict) else 9600
                if baud != 9600:raise ValueError('Unsupported baud rate.')
                options = dict(port=device, baudrate=baud, bytesize=8,
                               parity='N', stopbits=1, timeout=0.05,
                               write_timeout=0.5, xonxoff=False, rtscts=False, dsrdtr=False)
                # Windows opens COM ports exclusively. Request the explicit lock only on POSIX.
                if sys.platform != 'win32':
                    options['exclusive'] = True
                self.connection = self.factory(**options)
                self.last_heartbeat = time.monotonic()
            elif action == 'write':
                text = validate_command(payload)
                if self.connection is None:
                    raise ValueError('Serial port is disconnected.')
                data = (text + '\n').encode('ascii')
                if self.connection.write(data) != len(data):
                    raise serial.SerialTimeoutException('Incomplete serial write.')
                self.last_heartbeat = time.monotonic()
            elif action == 'close':
                if not self._close():
                    raise serial.SerialException('Port closed before STOP could be sent; the Mega watchdog still applies.')
            else:
                raise ValueError('Unknown backend action.')
            self._reply(request_id, True)
        except (OSError, serial.SerialException) as error:
            self._close()
            self._reply(request_id, error=str(error))
            self.emit({'type': 'disconnected', 'error': str(error)})
        except (ValueError, TypeError) as error:
            self._reply(request_id, error=str(error))

    def _loop(self):
        try:
            while not self.stopping.is_set():
                try:
                    item = self.requests.get(timeout=0.01 if self.connection else 0.05)
                except queue.Empty:
                    item = None
                if self.stopping.is_set():
                    if item:
                        self._reply(item[0], error='Serial backend is closing.')
                    break
                if item:
                    self._execute(*item)
                if self.connection is not None:
                    try:
                        data = self.connection.read(min(self.connection.in_waiting, 4096) or 1)
                        if data:
                            self.emit({'type': 'data', 'bytes': list(data)})
                        # The backend never sends keep-alives on its own: if the UI stops responding, the outputs must stop.
                        if time.monotonic() - self.last_heartbeat > self.lease_seconds:
                            stop_sent = self._close()
                            detail = 'STOP sent.' if stop_sent else 'STOP could not be sent; the Mega watchdog still applies.'
                            self.emit({'type': 'disconnected', 'error': f'UI heartbeat expired; {detail}'})
                    except (OSError, serial.SerialException) as error:
                        self._close()
                        self.emit({'type': 'disconnected', 'error': str(error)})
        finally:
            self._close()
            while not self.requests.empty():
                request_id, _, _ = self.requests.get_nowait()
                self._reply(request_id, error='Serial backend is closing.')

    def shutdown(self):
        self.stopping.set()
        self.thread.join(timeout=2)
        return not self.thread.is_alive()
