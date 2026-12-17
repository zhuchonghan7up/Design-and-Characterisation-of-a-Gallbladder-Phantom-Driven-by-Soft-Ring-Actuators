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
import sys, time, threading, glob
import serial
from serial.tools import list_ports

MAX_PWM = 120
HOLD_MS = 600000  # 10 min per command; the firmware limit. Re-type the command to restart the hold.


def pick_port():
    ports = [p.device for p in list_ports.comports()
             if 'usbmodem' in p.device or 'usbserial' in p.device or 'wchusb' in p.device]
    if not ports:
        ports = [p.device for p in list_ports.comports()]
    if not ports:
        sys.exit('No serial port found. Plug in the Arduino Mega and try again.')
    if len(ports) == 1:
        return ports[0]
    for i, p in enumerate(ports):
        print(f'  [{i}] {p}')
    return ports[int(input('Choose port number: '))]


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


def main():
    port = pick_port()
    print(f'Opening {port} ... (the Mega restarts; wait about 3 s)')
    link = serial.Serial(port, 9600, timeout=0.2)
    alive = True

    def reader():
        while alive:
            try:
                line = link.readline().decode(errors='replace').strip()
            except Exception:
                break
            if line and not line.startswith(('SENS,', 'STATE,')):
                print(f'  < {line}')

    def keepalive():
        while alive:
            try:
                link.write(b'KEEPALIVE\n')
            except Exception:
                break
            time.sleep(1.0)

    threading.Thread(target=reader, daemon=True).start()
    time.sleep(3.0)
    link.write(b'PING\n')
    threading.Thread(target=keepalive, daemon=True).start()
    print(__doc__.split('Commands typed at the prompt:')[1])
    try:
        while True:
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
            link.write((cmd + '\n').encode())
            print(f'  > {cmd}')
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        link.write(b'STOP\n')
        time.sleep(0.5)
        alive = False
        link.close()
        print('All outputs OFF. Port closed.')


if __name__ == '__main__':
    main()
