# Repostium Media — Video Berita Vertikal 9:16 Otomatis (`@repostium.id`)

Pipeline produksi video berita pendek vertikal (`1080×1920`, `30 fps`, maksimal `< 1 menit`) untuk **Repostium Media** yang dirancang agar **original, cepat diproduksi di lokal bersama AI assistant maupun CLI, otomatis bersih setelah selesai, serta aman dari pelanggaran kebijakan Meta (Facebook/Instagram Reels) & YouTube Shorts**.

## Konsep Folder Utama
- **`bahan/`** — Tempat menaruh video/foto/audio mentah. **Otomatis dihapus isinya** setelah video selesai dibuat agar tidak menumpuk.
- **`hasil/`** — Khusus berisi **video final** (`repostium_<slug>_final.mp4`) dan **paket caption upload** (`repostium_<slug>_metadata.md`).
- **`tmp/`** — Khusus file sementara hasil proses (pengecekan frame/contact sheet, voiceover, BGM, subtitle `.ass`, banner sementara, `video_base.mp4`, QC sheet). **Otomatis dihapus isinya** setelah video selesai.
- **`projects/`** — Blueprint `project.json` konfigurasi berita.
- **`assets/`** — Banner judul generator (`render_judul.py`), footer kuning resmi (`repostium_footer_ringkas_kuning.png`), dan template ornamen.

---

## Struktur Folder
```text
repostium/
├── AGENTS.md                        # Instruksi otomatis untuk AI lokal
├── .agent/skills/repostium-shorts/  # Workspace skill Antigravity
├── assets/                          # Banner judul generator, footer kuning resmi & template
├── scripts/
│   ├── inspect_bahan.py             # Cek info media & bikin contact sheet ber-grid ke tmp/inspect/
│   ├── generate_voice.py            # Voiceover bariton Bahasa Indonesia + word timings
│   ├── generate_bgm.py              # BGM piano minor original + sidechain audio mix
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
   > *"Di folder bahan/ ada video mentah. Keterangan singkat: [tulis lokasi/kejadian atau judul awal]. Buatkan 1 video Repostium maksimal 1 menit yang original dan aman Meta."*
4. Asisten AI akan:
   - Memeriksa contact sheet bahan di `tmp/inspect/`
   - Mengembangkan naskah aman Meta, judul banner, dan kotak sensor di `projects/<slug>/project.json`
   - Merender hasil akhir ke `hasil/` lalu memeriksa QC visual di `tmp/<slug>/qc_contact_sheet.jpg`
   - **Membersihkan seluruh isi `bahan/` dan `tmp/` secara otomatis** setelah video lulus QC!

### Cara 2 — Manual via Terminal (CLI)
1. Inspeksi bahan mentah (contact sheet tersimpan sementara di `tmp/inspect/`):
   ```bash
   python3 scripts/inspect_bahan.py bahan/
   ```
2. Salin contoh blueprint lalu sesuaikan naskah, klip, dan kotak sensor:
   ```bash
   mkdir -p projects/berita_baru
   cp projects/example_karanglewas/project.json projects/berita_baru/project.json
   ```
3. Render keseluruhan video ke `hasil/` (**otomatis hapus isi `bahan/` dan `tmp/` setelah selesai**):
   ```bash
   python3 scripts/make_video.py --config projects/berita_baru/project.json
   ```
   *(Ingin cek `tmp/<slug>/qc_contact_sheet.jpg` dulu sebelum dibersihkan? Tambahkan `--keep-tmp`, lalu jalankan `python3 scripts/cleanup.py` setelah selesai QC.)*
4. Ambil hasil akhir bersih di folder `hasil/`:
   - `hasil/repostium_berita_baru_final.mp4`
   - `hasil/repostium_berita_baru_metadata.md`
