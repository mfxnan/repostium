# Repostium Media — Instruksi untuk Gemini CLI / Antigravity

Baca dan ikuti seluruh standar produksi pada [`AGENTS.md`](AGENTS.md), [`docs/brand-repostium.md`](docs/brand-repostium.md), [`docs/meta-compliance.md`](docs/meta-compliance.md), dan [`docs/hook-formulas.md`](docs/hook-formulas.md).

## Ringkasan Aturan Inti
- **1 Template Gabungan Asli (Jangan Buat Ulang):** Gunakan langsung `assets/repostium_textbox.png` (textbox kuning + footer `@repostium.id` sudah jadi 1 file; acuan di `assets/contoh_penggunaan.png`), lalu hanya isi teks lewat `assets/render_judul.py`.
- **Tanpa Voiceover:** Pertahankan audio asli video bawaan utuh (`1.0x`, `acrossfade`, `loudnorm`, `afade`), dan opsional padukan secara halus dengan backsound identitas Repostium bebas hak cipta (`bgm.mood`: `berita`, `kriminal`, `sedih`, `bahagia`, `lucu` di `assets/sounds/`).
- **Tab Label Sumber:** Isi tab gelap kosong di kiri atas dengan format `SC/<akun>` (contoh: `SC/srirahmaw`, `SC/warga`).
- **Format Timestamp (`00–05 DETIK`):** 5 detik pertama terkunci untuk Judul (`Kartu #1`), selanjutnya teks rata tengah berganti halus (`scripts/parse_script.py`, maksimal `< 1 menit`).
- **Isi Naskah Beda Sudut Pandang (Pedoman Konten Asli Meta):** Tanpa ubah desain kartu, isi kartu #2..N wajib memberi **sudut pandang/konteks baru yang pas dengan topiknya** (analisis/opini, latar belakang, pro-kontra publik, dampak, atau edukasi bila relevan; lihat `docs/hook-formulas.md`)—bukan sekadar mendeskripsikan ulang tampilan layar. Bersihkan 100% watermark pihak ketiga & potong multi-klip.
- **Folder & Auto-Cleanup:** Bahan mentah di `bahan/`, file sementara/QC di `tmp/`, hasil akhir di `hasil/`. Jalankan `python scripts/make_video.py --config projects/<slug>/project.json --keep-tmp`, cek `tmp/<slug>/qc_contact_sheet.jpg`, lalu bersihkan dengan `python scripts/cleanup.py`.
