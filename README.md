# Repostium Studio — Editor Video Berita 9:16 Alternatif CapCut (`@repostium.id`)

**Repostium Studio** adalah aplikasi editor & pipeline produksi video berita vertikal (`1080×1920`, `30 fps`) bagi **Repostium Media (`@repostium.id`)** — dirancang sebagai **alternatif CapCut pribadi yang cepat, 100% offline-ready, TANPA voiceover (audio asli video bawaan utuh), dan aman dari pelanggaran kebijakan Meta & YouTube Shorts**.

Tersedia lintas platform dengan sinkronisasi fitur penuh:
- **Android GPU APK** ([`android/`](android/)) — Hardware render berbasis **Media3 Transformer + OpenGL ES** (`RepostiumStudio-GPU-v*.apk`)
- **iOS Metal GPU IPA** ([`ios/`](ios/)) — Hardware render berbasis **AVFoundation + Core Image Metal** (`RepostiumStudio-iOS-v*.ipa`)
- **Web / Termux Studio** ([`studio_web.py`](studio_web.py)) — Akses langsung via browser lokal atau WiFi/LAN
- **Desktop Windows & CLI** ([`studio_desktop.py`](studio_desktop.py), [`studio.py`](studio.py), [`scripts/make_video.py`](scripts/make_video.py))

