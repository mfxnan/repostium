@echo off
chcp 65001 >nul
if not exist ".venv\Scripts\python.exe" goto :need_setup
set PYTHONIOENCODING=utf-8
echo Membuka Repostium Interactive Web Studio...
.venv\Scripts\python.exe studio_web.py
pause
exit /b 0

:need_setup
echo [INFO] .venv belum ada. Jalankan setup_windows.bat terlebih dahulu!
pause
exit /b 1
