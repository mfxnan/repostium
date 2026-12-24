# Changelog — Repostium Studio

Semua catatan perubahan resmi untuk rilis **Repostium Studio** (Android GPU APK, iOS Metal GPU IPA, Web/Termux, Desktop, dan CLI).

## [v3.1.4] - 2026-12-24
### Fix Presisi Pemotong Klip (Split) & Playhead Tetap di Posisi Saat Memilih Klip
- **Seleksi Klip Tidak Lagi Melompatkan Playhead:**
  - Menghapus `setPlayhead(acc)` di `selectClip()` sehingga saat garis tengah (*playhead*) berada di tengah timeline lalu kamu mengetuk klip video, garis tetap diam di posisinya (seperti CapCut Mobile).
- **Pemotong Video (`Bagi`) Tepat di Garis Tengah (*Playhead*):**
  - `splitSelectedClip()` kini otomatis memotong **klip yang benar-benar berada di bawah garis tengah** tepat pada detik `playheadSec` (bukan fallback diam-diam ke tengah klip).
  - Menjaga konsistensi durasi & titik sumber (`first.dur + second.dur == durasi awal`, `first.t1 == second.t0`) dan mengunci playhead tepat di garis potongan.
  - Tombol **Bagi** otomatis menampilkan status aktif hanya saat playhead berada di dalam rentang potong valid (minimal `0,2 detik` dari tepi klip).
- **Sinkronisasi Garis Tengah Saat Zoom Timeline:**
  - `CapCutTimeline` kini menghitung ulang offset scroll setelah zoom in/out/Fit berubah sehingga posisi detik pada klip selalu sejajar tepat dengan garis tengah putih.

## [v3.1.3] - 2026-12-21
### Tombol About (`ⓘ`) di Pojok Kanan Atas dengan Notifikasi Update & Info Versi
- **Tombol About (`ⓘ`) di Pojok Kanan Atas Topbar:**
  - Memindahkan akses pembaruan ke tombol **About (`ⓘ`)** di pojok paling kanan atas (sebelah tombol tema Terang/Gelap).
  - Otomatis menampilkan **titik merah notifikasi** dan sorotan kuning pada ikon `ⓘ` apabila tersedia rilis baru di GitHub Releases.
- **Dialog Tentang Repostium Studio (`About`):**
  - Menampilkan logo, nama aplikasi, dan **Versi saat ini** (mis. `v3.1.3`) secara jelas.
  - Menyediakan **Kartu Pembaruan Aplikasi** terintegrasi di dalam dialog: status versi terbaru / badge **`BARU`** saat ada update, catatan rilis (*changelog*), tombol **Cek Update Sekarang**, serta tombol **Unduh & Pasang** langsung (Android dengan progress `0–100%`) atau **Unduh IPA** (iOS).

## [v3.1.2] - 2026-12-21
### Tombol In-App Update Permanen di Topbar & Perbaikan Bug Hasil Audit Mendalam
- **In-App Update Selalu Mudah Diakses di Topbar:**
  - Kini selalu ada tombol ikon **Cek Update** (`system_update_alt`) di pojok kanan atas Topbar (dan otomatis berubah menjadi badge kuning **`Update`** saat versi baru tersedia).
  - Mengetuknya akan membuka dialog **Pembaruan Aplikasi** yang menampilkan versi terpasang, pengecekan manual langsung ke GitHub Releases (`Cek Update`), pesan error jaringan yang jelas, serta tombol **`Unduh & Pasang`** (Android) / **`Unduh IPA`** (iOS).
- **Fix Bug Kritis Input API Key Gemini Menutup Sendiri:**
  - Mengganti `StatefulBuilder` bersarang dengan widget stateful `_GeminiKeyExpander` agar kolom input API Key di tab **Teks** tidak lagi menutup sendiri setelah mengetik 1 huruf.
- **Fix Undo Crop Overlay & Stabilitas ID Layer:**
  - `confirmOverlayCrop()` kini menyimpan kondisi *sebelum crop* ke Undo stack sehingga menekan **Undo** benar-benar mengembalikan batas crop semula.
  - `OverlayItem.copy()` mempertahankan `id` pada snapshot Undo/Redo dan hanya membuat `id` baru saat duplikasi.
- **Fix Lifecycle Audio Preview, Sync Mute & Post-Dispose Safety:**
  - Preview BGM otomatis berhenti saat mengganti mood, memulai pemutaran video, memulai render GPU, atau menutup aplikasi.
  - Toggle **Bisukan** klip langsung menyinkronkan volume `ExoPlayer`/`AVPlayer` secara instan.
  - Menambah proteksi `_disposed` di `StudioController.notifyListeners()` agar callback async tidak melempar error pasca-`dispose`, menyinkronkan klip saat tambah kartu pada mode durasi naskah, serta membersihkan dead code di Dart & iOS Metal compositor.

## [v3.1.1] - 2026-12-21
### Audit & Debugging 5 Versi Terakhir (`v3.0.4`–`v3.1.0`)
- **Fix Kritis Endpoint Model Gemini AI (`gemini-3.5-flash-lite` & `gemini-3.8-flash`):**
  - Hasil debugging API langsung menemukan bahwa model `gemini-2.5-flash` & `gemini-2.0-flash` mengembalikan `HTTP 404 NOT_FOUND` pada API Key baru. Kini otomatis memakai **`gemini-3.5-flash-lite`** (lalu `gemini-3.8-flash`) serta menyaring token *thinking* (`thought != true`) sebelum parsing JSON sehingga fitur **Cek AI Meta** berjalan 100% normal.
- **Fix Titik Pusat Rotasi Overlay di Preview (`PreviewStage`):**
  - Memperbaiki *alignment* sumbu putar `Transform.rotate` (`24.0 / totalH`) agar rotasi overlay berputar tepat di pusat gambar, identik dengan hasil ekspor GPU Android & iOS.
- **Keamanan Mode Crop saat Membatalkan Seleksi:**
  - Mengetuk area kosong preview saat berada di mode **Crop** kini otomatis memanggil `cancelOverlayCrop()` agar perubahan crop yang belum diselesaikan tidak tertinggal secara tidak sengaja.

