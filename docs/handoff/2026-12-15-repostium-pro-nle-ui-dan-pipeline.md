# Handoff Konteks Sesi: Repostium Media — Pipeline Video Berita 9:16, GPU Mobile Apps & Audit UI Pro NLE (v1.2.1)

**Tanggal Handoff:** `2026-12-15`  
**Repositori:** `https://github.com/mfxnan/repostium.git` (`branch: main`)  
**Google Drive Folder Target (`repostium/`):** Folder ID `116gOjuJ2EkucxUTNogWgN29Oap3i7-QE`

> **Catatan Arsip:** Dokumen ini adalah *snapshot* historis versi `v1.2.1` (saat varian Web/Desktop masih ada). Untuk kondisi project terbaru (**Flutter Android/iOS `v3.1.4`**, banner permanen, PiP interaktif, moderasi Gemini AI 5-status, tombol About/In-App Update, dan fix split/playhead), lihat [`README.md`](../../README.md) dan [`CHANGELOG.md`](../../CHANGELOG.md).

---

## 1. Tujuan & Konteks Awal

Membangun ekosistem produksi video berita vertikal **9:16 (`1080×1920`, `30 fps`, maks `< 1 menit`)** berbranding **Repostium Media (`@repostium.id`)** yang konsisten di **4 platform sekaligus** (**Android GPU APK**, **iOS Metal GPU IPA**, **Web/Termux**, dan **Desktop Windows/Linux/macOS**) serta siap dikendalikan oleh AI asisten lokal (Antigravity / Cursor / Claude Code / Gemini CLI).

Kebutuhan inti yang diselesaikan sepanjang sesi ini:
1. **Format Produksi Tetap & Patuh Pedoman Konten Asli Meta:**
   - **Tanpa voiceover / TTS**: audio asli video bawaan dipertahankan utuh (`1.0x`, `acrossfade 0.30s`, `loudnorm I=-15`, `afade`), plus opsional **5 backsound identitas Repostium bebas hak cipta** (`berita`, `kriminal`, `sedih`, `bahagia`, `lucu`) atau **custom audio upload** semua format.
   - Menggunakan **1 template PNG gabungan resmi** (`assets/repostium_textbox.png`, menyatukan kotak kuning ornamen, tab gelap sumber, dan footer `@repostium.id`) tanpa menggambar ulang kotak/footer di HTML/CSS/code.
   - Label sumber di tab gelap kiri atas format **`SC/<akun>`** (default `sc/` dengan deteksi `@akun` terpisah).
   - Kartu #1 (`00–05 detik`) terkunci untuk judul berita; Kartu #2..N berganti-ganti rata tengah dengan transisi `TEXT_SLICE` (nol ghosting/bayangan) dan sudut pandang/konteks baru agar aman dari penalti *unoriginal content* Meta.
   - Input format timestamp (`00–05 DETIK`, dst.) diparsing otomatis tanpa membawa tulisan detikan ke caption maupun nama file, serta sensor kata & visual (hapus watermark pihak ketiga, plat nomor, konten sensitif).
2. **Ekspansi Multi-Platform & Akselerasi GPU:**
   - **Web / Termux (`studio_web.py`):** Dijalankan native di Termux (tanpa `pip` berat / OpenCV / Playwright), mendukung server background + live log (`start_server.sh`, `stop_server.sh`, `start_studio.bat`, `stop_studio.bat`) dan akses dari HP lain di WiFi yang sama (`0.0.0.0:8765`).
   - **Desktop Mandiri (`studio_desktop.py`):** Aplikasi Tkinter ringan tanpa browser (~35–50 MB RAM) + script pembungkus `.exe` Windows (`build_exe_windows.bat`, `setup_windows.bat`).
   - **Android GPU (`android/`) & iOS Metal GPU (`ios/`):** Rendering perangkat keras langsung di perangkat (Android MediaCodec/OpenGL, iOS AVFoundation/CoreImage Metal) lengkap dengan pemilih galeri/Photos native, GitHub Actions CI (`release-mobile.yml`), permanent Android release keystore agar update APK bisa ditimpa langsung tanpa uninstall, dan ikon resmi dari `assets/logo.png`.
