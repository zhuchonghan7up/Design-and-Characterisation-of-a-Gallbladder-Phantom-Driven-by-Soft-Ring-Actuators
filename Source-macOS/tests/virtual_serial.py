"""In-memory serial port for tests: replaces the Mac/Linux-only pseudo-terminal (pty) and also works on Windows.

VirtualLink has two ends:
- Program end: pass link as the factory to SerialBackend / Controller; the backend calls write / read / in_waiting / close as usual;
- Mega end: test code calls link.write() to simulate firmware replies and link.read() to take the bytes the program sent.
The backend thread follows the same code path as with real pyserial; the bytes just never pass through an OS driver.
"""
import threading
import time
import serial


class VirtualLink:
    def __init__(self):
        self.lock = threading.Condition()
        self.to_mega = bytearray()   # program → Mega
        self.to_host = bytearray()   # Mega → program
        self.options = None          # options from the last port open, so tests can assert 9600 8N1

    def __call__(self, **options):
        """Acts as the serial.Serial factory."""
        self.options = options
        return _HostPort(self, options.get('timeout') or 0)

    # ---- Mega end ----
    def write(self, data):
        with self.lock:
            self.to_host += data.encode() if isinstance(data, str) else data
            self.lock.notify_all()

    def read(self, timeout=1.0):
        """Wait up to timeout seconds and take all bytes the program has sent."""
        deadline = time.monotonic()+timeout
        with self.lock:
            while not self.to_mega and self.lock.wait(max(0, deadline-time.monotonic())):
                pass
            data, self.to_mega[:] = bytes(self.to_mega), b''
            return data


class _HostPort:
    """Program-end port: implements only the pyserial interface that SerialBackend uses."""
    def __init__(self, link, timeout):
        self.link, self.timeout, self.is_open = link, timeout, True

    def _check(self):
        if not self.is_open:
            raise serial.SerialException('Port is closed.')

    @property
    def in_waiting(self):
        self._check()
        return len(self.link.to_host)

    def write(self, data):
        self._check()
        with self.link.lock:
            self.link.to_mega += data
            self.link.lock.notify_all()
        return len(data)

    def read(self, size=1):
        self._check()
        deadline = time.monotonic()+self.timeout
        with self.link.lock:
            while not self.link.to_host and self.link.lock.wait(max(0, deadline-time.monotonic())):
                pass
            data = bytes(self.link.to_host[:size])
            del self.link.to_host[:size]
            return data

    def close(self):
        self.is_open = False
