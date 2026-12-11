# Repostium Media — Instruksi untuk Gemini CLI / Antigravity

Baca dan ikuti seluruh standar produksi pada [`AGENTS.md`](AGENTS.md), [`docs/brand-repostium.md`](docs/brand-repostium.md), [`docs/meta-compliance.md`](docs/meta-compliance.md), dan [`docs/hook-formulas.md`](docs/hook-formulas.md).

## Ringkasan Aturan Inti
- **Template Asli (Jangan Buat Ulang):** Footer pakai langsung `assets/repostium_footer_ringkas_kuning.png`, textbox/banner pakai langsung `assets/repostium_judul_ornamen_template_kosong.png` lalu isi teks via `assets/render_judul.py`.
- **Tanpa Voiceover:** Pertahankan audio asli video bawaan utuh (`1.0x`, `acrossfade`, `loudnorm`).
- **Tab Label Sumber:** Ganti teks `HEADLINE` di tab gelap dengan sumber (misal `SUMBER: IG @AKUN` / `SUMBER: WARGA`).
- **Format Timestamp (`00–05 DETIK`):** 5 detik pertama terkunci untuk Judul (`Kartu #1`), selanjutnya keterangan berganti-ganti halus (`scripts/parse_script.py`, maksimal `< 1 menit`).
- **Folder & Auto-Cleanup:** Bahan mentah di `bahan/`, file sementara/QC di `tmp/`, hasil akhir di `hasil/`. Jalankan `python scripts/make_video.py --config projects/<slug>/project.json --keep-tmp`, cek `tmp/<slug>/qc_contact_sheet.jpg`, lalu bersihkan dengan `python scripts/cleanup.py`.
