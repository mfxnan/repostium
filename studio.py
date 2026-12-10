#!/usr/bin/env python3
"""Repostium Media — Interactive Terminal Studio.

Panduan interaktif langkah demi langkah untuk membuat video berita 9:16 aman Meta
dari bahan mentah di folder bahan/, simpan hasil ke hasil/, QC di tmp/, lalu bersihkan otomatis.

Jalankan:
  python3 studio.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from inspect_bahan import VIDEO_EXTS, AUDIO_EXTS, ffprobe_info, make_contact_sheet
from meta_checker import check_meta_safety, auto_soften_text, estimate_duration_s
from cleanup import cleanup_workspace

CENSOR_PRESETS = {
    "1": ("Plat nomor tengah (close-up)", [0.08, 0.30, 0.96, 0.58], True, 30),
    "2": ("Sosok/tandu tengah lebar", [0.02, 0.36, 0.96, 0.72], True, 32),
    "3": ("Area kanan-tengah (pinggir jalan)", [0.50, 0.40, 1.00, 0.64], True, 28),
    "4": ("Area kiri-bawah", [0.00, 0.58, 0.54, 1.00], True, 30),
    "5": ("Wajah/bystander kanan atas", [0.58, 0.18, 1.00, 0.52], False, 20),
    "6": ("Plat/motor kiri-bawah", [0.10, 0.50, 0.68, 0.84], True, 24),
}


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    val = input(f"{prompt}{suffix}: ").strip()
    return val if val else default


def ask_yes_no(prompt: str, default: bool = True) -> bool:
    hint = "Y/n" if default else "y/N"
    val = input(f"{prompt} ({hint}): ").strip().lower()
    if not val:
        return default
    return val in ("y", "ya", "yes")


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:36] or "berita_repostium"


def scan_bahan():
    bahan_dir = REPO_ROOT / "bahan"
    inspect_dir = REPO_ROOT / "tmp" / "inspect"
    files = sorted(p for p in bahan_dir.iterdir() if p.is_file() and not p.name.startswith("."))
    videos, audios = [], []
    print("\n=== [1/5] SCAN FOLDER bahan/ ===")
    if not files:
        print("Folder bahan/ masih kosong! Taruh video/foto/audio mentah ke bahan/ lalu jalankan ulang.")
        return [], []
    for p in files:
        ext = p.suffix.lower()
        if ext in VIDEO_EXTS:
            info = ffprobe_info(p)
            dur = float(info.get("format", {}).get("duration", 0))
            vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
            w = vs[0].get("width", 0) if vs else 0
            h = vs[0].get("height", 0) if vs else 0
            print(f"  [VIDEO {len(videos)+1}] {p.name} ({w}x{h}, {dur:.1f}s)")
            make_contact_sheet(p, inspect_dir / f"sheet_{p.stem}.jpg")
            videos.append({"path": f"bahan/{p.name}", "name": p.name, "dur": dur})
        elif ext in AUDIO_EXTS:
            info = ffprobe_info(p)
            dur = float(info.get("format", {}).get("duration", 0))
            print(f"  [AUDIO] {p.name} ({dur:.1f}s)")
            audios.append({"path": f"bahan/{p.name}", "name": p.name, "dur": dur})
        elif ext in {".jpg", ".jpeg", ".png", ".webp"}:
            print(f"  [FOTO  {len(videos)+1}] {p.name}")
            videos.append({"path": f"bahan/{p.name}", "name": p.name, "dur": 5.0})
    print(f"Contact sheet ber-grid tersimpan sementara di: {inspect_dir}")
    return videos, audios


def check_and_confirm_text(field_name: str, text: str) -> str:
    while True:
        issues = check_meta_safety(text)
        if not issues:
            print(f"  ✓ {field_name} lolos cek kata aman Meta.")
            return text
        print(f"\n  ⚠ Terdeteksi kata sensitif Meta di {field_name}:")
        for it in issues:
            print(f"    - '{it['found']}' -> saran aman: {it['suggestion']}")
        choice = ask("  Pilih: [1] Perhalus otomatis, [2] Edit manual, [3] Tetap lanjut", "1")
        if choice == "1":
            text = auto_soften_text(text)
            print(f"  Hasil perhalus:\n  {text}\n")
        elif choice == "2":
            text = ask(f"  Masukkan {field_name} baru", text)
        else:
            return text


def build_clips_interactive(videos: list[dict], target_dur: float) -> list[dict]:
    print("\n=== [3/5] SUSUN KLIP & SENSOR VISUAL ===")
    print("Mode penyusunan klip:")
    print("  1. Otomatis rata dari semua file di bahan/ (cepat, tetap bisa tambah sensor)")
    print("  2. Manual per klip (pilih file, t0..t1, durasi, dan kotak sensor per klip)")
    mode = ask("Pilih mode klip", "1")

    clips = []
    if mode == "1":
        per = max(2.5, round((target_dur + 0.3 * max(0, len(videos) - 1)) / max(1, len(videos)), 2))
        for idx, v in enumerate(videos):
            t1 = min(v["dur"], max(2.0, min(8.0, v["dur"])))
            c = {
                "name": f"{idx+1:02d}_{Path(v['name']).stem[:18]}",
                "src": v["path"],
                "t0": 0.0,
                "t1": round(t1, 2),
                "dur": per,
                "zoom": [1.0, 1.045],
                "censors": [],
            }
            if ask_yes_no(f"  Tambah sensor blur/mosaic pada klip '{v['name']}'?", default=False):
                c["censors"] = ask_censors()
            clips.append(c)
        return clips

    idx = 1
    while True:
        print("\nDaftar media di bahan/:")
        for i, v in enumerate(videos, 1):
            print(f"  {i}. {v['name']} ({v['dur']:.1f}s)")
        pick = ask(f"Pilih nomor media untuk Klip #{idx} (kosongkan untuk selesai)", "1" if idx == 1 else "")
        if not pick:
            if not clips:
                print("  Minimal harus ada 1 klip.")
                continue
            break
        v = videos[int(pick) - 1]
        t0 = float(ask("  Mulai detik (t0)", "0.0"))
        t1 = float(ask(f"  Sampai detik (t1, maks {v['dur']:.1f})", f"{min(v['dur'], t0 + 4.0):.1f}"))
        dur = float(ask("  Durasi tampil di video akhir (detik)", "5.0"))
        censors = ask_censors() if ask_yes_no("  Tambah sensor visual di klip ini?", default=False) else []
        clips.append({
            "name": f"{idx:02d}_{Path(v['name']).stem[:18]}",
            "src": v["path"],
            "t0": t0,
            "t1": t1,
            "dur": dur,
            "zoom": [1.0, 1.045],
            "censors": censors,
        })
        idx += 1
    return clips


def ask_censors() -> list[dict]:
    censors = []
    while True:
        print("  Preset area sensor (koordinat normalisasi 0.0 - 1.0):")
        for k, (desc, box, _, _) in CENSOR_PRESETS.items():
            print(f"    {k}. {desc} -> {box}")
        print("    c. Input koordinat custom [x1,y1,x2,y2]")
        p = ask("  Pilih preset sensor (kosongkan untuk selesai)", "")
        if not p:
            break
        if p in CENSOR_PRESETS:
            _, box, strong, block = CENSOR_PRESETS[p]
            censors.append({"boxes": [[0.0, box], [1.0, box]], "strong": strong, "block": block})
        elif p.lower() == "c":
            raw = ask("  Masukkan x1,y1,x2,y2 (contoh: 0.1,0.3,0.9,0.6)", "0.1,0.3,0.9,0.6")
            box = [float(x.strip()) for x in raw.split(",")]
            censors.append({"boxes": [[0.0, box], [1.0, box]], "strong": True, "block": 26})
    return censors


def main():
    print("==========================================================")
    print("   REPOSTIUM MEDIA (@repostium.id) — INTERACTIVE STUDIO   ")
    print("==========================================================")
    print("Tip: Untuk editor visual (gambar kotak sensor pakai mouse),")
    print("     jalankan: python3 studio_web.py\n")

    videos, _ = scan_bahan()
    if not videos:
        return

    print("\n=== [2/5] JUDUL BANNER & NARASI BERITA ===")
    label = ask("Label tab gelap banner (daerah/kategori, 1-2 kata)", "PERISTIWA").upper()
    title = ask("Judul di banner kuning (8-14 kata, ALL-CAPS)")
    title = check_and_confirm_text("Judul Banner", title).upper()
    slug = ask("Slug/nama project", slugify(title))

    print("\nTulis narasi (target 100-120 kata agar durasi ~45-56 detik, maks < 60 detik).")
    print("Mode narasi: [1] Ketik/tempel 1 paragraf langsung, [2] Panduan 4 bagian (Hook/Lokasi/Kronologi/CTA)")
    nmode = ask("Pilih mode narasi", "2")
    if nmode == "1":
        narration = ask("Tempel naskah narasi lengkap")
    else:
        hook = ask("1) Hook pembuka (0-5s, tanpa 'halo guys')")
        lokasi = ask("2) Lokasi & konteks fakta (di mana & kapan)")
        kronologi = ask("3) Kronologi kejadian & penanganan (pakai 'diduga' / 'menurut informasi warga')")
        cta = ask(
            "4) Refleksi & pertanyaan penutup (CTA komentar)",
            "Insiden ini jadi pengingat penting soal kepedulian dan tanggung jawab bersama. Menurut kamu bagaimana? Tulis pendapatmu di kolom komentar.",
        )
        narration = " ".join(part.strip() for part in (hook, lokasi, kronologi, cta) if part.strip())

    narration = check_and_confirm_text("Narasi Voiceover", narration)
    wc, est_s = estimate_duration_s(narration)
    print(f"  -> Jumlah kata: {wc} kata | Perkiraan durasi: ~{est_s:.1f} detik")
    if est_s > 58.0:
        print("  ⚠ Perkiraan durasi mendekati/melebihi 60 detik! Disarankan perpendek narasi.")
        if ask_yes_no("  Ingin edit narasi sekarang?", default=True):
            narration = check_and_confirm_text("Narasi Voiceover", ask("  Narasi revisi", narration))
            wc, est_s = estimate_duration_s(narration)

    clips = build_clips_interactive(videos, est_s)

    print("\n=== [4/5] METADATA UPLOAD (YOUTUBE SHORTS & REELS) ===")
    yt_title = ask("Judul YouTube Shorts (maks 70 karakter)", title.title()[:70])
    hashtags = ask("Hashtag", "#Repostium #RepostiumMedia #BeritaTerkini #KabarDaerah")
    pinned = ask("Pinned comment pemicu diskusi", "Menurut kamu gimana soal kejadian ini? Tulis pendapatmu di kolom komentar!")
    has_censor = any(c.get("censors") for c in clips)
    notice = "Sebagian visual & identitas disensor demi privasi dan kenyamanan" if has_censor else ""

    cfg = {
        "slug": slug,
        "label": label,
        "title_banner": title,
        "banner_duration": 5.1,
        "footer_asset": "repostium_footer_ringkas_kuning.png",
        "censor_notice": notice,
        "bgm_volume": 0.22,
        "voice": {"name": "id-ID-ArdiNeural", "rate": "-5%", "pitch": "-6Hz", "lead_delay_ms": 350, "tail_pad_s": 1.2},
        "narration": narration,
        "clips": clips,
        "metadata": {
            "youtube_title": yt_title,
            "facebook_caption": narration,
            "hashtags": hashtags,
            "pinned_comment": pinned,
        },
    }

    proj_dir = REPO_ROOT / "projects" / slug
    proj_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = proj_dir / "project.json"
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  -> Blueprint tersimpan: {cfg_path}")

    print("\n=== [5/5] RENDER VIDEO KE hasil/ & QC ===")
    subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "make_video.py"), "--config", str(cfg_path), "--keep-tmp"], check=True)

    print(f"\nSilakan cek pratinjau QC di: tmp/{slug}/qc_contact_sheet.jpg")
    print(f"Video final tersedia di   : hasil/repostium_{slug}_final.mp4")
    if ask_yes_no("\nApakah hasil sudah lulus QC dan siap bersihkan folder bahan/ & tmp/ sekarang?", default=True):
        stats = cleanup_workspace(clean_bahan=True, clean_tmp=True)
        print(f"✓ Selesai! bahan/ & tmp/ dibersihkan ({stats}). Hasil akhir siap di folder hasil/.")
    else:
        print(f"Oke, tmp/ & bahan/ dipertahankan dulu. Edit {cfg_path} lalu render ulang, atau jalankan: python3 scripts/cleanup.py")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nDibatalkan.")
