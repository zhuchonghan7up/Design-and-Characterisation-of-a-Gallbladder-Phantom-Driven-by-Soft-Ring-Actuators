# Design and Characterisation of a Gallbladder Phantom Driven by Soft Ring Actuators

Control software, Arduino firmware and 3D model files for a silicone gallbladder phantom driven by four fibre-reinforced soft ring actuators. The work forms part of an ME thesis in Mechatronics at the University of Auckland (2026).

The desktop application drives the four rings through an Arduino Mega 2560, shows the phantom as a 3D model, and records collected volume and outlet pressure.

## Repository contents

| Folder | Contents |
|---|---|
| `Source/` | Python source of the control application (V1.0), Arduino firmware, tests and user documentation |
| `Source/firmware/PumpControlMega/` | Firmware for the Arduino Mega 2560 |
| `models/stl/` | STL exports of the phantom body and the four ring actuators |

The Windows launch scripts, the engineering drawings and the selected test records will be added before the thesis release.

Packaged applications are attached to the [Releases](../../releases) page rather than stored in the repository.

## Requirements

- Arduino Mega 2560 Rev3, wired as described in the thesis (Appendix A)
- Python 3.11–3.14 from [python.org](https://www.python.org/downloads/) (only to run from source)
- Python packages, installed automatically: PySide6-Essentials 6.12.0, pyserial 3.5, NumPy 2.3 or later
- Arduino IDE 2 to upload the firmware
- Desktop OpenGL 2.1 for the 3D view

## macOS

**Packaged application.** Download the macOS archive from Releases and extract it. The application is not signed with an Apple developer certificate, so macOS blocks the first launch with "Apple could not verify … is free of malware". Select **Done** (not Move to Bin), open **System Settings → Privacy & Security** and select **Open Anyway**. Each newly downloaded or extracted copy needs this once. To avoid it, remove the quarantine attribute before extracting:

```bash
xattr -d com.apple.quarantine Phantom-Gallbladder-Control-v1.0-MacOS.zip
```

or from an extracted folder:

```bash
xattr -dr com.apple.quarantine <extracted folder>
```

The packaged application was built on Apple silicon. On an Intel Mac, run from source or build the app on that Mac.

**Run from source.** Double-click `Source/Launch Python.command`. The first run creates a virtual environment and installs the packages. The equivalent Terminal commands, from the `Source` folder, are:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

If a `.command` file reports that it has no permission to run, use `chmod +x "Launch Python.command"`.

**Build the app.** Double-click `Source/Build App.command`. It creates `Phantom Gallbladder Control v1.0.app` next to the `Source` folder.

## Windows

Instructions and launch scripts for Windows will be added.

## Firmware

1. Close the control program and the Arduino Serial Monitor.
2. Open `Source/firmware/PumpControlMega/PumpControlMega.ino` in the Arduino IDE. Keep the three `.h` files in the same folder.
3. Select **Arduino Mega or Mega 2560** and **ATmega2560**, choose the port and upload.
4. Optional check: send `PING` at 9600 baud in the Serial Monitor. The board replies `FIRMWARE PUMP_UI_4`.

Pins: rings 1–4 on D5–D8, HX711 CLK on D22 and DAT on D24, outlet pressure transducer on A0.

## Self-check and tests

```bash
.venv/bin/python main.py --check-install     # dependencies, 3D model and firmware files, no hardware
.venv/bin/python main.py --no-3d             # start without the 3D view
.venv/bin/python -m unittest discover -s tests -v
```

## Documentation

- `Source/User_Guide.md`: every mode, parameter, sensor function and troubleshooting step
- `Source/Release_Notes.md`: changes and CSV columns
- `Source/Verification.md`: what has and has not been tested
- `Source/Learning_Guide.md`: learning Python from this program

## Licence

MIT Licence (see `LICENSE`). Third-party licences are listed in `Source/THIRD_PARTY_NOTICES.md` and `Source/licenses/`.
