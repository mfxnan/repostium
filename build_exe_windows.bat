@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto :need_setup

echo ==============================================================
echo   BUILD REPOSTIUM STUDIO DESKTOP (.EXE MANDIRI UNTUK WINDOWS)
echo ==============================================================
echo.
echo [1/2] Memastikan PyInstaller terpasang di .venv...
.venv\Scripts\python.exe -m pip install --upgrade pyinstaller
if errorlevel 1 goto :build_err

echo [2/2] Membungkus studio_desktop.py menjadi RepostiumStudio.exe...
.venv\Scripts\pyinstaller.exe --noconfirm --clean --onefile --windowed --name RepostiumStudio --distpath . --workpath tmp\pyinstaller_work --specpath tmp\pyinstaller_spec --add-data "assets;assets" --add-data "scripts;scripts" studio_desktop.py
if errorlevel 1 goto :build_err

echo.
echo ==============================================================
echo   SELESAI! File RepostiumStudio.exe sudah dibuat di folder ini.
echo   Catatan: Pastikan FFmpeg sudah terpasang di Windows PATH.
echo ==============================================================
pause
exit /b 0

:build_err
echo [ERROR] Gagal membuat .exe. Cek pesan error di atas.
pause
exit /b 1

:need_setup
echo [INFO] .venv belum ada. Jalankan setup_windows.bat terlebih dahulu!
pause
exit /b 1
