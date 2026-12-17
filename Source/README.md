# Phantom Gallbladder Control v1.0 (macOS)

Desktop control software for the soft-ring-actuated gallbladder phantom. It drives the four ring actuators through an Arduino Mega 2560, shows the phantom as an animated 3D model, and records the collected volume and outlet pressure.

V1.0 is the thesis release. It adds Progressive and Individual hold options. A successful Tare starts a new recording session from zero seconds. It adds a "≈ kPa" field next to every target-PWM field: enter a pressure and the software sets the nearest PWM from the calibration table, and changing the PWM updates the pressure shown (voltage correction must be on). The target PWM limit is 120 (about 71 kPa). All modes default to PWM 77 (about 35 kPa).

## Getting started

1. **Use the program.** In `Source`, double-click **Build App.command** once (a few minutes, needs internet). It creates `Phantom Gallbladder Control v1.0.app` next to the `Source` folder; from then on, double-click the app.
2. **Run from source.** Double-click **Launch Python.command**. The first run creates a virtual environment and installs the requirements; if the install fails, the next double-click retries it. The same steps in Terminal:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

Python 3.11–3.14 is required (install 3.12 or 3.13 from python.org; the python3 that ships with macOS may be too old). On the Mac the Mega appears as a port such as `/dev/cu.usbmodem…`; if the list is empty, check the USB cable. User settings are stored in `~/Library/Preferences/com.phantomlab.GallbladderNativePython.plist`.

**If macOS blocks the first launch.** A `.command` file downloaded from the internet or copied from another computer may trigger "cannot verify the developer". Close the message, open System Settings → Privacy & Security, and click "Open Anyway" at the bottom of the page. Alternatively, run `xattr -dr com.apple.quarantine <folder>` once on the whole folder in Terminal. An app built on this Mac with Build App.command is not affected.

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
