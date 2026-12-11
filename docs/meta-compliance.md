# Panduan Kepatuhan Meta (Facebook/Instagram Reels) & YouTube Shorts

Dokumen ini menjadi acuan wajib agar setiap video Repostium Media aman dari pelanggaran kebijakan (*Violent/Graphic Content*, *Privacy/PII*, *Limited Originality of Content / LOC*, dan demonetisasi).

---

## 1. Sensor Visual & Kebersihan Frame (Gambar)
1. **Potong Total (Jangan Ditayangkan):**
   - Genangan darah, luka terbuka, objek merah mencolok yang menyerupai darah.
   - Close-up korban terkapar tak bergerak di aspal atau kondisi tubuh yang mengganggu kenyamanan penonton.
2. **Wajib Sensor Mosaic + Gaussian Blur Keyframed (`censors` di `project.json`):**
   - **Watermark / logo / teks bawaan pihak ketiga** (TikTok, IG Reels, logo TV/portal lain) — Meta tegas menganggap sisa watermark aplikasi lain sebagai pelanggaran *Unoriginal Content*.
   - Sosok korban/pengendara dari jarak jauh atau saat proses evakuasi tandu menuju ambulans.
   - **Plat nomor kendaraan** (terutama kendaraan korban/warga — hindari pelanggaran privasi/PII).
   - **Wajah warga / anak di bawah umur** pada jarak dekat yang tidak relevan sebagai narasumber resmi.
3. **Prioritaskan Cuplikan Aman & Empatik:**
   - Situasi lokasi, arus lalu lintas, warga yang membantu, atau petugas yang sedang menangani di lapangan.

---

## 2. Sensor Verbal & Teks (Anti-Flag ASR & OCR)
Algoritma Meta memindai **audio asli video (Speech-to-Text / ASR)** sekaligus **teks di kartu kuning & caption (OCR)**. Oleh karena itu:
- Ganti kata pemicu moderasi sejak dari draf **kartu teks kuning (`00–05 DETIK` dst.)**, judul, dan caption.
- Jika audio asli di salah satu klip mengandung teriakan kasar/umpatan, aktifkan `mute_audio: true` khusus pada klip tersebut.

| Kata Berisiko (Hindari) | Padanan Jurnalistik Aman Meta (Gunakan) |
| --- | --- |
| `tabrak lari` | `diduga terserempet dan langsung meninggalkan lokasi tanpa berhenti` |
| `kecelakaan maut / mengerikan` | `insiden lalu lintas` / `peristiwa di jalan raya` |
| `korban terkapar / sekarat` | `pengendara sepeda motor` / `warga yang terdampak` |
| `darah / berdarah / luka parah` | *(jangan sebut detail grafis; fokus ke proses evakuasi medis)* |
| `tewas / mati / meninggal` | `dinyatakan tidak tertolong` / *(hanya sebut jika ada konfirmasi resmi)* |
| `kabur / pelaku` | `disebut meninggalkan lokasi` / `pengemudi kendaraan tersebut` |
| `bunuh / bacok / aniaya` | `dugaan tindak kekerasan` / `perselisihan yang ditangani petugas` |

### Prinsip Jurnalistik & Anti-Fitnah
- Gunakan asas praduga tak bersalah (*"menurut informasi warga"*, *"diduga"*, *"disebut"*).
- **Jangan mengarang fakta spesifik kejadian** (waktu, identitas, jumlah korban, status hukum) di luar keterangan/bahan asli.
- Informasi tambahan berupa **konteks umum, edukasi keselamatan, atau aturan publik yang akurat** justru dianjurkan untuk memberi nilai tambah bagi penonton.

---

## 3. Pedoman Konten Asli Meta (*Meaningful Enhancements* / Anti-LOC)
Mengacu pada **Pedoman Konten Asli Meta** (Facebook & Instagram), video berita tidak boleh sekadar reupload atau teks yang merangkum apa yang sudah terlihat di layar. Tanpa mengubah desain template `assets/repostium_textbox.png`, terapkan aturan isi naskah & penyuntingan berikut:

1. **Ubah Isi Kartu Teks dari "Deskripsi Visual" ke "Konteks Baru + Edukasi + Analisis":**
   - **Hindari (berisiko LOC):** Teks yang hanya menceritakan ulang hal yang sudah jelas tampak di video (*"warga menonton di lokasi"*, *"pengendara memperlambat kendaraan"*, *"orang-orang merekam"*).
   - **Wajib Terapkan (Meaningful Enhancement):**
     - `00–05 DETIK` (**Judul / Hook**): Inti berita yang kuat & jelas.
     - `05–15 DETIK` (**Fakta Inti & Lokasi — MAKS 2 kartu**): Padatkan kronologi inti saja tanpa bertele-tele.
     - `15–35 DETIK` (**Konteks Baru / Penyebab / Fakta Pendukung**): Jelaskan hal yang *tidak tampak di layar* (latar belakang, penyebab umum, dampak bagi warga, atau aturan terkait).
     - `35–50 DETIK` (**Edukasi / Tips Aman / Sudut Pandang**): Langkah praktis yang bermanfaat bagi penonton (misal prosedur keselamatan, nomor darurat `112`/`113`, atau pelajaran penting dari peristiwa).
     - `50–60 DETIK` (**Refleksi / CTA Diskusi**): Pertanyaan terbuka yang mendorong komentar sehat & organik.
2. **Sunting Multi-Klip (Jangan 1 Klip Utuh Mentah):**
   - Potong video panjang menjadi beberapa segmen/highlight yang dikurasi (`⚡ Highlight ~60s` atau manual multi-cut) dengan transisi crossfade halus `0.30s` dan durasi maksimal `< 60 detik`.
3. **Nol Watermark Pihak Ketiga + Kredit Sumber Rapi:**
   - Bersihkan 100% logo/teks TikTok/IG/TV dengan sensor blur.
   - Cantumkan sumber resmi di tab gelap kiri atas format **`SC/<akun>`** (contoh: `SC/srirahmaw`, `SC/kosmetikfanny88`, `SC/warga`).
4. **Catatan Penting Hak Cipta (Kekayaan Intelektual):**
   - Pedoman *Original Content* terpisah dari kebijakan **Hak Cipta**. Untuk video warga (UGC), meminta izin singkat via DM/pesan tertulis tetap paling aman. Hindari memakai cuplikan stasiun TV/portal berita besar tanpa izin karena tetap berisiko terkena klaim hak cipta meskipun teks sudah edukatif.

---

## 4. Safe-Zone Layout (1080 × 1920 — Template Gabungan Resmi)
- **Atas (`0–140 px`):** Area UI status bar Reels/Shorts (jangan taruh teks penting di sini).
- **Pemberitahuan sensor halus:** `y = 148 px` (tipis, tanpa kotak — hanya muncul jika ada area blur).
- **Template Gabungan (`assets/repostium_textbox.png`):** `y = 1435–1873 px` (menyatu dengan kotak kuning, tab gelap `SC/<akun>` di `x=118..237, y=1459..1495`, area teks ALL-CAPS rata tengah di `x=88..992, y=1516..1744`, dan footer `@repostium.id` di `y=1782..1858`).

