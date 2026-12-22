# Phantom Gallbladder Control v1.0 — Windows User Guide

This guide covers starting the portable Windows program, uploading Arduino Mega firmware, using each actuation mode and recording weight, volume and pressure. [简体中文操作指南](#simplified-chinese) follows the English guide.

Contents

1. Starting the program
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

## 1. Starting the program

### 1.1 Start the portable app

1. Use **Extract All** in File Explorer to unpack the entire ZIP to a writable folder.
2. Open the extracted folder and double-click **Phantom Gallbladder Control.exe**.
3. Keep the executable, `_internal` and the other files together. The packaged app includes Python and its dependencies.
4. With no Arduino connected, you can inspect the interface, adjust parameters and explore the 3D model. Live actuation and sensor data need compatible hardware and firmware.

### 1.2 Run from source

To modify the program, use the `Source` folder. Install [64-bit Python 3.13](https://www.python.org/downloads/windows/) for the development workflow and double-click **Launch Python.cmd**. The first run creates a local `.venv` and downloads the packages. [Source and build instructions](README.html) cover running tests and rebuilding the Windows bundle.

### 1.3 PWM calibration console

Close the GUI and the Arduino IDE Serial Monitor before opening **PWM Console.cmd** in the extracted folder. Choose the Mega's COM port at the prompt. The console holds a fixed PWM command for bench calibration. Voltage correction is enabled and the PWM limit is 120.

- `1 77` commands Ring 1 at target PWM 77. Choose a channel from 1 to 4.
- `all 77` commands all four rings. Use firmware that supports a fixed Tonic level.
- `stop` turns all outputs off. `q` stops the outputs and closes the port.

To invoke the same console manually in PowerShell from the extracted folder:

~~~powershell
& ".\Phantom Gallbladder Control.exe" --pwm-console
~~~

### 1.4 Launch problems

If Windows reports a missing bundled file, re-extract the ZIP and start the executable in its original folder. The build is unsigned, so Windows SmartScreen may show a reputation prompt. Verify the package source and follow the security policy on your computer.

---

## 2. Uploading the firmware to the Arduino Mega

The Mega must run the firmware in `Source/firmware/PumpControlMega/`. Upload it once, and again whenever this package updates it (v1.0 added the fixed Tonic level, so a Mega programmed before that needs the new firmware).

1. Install the **Arduino IDE** (version 2) from https://www.arduino.cc/en/software if it is not installed.
2. **Quit Phantom Gallbladder Control** and close any other program that uses the Mega's port. Only one program can use the port at a time.
3. In the Arduino IDE choose **File → Open** and open `Source/firmware/PumpControlMega/PumpControlMega.ino`. The three `.h` files in the same folder open as tabs; they must stay in that folder. No extra library is needed.
4. Connect the Mega with a USB **data** cable.
5. Choose **Tools → Board → Arduino AVR Boards → Arduino Mega or Mega 2560**, and **Tools → Processor → ATmega2560 (Mega 2560)**.
6. Choose **Tools → Port** and pick the Mega's COM port, such as `COM3`. In Windows **Device Manager → Ports (COM & LPT)**, check which port appears when the board is connected. Some compatible boards use a CH340 USB-to-serial chip and may need its Windows driver from the hardware supplier.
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
3. Click **Connect Mega** and choose the Mega's COM port. The program waits about 2 s while the board restarts, then checks the firmware. When the status shows the firmware as verified, Start is enabled.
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
| App fails to open from the ZIP or reports missing files | Extract the entire ZIP to one folder. Check that `_internal` is next to the executable. See section 1.4 |
| No serial port in the list | Check board power, the USB data cable and Device Manager → Ports (COM & LPT). Check the CH340 driver on compatible boards |
| The COM port opens in Device Manager but the app cannot use it | Close the Arduino IDE Serial Monitor, PWM Console and any other control app that uses the port |
| Firmware not recognised | Upload the firmware of this package (Section 2); close the Serial Monitor; Help → Serial log shows the handshake |
| "Upload the firmware … to use a fixed Tonic level" | The Mega has older firmware: upload it again (Section 2) and reconnect |
| Parameter check fails | Target PWM ≤ 120; Run ≤ Cycle; each Start < Cycle; times ≥ 10 ms; increment 0 only for a Tonic fixed level; at least one ring ticked in Individual mode |
| Rings do not inflate although the status shows a run | Air supply and regulator power; tubing; the ring card shows the PWM actually sent |
| Weight shows "not tared" or invalid | Tare (9.4); check the HX711 wiring (D22/D24) |
| Pressure shows invalid / out of range | Transducer wiring and supply; output must be 0.3–4.7 V; the range ends at 10 kPa |
| Run stopped by itself | Read the stop reason: target reached, weight fault, pressure fault or link time-out |
| No 3D model or a graphics problem | Try `--software-3d` for compatibility. Use **Start without 3D.cmd** to use the control and sensor interface without the viewer |
| Program changed but the app did not | Launch from `Source` during development and rebuild the portable app to include the change |
| Missing packages when running from source | Run **Launch Python.cmd** from `Source` and check the output for the dependency or Python error |

---

<a id="simplified-chinese"></a>

## 简体中文操作指南

### 启动、串口与固件

1. 在文件资源管理器里选中 ZIP，使用 **全部解压**。打开解压后的文件夹，双击 **Phantom Gallbladder Control.exe**。请把 `_internal` 和其它随附文件与 EXE 放在同一目录。便携版自带 Python 和运行依赖。
2. 界面右上角可切换至简体中文。未连接 Arduino 时，可以查看界面、编辑参数并检查 3D 模型。实际驱动和传感器数据需要实验设备。
3. 如需上传固件，先关闭控制程序、PWM 控制台和串口监视器。用 USB 数据线连接 Mega。在 Arduino IDE 中打开 `Source/firmware/PumpControlMega/PumpControlMega.ino`，保持同目录内的三个 `.h` 文件。开发板和处理器选择 **Arduino Mega or Mega 2560 / ATmega2560**。
4. 在 **工具 → 端口** 选择 Mega 的 COM 口后上传。可拔插 USB 并观察 Windows **设备管理器 → 端口 (COM 和 LPT)**，找出出现或消失的端口，例如 `COM3`。使用 CH340 芯片的兼容板可能需要厂商提供的 Windows 驱动。
5. 验证固件时，可在 Arduino IDE 串口监视器选择 9600 波特、换行，发送 `PING`。确认出现 `FIRMWARE PUMP_UI_4` 和 `CAPS` 项后关闭串口监视器。控制程序、串口监视器和 PWM 控制台均需独占端口。
6. 打开控制程序，点击连接 Mega，选择端口，等待固件验证。检查气源、调压器电源和所选模式的参数，再点击 **开始 / 应用**。运行中更换模式或修改参数后，需要再次点击 **开始 / 应用**，由 Mega 确认后生效。

| 信号 | Mega 引脚 |
|---|---|
| 环 1–4 控制指令，经 RC 滤波 | D5、D6、D7、D8 |
| HX711 称重放大器 SCK、DOUT | D22、D24 |
| 出口压力传感器 | A0 |

### 界面与共同参数

- 用鼠标拖动旋转 3D 模型、滚轮缩放、右键拖动平移。双击空白处复位视角。环标签可拖动，并可双击标签复位。3D 形变用于示意。
- 目标 PWM 可设为 0–120。各模式默认目标 PWM 77，约 35 kPa。打开电压校正后，在 **≈ kPa** 框输入压力，程序将选用标定表里最接近的整数 PWM。环卡片显示的是由 PWM 估算的供气压力。出口传感器测的是液体压力。
- 可在高级设置里为全部环或仅环 1 启用电压校正。设置在下次开始时生效。锁定参数会检查并保存各模式参数，解除锁定后可编辑或恢复所选模式的默认设置。
- 时间参数以毫秒为单位，1000 ms 等于 1 s。通常取 10–600 000 ms，允许为 0 的字段见各模式说明。单次启动后可在主窗口查看模式运行状态和适用的周期计数。

### 四种驱动模式

| 模式 | 操作与示例 |
|---|---|
| 蠕动 P | 各环按周期内的起始时间启动，并保持同样的充气时长。默认 1000 ms 充气、2000 ms 周期，起始时间为 0、500、1000、1500 ms。论文中的时序示例为 4000 ms 充气、8000 ms 周期，起始时间为 0、2000、4000、6000 ms。跨周期的环会在下一周期初继续充气。可设置一个周期后四环同时保持，或让各环分步升至目标。分步升压时间须短于充气时长。 |
| 同步 Tonic / S | 四环同时升降，默认从 40 起，以 5 为步进，每 500 ms 更新，最高 77。把起始和最大 PWM 设为同一数值可固定压力循环，步进可设为 0。例如 77/77、保持 8000 ms、停气 8000 ms 对应 16 s 周期。停气时间为 0 时持续输出。可选择达到最大 PWM 后保持。 |
| 渐进 G | 每一级先上调环 1，再上调环 2、3、4。默认从 40 按步进 10 升至 77，各环相隔 200 ms，随后保持 3000 ms、停气 2000 ms 后重复。选择达到最大 PWM 后保持时，最后一环到达目标后持续输出，跳过定时恢复。 |
| 独立 N | 勾选至少一个环，对各环分别设置目标 PWM、充气和排气时间。默认环 1、PWM 77、充气和排气各 1000 ms。排气设为 0 可持续输出。也可选择让勾选环立即保持各自的目标 PWM。各环周期独立，因此界面不显示统一的周期计数。 |

固定同步循环、渐进保持和独立保持的相应状态需要本包中的新版固件。参数限制、完整默认值和时序图表见英文第 5–8 节。

### 传感器、去皮与记录

1. 打开 **重量 / 体积与压力** 窗口。上图显示收集体积或净重，下图显示出口压力，时间从启动或最近一次去皮成功开始。来回切换窗口和关闭图表窗口不会结束记录。
2. 停止驱动后打开 **标定**。可设置称重系数、ADC 参考电压、压力传感器零点和满量程输出、液体密度与目标体积。默认 ADC 为 5.000 V，压力传感器 0 / 10 kPa 输出为 0.500 / 4.500 V。称重系数 412.68 counts/g 为初始参考值。应用标定后重新去皮。
3. 停止驱动，将空杯放在称重传感器上，点击 **去皮** 并保持静止约 2 秒。成功后净重与收集体积归零，两张图重新开始计时。如已在录制 CSV，旧文件保留并另存新文件。
4. 建议先去皮，再开始录制 CSV，然后点击 **开始 / 应用**。结束时点击 **全部停止**，待最后的数据写入后停止录制。每次 **开始 / 应用** 对应一个新的 `run_id`。**导出 CSV** 保存当前内存中的记录，无效传感器数据留空。启用新版固件后，`config_status=firmware_confirmed` 的行包含该轮实际配置。
5. 如需按目标体积停止，先完成标定、去皮和目标体积设置，再勾选该功能并开始。Mega 用液体密度换算目标质量，在连续两次采样达到目标时停机。启用后，重量信号异常、压力无效或超过 10 kPa 也会停机。在界面或 CSV 的 `stop_reason` 查看原因。

### 停止、控制台与排错

- 点击 **全部停止** 终止四环输出。断开连接或退出 GUI 也会停止。通信中断时，由固件看门狗在超时后停止输出。控制程序报告的停机原因可在界面和 CSV 中查看。
- 独立校准时先关闭控制程序和 Arduino 串口监视器，再双击 **PWM Console.cmd**。选择 Mega 的 COM 口。`1 77` 设置环 1 至 PWM 77，`all 77` 同时设置四环，`stop` 停止，`q` 停止后退出。
- 如 3D 显示异常，可试用 `--software-3d`，或双击 **Start without 3D.cmd** 关闭 3D 视图后继续使用控制与传感器功能。**Check Install.cmd** 可运行无需插接 Mega 的本机程序检查。
- 要修改源代码，使用 64 位 Python 3.13，打开 **Source → Launch Python.cmd**。首次需要联网下载依赖。在 [源码与构建说明](README.html) 查看测试和构建方式。
