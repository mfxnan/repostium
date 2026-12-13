@echo off
chcp 65001 >nul
echo ======================================================
echo   REPOSTIUM MEDIA - SETUP OTOMATIS UNTUK WINDOWS
echo ======================================================
echo.

where python >nul 2>nul
if errorlevel 1 goto :no_python

where ffmpeg >nul 2>nul
if errorlevel 1 goto :no_ffmpeg

if not exist ".venv\Scripts\python.exe" (
    echo [1/2] Membuat virtual environment .venv...
    python -m venv .venv
)

echo [2/2] Menginstall dependensi Python...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\pip.exe install -r requirements.txt

echo.
echo ======================================================
echo   SETUP SELESAI!
echo   - Aplikasi Desktop Ringan : klik "start_desktop.bat"
echo   - Build jadi file .exe    : klik "build_exe_windows.bat"
echo   - Mode Web (akses WiFi)   : klik "start_studio.bat"
echo ======================================================
pause
exit /b 0

:no_python
echo [ERROR] Python belum terpasang di PATH!
echo Install Python 3.10+ dari https://python.org lalu centang "Add Python to PATH".
pause
exit /b 1

:no_ffmpeg
echo [INFO] FFmpeg belum ditemukan di PATH. Mencoba install otomatis via winget...
winget install --id Gyan.FFmpeg -e --source winget
echo.
echo [PENTING] Setelah FFmpeg selesai terinstall, tutup jendela ini lalu jalankan ulang setup_windows.bat agar PATH terbaca!
pause
exit /b 0