## [v3.1.0] - 2026-12-21
### Banner Permanen, PiP/Overlay Interaktif Langsung di Preview (Drag/Resize/Rotate/Crop) & Indikator Status Moderasi AI 5-Status
- **1. Penghapusan Kustomisasi Banner (Banner Resmi Permanen):**
  - Menghapus tab **Banner**, panel custom builder, `BannerConfig`, dan pengaturan posisi/skala kotak sehingga Banner Resmi Repostium (`assets/repostium_textbox.png`) selalu tampil permanen tanpa menu tambahan (pilihan font tetap tersedia di tab **Teks**).
- **2. Maksimalkan PiP / Overlay Langsung di Layar Preview (Ala CapCut):**
  - **Move / Drag:** Geser langsung overlay di preview dengan sentuhan/mouse (terkompensasi rotasi).
  - **Resize 4 Sudut:** Tarik 4 handle sudut pada bounding box untuk memperbesar/memperkecil dengan menjaga rasio aspek.
  - **Rotate:** Tarik handle putar di atas bounding box untuk memutar dari titik pusat secara konsisten + badge sudut *real-time* (`0°`, `15°`, dll.).
  - **Crop di Preview:** Masuk ke mode **Crop** langsung di preview (area luar diredupkan, 4 handle tepi crop, tombol **Batal / Selesai** mengambang).
  - **Multi-Overlay & Sinkron Ekspor GPU:** Mendukung banyak overlay dengan transformasi & urutan layer independen (**Maju / Mundur**), dan seluruh transformasi (`x, y, scale, rotation, cropLeft/Top/Right/Bottom`) langsung diterapkan saat ekspor GPU Android (`Media3`) & iOS (`Metal`).
- **3. Perbaikan Indikator Status API Key Moderasi AI (5 Status Akurat):**
  - Tidak lagi menampilkan peringatan merah palsu saat API Key belum diatur — moderasi kontekstual bawaan tetap berjalan otomatis (`Moderasi Bawaan Aktif (API Key Opsional)` berwarna biru netral).
  - Membedakan 5 kondisi secara akurat: **Gemini AI Terkonfigurasi & Aktif** (hijau), **Moderasi Bawaan Aktif** (biru), **API Key Tidak Valid** (merah), **Koneksi Gemini Terganggu** (oranye), dan **Tidak Tersedia** (abu-abu).

## [v3.0.8] - 2026-12-21
### Update Aplikasi Langsung dari Dalam Aplikasi (In-App Self-Update Android & iOS)
- **Android: Unduh & Pasang APK Langsung dari Dalam Aplikasi:**
  - Setiap kali membuka aplikasi, Repostium Studio otomatis mengecek rilis terbaru di GitHub (`AppUpdater`).
  - Jika ada versi lebih baru, muncul tombol kuning **`Update`** di pojok kanan atas lengkap dengan catatan pembaruan (*changelog*).
  - Mengetuk **`Unduh & Pasang`** akan mengunduh APK langsung di latar belakang dengan *progress bar* `0–100%` lalu langsung memanggil installer Android via `FileProvider` (`REQUEST_INSTALL_PACKAGES`) — **menimpa versi lama tanpa menghapus draf/pengaturan**.
- **iOS:**
  - Menampilkan notifikasi **`Update`** yang langsung membuka halaman rilis GitHub di Safari untuk mengunduh file `.ipa` terbaru.

## [v3.0.7] - 2026-12-21
### Pembaruan API Key Gemini AI Tertanam
- Memperbarui `GEMINI_API_KEY` yang ditanam saat kompilasi APK Android & IPA iOS melalui GitHub Actions Secrets (`--dart-define=GEMINI_API_KEY`) untuk fitur **Cek AI Meta**.

## [v3.0.6] - 2026-12-21
### Moderasi Kata Meta Kontekstual dengan Gemini AI + Engine Offline Pintar
- **Integrasi Gemini AI (`gemini-2.5-flash` / `gemini-2.0-flash`) untuk Moderasi Kebijakan Meta & YouTube Shorts:**
  - Menambahkan tombol **`Cek AI Meta`** di tab **Teks** (`MetaModerationService`) yang membaca **konteks seluruh kalimat & kartu berita** sesuai standar komunitas terbaru Meta (IG/FB Reels/Threads) & YouTube Shorts.
  - Memberi alasan spesifik per temuan, saran padanan jurnalistik Indonesia yang netral, serta tombol **`Terapkan Hasil AI`** dalam 1 ketukan (tetap mendukung `Undo`).
  - `GEMINI_API_KEY` ditanam secara aman saat build via GitHub Actions Secrets (`--dart-define=GEMINI_API_KEY`), plus opsi *override* key langsung di Pengaturan Gemini AI pada tab Teks.
- **Upgrade Engine Offline Menjadi *Context-Aware* (Kondisional):**
  - Menghilangkan *false positive* untuk frasa aman seperti *donor darah*, *cek tekanan darah*, *pelaku UMKM/usaha/seni*, *rekaman CCTV kabur*, *mati lampu*, dan *membunuh hama*.
  - Saran pengganti otomatis menyesuaikan topik kalimat (misal `korban` → `pengendara` untuk lalu lintas, `warga terdampak` untuk bencana, `warga yang dirugikan` untuk penipuan/pencurian).
  - Menambahkan tombol **`Ganti`** dan **`Abaikan`** per kata sensitif agar pengguna punya kendali penuh.

## [v3.0.5] - 2026-12-21
### Audit & Fix Total Kanvas 1080×1920 Banner Resmi (Identik Pra-Flutter, Bebas Menutupi Label `sc/`)
- **Kanvas Virtual `1080×1920` Asli di Preview Flutter (`PreviewStage`):**
  - Menyamakan arsitektur preview Banner Resmi dengan versi pra-Flutter (`studio.html` & `render_judul.py`): seluruh template `repostium_textbox.png`, pil `sc/` (`x: 142–256, y: 1469–1502`), dan kotak teks (`x: 104–976, y: 1518–1738`) kini dihitung dan dirender pada kanvas `1080×1920` asli (skala font `12–58px`) lalu diperkecil seragam via `FittedBox(fit: BoxFit.contain)` — bebas distorsi pembulatan sub-piksel pada layar HP kecil.
