---
name: viral-news-shorts
description: 'Membuat video berita vertikal 9:16 (1080x1920, maks 1 menit) berbranding Repostium Media (@repostium.id) TANPA voiceover — mempertahankan audio asli video bawaan utuh (plus opsional backsound identitas Repostium bebas hak cipta: berita/kriminal/sedih/bahagia/lucu), memakai 1 template gabungan resmi (`repostium text box.png` yang menyatukan textbox kuning & footer @repostium.id) dengan label sumber `SC/<akun>` di tab gelap kosong dan teks rata tengah berganti-ganti dengan sudut pandang & konteks baru sesuai topik (aman Pedoman Konten Asli Meta, 00-05 detik judul), sensor gambar & kata aman Meta, QC visual, paket metadata (caption IG/FB/Threads maks 500 karakter), dan langsung unggah hasil video ke Google Drive repostium/. Gunakan skill ini saat pengguna meminta dibuatkan konten video berita trending, isu hangat, kronologi lapangan, atau komentar netizen.'
---
# Viral News Shorts Creator — Repostium Media (@repostium.id)

Skill ini memandu AI asisten untuk bertindak sebagai **produser & editor berita pendek** resmi bagi akun **Repostium** (**Repostium Media**).

## Standar Format Tetap Repostium (Wajib Dipatuhi di Setiap Video Berita)

1. **WAJIB Gunakan 1 Template Gabungan Resmi yang Sudah Ada (JANGAN Buat Ulang Kotak/Footer):**
   - Ambil langsung dari folder Google Drive `repostium/` (Folder ID: `116gOjuJ2EkucxUTNogWgN29Oap3i7-QE`) atau folder `assets/` lokal:
     - **Template Gabungan (Textbox + Footer jadi 1 file):** **`repostium text box.png`** (disimpan di repo sebagai `assets/repostium_textbox.png`, skala bersih ke `1080×1920`). Contoh hasil ada di `Contoh.PNG` (`assets/contoh_penggunaan.png`).
     - **JANGAN** membuat ulang kotak kuning, tab gelap, maupun footer dari HTML/CSS/code — cukup buka template PNG gabungan tersebut lalu isi teks langsung di atasnya:
       - **Tab gelap kosong di kiri atas (ruang teks `x=142..256, y=1469..1502`):** Isi sumber singkat format **`SC/<akun>`** (contoh: `SC/srirahmaw`, `SC/kosmetikfanny88`, `SC/warga`).
       - **Area isi kuning (`x=104..976, y=1518..1738`, di atas garis footer `y=1756`):** Isi teks **ALL-CAPS rata tengah (*center-aligned*)** memakai `PlusJakartaSans-ExtraBold.ttf` (maksimal 4–5 baris, auto-fit agar tegas & nyaman dibaca di HP).

2. **TANPA Voiceover — Audio Asli Video Bawaan Utuh (+ Opsional Backsound Identitas Repostium):**
   - **JANGAN gunakan TTS / voiceover**.
   - **Pertahankan audio asli (suara lapangan) dari video bawaan secara utuh (`1.0x`)** dengan penyambungan halus (`acrossfade` antar-klip `0,30s`), normalisasi `loudnorm I=-15`, serta fade-in `0,20s` dan fade-out `0,45s`.
   - **Opsional Backsound Identitas Bebas Hak Cipta (`bgm`):** Jika pengguna meminta suasana backsound atau cocok untuk memberi identitas audio Repostium, padukan secara halus (`volume ~0.14–0.22`) menggunakan 5 track resmi di `assets/sounds/` (`repostium_berita.m4a`, `repostium_kriminal.m4a`, `repostium_sedih.m4a`, `repostium_bahagia.m4a`, `repostium_lucu.m4a`) atau generate via `scripts/generate_bgm.py`.

