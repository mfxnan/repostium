# Repostium Media — Interactive Video Berita 9:16 Studio (`@repostium.id`)

Pipeline & studio **interaktif** untuk produksi video berita pendek vertikal (`1080×1920`, `30 fps`, maksimal `< 1 menit`) bagi **Repostium Media** — original, otomatis bersih setelah selesai, dan aman dari pelanggaran kebijakan Meta (Facebook/Instagram Reels) & YouTube Shorts.

## Konsep Folder Utama
- **`bahan/`** — Tempat menaruh video/foto/audio mentah. **Otomatis dihapus isinya** setelah video selesai dibuat agar tidak menumpuk.
- **`hasil/`** — Khusus berisi **video final** (`repostium_<slug>_final.mp4`) dan **paket caption upload** (`repostium_<slug>_metadata.md`).
- **`tmp/`** — Khusus file sementara hasil proses (pengecekan frame/contact sheet, voiceover, BGM, subtitle `.ass`, banner sementara, `video_base.mp4`, QC sheet). **Otomatis dihapus isinya** setelah video selesai.
- **`projects/`** — Blueprint `project.json` konfigurasi berita.
- **`assets/`** — Banner judul generator (`render_judul.py`), footer kuning resmi (`repostium_footer_ringkas_kuning.png`), dan template ornamen.

---

## 3 Mode Interaktif (Pilih Paling Nyaman)

### Mode 1 — Interactive Visual Web Studio (Paling Mudah & Visual)
```bash
python3 studio_web.py
```
Otomatis membuka studio lokal di browser (`http://127.0.0.1:8765`) dengan fitur:
- Upload atau pilih video/foto/audio langsung dari `bahan/`.
- **Scrub frame & gambar kotak blur sensor pakai mouse** langsung di atas pratinjau `9:16`.
- **Live Meta-Safe Word Scanner** + tombol **Perhalus Kata Sensitif Otomatis** + meteran estimasi durasi `< 60 detik`.
- Pratinjau langsung **Banner Judul Ornamen** & **Footer Ringkas Kuning** Repostium.
- Tombol **Render ke `hasil/`** dengan live log, pemutar video final, pratinjau **QC Contact Sheet**, dan tombol 1-klik **Bersihkan `bahan/` & `tmp/`**.

### Mode 2 — Interactive Terminal Studio (CLI Wizard)
```bash
python3 studio.py
```
Wizard langkah demi langkah di terminal: otomatis scan `bahan/` ke `tmp/inspect/`, panduan susun judul & narasi (4 bagian Hook/Lokasi/Kronologi/CTA) + cek kata sensitif Meta otomatis, preset sensor visual, render ke `hasil/`, dan konfirmasi bersih otomatis setelah cek QC.

### Mode 3 — Interactive AI Assistant di Lokal (`AGENTS.md` + Skill)
1. Masukkan video/foto/audio mentah ke folder `bahan/`.
2. Buka folder `repostium` di **Antigravity / Cursor / Claude Code**.
3. Kirim perintah singkat (cukup keterangan terbatas atau judul awal), contoh:
   > *"Di folder bahan/ ada video mentah. Keterangan singkat: [tulis lokasi/kejadian atau judul awal]. Buatkan 1 video Repostium maksimal 1 menit yang original dan aman Meta."*
4. AI lokal akan memeriksa contact sheet `bahan/` di `tmp/inspect/`, menawarkan ringkasan judul/naskah/rencana sensor (atau langsung eksekusi bila diminta), merender ke `hasil/`, memeriksa QC di `tmp/`, lalu otomatis membersihkan `bahan/` dan `tmp/` setelah selesai.

---

