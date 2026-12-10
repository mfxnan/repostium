# Repostium Media — Video Berita Vertikal 9:16 Otomatis (`@repostium.id`)

Pipeline produksi video berita pendek vertikal (`1080×1920`, `30 fps`, maksimal `< 1 menit`) untuk **Repostium Media** yang dirancang agar **original, cepat diproduksi di lokal bersama AI assistant maupun CLI, serta aman dari pelanggaran kebijakan Meta (Facebook/Instagram Reels) & YouTube Shorts**.

## Fitur Utama
- **Branding Resmi Repostium Media (`assets/`):**
  - **Banner Judul Ornamen** (`assets/render_judul.py`) tampil pada `0–5 detik` pertama (`fade-in/fade-out` halus).
  - **Footer Ringkas Kuning** (`assets/repostium_footer_ringkas_kuning.png`, `@repostium.id`) menempel rapi di bawah sepanjang video.
- **Sensor Aman Kebijakan Meta:**
  - Sensor visual **mosaic + Gaussian blur berlapis** dengan keyframe mengikuti pergerakan kamera (untuk plat nomor, wajah jarak dekat, atau area sensitif).
  - Panduan diksi jurnalistik netral (`docs/meta-compliance.md`) untuk menghindari kata pemicu moderasi/demonetisasi Meta di audio (ASR) maupun teks (OCR).
- **Audio & Subtitle Standar Broadcast:**
  - Voiceover bariton tenang Bahasa Indonesia (`id-ID-ArdiNeural`, `rate=-5%`, `pitch=-6Hz` + warm broadcast EQ).
  - **BGM piano minor original** disintesis langsung secara lokal (100% bebas klaim hak cipta) dengan auto-ducking (`sidechaincompress`, `-14 LUFS`).
  - **Subtitle dinamis sorot kuning `#FED815`** mulai setelah detik ke-5, anti-overlap, di area aman (*safe-zone*).
- **AI-Ready di Lokal (`AGENTS.md` + `.agent/skills/repostium-shorts/`):**
  - Cukup taruh video mentah ke folder `bahan/`, buka folder repo ini di **Antigravity / Claude Code / Cursor**, lalu berikan keterangan singkat atau judul — AI lokal akan otomatis memeriksa frame, mengembangkan naskah aman Meta, menentukan kotak sensor, merender video, melakukan QC visual, dan menyiapkan caption upload.

---

## Struktur Folder
```text
repostium/
├── AGENTS.md                        # Instruksi otomatis untuk AI lokal
├── .agent/skills/repostium-shorts/  # Workspace skill Antigravity
├── assets/                          # Banner judul generator, footer kuning resmi & template
├── scripts/
│   ├── inspect_bahan.py             # Cek info media & bikin contact sheet ber-grid + timestamp
│   ├── generate_voice.py            # Voiceover bariton Bahasa Indonesia + word timings
│   ├── generate_bgm.py              # BGM piano minor original + sidechain audio mix
│   ├── build_subtitles.py           # Subtitle ASS sorot kuning (#FED815) bebas overlap
│   ├── render_video.py              # Renderer 1080x1920 + keyframed censor + overlay + QC sheet
│   └── make_video.py                # Orchestrator 1 perintah dari project.json -> video final
├── docs/                            # Panduan branding, sensor Meta, dan rumus hook
├── bahan/                           # Taruh video/foto/audio mentah di sini (di-ignore git)
├── projects/
│   └── example_karanglewas/         # Contoh lengkap project.json & metadata_upload.md
└── output/                          # Hasil render video final, QC sheet & metadata (di-ignore git)
```

---

## Instalasi Lokal (Windows / macOS / Linux)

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
# Jika belum ada Google Chrome di komputer, jalankan juga:
playwright install chromium
```

---

## Cara Pakai

### Cara 1 — Pakai Asisten AI di Lokal (Paling Praktis)
1. Masukkan video/foto/audio mentah ke folder `bahan/`.
2. Buka folder `repostium` di Antigravity / Cursor / Claude Code.
3. Kirim perintah singkat, contoh:
   > *"Di folder bahan/ ada 2 video mentah. Keterangan singkat: [tulis lokasi/kejadian atau judul awal]. Buatkan 1 video Repostium maksimal 1 menit yang original dan aman Meta."*
4. Asisten AI akan membaca `AGENTS.md`, memeriksa contact sheet `bahan/`, mengembangkan naskah, menyusun `projects/<nama>/project.json`, menjalankan `scripts/make_video.py`, melakukan QC visual pada `qc_contact_sheet.jpg`, dan menyerahkan video final + caption siap upload.

### Cara 2 — Manual via Terminal (CLI)
1. Inspeksi bahan mentah dan buat contact sheet ber-grid:
   ```bash
   python3 scripts/inspect_bahan.py bahan/ --out output/inspect
   ```
2. Salin contoh blueprint lalu sesuaikan naskah, klip, dan kotak sensor:
   ```bash
   mkdir -p projects/berita_baru
   cp projects/example_karanglewas/project.json projects/berita_baru/project.json
   ```
3. Render keseluruhan video dalam 1 perintah:
   ```bash
   python3 scripts/make_video.py --config projects/berita_baru/project.json
   ```
4. Cek hasil di `output/berita_baru/`:
   - `repostium_berita_baru_final.mp4` (video siap upload)
   - `qc_contact_sheet.jpg` (pratinjau 12 frame untuk QC cepat)
   - `metadata_upload.md` (judul YouTube Shorts, caption Facebook/IG Reels, hashtag, pinned comment)
