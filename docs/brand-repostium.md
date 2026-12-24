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
   - Gunakan langsung file PNG gabungan resmi **`assets/repostium_textbox.png`** (`1080×1920` RGBA: bingkai kuning atas-bawah bergradasi halus ke jendela video transparan di tengah + kotak kuning ornamen, tab gelap sumber, 3 slash, dan footer `@repostium.id` dalam 1 file; acuan visual di `assets/contoh_penggunaan.png`).
   - Proporsi bingkai vertikal (`1080×1920`):
     - **Kuning atas solid (`#FFCC00`, alpha `100%`):** `y = 0..269` (`14%` — aman status bar & ikon atas Reels)
     - **Gradasi atas halus (`#FFCC00`, alpha `100% → 0%`):** `y = 269..518` (`13%`, kurva *quintic smootherstep* + *dithering*)
     - **Jendela video bersih (`alpha = 0%`):** `y = 518..1162` (`644 px` / `33,5%` — pas untuk video `16:9` utuh dan `4:3`/`1:1` lega)
     - **Gradasi bawah halus (`#FFCC00`, alpha `0% → 100%`):** `y = 1162..1397` (`12,2%`)
     - **Area kartu textbox + footer:** `y = 1421..1880`
   - **Tab gelap kosong di kiri atas kartu (`x=115..264, y=1469..1502`, area teks `x=142..256`):** Isi sumber singkat format **`SC/<akun>`** (contoh: `SC/srirahmaw`, `SC/kosmetikfanny88`, `SC/warga`).
   - **Area isi kuning (`x=104..976, y=1518..1738`):** Teks **ALL-CAPS rata tengah** (`PlusJakartaSans-ExtraBold.ttf`, maks 5 baris, warna `#0B0D11`) berganti halus (`0,10s` fade-out → `0,10s` fade-in tanpa ghosting):
     - **Kartu #1 (`00–05 detik`):** Judul utama / hook (terkunci 5 detik pertama).
     - **Kartu #2..N:** Teks keterangan lokasi, kronologi, hingga penutup/CTA (otomatis menyesuaikan durasi sisa video).
3. **Banner Resmi Permanen & Minimalis (v3.1.0+):**
   - Tidak ada lagi kustomisasi bentuk/warna/posisi banner di aplikasi — `assets/repostium_textbox.png` selalu tampil permanen pada kanvas virtual `1080×1920` (pengguna hanya memilih font di tab **Teks**).
   - Tidak perlu subtitle ASS melayang tambahan atau progress bar.
   - Jika ada visual yang disensor, cukup 1 baris teks halus transparan di safe-zone atas (`y = 148`): `Sebagian visual & identitas disensor demi privasi dan kenyamanan`.

## Palet Warna Resmi (Repostium Media)

### 1. Warna Banner & Bingkai Video (`assets/repostium_textbox.png`)
| Elemen | Kode Hex | RGB / Catatan |
|---|---|---|
| **Kuning Bingkai & Gradasi Atas/Bawah** | `#FFCC00` | `rgb(255, 204, 0)` — gradasi alpha `100% → 0%` di tengah |
| **Kuning Kartu Textbox (Permukaan)** | `#E6C212` | Gradasi kartu `#E9CB28` (kiri-atas) → `#D8B20C` (kanan-bawah) |
| **Highlight Border Atas Kartu** | `#E8C932` | Garis bevel tipis di tepi atas kartu |
| **Kuning Aksen Preset / Dot Tab** | `#FED815` | Dot kuning di dalam tab sumber (`#FED815` / `rgb(254, 216, 21)`) |
| **Tab Sumber Gelap (`SC/...`)** | `#0E1117` | Latar tab gelap kiri atas kartu |
| **Teks Tab Sumber** | `#FFFFFF` | Teks `SC/<akun>` di dalam tab gelap |
| **Ornamen 3 Slash (`///`) & Garis** | `#191910` | Garis tipis atas kartu `#B69B12`, garis pemisah footer `#C7A60F` |
| **Teks Judul & Keterangan Utama** | `#0B0D11` | `rgb(11, 13, 17)` — ALL-CAPS rata tengah |
| **Badge Footer `Repostium MEDIA`** | `#07090E` | Latar hitam pekat badge footer |
| **Teks Badge `Repost` (Putih)** | `#FFFFFF` | Teks putih pada badge `Repostium` |
| **Aksen Badge `ium` & `MEDIA`** | `#FFDB15` | Kuning terang aksen logo footer |
| **Teks Tagline & `@repostium.id`** | `#090A11` | Tagline, ikon sosmed, dan handle footer |
| **Bayangan Kartu (Drop Shadow)** | `#2D2400` | Bayangan lembut kartu di atas bingkai kuning (`rgba(0,0,0,0.35)`) |

