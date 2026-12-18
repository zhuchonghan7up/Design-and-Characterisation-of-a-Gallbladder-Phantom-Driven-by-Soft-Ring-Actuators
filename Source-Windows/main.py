"""Program entry point. Start reading here, then window.py; the 3D maths can wait until last.
Run: python main.py. When hardware is connected, the model animation follows the Mega's reported state.
Self-check (no window, no hardware): python main.py --check-install
"""
import os
import subprocess
import sys
from pathlib import Path
from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QSurfaceFormat, QIcon
from protocol import VERSION
from theme import apply_theme

ROOT = Path(__file__).resolve().parent


def check_install():
    """Check that dependencies, resources and firmware are present; print one line of JSON."""
    import json
    import numpy
    import serial
    from serial.tools import list_ports
    from PySide6 import __version__ as qtversion
    from protocol import MAX_TARGET_PWM
    for name in ('Learning_Guide.html', 'User_Guide.html', 'Release_Notes.html', 'assets/app-icon.png'):
        assert (ROOT / name).is_file(), name
    from i18n import tr, language
    from sensors import SensorSettings, parse_sensor_line
    assert language.code == 'en' and tr('去皮 / Tare') == 'Tare'
    assert (ROOT/'assets/GallbladderDT.glb').read_bytes()[:4] == b'glTF'
    for name in ('PumpControlMega.ino', 'Calibration.h', 'SensorCore.h', 'HX711Reader.h'):
        assert (ROOT/'firmware/PumpControlMega'/name).is_file()
    # Explicit UTF-8: Chinese-locale Windows defaults to GBK, which would misread the files or raise UnicodeDecodeError.
    mapping = json.loads((ROOT/'assets/tube-mapping.json').read_text(encoding='utf-8'))
    assert [c['pin'] for c in mapping['channels']] == [5, 6, 7, 8]
    sketch = (ROOT/'firmware/PumpControlMega/PumpControlMega.ino').read_text(encoding='utf-8')
    assert 'PINS[4] = {5, 6, 7, 8}' in sketch
    assert all('CAPS,' + name + '_HOLD' in sketch for name in
               ('TONIC', 'PERISTALTIC', 'PROGRESSIVE', 'INDIVIDUAL'))
    assert parse_sensor_line('SENS,100,1,-406455,0,97,-68,7,0,0,0')['mass_g'] == 0
    print(json.dumps(dict(ok=True, version=VERSION, platform=sys.platform,
                          sensor_command=SensorSettings().command(),
                          clock_pin=22, data_pin=24, pressure_pin='A0', baudrate=9600,
                          tube_pins=[5, 6, 7, 8], hardware_opened=False,
                          numpy=numpy.__version__, qt=qtversion, pyserial=serial.VERSION,
                          maximum_pwm=MAX_TARGET_PWM)), flush=True)
    return 0


def configure_qt(renderer):
    """Select the Qt OpenGL provider before the first QApplication exists."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PhantomLab.GallbladderNativePython")
        if renderer != "off":
            software = renderer == "software"
            QCoreApplication.setAttribute(Qt.AA_UseSoftwareOpenGL if software else Qt.AA_UseDesktopOpenGL)
    if renderer != "off":
        from viewer import surface_format
        QSurfaceFormat.setDefaultFormat(surface_format())


def probe(renderer):
    # Isolate driver failures from the control process. Never initialize the serial controller here.
    command = [sys.executable]
    if not getattr(sys, "frozen", False):
        command.append(str(Path(__file__).resolve()))
    command += ['--probe-native-gl', renderer]
    try:
        return subprocess.run(command, creationflags=subprocess.CREATE_NO_WINDOW,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=12).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def choose_renderer():
    if '--no-3d' in sys.argv:
        return 'off'
    software = '--software-3d' in sys.argv or os.environ.get('PHANTOM_SOFTWARE_3D') == '1'
    if sys.platform != 'win32':
        return 'software' if software else 'native'
    if not software and probe('native'):
        return 'native'
    if probe('software'):
        return 'software'
    return 'off'


def main():
    if '--pwm-console' in sys.argv:
        if getattr(sys, 'frozen', False) and sys.stdin is None:
            tool = Path(sys.executable).with_name('Phantom Tools.exe')
            return subprocess.call([str(tool), '--pwm-console'], creationflags=subprocess.CREATE_NEW_CONSOLE)
        from pwm_console import main as console_main
        return console_main()
    if '--check-install' in sys.argv:
        return check_install()
    if '--probe-native-gl' in sys.argv:
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
        configure_qt(sys.argv[-1])
        app = QApplication([sys.argv[0]])
        from viewer import probe_native_gl
        return 0 if probe_native_gl() else 2
    if Path(sys.executable).stem.lower() == 'phantom tools' and len(sys.argv) == 1:
        return check_install()
    renderer = choose_renderer()
    configure_qt(renderer)
    app = QApplication([sys.argv[0]])
    app.setOrganizationName('PhantomLab')
    app.setApplicationName('GallbladderNativePython')
    app.setWindowIcon(QIcon(str(ROOT/'assets/app-icon.png')))
    apply_theme(app)
    from window import MainWindow
    if '--test-window' in sys.argv:
        from windows_selftest import verify_window
        return verify_window(app, MainWindow, renderer)
    window = MainWindow(load_3d=renderer != 'off')
    window.showMaximized()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