- **Kunci Batas Aman Agar Teks Tidak Pernah Menutupi Label Hitam `sc/`:**
  - Mengunci batas minimum `textYOffset` di mode Banner Resmi (`>= -8px`) pada Preview Flutter, slider **Offset Vertikal Teks**, serta renderer GPU Android (`RepostiumCardRenderer.kt`) dan iOS (`RepostiumCardRenderer.swift`), sehingga meskipun pengguna sempat menggeser offset ke atas, teks tidak akan pernah naik menutupi pil hitam `sc/`.
- **Auto-Shrink GPU Android & iOS Lebih Fleksibel (`60pt → 12pt`):**
  - Memperluas batas pengecilan otomatis font pada hasil ekspor video Android & iOS dari minimal `16pt` menjadi `12pt` (hingga 8 baris) agar kalimat berita yang sangat panjang tetap muat rapi di dalam kotak kuning.

## [v3.0.4] - 2026-12-21
### Fix Teks Baris Terakhir Terpotong di Preview Banner (iOS & Android)
- **Fix `letterSpacing` Material 3 yang Menyebabkan Baris Ke-4 Terpotong:**
  - Mengunci `TextStyle(inherit: false, letterSpacing: 0.0, wordSpacing: 0.0)` secara identik pada `TextPainter` dan widget `Text` di `PreviewStage` (baik banner resmi maupun banner custom), sehingga `DefaultTextStyle` Material 3 tidak lagi melebarkan huruf secara diam-diam dan mendorong 1–2 kata terakhir keluar batas kotak kuning.
- **Lapisan Pengaman Ganda `FittedBox(fit: BoxFit.scaleDown)`:**
  - Menghapus pemotongan paksa `ClipRect` dan membungkus blok teks dengan `FittedBox(fit: BoxFit.scaleDown)` di dalam batas aman kotak kuning (`x: 110–970`, `y: 1528–1724`), sehingga bahkan perbedaan pembulatan sub-piksel CoreText iOS maupun Android tidak akan pernah memotong separuh huruf baris terakhir.
- **Tes Regresi Otomatis:**
  - Menambahkan widget test khusus yang menguji kalimat berita 4 baris panjang agar batas atas & bawah teks selalu 100% berada di dalam area aman kotak kuning.

## [v3.0.3] - 2026-12-21
### Perbaikan Mesin Sinkronisasi Durasi Video Mengikuti Teks Naskah (Otomatis Loop / Potong Presisi)
- **Fix Mode "Ikuti Durasi Teks Naskah" (dan ~1 Menit / Custom) yang Sebelumnya Terjebak di Durasi Video Asli:**
  - Memperbaiki 3 akar masalah sekaligus pada `StudioController`:
    1. Mengubah dropdown **Target Durasi Output** (misalnya memilih *Ikuti Durasi Teks Naskah*, *~1 Menit*, *45s*, *30s*, atau *Custom*) kini **langsung menyinkronkan klip timeline** secara otomatis — tidak lagi membiarkan durasi klip tetap 30 detik.
    2. Menghapus batas paksa `20 detik` pada `autoFillClips()` dan menambahkan **auto-loop halus** bila total durasi video mentah lebih pendek dari target naskah (contoh: video 30 detik + naskah 1 menit → otomatis menjadi `30s + 30s = 60.0s`; naskah 90 detik → `30s + 30s + 30s = 90.0s` tanpa gagal ekspor).
    3. Saat menempel/mem-parse naskah baru (`Proses Teks`), menambah/menghapus kartu teks, atau menekan **Ekspor**, timeline klip otomatis diselaraskan dengan durasi target apabila belum diubah manual.
- **Indikator Status Sinkronisasi di Tab Media:**
  - Menambahkan indikator langsung **`Sinkron: Video 60.0s sesuai target 60.0s`** (atau tombol cepat **`Samakan`** bila klip sempat di-trim manual).
- **Verifikasi Unit Test Otomatis:**
  - Menambahkan unit test baru untuk 5 skenario durasi (`30s → 60s naskah`, `30s → 90s naskah >1 menit`, `30s → 75s custom`, `30s → orig`, dan `90s → 59.5s sorotan`).

## [v3.0.2] - 2026-12-21
### Perbaikan Skala Font HP di Box Teks, Tombol Bersihkan Naskah & Galeri Langsung Android
- **Fix Teks Tidak Lagi Melebar ke Bawah / Terpotong di HP dengan Skala Font Sistem Besar:**
  - Mengunci `TextScaler.noScaling` pada perhitungan `TextPainter` maupun widget `Text` di `PreviewStage` serta merapikan padding aman kotak kuning (`y: 1528–1724`, tinggi `196px` pada kanvas `1080×1920`). Hasilnya, pengaturan ukuran font sistem HP tidak lagi mendorong baris terakhir keluar batas bawah kotak kuning.
- **Tombol Hapus / Bersihkan Naskah (`Bersihkan`):**
  - Menambahkan tombol **`Bersihkan`** berwarna merah di samping tombol **`Tempel`** pada kotak *Naskah Timestamp* di tab **Teks** untuk mengosongkan naskah dalam 1 ketukan.
- **Pemilihan Media Langsung ke Galeri / Photo Picker Bawaan Android (Bukan File Manager/ZArchiver):**
  - Tombol utama **`Galeri Video & Foto`** kini memakai **Android Native Photo Picker (`MediaStore.ACTION_PICK_IMAGES` / `ACTION_PICK`)** di Android (dan `PHPickerViewController` di iOS) sehingga langsung membuka galeri video & foto tanpa dialog File Manager/ZArchiver.
  - Tetap menyediakan tombol sekunder **`File`** di sebelahnya bila suatu saat ingin mengambil video/foto dari folder *Download* atau File Manager.

## [v3.0.1] - 2026-12-20
### Perbaikan Presisi Teks Box, Panel Menu Sejajar Timeline, Kontras Mode Terang & Audit Bug
- **Fix Teks & Tab `sc/` Presisi di Dalam Batas Aman Kotak Resmi (`PreviewStage`):**
  - Menyelaraskan koordinat pratinjau 9:16 agar **100% identik pixel-per-pixel** dengan hasil render GPU Android & iOS: tab `sc/` tepat di dalam pil hitam (`y: 1469–1502`), dan teks berita ketat di dalam batas aman kotak kuning (`x: 108–972`, `y: 1522–1736`) lengkap dengan `ClipRect` dan algoritma *auto-fit* `TextPainter` (`58pt → 14pt`) sehingga teks panjang tidak lagi melebar keluar kotak, menabrak tab hitam, maupun terpotong `...`.