3. **Peningkatan Fitur Editor & Custom Branding:**
   - Preview langsung di editor memakai template resmi `repostium_textbox.png`.
   - Fitur edit frame per klip seperti CapCut (**Fill 9:16** vs **Fit + Blur Latar**, **Zoom**, **Geser X/Y**, **Intensitas Blur**, serta hapus media/klip dengan tombol `✕` pojok).
   - Opsi target durasi **`Ikuti Durasi Klip Asli` (`orig`)**, tombol **Tempel Clipboard** & **Bersihkan** naskah, **Mode Gelap / Mode Terang**, serta **Custom Banner & Branding Builder** (mode `Resmi`, `Custom Builder` dengan 5 bentuk & palet warna/radius/opacity, atau `Upload PNG`, plus toggle tab sumber/footer & simpan preset lokal).
4. **Audit & Redesign UI Terakhir (`v1.2.1`):**
   - Merombak tampilan ke-4 platform agar menyerupai **aplikasi NLE komersial berbayar bergaya CapCut** (**"Repostium Pro Studio"**), menghapus kesan form AI kaku/norak dan membersihkan ikon emoji kartun dari kontrol UI.

---

## 2. Keputusan Teknis & Desain

1. **Sistem Desain "Repostium Pro Studio" (Obsidian + Cinema Gold):**
   - **Dark Mode:** Shell `#090A0D`, panel `#111319`, field `#181B23`, border tipis `1px` (`#232734`), teks `#F1F3F7`, muted `#8791A4`, dan aksen Cinema Gold `#F5C518` hanya dipakai selektif pada state aktif, slider knob, dan CTA Ekspor utama. Tersedia juga Light Mode serasi.
   - **Zero Cartoon Emojis di Kontrol UI:** Emoji pada tombol/heading (`☀️`, `🌙`, `🧹`, `📋`, `🎬`, `🚀`, `⚡`, `🔍`, `📐`, `🎨`, `⬆`, `◼`, `⬇`, `🎵`, `⏳`, dll.) diganti ikon **SVG monokrom inline** (HTML) atau tipografi bersih / simbol geometris minimal (`↻`, `✕`, `✓`).
2. **Layout Workspace Pro NLE 3-Pane (Web & Desktop):**
   - **Top Studio Bar (`studio-bar`):** Branding + tombol `Gelap/Terang` + `Bersihkan` + tombol primer `Ekspor Video`.
   - **Panel Kiri (Tabbed Workspace):** `Media` / `Teks` / `Audio` / `Ekspor` (di Desktop digabung ke `Media & Klip | Teks & Naskah | Audio & Ekspor`). Saat mulai render di Desktop/Web, tab otomatis fokus ke log ekspor.
   - **Panel Tengah (Dedicated 9:16 Studio Monitor + Timeline):** Viewport 9:16 gelap dengan Toolbar Posisi Cepat (`Atas` / `Tengah` / `Bawah` yang otomatis ter-highlight saat aktif), Scrubber Frame, dan **Dual-Track Interactive Timeline (`V1 Klip` + `T1 Teks`)** — klik segmen klip/kartu langsung mengganti pratinjau monitor.
   - **Panel Kanan (Tabbed Inspector):** `Frame & Posisi` | `Banner & Brand`.
   - Di Web (`studio_web.py`), layout responsif (`<=1120px`) menjaga kenyamanan dipakai di layar HP/Termux.
3. **Menjaga Kontrak Native Bridge Android & iOS:**
   - Pada `android/app/src/main/assets/studio.html` dan `ios/RepostiumStudio/Resources/studio.html`, seluruh **DOM ID** dan signature callback native (`AndroidBridge.*`, `sendNative(...)`, `onNativeMediaPicked`, `onNativeAudioPicked`, `onNativeFrameReady`, `onNativeBannerImagePicked`, `onNativeRenderProgress/Done/Error/Canceled`) dipertahankan 100% kompatibel dengan `MainActivity.kt` dan `ViewController.swift`.
