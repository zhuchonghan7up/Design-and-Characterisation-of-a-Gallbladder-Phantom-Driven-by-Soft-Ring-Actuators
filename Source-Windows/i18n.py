"""UI translation layer: widgets keep their original text; switching language only updates what is shown, without rebuilding the UI or sending commands.

EN_ZH is the English → Simplified Chinese table; ALIASES normalise older mixed-language messages to English.
Numbers, the serial protocol, CSV fields and model node names are never translated.
"""
import re
import weakref
from PySide6.QtCore import QObject, Signal, Slot
from PySide6 import QtWidgets as W, QtGui as G

EN_ZH = {}
ALIASES = {}


def _pairs(data, target):
    for line in data.strip().splitlines():
        a, b = line.split('\t', 1)
        target[a.replace('\\n', '\n')] = b.replace('\\n', '\n')


_pairs('''
Run configuration confirmed	实际运行参数已确认
Run configuration unavailable; use V1 firmware and start a run	暂无运行参数；请使用 V1 固件并启动实验
Cycles: no fresh data	循环计数：暂无新数据
Cycle counter requires V1 firmware	循环计数需要上传 V1 固件
Completed cycles	已完成循环
Run	运行编号
idle	尚未运行
cycling	循环中
holding	保持中（不再累计循环）
stopped	已停止（保留计数）
unsupported	独立模式不计统一循环
Ramped inflation	渐升充气
Initial PWM	初始 PWM
PWM step	PWM 步长
Step duration / ms	每步保持 / ms
Each tube ramps from Initial PWM. Ramp time must be shorter than On time. With cycle hold, all tubes continue ramping to target after Cycle.	各路从初始 PWM 渐升，升压时间须短于 On 时间。勾选周期保持后，各路在周期结束后继续渐升至目标并保持。
Ramp time must be shorter than On time.	升压时间必须短于 On 时间，请减小步进时间或增加 On 时间。
Upload V1 firmware to use ramped inflation.	请上传 V1 固件以使用渐升充气。
After one cycle, hold all tubes	完成一个周期后，四路保持目标 PWM
At Cycle time, all four tubes hold the target PWM until stopped. Applies on Start / Apply. Requires V1 firmware.	到达周期时间后四路持续保持目标 PWM，直到停止。点击开始/应用后生效；需要 V1 固件。
Run one Cycle, then hold all four tubes at target PWM until Stop or a protection stop. No second cycle.	运行一个周期后，四路持续保持目标 PWM，直到手动停止或保护停机；不进入第二周期。
Peristaltic cycle	蠕动周期
Holding all tubes after one cycle	周期结束，四路保持中
Upload V1 firmware and reconnect to use Peristaltic cycle hold.	请上传 V1 固件并重新连接，才能使用蠕动周期后保持。
Shared calibration table; target PWM limited to 120 (about 71 kPa). PWM-based estimate, not live pressure.	四路共用标定表；目标 PWM 上限为 120（约 71 kPa）。此处为 PWM 估算气压，并非实时测压。
Shared table: PWM 0–120; 40 = 9.50 kPa assigned; 45 and 55 interpolated. PWM-based estimate, not live pressure.	四路共用 PWM 0–120 表；40 对应 9.50 kPa 为指定值；45、55 为插值。此处为 PWM 估算气压，并非实时测压。
All tubes temporarily share Tube 4 trial table: PWM 0–40 only; PWM 40 = 9.50 kPa assigned by user. Higher PWM has no estimate.	四路暂用 Tube 4 初步数据表：仅 PWM 0–40；40 对应 9.50 kPa 为用户指定。更高 PWM 暂无估算值。
Legacy PWM pressure estimate; not updated from this Tube 4 trial.	沿用旧版 PWM 气压估算，未套用本次 Tube 4 数据。
All channels ramp to the maximum, then hold continuously. Off intervals apply only during the ramp. Stop or target-stop ends the hold.	四路同步升至最大 PWM 后持续保持。关闭间隔仅作用于上升阶段。按停止或触发目标停机后结束保持。
Weight / volume & pressure	重量 / 排液量与压力
Weight / Volume && Pressure	重量 / 排液量与压力
Weight / Volume & Pressure	重量 / 排液量与压力
Selected protocol: 	已选模式：
Starts the protocol selected in the main window with its current parameters (same as Start / Apply there).	按主界面当前选中的模式和参数启动（与主界面的“开始 / 应用”相同）。
Elapsed time / s	经过时间 / s
No valid pressure samples	暂无有效压力数据
No valid weight samples — check tare	暂无有效重量数据，请检查去皮状态
Waiting for live Mega sensor data	等待 Mega 实测传感器数据
Recording combined CSV	正在录制重量、排液量与压力 CSV
One CSV includes time, weight, volume and outlet pressure.	一个 CSV 同时记录时间、重量、排液量和出口压力。
3D / channel pressure labels are PWM estimates. The combined sensor window displays measured GB outlet pressure.	三维模型和通道压力标签是 PWM 估算值。合并传感器窗口显示 GB 出口实测液体压力。
Hold at maximum PWM	达到最大 PWM 后保持
Holding maximum PWM	保持最大 PWM
Tonic: ramp up, then hold the maximum continuously until stopped. Applies on Start / Apply. Requires V1 firmware.	Tonic 模式升至最大 PWM 后持续保持，直到停止。点击开始 / 应用后生效。需要 V1 固件。
Upload the V1 firmware and reconnect to use maximum PWM hold.	请上传 V1 固件并重新连接，以使用最大 PWM 保持功能。
Target hold requires Tonic, Progressive or Individual mode.	请选择同步升降、逐路渐进或独立控制模式来保持目标 PWM。
Hold selected tubes at their target PWM	选中通道达到各自目标 PWM 后保持
Holding selected tubes at target PWM	选中通道正在保持各自的目标 PWM
Applies on Start / Apply. Stop all or a protection stop ends the hold.	点击“开始 / 应用”后生效。点击“全部停止”或触发保护停机即可结束保持。
Tubes 1 to 4 step up in sequence. Once all four reach maximum PWM, they hold without cycling.	第 1 至 4 路按顺序逐级升高。四路全部达到最大 PWM 后持续保持，跳过排气和后续循环。
Each selected tube stays at its own target PWM. Unselected tubes stay off. On and exhaust times are ignored.	选中的通道持续保持各自的目标 PWM，未选通道保持关闭。充气和排气时间不生效。
To hold in Progressive mode, upload the included PumpControlMega.ino and reconnect.	要使用逐路渐进保持功能，请上传随附的 PumpControlMega.ino 固件后重新连接。
Tare resets weight, both charts and elapsed time. Pressure values are unchanged. Active CSV recording continues in a new file.	去皮成功后，净重归零，两张曲线清空并从 0 秒重新计时。保留实测压力值。正在录制的 CSV 会自动换新文件继续记录。
CSV recording stopped	CSV 录制已停止
Phantom Gallbladder Control	仿生胆囊控制
Disconnected	未连接
Connect Mega	连接 Mega
Disconnecting.	正在断开连接。
Disconnect	断开连接
Default view	默认视角
Front	正视图
Side	侧视图
Top	俯视图
Reset labels	重置标签
Drag to rotate · Scroll to zoom · Right-drag to pan	拖动旋转 · 滚轮缩放 · 右键拖动平移
Drag to rotate · Scroll to zoom	拖动旋转 · 滚轮缩放
3D view is off. Controls and sensor recording remain available.	已关闭 3D 视图。你仍可使用控制和传感器记录功能。
Start / Apply	开始 / 应用
Stop all	全部停止
Motion protocol	运动模式
Peristaltic	蠕动
Tonic	同步升降
Progressive	逐路渐进
Individual	独立控制
Stopped	已停止
Overlapping pulses	错相脉冲
Synchronous ramp	同步升降
Sequential inflation	逐路充气
Select tubes	选择通道
Run status: 	运行状态：
Connect Mega to receive live status	连接 Mega 获取实时状态
Channel monitoring	通道监测
Est. pressure	估算压力
Pressure    	压力    
Run parameters	运行参数
Lock parameters	锁定参数
Restore Default	恢复默认
 parameters	参数
Target PWM	目标 PWM
Run duration / ms	运行时间 / ms
Cycle duration / ms	周期 / ms
Tube 1 Start / ms	Tube 1 启动 / ms
Tube 2 Start / ms	Tube 2 启动 / ms
Tube 3 Start / ms	Tube 3 启动 / ms
Tube 4 Start / ms	Tube 4 启动 / ms
Starting target PWM	起始目标 PWM
Maximum target PWM	最大目标 PWM
PWM increment	PWM 步进
Step duration / ms	每步保持 / ms
Off interval / ms	关闭间隔 / ms
Channel interval / ms	每路间隔 / ms
Peak hold / ms	顶点保持 / ms
Exh recovery / ms	排气恢复 / ms
On / ms	充气 / ms
Exh / ms	排气 / ms
≈ Pressure / kPa	≈ 气压 / kPa
Enter a pressure to set the nearest PWM from the shared calibration table. Target PWM is limited to 120 (about 71 kPa). Estimate only, not live pressure.	输入气压，按共用标定表换算为最接近的 PWM。目标 PWM 上限为 120（约 71 kPa）。仅为估算值，并非实时测压。
Enter a pressure to set the nearest PWM from the shared calibration table (PWM 0–120). Estimate only, not live pressure.	输入气压，按共用标定表换算为最接近的 PWM（PWM 0–120）。仅为估算值，并非实时测压。
Pressure entry needs voltage correction; the calibration table does not apply to direct PWM.	气压输入需开启电压补偿；直接 PWM 模式不适用标定表。
Channels follow their own start offsets and may overlap across cycles. Default: Tube 1 and Tube 4 start together. Run ≤ Cycle; each Start < Cycle.	各路按启动偏移运行，可跨周期重叠。默认 Tube 1、4 同时启动。运行时间 ≤ 周期，各路启动时间 < 周期。
All channels ramp together from the starting PWM to the maximum and back. Off interval 0 keeps output continuous.	四路 PWM 从起始值同步升至最大值后下降。关闭间隔为 0 时持续输出。
All channels ramp together from the starting PWM to the maximum and back, repeating until stopped. Off interval 0 keeps output continuous. Set the starting PWM equal to the maximum for a fixed level.	四路 PWM 从起始值同步升至最大值后下降，循环直至停止。关闭间隔为 0 时持续输出。起始 PWM 设为与最大值相同即为固定值。
Fixed level: all channels hold the target PWM for the step duration, switch off for the off interval, and repeat until Stop or the target volume. Off interval 0 keeps the level on continuously.	固定值：四路以目标 PWM 保持“每步保持”时间，再关闭“关闭间隔”时间，循环直至停止或达到排液量。关闭间隔为 0 时持续保持。
Upload the firmware in this package and reconnect to use a fixed Tonic level.	请上传本包固件并重新连接，才能使用 Tonic 固定值。
Tube 1 → 2 → 3 → 4 reach each PWM level in order. At maximum: hold, switch off, recover, then repeat.	Tube 1 → 2 → 3 → 4 依次达到各级 PWM；到达最大值后保持、关闭、恢复，再重复。
Checked tubes repeat independently. On = inflation; Exh = PWM 0. Exh 0 = continuous on. Hardware requires PUMP_UI_3.	勾选的通道独立循环。充气阶段输出 PWM，排气阶段 PWM 为 0；排气时间为 0 时持续充气。需 PUMP_UI_3 或更新固件。
Edits apply when Start is pressed. Selecting a protocol does not change an active hardware run.	按“开始”后应用参数。切换所选模式不会改变正在运行的硬件。
Weight chart	重量曲线
Outlet pressure chart	出液压力曲线
Tare	去皮
Calibration	传感器校准
Only zeros weight. Stop pump and place the empty container first; pressure is not zeroed.	仅对重量去皮。先停泵并放好空容器；不会将压力清零。
Stop at target volume	达到目标排液量停止
Inflation timeline	充气时间线
Ready	就绪
Waiting for a run	等待运行
Illustrative motion / %	示意运动 / %
Current time	当前时间
3D / channel pressure labels are PWM estimates. The separate GB outlet pressure window displays the actual sensor reading.	三维模型和通道压力标签是 PWM 估算值。独立的 GB 出液压力窗口显示实际传感器读数。
PUMP_UI_4 sensors: 9600 baud · Outputs off on power-up · Firmware timeout: 5 s	PUMP_UI_4 传感器：9600 波特 · 上电关闭输出 · 固件超时：5 s
Help	帮助
Language switching guide	语言切换说明
Learning guide	学习指南
Sensor architecture	传感器架构
User guide	使用说明
Release notes	更新说明
Serial log	串口日志
Advanced	高级
Voltage correction	电压补偿
Valve 1 curve · all four channels	四路共用 Valve 1 曲线
Valve 1 curve · Tube 1 only	仅 Tube 1 使用 Valve 1 曲线
Off · direct target PWM	关闭补偿 · 直接输出目标 PWM
Applied on next Start:	下次点击“开始”时应用：
Serial port:	串口：
No serial ports found. Connect the Mega with a USB data cable.	未找到串口。请用 USB 数据线连接 Mega。
Could not save parameters: 	无法保存参数：
Stop the pump before calibration.	请先停泵，再应用校准。
Connect Mega first.	先连接 PUMP_UI_4 固件的 Mega。
Press Stop all before taring.	先按“全部停止”，再去皮。
Waiting for command acknowledgement.	等待指令确认。
Waiting for live weight data.	等待新的 HX711 数据。
Taring…	正在去皮…
Check HX711 signal.	HX711 数据无效，请检查接线。
Stop to disarm.	先按“全部停止”取消目标停机，再去皮。
PUMP_UI_4 connection required.	需要连接 PUMP_UI_4 固件。
Apply calibration first.	先应用传感器校准。
Sensor data stale.	传感器数据已过期。
Tare required.	先给空容器去皮。
Check pressure signal.	出液压力信号无效或超量程。
Target mass must be 0.01–5000 g; also respect the scale capacity.	目标质量需在 0.01–5000 g，且总负载不得超过秤的量程。
Current net mass already meets target; stop and check the container, tare and target.	当前净质量已达到目标；先停止并检查容器、去皮与目标。
Tare complete	去皮完成
Tare failed	去皮失败，请检查称重接线与信号
Target reached — outputs off	达到目标，四路 PWM 已停止
Weight sensor fault	称重传感器故障
Pressure fault	压力信号失效或超量程
Tare empty collection container	给空收集容器去皮
Not tared / invalid weight	未去皮 / 称重无效
Invalid / out of range	无效 / 超量程
Taring… keep container still	正在去皮…请保持空容器静止
Target stop latched	目标停机已锁定
Target stop armed	目标停机已启用
Manual run · target stop disabled	手动运行 · 未启用目标停机
Not tared	未去皮
Weight 	重量 
GB outlet pressure 	GB 出液压力 
Waiting for measured data	等待实测数据
CSV recording	CSV 正在录制
Stopped: 	已停止：
 · Press Start explicitly to run again; check and tare first.	 · 重新运行需明确按“开始”；建议先检查并去皮。
Collecting 20 fresh samples for tare…	正在采集 20 个新样本去皮…
Density 	密度 
Mega enforces target stop locally	Mega 本地判断目标停机
Closing…	正在断开…
Mega connected	Mega 已连接
Initializing…	正在初始化…
Opening…	正在连接…
Channel step	逐路调整
Peak hold	顶点保持
Exh recovery	排气恢复
Synchronous output	同步输出
Off interval	关闭间隔
Mega status	Mega 状态
Raw output PWM	实际输出 PWM
Waiting for Mega status · motion paused	等待 Mega 状态 · 动画暂停
Live Mega status	实时 Mega 状态
Serial worker is still closing; retry closing the window.	串口线程仍在关闭，请稍后重试关闭窗口。
GB outlet liquid pressure	GB 出液压力
Weight & volume	重量与排液量
Weight & Volume	重量与排液量
Waiting for sensors	等待传感器
Net weight / g	净重量 / g
Discharged volume / mL	排液量 / mL
Last 30 s	最近 30 s
Last 60 s	最近 60 s
Last 5 min	最近 5 分钟
All buffered	全部缓存
Export CSV	导出 CSV
Start CSV recording	开始 CSV 录制
Stop CSV recording	停止 CSV 录制
History: up to 36000 samples (~2 h). Start CSV recording for a longer experiment.	历史缓存最多 36000 个样本（约 2 小时）。较长实验请开启 CSV 录制。
Tare empty container	空容器去皮
Sensor settings	传感器校准
Stop pump → place empty collection container → Tare → wait for Tare complete.	停泵 → 放好空收集容器 → 去皮 → 等待去皮完成。
828-5713 · 0–10 kPa gauge · this is one liquid measurement point, not four channel pressures.	828-5713 · 0–10 kPa 表压 · 仅测量一个出液位置，不是四路气压。
Negative zero offset is retained. A nominal-range reading does not prove correct wiring.	保留负零点偏移。读数在标称范围内不代表接线一定正确。
Export sensor history	导出传感器历史数据
Record live sensor data	录制实时传感器数据
no fresh sensor data	无新的传感器数据
Upload PUMP_UI_4 and connect Mega.	上传 PUMP_UI_4 固件并连接 Mega。
Disconnected / sensor telemetry stale	连接断开 / 传感器数据已过期
invalid / out of range	无效 / 超量程
GB outlet liquid	GB 出液位置
Below nominal zero; verify calibration	低于标称零点；请核对校准
No valid tare	尚未有效去皮
Armed for target stop	已启用目标停机
Tare complete · ready	去皮完成 · 就绪
Raw 	原始值 
Tare the empty collection container	给空收集容器去皮
Place the empty container and press Tare; the net weight trace starts after about 2 seconds.	放好空容器后点击去皮，约 2 秒后开始绘制净重量曲线。
Zero established; add a test weight or collect liquid.	已建立零点，可以加砝码或收集液体。
tare required / invalid weight	需要去皮 / 称重无效
HX711 counts / g	HX711 校准系数 / counts/g
Mega ADC reference / V	Mega ADC 参考电压 / V
Pressure 0 kPa output / V	压力 0 kPa 输出电压 / V
Pressure 10 kPa output / V	压力 10 kPa 输出电压 / V
Liquid density / g per mL	液体密度 / g/mL
Target discharged volume / mL	目标排液量 / mL
HX711: SCL/CLK=D22, DAT=D24 · Pressure=A0	HX711：SCL/CLK=D22，DAT=D24 · 压力输入=A0
412.68 counts/g: calibrated with a 100 g reference mass. Pressure zero: 0.500 V nominal (data sheet).	412.68 counts/g：用 100 g 砝码标定。压力零点：0.500 V（说明书名义值）。
Applying clears tare. Stop pump, apply, then tare the empty container.	应用校准会清除去皮。请先停泵，应用后再给空容器去皮。
Sensor range is 0–10 kPa gauge; total platform load must fit the scale.	压力传感器量程为 0–10 kPa 表压；秤台总负载不得超过称重传感器量程。
Apply calibration (then tare)	应用校准（随后去皮）
 · measured	 · 实测
mL · mass / configured density	mL · 净质量 / 设定密度
Waiting for live Mega sensor data\\nOffline preview does not generate measurements	等待 Mega 实测传感器数据\\n曲线仅显示实测数据
 kPa est.	 kPa 估算
 · estimate	 · 估算
Selected: 	已选择：
None	无
Target reached	已达到目标
Weight sensor fault / stale	称重信号故障 / 数据过期
Pressure sensor fault / range	压力信号故障 / 超量程
Link timeout	连接超时
Manual stop	手动停止
Parameters must be integers between 0 and 600000.	参数必须是 0–600000 的整数。
Invalid correction channel mask.	补偿通道选择无效。
Invalid PWM, timing, start offsets or tube selection.	PWM、时间、启动偏移或通道选择无效。
With correction enabled, maximum target PWM is 120.	启用补偿时，目标 PWM 不能超过 120。
Maximum target PWM is 120 (about 71 kPa).	目标 PWM 不能超过 120（约 71 kPa）。
Select at least one tube.	请至少选择一个通道。
Sensor settings must be finite numbers.	传感器参数必须是有限数值。
Weight calibration must be 1–1000000 counts/g.	称重系数必须在 1–1000000 counts/g 范围内。
Check ADC reference and pressure calibration voltages.	请检查 ADC 参考电压和压力校准电压。
Check liquid density and target volume.	请检查液体密度和目标排液量。
Wait for firmware verification and command acknowledgement.	请等待固件验证和指令确认。
Upload the included PUMP_UI_4 firmware for sensors.	使用传感器前，请上传随附的 PUMP_UI_4 固件。
Stop the pump before calibration or tare.	校准或去皮前请先停泵。
Individual mode requires PUMP_UI_3 firmware.	独立控制需 PUMP_UI_3 或更新固件。
Automatic emptying requires PUMP_UI_4.	自动排空需 PUMP_UI_4 固件。
Stop before starting a new automatic emptying run.	开始新的自动排空前请先停泵。
No fresh sensor data.	没有新的传感器数据。
Firmware not recognized. Upload firmware/PumpControlMega and reconnect.	无法识别固件。请上传 firmware/PumpControlMega 并重新连接。
Sensor telemetry stale during automatic emptying. STOP requested.	自动排空期间传感器数据过期，已请求停止。
No Mega status for 4 seconds. STOP requested; connection closed.	4 秒未收到 Mega 状态，已请求停止并关闭连接。
No command acknowledgement. STOP requested; reconnect before running.	未收到指令确认，已请求停止。运行前请重新连接。
Incompatible firmware: 	不兼容的固件：
''', EN_ZH)

