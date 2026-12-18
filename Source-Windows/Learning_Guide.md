# Learning Python from This Program on Windows

This guide is for readers with a background in mechanics, electronics or lab work who are new to software engineering. The goal is not to memorise the code but to be able to answer two questions: how does a parameter get from an input field to a valve, and how does a valve's state become a number, a colour and an animation on the screen?

The PC side of this version is written in Python with Qt, NumPy, OpenGL and a serial protocol. The hardware firmware uses Arduino C++, and the 3D model is a GLB data file. [中文学习路线](#chinese-learning-roadmap) outlines the exercises for Chinese readers.

## 0. Setting up

### 0.1 App, source code and interpreter

- `Phantom Gallbladder Control.exe`: the packaged Windows app. Keep it beside `_internal` and double-click to open it.
- `Source`: the source code you can change. Learn from this copy.
- `main.py`: the entry point of the source code.
- Python interpreter: the program that runs `.py` files.
- `.venv`: the project's virtual environment, which keeps its dependencies separate.
- `requirements.txt`: the list of third-party packages to install; it does not start anything.

The EXE contains the source from its build. Run the source directly while learning so you can see each edit when you start the program again.

### 0.2 Opening PowerShell in the folder

Double-click **Launch Python.cmd** from the Source folder for automatic setup. To practise running the commands yourself, open the Source folder in File Explorer, type `powershell` in the address bar and press Enter. You can also use `Set-Location "C:\path with spaces\Source"` in an existing PowerShell window.

Run `Get-Location` to check the current folder and `Get-ChildItem` to list the files. You should see `main.py`, `window.py` and `requirements.txt`.

Then run, one line at a time:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

The first line creates the environment and is needed only once. The second installs the dependencies and needs internet the first time. The third is what you use every time you run the program. Because it names the environment's interpreter directly, you do not need to run activate first.

`-m` tells Python to run a module, for example pip. `pip install` installs third-party libraries, and `-r` reads the list from a file.

### 0.3 Opening the project in PyCharm

1. Use File → Open to open the whole Source folder (the one containing main.py).
2. Search the settings for Python Interpreter.
3. Add an existing local interpreter and choose `.venv\Scripts\python.exe` inside Source.
4. Open main.py and press Run. The first time, you can right-click main.py and choose Run.
5. Select the same `.venv\Scripts\python.exe` interpreter for debugging.

If the dependencies were installed into a different Python, the editor may show red underlines or the program may fail with ModuleNotFoundError. To check, type this in PyCharm's Python Console:

```python
import sys
print(sys.executable)
```

The output should point to this project's `.venv`. Which interpreter runs the code matters more than whether Python is installed on the computer.

### 0.4 Suggested pace

| Stage | Suggested time | Goal | Evidence of completion |
|---|---|---|---|
| 1 | 1–2 sessions of 30–60 min | Variables, lists, dictionaries, functions, classes | You can explain Valve and self, and change a title and a colour |
| 2 | 2–3 sessions | Qt widgets, layouts, signals, the event loop | You can build a small window whose button changes a PWM number |
| 3 | 2–3 sessions | Parameters, validation, protocol | You can work out the four tubes' PWM at a given moment |
| 4 | 2–3 sessions | Serial link, threads, acknowledgements, time-outs | You can draw the flow from pressing Start to receiving STATE |
| 5 | As far as you like | Arrays, coordinates, meshes, deformation, rendering | You can adjust the animation scale and know it is not real pressure |
| 6 | 1–2 sessions | Tests, packaging, explaining the design | You run the tests, build the app and give a 5-minute overview |

The times are a guide, not a deadline. 3D graphics is a field of its own; you can use it and change its parameters before learning the maths.

## 1. A map of the source code

| File | Responsibility | Reading order |
|---|---|---|
| `main.py` | Creates the application, theme and window; starts the event loop | 1 |
| `theme.py` | Colours, fonts, Qt palette | 2 |
| `window.py` | Buttons, input fields, layout, UI events | 3 |
| `protocol.py` | Default parameters, validation, building serial commands | 4 |
| `motion.py` | Mode timing, voltage correction, pressure estimate, motion response | 5 |
| `storage.py` | Saving parameters and label positions | 6 |
| `controller.py` | Connection state, firmware handshake, acknowledgements, time-outs | 7 |
| `serial_backend.py` | Serial reading and writing on a background thread | 8 |
| `chart.py` | Drawing the curves with QPainter | 9 |
| `model_data.py` | Reading the GLB, assembly transforms, deformation fields | 10 |
| `viewer.py` | 3D drawing, camera, labels, picking | 11 |
| `build_windows.py` | Packaging the source and dependencies into a portable Windows app | Last |

`tests/` holds the automated tests; `lessons/` holds stand-alone exercises that never drive the hardware; `assets/` holds the model, icons and mappings; `firmware/` holds the Mega firmware. Do not start by reading viewer.py line by line; begin with main.py and the exercises.

## 2. Basic vocabulary

### 2.1 Variables, lists and dictionaries

```python
pwm = 80
values = [80, 1000, 2000, 0, 500, 1000, 1500]
names = {'P': 'Peristaltic', 'S': 'Tonic'}
```

A variable binds a name to an object. A list stores values in order, so `values[0]` is the PWM and `values[1]` is the run duration. Indices start at 0.

A dictionary looks values up by key: `names['P']` gives `Peristaltic`. A dictionary is not a function; `DEFAULTS`, `FIELDS` and `NAMES` are data. Functions read this data, create the input fields and set their text, and that is what forms the UI.

```python
copy = list(values)
copy[0] = 90
```

Changing the copy does not change the original `values`. The program copies parameters in the same way when a run starts, so that numbers you are still typing cannot silently change a run in progress.

### 2.2 Functions and return values

```python
def voltage(pwm):
    return pwm * 5 / 255

result = voltage(80)
```

`def` defines a function, `pwm` is its parameter, 80 is the argument, and `return` hands the result back to the caller. `print` displays text; it is not the same as return.

### 2.3 Classes, objects and self

Run:

```powershell
.\.venv\Scripts\python.exe lessons\01_valve_class.py
```

The `Valve` class describes what data an object of that kind holds and what it can do. `valve1 = Valve('Tube 1')` creates an instance. `__init__` initialises that instance: `self.name` becomes Tube 1 and `self.pwm` becomes 0.

`valve1` is not the string Tube 1; it is a variable referring to the Valve object. Tube 1 is the object's name attribute.

`valve1.set_pwm(80)` calls a method, and Python passes valve1 in as self automatically. It is equivalent to `Valve.set_pwm(valve1, 80)`. self has not disappeared; you just do not write it.

Each instance has its own pwm attribute, so changing valve1 does not change valve2. The exercise only changes values in memory; it does not drive a valve.

### 2.4 Inheritance and existing libraries

```python
from PySide6.QtWidgets import QApplication, QMainWindow
class MainWindow(QMainWindow):
    ...
```

PySide6 is a package, QtWidgets is a module inside it, and QApplication and QMainWindow are classes the library already provides. MainWindow is a class defined in this project; it inherits the window behaviour of QMainWindow and adds its own interface.

A module can contain classes, functions and constants; not every module needs a class. "Library" is a loose word, so not every Python file fits neatly into library → module → class.

### 2.5 main and the entry check

```python
if __name__ == '__main__':
    sys.exit(main())
```

When a file is run directly, `__name__` is `'__main__'`, so main is called. When the file is imported by another file, main does not run. This pattern is common but not required in every file; protocol.py is a module that others import, so it does not open a window itself.

## 3. A first window: events and buttons

Run `lessons/02_first_window.py`. Ignore the hundreds of layout lines in the main program for now and look only at this small window.

```python
app = QApplication(sys.argv)
window = PracticeWindow()
window.show()
app.exec()
```

QApplication manages the application and its event loop. show asks for the window to be displayed. exec enters the loop and waits for events: mouse, keyboard, timers, repainting. The program does not run one block of control logic from top to bottom; it runs a function whenever an event arrives.

```python
button.clicked.connect(self.increase)
```

clicked is a signal and increase is the function connected to it, often called a slot. You pass the function itself, not `self.increase()`; with the brackets the function would run immediately, which is usually not what you want.

`self.readout.setText(...)` changes the text shown. To make the number change, first change the variable and then update the display; a widget does not notice changes to ordinary Python variables by itself.

**Exercise 2A:** change the step from 10 to 5. Two clicks should then show 10.

**Exercise 2B:** add a Stop button connected to a new method that sets self.pwm to 0 and updates the readout.

**Exercise 2C:** change the window title to your name. resize(400, 250) sets the normal window size, not a maximum; setMinimumSize sets the minimum; showMaximized shows the window maximised.

## 4. Changing the main window: text, colour, layout

### 4.1 Finding the code

In PyCharm on Windows, press **Ctrl+Shift+F** or choose **Edit → Find → Find in Files**. Search the project for a string that appears in the window, such as `Motion protocol` or `Connect Mega`. With a function name, use Find Usages or Go to Declaration. Ctrl-click usually jumps to its definition.

Do not search only main.py: the interface lives in window.py. Keeping the main file short is a deliberate separation of responsibilities.

### 4.2 Changing text

In window.py, search for:

```python
self.setWindowTitle('Phantom Gallbladder Control v1.0')
```

Change the text in quotes and run main.py again; the title bar should change. The large heading inside the window is a different label call in build_ui, not the same text.

NAMES sets the mode names, FIELDS the input labels and DESCRIPTIONS the explanatory text. They are ordinary Python dictionaries. Do not change the protocol keys P/S/G/N unless you also understand the firmware protocol.

### 4.3 Changing colours

`BG`, `INK`, `MUTED` and `ACCENT` in theme.py are hexadecimal RGB colours. In `#737ba4`, red is 0x73, green 0x7b and blue 0xa4. QColor reads this string directly.

ACCENT changes the highlight colour of the main button. The first string in COLORS changes Tube 1's text, label and model highlight; CHART_COLORS controls the four curves separately.

A Qt palette assigns roles such as text colour, background and button colour to the widgets. This version has no CSS file and no QSS style strings; it uses the Python QPalette, QFont and QPainter APIs.

### 4.4 Layouts

- QVBoxLayout: stacks items vertically.
- QHBoxLayout: arranges items horizontally.
- QGridLayout: arranges items in rows and columns.
- QScrollArea: lets the content scroll when it does not fit.

In `columns.addLayout(left, 10)` and `columns.addLayout(right, 11)`, the numbers are stretch factors: they share out spare space in proportion. They are not pixels.

`setContentsMargins(30, 24, 30, 20)` sets the left, top, right and bottom margins; `setSpacing(18)` sets the gap between items. Let the layouts manage sizes rather than giving every widget fixed screen coordinates.

**Exercise 4A:** change the size-25 heading to 22 and confirm that the heading inside the window changes.

**Exercise 4B:** change the column ratio from 10:11 to 1:1.

**Exercise 4C:** give Stop all a clearer name while keeping it connected to `self.controller.stop`. A button's text and the method it calls are two separate things.

## 5. How parameters become a command

Run:

```powershell
.\.venv\Scripts\python.exe lessons\03_protocol_and_pressure.py
```

In protocol.py, DEFAULTS holds the starting list for each mode, validate checks it, and run_command combines valid values into a string.

For example, the P defaults give:

```text
RUN P 77 1000 2000 0 500 1000 1500 15
```

The final 15 is the voltage-correction channel bitmask: binary 1111 means all four tubes. 1 = 0001 means the first tube only; 0 = 0000 means none. The first parameter of N is also a channel mask, but it means "which tubes take part"; do not confuse it with the correction mask at the end.

The data flow is:

```text
QSpinBox input
  → set_value updates settings
  → Start is pressed
  → validated_values / validate checks the values
  → run_command builds the string
  → Controller.run
  → SerialBackend worker thread sends it
  → the Mega firmware parses it and drives the pins
```

Why validate? An input field can limit a single number, but it cannot by itself enforce a rule across fields such as "On time shorter than Cycle". validate collects the protocol rules in one place, and it can be tested without opening the window.

**Exercise 5A:** in the offline exercise only, change the P cycle to 3000 and look at the printed result.

**Exercise 5B:** set on to 4000 with cycle still 2000 and call run_command; you should get a ValueError. The exception tells you the parameters break a rule.

**Exercise 5C:** what is binary 0101 in decimal, and which tubes does it select? Answer: 5, Tube 1 and Tube 3.

## 6. Computed timing versus the real hardware

motion.sample is a pure function: the same input always gives the same output, and it neither touches the hardware nor depends on the window.

The core test for P mode is:

```python
(t + cycle - start) % cycle < on_time
```

`%` is the remainder (modulo); it wraps time back to the start of the cycle. Adding cycle makes an on-period carried over from the previous cycle come out correctly. With the defaults at elapsed = 0, Tube 4 gives `(0 + 2000 - 1500) % 2000 = 500`, and 500 < 1000, so it is on.

During a real hardware run, the software does not use the local sample to pretend to know the Mega's output. The Controller parses the STATE messages it receives, takes the target PWM, the actual output PWM and the elapsed time, and displays them. That way a watchdog stop or any firmware state change shows up in the window.

Example STATE message:

```text
STATE,P,0,80,0,0,80,108,0,0,108,50,15
```

In order: marker, mode, phase, the four target PWMs, the four actual output PWMs, elapsed milliseconds and correction mask. A target of 80 and an output of 108 can coexist because voltage correction changes the value actually sent to the driver.

The PWM shown on each card is the target PWM; hover over it to see the actual output. The pressure is also looked up from the target. To base it on something else you would need a new calibration, not just a different array index.

## 7. Timers, motion response and the chart

Run `lessons/04_timer_and_motion.py`. This exercise shows only the chart, without the serial link or the 3D model.

QTimer emits a timeout signal at a set interval; 50 ms is about 20 times per second. A timer is not a real-time hardware clock: drawing and system scheduling can stretch the interval, so the program measures real elapsed time with `time.monotonic()`.

monotonic is a clock that only moves forward and is unaffected by changes to the system date. Keep the units consistent: Python gives seconds here and the protocol uses milliseconds, so multiply by 1000.

The main window updates the animation about every 33 ms. Hardware data arrives with each status message from the firmware.

MotionTrace does not treat a PWM step as an instant full contraction. It uses:

```text
next = desired + (current - desired) × exp(-ln(20) × dt / settle95)
```

When dt = settle95, one twentieth of the difference remains, so about 95% of the change is complete. settle95 defaults to 1500 ms for inflation and 2000 ms for release. desired = target PWM / 120, limited to 0–1.

**Exercise 7A:** in motion.py, change inflate95_ms from 1500 to 3000; the curve should approach the target more slowly. This changes only the illustration, not how fast the rings really inflate.

**Exercise 7B:** in the offline chart exercise, change mode P to S and DEFAULTS['P'] to DEFAULTS['S']; the four curves should coincide.

In chart.py, QPainter is the pen. The x coordinate maps time onto the horizontal axis and the y coordinate maps the 0–1 motion level onto the screen height. Screen y grows downwards, hence `bottom - level * height`.

The model and the chart read the same trace, so they are not two animations each guessing the timing. When hardware data stops, the trace extrapolates for at most 250 ms and then holds its level, so no motion is drawn without data.

## 8. Why communication runs on a thread

The UI (main) thread handles clicks, drawing and the event loop. Reading the serial port may have to wait for the device. If a button handler read the port in an endless while loop, the window would freeze.

serial_backend.py uses the standard threading module to create a worker thread and a queue.Queue to receive requests from the window. Only this thread opens, reads, writes and closes the port, which avoids conflicts.

The Controller's `packet` is a Qt Signal. When the worker thread calls emit, a QueuedConnection schedules the handler on the main thread, so on_packet can safely update the state and notify the window.

Flow:

```text
Main thread:   button → Controller → request queue
Worker thread: take request → serial write/read → emit packet
Main thread:   on_packet → on_line → state signal → accept_state → update display
```

Three different stages must be kept apart:

1. The user presses Start: an intention.
2. The serial write succeeds: the bytes have been handed to the serial system.
3. OK,RUN arrives: the firmware has explicitly confirmed the command.

The pending attribute records that a confirmation is awaited; Start is disabled meanwhile, but Stop always works. On a time-out the program requests a stop and disconnects; an unconfirmed connection is never treated as a normal run.

**Exercise 8A:** set a breakpoint in Controller.run and inspect mode, values and mask. Use the automated tests or the offline exercises; no device is needed.

**Exercise 8B:** read test_controller.py and find the line in which the simulated Mega answers PING with its version. See how the test covers the communication flow without hardware.

## 9. Debugging and finding errors

- Breakpoint: pauses the program at a line.
- Step over: runs the current line, usually without entering functions.
- Step into: enters the function being called.
- Variables: shows local variables and the attributes of self.
- Traceback: the chain of calls behind an exception. Read the exception type and message at the end, then look upwards for your own line of code.

Start by debugging lessons/03_protocol_and_pressure.py: stop at the sample call and look at elapsed and targets. This is easier than pausing the GUI and the serial thread together.

When debugging with real hardware, pausing the UI for long stops the KEEPALIVE messages and triggers the communication time-out. This is intended. Do not switch off the firmware watchdog for debugging; debug the pure functions first.

Common errors: NameError means a name was not found; ModuleNotFoundError means a missing dependency or the wrong interpreter; TypeError means an argument of the wrong type; ValueError means the type is fine but the value is not allowed; IndentationError means the indentation structure is wrong.

## 10. How the 3D model gets into the program

Run `lessons/05_inspect_model.py`. Expected output: 169 parts, 475,668 triangles, and 40 parts per tube.

GLB is a binary glTF container. It holds a JSON description and binary data. The JSON tells the program which data are positions, normals and triangle indices, and which assembly node each part belongs to.

- Vertex: a point in 3D.
- Triangle: three vertex indices.
- Normal: a direction that affects the lighting.
- Mesh: the surface data of one part.
- Node: an assembly node, which can carry a transform and child nodes.
- Transform: a change of coordinates, such as a translation, rotation or scaling.

Assembly in model_data.py reads the GLB and creates a Part object for each part. node_matrix accumulates the assembly transforms, so the parts are not all placed at the origin. tube-mapping.json assigns NAUO3–NAUO6 to the four tubes.

The model is not drawn point by point in Python, and STEP is not re-imported or solved at run time. The GLB was produced earlier from the CAD model; this program only reads it. The reader supports only the uncompressed indexed triangle meshes this model uses; it is not a general GLB loader.

NumPy performs operations on whole arrays. A part's vertices form an N×3 array, one vertex per row. Multiplying the whole batch by a matrix is much better suited to real-time updates than a Python for-loop over every point.

## 11. How the motion is produced

Assembly.prepare_deformation computes five displacement fields for each part in advance: one for the whole body (Tonic) and one local field per tube. Each frame then adds them with five weights:

```text
current vertex = original vertex + Σ(current motion weight × matching displacement field)
```

This is close to morphing (blend shapes). It does not call ANSYS and does not solve a finite-element model each frame.

The local weights fall off with distance from the tube centre through a smooth Gaussian, so nothing bends abruptly. Every part uses the same spatial rule: vertices at the same position get the same displacement, which keeps the connectors in contact with the tubes.

`deform(mode, levels, reference)` takes the current mode, the four motion levels and a reference amplitude (fixed at 30 in this version). P uses twice the visual gain, S three times and G/N once, all multiplied by 0.70, following the earlier version's illustrative scaling.

**Exercise 11A:** find `.70` in the amplitude and change it to `.50`. The model deforms less, but the curves do not change. This shows that the motion response and the visual magnification are separate layers.

**Exercise 11B:** by reading the code only, explain why two touching parts at the same coordinates do not separate, as they could if one part were scaled on its own.

QOpenGLWidget in viewer.py provides the native drawing area. Python passes vertices, normals and indices to Qt's OpenGL functions and the graphics card rasterises the triangles. Lighting, projection and the camera are not drawn by Python; the code configures the drawing system underneath.

This version uses the OpenGL 2.1 fixed-function pipeline, which draws without GLSL shaders. The separation between rendering and protocol, controller and motion allows the renderer to be replaced independently.

## 12. The maths behind the interaction (can wait)

Rotation: mouseMoveEvent reads the mouse movement and updates yaw and pitch. Zoom: wheelEvent changes zoom. Pan: dragging with the right button changes pan. Each change requests a redraw.

Projection: a 3D point is multiplied by the view matrix, then by the perspective matrix, divided by the homogeneous coordinate w, and finally mapped to window pixels. The pressure labels need this chain so that their leader lines stay attached to the moving tubes.

Picking: the 2D mouse position is unprojected into a 3D ray, the ray is intersected with the triangles, and the nearest hit part is selected. This is more accurate than choosing the part whose centre is nearest to the mouse.

The normals are the original mesh normals and are used for illustrative shading; they are not recomputed after deformation. This is one of the visual approximations; it does not affect the control protocol.

## 13. What an API is

API stands for Application Programming Interface. It need not be a web API, and it need not need a key.

Examples in this program:

- `QPushButton.setText()` is an API provided by Qt.
- `Controller.run(mode, values, mask)` is a Python method interface defined here.
- `SerialBackend.submit(...)` is the entry point for requests between threads.
- `RUN ...` and `STATE,...` form the serial protocol agreed between the PC and the firmware.

An earlier hybrid version needed QWebChannel so that JavaScript could call Python. In this version both sides are Python objects that call methods and emit Qt signals directly, so that bridge is gone. No HTTP server, account or API key is involved.

## 14. Understanding the automated tests

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests do not prove that everything is correct; they check important behaviour with repeatable inputs.

- test_native.py: compares the mode timing, voltage correction and pressure estimate with independent reference data from the earlier version; checks the model structure, deformation reset and contact consistency.
- test_backend.py: uses a virtual serial port to check the command bytes, received packets, stop and the background heartbeat time-out.
- test_controller.py: runs the Qt controller against a simulated Mega through the handshake, run acknowledgement, stop, missing status and missing acknowledgement.
- test_widgets.py: parameter locking, invalid input, an empty tube selection and status parsing.

`original_reference.json` holds reference data exported from the earlier algorithm, so the tests do not need Node.js.

Exercise: in sample, temporarily change P's `<` to `<=`, run the tests and watch the cycle-boundary case fail, then change it back. Boundary conditions usually find more problems than a random normal input.

Passing tests do not mean that the real pressure has been calibrated or that every USB device has been checked. Graphics, hardware and calibration each have their own scope of verification; see Verification.

## 15. Packaging

PyInstaller collects the Python runtime, imported libraries and resources into a portable folder. Recipients open **Phantom Gallbladder Control.exe** next to the bundled `_internal` folder.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe build_windows.py
```

Run both commands from `Source` on Windows. The default destination is `Source\dist\Phantom Gallbladder Control\`. Rebuild after editing the source if you want the portable executable to include your changes. See [the build instructions](README.html) for the output option and testing commands.

## 16. Finally, build a small feature of your own

Suggested order:

1. Change the window title and a colour, and check that the program runs.
2. Add a "Current mode" button that shows an explanation in a QMessageBox.
3. Add a reset-time button to the offline chart exercise.
4. Add a function that exports only the chart data to CSV, without any hardware action.
5. Write a test for the new CSV function that checks the column names, the time unit and the tube order.

Change one feature at a time: save, run, observe, note. When an error appears, read the last line of the exception first, then find the matching line in the source. Do not change the model, the serial link and the interface at once, or you will not know which layer broke.

Once you can explain a button, a protocol command, a status message and an animation update on your own, you understand the most important structure of this program. The 3D maths and packaging can follow layer by layer.

## 17. Review questions with hints

1. After `valve1 = Valve('Tube 1')`, which is the object variable and which is the name attribute? — valve1 refers to the object; self.name holds the string.
2. Why is there no bracket in `connect(self.increase)`? — You pass a callback to be run when the button is clicked.
3. Does `resize(1440, 1000)` limit the maximum window size? — No, it only sets the normal size.
4. Does the reference amplitude change the Mega's PWM? — No, it only scales the illustration.
5. Why do the target PWM and the raw PWM differ? — Because of the voltage-correction mapping.
6. Is the 35 kPa shown for PWM 77 a sensor reading? — No, it is estimated from the target PWM through the table.
7. Can sample control a real valve? — No, it only returns numbers.
8. Why are the UI and the serial link on separate threads? — To avoid blocking the event loop and to give the port a single owner.
9. Does a successful write prove the firmware is running? — No; look for OK,RUN and the STATE messages that follow.
10. Why do the model and the chart never drift apart? — They share one MotionTrace.
11. What opens a `.md` file? — PyCharm, VS Code or any text editor; the `.html` file of the same name opens in a browser with formatting.
12. Does "pure Python" mean no C++ underneath? — No; Qt and NumPy are compiled underneath, but changing the application only needs Python.

## 18. Official documentation

- Python tutorial: https://docs.python.org/3/tutorial/
- Python venv: https://docs.python.org/3/library/venv.html
- Qt for Python: https://doc.qt.io/qtforpython-6/
- QOpenGLWidget: https://doc.qt.io/qt-6/qopenglwidget.html
- NumPy for beginners: https://numpy.org/doc/stable/user/absolute_beginners.html
- pyserial: https://pyserial.readthedocs.io/en/latest/shortintro.html
- PyInstaller: https://pyinstaller.org/en/stable/

## Appendix: why native_gl.py exists

Qt's Python bindings raised type errors at run time for some OpenGL array arguments. In this version Qt still manages the QOpenGLWidget, but the standard-library ctypes module converts the lighting values and matrices into contiguous c_float arrays and the vertex and index addresses into c_void_p, then passes them to the system's OpenGL. This avoids relying on the bindings to turn Python lists into C pointers.

This is an advanced technique called a foreign function interface (FFI). No package was added, and nothing was rewritten in JavaScript or C++. While learning, you can treat NativeGL simply as the drawing interface and read this module after you understand the window, the parameters and the controller. The hardware control logic, the firmware and the calibration are unchanged.

<a id="chinese-learning-roadmap"></a>

## 中文学习路线

1. **准备环境**。在 Windows 上安装 64 位 Python，推荐 3.13，随后在 `Source` 双击 **Launch Python.cmd**。在 PyCharm 或 VS Code 中打开整个 `Source`，解释器选择 `.venv\Scripts\python.exe`。改动源码后，从源码启动才能立即看到变化。
2. **从小练习开始**。打开 PowerShell，依次用虚拟环境的解释器运行下列文件。练习可以离线完成，无需连接 Mega。

   | 文件 | 练习 |
   |---|---|
   | `lessons\01_valve_class.py` | 从阀对象理解变量、函数、类、实例和 `self` |
   | `lessons\02_first_window.py` | 修改标题和按钮步进，观察 Qt 信号与事件循环 |
   | `lessons\03_protocol_and_pressure.py` | 验证模式参数，查看生成的串口命令和 PWM 压力估算 |
   | `lessons\04_timer_and_motion.py` | 调整计时、动态曲线与平滑响应 |
   | `lessons\05_inspect_model.py` | 检查 GLB 网格、部件编号和各环的映射关系 |

3. **追踪一次输入**。先阅读 `main.py` 与 `window.py`。从按钮回调进入 `controller.py`，再查看 `protocol.py` 如何检查参数，以及 `serial_backend.py` 如何用后台线程访问串口。收到 `OK,RUN` 后才有固件确认，`STATE` 回传驱动状态。
4. **追踪一次显示更新**。阅读 `motion.py` 和 `chart.py`，观察时间序列如何同时更新曲线和模型。继续阅读 `model_data.py`、`viewer.py` 和 `native_gl.py`，区分几何、变形权重、投影和绘制。模型形变是对目标 PWM 的示意，实验出口压力来自另一个传感器通道。
5. **单独验证改动**。先改标题、颜色或离线练习，运行相应测试。通过第 14 节的命令运行全部测试，虚拟串口可以模拟应答、停止或超时。需要分享修改版时，再按第 15 节构建 EXE 并将 `_internal` 一同分发。
