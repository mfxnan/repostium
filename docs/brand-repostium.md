# Panduan Branding Resmi — Repostium Media (@repostium.id)

## Identitas Akun
- **Nama Akun:** Repostium
- **Nama Branding:** Repostium Media
- **Handle Resmi:** `@repostium.id`
- **Tagline:** *Dari Peristiwa menjadi Informasi*

## Format Visual & Audio Resmi (Tanpa Voiceover)
1. **Audio Asli Video Bawaan Utuh:**
   - **Tidak menggunakan TTS / voiceover** agar suasana lapangan dan keaslian audio video bawaan tetap terjaga utuh.
   - Klip diputar natural (`1.0x`), disambung dengan `acrossfade` halus (`0.30s`) dan `loudnorm I=-15`.
2. **WAJIB Gunakan Template PNG Asli (JANGAN Buat Ulang Kotak/Footer):**
   - **Footer:** Gunakan langsung file PNG `assets/repostium_footer_ringkas_kuning.png` (`y = 1768..1872`) apa adanya tanpa membuat ulang.
   - **Kotak Teks / Banner:** Gunakan langsung template PNG `assets/repostium_judul_ornamen_template_kosong.png` (`y = 1312..1752`, `16px` di atas footer), lalu hanya isi teks sumber & keterangan di atas template tersebut via `assets/render_judul.py` — **jangan membuat ulang kotak kuning dari nol**.
   - **Tab label gelap di pojok kiri atas** (menggantikan `HEADLINE`) **WAJIB mencantumkan sumber**, contoh: `SUMBER: IG @KOSMETIKFANNY88`, `SUMBER: WARGA`, `SUMBER: KOMPAS`.
   - Kotak kuning tetap diam/statis sepanjang video; hanya **teks ALL-CAPS di dalamnya yang berganti-ganti halus (`0.25s` crossfade)**:
     - **Kartu #1 (`00–05 detik`):** Judul utama / hook (terkunci 5 detik pertama).
     - **Kartu #2..N:** Teks keterangan lokasi, kronologi, hingga penutup/CTA (otomatis menyesuaikan durasi sisa video).
   - Maksimal 4–5 baris per kartu agar ukuran huruf tetap besar dan mudah dibaca di layar HP.
4. **Minimalis & Bersih:**
   - Tidak perlu subtitle ASS melayang tambahan, banner atas, atau progress bar.
   - Jika ada visual yang disensor, cukup 1 baris teks halus transparan di safe-zone atas (`y = 148`): `Sebagian visual & identitas disensor demi privasi dan kenyamanan`.

## Palet Warna
- **Kuning Repostium:** `#FED815` / gradasi `#EAC91B → #E0B80B`
- **Hitam Pekat:** `#0B0D11` / `#000000`
- **Putih:** `#FFFFFF`
