# Repostium Studio (`@repostium.id`) — Flutter Mobile Editor (Android & iOS)

Aplikasi editor video berita vertikal **9:16 (1080×1920)** lintas platform (**Android & iOS**) khusus untuk **Repostium Media (`@repostium.id`)**, dibangun dengan **1 codebase UI Flutter 120fps** yang terhubung langsung ke **mesin render GPU native** (**Android Media3 OpenGL ES** & **iOS Metal CoreImage / VideoToolbox**).

## Fitur Utama (`v3.0.0`)
- **1 Codebase Flutter (Android & iPhone Identik):** UI premium minimalis modern (Mode Gelap & Terang), header bersih (Logo + Undo/Redo + Tema), tombol **Ekspor** di dock bawah.
- **Timeline Multi-Track CapCut Style 120fps:**
  - **Playhead Statis di Tengah (`left: 50%`):** Geser timeline ke kiri/kanan untuk *scrubbing* presisi dengan preview real-time (`ExoPlayer` di Android / `AVPlayer` di iOS).
  - **4 Track Lengkap:** `V1` Video/Foto (`#315B83`), `O1` Overlay / PiP (`#594A82`), `T1` Teks Berita (`#87642F`), dan `A1` Audio/BGM Waveform (`#194A3D`).
  - **Trim In/Out Native (`GestureDetector`):** Geser handle putih kiri/kanan dengan lancar di layar sentuh HP tanpa konflik scroll, plus Bagi (*Split*), Duplikat, Kunci Track `V1`, Mute per klip/semua, Magnetic Snap, Marker, dan Undo/Redo.
- **Durasi Fleksibel:** Default `~1 menit (59.5s)`, bisa custom durasi bebas (`> 1 menit`, `Ikuti Durasi Teks`, `Ikuti Durasi Klip Asli`, atau detik bebas).
- **15 Font Headline Bawaan 100% Offline:** `Plus Jakarta Sans ExtraBold`, **`Steady — CapCut Style`**, `Bebas Neue`, `Anton`, `Oswald Bold`, `Archivo Black`, `League Spartan`, `Montserrat`, `Sora`, `Space Grotesk`, `Barlow Condensed`, `Playfair Display`, dan `Inter`.
- **Tanpa Voiceover + Audio Asli Utuh + 5 Backsound Repostium Bebas Hak Cipta** (`berita`, `kriminal`, `sedih`, `bahagia`, `lucu`, atau file audio custom).
- **Sensor Kata Sensitif Meta & Caption Otomatis `≤ 500` Karakter.**

## Struktur Repositori
```text
├── lib/                       # 100% UI Flutter lintas platform (Android & iOS)
│   ├── main.dart              # Shell studio, topbar, transport bar, dual-mode dock
│   ├── models/                # StudioController, models, 15 bundled fonts
│   ├── services/              # NativeBridge (MethodChannel + EventChannel)
│   └── widgets/               # PreviewStage (9:16), CapCutTimeline, BottomSheets
├── android/                   # Android Media3 GPU Renderer + ExoPlayer PlatformView
├── ios/                       # iOS Metal CoreImage GPU Renderer + AVPlayer UiKitView
├── assets/                    # Template resmi repostium_textbox.png, 15 fonts, 5 BGM
├── scripts/                   # Alat bantu CLI & otomasi AI (parse_script, meta_checker, make_video)
├── docs/                      # Panduan brand, hook formulas, dan kepatuhan Meta
└── test/                      # Flutter widget & gesture tests
```

## Unduhan Rilis (GitHub Releases)
- **Android (`.apk` signed):** `RepostiumStudio-GPU-v3.0.0.apk`
- **iPhone / iPad (`.ipa` unsigned):** `RepostiumStudio-iOS-v3.0.0.ipa` (pasang via Sideloadly / AltStore / SideStore)
