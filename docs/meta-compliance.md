# Panduan Kepatuhan Meta (Facebook/Instagram Reels) & YouTube Shorts

Dokumen ini menjadi acuan wajib agar setiap video Repostium Media aman dari pelanggaran kebijakan (*Violent/Graphic Content*, *Privacy/PII*, *Limited Originality of Content / LOC*, dan demonetisasi).

---

## 1. Sensor Visual (Gambar)
1. **Potong Total (Jangan Ditayangkan):**
   - Genangan darah, luka terbuka, objek merah mencolok yang menyerupai darah.
   - Close-up korban terkapar tak bergerak di aspal atau kondisi tubuh yang mengganggu kenyamanan penonton.
2. **Wajib Sensor Mosaic + Gaussian Blur Keyframed (`censors` di `project.json`):**
   - Sosok korban/pengendara dari jarak jauh atau saat proses evakuasi tandu menuju ambulans.
   - **Plat nomor kendaraan** (terutama kendaraan korban/warga — hindari pelanggaran privasi/PII).
   - **Wajah warga / anak di bawah umur** pada jarak dekat yang tidak relevan sebagai narasumber resmi.
3. **Prioritaskan Cuplikan Aman & Empatik:**
   - Situasi jalan raya, arus lalu lintas, warga yang membantu mengatur jalan, dan mobil ambulans/petugas medis yang bertugas.

---

## 2. Sensor Verbal & Teks (Anti-Flag ASR & OCR)
Algoritma Meta memindai **audio (Speech-to-Text / ASR)** sekaligus **teks di layar (OCR & caption)**. Oleh karena itu, jauh lebih aman mengganti kata pemicu sejak dari naskah voiceover, banner judul, subtitle, hingga caption.

| Kata Berisiko (Hindari) | Padanan Jurnalistik Aman Meta (Gunakan) |
| --- | --- |
| `tabrak lari` | `diduga terserempet dan langsung meninggalkan lokasi tanpa berhenti` |
| `kecelakaan maut / mengerikan` | `insiden lalu lintas` / `peristiwa di jalan raya` |
| `korban terkapar / sekarat` | `pengendara sepeda motor` / `warga yang terdampak` |
| `darah / berdarah / luka parah` | *(jangan sebut detail grafis; fokus ke proses evakuasi medis)* |
| `tewas / mati / meninggal` | `dinyatakan tidak tertolong` / *(hanya sebut jika ada konfirmasi resmi)* |
| `kabur / pelaku` | `disebut meninggalkan lokasi` / `pengemudi kendaraan tersebut` |
| Audio mentah berteriak/kasar | **Ganti total** dengan narasi bariton original + BGM piano original |

### Prinsip Jurnalistik & Anti-Fitnah
- Gunakan bahasa praduga tak bersalah (*"menurut informasi warga"*, *"diduga"*, *"disebut"*).
- Jangan mengarang kronologi, identitas, atau kondisi akhir yang tidak ada di keterangan/bahan asli.

---

## 3. Nilai Orisinalitas (Anti-LOC / Unoriginal Content)
Agar tidak dianggap reupload mentah oleh Meta:
- Selalu buat **narasi kronologi baru + refleksi editorial + pertanyaan diskusi**.
- Gunakan **BGM piano original** hasil sintesis lokal (`scripts/generate_bgm.py`), bukan musik berhak cipta.
- Terapkan editing aktif: pemotongan tematik multi-klip, slow Ken Burns (`1.00 → 1.05`), color grading + vignette, crossfade `0.30s`, banner judul 5 detik, footer resmi, dan subtitle sorot kuning.

---

## 4. Safe-Zone Layout (1080 × 1920)
- **Atas (`0–140 px`):** Area UI status bar Reels/Shorts (jangan taruh teks penting di sini).
- **Pemberitahuan sensor halus:** `y = 152 px` (tipis, tanpa kotak).
- **Subtitle sorot kuning:** `y = 1420–1525 px` (`MarginV = 395`, muncul setelah detik ke-5).
- **Banner judul (0–5 detik):** `y = 1312–1752 px`.
- **Footer Ringkas Kuning:** `y = 1768–1872 px`.
