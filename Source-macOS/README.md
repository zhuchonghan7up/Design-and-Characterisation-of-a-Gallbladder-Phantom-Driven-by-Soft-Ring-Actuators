# Phantom Gallbladder Control v1.0 (macOS)

Desktop control software for the soft-ring-actuated gallbladder phantom. It drives the four ring actuators through an Arduino Mega 2560, shows the phantom as an animated 3D model, and records the collected volume and outlet pressure.

V1.0 is the thesis release. It adds Progressive and Individual hold options. A successful Tare starts a new recording session from zero seconds. It adds a "≈ kPa" field next to every target-PWM field: enter a pressure and the software sets the nearest PWM from the calibration table, and changing the PWM updates the pressure shown (voltage correction must be on). The target PWM limit is 120 (about 71 kPa). All modes default to PWM 77 (about 35 kPa).

## Getting started

**Packaged app.** On Apple silicon, extract the macOS ZIP from the [software release](https://github.com/zhuchonghan7up/Design-and-Characterisation-of-a-Gallbladder-Phantom-Driven-by-Soft-Ring-Actuators/releases/tag/thesis-v1.0) and open **Phantom Gallbladder Control v1.0.app**. No build or separate Python installation is needed. The original ZIP does not contain the source folder mentioned in its start-up note.

**Source or firmware.** Download the [repository archive](https://github.com/zhuchonghan7up/Design-and-Characterisation-of-a-Gallbladder-Phantom-Driven-by-Soft-Ring-Actuators/archive/refs/heads/main.zip) and open `Source-macOS`. The firmware is in `firmware/PumpControlMega/` within that folder. Use the source instructions below on an Intel Mac.

**Run from source.** Install Python 3.11–3.14 and double-click **Launch Python.command** in `Source-macOS`. The first run installs the dependencies. To run manually, open Terminal in the same folder and enter

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

**Build locally.** Double-click **Build App.command** in the source folder. The new app appears next to that folder.

The packaged app has no Apple Developer ID signature. Check its origin and digest before use. If the system blocks it, use the reviewed source or contact your IT administrator. The Python commands above do not require the launcher to be executable.

The Mega normally appears as `/dev/cu.usbmodem…`. If no port appears, check the USB data cable and the driver for the board.

## Documents

| Document | Contents |
|---|---|
| **User_Guide.html** | Buttons, modes, parameters, sensors and troubleshooting |
| **Learning_Guide.html** | Learning Python from this program, step by step |
| **Release_Notes.html** | What changed in this version, and the CSV columns |
| **Verification.html** | What has and has not been tested |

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

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python build_macos.py
```

On a machine without a desktop session, run `export QT_QPA_PLATFORM=offscreen` before the widget tests; this checks the widgets and control flow but not GPU rendering. If the Arduino IDE is installed, the AVR integer-width test finds its compiler in `~/Library/Arduino15`. The build script runs the new app once with `--check-install` and finally prints `APP_PATH=...`.

## Platform notes

- Font sizes are set in pixels (`theme.font`), so the layout is the same on Windows and the Mac.
- All text files are read and written as UTF-8.
- The serial tests use an in-memory virtual port (`tests/virtual_serial.py`), so they run on macOS, Windows and Linux.
