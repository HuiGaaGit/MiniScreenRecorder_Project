@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
set "PY_LAUNCHER=C:\Users\HWX\AppData\Local\Programs\Python\Launcher\py.exe"

if not exist "%PY_LAUNCHER%" (
  echo Python launcher not found:
  echo %PY_LAUNCHER%
  pause
  exit /b 1
)

"%PY_LAUNCHER%" -3 "%SCRIPT_DIR%mini_screen_recorder.py" %*