- **Panel Menu Inline Sejajar Tinggi Timeline (Tidak Menutupi & Tidak Menggelapkan Preview):**
  - Mengganti modal popup `showModalBottomSheet` menjadi **panel inline CapCut (`StudioToolPanel`)** yang tampil persis sejajar garis atas area timeline (`50%` bawah layar), sehingga layar preview 9:16 di atas selalu **100% terlihat utuh, terang, dan tidak tertutup** saat menggeser slider Zoom, Geser X/Y, Blur, Font, maupun Banner.
- **Perbaikan Kontras Mode Terang (*Light Mode*):**
  - Jarum playhead tengah kini otomatis berubah gelap (`#11141B`) di Mode Terang agar kontras tajam (tetap putih di Mode Gelap).
  - Tombol **Selesai**, **Reset**, **Terapkan ke Semua Klip**, dan tab **Ekspor** kini kontras gelap yang tegas di Mode Terang (tidak lagi kuning pucat di atas latar putih).
- **Audit Bug Kursor Input Teks (`TextFormField`):**
  - Memperbaiki *key* input teks (`textRev`) sehingga kursor & keyboard di HP tidak pernah melompat/reset saat mengetik naskah, label `sc/`, atau mengedit kartu teks.
- **Workflow CI Bersih (Bebas Warning Kuning & Tanpa Build Dobel):**
  - Seluruh GitHub Actions diperbarui ke versi terbaru (`checkout@v7`, `setup-java@v6`, `upload-artifact@v7`, `download-artifact@v8`) dan workflow iOS duplikat sudah dihapus.

## [v3.0.0] - 2026-12-20
### Migrasi Total ke Flutter 120fps (1 Codebase Android & iOS) + Fokus Mobile GPU
- **1 Codebase UI Flutter untuk Android & iPhone (`lib/`):**
  - Seluruh antarmuka studio kini dibangun ulang 100% menggunakan **Flutter / Dart** sehingga tampilan, animasi, tipografi, dan pengalaman sentuhan antara Android dan iPhone benar-benar identik (1 konsep).
  - **Timeline Multi-Track 120fps Native (`GestureDetector` + `CustomPainter`):**
    - **Playhead Statis di Tengah (*CapCut Mobile Style*)** dengan scroll horizontal mulus yang langsung menyinkronkan preview 9:16, kartu teks, dan overlay PiP.
    - **Handle Trim In & Out Native (`V1`, `O1`, `T1`, `A1`)** memakai `GestureDetector` Flutter yang otomatis memenangkan arena gestur terhadap scroll horizontal — 100% bebas konflik WebView!
    - Lengkap dengan 4 track (`V1` Video/Foto, `O1` Overlay/PiP, `T1` Teks Berita, `A1` Audio/BGM), Track Lock `V1`, Mute All, Marker, Snap, Undo/Redo, Zoom `- / Fit / +`, dan Contextual Bottom Dock.
- **Mesin Render GPU Native 100% Dipertahankan (`MethodChannel` + `PlatformView`):**
  - **Android (`RepostiumStudio-GPU-v3.0.0.apk`):** Preview video real-time `ExoPlayer` (`PlatformView`) + ekspor Full HD 1080×1920 via **Media3 Transformer + OpenGL ES + `RepostiumPipOverlay`**.
  - **iPhone / iPad (`RepostiumStudio-iOS-v3.0.0.ipa`):** Preview video real-time `AVPlayer` (`UiKitView`) + ekspor Full HD 1080×1920 via **Metal CoreImage + VideoToolbox H.264 + `ScheduledOverlayCI`**.
  - Seluruh **15 Font Headline Offline** (termasuk `SteadyCapCut`), template resmi `repostium_textbox.png`, dan 5 track BGM identitas Repostium terbundel langsung 100% offline.
- **Pembersihan Fokus Mobile:**
  - Menghapus seluruh skrip **Web Server / Termux** (`studio_web.py`, `start_server.sh`, `setup_termux.sh`) dan **Desktop / Windows** (`studio_desktop.py`, `studio.py`, `*.bat`) agar repositori bersih dan fokus 100% pada aplikasi mobile **Android & iOS**.

## [v2.4.0] - 2026-12-20
### Playhead Diam di Tengah ala CapCut Mobile + Track Overlay / PiP (`O1`) + Fix Total Trim Sentuh di HP
- **Playhead Statis di Tengah (*CapCut Mobile Style*):**
  - Jarum playhead putih kini **diam persis di tengah layar timeline (`left: 50%`)**, sementara seluruh track (`V1`, `O1`, `T1`, `A1`) meluncur mulus saat timeline digeser ke kiri/kanan dengan padding otomatis setengah lebar layar (`--tl-half`).
  - Preview video 9:16, kartu teks, dan overlay PiP otomatis sinkron mengikuti posisi timeline di bawah garis tengah secara real-time, termasuk saat *pinch-to-zoom* 2 jari.
- **Track Overlay / Picture-in-Picture (`O1`, `#594A82`, `38dp`) + Render Native GPU:**
  - Tambahkan gambar/PNG/screenshot berita melayang di atas video pada rentang waktu tertentu (`[start, end]`) langsung lewat tombol **PiP (`O1`)** di rail kiri atau pil *Tambahkan overlay / gambar PiP*.
  - Dilengkapi **Contextual Overlay Dock** (`+ Overlay`, `Kecil/Besar`, `Naik/Turun`, `Kiri/Kanan`, `Duplikat`, `Hapus`), drag untuk geser posisi waktu di track `O1`, serta trim kiri/kanan.
  - Terintegrasi penuh ke pipeline GPU native: **Android Media3 (`RepostiumPipOverlay` / `OverlayEffect`)** dan **iOS Metal CoreImage (`ScheduledOverlayCI`)** sehingga overlay ikut terekspor mulus di MP4 1080×1920 di bawah banner berita.
