"""Build the standalone, double-clickable Phantom Gallbladder Control v1.0.app on macOS (no Python needed to run it).

Usage: double-click Build App.command, or in Terminal:
      .venv/bin/python -m pip install -r requirements-build.txt
      .venv/bin/python build_macos.py
Output: <NAME>.app next to the Source folder. PyInstaller cannot cross-compile, so this must run on a Mac.
"""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

from protocol import VERSION

ROOT = Path(__file__).resolve().parent
NAME = f'Phantom Gallbladder Control v{VERSION}'
BUNDLE_ID = 'com.phantomlab.gallbladdercontrol'


def main():
    if sys.platform != 'darwin':
        raise SystemExit('Run this script on macOS.')
    # Build and self-test in a local temporary folder, then replace the output in one step: building inside a synced folder (OneDrive/iCloud) can hit file locks.
    stage = Path(tempfile.mkdtemp(prefix='phantom-mac-build-'))
    data = [ROOT/'assets', ROOT/'firmware', ROOT/'licenses']
    docs = [*ROOT.glob('*.html'), *ROOT.glob('*.md'), ROOT/'LICENSE']
    command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
               '--windowed', '--onedir', '--name', NAME,
               '--icon', str(ROOT/'assets/app-icon.icns'),
               '--osx-bundle-identifier', BUNDLE_ID,
               '--exclude-module', 'PySide6.QtWebEngineCore',
               '--exclude-module', 'PySide6.QtWebChannel',
               '--distpath', str(stage/'dist'), '--workpath', str(stage/'build'),
               '--specpath', str(stage)]
    # --add-data takes "source:destination"; macOS separates them with a colon (os.pathsep).
    command += [arg for path in data for arg in ('--add-data', f'{path}{os.pathsep}{path.name}')]
    command += [arg for path in docs for arg in ('--add-data', f'{path}{os.pathsep}.')]
    command.append(str(ROOT/'main.py'))
    subprocess.run(command, cwd=ROOT, check=True,
                   env=dict(os.environ, PYINSTALLER_CONFIG_DIR=str(stage/'cache')))
    built = stage/'dist'/f'{NAME}.app'
    # Smoke test: the packaged program can find all its resources and dependencies.
    subprocess.run([str(built/'Contents'/'MacOS'/NAME), '--check-install'], check=True)
    target = ROOT.parent/f'{NAME}.app'
    try:
        if target.exists():
            shutil.rmtree(target)
    except OSError as error:
        raise SystemExit(f'Cannot replace {target}: {error}\n'
                         'Quit the running program, then retry.\n'
                         f'The new build is ready at {built}')
    # symlinks=True: frameworks inside the .app rely on symbolic links; they must be kept, or the signature breaks and the app will not open.
    shutil.copytree(built, target, symlinks=True)
    shutil.rmtree(stage, ignore_errors=True)
    print('APP_PATH='+str(target), flush=True)


if __name__ == '__main__':
    main()
