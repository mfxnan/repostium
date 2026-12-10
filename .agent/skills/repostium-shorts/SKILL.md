---
name: repostium-shorts
description: Membuat video berita vertikal 9:16 (1080x1920, maks 1 menit) berbranding Repostium Media (@repostium.id) dari bahan mentah di bahan/ dan keterangan singkat/judul, menyimpan hasil akhir ke hasil/, memakai tmp/ untuk file sementara, lalu membersihkan bahan/ dan tmp/ otomatis setelah lulus QC.
---
# Repostium Shorts Creator (Workspace Skill)

Ikuti seluruh aturan dan alur kerja pada `AGENTS.md`, `docs/brand-repostium.md`, `docs/meta-compliance.md`, dan `docs/hook-formulas.md`.

## Konsep Folder
- `bahan/` → tempat bahan mentah (otomatis dibersihkan setelah video selesai & lulus QC)
- `hasil/` → khusus hasil akhir (`repostium_<slug>_final.mp4` & `repostium_<slug>_metadata.md`)
- `tmp/` → khusus file sementara/QC per-frame (otomatis dibersihkan setelah video selesai & lulus QC)

## Ringkasan Langkah Cepat
1. Scan bahan mentah ke `tmp/inspect/`: `python3 scripts/inspect_bahan.py bahan/ --out tmp/inspect`
2. Inspeksi contact sheet ber-grid (`tmp/inspect/sheet_*.jpg`) + dengarkan/baca keterangan dari pengguna.
3. Kembangkan naskah 100–120 kata (45–56 detik, bebas kata pemicu Meta), judul banner ALL-CAPS, dan daftar klip + kotak sensor keyframed di `projects/<slug>/project.json`.
4. Render video ke `hasil/` (tahan `tmp/` sebentar untuk QC): `python3 scripts/make_video.py --config projects/<slug>/project.json --keep-tmp`
5. Periksa QC visual pada `tmp/<slug>/qc_contact_sheet.jpg` dan verifikasi `ffprobe` (`1080×1920`, `30fps`, `< 60s`).
6. Setelah lulus QC, bersihkan `bahan/` dan `tmp/`: `python3 scripts/cleanup.py`
7. Serahkan file akhir di `hasil/repostium_<slug>_final.mp4` beserta `hasil/repostium_<slug>_metadata.md`.