4. **Fix Teknis Tkinter `_apply_theme` (`studio_desktop.py`):**
   - `ttk.Combobox` mewarisi `tk.Entry`, sehingga traversal `_walk()` tidak boleh memanggil `.configure(bg=...)` pada widget `ttk.*`. Widget `ttk.Entry`, `ttk.Combobox`, `ttk.Scale`, `ttk.Notebook`, `ttk.Scrollbar`, dan `ttk.Frame` dilewati oleh `_walk()` dan diwarnai lewat `ttk.Style` (`clam`) di `_setup_styles()`.
5. **Android Release Signing Permanen & Riwayat Rilis:**
   - `android/app/build.gradle.kts` membaca keystore rilis permanen (`CN=Repostium Studio`, SHA-256 `291db836906995f126f469e08e9037fb7ceb6271924c52d1bffb22eeb8e557db`) melalui GitHub Secrets di workflow `release-mobile.yml`. Pembaruan APK (`versionCode` naik bertahap ke `13`) bisa langsung ditimpa di Android tanpa menghapus versi sebelumnya.

---

## 3. Perubahan & File Terkait

### Core Pipeline & Assets
- `assets/render_judul.py` — Renderer teks template resmi (`repostium_textbox.png`), dukungan Custom Banner Builder (5 bentuk, warna, radius, opacity, logo, PNG custom) + pemetaan `TEXT_SLICE`.
- `assets/repostium_textbox.png`, `assets/contoh_penggunaan.png`, `assets/logo.png`, `assets/fonts/`, `assets/sounds/` — Aset template gabungan, logo resmi, font `PlusJakartaSans-ExtraBold`, dan 5 BGM identitas Repostium.
- `scripts/make_video.py`, `scripts/render_video.py`, `scripts/media_backend.py` — Pipeline FFmpeg multi-cut (`1080×1920`, `30fps`), `acrossfade`, `loudnorm`, custom BGM/mood BGM, crop/fill/fit+blur/zoom/pan, mode durasi `orig`, dan auto-cleanup `bahan/` & `tmp/`.
- `scripts/parse_script.py`, `scripts/meta_checker.py`, `scripts/inspect_bahan.py`, `scripts/generate_bgm.py`, `scripts/cleanup.py` — Parser timestamp `00–05 DETIK`, detektor `SC/<akun>`, scanner kata sensitif Meta, generator contact sheet, dan pembersih workspace.

### Aplikasi 4 Platform (UI Overhaul v1.2.1)
- `studio_web.py` — Studio Web/Termux 3-pane Pro NLE (`HTML_UI` dengan `#nleTimeline`, tab kiri/kanan, `topExportBtn`, SVG theme switcher, dan endpoint HTTP `/`, `/api/*`, `/files/*`).
- `studio_desktop.py` — Studio Desktop Tkinter 3-pane Pro NLE dengan `ttk.Scale` slider kustom, `ttk.Scrollbar` gelap/terang, `tl_canvas` (`V1`/`T1`) interaktif, sinkronisasi `pos_btns` & `top_export_btn`, serta fix `_apply_theme` untuk `ttk.*`.
- `android/app/src/main/assets/studio.html` & `android/app/build.gradle.kts` — Redesign Pro NLE UI mobile + `#nleTimeline`, tombol SVG, highlight preset posisi, bump ke `versionCode = 13` (`versionName = "1.2.1"`).
- `ios/RepostiumStudio/Resources/studio.html` & `ios/project.yml` — Redesign Pro NLE UI iOS + `#nleTimeline`, custom WebKit sliders, dock indicator, tombol SVG, bump ke `MARKETING_VERSION: "1.2.1"` (`CURRENT_PROJECT_VERSION: "14"`).
- `studio.py`, `start_server.sh`, `stop_server.sh`, `setup_termux.sh`, `start_studio.bat`, `stop_studio.bat`, `start_desktop.bat`, `build_exe_windows.bat`, `setup_windows.bat` — CLI wizard & launcher Termux/Windows.

