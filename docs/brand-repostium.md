# Panduan Branding Resmi — Repostium Media (@repostium.id)

## Identitas Akun
- **Nama Akun:** Repostium
- **Nama Branding:** Repostium Media
- **Handle Resmi:** `@repostium.id`
- **Tagline:** *Dari Peristiwa menjadi Informasi*

## Aset Resmi di Folder `assets/`
1. **`assets/repostium_footer_ringkas_kuning.png`**
   - Ukuran `1080×1920` PNG transparan (`x=40, w=1000, h=104`, posisi `y=1768..1872`).
   - Tampil bersih di bagian bawah sepanjang durasi video (`fade-in 0.25s`, `fade-out 0.60s`).
2. **`assets/render_judul.py`**
   - Generator **Banner Judul Ornamen** (`1080×1920` PNG transparan, `x=40, w=1000, h=440`, menumpuk `16px` di atas footer ringkas pada `y=1312..1752`).
   - Hanya tampil pada **5 detik pertama (`0.0s – 5.10s`, fade-in `0.25s`, fade-out `4.75s–5.10s`)**.
   - Tab label gelap di kiri atas diisi lokasi/kategori singkat (misal `PURBALINGGA`, `PERISTIWA`, `KABAR DAERAH`, `EKONOMI`, `ISU PUBLIK`).
   - Judul ALL-CAPS otomatis menyesuaikan ukuran font (maksimal 5 baris, ideal 3–4 baris).

## Aturan Desain Visual Minimalis
- **Jangan menumpuk banner.** Tidak perlu banner atas, kartu tengah, progress bar, atau CTA bar tambahan.
- Bila ada visual yang disensor, cukup tampilkan 1 baris teks tipis transparan tanpa kotak di safe-zone atas (`y=152`, ukuran `26`):
  `Sebagian visual & identitas disensor demi privasi dan kenyamanan`
- **Subtitle Dinamis Sorot Kuning (`#FED815`):**
  - Mulai muncul bersih **setelah banner judul hilang (`t >= 5.20s`)**.
  - Posisi: area aman di atas footer (`MarginV = 395`, sekitar `y = 1420..1525`).
  - Format: 2–4 kata per tampil, `Noto Sans` Bold `74px`, outline hitam `7.5px`, shadow `3.5px`, kata aktif berwarna kuning `#FED815` dan kata lainnya putih `#FFFFFF`.
  - Wajib tanpa tumpang tindih (*zero overlap*) antar-chunk subtitle.

## Palet Warna
- **Kuning Repostium:** `#FED815` / gradasi `#EAC91B → #E0B80B`
- **Hitam Pekat:** `#0B0D11` / `#000000`
- **Putih:** `#FFFFFF`

## Gaya Suara, Tempo & Musik Latar
- **Voiceover:** Pria bariton tenang, hangat, berwibawa (`edge-tts` suara `id-ID-ArdiNeural`, `rate: "-5%"`, `pitch: "-6Hz"`).
- **Audio EQ:** `highpass=75Hz`, boost hangat `150Hz (+2.5dB)`, cut muddy `320Hz (-1.5dB)`, presence `3200Hz (+1.8dB)`, kompresor halus, `loudnorm I=-15`.
- **BGM:** Piano minor/pad lembut original bebas hak cipta (`scripts/generate_bgm.py`), di-ducking halus dengan `sidechaincompress` di bawah narasi, hasil akhir `loudnorm I=-14`.
