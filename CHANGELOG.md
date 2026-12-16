# Changelog — Repostium Studio

Semua catatan perubahan resmi untuk rilis **Repostium Studio** (Android GPU APK, iOS Metal GPU IPA, Web/Termux, Desktop, dan CLI).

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