### Aturan AI, Skill & Blueprint Produksi
- `AGENTS.md`, `GEMINI.md`, `CLAUDE.md`, `PROMPT_AI_LAIN.md` — Panduan kerja AI lokal & standar format Repostium.
- `.agents/skills/viral-news-shorts/SKILL.md` — Skill produksi video berita pendek Repostium (disinkronkan ke dalam repo dari `~/.gemini/skills/viral-news-shorts/SKILL.md` agar otomatis terbaca di sesi lokal).
- `docs/brand-repostium.md`, `docs/hook-formulas.md`, `docs/meta-compliance.md` — Pedoman brand, formula sudut pandang baru, dan kepatuhan Meta.
- `docs/handoff/2026-12-15-repostium-pro-nle-ui-dan-pipeline.md` — Dokumen handoff sesi ini.
- `projects/example_karanglewas/`, `projects/makassar_pettarani/`, `projects/gita_pakuwon_mall/`, `projects/gogo_car_wash_kalimalang/` — Blueprint `project.json` video yang sudah diproduksi & diunggah ke Google Drive `repostium/` selama sesi.
- `.github/workflows/release-mobile.yml` — Workflow CI build Android APK + iOS IPA + GitHub Release otomatis.

---

## 4. Status Terakhir

### Sudah Selesai & Teruji
- **Audit & Redesign UI v1.2.1** di **ke-4 platform** (`android/app/src/main/assets/studio.html`, `ios/RepostiumStudio/Resources/studio.html`, `studio_web.py`, `studio_desktop.py`) selesai dan lulus verifikasi:
  - `py_compile` lolos untuk `assets/render_judul.py`, `scripts/make_video.py`, `scripts/render_video.py`, `studio_web.py`, dan `studio_desktop.py`.
  - `node --check` valid & **0 Missing DOM IDs** (Android: 100 IDs, iOS: 92 IDs, Web: 94 IDs) serta **0 chrome emojis** di ke-4 platform.
  - HTTP smoke test `studio_web.py` (`/`, `/files/assets/logo.png`, `/files/assets/repostium_textbox.png`, `/api/bahan`, `/api/status`) lolos status `200`.
  - `xvfb-run` runtime test `studio_desktop.py` lolos (inisialisasi UI lengkap, klik preset `top`/`mid`/`bottom`, `_redraw_timeline()`, toggle Dark/Light theme, dan `_render_template_preview_pil()` menghasilkan `300×140`).
- **Rilis Mobile `v1.2.1` (GitHub Actions Run `49586700266`):**
  - `build-android` sukses (`1m48s`), `build-ios` sukses (`1m15s`), `publish-release` sukses (`13s`).
  - GitHub Release **`v1.2.1`** (`Latest`) terbit di `https://github.com/mfxnan/repostium/releases/tag/v1.2.1` tanpa menghapus rilis lama (`v1.0.6` s.d. `v1.2.0`).
  - `RepostiumStudio-GPU.apk` (12 MB) terverifikasi ditandatangani `CN=Repostium Studio` (SHA-256 `291db836...e557db`) dan berisi `assets/studio.html` terbaru (`nleTimeline`).
  - `RepostiumStudio-iOS.ipa` (6.8 MB) terverifikasi berisi `studio.html`, `AppIcon`, `logo.png`, `repostium_textbox.png`, dan `Info.plist`.
  - **Google Drive di folder `repostium/`** sudah diperbarui *in-place* ke versi `v1.2.1`:
    - `RepostiumStudio-GPU.apk` (`ID: 1XI-GHZBQYGr0jSGS7two6r7aT2y7yiMn`)
    - `RepostiumStudio-iOS.ipa` (`ID: 1nUsigwCFhNFsbbiZWNVD3si4EI-qBuqU`)
- **Video Berita Sesi Ini (Sudah Selesai & Diunggah ke Drive `repostium/`):**
  - `repostium_karanglewas_kutasari_final.mp4`
  - `repostium_makassar_pettarani_final.mp4`
  - `repostium_gita_pakuwon_mall_final.mp4`
  - `repostium_gogo_car_wash_kalimalang_final.mp4`