- **Fix Total Geser Trim In & Out di Layar Sentuh HP (`V1`, `O1`, `T1`, `A1`):**
  - Memperbaiki masalah trim yang masih gagal di WebView Android/iOS asli karena scroll horizontal WebView membajak `pointermove` dan memicu `pointercancel`. Kini seluruh handle trim mengikat **dual `ontouchstart` + `touchmove` (`passive: false` + `preventDefault()`) sekaligus `pointer*` pada `window`**, sehingga geser Trim In maupun Trim Out bekerja mulus pada **Video (`V1`), Overlay (`O1`), Teks (`T1`), dan Audio BGM (`A1`)**.
- **Sinkron di Semua Platform:** Tersedia di **Android GPU (`RepostiumStudio-GPU-v2.4.0.apk`)**, **iOS Metal GPU (`RepostiumStudio-iOS-v2.4.0.ipa`)**, dan **Web / Termux (`studio_web.py`)**.

## [v2.3.0] - 2026-12-20
### Perbaikan Besar Gestur Timeline (Sesuai Part 8 & Part 9 `timeline.md`)
- **Fix Handle Trim Tidak Lagi Putus Saat Diseret (`V1` & `T1`):**
  - Memperbaiki bug kritis di mana event `pointermove` sebelumnya menempel pada elemen handle yang ikut ter-render ulang (`innerHTML`) saat digeser — kini seluruh event drag menempel pada `window` dengan penguncian scroll otomatis sehingga trim kiri & kanan berjalan mulus tanpa putus di HP maupun desktop.
  - Membuka `overflow: visible` pada segmen klip sehingga **area sentuh handle trim penuh `34×58 dp`** (visual `12 dp`) kini mudah diraih jari tanpa terpotong tepi klip, sekaligus menambahkan **handle kiri & kanan** pada kartu teks `T1`.
- **Seret Klip Video (`V1`) & Kartu Teks (`T1`) untuk Pindah Urutan (*Drag-to-Reorder*):**
  - Tahan klip/kartu sejenak (`~120ms` saat sudah terpilih, `~260ms` saat belum terpilih) untuk mengaktifkan **mode drag** dengan efek angkat (*glow* biru `#42A5FF`, getar haptik ringan, dan garis panduan drop biru vertikal `#tlDropLine`) — geser ke kiri/kanan untuk memindah urutan klip video maupun kartu teks tanpa bertabrakan dengan scroll horizontal timeline!
- **Playhead Handle `44×44 dp` Bisa Langsung Diseret + Tap Area Kosong:**
  - Kepala playhead putih kini memiliki zona sentuh `44×44 dp` yang bisa langsung ditarik untuk scrubbing lintas semua track (tidak lagi `pointer-events: none`), ditambah fitur tap area kosong di timeline untuk memindahkan playhead secara instan.
- **Track Audio (`A1`) Bisa Dipilih & Diedit Langsung di Contextual Dock:**
  - Ketuk bar waveform BGM di `A1` untuk memilihnya (border putih aktif) dan memunculkan toolbar kontekstual audio di dock bawah (**Ganti BGM**, **Vol -10%**, **Vol +10%**, **Hapus BGM**), serta ketuk 2× untuk membuka menu cepat audio.
- **Sinkron di Semua Platform:** Tersedia di **Android GPU (`RepostiumStudio-GPU-v2.3.0.apk`)**, **iOS Metal GPU (`RepostiumStudio-iOS-v2.3.0.ipa`)**, dan **Web / Termux (`studio_web.py`)**.

## [v2.2.0] - 2026-12-19
### Koleksi 15 Font Headline Bawaan Offline (Google Fonts + CapCut Steady Style)
- **Pilihan Font Teks Langsung di Tab Teks (`100% Offline`, Langsung Terbundel di APK & IPA):**
  - Menambahkan dropdown **Pilihan Font Teks (Bawaan Offline)** di tab **Teks** dengan pratinjau langsung (*live preview*) di layar 9:16 maupun saat render video MP4 final!
  - **Font CapCut & Default:** `Plus Jakarta Sans ExtraBold` (Default Repostium) & **`Steady — CapCut Style`** (`SteadyCapCut-Black.ttf`, tebal & tegas bergaya neo-grotesque CapCut Steady).
  - **Font Headline Tebal & Mencolok:** `Bebas Neue`, `Anton` (Headline Utama), `Oswald Bold` (Headline Panjang / Koran), `Archivo Black` (Judul Berita Editorial), dan `League Spartan Bold` (Breaking News).
  - **Font Modern & Profesional:** `Montserrat SemiBold`, `Montserrat Bold`, `Sora Bold`, `Space Grotesk Bold`, `Barlow Condensed Bold`, `Playfair Display Bold`, `Inter Bold`, dan `Inter Regular`.
- **Dukungan Penuh Native Render Engine:**
  - Seluruh 14 file `.ttf` baru ikut terbundel otomatis di dalam **Android GPU APK (`RepostiumStudio-GPU-v2.2.0.apk`)**, **iOS Metal GPU IPA (`RepostiumStudio-iOS-v2.2.0.ipa`)**, **Web / Termux (`studio_web.py`)**, dan **CLI (`assets/render_judul.py`)** — berfungsi penuh tanpa koneksi internet.
  - Pilihan font tersimpan otomatis di draft proyek dan berfungsi baik di **Banner Resmi** maupun **Custom Banner Builder**.

## [v2.1.0] - 2026-12-19
### Upgrade Timeline Pro Standar Industri + Header Bersih Sesuai Permintaan
- **Header Atas Bersih & Minimalis (Sesuai Permintaan):**
  - Menghapus tulisan `GPU` / `Metal GPU` / `1080p` dan tombol `Ekspor` dari bar atas.
  - Bar atas kini khusus menampilkan **Logo + Repostium** di kiri, serta tombol **Undo / Redo** dan **Pengaturan Tema (`Terang` / `Gelap`)** di kanan, sementara tombol **Ekspor** tetap rapi di dock bawah.
- **Sistem Desain Timeline Standar Industri (`#0D0D0F` / `#111113` / `#42A5FF`):**
  - Warna track lebih kontras dan presisi: penggaris waktu `#151517` (`30dp`), track video `V1` `#315B83` (`58dp`), track teks `T1` `#87642F` (`38dp`, aktif `#A87B36`), track audio `A1` `#194A3D` dengan waveform `#55D6A5` (`42dp`), serta jarum playhead putih `2dp` dengan kepala `14×14`.
