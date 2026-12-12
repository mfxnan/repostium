# Panduan Branding Resmi — Repostium Media (@repostium.id)

## Identitas Akun
- **Nama Akun:** Repostium
- **Nama Branding:** Repostium Media
- **Handle Resmi:** `@repostium.id`
- **Tagline:** *Dari Peristiwa menjadi Informasi*

## Format Visual & Audio Resmi (Tanpa Voiceover)
1. **Audio Asli Video Bawaan Utuh + Backsound Identitas Repostium (Opsional):**
   - **Tidak menggunakan TTS / voiceover** agar suasana lapangan dan keaslian audio video bawaan tetap terjaga utuh.
   - Klip diputar natural (`1.0x`), disambung dengan `acrossfade` halus (`0.30s`) dan `loudnorm I=-15`.
   - Dapat dipadukan secara halus (`volume` ~`0.18–0.25`) dengan 5 **Backsound Identitas Repostium** bebas hak cipta di `assets/sounds/` (`repostium_berita.m4a`, `repostium_kriminal.m4a`, `repostium_sedih.m4a`, `repostium_bahagia.m4a`, `repostium_lucu.m4a`) yang memuat motif intro identitas Repostium dan disintesis lokal via `scripts/generate_bgm.py`.
2. **WAJIB Gunakan 1 Template Gabungan PNG Asli (JANGAN Buat Ulang Kotak/Footer):**
   - Gunakan langsung file PNG gabungan resmi **`assets/repostium_textbox.png`** (sudah menyatukan kotak kuning ornamen, tab gelap kosong, 3 slash, dan footer `@repostium.id` dalam 1 file; acuan visual di `assets/contoh_penggunaan.png`).
   - **Tab gelap kosong di kiri atas (`x=118..237, y=1459..1495`):** Isi sumber singkat format **`SC/<akun>`** (contoh: `SC/srirahmaw`, `SC/kosmetikfanny88`, `SC/warga`).
   - **Area isi kuning (`x=88..992, y=1516..1744`):** Teks **ALL-CAPS rata tengah** (`PlusJakartaSans-ExtraBold.ttf`, maks 4–5 baris, warna `#0B0D11`) berganti halus (`0,10s` fade-out → `0,10s` fade-in tanpa ghosting):
     - **Kartu #1 (`00–05 detik`):** Judul utama / hook (terkunci 5 detik pertama).
     - **Kartu #2..N:** Teks keterangan lokasi, kronologi, hingga penutup/CTA (otomatis menyesuaikan durasi sisa video).
4. **Minimalis & Bersih:**
   - Tidak perlu subtitle ASS melayang tambahan, banner atas, atau progress bar.
   - Jika ada visual yang disensor, cukup 1 baris teks halus transparan di safe-zone atas (`y = 148`): `Sebagian visual & identitas disensor demi privasi dan kenyamanan`.

## Palet Warna
- **Kuning Repostium:** `#FED815` / gradasi `#EAC91B → #E0B80B`
- **Hitam Pekat:** `#0B0D11` / `#000000`
- **Putih:** `#FFFFFF`
