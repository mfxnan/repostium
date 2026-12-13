#!/data/data/com.termux/files/usr/bin/bash
# Installer 1-perintah Repostium Media untuk Termux (Android ARM64)
# 100% Native & Offline-ready: tanpa proot-distro, tanpa Playwright/Chrome, tanpa OpenCV/SciPy, tanpa edge-tts!
set -e

echo "=== Repostium Media — Setup Native Termux ==="
pkg update -y
pkg install -y python ffmpeg python-numpy python-pillow git

chmod +x "$PWD/start_server.sh" "$PWD/stop_server.sh" 2>/dev/null || true

echo ""
echo "=== Setup Selesai! (Tanpa perlu compile / pip berat!) ==="
echo "Jika ingin akses file HP (/sdcard/Download, DCIM, dll.), jalankan sekali:"
echo "  termux-setup-storage"
echo ""
echo "Cara menjalankan Repostium Studio di Termux:"
echo "  1) Visual Web Studio (background + live log) : ./start_server.sh"
echo "     (Tekan Ctrl+C hanya menutup tampilan log; stop server pakai: ./stop_server.sh)"
echo "  2) Terminal Studio interaktif                : python studio.py"
echo "  3) Render langsung dari blueprint            : python scripts/make_video.py --config projects/<slug>/project.json"