### 2. Warna UI Aplikasi Flutter (`Repostium Studio v3.x` — OLED Pro Timeline)
- **Dark Mode (Default):** Scaffold `#09090B`, Topbar/Rail `#111113`, Timeline `#0D0D0F`, Time Ruler `#151517`, Tool Panel `#141418`, Section Card `#1B1B21`, Aksen Utama `#FED815`, Aksen Biru `#42A5FF`, Video Clip `V1` `#315B83`, Overlay/PiP `O1` `#594A82`, Text Clip `T1` `#87642F` (Aktif `#A87B36`), Audio Clip `A1` `#194A3D` + Waveform `#55D6A5`, Playhead `#FFFFFF`.
- **Light Mode:** Scaffold `#F9FAFB`, Panel `#FFFFFF`, Timeline `#F3F4F6`, Rail/Ruler `#E5E7EB`, Teks `#0B0D11`, Aksen `#2563EB` / `#B45309`.

## Tipografi Resmi & Koleksi 15 Font Bawaan Offline (`assets/fonts/`)
Selain font default **`PlusJakartaSans-ExtraBold.ttf`** (judul/kartu) dan **`Inter`** (label `SC/` & UI studio), Repostium Studio menyertakan 14 varian font tambahan yang terbundel offline di **Android APK, iOS IPA, dan CLI**:

| Kategori | Pilihan Font | File Bundel (`assets/fonts/`) | Cocok Untuk |
|---|---|---|---|
| **Default & CapCut** | Plus Jakarta Sans ExtraBold | `PlusJakartaSans-ExtraBold.ttf` | Default resmi Repostium |
| **Default & CapCut** | **Steady — CapCut Style** | `SteadyCapCut-Black.ttf` | Gaya headline tebal khas CapCut Steady |
| **Tebal & Mencolok** | Bebas Neue | `BebasNeue-Regular.ttf` | Judul pendek, tinggi & tegas |
| **Tebal & Mencolok** | Anton | `Anton-Regular.ttf` | Headline utama, sangat tebal |
| **Tebal & Mencolok** | Oswald Bold | `Oswald-Bold.ttf` | Headline panjang bernuansa koran |
| **Tebal & Mencolok** | Archivo Black | `ArchivoBlack-Regular.ttf` | Judul berita editorial modern |
| **Tebal & Mencolok** | League Spartan Bold | `LeagueSpartan-Bold.ttf` | Breaking news geometris & kokoh |
| **Modern & Editorial** | Montserrat SemiBold / Bold | `Montserrat-SemiBold.ttf`, `Montserrat-Bold.ttf` | Subheadline & berita nasional |
| **Modern & Editorial** | Sora Bold | `Sora-Bold.ttf` | Berita digital & futuristik |
| **Modern & Editorial** | Space Grotesk Bold | `SpaceGrotesk-Bold.ttf` | Konten teknologi & kontemporer |
| **Modern & Editorial** | Barlow Condensed Bold | `BarlowCondensed-Bold.ttf` | Headline panjang yang ramping |
| **Modern & Editorial** | Playfair Display Bold | `PlayfairDisplay-Bold.ttf` | Laporan khusus elegan / majalah |
| **Modern & Editorial** | Inter Bold / Regular | `Inter-Bold.ttf`, `Inter-Regular.ttf` | Teks bersih, mudah dibaca di layar HP |


