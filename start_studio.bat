@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto :need_setup
if not exist ".studio" mkdir ".studio"
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1

if exist ".studio\server.pid" goto :check_running
goto :start_bg

:check_running
set OLD_PID=
set /p OLD_PID=<".studio\server.pid"
if "%OLD_PID%"=="" goto :clean_pid
powershell -NoProfile -Command "if (Get-Process -Id %OLD_PID% -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
if not errorlevel 1 goto :already_running

:clean_pid
del /f /q ".studio\server.pid" >nul 2>&1

:start_bg
echo Membuka Repostium Interactive Web Studio di background...
type nul > ".studio\server.log"
set PY_BG=.venv\Scripts\pythonw.exe
if not exist "%PY_BG%" set PY_BG=.venv\Scripts\python.exe
powershell -NoProfile -Command "$p = Start-Process -FilePath '%PY_BG%' -ArgumentList '-u','studio_web.py','--log-file','.studio\server.log','--pid-file','.studio\server.pid' -WorkingDirectory '%CD%' -WindowStyle Hidden -PassThru; Set-Content -Path '.studio\server.pid' -Value $p.Id"
timeout /t 2 /nobreak >nul
echo [OK] Server berjalan di background (Lokal: http://127.0.0.1:8765)
goto :show_logs

:already_running
echo [INFO] Server sudah berjalan di background (PID: %OLD_PID%).

:show_logs
echo -------------------------------------------------------------------
echo Menampilkan live log (.studio\server.log)...
echo   * Tekan Ctrl+C untuk berhenti melihat log (server TETAP berjalan).
echo   * Jalankan stop_studio.bat untuk menghentikan server background.
echo -------------------------------------------------------------------
powershell -NoProfile -Command "Get-Content -Path '.studio\server.log' -Wait -Tail 30"
exit /b 0

:need_setup
echo [INFO] .venv belum ada. Jalankan setup_windows.bat terlebih dahulu!
pause
exit /b 1