> Unduh rilisan APK & IPA terbaru beserta catatan perubahan tiap versi di [**GitHub Releases**](https://github.com/mfxnan/repostium/releases) atau baca riwayat lengkap di [`CHANGELOG.md`](CHANGELOG.md).

---

## Fitur Utama (v2.2.0)

### 1. CapCut-Grade Pro Multi-Track Timeline (`V1`, `T1`, `A1`)
- **Preview `9:16` Terkunci di Atas (`60 FPS` Native):** Pemutaran pratinjau memakai HTML5 `<video>` hardware-decoded asli (mulus + audio asli) yang tetap terlihat penuh saat membuka menu apa pun lewat **Slide-Up Bottom Sheet Drawer**.
- **Header Minimalis Bersih:** Logo + `Repostium` di kiri, tombol **Undo / Redo (30 langkah)** dan **Tema (`Terang` / `Gelap`)** di kanan, sedangkan tombol **Ekspor** berada di dock bawah.
- **Kontrol Presisi Standar Industri:**
  - **Playback Bar `42dp`:** Tombol **Frame Sebelumnya (`⏮`)**, **Play/Pause**, dan **Frame Berikutnya (`⏭`)** (`±1/30 detik`), lengkap dengan indikator waktu berjalan & total durasi.
  - **Time Ruler Interaktif & Playhead Putih Penuh (`2dp`):** Scrubbing langsung dengan jari/mouse, **Magnetic Snap**, dan **Marker Timeline**.
  - **Track `V1` (`58dp`), `T1` (`38dp`), `A1` (`42dp`):** Handle trim kiri/kanan langsung pada klip video & kartu teks, tombol **`+`** tambah klip cepat, **`Bisukan`** semua audio klip, dan **Kunci Track (`Track Lock`)** di `V1`.
  - **Gestur & Pintasan Modern:** **Pinch-to-Zoom 2 jari**, **Long-Press / Double-Tap Context Menu** pada klip & kartu teks, **Contextual Edit Bottom Dock** (ikon SVG monokrom tajam), serta **Pintasan Keyboard Eksternal** (`Space`, `Ctrl/Cmd+Z`, `Ctrl/Cmd+Shift+Z`, `Ctrl/Cmd+B`, `←`/`→`, `Home`/`End`, `Delete`).
- **Menu Frame Khusus (`Crop, Zoom, Geser & Blur`):** Mendukung mode **Fill 9:16** dan **Fit + Blur** ala CapCut per klip atau terapkan ke semua klip.
- **Durasi Fleksibel:** Default 1 menit (`≤ 60 detik`), dapat diatur ke mode **Ikuti Teks Naskah**, **Durasi Asli Video**, atau **Custom (> 1 menit)** tanpa gagal ekspor bila durasi video dan teks berbeda.

### 2. Koleksi 15 Font Headline Bawaan Offline (`assets/fonts/`)
Seluruh font terbundel langsung di dalam repo, APK Android, dan IPA iOS (**100% offline**), dengan *live preview* instan di tab **Teks**:
- **Default & CapCut Style:** `Plus Jakarta Sans ExtraBold` (Default Repostium), **`Steady — CapCut Style`** (`SteadyCapCut-Black.ttf`).
- **Headline Tebal & Mencolok:** `Bebas Neue`, `Anton`, `Oswald Bold`, `Archivo Black`, `League Spartan Bold`.
- **Modern & Profesional:** `Montserrat SemiBold`, `Montserrat Bold`, `Sora Bold`, `Space Grotesk Bold`, `Barlow Condensed Bold`, `Playfair Display Bold`, `Inter Bold`, `Inter Regular`.

### 3. Format Visual, Banner & Audio Resmi
- **Banner Gradasi Halus Resmi (`assets/repostium_textbox.png`):** Template gabungan `1080×1920` RGBA dengan gradasi kuning atas-bawah halus (`#FFCC00`), jendela video bersih proporsional di tengah, tab gelap sumber **`SC/<akun>`**, kotak teks ALL-CAPS rata tengah, dan footer `@repostium.id` (spesifikasi warna lengkap di [`docs/brand-repostium.md`](docs/brand-repostium.md)).
- **Custom Banner Builder & Upload PNG:** Mendukung ganti warna, bentuk, logo brand, posisi vertikal/horizontal, skala, maupun upload template PNG custom sendiri.
- **Audio Asli Video Utuh + BGM Identitas / Custom Audio:** Tanpa voiceover/TTS — suara lapangan asli dipertahankan natural (`1.0x`, `acrossfade`, `loudnorm`), plus 5 backsound identitas bebas hak cipta di `assets/sounds/` (**Berita**, **Kriminal**, **Sedih**, **Bahagia**, **Lucu**) atau **file audio custom apa saja** (`MP3`, `WAV`, `M4A`, `AAC`, `OGG`, `OPUS`, `FLAC`, `AMR`, dll.).
- **Input Timestamp (`00–05 DETIK`) & Sensor Aman Meta:** Parse otomatis format detikan ke kartu teks + deteksi sumber `SC/<akun>` + **Live Meta-Safe Word Scanner** ([`docs/meta-compliance.md`](docs/meta-compliance.md), [`docs/hook-formulas.md`](docs/hook-formulas.md)).

---

## Struktur Folder Repositori

| Folder / File | Fungsi |
|---|---|
| [`android/`](android/) | Source code **Android GPU App** (Kotlin, Media3 Transformer, OpenGL ES, WebView Studio) |
| [`ios/`](ios/) | Source code **iOS Metal GPU App** (Swift, AVFoundation, Core Image, XcodeGen `project.yml`) |
| [`assets/`](assets/) | Template resmi `repostium_textbox.png`, `logo.png`, **16 file font `.ttf`** (`assets/fonts/`), 5 BGM (`assets/sounds/`), dan `render_judul.py` |
| [`scripts/`](scripts/) | Engine CLI & utilitas (`make_video.py`, `parse_script.py`, `meta_checker.py`, `inspect_bahan.py`, `cleanup.py`) |
| [`docs/`](docs/) | Panduan branding & kode warna ([`brand-repostium.md`](docs/brand-repostium.md)), kepatuhan Meta ([`meta-compliance.md`](docs/meta-compliance.md)), formula naskah ([`hook-formulas.md`](docs/hook-formulas.md)) |
| [`.github/workflows/`](.github/workflows/) | CI/CD otomatis build & rilis APK signed + IPA unsigned berversi pada setiap tag `v*` |
| `bahan/` | Bahan mentah video/foto/audio untuk mode CLI/Web (otomatis dibersihkan setelah selesai) |
| `hasil/` | Video final (`repostium_<slug>_final.mp4`) & metadata caption upload (`repostium_<slug>_metadata.md`) |
| `tmp/` | File sementara & contact sheet QC (otomatis dibersihkan setelah lulus QC) |

---

## Cara Menggunakan

### 1. Android APK & iOS IPA (Direkomendasikan untuk Produksi Harian di HP)
- Unduh **`RepostiumStudio-GPU-v*.apk`** (Android) atau **`RepostiumStudio-iOS-v*.ipa`** (iOS — install via AltStore / SideStore / Sideloadly / TrollStore) dari halaman [**Releases**](https://github.com/mfxnan/repostium/releases).
- Seluruh font, template banner, dan BGM sudah tertanam di dalam aplikasi dan berjalan **100% offline** dengan akselerasi GPU.

### 2. Web Studio (Termux Android / Linux / macOS / Windows)
- **Termux / Linux / macOS:**
  ```bash
  ./start_server.sh    # jalankan di background + tampilkan log
  ./stop_server.sh     # hentikan proses server background
  ```
- **Windows:** Klik dua kali **`start_studio.bat`** (atau **`start_desktop.bat`** untuk mode Desktop App ringan tanpa browser, serta **`build_exe_windows.bat`** untuk kompilasi `RepostiumStudio.exe`).
- Buka `http://127.0.0.1:8765` di browser lokal atau via alamat IP WiFi/LAN dari HP lain.

### 3. CLI Wizard & AI Assistant (`AGENTS.md`)
- Terminal interaktif: `python3 studio.py`
- Render langsung dari blueprint: `python3 scripts/make_video.py --config projects/<slug>/project.json`
- Mode AI lokal (Antigravity / Cursor / Claude Code): taruh bahan di `bahan/` dan ikuti alur di [`AGENTS.md`](AGENTS.md).

---

## Instalasi Lokal (Termux & Desktop)

### Termux Android (100% Native & Offline)
```bash
pkg update && pkg install -y git
git clone https://github.com/mfxnan/repostium.git
cd repostium
bash setup_termux.sh
```

### Desktop (Windows / macOS / Linux)
1. Pastikan **Python 3.10+** dan **FFmpeg** (`ffmpeg` & `ffprobe`) terpasang di `PATH`.
2. Clone & pasang dependensi:
   ```bash
   git clone https://github.com/mfxnan/repostium.git
   cd repostium
   python3 -m venv .venv
   source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Jalankan `python studio_web.py` atau `python studio.py`.
