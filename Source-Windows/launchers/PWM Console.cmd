@echo off
setlocal
pushd "%~dp0" || exit /b 1
"Phantom Tools.exe" --pwm-console
if errorlevel 1 pause
popd
