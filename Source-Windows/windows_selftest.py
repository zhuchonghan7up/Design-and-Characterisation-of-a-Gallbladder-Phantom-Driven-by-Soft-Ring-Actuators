"""Exercise the packaged Windows UI without opening a COM port or writing user settings."""
import csv
import json
from pathlib import Path
import os
import tempfile

from PySide6.QtCore import QSettings, QCoreApplication, QEvent, Qt
from PySide6.QtGui import QImage
from storage import SettingsStore
from sensors import parse_sensor_line
from protocol import DEFAULTS, run_command


def verify_window(app, MainWindow, renderer):
    with tempfile.TemporaryDirectory(prefix='phantom-check-') as temp:
        settings = QSettings(str(Path(temp)/'临时配置.ini'), QSettings.IniFormat)
        win = MainWindow(store=SettingsStore(settings), load_3d=renderer != 'off')
        win.timer.stop()
        win.controller.timer.stop()
        win.setAttribute(Qt.WA_DontShowOnScreen)
        win.resize(1480, 990)
        win.show()
        app.processEvents()
        screenshots = os.environ.get("PHANTOM_TEST_IMAGES")
        def snap(widget, name):
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            app.processEvents()
            picture = widget.grab()
            assert not picture.isNull()
            if screenshots:
                folder = Path(screenshots).resolve()
                folder.mkdir(parents=True, exist_ok=True)
                assert picture.save(str(folder / (name + '.png')))
                if win.viewer is not None:
                    assert win.viewer.grabFramebuffer().save(str(folder / (name + '_3D.png')))
        try:
            assert not win.controller.connected and not win.start_button.isEnabled()
            snap(win, "Control_EN")
            triangles = 0
            if win.viewer is not None:
                view = win.viewer
                assert view.isValid() and view.gl and not view.render_error, view.render_error
                assert len(win.assembly.parts) == 169
                triangles = sum(len(p.indices)//3 for p in win.assembly.parts)
                assert triangles == 475668
                original = view.grabFramebuffer().convertToFormat(QImage.Format_RGB32)
                assert not original.isNull()
                view.orbit(26, 14)
                app.processEvents()
                assert original != view.grabFramebuffer().convertToFormat(QImage.Format_RGB32)
                view.set_view('Front')
            for mode in 'PSGN':
                win.mode_buttons[mode].click()
                app.processEvents()
                assert win.selected == mode
                assert run_command(mode, win.settings[mode]) == run_command(mode, DEFAULTS[mode])
            win.select_mode('S')
            win.language_combo.setCurrentIndex(1)
            app.processEvents()
            assert win.start_button.text() == '开始 / 应用'
            snap(win, 'Control_ZH')
            # Synthetic in-memory telemetry only, in a temporary folder.
            hub = win.sensor_hub
            logfile = Path(temp)/'模拟采集.csv'
            hub.start_recording(logfile)
            for i in range(1, 11):
                hub.accept(parse_sensor_line(f'SENS,{i*200},{i},-406000,{i*1234},100,{i*71},7,0,0,0'))
            hub.stop_recording()
            with logfile.open(encoding='utf-8-sig', newline='') as fp:
                data = list(csv.DictReader(fp))
            assert len(data) == 10 and float(data[-1]['mass_g']) == 12.34
            assert float(data[-1]['pressure_kpa']) == 0.71
            assert not win.controller.connected and not win.start_button.isEnabled()
            print(json.dumps(dict(window='ok', renderer=renderer, triangles=triangles,
                                  protocols='PSGN', languages=['en','zh'], csv_rows=len(data),
                                  hardware_opened=False)), flush=True)
            return 0
        finally:
            win.close()
            win.deleteLater()
            app.processEvents()
