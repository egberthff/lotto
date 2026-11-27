@echo off
rem One-time setup / repair on this PC: installs or reuses Python, builds .venv, installs packages.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup.ps1" %*
echo.
pause
