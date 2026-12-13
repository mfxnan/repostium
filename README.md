# Repostium Media — Interactive Video Berita 9:16 Studio (`@repostium.id`)

Pipeline & studio **interaktif** untuk produksi video berita vertikal (`1080×1920`, `30 fps`, maksimal `< 1 menit`) bagi **Repostium Media** — **TANPA voiceover**, mempertahankan **audio asli video bawaan utuh**, memakai **kotak kuning ornamen statis dengan label SUMBER** yang teks keterangannya berganti-ganti di atas footer kuning, otomatis bersih setelah selesai, **100% native Termux (offline-ready)**, dan aman dari pelanggaran kebijakan Meta & YouTube Shorts.

## Format Visual & Audio Resmi
- **1 Template Gabungan Asli Tanpa Buat Ulang:**
  - Memakai langsung file PNG gabungan resmi **`assets/repostium_textbox.png`** (textbox kuning ornamen + tab sumber gelap kosong + footer `@repostium.id` sudah jadi 1 file; acuan visual di `assets/contoh_penggunaan.png`), lalu hanya diisi teks sumber & keterangannya via `assets/render_judul.py`.
- **Audio Asli Utuh + Backsound Identitas / Custom Audio (Opsional):** Tidak menggunakan voiceover/TTS — suara lapangan asli dari klip video dipertahankan natural (`1.0x`, `acrossfade`, `loudnorm`, `afade`), dan bisa dipadukan secara halus dengan 5 **backsound identitas bebas hak cipta** di `assets/sounds/` (**Berita**, **Kriminal**, **Sedih**, **Bahagia**, **Lucu**) atau **file audio custom apa saja** (MP3, WAV, M4A, AAC, OGG, OPUS, FLAC, AMR, WMA, dll.).
- **Teks Rata Tengah Berganti-Ganti & Input Timestamp (`00–05 DETIK`):**
  - **Tab label gelap di kiri atas** menampilkan sumber format **`SC/<akun>`** (otomatis terdeteksi dari naskah via `scripts/parse_script.py`, contoh: `SC/srirahmaw`, `SC/kosmetikfanny88`, `SC/warga`).
  - **5 detik pertama (`00–05 DETIK`):** Judul berita utama (terkunci 5 detik).
  - **Selanjutnya (`05–10 DETIK`, `10–15 DETIK`, dst.):** Teks keterangan ALL-CAPS rata tengah berganti halus tanpa tumpukan/bayangan, otomatis menyesuaikan durasi sisa video (`≤ 1 menit`).
- **Sensor & Diksi Aman Meta:** Potong cuplikan grafis, sensor otomatis bila diperlukan, dan pengecekan kata sensitif Meta.

## Konsep Folder Utama
- **`bahan/`** — Tempat menaruh video/foto mentah. **Otomatis dihapus isinya** setelah video selesai dibuat.
- **`hasil/`** — Khusus berisi **video final** (`repostium_<slug>_final.mp4`) dan **paket caption upload** (`repostium_<slug>_metadata.md`).
- **`tmp/`** — Khusus file sementara/QC (contact sheet, kartu teks sementara, audio sementara, QC sheet). **Otomatis dihapus isinya** setelah video selesai.
- **`projects/`** — Blueprint `project.json` konfigurasi berita.
- **`assets/`** — Generator kotak teks ornamen (`render_judul.py`), footer kuning resmi, template ornamen, dan font bundel.

---

## 3 Mode Interaktif (Desktop, Termux Android & APK GPU)

### Mode 1A — Desktop App Ringan untuk Windows (Tanpa Web Server, ~35–50 MB RAM)
- Klik dua kali **`start_desktop.bat`** (atau jalankan `python studio_desktop.py`) — langsung membuka jendela aplikasi desktop mandiri, tanpa browser & tanpa port/HTTP.
- Ingin dijadikan file **`.exe`**? Klik dua kali **`build_exe_windows.bat`** → menghasilkan **`RepostiumStudio.exe`** di folder utama.
- Dilengkapi panel **Posisi & Ukuran Textbox (9:16)** (seret langsung atau preset `Atas` / `Tengah` / `Bawah`), label sumber default **`sc/`** dengan tombol **`🔍 Deteksi`** terpisah, serta pemilih **Audio Custom (semua format audio)** + preview `ffplay`.

