@echo off
setlocal
pushd "%~dp0" || exit /b 1
echo Checking program files, 3D rendering and offline controls. No hardware will be opened.
"Phantom Tools.exe" --check-install && "Phantom Tools.exe" --test-window
if errorlevel 1 (
  echo Check failed. Extract the entire archive and see User_Guide.html.
  popd
  pause
  exit /b 1
)
echo Check complete. Renderer "off" indicates the control-only fallback.
popd
pause
