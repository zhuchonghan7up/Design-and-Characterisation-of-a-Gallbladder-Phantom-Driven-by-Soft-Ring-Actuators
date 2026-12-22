# Verification

## macOS v1.0

The packaged Apple silicon application was built with **Build App.command** and opened on an Apple silicon Mac. The build script runs a start-up check. This checks the software installation and does not establish hardware performance.

The firmware and core controller logic are shared with Windows. Platform launchers and graphics integration differ. The [Windows verification record](https://github.com/zhuchonghan7up/Design-and-Characterisation-of-a-Gallbladder-Phantom-Driven-by-Soft-Ring-Actuators/blob/main/Source-Windows/Verification.md) applies to Windows only.

## Historical Windows tests

An earlier Windows v1.2.3 build passed 68 automated tests. The host C++ firmware simulation was skipped. That run did not use a physical Arduino, pump or sensor. These results belong to the earlier Windows build and do not give a macOS test count.
