"""Program entry point. Start reading here, then window.py; the 3D maths can wait until last.
Run: python main.py. When hardware is connected, the model animation follows the Mega's reported state.
Self-check (no window, no hardware): python main.py --check-install
"""
import sys
from pathlib import Path
from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QSurfaceFormat, QIcon
from protocol import VERSION
from theme import apply_theme
from viewer import surface_format

ROOT = Path(__file__).resolve().parent


def check_install():
    """Check that dependencies, resources and firmware are present; print one line of JSON."""
    import json
    import numpy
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
                          numpy=numpy.__version__)), flush=True)
    return 0


def prepare_windows():
    """Windows-only settings; must be called before QApplication is created."""
    import ctypes
    # Show this program's icon in its own taskbar group instead of python.exe.
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('PhantomLab.GallbladderNativePython')
    # Always use the graphics driver's opengl32.dll. native_gl calls the same DLL through ctypes;
    # if Qt fell back to software rendering (opengl32sw.dll), the two would use different OpenGL implementations.
    QCoreApplication.setAttribute(Qt.AA_UseDesktopOpenGL)


def prepare_macos_plugins():
    """Let Qt discover plug-ins when Finder marks the contents of .venv as hidden."""
    import atexit
    import stat
    import tempfile
    from PySide6.QtCore import QLibraryInfo

    plugins = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath))
    cocoa = plugins / 'platforms' / 'libqcocoa.dylib'
    if not cocoa.is_file() or not (cocoa.stat().st_flags & stat.UF_HIDDEN):
        return

    # Qt skips hidden files. Keep the signed libraries in place and expose visible
    # links for this run, including the offscreen platform and image readers.
    links = tempfile.TemporaryDirectory(prefix='phantom-qt-')
    atexit.register(links.cleanup)
    for plugin in plugins.glob('*/*.dylib'):
        folder = Path(links.name) / plugin.parent.name
        folder.mkdir(exist_ok=True)
        (folder / plugin.name).symlink_to(plugin)
    QCoreApplication.addLibraryPath(links.name)


def main():
    if '--check-install' in sys.argv:
        return check_install()
    if sys.platform == 'win32':
        prepare_windows()
    elif sys.platform == 'darwin':
        prepare_macos_plugins()
    load_3d = '--no-3d' not in sys.argv
    # The OpenGL format must be set before QApplication is created.
    if load_3d:
        QSurfaceFormat.setDefaultFormat(surface_format())
    app = QApplication(sys.argv)
    app.setOrganizationName('PhantomLab')
    app.setApplicationName('GallbladderNativePython')  # Settings location: Windows registry HKCU\Software\PhantomLab; macOS ~/Library/Preferences
    app.setWindowIcon(QIcon(str(ROOT/'assets/app-icon.png')))
    apply_theme(app)
    from window import MainWindow
    window = MainWindow(load_3d=load_3d)
    window.showMaximized()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