## Struktur Folder
```text
repostium/
├── studio_web.py                    # Interactive Visual Web Studio (gambar kotak sensor pakai mouse!)
├── studio.py                        # Interactive Terminal Studio (CLI wizard)
├── AGENTS.md                        # Instruksi interaktif untuk AI lokal
├── .agent/skills/repostium-shorts/  # Workspace skill Antigravity
├── setup_termux.sh                  # Installer 1-perintah untuk Termux (Android native, tanpa proot!)
├── requirements.txt                 # Dependensi desktop (Windows/macOS/Linux)
├── requirements-termux.txt          # Dependensi ringan Termux (tanpa compile OpenCV/SciPy/Playwright)
├── assets/                          # Banner judul generator (Playwright + Pillow native), footer kuning & font resmi
├── scripts/
│   ├── media_backend.py             # Backend frame/sensor lintas-OS (OpenCV atau FFmpeg+Pillow native Termux)
│   ├── inspect_bahan.py             # Cek info media & bikin contact sheet ber-grid ke tmp/inspect/
│   ├── meta_checker.py              # Scanner kata sensitif Meta & estimasi durasi narasi
│   ├── generate_voice.py            # Voiceover bariton Bahasa Indonesia + word timings
│   ├── generate_bgm.py              # BGM piano minor original (bebas SciPy) + sidechain audio mix
│   ├── build_subtitles.py           # Subtitle ASS sorot kuning (#FED815) bebas overlap
│   ├── render_video.py              # Renderer 1080x1920 + keyframed censor + overlay + QC sheet
│   ├── cleanup.py                   # Pembersih otomatis isi bahan/ dan tmp/ (tetap jaga .gitkeep)
│   └── make_video.py                # Orchestrator 1 perintah -> hasil/ + auto-cleanup bahan/ & tmp/
├── docs/                            # Panduan branding, sensor Meta, dan rumus hook
├── projects/
│   └── example_karanglewas/         # Contoh lengkap project.json & metadata_upload.md
├── bahan/                           # Taruh bahan mentah di sini (auto-hapus setelah selesai)
├── hasil/                           # Khusus hasil akhir video & metadata upload
└── tmp/                             # Khusus file sementara (auto-hapus setelah selesai)
```

---

## Instalasi di Termux (Android — 100% Native, Tanpa `proot-distro`)
Semua fitur berjalan penuh di Termux dengan **kualitas visual & audio identik** (banner judul dirender native dengan Pillow + font bundel `PlusJakartaSans-ExtraBold.ttf`, subtitle pakai bundel `NotoSans-Bold.ttf`, video & sensor blur berjalan via FFmpeg + Pillow + NumPy tanpa perlu Playwright/Chrome/OpenCV/SciPy):

```bash
pkg update && pkg install -y git
git clone https://github.com/mfxnan/repostium.git
cd repostium
bash setup_termux.sh
```

Jika ingin memindahkan video dari penyimpanan HP (`/sdcard/Download`, `/sdcard/DCIM`, dll.):
```bash
termux-setup-storage
cp ~/storage/downloads/video_mentah.mp4 bahan/
```

Lalu jalankan studio interaktif (mendukung geser jari di Chrome HP untuk gambar kotak blur!):
```bash
python studio_web.py
# Buka http://127.0.0.1:8765 di Chrome Android
```
Atau mode terminal cepat:
```bash
python studio.py
```

---

## Instalasi di Desktop (Windows / macOS / Linux)

### 1. Prasyarat
- **Python 3.10+**
- **FFmpeg** (pastikan `ffmpeg` dan `ffprobe` tersedia di `PATH`)
  - Ubuntu/Debian: `sudo apt-get install -y ffmpeg fonts-noto-core`
  - macOS: `brew install ffmpeg`
  - Windows: `winget install Gyan.FFmpeg`

### 2. Clone & Install Dependensi Python
```bash
git clone https://github.com/mfxnan/repostium.git
cd repostium

python3 -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows (PowerShell):
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
# Opsional (kalau tidak ada Chrome, banner otomatis pakai Pillow native dengan hasil identik):
playwright install chromium
```
