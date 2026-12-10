---
name: repostium-shorts
description: Membuat video berita vertikal 9:16 (1080x1920, maks 1 menit) berbranding Repostium Media (@repostium.id) dari bahan mentah dan keterangan singkat/judul, lengkap dengan banner judul ornamen (0-5s), footer kuning, sensor gambar & kata aman Meta, voiceover bariton, BGM piano original, subtitle sorot kuning, dan paket upload.
---
# Repostium Shorts Creator (Workspace Skill)

Ikuti seluruh aturan dan alur kerja pada `AGENTS.md`, `docs/brand-repostium.md`, `docs/meta-compliance.md`, dan `docs/hook-formulas.md`.

## Ringkasan Langkah Cepat
1. Scan bahan mentah: `python3 scripts/inspect_bahan.py bahan/ --out output/inspect`
2. Inspeksi contact sheet ber-grid (`output/inspect/sheet_*.jpg`) + dengarkan/baca keterangan dari pengguna.
3. Kembangkan naskah 100–120 kata (45–56 detik, bebas kata pemicu Meta), judul banner ALL-CAPS, dan daftar klip + kotak sensor keyframed di `projects/<slug>/project.json` (contoh di `projects/example_karanglewas/project.json`).
4. Eksekusi pipeline penuh: `python3 scripts/make_video.py --config projects/<slug>/project.json`
5. Periksa hasil QC visual pada `output/<slug>/qc_contact_sheet.jpg` dan verifikasi `ffprobe` (`1080×1920`, `30fps`, `< 60s`).
6. Serahkan file `output/<slug>/repostium_<slug>_final.mp4` beserta `output/<slug>/metadata_upload.md`.
