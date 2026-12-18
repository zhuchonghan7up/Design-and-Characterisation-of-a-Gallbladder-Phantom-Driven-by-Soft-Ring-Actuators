# Phantom Gallbladder Control v1.0 — Windows Release Notes

Progressive and Individual now have separate Hold checkboxes. Upload the updated PumpControlMega.ino once for both modes to report the holding phase. Individual also supports continuous output on older firmware using zero exhaust time. A successful Tare clears the sensor history and resets elapsed time. Active CSV recording continues in a new file.

## Windows portable package

- Extract the entire ZIP and open **Phantom Gallbladder Control.exe** beside `_internal`. The package includes the required runtime and libraries.
- **Check Install.cmd** runs the installation self-check without an Arduino. **Start without 3D.cmd** opens the control interface and sensor tools with the 3D viewer disabled. The executable also accepts `--software-3d` for graphics compatibility.
- **PWM Console.cmd** starts the bench calibration console. Close the GUI and Serial Monitor first to free the Arduino COM port.
- The `Source` folder includes the Python source, Arduino sketch, desktop documentation and learning exercises. **Launch Python.cmd** starts the source workflow. [Source and build instructions](README.html) explain its Python dependencies and the rebuild process.
- `STL_Export` contains the static mesh exports and a preview. The app renders its packaged GLB model.

## Changes in v1.0

- Every target-PWM field has a "≈ kPa" field next to it. Enter a pressure and the software sets the nearest whole PWM from the calibration table (PWM 77 corresponds to about 35 kPa); changing the PWM updates the pressure shown. Needs voltage correction on.
- The interface and command validation accept target PWM values up to 120 (about 71 kPa), matching the calibrated firmware limit. Restore Default sets the target or ramp maximum to 77 (about 35 kPa) in every mode.
- The window title and the `software_version` CSV column identify the application release as v1.0.
- Tonic can run at a fixed level: set the Starting target PWM equal to the Maximum target PWM (the PWM increment may then be 0). All four tubes switch on for the step duration and off for the off interval, and repeat until Stop or the target volume; each on/off pair counts as a cycle. **The firmware in `firmware/PumpControlMega/` was updated for this and must be uploaded to the Mega again**; the updated firmware also handles Progressive and Individual holds.
- The sensor window is now called "Weight / Volume & Pressure" and has its own Start / Apply and Stop all buttons.
- Messages that asked for a specific "v1.x.x firmware" now say "V1 firmware", meaning the firmware in this package's firmware folder.

## Run configuration in the CSV

Start CSV recording and Export CSV add the complete configuration of the actual run to every row; the existing sensor, calibration and cycle-count columns are kept. The Mega reports the configuration after it accepts a command, and it is matched to the sensor data by `run_id`, not taken from whatever the window shows at export time. Each run keeps its own configuration, also after a mode change or a new Start.

The firmware in `Source/firmware/PumpControlMega/PumpControlMega.ino` must be uploaded for `firmware_confirmed` configurations. Data recorded with older firmware cannot be filled in afterwards; their `config_status` is `unavailable` and the parameters are empty. Before uploading, stop the outputs and quit the control software; in the Arduino IDE choose the Mega 2560 and its port; close the Serial Monitor before connecting again.

Main columns (the `config_` prefix means the settings of this run, not the instantaneous output):

| Column | Meaning |
|---|---|
| `config_status` | `firmware_confirmed` = confirmed by the firmware; `unavailable` = no matching configuration |
| `config_mode_name` | Peristaltic, Tonic, Progressive sequential inflation or Individual |
| `config_command` | The complete start command, for exact checking |
| `config_target_pwm` | P target; Tonic / Progressive maximum (not the instantaneous PWM during a ramp) |
| `config_initial_pwm` / `config_lower_pwm` / `config_pwm_step` | Starting value, lower limit, step |
| `config_step_duration_ms` | Tonic hold per step |
| `config_on_ms` / `config_cycle_ms` | Peristaltic on time and cycle |
| `config_tube1_start_ms` … `config_tube4_start_ms` | Peristaltic start offset of each tube |
| `config_off_interval_ms` | Tonic off interval |
| `config_channel_interval_ms` / `config_peak_hold_ms` / `config_recovery_ms` | Progressive channel interval, extra hold at the peak, recovery after release |
| `config_tube_selection_mask` | Individual tubes taking part: 1/2/4/8 = Tube 1/2/3/4, added together |
| `config_compensation_mask` | Voltage-correction channels: 15 = all four, 0 = off |
| `config_hold_max` / `config_hold_cycle` | Hold at maximum / hold after one cycle: 1 = on, 0 = off |
| `config_ramp_enabled` | Ramped inflation on or off |
| `config_ramp_initial_pwm` / `config_ramp_pwm_step` / `config_ramp_step_ms` | Ramp start, step and step time |
| `config_auto_stop_enabled` / `config_auto_stop_target_g` | Automatic stop at this Start, and the target mass actually sent to the Mega (a mass threshold, not a pressure threshold; volume and mass are converted with `density_g_ml`) |
| `config_tube1_target_pwm`, `config_tube1_on_ms`, `config_tube1_off_ms`, … | Individual settings of each tube, including unselected tubes; see the selection mask for the tubes that ran |
| `connection_id` | Identifies the serial connection; with `run_id` it separates the runs |
| `software_version` / `serial_baudrate` | Software version and baud rate |

Parameters that do not apply, or are switched off, are left empty; on/off columns keep 0 or 1. Settings of other modes are not written. The calibration columns (`density_g_ml`, `counts_per_g`, `adc_reference_v`, `pressure_zero_v`, `pressure_full_scale_v` and so on) still record the calibration in force for each sample.

Suggested use: start CSV recording, then press Start; after Stop, wait for the last data, then stop recording. Every Start / Apply opens a new `run_id`. You can record each experiment in its own CSV, or split one file into runs by `connection_id` and `run_id`.

## 简体中文

- **Windows 便携发布**：完整解压后双击 **Phantom Gallbladder Control.exe**。`_internal` 应与 EXE 同目录。**Check Install.cmd** 可在不连接 Mega 时检查本机程序。**Start without 3D.cmd** 可关闭 3D 视图后启动。
- **PWM 控制台**：关闭占用 Arduino COM 口的其它程序后，双击 **PWM Console.cmd**。从源码运行则在 `Source` 目录双击 **Launch Python.cmd**，首次需下载依赖。
- **驱动与参数更新**：目标 PWM 上限为 120，默认目标或最高 PWM 为 77。电压校正开启后，可在 **≈ kPa** 框按标定值输入压力。同步固定循环、渐进保持和独立保持的状态反馈需上传随附固件。
- **去皮和记录**：去皮成功后重置时间与历史曲线。录制中去皮会关闭旧文件并创建新文件继续写入。每次 **开始 / 应用** 产生一个新的 `run_id`。
- **CSV 运行配置**：新版固件确认的配置标为 `firmware_confirmed`。无法匹配时标为 `unavailable`，对应字段留空。用 `connection_id` 和 `run_id` 一起区分不同运行。上表列出字段名称。具体步骤见 [中文操作指南](User_Guide.html#simplified-chinese)。
