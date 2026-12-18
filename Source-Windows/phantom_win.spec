# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import PySide6
from PyInstaller.utils.win32 import versioninfo as vi

root = Path(SPECPATH)
title = 'Phantom Gallbladder Control'
qt = Path(PySide6.__file__).resolve().parent
data = [(str(root/'assets'/p),'assets') for p in (
    'app-icon.png','app-icon.ico','GallbladderDT.glb','tube-mapping.json','conversion.json')]
data += [(str(root/'firmware'), 'firmware'), (str(root/'LICENSE'), '.')]
data += [(str(f), '.') for f in root.glob('*.html')]
# Include the software GL provider even when the build machine has a GPU driver.
binaries = [(str(qt/'opengl32sw.dll'), 'PySide6')]
a = Analysis([str(root/'main.py')], pathex=[str(root)], binaries=binaries, datas=data,
             hiddenimports=['serial.tools.list_ports_windows','serial.serialwin32'],
             excludes=['PySide6.QtWebEngineCore', 'PySide6.QtWebChannel', 'tkinter'])
pyz = PYZ(a.pure)

def executable(name, console):
    version = vi.VSVersionInfo(
        ffi=vi.FixedFileInfo(filevers=(1,0,0,0), prodvers=(1,0,0,0),
                             mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0,0)),
        kids=[vi.StringFileInfo([vi.StringTable('040904B0', [
            vi.StringStruct('FileDescription', name),
            vi.StringStruct('ProductName', title),
            vi.StringStruct('ProductVersion','1.0'),
            vi.StringStruct('FileVersion','1.0.0.0'),
            vi.StringStruct('OriginalFilename',name+'.exe')])]),
              vi.VarFileInfo([vi.VarStruct('Translation',[1033,1200])])])
    return EXE(pyz, a.scripts, [], exclude_binaries=True, name=name, console=console, upx=False,
               icon=str(root/'assets'/'app-icon.ico'),version=version,strip=False,
               disable_windowed_traceback=False, contents_directory='_internal')

gui = executable(title, False)
tools = executable('Phantom Tools', True)
dist = COLLECT(gui,tools,a.binaries,a.datas,strip=False,upx=False,name=title)
