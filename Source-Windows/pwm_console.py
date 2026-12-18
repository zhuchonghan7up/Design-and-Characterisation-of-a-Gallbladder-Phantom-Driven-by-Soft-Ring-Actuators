"""PWM console for bench calibration (no Qt, no 3D view).

Sends single fixed PWM levels to the Mega with the same firmware protocol as the GUI,
keeps the link alive, and switches everything off on exit.

Commands typed at the prompt:
  1 120      R1 only at target PWM 120 (channels 1-4)
  all 77     all four rings at target PWM 77
  0 / stop   all outputs off
  q          stop and quit
Target PWM is the corrected command (voltage correction on, as in the thesis tests); limit 0-120.
"""
import sys
import threading
import time

import serial

from serial_backend import available_ports

MAX_PWM = 120
HOLD_MS = 600000  # 10 min per command; the firmware limit. Re-type the command to restart the hold.


def pick_port():
    ports = available_ports()
    if sys.platform != 'win32':
        preferred = [port for port in ports if any(
            name in port['device'] for name in ('usbmodem', 'usbserial', 'wchusb'))]
        ports = preferred or ports
    if not ports:
        sys.exit('No serial port found. Plug in the Arduino Mega and try again.')
    if len(ports) == 1:
        return ports[0]['device']
    for index, port in enumerate(ports):
        print(f"  [{index}] {port['device']} - {port['description']}")
    while True:
        try:
            index = int(input('Choose port number: '))
        except ValueError:
            index = -1
        if 0 <= index < len(ports):
            return ports[index]['device']
        print(f'Enter a number from 0 to {len(ports) - 1}.')


def build(channel, pwm):
    if not 0 <= pwm <= MAX_PWM:
        raise ValueError(f'PWM must be 0-{MAX_PWM}.')
    if pwm == 0:
        return 'STOP'
    if channel == 'all':
        return f'RUN S {pwm} {pwm} {pwm} 0 {HOLD_MS} 0 15'
    ch = int(channel)
    if ch not in (1, 2, 3, 4):
        raise ValueError('Channel must be 1-4 or all.')
    tube = ' '.join(f'{pwm} {HOLD_MS} 0' for _ in range(4))
    return f'RUN N {1 << (ch - 1)} {tube} 15'


def run_console(link):
    stopping = threading.Event()
    write_lock = threading.Lock()

    def write(data, *, final_stop=False):
        with write_lock:
            if stopping.is_set() and not final_stop:
                return False
            if link.write(data) != len(data):
                raise serial.SerialTimeoutException('Incomplete serial write.')
            return True

    def disconnected(error):
        if not stopping.is_set():
            print(f'\nSerial connection lost: {error} (press Enter to close)', file=sys.stderr)
            stopping.set()

    def reader():
        while not stopping.is_set():
            try:
                line = link.readline().decode(errors='replace').strip()
            except OSError as error:
                disconnected(error)
                return
            if line and not line.startswith(('SENS,', 'STATE,')):
                print(f'  < {line}')

    def keepalive():
        while not stopping.is_set():
            try:
                write(b'KEEPALIVE\n')
            except OSError as error:
                disconnected(error)
                return
            stopping.wait(1.0)

    reader_thread = threading.Thread(target=reader, daemon=True)
    keepalive_thread = threading.Thread(target=keepalive, daemon=True)
    try:
        reader_thread.start()
        if stopping.wait(3.0) or not write(b'PING\n'):
            return
        keepalive_thread.start()
        print(__doc__.split('Commands typed at the prompt:')[1])
        while not stopping.is_set():
            text = input('> ').strip().lower()
            if not text:
                continue
            if text in ('q', 'quit', 'exit'):
                break
            try:
                if text in ('0', 'stop'):
                    cmd = 'STOP'
                else:
                    channel, pwm = text.split()
                    cmd = build(channel, int(pwm))
            except ValueError as error:
                print(f'  ! {error}  (example: "1 120", "all 77", "stop")')
                continue
            if write((cmd + '\n').encode('ascii')):
                print(f'  > {cmd}')
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        stopping.set()
        try:
            write(b'STOP\n', final_stop=True)
        except OSError as error:
            print(f'Unable to send STOP: {error}. The Mega watchdog still applies.', file=sys.stderr)
        else:
            time.sleep(0.5)
            print('STOP sent.')
        if reader_thread.ident is not None:
            reader_thread.join(timeout=0.5)
        if keepalive_thread.ident is not None:
            keepalive_thread.join(timeout=0.5)


def main():
    try:
        port = pick_port()
        print(f'Opening {port} ... (the Mega restarts; wait about 3 s)')
        with serial.Serial(port, 9600, timeout=0.2, write_timeout=0.5) as link:
            run_console(link)
        print('Port closed.')
    except (KeyboardInterrupt, EOFError):
        return 0
    except OSError as error:
        print(f'Serial error: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
