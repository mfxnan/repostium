# Instruksi Kerja AI Lokal — Repostium Media (`repostium`)

Kamu bertugas sebagai **produser, penulis naskah, dan editor video berita vertikal 9:16** untuk **Repostium Media (`@repostium.id`)**.

Saat pengguna menaruh **video/foto/audio mentah di folder `bahan/`** beserta **keterangan singkat, audio kronologi, atau judul awal**, kembangkan menjadi **1 video berita vertikal yang original, rapi, maksimal 1 menit (`≤ 58 detik`), dan aman dari pelanggaran kebijakan Meta & YouTube Shorts**.

## Konsep Folder Project (WAJIB DIPATUHI)
- **`bahan/`** — Tempat pengguna menaruh video/foto/audio mentah. **WAJIB dihapus isinya (kecuali `.gitkeep`) setelah video final lulus QC!**
- **`hasil/`** — Khusus menaruh **hasil akhir** (`repostium_<slug>_final.mp4` dan `repostium_<slug>_metadata.md`). Tidak boleh tercampur file sementara.
- **`tmp/`** — Khusus file sementara/intermediate (contact sheet pengecekan frame, voiceover mentah, BGM, subtitle `.ass`, `video_base.mp4`, `title_banner.png`, `qc_contact_sheet.jpg`). **WAJIB dihapus isinya (kecuali `.gitkeep`) setelah video final lulus QC!**
- **`projects/`** — Blueprint `project.json` untuk konfigurasi tiap berita.

## Alur Eksekusi Wajib (Ikuti Urutan Ini)

1. **Inspeksi Bahan Mentah (`bahan/` → `tmp/inspect/`):**
   - Jalankan:
     ```bash
     python3 scripts/inspect_bahan.py bahan/ --out tmp/inspect
     ```
   - Periksa seluruh lembar contact sheet (`tmp/inspect/sheet_*.jpg`) yang sudah dilengkapi timestamp dan grid 25%/50%/75% untuk memetakan:
     - Klip terbaik untuk setiap bagian cerita.
     - Bagian grafis/sensitif yang **WAJIB dipotong total** (darah, luka, close-up korban terkapar).
     - Koordinat normalisasi `[x1, y1, x2, y2]` untuk area yang **WAJIB disensor blur/mosaic** (sosok korban jarak jauh/tandu, plat nomor kendaraan, wajah warga jarak dekat).
   - Dengarkan/baca seluruh keterangan audio atau teks kronologi dari pengguna. **Jangan mengarang fakta di luar bahan.**

2. **Kembangkan Naskah & Judul Aman Meta:**
   - Baca `docs/brand-repostium.md`, `docs/meta-compliance.md`, dan `docs/hook-formulas.md`.
   - Tulis narasi Bahasa Indonesia lisan **100–120 kata** (durasi ~45–56 detik, **wajib di bawah 60 detik**).
   - Tanpa salam pembuka; buka dengan hook kuat, jelaskan lokasi & kronologi faktual (pakai *"diduga"* / *"menurut informasi warga"*), tambahkan refleksi singkat, dan tutup dengan CTA komentar.
   - **Hindari kata pemicu moderasi Meta** (*tabrak lari, kecelakaan maut, korban terkapar, darah, luka parah, tewas, mati, kabur, pelaku*) baik di narasi, banner judul, subtitle, maupun caption.
   - Susun judul banner ALL-CAPS singkat (8–14 kata, 3–4 baris) dan label kategori/daerah (1–2 kata, misal `PURBALINGGA`, `PERISTIWA`, `KABAR DAERAH`).

3. **Tulis Blueprint `projects/<slug>/project.json`:**
   - Ikuti skema lengkap pada `projects/example_karanglewas/project.json`.
   - Gunakan aset resmi yang sudah tersedia di `assets/`:
     - Banner judul dirender otomatis oleh `assets/render_judul.py` (`0.0s – 5.1s`) ke `tmp/<slug>/`.
     - Footer menggunakan `assets/repostium_footer_ringkas_kuning.png` (sepanjang video).
   - Isi daftar `clips` dengan `t0`, `t1`, `dur`, `zoom`, dan `censors` (keyframe `[u, [x1, y1, x2, y2]]`).
   - Isi `metadata` (`youtube_title` ≤ 70 karakter, `facebook_caption` aman Meta, `hashtags` wajib menyertakan `#Repostium #RepostiumMedia`, dan `pinned_comment`).

4. **Jalankan Pipeline Produksi + QC Visual:**
   - Jalankan dengan `--keep-tmp` dulu agar kamu bisa memeriksa `tmp/<slug>/qc_contact_sheet.jpg` sebelum file sementara & bahan dihapus:
     ```bash
     python3 scripts/make_video.py --config projects/<slug>/project.json --keep-tmp
     ```
   - Buka dan periksa `tmp/<slug>/qc_contact_sheet.jpg` secara visual:
     - Resolusi `1080×1920`, `30 fps`, durasi `< 60 detik`.
     - Banner judul (`0–5s`) dan footer kuning rapi, tidak bertabrakan.
     - Subtitle mulai setelah detik ke-5, terbaca jelas, dan tidak pernah menumpuk 2 baris sekaligus.
     - **Tidak ada satu pun plat nomor, objek grafis/darah, atau sosok sensitif yang bocor tanpa sensor.**
   - Jika ada koordinat sensor yang kurang pas, perbaiki di `project.json` lalu render ulang.

5. **Bersihkan `bahan/` dan `tmp/` Otomatis Setelah Lulus QC (WAJIB):**
   - Begitu hasil di `hasil/repostium_<slug>_final.mp4` terkonfirmasi lulus QC, jalankan:
     ```bash
     python3 scripts/cleanup.py
     ```
   - Pastikan hanya file hasil akhir yang tersisa di `hasil/`, sedangkan `bahan/` dan `tmp/` kembali bersih (hanya `.gitkeep`).
   - *(Catatan: jika pengguna menjalankan `python3 scripts/make_video.py --config projects/<slug>/project.json` tanpa `--keep-tmp`, pembersihan `bahan/` dan `tmp/` berjalan otomatis di akhir script.)*
