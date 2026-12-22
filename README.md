# Soft robotic gallbladder phantom

I built a silicone gallbladder with four independently controlled pneumatic rings to test how different contraction patterns affect emptying. The rig measures outlet pressure and the volume of liquid collected.

[Mechanical design](#mechanical-design) · [Simulation](#simulation-and-bench-comparison) · [Control app](#control-app) · [Reference videos](#reference-videos) · [Downloads](https://github.com/zhuchonghan7up/Design-and-Characterisation-of-a-Gallbladder-Phantom-Driven-by-Soft-Ring-Actuators/releases) · [Reuse and attribution](#copyright-and-licence)

<p align="center">
  <a href="docs/images/test-rig.jpg"><img src="docs/images/test-rig.jpg" width="42%" alt="Full laboratory rig with the mounted phantom, outlet pressure transducer and collection cup on a load cell"></a>
  <a href="docs/images/ring-assembly.jpg"><img src="docs/images/ring-assembly.jpg" width="56%" alt="Four braided pneumatic rings fitted around the silicone body, with separate supply lines above"></a>
</p>

*The complete test rig (left) and the four braided rings with separate air lines (right).*

<!-- Add the demonstration video link here when available. -->

## Mechanical design

The silicone body tapers at both ends, so I sized each ring to fit its position. When air inflates a tube, its braided sleeve shortens around the body and squeezes the wall.

<table>
<tr>
<td width="59%" align="center"><a href="docs/images/assembly.png"><img src="docs/images/assembly.png" width="100%" alt="SolidWorks assembly drawing of the pear-shaped silicone body and four pneumatic rings, with numbered callouts"></a></td>
<td width="41%" valign="middle">
<strong>Assembly</strong><br><br>
<strong>1</strong> &nbsp; Silicone body<br>
<strong>2</strong> &nbsp; Ring tube<br>
<strong>3</strong> &nbsp; Braid<br>
<strong>4</strong> &nbsp; Air inlet
</td>
</tr>
</table>

[Assembly drawing (PDF)](drawings/C.5%20Ring%20connectors.pdf) · [SolidWorks files](cad/) · [STL models](models/stl/)

## Simulation and bench comparison

**Where did the wall move most?** The Ansys model predicted the greatest wall displacement near the rounded end of the phantom, just to the left of the first ring.

![Thesis Figure 6.5. The upper panels show the phantom at rest and under simultaneous actuation at 35 kPa. The lower panels show displacement for the softer wall at 0.35 kPa and the baseline wall at 35 kPa.](docs/images/figure-6-5.png)

*Figure 6.5 from the thesis.* Compare **(b)** and **(d)** at a nominal 35 kPa. The baseline simulation predicted a maximum displacement of **4.90 mm** across the assembly. Panel **(c)** shows the first converged step (0.35 kPa) of a separate simulation with half the wall stiffness. It provides a visual reference only.

The model describes an empty shell. I measured liquid collection separately on the bench.

[Ansys inputs and results](fea/) · [Check the saved results](fea/postprocessing/check_endpoints.py)

## Control app

I built the Windows and macOS app in Python with PySide6. It connects to an Arduino Mega 2560 over USB.

**Ring control.** Choose one of four actuation modes, set the ring timings and preview the sequence on the 3D model.

![The macOS control interface in its disconnected state, showing the 3D assembly, channel settings and four actuation modes.](docs/images/controller.png)

**Live sensor data.** The upper plot shows collected volume or net mass. The lower plot shows outlet pressure on the same time axis. The app records all three values in a single CSV file.

![The Weight / Volume & Pressure window showing 60 seconds of collected volume in mL above outlet pressure in kPa, with CSV recording and export controls.](docs/images/sensor-monitor.png)

[Windows source](Source-Windows/) · [macOS source](Source-macOS/) · [Arduino firmware](Source-Windows/firmware/PumpControlMega/) · [Installation](#requirements)

## Thesis

Yuzhe Zhu, *Design and Characterisation of a Gallbladder Phantom Driven by Soft Ring Actuators*. Master of Engineering, University of Auckland, 2026. Supervised by Professor Peter Xu.

## Reference videos

These videos show how researchers use soft pneumatic actuators to mimic the heart’s pumping action and assist ventricular contraction.

| Video | Published by |
| --- | --- |
| [How We Make Soft Robotic Hearts](https://www.youtube.com/watch?v=k46MASm2of0) | Rusty Squid |
| [Design of a Soft Robotic Artificial Cardiac Wall](https://www.youtube.com/watch?v=UmNYWCfY_H8) | Johannes Overvelde (Bas) |
| [Robotic Cardiac Compression Device for the Treatment of Heart Failure](https://www.youtube.com/watch?v=JYr_KeW8Pkw) | Dr. Do's Soft Robotics |
| [Dr Ellen Roche on soft robotic heart sleeves at Inspirefest 2017](https://www.siliconrepublic.com/video/ellen-roche-soft-robotics-inspirefest-2017) | Silicon Republic |

## Repository contents

| Folder | Contents |
|---|---|
| `Source-macOS/` | Python source of the control application (V1.0) for macOS, with launch and build scripts, tests and user documentation |
| `Source-Windows/` | Python source of the control application (V1.0) for Windows, with launch and build scripts, tests and user documentation |
| `Source-*/firmware/PumpControlMega/` | Firmware for the Arduino Mega 2560 (identical in both folders) |
| `drawings/` | Engineering drawings: one PDF per Appendix C section of the thesis, and the test stand |
| `cad/` | SolidWorks parts, assemblies and drawing files for the phantom, tooling and test stand (SolidWorks 2026) |
| `models/stl/` | STL exports of the phantom body and the four ring actuators |
| `fea/` | Ansys finite element geometry, solver input files for the analyses in Table B.1, selected results and a script that checks the two saved 35 kPa endpoints |
| `data/` | Selected columns of the retained single-ring and cyclic bench records, with a script that recalculates Tables 6.2, 6.4 and D.1 |

The two source folders share the same firmware, serial protocol, controller, motion modes, sensor processing and data recording. They differ in the platform-specific start-up code: the Windows version selects a 3D renderer automatically and falls back to software rendering or no 3D view, and the macOS version includes a fix for Qt plug-ins hidden by the macOS file system. Each folder was tested on its own platform.

Packaged applications are attached to the [Releases](../../releases) page rather than stored in the repository.

## Requirements

- Arduino Mega 2560 Rev3, wired as described in the thesis (Appendix A)
- Python 3.11 or later from [python.org](https://www.python.org/downloads/), only to run from source (tested: Python 3.13 x64 on Windows)
- Python packages, installed automatically: PySide6-Essentials 6.12.0, pyserial 3.5, NumPy 2.3 or later
- Arduino IDE 2 to upload the firmware
- Desktop OpenGL 2.1 for the 3D view (Windows can also use software rendering)

## Windows

**Packaged application.** Download `Phantom-Gallbladder-Control-v1.0-Windows-x64.zip` from Releases and extract the whole archive; do not start the program from inside the zip file. Double-click **Phantom Gallbladder Control.exe**. Keep the executable, `_internal`, `Source` and the other files in the same folder. The packaged application includes its own Python runtime.

The application is not signed. If Windows SmartScreen shows "Windows protected your PC", select **More info** and then **Run anyway**. Some antivirus programs flag unsigned applications built with PyInstaller; if the program is quarantined, restore it or run it from source.

The extracted folder also contains:

| File | Purpose |
|---|---|
| `Check Install.cmd` | Checks the program files, 3D rendering and offline controls without opening any hardware |
| `Software 3D.cmd` | Starts the program with software 3D rendering, for graphics drivers that fail |
| `Start without 3D.cmd` | Starts the control and sensor interface without the 3D view |
| `PWM Console.cmd` | Opens the bench calibration console (close the main program and the Arduino Serial Monitor first) |

The Arduino Mega appears as a port such as `COM3`. If no port appears, check the USB data cable and Windows Device Manager.

**Run from source.** Install 64-bit Python from python.org and tick "Add python.exe to PATH". Double-click `Source-Windows/Launch Python.cmd`. The first run creates a virtual environment, installs the packages and runs the installation check. The equivalent PowerShell commands, from the `Source-Windows` folder, are:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

**Build the executable.**

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe build_windows.py
```

The output is `Source-Windows\dist\Phantom Gallbladder Control\`. The scripts in `Source-Windows/launchers/` are the `.cmd` files placed beside the executable in the packaged archive.

## macOS

**Packaged application.** Download `Phantom-Gallbladder-Control-v1.0-MacOS.zip` from Releases and extract it. The application is not signed with an Apple developer certificate, so macOS blocks the first launch with "Apple could not verify … is free of malware". Select **Done** (not Move to Bin), open **System Settings → Privacy & Security** and select **Open Anyway**. Each newly downloaded or extracted copy needs this once. To avoid it, remove the quarantine attribute before extracting:

```bash
xattr -d com.apple.quarantine Phantom-Gallbladder-Control-v1.0-MacOS.zip
```

or from an extracted folder:

```bash
xattr -dr com.apple.quarantine <extracted folder>
```

The packaged application was built on Apple silicon. On an Intel Mac, run from source or build the app on that Mac.

**Run from source.** Double-click `Source-macOS/Launch Python.command`. The first run creates a virtual environment and installs the packages. The equivalent Terminal commands, from the `Source-macOS` folder, are:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

If a `.command` file reports that it has no permission to run, use `chmod +x "Launch Python.command"`.

**Build the app.** Double-click `Source-macOS/Build App.command`. It creates `Phantom Gallbladder Control v1.0.app` next to the `Source-macOS` folder.

## Firmware

1. Close the control program and the Arduino Serial Monitor.
2. Open `firmware/PumpControlMega/PumpControlMega.ino` (in either source folder) in the Arduino IDE. Keep the three `.h` files in the same folder.
3. Select **Arduino Mega or Mega 2560** and **ATmega2560**, choose the port and upload.
4. Optional check: send `PING` at 9600 baud in the Serial Monitor. The board replies `FIRMWARE PUMP_UI_4`.

Pins: rings 1–4 on D5–D8, HX711 CLK on D22 and DAT on D24, outlet pressure transducer on A0.

## Self-check and tests

From either source folder, with the virtual environment's Python (`.\.venv\Scripts\python.exe` on Windows, `.venv/bin/python` on macOS):

```bash
python main.py --check-install                 # dependencies, 3D model and firmware files, no hardware
python main.py --no-3d                         # start without the 3D view
python main.py --software-3d                   # Windows only: software 3D rendering
python -m unittest discover -s tests -v
```

## Documentation

In each source folder:

- `User_Guide.md`: every mode, parameter, sensor function and troubleshooting step
- `Release_Notes.md`: changes and CSV columns
- `Verification.md`: what has and has not been tested
- `Learning_Guide.md`: learning Python from this program

## Academic attribution

This project was developed as part of a Master of Engineering thesis in Mechatronics at the Department of Mechanical and Mechatronics Engineering, Waipapa Taumata Rau, University of Auckland, New Zealand.

- Author and developer: Yuzhe Zhu
- Research supervisor: Professor Peter Xu
- Institution: Waipapa Taumata Rau, University of Auckland
- Year: 2026

## Acknowledgements

The author thanks Professor Peter Xu for his research supervision and guidance, and the University of Auckland for the facilities and resources that supported this research.

## Copyright and licence

Copyright © 2026 Yuzhe Zhu for the author's original contributions.

**Designs, data and other research materials.** You may use, copy, modify and redistribute the original research materials in this repository, including CAD and STL files, engineering drawings, finite element models and results, experimental datasets, photographs and figures. You may also build devices from the designs.

To use these materials under this permission, **credit Yuzhe Zhu, name the project and link to this repository**. Include the credit with the material or in the accompanying documentation, paper, presentation or product credits.

**Software and firmware.** The [MIT licence](LICENSE) covers the project software, firmware, analysis scripts and associated software documentation. You must retain the copyright and permission notices in all copies or substantial portions of the software. Please also cite this project when you use the software in your work.

**Suggested credit**

> Yuzhe Zhu (2026). *Design and Characterisation of a Gallbladder Phantom Driven by Soft Ring Actuators*. University of Auckland.<br>
> <https://github.com/zhuchonghan7up/Design-and-Characterisation-of-a-Gallbladder-Phantom-Driven-by-Soft-Ring-Actuators>

**Third-party materials.** These permissions apply only to contributions that Yuzhe Zhu has the right to license. Third-party materials and pre-existing contributions retain their own terms. See the [Windows notices](Source-Windows/THIRD_PARTY_NOTICES.md) and [macOS notices](Source-macOS/THIRD_PARTY_NOTICES.md).
