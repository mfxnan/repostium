@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".studio\server.pid" goto :fallback_kill
set /p SRV_PID=<".studio\server.pid"
taskkill /F /PID %SRV_PID% >nul 2>&1
if not errorlevel 1 echo [OK] Server Repostium Studio dihentikan (PID: %SRV_PID%).
del /f /q ".studio\server.pid" >nul 2>&1
goto :done

:fallback_kill
powershell -NoProfile -Command "$procs = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*studio_web.py*' }; if ($procs) { $procs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; Write-Host ('[OK] Server dihentikan (PID: ' + $_.ProcessId + ')') } } else { Write-Host '[INFO] Tidak ada server Repostium Studio yang berjalan.' }"

:done
pause
exit /b 0
