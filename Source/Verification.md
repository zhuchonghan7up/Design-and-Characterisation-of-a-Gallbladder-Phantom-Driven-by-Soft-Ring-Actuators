# Verification

## v1.2.3 (Windows version)

The automated tests cover the cycle boundaries of three modes, the hold functions, freezing on stop, resetting for a new run, the CSV metadata and compatibility with the older CSV format.

Windows 11 + Python 3.13 + PySide6 6.12: all 68 automated tests passed. These include 16 serial and controller tests that previously ran only on the Mac and now use an in-memory virtual serial port, and the pressure integer-width test run with the local Arduino AVR compiler. Only the host C++ firmware simulation was skipped, because no g++ or clang++ was installed. `main.py --check-install` and the self-check of the packaged exe both passed. The program was started on a real desktop and a screenshot confirmed that the 3D model, the pressure labels and the layout display correctly.

The real hardware (Mega serial link, pumps, sensors) was not run on Windows.

## macOS version

The source code is the same as the Windows version. The .app must be built on a Mac by double-clicking Build App.command; the build script runs the new program once as a self-check. The .app has been built with Build App.command and opened on an Apple silicon Mac.
