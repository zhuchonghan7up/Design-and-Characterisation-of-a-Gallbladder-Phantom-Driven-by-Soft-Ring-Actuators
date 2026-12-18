# Phantom Gallbladder Control v1.0 for Windows

Desktop control software for the soft-ring-actuated gallbladder phantom. It drives the four ring actuators through an Arduino Mega 2560, shows the phantom as an animated 3D model, and records the collected volume and outlet pressure.

V1.0 is the thesis release. It adds Progressive and Individual hold options. A successful Tare starts a new recording session from zero seconds. It adds a "≈ kPa" field next to every target-PWM field: enter a pressure and the software sets the nearest PWM from the calibration table, and changing the PWM updates the pressure shown (voltage correction must be on). The target PWM limit is 120 (about 71 kPa). All modes default to PWM 77 (about 35 kPa).

## Getting started

1. **Portable app.** Extract the whole ZIP and double-click **Phantom Gallbladder Control.exe** beside the `Source` and `_internal` folders. Keep the files together. The app can open without Python or an Arduino connected.
2. **Run from source.** Use [64-bit Python for Windows](https://www.python.org/downloads/windows/), version 3.11 or newer. Python 3.13 x64 is the tested build environment. Double-click **Launch Python.cmd** in `Source`. The first run creates a virtual environment and downloads its dependencies. Or open PowerShell in `Source` and run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

To inspect a local build without hardware, open **Check Install.cmd** from the portable app's folder. **Start without 3D.cmd** opens the control and sensor interface without the viewer. For graphics compatibility, the app also accepts `--software-3d`.

The Arduino Mega appears as a port such as `COM3`. If the port is missing, check the USB data cable and Windows Device Manager. **PWM Console.cmd** opens the bench calibration console. Close the GUI and the Arduino serial monitor first so the console can use the port.

## Documents

| Document | Contents |
|---|---|
| [User_Guide.html](User_Guide.html) | Buttons, modes, parameters, sensors and troubleshooting |
| [Learning_Guide.html](Learning_Guide.html) | Learning Python from this program, step by step |
| [Release_Notes.html](Release_Notes.html) | Windows package changes and CSV columns |
| [Verification.html](Verification.html) | Verification notes |
| [THIRD_PARTY_NOTICES.html](THIRD_PARTY_NOTICES.html) | Bundled components and license notices |

Each `.html` file is generated from the `.md` file of the same name; either can be read.

## Features

- Four modes: Peristaltic (P), Tonic (S), Progressive (G) and Individual (N), with parameter editing, locking and Restore Default.
- 9600 baud / 8N1 serial link with firmware handshake, run acknowledgement, stop, disconnect handling and a watchdog on both sides.
- The phantom's 3D assembly from the original GLB model: rotate, zoom, pan, standard views, axis gizmo and part selection.
- Per-tube highlighting, smooth illustrative deformation, draggable pressure labels that are remembered, and a synchronised timeline.
- Voltage correction and the PWM → pressure estimate table.
- Weight, collected volume and outlet pressure in one window, CSV recording, tare, calibration and automatic stop at a target volume.
- English and Simplified Chinese interface (selector at the top right).

## Hardware

The firmware is in `firmware/PumpControlMega/`. Upload the updated firmware once for fixed Tonic levels and the new Progressive and Individual hold options. Pins: Tube 1–4 → D5, D6, D7, D8; HX711 CLK = D22, DAT = D24; outlet pressure transducer = A0; 9600 baud.

The firmware is Arduino C++, not Python; "pure Python" refers to the PC application. PySide6 and NumPy are built on compiled libraries, but changing the application only requires Python.

The model motion is illustrative. The pressure shown on the tube cards is estimated from the target PWM through a lookup table; it is not a sensor reading and not an ANSYS result. The measured outlet pressure is shown in the sensor window.

## Tests and building

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe build_windows.py
```

The default output is `Source\dist\Phantom Gallbladder Control\`. Keep the executable and `_internal` together. To choose a different destination, run `build_windows.py --help` with the same Python interpreter and see the `--output` option.

For tests in a shell without a desktop session, set `$env:QT_QPA_PLATFORM = "offscreen"` in PowerShell. Offscreen widget tests cover control flow and require a separate desktop check for 3D rendering. The AVR integer-width test looks for its compiler under `%LOCALAPPDATA%\Arduino15` when the Arduino IDE toolchain is installed.

The serial tests use an in-memory virtual port (`tests/virtual_serial.py`). Source files and the documentation use UTF-8.

## 简体中文

- **直接运行**：完整解压 ZIP，双击 **Phantom Gallbladder Control.exe**。保持 `_internal` 与 EXE 同目录。初次检查可双击 **Check Install.cmd**，无需连接硬件。3D 显示异常时可使用 **Start without 3D.cmd**。
- **连接设备**：Arduino Mega 通常显示为 `COM3` 等端口，在 Windows 设备管理器查看。上传 `firmware/PumpControlMega/` 目录中的固件后，关闭 Arduino IDE 串口监视器，再连接控制程序。
- **从源码运行**：安装 64 位 Python，推荐 3.13。在 `Source` 中双击 **Launch Python.cmd**。首次会联网安装依赖。此后可在本地直接运行和修改源码。
- **测试与构建**：先按上面的 PowerShell 命令安装构建依赖，再运行 `build_windows.py`。默认构建结果在 `Source\dist\Phantom Gallbladder Control\`。调试时先从源码运行，若要分发修改版，需重新构建。
- **操作说明**：[中文操作指南](User_Guide.html#simplified-chinese) 介绍连接、四种模式、标定、去皮、CSV 和 PWM 控制台。