_pairs('''
重量曲线 / Weight	Weight chart
出液压力曲线 / Pressure	Outlet pressure chart
去皮 / Tare	Tare
传感器设置 / Calibration	Calibration
达到排液量停止 / Stop at target volume	Stop at target volume
学习路线 / Learning guide	Learning guide
传感器架构 / Sensor architecture	Sensor architecture
操作说明 / User guide	User guide
连接 PUMP_UI_4 后可去皮 / Connect Mega first.	Connect Mega first.
正在断开连接 / Disconnecting.	Disconnecting.
先按 Stop all 停止泵，再去皮 / Stop pump first.	Press Stop all before taring.
等待指令确认 / Waiting for command acknowledgement.	Waiting for command acknowledgement.
等待新的 HX711 数据 / Waiting for live weight data.	Waiting for live weight data.
正在去皮，请保持空容器静止 / Taring…	Taring… keep container still
HX711 数据无效，请检查接线 / Check HX711 signal.	Check HX711 signal.
先按 Stop all 取消目标停机，再去皮 / Stop to disarm.	Stop to disarm.
需要连接 PUMP_UI_4 固件。	PUMP_UI_4 connection required.
先应用传感器校准 / Apply calibration first.	Apply calibration first.
没有新鲜传感器数据 / Sensor data stale.	Sensor data stale.
先给空容器去皮 / Tare required.	Tare required.
出液压力信号无效或超量程 / Check pressure signal.	Check pressure signal.
目标质量需在 0.01–5000 g，且总负载不得超过秤的量程。	Target mass must be 0.01–5000 g; also respect the scale capacity.
当前净质量已达到目标；先停止并检查容器、去皮与目标。	Current net mass already meets target; stop and check the container, tare and target.
去皮完成 / Tare complete	Tare complete
去皮失败，请检查称重接线与信号 / Tare failed	Tare failed
达到目标，四路 PWM 已停止 / Target reached — outputs off	Target reached — outputs off
称重信号失效，自动运行已停止 / Weight sensor fault	Weight sensor fault
压力信号失效或超量程，自动运行已停止 / Pressure fault	Pressure fault
给空收集容器去皮 / Tare empty collection container	Tare empty collection container
未去皮/称重无效	Not tared / invalid weight
无效/超量程	Invalid / out of range
正在去皮…保持空容器静止	Taring… keep container still
目标停机已锁定	Target stop latched
目标停机已启用	Target stop armed
手动运行 · 未启用目标停机	Manual run · target stop disabled
去皮完成	Tare complete
未去皮	Not tared
重量 	Weight 
GB 出液压力 	GB outlet pressure 
等待实测数据 / PUMP_UI_4	Waiting for measured data / PUMP_UI_4
CSV 正在录制	CSV recording
已停止：	Stopped: 
 · 重新运行需明确按 Start；建议先检查并去皮。	 · Press Start explicitly to run again; check and tare first.
正在采集 20 个新样本去皮…	Collecting 20 fresh samples for tare…
密度 	Density 
Mega 本地判断目标停机	Mega enforces target stop locally
GB 出液压力 / Liquid pressure	GB outlet liquid pressure
重量与排液量 / Weight & volume	Weight & volume
去皮 / Tare empty container	Tare empty container
传感器校准 / Sensor settings	Sensor settings
放好空容器后点击去皮，约 2 秒后开始绘制净重量曲线。	Place the empty container and press Tare; the net weight trace starts after about 2 seconds.
已建立零点，可以加砝码或收集液体。	Zero established; add a test weight or collect liquid.
Apply calibration / 应用校准（随后点去皮）	Apply calibration (then tare)
先应用校准，再给空收集容器去皮。	Apply calibration first.
传感器：等待 PUMP_UI_4 · SCL=D22 · DAT=D24 · Pressure=A0	Waiting for measured data / PUMP_UI_4 · SCL=D22 · DAT=D24 · Pressure=A0
''', ALIASES)


