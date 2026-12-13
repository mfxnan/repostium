@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto :need_setup
set PYTHONIOENCODING=utf-8
set PY_GUI=.venv\Scripts\pythonw.exe
if not exist "%PY_GUI%" set PY_GUI=.venv\Scripts\python.exe
start "" "%PY_GUI%" studio_desktop.py
exit /b 0

:need_setup
echo [INFO] .venv belum ada. Jalankan setup_windows.bat terlebih dahulu!
pause
exit /b 1
