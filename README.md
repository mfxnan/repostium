# Repostium Studio (`@repostium.id`) — Flutter Mobile Editor (Android & iOS)

Aplikasi editor video berita vertikal **9:16 (1080×1920)** lintas platform (**Android & iOS**) khusus untuk **Repostium Media (`@repostium.id`)**, dibangun dengan **1 codebase UI Flutter** yang terhubung langsung ke **mesin render GPU native** (**Android Media3 OpenGL ES** & **iOS Metal CoreImage / VideoToolbox**).

## Fitur Utama (`v3.1.4`)
- **1 Codebase Flutter (Android & iPhone Identik):** UI modern minimalis (Mode Gelap & Terang), header bersih (**Logo + Repostium | Undo / Redo / Tema / About `ⓘ`**), dan tombol **Ekspor** di dock bawah.
- **Banner Resmi Permanen (Tanpa Kustomisasi):**
  - Menggunakan langsung template gabungan resmi **`assets/repostium_textbox.png`** pada kanvas virtual **`1080×1920`** (identik antara preview Flutter & render GPU Android/iOS).
  - Pilihan **15 Font Headline Bawaan 100% Offline** tersedia di tab **Teks** (termasuk `Plus Jakarta Sans ExtraBold`, **`Steady — CapCut Style`**, `Bebas Neue`, `Anton`, `Oswald Bold`, `Archivo Black`, `League Spartan`, `Montserrat`, `Sora`, `Space Grotesk`, `Barlow Condensed`, `Playfair Display`, dan `Inter`).
- **PiP / Overlay Interaktif Langsung di Preview (`O1`, Ala CapCut):**
  - **Drag / Move** bebas (terkompensasi rotasi), **Resize 4 sudut** (rasio aspek terjaga), **Rotate** dari titik pusat dengan badge sudut *real-time*, dan **Mode Crop** langsung di layar preview (handle 4 tepi + tombol **Batal / Selesai**).
  - Mendukung **multiple overlay** independen dengan kontrol urutan layer (**Maju / Mundur**), dan seluruh transformasi langsung tersinkron ke ekspor GPU Android & iOS.
- **Timeline Multi-Track CapCut Style:**
  - **Playhead Statis di Tengah (`left: 50%`):** Geser timeline untuk *scrubbing* presisi dengan preview real-time (`ExoPlayer` / `AVPlayer`).
  - **4 Track Lengkap:** `V1` Video/Foto (`#315B83`), `O1` Overlay / PiP (`#594A82`), `T1` Teks Berita (`#87642F`), dan `A1` Audio/BGM Waveform (`#194A3D`).
  - **Seleksi & Pemotong (`Bagi`) Presisi:** Mengetuk klip **tidak** lagi menggeser posisi garis tengah; tombol **`Bagi`** memotong tepat klip di bawah garis tengah pada detik `playheadSec` (minimal `0,2s` dari tepi klip).
  - **Trim In/Out Native (`GestureDetector`),** sinkronisasi offset scroll saat Zoom/Fit, Kunci Track `V1`, Mute per klip/semua (sinkron instan ke player), Magnetic Snap, Marker, dan Undo/Redo stabil.
- **Target Durasi Fleksibel:** Default `~1 menit (59.5s)`, bisa pilih `45s`, `30s`, `Ikuti Durasi Teks Naskah` (otomatis *loop* jika video lebih pendek / *trim* jika lebih panjang), `Ikuti Durasi Klip Asli`, atau `Custom` bebas.
- **Moderasi Kata Meta Hibrida (5 Status Akurat):**
  - **Engine Kontekstual Offline** otomatis aktif tanpa API Key (bebas *false positive* untuk frasa aman seperti *donor darah*, *pelaku UMKM*, *CCTV kabur*, *mati lampu*, dan saran pengganti menyesuaikan topik).
  - **Gemini AI (`Cek AI Meta`):** Menggunakan **`gemini-3.5-flash-lite`** (fallback `gemini-3.8-flash`) dengan `GEMINI_API_KEY` ditanam via GitHub Actions Secret (`--dart-define=GEMINI_API_KEY`) plus opsi *override* key di tab **Teks**.
  - Indikator **5 status akurat** (tanpa peringatan merah palsu): Gemini Aktif (hijau), Moderasi Bawaan Aktif (biru), API Key Tidak Valid (merah), Koneksi Terganggu (oranye), Tidak Tersedia (abu-abu).
- **Tanpa Voiceover + Audio Asli Utuh + 5 Backsound Repostium Bebas Hak Cipta** (`berita`, `kriminal`, `sedih`, `bahagia`, `lucu`, atau file audio custom).
- **In-App Self-Update via Tombol About (`ⓘ`):**
  - Terletak di pojok kanan atas Topbar; otomatis memunculkan **titik merah notifikasi** saat ada rilis baru di GitHub Releases.
  - Dialog **Tentang Repostium Studio** menampilkan versi terpasang, changelog, tombol **Cek Update Sekarang**, dan **`Unduh & Pasang`** langsung (Android APK via `FileProvider`) atau **`Unduh IPA`** (iOS).

## Struktur Repositori
```text
├── lib/                       # UI & state Flutter lintas platform (Android & iOS)
│   ├── main.dart              # Shell studio, topbar (+ About/Update), transport bar, dual-mode dock
│   ├── models/                # studio_models.dart (StudioController, models, 15 bundled fonts)
│   ├── services/              # native_bridge.dart, meta_moderation_service.dart, app_updater.dart
│   └── widgets/               # preview_stage.dart, capcut_timeline.dart, bottom_sheets.dart
├── android/                   # Android Media3 GPU Renderer + ExoPlayer + APK self-installer
├── ios/                       # iOS Metal CoreImage GPU Renderer + AVPlayer UiKitView
├── assets/                    # Template resmi repostium_textbox.png, logo.png, 15 fonts, 5 BGM
├── scripts/                   # Alat bantu CLI & otomasi AI (parse_script, meta_checker, make_video)
├── docs/                      # Panduan brand, hook formulas, dan kepatuhan Meta
├── .github/workflows/         # release-mobile.yml (build APK signed, IPA unsigned, GitHub Release)
└── test/                      # Flutter unit & widget tests (studio_timeline_test.dart)
```

## Pengujian Lokal & CI
```bash
flutter analyze --no-fatal-infos
flutter test
```
Push tag `vX.Y.Z` otomatis memicu `.github/workflows/release-mobile.yml` untuk membangun, menguji, dan mempublikasikan rilis GitHub (APK Android & IPA iOS) menggunakan catatan dari `CHANGELOG.md`.

## Unduhan Rilis Terbaru (`v3.1.4`)
- **GitHub Releases:** https://github.com/mfxnan/repostium/releases/tag/v3.1.4
- **Android (`.apk` signed):** `RepostiumStudio-GPU-v3.1.4.apk` (atau update langsung lewat **About `ⓘ`** di dalam aplikasi)
- **iPhone / iPad (`.ipa` unsigned):** `RepostiumStudio-iOS-v3.1.4.ipa` (pasang via Sideloadly / AltStore / SideStore)
