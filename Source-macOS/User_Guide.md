# Phantom Gallbladder Control v1.0 — User Guide (macOS)

This guide covers installing the program, uploading the firmware to the Arduino Mega, using each actuation mode, and working with the weight and pressure sensors.

Contents

1. Installing and starting the program
2. Uploading the firmware to the Arduino Mega
3. Connecting the Mega and the main window
4. Common settings: PWM, pressure field, voltage correction, locking
5. Peristaltic mode (P)
6. Tonic mode (S)
7. Progressive mode (G)
8. Individual mode (N)
9. Weight and pressure sensors
10. Stopping and safety functions
11. Troubleshooting

---

## 1. Installing and starting the program

**Packaged app.** On Apple silicon, extract the macOS ZIP from the [software release](https://github.com/zhuchonghan7up/Design-and-Characterisation-of-a-Gallbladder-Phantom-Driven-by-Soft-Ring-Actuators/releases/tag/thesis-v1.0) and open **Phantom Gallbladder Control v1.0.app**. No build or separate Python installation is needed. The original ZIP does not contain the source folder mentioned in its start-up note.

**Source or firmware.** Download the [repository archive](https://github.com/zhuchonghan7up/Design-and-Characterisation-of-a-Gallbladder-Phantom-Driven-by-Soft-Ring-Actuators/archive/refs/heads/main.zip) and open `Source-macOS`. The firmware is in `firmware/PumpControlMega/` within that folder. Use the source instructions below on an Intel Mac.

### 1.1 Python for source use

Install Python 3.11–3.14 from [python.org](https://www.python.org/downloads/). The first launch from source requires internet access to install dependencies.

### 1.2 Build a local app

Open `Source-macOS` and double-click **Build App.command**. The script builds **Phantom Gallbladder Control v1.0.app** beside the source folder. Rebuild after changing the source.

### 1.3 Run from source

In `Source-macOS`, double-click **Launch Python.command**. It creates the virtual environment and installs the packages on first use.

### 1.4 If macOS blocks a file

The packaged app has no Apple Developer ID signature. Check its origin and digest before use. If the system blocks it, use the reviewed source or contact your IT administrator. The Python commands below do not require the launcher to be executable.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

## 2. Uploading the firmware to the Arduino Mega

The Mega must run the firmware in `Source-macOS/firmware/PumpControlMega/`. Upload it once, and again whenever this package updates it (v1.0 added the fixed Tonic level, so a Mega programmed before that needs the new firmware).

1. Install the **Arduino IDE** (version 2) from https://www.arduino.cc/en/software if it is not installed.
2. **Quit Phantom Gallbladder Control** and close any other program that uses the Mega's port. Only one program can use the port at a time.
3. In the Arduino IDE choose **File → Open** and open `Source-macOS/firmware/PumpControlMega/PumpControlMega.ino`. The three `.h` files in the same folder open as tabs; they must stay in that folder. No extra library is needed.
4. Connect the Mega with a USB **data** cable.
5. Choose **Tools → Board → Arduino AVR Boards → Arduino Mega or Mega 2560**, and **Tools → Processor → ATmega2560 (Mega 2560)**.
6. Choose **Tools → Port** and pick the Mega, shown as `/dev/cu.usbmodem…` (or `/dev/cu.wchusbserial…` for boards with a CH340 chip; these need the CH340 macOS driver).
7. Click **Upload** (the → button). Wait for "Done uploading".
8. Optional check: open **Tools → Serial Monitor**, set 9600 baud and "Newline", and send `PING`. The board answers `FIRMWARE PUMP_UI_4` and several `CAPS,…` lines, including `CAPS,TONIC_FIXED`. **Close the Serial Monitor** afterwards.
9. Start Phantom Gallbladder Control and connect (Section 3).

All outputs are off when the Mega powers up or resets, and after an upload.

### Wiring (for reference)

| Signal | Mega pin |
|---|---|
| Ring 1–4 regulator commands (through the RC filters) | D5, D6, D7, D8 |
| HX711 load-cell amplifier: CLK / SCK | D22 |
| HX711 load-cell amplifier: DAT / DOUT | D24 |
| Outlet pressure transducer signal | A0 |
| PC link | USB, 9600 baud |

---

## 3. Connecting the Mega and the main window

1. Turn on the air supply and the regulators' power.
2. Start the program. The top bar shows **Disconnected**; this is normal.
3. Click **Connect Mega** and choose the port (`/dev/cu.usbmodem…`). The program waits about 2 s while the board restarts, then checks the firmware. When the status shows the firmware as verified, Start is enabled.
4. Choose a mode, check its parameters, and click **Start / Apply**. The run begins when the Mega confirms it.
5. **Stop all** switches all four rings off at once. **Disconnect** and closing the window also stop the rings.

The main window:

- **Top bar:** language (English / 简体中文), connection status, Connect Mega, Disconnect.
- **Left:** the 3D model and view buttons; Start / Apply and Stop all; the four mode buttons; run status and cycle count.
- **Right:** the four ring cards (target PWM and estimated pressure), the parameters of the selected mode, Lock parameters and Restore Default, and the mode options.
- **Bottom:** Weight / Volume & Pressure, Tare, Calibration, the sensor summary, Stop at target volume, and the inflation timeline.

Parameter changes take effect only when you press **Start / Apply** and the Mega confirms. Choosing another mode button does not change a run that is already going; press Start / Apply to switch.

The 3D view: drag to rotate, scroll to zoom, right-drag to pan; Default view / Front / Side / Top set the view; double-click empty space to reset it. Click a part to see its name. The ring labels can be dragged; double-click one to reset it, or use Reset labels. The deformation shown is an illustration driven by the target PWM, not a measurement.

---

## 4. Common settings

### 4.1 PWM and pressure

The target PWM sets the command for each ring’s pressure regulator. The input range is 0 to **120, about 71 kPa**. Each mode defaults to PWM 77 (about 35 kPa).

Next to each target-PWM field is a **≈ kPa** field. Type a pressure and press Return: the program sets the nearest whole PWM from the calibration table and shows the table pressure for that PWM. Changing the PWM updates the kPa field. The kPa field works only with voltage correction on.

| Target PWM | 10 | 20 | 30 | 40 | 50 | 60 | 70 | 75 | 77 |
|---|---|---|---|---|---|---|---|---|---|
| Pressure (kPa) | 0.42 | 1.59 | 5.43 | 9.50 | 13.0 | 21.0 | 30.0 | 33.0 | 35.0 |

The table shows selected values. The full calibration extends to PWM 120 (71 kPa), with interpolation between calibration points. Below about 6 kPa the values are indicative only. The ring cards show the same estimate; it is not a sensor reading. After changing a regulator, the driver board, the supply or the tubing, the table may no longer apply.

### 4.2 Voltage correction

**Advanced → Voltage correction** chooses which rings use the firmware's voltage correction: all four (default), Tube 1 only, or off. The choice applies at the next Start. Hover over a PWM value on a ring card to see the target and the value actually output.

### 4.3 Times

All times are in milliseconds: 1000 ms = 1 s. A time must be at least 10 ms and at most 600 000 ms (10 min), except the intervals that may be 0.

### 4.4 Lock parameters and Restore Default

- **Lock parameters** checks the parameters of every mode, saves them, and disables editing. They are kept after the program is closed. Untick it to edit again.
- **Restore Default** returns the selected mode to its default values (and clears its options). It is disabled while the parameters are locked.

---

## 5. Peristaltic mode (P)

Each ring is switched on at its own time in every cycle and stays on for the run duration. With suitable start times the contraction travels from Ring 1 to Ring 4. The mode repeats until you press Stop all or the target volume is reached.

| Field | Meaning | Default |
|---|---|---|
| Target PWM | Command of each ring while it is on | 77 |
| Run duration / ms | How long each ring stays on in each cycle | 1000 |
| Cycle duration / ms | Length of one cycle | 2000 |
| Tube 1–4 Start / ms | When each ring switches on, measured from the start of the cycle | 0, 500, 1000, 1500 |

Rules: Run duration ≤ Cycle duration; every Start < Cycle duration.

A ring whose on-period runs past the end of the cycle continues into the next cycle. With the defaults, Ring 4 starts at 1500 ms and stays on until 500 ms of the next cycle, so Rings 1 and 4 are on together at the start of each cycle. This is intended.

**Timing example (the main cyclic trials used PWM 120):** Target PWM 77, Run duration 4000, Cycle duration 8000, Starts 0 / 2000 / 4000 / 6000. Each ring is on for 4 s, successive rings start 2 s apart, so neighbouring rings overlap for 2 s, and the pattern repeats every 8 s.

| Time in cycle (s) | 0–2 | 2–4 | 4–6 | 6–8 |
|---|---|---|---|---|
| Rings on | 1 and 4 | 1 and 2 | 2 and 3 | 3 and 4 |

(Ring 4 started at 6 s in the previous cycle and is still on until 2 s.)

**Cycle count:** one cycle per Cycle duration since Start.

**Options (shown only in this mode):**

- **After one cycle, hold all tubes:** runs one cycle, then holds all four rings at the target PWM until Stop all or a protection stop. The count stops at 1.
- **Ramped inflation:** instead of switching straight to the target, each ring starts at **Initial PWM** and rises by **PWM step** every **Step duration** until it reaches the target. The ramp time, (target − initial) ÷ step × step duration (rounded up to whole steps), must be shorter than the run duration. Example: 40 → 77 in steps of 5 every 50 ms takes 8 steps (the last step stops at 77) = 400 ms. In the first cycle each ring waits for its own start time.

---

## 6. Tonic mode (S)

All four rings act together. Tonic has two uses: a ramp up and down, or a fixed level switched on and off. Both repeat until Stop all or the target volume. (In the thesis this is called simultaneous actuation.)

| Field | Meaning | Default |
|---|---|---|
| Starting target PWM | Lowest level of the ramp, and where it starts | 40 |
| Maximum target PWM | Highest level | 77 |
| PWM increment | How much the PWM changes at each step | 5 |
| Step duration / ms | How long each level is held | 500 |
| Off interval / ms | All rings off for this long after each step; 0 = no gaps | 0 |

### 6.1 Ramp

The four rings start at the starting PWM, rise by the increment every step duration up to the maximum, then fall back by the same steps to the starting PWM, and repeat.

**Example (defaults):** 40 → 45 → … → 75 → 77 takes 8 steps (4 s; the last step stops at the maximum), then 77 → 72 → … → 42 → 40 takes another 8 steps (4 s); one cycle lasts 8 s.

With an off interval, every step becomes a pulse: the level is held for the step duration, then all rings are off for the off interval, then the next level follows.

**Cycle count:** one cycle each time the ramp returns to the starting PWM.

### 6.2 Fixed level (on/off cycling at one PWM)

Set **Starting target PWM = Maximum target PWM**. The PWM increment is then unused and may be 0. All four rings switch on at that PWM for the step duration, switch off for the off interval, and repeat. The description under the parameters changes to "Fixed level" to confirm.

**Example:** For fixed-level operation, Starting 77, Maximum 77, Increment 0, Step duration 8000, Off interval 8000 gives 8 s on, 8 s off at PWM 77 (about 35 kPa), a 16 s cycle.

The main simultaneous cycling trials in the thesis used a ramp from PWM 40 to 120 and back to 40, with increments of 5 every 500 ms and no off interval.

With **Off interval 0** the rings stay on continuously at that level.

**Cycle count:** one cycle per on/off pair. This needs the firmware of this package (Section 2); with older firmware the program asks you to upload it.

### 6.3 Option: Hold at maximum PWM

The rings ramp up to the maximum (with the off intervals, if any) and then hold the maximum continuously until Stop all, the target volume or a protection stop. With a fixed level the hold starts at once.

Rules: Starting PWM ≤ Maximum PWM; increment at least 1 unless Starting = Maximum.

---

## 7. Progressive mode (G)

Select “Hold at maximum PWM” and press Start / Apply to keep all four rings at the maximum after the last ring reaches it. The Mega skips the timed peak and recovery. Stop all, a target stop or a protection stop ends the hold. This option requires the updated PumpControlMega.ino firmware. Leave the box clear for the repeating sequence below.

In the repeating sequence, the rings are raised one after another, level by level. At each PWM level Ring 1 goes up first, then Ring 2, Ring 3 and Ring 4, each one channel interval later. Rings already raised keep their level. Then the level rises by the increment and the sequence starts again at Ring 1. When all four rings have reached the maximum, they are held there, then all are released, and the whole sequence repeats.

| Field | Meaning | Default |
|---|---|---|
| Starting target PWM | First level | 40 |
| Maximum target PWM | Last level | 77 |
| PWM increment | Step between levels | 10 |
| Channel interval / ms | Time between raising one ring and the next | 200 |
| Peak hold / ms | Time all four rings are held at the maximum | 3000 |
| Exh recovery / ms | Time all four rings are off before the next sequence | 2000 |

**Example (defaults):** levels 40, 50, 60, 70, 77 (5 levels; the last step stops at the maximum). Raising four rings at five levels takes 5 × 4 × 200 ms = 4 s, then 3 s hold and 2 s off: one cycle lasts 9 s.

| Time (s) | 0 | 0.2 | 0.4 | 0.6 | 0.8 | … | 3.8–4.0 | 4.0–7.0 | 7.0–9.0 |
|---|---|---|---|---|---|---|---|---|---|
| Ring 1–4 PWM | 40, 0, 0, 0 | 40, 40, 0, 0 | 40, 40, 40, 0 | 40, 40, 40, 40 | 50, 40, 40, 40 | … | 77, 77, 77, 77 | hold 77 | all 0 |

Cycle time ≈ number of levels × 4 × channel interval + peak hold + Exh recovery, where the number of levels = (maximum − starting) ÷ increment, rounded up, + 1.

**Cycle count:** one cycle each time the sequence starts again.

Rules: Starting PWM ≤ Maximum PWM; increment at least 1; Peak hold may be 0.

---

## 8. Individual mode (N)

Select “Hold selected tubes at their target PWM” and press Start / Apply. Each selected ring immediately holds its own target until Stop all, a target stop or a protection stop. Unselected rings stay off. The On and Exh fields are inactive until you clear the box. The previous cycle settings are retained.

With the box clear, each selected ring runs its own on/off cycle, independently of the others. Use it to test one ring alone or to give rings different settings.

For each ring:

| Field | Meaning | Default |
|---|---|---|
| Tick box | Whether the ring takes part | Ring 1 only |
| Target PWM | Command while on | 77 |
| On / ms | Time on | 1000 |
| Exh / ms | Time off (exhaust) before the next on-time; 0 = stay on | 1000 |

At least one ring must be ticked; unticked rings stay off. The rings are not synchronised with one another, so **no cycle count** is reported in this mode.

**Example (testing one ring):** tick one ring, Target PWM 77, a long On time and Exh 0 keep that ring inflated until Stop all; repeat for each ring.

---

## 9. Weight and pressure sensors

### 9.1 What is measured

- **Weight:** a load cell under the collection cup, read by an HX711 amplifier (D22/D24). The program converts it to net mass (g) and, with the liquid density, to collected volume (mL).
- **Outlet pressure:** a 0–10 kPa gauge pressure transducer at the gallbladder outlet (A0). This is the measured liquid pressure, not the ring pressure.

Both are sent by the Mega five times per second.

### 9.2 The sensor window

Click **Weight / Volume & Pressure**. The window has its own **Start / Apply** and **Stop all** buttons, which do exactly what the main-window buttons do: Start / Apply starts the mode selected in the main window with its current parameters (and the target-volume stop, if ticked), so a run can be started and stopped without switching windows. The line next to them shows the selected mode and the run status; any error message appears under the Tare button. The upper chart shows the collected volume (or, from the list, net weight); the lower chart shows the outlet pressure. Both share one time axis, in seconds since launch or the last successful Tare (the `elapsed_s` column of the CSV); Start does not reset it. Choose the visible span (30 s, 60 s, 5 min, all). The window can be closed at any time; recording continues.

### 9.3 Calibration

Click **Calibration** (or Sensor settings in the sensor window). Stop the rings first.

| Field | Meaning | Default |
|---|---|---|
| HX711 counts / g | Load-cell factor | 412.68 (calibrated with a 100 g reference mass) |
| Mega ADC reference / V | Supply voltage of the Mega's ADC | 5.000 |
| Pressure 0 kPa output / V | Transducer output at 0 kPa | 0.500 |
| Pressure 10 kPa output / V | Transducer output at 10 kPa | 4.500 |
| Liquid density / g per mL | Converts mass to volume | 1.0000 |
| Target discharged volume / mL | Used by Stop at target volume | 10 |

Click **Apply calibration**. Applying clears the tare, so tare again afterwards (9.4).

**Finding the load-cell factor:**

1. Tare the empty cup (9.4) and start CSV recording (9.5).
2. Place a known mass (for example 100.0 g) in the cup and wait a few seconds.
3. Stop recording. In the CSV, take the average `raw_weight` with the mass minus the average without it, and divide by the mass in grams. Enter the result as counts / g, apply, and tare again.
4. Check with a second known mass.

**Checking the pressure zero:** with the outlet open to the air, the transducer voltage is `pressure_adc × reference ÷ 1023` (from the CSV). Enter it as the 0 kPa output if it differs from 0.500 V.

### 9.4 Tare

1. Stop the rings.
2. Place the empty collection cup on the load cell.
3. Click **Tare** and keep the cup still for about 2 s.
4. Wait for "Tare complete". If "Tare failed" appears, check the HX711 wiring and try again.

A successful Tare zeroes net weight and collected volume, clears both charts and restarts the acquisition clock at 0.000 s on the first new sample. Pressure keeps its measured value. Export CSV uses only the new session. If recording is active, the app keeps the previous file and continues in a new file such as trial_tare_001.csv. The Mega clock, sample sequence and run information remain as reported by the device. A failed Tare keeps the previous history.

### 9.5 Recording data

- **Start CSV recording** asks for a file name, then writes sensor samples until you click Stop CSV recording. Samples taken during taring are omitted. Each row holds the time, raw weight, mass, volume, outlet pressure, validity flags, calibration, the run number and mode, the completed cycles, and the full configuration of the run as confirmed by the Mega.
- **Export CSV** saves the current session held in memory (up to about 2 h).
- Invalid sensor values are left empty, and the chart shows a gap.

Suggested order: tare → Start CSV recording → Start / Apply → … → Stop all → wait a few seconds → Stop CSV recording. Each Start / Apply begins a new `run_id`, so one file can hold several runs.

### 9.6 Stop at target volume

1. Calibrate and tare.
2. Tick **Stop at target volume** and enter the volume (mL).
3. Click Start / Apply. The program sends the target to the Mega as a mass (volume × density).

The Mega stops all rings by itself when the net mass reaches the target (two samples in a row), even if the PC stops responding. While armed it also stops if the weight signal fails or becomes stale (**weight fault**) or the pressure signal is invalid or above 10 kPa (**pressure fault**). The reason is shown in the window and written to the CSV (`stop_reason`). Press Start / Apply again to run again; tare again first if the cup was emptied.

---

## 10. Stopping and safety functions

- **Stop all** switches all four rings off at once, in every mode and during any hold.
- The program sends a keep-alive message every 0.5 s. If the Mega hears nothing for **5 s** (cable pulled, program frozen or closed), it switches all rings off and reports a link time-out.
- If the program receives no status for 4 s, or no confirmation of a command for 3 s, it stops and disconnects.
- After a power-up, reset or upload, all outputs are off.
- Parameters that break a rule are refused before anything is sent; the reason appears in red under the parameters.

---

## 11. Troubleshooting

| Problem | What to check |
|---|---|
| macOS will not open a `.command` file or the app | Section 1.4 |
| No serial port in the list | USB data cable (some cables only charge); board power; another program (Arduino Serial Monitor) using the port; CH340 driver for compatible boards |
| Firmware not recognised | Upload the firmware of this package (Section 2); close the Serial Monitor; Help → Serial log shows the handshake |
| "Upload the firmware … to use a fixed Tonic level" | The Mega has older firmware: upload it again (Section 2) and reconnect |
| Parameter check fails | Target PWM ≤ 120; Run ≤ Cycle; each Start < Cycle; times ≥ 10 ms; increment 0 only for a Tonic fixed level; at least one ring ticked in Individual mode |
| Rings do not inflate although the status shows a run | Air supply and regulator power; tubing; the ring card shows the PWM actually sent |
| Weight shows "not tared" or invalid | Tare (9.4); check the HX711 wiring (D22/D24) |
| Pressure shows invalid / out of range | Transducer wiring and supply; output must be 0.3–4.7 V; the range ends at 10 kPa |
| Run stopped by itself | Read the stop reason: target reached, weight fault, pressure fault or link time-out |
| No 3D model | The window shows the OpenGL error; desktop OpenGL 2.1 is required |
| Program changed but the app did not | Run Build App.command again (Section 1.2) |
| Missing packages when running from source | Delete the `.venv` folder in Source-macOS and double-click Launch Python.command again |
