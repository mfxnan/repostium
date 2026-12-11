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
2. **Kotak Kuning Ornamen Statis (`assets/render_judul.py`):**
   - Posisi statis di `y = 1312..1752` (`16px` di atas footer ringkas kuning).
   - **Tab label gelap di pojok kiri atas** (yang semula bertuliskan `HEADLINE` di template kosong) **WAJIB mencantumkan sumber**, contoh: `SUMBER: WARGA`, `SUMBER: DOK. WARGA`, `SUMBER: @AKUN`, `SUMBER: KOMPAS`.
   - Kotak kuning tetap diam/statis sepanjang video; hanya **teks ALL-CAPS di dalamnya yang berganti-ganti halus (`0.25s` crossfade)** setiap 5–8 detik:
     - **Kartu #1:** Judul utama / hook.
     - **Kartu #2..N-1:** Keterangan lokasi, kronologi, dan penanganan lapangan.
     - **Kartu #N:** Refleksi singkat & pertanyaan CTA komentar.
   - Maksimal 4–5 baris per kartu agar ukuran huruf tetap besar dan mudah dibaca di layar HP.
3. **Footer Ringkas Kuning (`assets/repostium_footer_ringkas_kuning.png`):**
   - Posisi `y = 1768..1872`, tampil konsisten sepanjang video.
4. **Minimalis & Bersih:**
   - Tidak perlu subtitle ASS melayang tambahan, banner atas, atau progress bar.
   - Jika ada visual yang disensor, cukup 1 baris teks halus transparan di safe-zone atas (`y = 148`): `Sebagian visual & identitas disensor demi privasi dan kenyamanan`.

## Palet Warna
- **Kuning Repostium:** `#FED815` / gradasi `#EAC91B → #E0B80B`
- **Hitam Pekat:** `#0B0D11` / `#000000`
- **Putih:** `#FFFFFF`