### Mode 1B — Interactive Visual Web Studio (Termux Android & Akses HP Lain via WiFi)
- **Termux / Linux / macOS (jalan di background + tampil live log):**
  ```bash
  ./start_server.sh    # jalankan di background + tampilkan log (Ctrl+C hanya stop log)
  ./stop_server.sh     # hentikan proses server background
  ```
  *(Shortcut Termux:Widget opsional: `mkdir -p ~/.shortcuts && ln -sf ~/repostium/stop_server.sh ~/.shortcuts/stop_repostium.sh`)*
- **Windows:** Klik dua kali **`start_studio.bat`** (background + live log, `Ctrl+C` hanya tutup log) dan **`stop_studio.bat`** untuk menghentikan server.
- Atau jalankan manual di foreground: `python studio_web.py`.

Buka `http://127.0.0.1:8765` di browser perangkat ini, **atau buka alamat WiFi/LAN** (`http://<IP-WiFi-Perangkat>:8765`, otomatis tampil di log startup) dari **HP/laptop lain di WiFi yang sama**:
- Upload/pilih video, foto, & audio dari `bahan/` (mendukung `video/*,image/*,audio/*`).
- **Atur Posisi & Ukuran Textbox (`9:16`) pakai mouse atau jari** langsung di atas frame asli + tombol preset cepat.
- Edit **Label Sumber** (`SC/<akun>`) dan **Daftar Kartu Teks** (Kartu #1 Judul, Kartu #2..N Keterangan) dengan pratinjau langsung + **Live Meta-Safe Word Scanner**.
- Pilih **Suasana Backsound Identitas Repostium** (`Berita`, `Kriminal`, `Sedih`, `Bahagia`, `Lucu`, `Audio Custom` upload/bahan, atau `Tanpa Backsound`) + slider volume & pemutar preview.
- Render 1-klik ke `hasil/` + pemutar video + pratinjau QC + tombol 1-klik **Bersihkan `bahan/` & `tmp/`**.

### Mode 2 — Interactive Terminal Studio (CLI Wizard)
```bash
python studio.py
```

### Mode 3 — Interactive AI Assistant (`AGENTS.md` + Workspace Skill)
Taruh bahan mentah di `bahan/`, buka repo di Antigravity / Cursor / Claude Code, lalu beri keterangan singkat/judul — AI lokal akan menginspeksi bahan di `tmp/inspect/`, menyusun sumber & kartu teks aman Meta, merender ke `hasil/` dengan audio asli utuh, mengecek QC visual di `tmp/`, lalu membersihkan `bahan/` dan `tmp/` otomatis.

---

## Instalasi di Termux (Android — 100% Native & Offline, Tanpa `pip`!)
```bash
pkg update && pkg install -y git
git clone https://github.com/mfxnan/repostium.git
cd repostium
bash setup_termux.sh
```
*(Hanya memasang paket native Termux: `python`, `ffmpeg`, `python-numpy`, `python-pillow` — tanpa `proot-distro`, tanpa Playwright/Chrome, tanpa OpenCV/SciPy, dan tanpa `edge-tts`!)*

Untuk menyalin video dari penyimpanan HP:
```bash
termux-setup-storage
cp ~/storage/downloads/video_mentah.mp4 bahan/
python studio_web.py
```

---

## Instalasi di Desktop (Windows / macOS / Linux)
1. Pastikan **Python 3.10+** dan **FFmpeg** (`ffmpeg` & `ffprobe`) terpasang di `PATH`.
2. Clone & install:
   ```bash
   git clone https://github.com/mfxnan/repostium.git
   cd repostium
   python3 -m venv .venv
   source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Jalankan `python studio_web.py`, `python studio.py`, atau langsung render blueprint:
   ```bash
   python scripts/make_video.py --config projects/<slug>/project.json
   ```