### Belum Selesai / Perlu Perhatian di Lokal
- Pengujian visual/interaksi langsung **di layar perangkat fisik** (APK `v1.2.1` di HP Android, IPA `v1.2.1` di iPhone via Sideloadly/AltStore, serta tampilan Tkinter langsung di monitor Windows/Desktop) belum sempat dicoba langsung oleh pengguna.
- Pengujian build lokal **`.exe` Windows (`build_exe_windows.bat`)** untuk `studio_desktop.py` versi `v1.2.1` belum dijalankan di mesin Windows lokal (pada run `v1.2.1` ini baru diuji via `xvfb-run` Linux).
- File sisa eksperimen awal di VM remote di luar repo (`/home/antigravity/repostium_tools/`, `/home/antigravity/repostium_work/`, `/home/antigravity/repostium_karanglewas_kutasari_final.mp4`) sengaja tidak dipindahkan ke repo karena sudah digantikan struktur resmi `mfxnan/repostium` dan hasil videonya sudah tersimpan di Google Drive.

---

## 5. Setup & Cara Menjalankan

### Prasyarat Lokal
- **Git**, **Python 3.10+**, **FFmpeg & FFprobe** di `PATH`.
- **Android Build Lokal (opsional, CI sudah tersedia):** JDK 17, Android SDK 35.
- **iOS Build:** Hanya via macOS / GitHub Actions (`release-mobile.yml`).

### Instalasi & Jalankan di Lokal (Windows / Linux / macOS)
```bash
git clone https://github.com/mfxnan/repostium.git
cd repostium
python3 -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

- **Jalankan Desktop App (Tkinter NLE):**
  - Windows: klik dua kali `start_desktop.bat` (atau build `.exe` mandiri lewat `build_exe_windows.bat`).
  - Semua OS: `python studio_desktop.py`
- **Jalankan Web Studio (atau Termux Android):**
  - Linux/macOS/Termux (background + log): `./start_server.sh` (hentikan via `./stop_server.sh`).
  - Windows: klik dua kali `start_studio.bat` (hentikan via `stop_studio.bat`).
  - Foreground: `python studio_web.py` (akses `http://127.0.0.1:8765` atau IP WiFi LAN di port `8765`).
- **Jalankan CLI Produksi Berita:**
  - `python scripts/inspect_bahan.py bahan/ --out tmp/inspect`
  - `python scripts/make_video.py --config projects/<slug>/project.json --keep-tmp`
  - `python scripts/cleanup.py`

### Perintah Verifikasi Cepat (Audit Kode & UI)
```bash
python3 -m py_compile assets/render_judul.py scripts/make_video.py scripts/render_video.py studio_web.py studio_desktop.py
```
- **Build Mobile Release via GitHub Actions:**
  - Konfigurasi GitHub Secrets (`ANDROID_KEYSTORE_BASE64`, `REPOSTIUM_KEYSTORE_PASSWORD`, `REPOSTIUM_KEY_ALIAS`, `REPOSTIUM_KEY_PASSWORD`) sudah tersimpan di repo GitHub (jangan menaruh kredensial di repo).
  - Trigger rilis baru: `gh workflow run release-mobile.yml -f tag=v1.2.2`

---

## 6. Langkah Selanjutnya (Next Steps)

1. **Pull & Sinkronisasi di Antigravity Lokal ("This Computer"):**
   - Jalankan `git pull origin main` di folder repo lokal agar kode `v1.2.1`, `.agents/skills/viral-news-shorts/SKILL.md`, blueprint `projects/`, dan dokumen handoff ini sinkron.
2. **Install & Uji Coba UI `v1.2.1` di Perangkat Asli:**
   - Unduh **APK `v1.2.1`** dari GitHub Release `v1.2.1` atau Google Drive (`RepostiumStudio-GPU.apk`) — langsung *install* menimpa aplikasi lama (tidak perlu uninstall karena keystore sama) dan uji tap timeline `V1`/`T1`, preset posisi, Custom Banner Builder, serta 1x ekspor GPU.
   - Unduh **IPA `v1.2.1`** dan uji di iPhone.
   - Jalankan `start_desktop.bat` / `build_exe_windows.bat` di Windows untuk memverifikasi tampilan Tkinter `Repostium Studio` v1.2.1 dan build `.exe` lokal.
3. **Produksi Video Berikutnya Secara Lokal:**
   - Taruh video mentah ke `bahan/` (atau buka lewat UI Android/iOS/Desktop/Web), jalankan workflow `viral-news-shorts` / `AGENTS.md`, dan laporkan jika ada penyesuaian minor pada UI Pro NLE atau ukuran font/margin di layar HP tertentu.
