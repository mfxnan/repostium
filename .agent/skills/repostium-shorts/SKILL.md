---
name: repostium-shorts
description: Membuat video berita vertikal 9:16 (1080x1920, maks 1 menit) berbranding Repostium Media (@repostium.id) TANPA voiceover — mempertahankan audio asli video bawaan utuh, menggunakan kotak kuning ornamen statis dengan label SUMBER di tab HEADLINE yang teks keterangannya berganti-ganti di atas footer kuning, sensor gambar & kata aman Meta, menyimpan hasil ke hasil/, memakai tmp/ untuk sementara, lalu membersihkan bahan/ & tmp/ otomatis setelah QC.
---
# Repostium Shorts Creator (Workspace Skill — Audio Asli + Textbox Statis)

Ikuti seluruh aturan dan alur kerja pada `AGENTS.md`, `docs/brand-repostium.md`, `docs/meta-compliance.md`, dan `docs/hook-formulas.md`.

## Konsep Format & Folder
- **1 Template Gabungan Asli Tanpa Buat Ulang:**
  - WAJIB gunakan langsung **`assets/repostium_textbox.png`** (textbox kuning + tab sumber kosong + footer `@repostium.id` sudah jadi 1 file; acuan visual di `assets/contoh_penggunaan.png`), lalu hanya isi teks sumber & keterangannya via `assets/render_judul.py`.
- **Audio:** TANPA voiceover; audio asli video bawaan utuh (`1.0x`, `acrossfade`, `loudnorm`, `afade`).
- **Teks Rata Tengah & Input Timestamp (`00–05 DETIK`):** Tab gelap kosong diisi sumber singkat format **`SC/<akun>`** (`SC/srirahmaw`, `SC/warga`); **Kartu #1 (`00–05 detik`)** terkunci untuk Judul, **Kartu #2..N** berganti halus tanpa bayangan untuk keterangan (otomatis di-parse via `scripts/parse_script.py`).
- **`bahan/`** → bahan mentah (otomatis dibersihkan setelah lulus QC)
- **`hasil/`** → khusus hasil akhir (`repostium_<slug>_final.mp4` & `repostium_<slug>_metadata.md`)
- **`tmp/`** → khusus file sementara/QC (otomatis dibersihkan setelah lulus QC)

## Langkah Cepat
1. Scan bahan: `python3 scripts/inspect_bahan.py bahan/ --out tmp/inspect`
2. Inspeksi contact sheet (`tmp/inspect/sheet_*.jpg`) + keterangan pengguna.
3. Susun `projects/<slug>/project.json` (`source`, `cards`, `clips` dengan sensor blur, `metadata` aman Meta).
4. Render & tahan sementara untuk QC: `python3 scripts/make_video.py --config projects/<slug>/project.json --keep-tmp`
5. Verifikasi `tmp/<slug>/qc_contact_sheet.jpg` & `ffprobe`.
6. Bersihkan `bahan/` & `tmp/`: `python3 scripts/cleanup.py`
