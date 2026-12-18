# Third-party components

The application source is distributed under the accompanying LICENSE. User-supplied CAD/GLB assets retain their original ownership; no third-party ownership claim is made for them.

- PySide6-Essentials and Shiboken6 6.12.0: Qt for Python; LGPLv3/GPLv3/commercial licensing as provided by The Qt Company. The bundled runtime uses dynamically loaded libraries. Original license notices are included in `licenses/` and the installed distributions.
- Qt libraries: original Qt license notices are retained. See the [Qt licensing information](https://www.qt.io/licensing/) and [Qt for Python source](https://code.qt.io/cgit/pyside/pyside-setup.git/). Use the source project and an appropriate compatible Qt installation to rebuild with replacement libraries.
- NumPy 2.5.5 in the built Windows app: BSD license and bundled numerical-library notices. See `licenses/numpy/`.
- pyserial 3.5: BSD license. See `licenses/pyserial/`.
- PyInstaller 6.20.0 is a build tool. Bootloader distribution exception and package licenses are included under `licenses/pyinstaller/`.

There is no Three.js, Qt WebEngine, QWebChannel, JavaScript, or Node.js runtime in this native application. Markdown and HTML files are documentation only. Arduino firmware remains the original C++ source supplied with the earlier application.

The Windows build is unsigned. Windows SmartScreen may show a prompt on first launch. Replacing bundled DLLs requires rebuilding with `build_windows.py`.

## 第三方组件

应用源码的授权见随附 `LICENSE`。用户提供的 CAD 和 GLB 文件保留原有所有权。Windows 包包含 PySide6 Essentials、Shiboken6、Qt 动态库、NumPy 和 pyserial，打包工具为 PyInstaller。许可证及相关声明见上述链接及 `licenses/` 目录。
