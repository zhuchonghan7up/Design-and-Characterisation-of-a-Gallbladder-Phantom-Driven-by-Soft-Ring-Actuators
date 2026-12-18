@echo off
setlocal
pushd "%~dp0" || exit /b 1
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv 2>nul || python -m venv .venv || goto failed
)
if not exist ".venv\installed-win.ok" (
  ".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt || goto failed
  ".venv\Scripts\python.exe" main.py --check-install || goto failed
  echo installed >".venv\installed-win.ok"
)
".venv\Scripts\python.exe" main.py %*
if errorlevel 1 goto failed
popd
exit /b 0
:failed
echo Launch failed. Please see README.html.
pause
popd
exit /b 1