- **Kontrol Frame-by-Frame (`42dp` Playback Bar):**
  - Menambahkan tombol **Frame Sebelumnya (`⏮`)** dan **Frame Berikutnya (`⏭`)** di sisi kiri & kanan tombol Play/Pause (`1/30 detik` per ketukan), plus tampilan terpisah waktu berjalan di kiri dan total durasi di kanan.
- **Kunci Track (`Track Lock`) di `V1`:**
  - Tombol gembok baru di pojok kiri atas timeline untuk mengunci/membuka track `V1` agar klip tidak tergeser, terpotong, atau termute secara tidak sengaja saat mengedit teks atau audio.
- **Pinch-to-Zoom 2 Jari & Menu Konteks Tahan Lama (*Long-Press* / *Double-Tap*):**
  - Cubit 2 jari langsung di area timeline untuk memperbesar/memperkecil skala waktu secara halus sambil mempertahankan titik fokus waktu di bawah jari.
  - Tahan klip `V1` atau kartu teks `T1` selama `~0.5 detik` (atau ketuk 2×) untuk membuka **Menu Aksi Cepat** (Bagi di Playhead, Duplikat, Bisukan/Aktifkan Audio, Crop/Zoom, Geser Kiri, Hapus).
- **Pintasan Keyboard Eksternal (Tablet / Desktop / Bluetooth Keyboard):**
  - Mendukung `Space` (Putar/Jeda), `Ctrl/Cmd+Z` (Undo), `Ctrl/Cmd+Shift+Z` (Redo), `Ctrl/Cmd+B` (Bagi Klip), `←`/`→` (Geser 1 Frame), `Home`/`End` (Awal/Akhir), dan `Delete` (Hapus Klip terpilih), otomatis nonaktif saat mengetik di kotak teks.
- **Sinkron di Semua Platform:** Tersedia serentak di **Android GPU (`RepostiumStudio-GPU-v2.1.0.apk`)**, **iOS Metal GPU (`RepostiumStudio-iOS-v2.1.0.ipa`)**, dan **Web / Termux (`studio_web.py`)**.

## [v2.0.0] - 2026-12-19
### Perombakan Besar UI — Premium Minimalist Modern & Timeline Lega (Setara CapCut)
- **Area Timeline 3,5× Lebih Lega (`~329px` di layar HP, bukan lagi `~95px`):**
  - Mengubah struktur layar menjadi persis seperti **CapCut Mobile**: Topbar minimalis + **Preview `9:16` full-bleed `44dvh`** di latar hitam pekat `#000000` + **Transport Strip minimalis** + **Area Timeline Lega penuh** di separuh bawah layar!
  - Track **`V1` (`54px`)** kini lega dengan filmstrip thumbnail & tombol putih **`+`** di ujung klip untuk tambah media instan, plus tombol **`Bisukan`** di sisi kiri (mute/unmute semua klip dalam 1 ketukan).
  - Track **`T1` (`32px`)** tampil dengan bar oranye hangat bergaya CapCut yang menampilkan cuplikan naskah langsung, lengkap dengan handle kanan untuk ubah durasi teks.
  - Track **`A1` (`32px`)** menampilkan pill **`+ Tambahkan audio / backsound`** atau bar waveform emerald saat BGM aktif.
  - **Jarum Playhead Putih Penuh (`2px solid #FFFFFF`)** memanjang dari penggaris waktu (`00:00 · 00:02 · 00:04`) hingga dasar timeline, ditambah kontrol zoom mengambang (`− Fit +`) bergaya *glassmorphism*.
- **CapCut Slide-Up Bottom Sheet Drawer:**
  - Semua menu (`Media`, `Frame`, `Teks`, `Banner`, `Audio`, `Ekspor`) kini muncul sebagai **panel geser (*bottom sheet*)** yang naik mulus menutupi area timeline — **preview video `9:16` di atas tetap terkunci 100% terlihat**, lalu ketuk **`✓ Selesai`** (atau ketuk tab lagi) untuk kembali ke timeline lega.
- **Contextual Edit Bottom Dock (Ikon SVG Monokrom Tajam — Bebas Emoji):**
  - Saat klip `V1` atau teks `T1` diketuk, dock bawah otomatis berubah menjadi toolbar edit kontekstual bergaya CapCut (`<` Kembali | `Bagi`, `In -/+0.5s`, `Out -/+0.5s`, `Bisukan`, `Kiri/Kanan`, `Duplikat`, `Hapus`) tanpa menambah baris ekstra yang menyempitkan layar.
  - Seluruh ikon transport (`Play/Pause`, `Snap`, `Marker`, `Undo`, `Redo`, `Bisukan`) & dock kini menggunakan **ikon garis SVG monokrom tajam**, lengkap dengan pill **`1080p`** dan tombol **`Ekspor`** emas langsung di pojok kanan atas.
- **Sinkron di Semua Platform:** Tersedia serentak di **Android GPU (`RepostiumStudio-GPU-v2.0.0.apk`)**, **iOS Metal GPU (`RepostiumStudio-iOS-v2.0.0.ipa`)**, dan **Web / Termux (`studio_web.py`)**.

## [v1.5.0] - 2026-12-19
### Fitur Baru (Upgrade Timeline Pro bergaya CapCut & OpenCut)
- **Kanvas Timeline Skala Piksel & Time Ruler Interaktif (`00:00`, `00:05`, `00:10`...):**
  - Timeline kini menggunakan kanvas horizontal berskala waktu nyata (`px/detik`) yang bisa digulir mulus ke samping dan otomatis mengikuti jarum playhead saat video diputar.
  - **Scrubbing Langsung di Time Ruler:** Ketuk atau geser jari langsung di penggaris waktu untuk memindahkan jarum playhead (dengan kepala jarum merah bergaya CapCut) secara presisi.