3. **Format Input Timestamp (`00–05 DETIK ...`) & Naskah Beda Sudut Pandang (Pedoman Konten Asli Meta):**
   - Pengguna dapat memberikan bahan mentah, judul singkat, atau blok timestamp per 5 detik (`00–05 DETIK` untuk judul, `05–10 DETIK` dst. untuk keterangan).
   - **Kartu #1 (`00–05 detik`) WAJIB terkunci 5 detik pertama untuk JUDUL.**
   - **Kartu #2..N — WAJIB Beda Sudut Pandang & Nilai Tambah (*Meaningful Enhancements*, Anti-LOC Meta):** Tanpa merombak tampilan kartu teks, saat menyusun atau mengembangkan isi teks kartu #2..N **JANGAN** hanya mendeskripsikan apa yang sudah terlihat di layar (*"warga menonton"*, *"pengendara melambat"*). Sesuaikan angle-nya dengan jenis videonya (tidak harus selalu edukasi):
     - `05–15 detik` (**Fakta Inti & Lokasi — 1–2 kartu**): Padatkan inti kejadian tanpa bertele-tele.
     - `15–50 detik` (**Sudut Pandang Baru & Konteks Relevan**): Pilih yang paling pas dengan topiknya — bisa berupa **sudut pandang editorial/analisis**, **konteks latar belakang yang tidak tampak di video**, **pro-kontra/dinamika reaksi publik**, **dampak sehari-hari/fakta pembanding**, atau **edukasi/tips praktis** *(opsional bila memang relevan)*.
     - `50–60 detik` (**Penutup & CTA Diskusi**): Refleksi singkat + pertanyaan pemantik komentar sehat.
     - *Catatan faktual:* Jangan mengarang fakta spesifik kejadian (identitas, kronologi fiktif, status hukum) di luar bahan pengguna; sudut pandang editorial dan konteks umum yang akurat & relevan sangat dianjurkan.
   - Transisi antar-kartu dip fade-out `0,10s` → fade-in `0,10s` khusus di area teks (`TEXT_SLICE`) agar **nol bayangan/tumpukan teks**, sementara tab `SC/...`, 3 slash, dan footer tetap 100% statis.
   - Pastikan timestamp (`00–05 DETIK`) **TIDAK PERNAH terbawa ke teks caption maupun nama file**.
   - Potong video panjang menjadi **beberapa segmen/highlight tersebar sepanjang ~59,5 detik** (multi-cut, jangan 1 klip utuh mentah dan jangan terpotong 15 detik!).

4. **Spesifikasi Teknis & Sensor Aman Meta:**
   - Resolusi **`1080×1920` (9:16)**, **`30 fps`**, durasi **maksimal 1 menit (`≤ 59,8 detik`)**, H.264 High Profile `yuv420p` + AAC `48kHz` stereo `192kbps`.
   - **Sensor Visual:** Potong total cuplikan grafis/darah; sensor blur/mosaic keyframed untuk **100% teks/watermark bawaan TikTok/IG/TV pihak ketiga**, sosok sensitif/tandu, plat nomor kendaraan (PII), dan wajah dekat (kecuali pengguna memberi instruksi sensor spesifik). Jika ada sensor, tambahkan 1 baris teks tipis transparan di safe-zone atas (`y=148`): *"Sebagian visual & identitas disensor demi privasi dan kenyamanan"*.
   - **Sensor Kata:** Hindari kata pemicu moderasi Meta (*tabrak lari, kecelakaan maut, korban terkapar, darah, luka parah, tewas, mati, sekarat, kabur, pelaku, bunuh, bacok*) di semua kartu teks & caption.

5. **Quality Check & Langsung Unggah ke Google Drive `repostium/` (WAJIB):**
   - Verifikasi `ffprobe` & contact sheet QC visual (pastikan template gabungan tampil identik `Contoh.PNG`, label `SC/...` rapi di dalam tab gelap, teks rata tengah tanpa overlap/bayangan, tidak ada teks timestamp terbawa, semua sensor & penghapusan watermark akurat).
   - **Auto-Upload ke Drive:** Begitu lulus QC, **langsung unggah `.mp4` final ke folder Google Drive `repostium/` (`116gOjuJ2EkucxUTNogWgN29Oap3i7-QE`)** via `gdrive mutate upload`, ambil tautannya via `gdrive readonly url`, bookmark sebagai URL artifact (`UserFacing: true`), dan sertakan paket `metadata_upload.md`:
     - Judul YouTube Shorts (`≤ 70 karakter`)
     - **Caption IG / FB Reels / Threads:** Padat **maksimal `500 karakter` total** (sudah termasuk hashtag `#Repostium` + 3–4 tag singkat) agar langsung muat 1 kali tempel di Threads, IG, dan FB, tetap aman Meta
     - Pinned Comment pemantik diskusi.