def _pattern(mapping):
    return re.compile('|'.join(re.escape(k) for k in sorted(mapping, key=len, reverse=True)))


_alias_pattern = _pattern(ALIASES)
_zh_pattern = _pattern(EN_ZH)


class Language(QObject):
    changed = Signal()
    def __init__(self):
        super().__init__()
        self.code = 'en'

    def set(self, code):
        code = code if code in ('en', 'zh') else 'en'
        if code != self.code:
            self.code = code
            self.changed.emit()


language = Language()


def tr(text):
    """Display only. Longer phrases are matched first and each is replaced once, so translated text is not translated again."""
    english = _alias_pattern.sub(lambda m: ALIASES[m[0]], str(text))
    return _zh_pattern.sub(lambda m: EN_ZH[m[0]], english) if language.code == 'zh' else english


class _TranslationBinding(QObject):
    # A real QObject slot owns the connection; Qt disconnects it with the widget.
    def __init__(self, widget):
        super().__init__(widget)
        self.widget = weakref.ref(widget)
        language.changed.connect(self.refresh)

    @Slot()
    def refresh(self):
        widget = self.widget()
        if widget is not None:
            widget.retranslate()


class _Localized:
    def __init__(self, *args, **kwargs):
        self._source = {}
        super().__init__(*args, **kwargs)
        if hasattr(self, 'text'):
            self.setText(self.text())
        self._translation_binding = _TranslationBinding(self)

    def retranslate(self):
        for name, source in self._source.items():
            getattr(super(), name)(tr(source))

    def setText(self, text):
        self._source['setText'] = str(text)
        super().setText(tr(text))

    def clear(self):
        self._source.pop('setText', None)
        super().clear()

    def setWindowTitle(self, text):
        self._source['setWindowTitle'] = str(text)
        super().setWindowTitle(tr(text))

    def setToolTip(self, text):
        self._source['setToolTip'] = str(text)
        super().setToolTip(tr(text))


class QLabel(_Localized, W.QLabel): pass
class QPushButton(_Localized, W.QPushButton): pass
class QCheckBox(_Localized, W.QCheckBox): pass
class QMainWindow(_Localized, W.QMainWindow): pass
class QDialog(_Localized, W.QDialog): pass
class QAction(_Localized, G.QAction): pass


class QComboBox(W.QComboBox):
    """Keep itemData (the protocol value) and update only itemText."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        language.changed.connect(self.retranslate)

    def addItem(self, text, userData=None):
        super().addItem(tr(text), userData)
        self.setItemData(self.count()-1, text, 356)

    @Slot()
    def retranslate(self):
        for index in range(self.count()):
            super().setItemText(index, tr(self.itemData(index, 356)))
