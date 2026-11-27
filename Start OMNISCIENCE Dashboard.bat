@echo off
rem Double-click to open the OMNISCIENCE dashboard.
rem On a new PC (or if the folder was copied from another PC) it runs the setup first, automatically.
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
if exist "%PY%" "%PY%" -c "import omniscience, numpy, scipy, pandas, sklearn, yaml" >nul 2>&1
if not exist "%PY%" goto setup
if errorlevel 1 goto setup
goto launch
:setup
echo First start on this PC (or the environment needs repair) - running setup...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup.ps1"
if errorlevel 1 (
  echo.
  echo Setup did not complete. Read the messages above, fix the problem and double-click again.
  pause
  exit /b 1
)
:launch
start "OMNISCIENCE dashboard server" /min "%PY%" -m omniscience ui
