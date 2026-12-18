"""Reproduce the x64 portable release from Windows with requirements-build.txt."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import os

ROOT = Path(__file__).resolve().parent
NAME = 'Phantom Gallbladder Control'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'dist',
                        help='parent directory for the new Phantom Gallbladder Control folder')
    args = parser.parse_args()
    if sys.platform != 'win32' or sys.maxsize < 2**32:
        parser.error('Use a 64-bit Python interpreter on Windows.')
    dist = args.output.resolve()
    app = dist / NAME
    if app.exists():
        parser.error(f'{app} already exists. Choose another --output directory to preserve your old build.')
    with tempfile.TemporaryDirectory(prefix='pgcontrol-win-') as tmp:
        subprocess.run([sys.executable, '-m', 'PyInstaller', '--distpath', str(dist),
                        '--workpath', str(Path(tmp)/'build'), str(ROOT/'phantom_win.spec')],
                       env=dict(os.environ, PYINSTALLER_CONFIG_DIR=str(Path(tmp)/'cache')),
                       cwd=ROOT, check=True)
    from shutil import copy2
    for file in (ROOT/'launchers').glob('*.cmd'):
        copy2(file, app/file.name)
    # Keep all relative links working in an independent rebuild.
    for guide in ROOT.glob('*.html'):
        copy2(guide, app/guide.name)
    for name in [NAME,'Phantom Tools']:
        subprocess.run([str(app/(name+'.exe')), '--check-install'], cwd=app, check=True, timeout=55)
    print('Windows build:',app)

if __name__ == '__main__':
    main()