- **Geser Handle Trim Langsung di Klip Video (`V1`) & Kartu Teks (`T1`):**
  - Ketuk klip `V1` mana saja untuk memunculkan border putih + **handle trim kuning kiri & kanan (`|◀` / `▶|`)** yang bisa langsung ditarik dengan jari/mouse untuk memangkas titik *In*/*Out* sambil melihat pratinjau video & tooltip durasi real-time.
  - Klip `V1` kini menampilkan **background filmstrip thumbnail** agar lebih mudah mengenali tiap potongan video.
  - Track `T1` kini menampilkan cuplikan teks kartu (`#1 JUDUL...`) lengkap dengan **handle kanan** untuk menggeser durasi kartu teks langsung dari timeline, serta toolbar aksi cepat khusus kartu teks (`Edit Teks`, `Teks -/+0.5s`, `Duplikat`, `Hapus`).
- **Undo / Redo (`↩ / ↪`), Zoom (`− / + / Fit`), Magnetic Snap (`🧲`), Marker (`🚩`), & Waveform Audio (`A1`):**
  - **Undo / Redo hingga 30 langkah** untuk setiap aksi Split, Trim, Geser, Duplikat, Mute, Hapus, dan Marker.
  - **Zoom In / Zoom Out / Fit** (plus `Ctrl/Alt + Scroll` di desktop) untuk edit presisi per `0.1 detik` maupun melihat keseluruhan proyek sekaligus.
  - **Magnetic Snap (`🧲`):** Otomatis menempel ke batas klip, batas kartu teks, marker, dan grid `0.5s` dengan garis panduan biru putus-putus (*snap guide*).
  - **Marker Timeline (`🚩`):** Tandai titik potong penting di penggaris waktu dan ketuk pin kuning untuk langsung melompat ke titik tersebut.
  - **Track `A1` bergaya Waveform:** Visualisasi bar gelombang audio untuk Audio Asli + BGM.
- **Sinkron di Semua Platform:** Tersedia serentak di **Android GPU (`RepostiumStudio-GPU-v1.5.0.apk`)**, **iOS Metal GPU (`RepostiumStudio-iOS-v1.5.0.ipa`)**, dan **Web / Termux (`studio_web.py`)**.

## [v1.4.1] - 2026-12-19
### Diperbaiki
- **Preview Video Mulus 60 FPS + Audio Asli (Bukan Slideshow 1 FPS Lagi!):**
  - Mengganti pemutaran preview berbasis ekstraksi thumbnail foto (`250ms` per frame) menjadi elemen **HTML5 `<video>` hardware-decoded asli** (`#stageVideo` + `#stageBgBlurVid` untuk mode *Fit + Blur*) yang digerakkan oleh `requestAnimationFrame`.
  - **Android (`MainActivity.kt`):** Menambahkan endpoint streaming lokal `/media?uri=...` dengan dukungan penuh **HTTP `206 Partial Content` (`Accept-Ranges: bytes`)** agar video galeri/file langsung berputar mulus di WebView lengkap dengan audio asli & seeking instan.
  - **iOS (`ViewController.swift`):** Menambahkan `RepostiumMediaSchemeHandler` (`repostium-media://`) dengan dukungan `206 Partial Content` agar video iPhone berputar mulus di WKWebView lengkap dengan audio asli.
  - **Web / Termux (`studio_web.py`):** Langsung memutar stream `/files/bahan/...` secara native di monitor `9:16`, tersinkronisasi otomatis dengan jarum playhead, perpindahan antar klip `V1`, pergantian kartu teks `T1`, dan status Mute per klip.

## [v1.4.0] - 2026-12-19
### Fitur Baru (Alternatif CapCut Pribadi — Multi-Track NLE)
- **Timeline Editor Multi-Track Interaktif bergaya CapCut (`V1` Video · `T1` Teks · `A1` Audio):**
  - **Playhead & Scrubbing Real-Time + Tombol Putar/Jeda (`▶ / ⏸`):** Geser penggaris waktu (`00:00.0 / 01:00.0`) atau tekan Play untuk memantau pergantian frame video & kartu teks langsung di monitor `9:16` sebelum ekspor.
  - **Toolbar Edit Klip Langsung di Timeline:** Ketuk segmen video mana saja di track `V1` untuk membuka aksi cepat:
    - **`✂ Bagi` (Split):** Memotong klip tepat di posisi playhead (atau tengah klip) menjadi 2 segmen independen.
    - **`In -/+0.5s` & `Out -/+0.5s` (Trim):** Memangkas titik awal & akhir klip secara presisi dengan pratinjau frame langsung.
    - **`🔊 Mute / 🔇 Unmute`:** Bisukan/aktifkan audio asli per klip (tampil di track `V1` & `A1`).
    - **`◀ / ▶` (Geser Urutan), `⧉ Duplikat`, dan `✕ Hapus`:** Atur susunan klip langsung dari timeline.
  - **Track Audio (`A1`):** Menampilkan status audio asli + backsound/audio custom aktif, dan bisa diketuk langsung untuk membuka pengaturan Audio.
- **Durasi Bebas Custom (Default tetap 1 Menit):**
  - Menambahkan pilihan **`Custom Durasi (Atur Detik Sendiri)`** (5s–1800s) di Android, iOS, Web/Termux, serta preset `90s / 120s / 180s` di Desktop.
  - Editan manual di timeline (split/trim/duplikat/custom) tidak lagi dipotong paksa di 60 detik (`allowOver60: true`).
- **Penamaan File Rilis Berversi Otomatis:**
  - File unduhan GitHub Release kini otomatis menyertakan nomor versi (`RepostiumStudio-GPU-v1.4.0.apk` & `RepostiumStudio-iOS-v1.4.0.ipa`) lengkap dengan catatan fitur baru per versi.

## [v1.3.0] - 2026-12-19
### Diperbarui
- **Tata Letak CapCut Sejati (Preview 9:16 Selalu Terkunci di Atas):**
  - Monitor pratinjau video `9:16` dan mini timeline (`V1`/`T1`) kini **terkunci permanen di bagian atas** layar (tidak ikut tergulir ke atas saat menggulir panel fitur di bawahnya) di **Android, iOS, dan Web/Termux**.
  - Hanya panel kontrol di bagian bawah yang menggulir secara independen sehingga perubahan Zoom, Geser, Blur, Teks, dan Banner selalu terlihat real-time di preview.
- **Menu Khusus `Frame` (Crop, Zoom, Geser & Blur):**
  - Memisahkan kontrol *Fill 9:16 / Fit + Blur (CapCut)*, *Zoom*, *Geser X/Y*, dan *Background Blur* ke tab tersendiri (`Frame`) di dock bawah 6-tab (*Media*, *Frame*, *Teks*, *Banner*, *Audio*, *Export*).
- **Perbaikan Total Mode Durasi "Ikuti Teks Naskah" & Gagal Ekspor Beda Durasi:**
  - Menghapus batas paksa `59.5 detik` saat memilih **Ikuti Durasi Teks Naskah (`cards`)** sehingga naskah >1 menit (misal 75s / 120s) benar-benar dirender penuh sesuai total durasi kartu teks (`allowOver60: true` / `cap_duration: false`).
  - **Auto-Loop Cerdas saat Video < Teks:** Jika total video lebih pendek daripada durasi teks/target, timeline otomatis mengulang klip video secara aman agar penuh sesuai durasi naskah.
  - **Audit & Pengamanan Ekspor (Video < Teks maupun Video > Teks):**
    - **Android (`RepostiumGpuRenderer.kt`):** Memeriksa durasi asli tiap klip via `MediaMetadataRetriever` dan membatasi `ClippingConfiguration` secara ketat ke durasi file asli (serta melewatkan clipping saat klip diputar utuh) agar Media3 tidak lagi gagal di batas EOF.
    - **iOS (`RepostiumGpuRenderer.swift`):** Menyusun `AVMutableComposition` terlebih dahulu untuk memperoleh `actualTimelineSec` aktual sebelum membangun jadwal kartu teks, serta membatasi range track audio sesuai durasi track asli agar tidak gagal ekspor.
    - **Python (`scripts/render_video.py`):** Memvalidasi durasi aktual tiap klip via `ffprobe`, mengamankan batas `prev_tail` saat crossfade klip pendek, dan menjaga jadwal kartu proporsional untuk rasio durasi berapa pun.

## [v1.2.2] - 2026-12-16
### Diperbarui
- **Banner Full-Frame Gradasi Atas-Bawah (`1080×1920`):** Mengganti template lama (`assets/repostium_textbox.png`) menjadi bingkai kuning `#FFCC00` atas & bawah dengan gradasi halus (*quintic smootherstep* + *dithering*) dan jendela video tengah yang proporsional (`y = 518..1162`).
- **Dokumentasi Palet Warna Resmi:** Mencatat seluruh kode warna hex/RGB banner dan UI Studio ke [`docs/brand-repostium.md`](docs/brand-repostium.md).
- **Perbaikan Teks Berantakan & Terlalu Ke Atas (sejak v1.2.0/v1.2.1):**
  - Menyesuaikan koordinat tab sumber (`x=142..256, y=1469..1502`) dan area teks (`x=104..976, y=1518..1738`) serta menghapus pengganda `1.12×` ukuran font pada Android Kotlin & iOS Swift.
  - Memperbaiki fallback wrapping dan vertical centering (`max(0, ...)`) di Python CLI, Desktop, Web, Android, dan iOS agar teks panjang mengecil rapi (`60→16pt`, hingga 7 baris) dan tidak menimpa tab sumber.
  - Menampilkan pratinjau penuh `9:16` di monitor editor untuk banner resmi dan `custom_png` `9:16` serta menjaga penempatan fullscreen di GPU overlay Android (`Media3`) dan iOS (`Metal`).
- **Catatan Rilis Otomatis per Versi:** Memperbarui workflow GitHub Release agar caption selalu menampilkan pembaruan spesifik tiap versi dari `CHANGELOG.md` + riwayat commit antar tag.

## [v1.2.1] - 2026-12-15
### Diperbarui
- **Perombakan UI Studio Pro NLE (bergaya CapCut):** Tata letak monitor pratinjau `9:16`, track timeline visual (`V1` / `T1`), dan panel kontrol kompak di Android, iOS, Web/Termux, dan Desktop.

## [v1.2.0] - 2026-12-15
### Ditambahkan
- **Custom Banner Builder & Upload PNG:** Dukungan memilih mode `Official`, `Builder` (5 bentuk: *Classic*, *Rounded*, *Minimal*, *Breaking*, *Pill Ribbon* dengan kustomisasi warna & radius), atau upload PNG custom + logo brand di semua platform.

## [v1.1.1] - 2026-12-15
### Diperbaiki
- **Permanent Android Release Keystore:** Mengonfigurasi signing keystore permanen di GitHub Secrets agar update `.apk` langsung bisa menimpa versi sebelumnya tanpa gagal verifikasi tanda tangan.

## [v1.1.0] - 2026-12-15
### Ditambahkan
- **Mode Durasi Klip Asli (`Pakai Utuh`):** Memakai durasi asli klip video tanpa pemotongan paksa 60 detik.
- **Tema Terang / Gelap (`Dark / Light Mode`):** Pengalih tema UI + utilitas paste/hapus cepat naskah.
- **Branding `logo.png` Resmi:** Menyematkan ikon aplikasi resmi Repostium di seluruh perangkat.

## [v1.0.9] - 2026-12-15
### Ditambahkan
- **Crop, Fit + Blur (CapCut), Zoom, dan Hapus `×`:** Kontrol skala/geser frame video (`Fill 9:16` vs `Fit + Blur`), zoom, dan tombol hapus cepat item media di semua perangkat.

## [v1.0.8] - 2026-12-15
### Diperbaiki
- **Pratinjau Langsung Menggunakan `repostium_textbox.png`:** Menyelaraskan monitor pratinjau Android, iOS, Web, dan Desktop agar langsung menampilkan aset PNG resmi.

## [v1.0.7] - 2026-12-15
### Diperbarui
- **Minimalist Dark Studio UI (Android & iOS):** Antarmuka tab mobile minimalis gelap dengan navigasi bawah ringkas.

## [v1.0.6] - 2026-12-14
### Ditambahkan
- **Rilis Otomatis Android APK & iOS IPA + AppIcon:** Workflow GitHub Actions untuk membangun `RepostiumStudio-GPU.apk` (Media3 + OpenGL ES) dan `RepostiumStudio-iOS.ipa` (Metal + VideoToolbox + AppIcon resmi), serta deteksi hardware H.264 otomatis di PC/Mac.
