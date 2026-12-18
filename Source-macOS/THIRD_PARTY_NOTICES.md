# Third-party components

The application source is distributed under the accompanying LICENSE. User-supplied CAD/GLB assets retain their original ownership; no third-party ownership claim is made for them.

- PySide6-Essentials and Shiboken6 6.12.0: Qt for Python; LGPLv3/GPLv3/commercial licensing as provided by The Qt Company. The bundled runtime uses dynamically loaded libraries. Original license notices are included in `licenses/` and the installed distributions.
- Qt libraries: original Qt license notices are retained. Qt source and licensing information: https://www.qt.io/licensing/ and https://code.qt.io/cgit/pyside/pyside-setup.git/ . Use the source project and an appropriate compatible Qt installation to rebuild with replacement libraries.
- NumPy 2.5.3 in the built Windows app: BSD license and bundled numerical-library notices; see licenses/numpy/.
- pyserial 3.5: BSD license; see licenses/pyserial/.
- PyInstaller 6.20.0 is a build tool. Bootloader distribution exception and package licenses are included under licenses/pyinstaller/.

There is no Three.js, Qt WebEngine, QWebChannel, JavaScript, or Node.js runtime in this native application. Markdown and HTML files are documentation only. Arduino firmware remains the original C++ source supplied with the earlier application.

The Windows build is not code-signed, so SmartScreen may warn on first launch. Replacing bundled DLLs requires rebuilding with build_windows.py.
