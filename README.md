# Repostium Media — Interactive Video Berita 9:16 Studio (`@repostium.id`)

Pipeline & studio **interaktif** untuk produksi video berita vertikal (`1080×1920`, `30 fps`, maksimal `< 1 menit`) bagi **Repostium Media** — **TANPA voiceover**, mempertahankan **audio asli video bawaan utuh**, memakai **kotak kuning ornamen statis dengan label SUMBER** yang teks keterangannya berganti-ganti di atas footer kuning, otomatis bersih setelah selesai, **100% native Termux (offline-ready)**, dan aman dari pelanggaran kebijakan Meta & YouTube Shorts.

## Format Visual & Audio Resmi
- **Template Asli Tanpa Buat Ulang:**
  - **Footer:** Memakai langsung file PNG resmi `assets/repostium_footer_ringkas_kuning.png` apa adanya.
  - **Textbox / Banner:** Memakai langsung template PNG resmi `assets/repostium_judul_ornamen_template_kosong.png` lalu hanya diisi teks sumber & keterangannya via `assets/render_judul.py` (tanpa menggambar ulang kotak/banner dari HTML/Playwright).
- **Audio Asli Video Bawaan Utuh:** Tidak menggunakan voiceover/TTS — suara lapangan asli dari klip video dipertahankan natural (`1.0x`, disambung halus dengan `acrossfade` & `loudnorm`).
- **Teks Berganti-Ganti & Input Format Timestamp (`00–05 DETIK`):**
  - **Tab label gelap di kiri atas** (menggantikan tulisan `HEADLINE`) menampilkan **SUMBER** (otomatis terdeteksi dari naskah via `scripts/parse_script.py`, contoh: `SUMBER: IG @KOSMETIKFANNY88`, `SUMBER: WARGA`).
  - **5 detik pertama (`00–05 DETIK`):** Judul berita utama (terkunci 5 detik).
  - **Selanjutnya (`05–10 DETIK`, `10–15 DETIK`, dst.):** Teks keterangan berganti-ganti halus di kotak kuning statis, otomatis menyesuaikan durasi sisa video (`≤ 1 menit`).
- **Sensor Aman Meta:** Potong cuplikan grafis, sensor blur/mosaic keyframed untuk sosok sensitif/plat nomor/wajah dekat, dan pengecekan otomatis kata sensitif Meta.

## Konsep Folder Utama
- **`bahan/`** — Tempat menaruh video/foto mentah. **Otomatis dihapus isinya** setelah video selesai dibuat.
- **`hasil/`** — Khusus berisi **video final** (`repostium_<slug>_final.mp4`) dan **paket caption upload** (`repostium_<slug>_metadata.md`).
- **`tmp/`** — Khusus file sementara/QC (contact sheet, kartu teks sementara, audio sementara, QC sheet). **Otomatis dihapus isinya** setelah video selesai.
- **`projects/`** — Blueprint `project.json` konfigurasi berita.
- **`assets/`** — Generator kotak teks ornamen (`render_judul.py`), footer kuning resmi, template ornamen, dan font bundel.

---

## 3 Mode Interaktif (Desktop & Termux Android)

### Mode 1 — Interactive Visual Web Studio (Mouse & Layar Sentuh HP)
```bash
python studio_web.py
```
Buka `http://127.0.0.1:8765` di browser (Chrome desktop atau Chrome Android di Termux):
- Upload/pilih video dari `bahan/`.
- **Scrub frame & gambar kotak blur sensor pakai mouse atau jari** langsung di atas pratinjau `9:16`.
- Edit **Label Sumber** (`SUMBER: ...`) dan **Daftar Kartu Teks Keterangan** (Kartu #1 Judul, Kartu #2..N Keterangan) dengan pratinjau langsung + **Live Meta-Safe Word Scanner**.
- Render 1-klik ke `hasil/` (audio asli utuh!) + pemutar video + pratinjau QC + tombol 1-klik **Bersihkan `bahan/` & `tmp/`**.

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
