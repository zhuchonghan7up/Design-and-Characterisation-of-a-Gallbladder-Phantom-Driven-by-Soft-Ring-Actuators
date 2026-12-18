# Windows x64 · Phantom Gallbladder Control v1.0

## 验证记录

Windows x64，Python 3.13.12，PySide6 Essentials 6.12.0，NumPy 2.5.5，pySerial 3.5，PyInstaller 6.20.0。

- 自动化测试共 89 项。87 项通过，2 项因构建机缺少主机 C++ 和 AVR 工具链而跳过。详细记录见同目录 Windows_tests.txt。
- 覆盖四种运行模式、参数和压力换算、标定、保持、去皮、目标停机、串口断开处理、模拟 Mega 串口通信、CSV 记录、语言切换和中文路径。
- 原始模型有 169 个部件和 475,668 个三角面。硬件 OpenGL 与 Qt 自带软件 OpenGL 均在 Windows 上完成渲染测试。可用 Software 3D.cmd 手动选择软件渲染。
- 运行根目录 Check Install.cmd 可检查资源、界面和模拟数据导出。测试使用临时文件，不会连接串口。启动检查里 renderer 为 native、software 或 off，分别表示显卡、软件渲染和控制界面模式。
- 未给硬件刷写固件，未在实体 Mega、气路或传感器上联调。界面中的环压为原标定表估算，实际出口液压由出口传感器提供。

## Test scope

87 of 89 automated tests passed. Two optional firmware checks were skipped because the host C++ and AVR compilers were absent. The firmware is included unchanged. No physical actuator, pump, sensor or Arduino was connected for verification.

Run **Check Install.cmd** from the package root to test this machine without opening a port. **Software 3D.cmd** selects the bundled renderer. **Start without 3D.cmd** leaves hardware controls, sensor views and CSV logging available when 3D is not required.

From a configured Python environment in Source, run **python -m unittest discover -s tests -v** to repeat the suite.
