#!/usr/bin/env python3
"""Repostium Media — Interactive Terminal Studio (No Voiceover / Original Audio).

Panduan interaktif untuk membuat video berita vertikal 9:16 aman Meta:
  - Audio asli video bawaan dipertahankan utuh (tanpa voiceover).
  - Kotak kuning ornamen STATIS di atas footer kuning:
      * Tab gelap (posisi HEADLINE) menampilkan SUMBER (misal: SUMBER: WARGA).
      * Kartu 1 = Judul Berita; Kartu 2..N = Teks Keterangan berganti-ganti.
  - bahan/ & tmp/ otomatis dibersihkan setelah lulus QC.

Jalankan:
  python studio.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from inspect_bahan import VIDEO_EXTS, AUDIO_EXTS, ffprobe_info, make_contact_sheet
from media_backend import probe_video_meta
from meta_checker import check_meta_safety, auto_soften_text
from parse_script import parse_timestamped_script
from cleanup import cleanup_workspace

CENSOR_PRESETS = {
    "1": ("Plat nomor tengah (close-up)", [0.08, 0.30, 0.96, 0.58], True, 30),
    "2": ("Sosok/tandu tengah lebar", [0.02, 0.36, 0.96, 0.72], True, 32),
    "3": ("Area kanan-tengah (pinggir jalan)", [0.50, 0.40, 1.00, 0.64], True, 28),
    "4": ("Area kiri-bawah", [0.00, 0.58, 0.54, 1.00], True, 30),
    "5": ("Wajah/bystander kanan atas", [0.58, 0.18, 1.00, 0.52], False, 20),
    "6": ("Plat/motor kiri-bawah", [0.10, 0.50, 0.68, 0.84], True, 24),
    "7": ("Teks/watermark bawaan di bagian atas video", [0.05, 0.02, 0.95, 0.24], True, 24),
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
    videos = []
    print("\n=== [1/5] SCAN FOLDER bahan/ ===")
    if not files:
        print("Folder bahan/ masih kosong! Taruh video/foto mentah ke bahan/ lalu jalankan ulang.")
        return []
    for p in files:
        ext = p.suffix.lower()
        if ext in VIDEO_EXTS:
            w, h, dur = probe_video_meta(p)
            print(f"  [VIDEO {len(videos)+1}] {p.name} ({w}x{h}, {dur:.1f}s)")
            make_contact_sheet(p, inspect_dir / f"sheet_{p.stem}.jpg")
            videos.append({"path": f"bahan/{p.name}", "name": p.name, "dur": dur})
        elif ext in {".jpg", ".jpeg", ".png", ".webp"}:
            print(f"  [FOTO  {len(videos)+1}] {p.name}")
            videos.append({"path": f"bahan/{p.name}", "name": p.name, "dur": 5.0})
        elif ext in AUDIO_EXTS:
            info = ffprobe_info(p)
            dur = float(info.get("format", {}).get("duration", 0))
            print(f"  [AUDIO referensi] {p.name} ({dur:.1f}s)")
    print(f"Contact sheet ber-grid tersimpan sementara di: {inspect_dir}")
    return videos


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
            print(f"  Hasil perhalus: {text}")
        elif choice == "2":
            text = ask(f"  Masukkan {field_name} baru", text)
        else:
            return text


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


def build_clips_interactive(videos: list[dict], target_dur: float = 59.5) -> list[dict]:
    target_dur = min(59.5, max(5.0, float(target_dur)))
    print(f"\n=== [3/5] SUSUN KLIP VIDEO (TARGET {target_dur:.1f}s, AUDIO ASLI UTUH 1.0x) & SENSOR ===")
    print("Mode penyusunan klip:")
    print(f"  1. Otomatis cerdas — isi penuh ~{target_dur:.1f}s (untuk video panjang > 75s diambil 6 highlight tersebar)")
    print(f"  2. 1 Klip Utuh dari detik 00 s/d {target_dur:.1f}s (cocok untuk 1 video langsung)")
    print("  3. Manual per klip (pilih file, t0..t1, sensor blur, & opsi mute bila perlu)")
    mode = ask("Pilih mode klip", "1")

    clips = []
    if mode in ("1", "2"):
        global_censors = []
        if ask_yes_no("  Ada area yang perlu disensor di semua klip (misal teks bawaan di atas/plat nomor)?", default=False):
            global_censors = ask_censors()

        if len(videos) == 1:
            v = videos[0]
            if mode == "1" and v["dur"] > target_dur + 15.0:
                # 6 evenly distributed highlight segments across the full long video totaling target_dur!
                n_seg = 6
                seg_dur = round((target_dur + 0.3 * (n_seg - 1)) / n_seg, 2)
                max_start = max(0.0, v["dur"] - seg_dur)
                for i in range(n_seg):
                    t0 = round((max_start * i) / max(1, n_seg - 1), 2)
                    t1 = round(min(v["dur"], t0 + seg_dur), 2)
                    clips.append({
                        "name": f"{i+1:02d}_hl_{int(t0)}s",
                        "src": v["path"], "t0": t0, "t1": t1, "dur": round(t1 - t0, 2),
                        "zoom": [1.0, 1.03], "censors": list(global_censors),
                    })
            else:
                span = round(min(v["dur"], target_dur), 2)
                clips.append({
                    "name": f"01_{Path(v['name']).stem[:18]}",
                    "src": v["path"], "t0": 0.0, "t1": span, "dur": span,
                    "zoom": [1.0, 1.03], "censors": list(global_censors),
                })
        else:
            # Distribute target_dur proportionally across all available videos in bahan/
            total_avail = sum(v["dur"] for v in videos)
            need_sum = target_dur + 0.3 * max(0, len(videos) - 1)
            for idx, v in enumerate(videos):
                share = v["dur"] if total_avail <= need_sum else min(v["dur"], max(2.5, need_sum * (v["dur"] / total_avail)))
                span = round(share, 2)
                c_list = list(global_censors)
                if not global_censors and ask_yes_no(f"  Tambah sensor blur/mosaic khusus pada '{v['name']}'?", default=False):
                    c_list = ask_censors()
                clips.append({
                    "name": f"{idx+1:02d}_{Path(v['name']).stem[:18]}",
                    "src": v["path"], "t0": 0.0, "t1": span, "dur": span,
                    "zoom": [1.0, 1.03], "censors": c_list,
                })
        tot = sum(c["dur"] for c in clips) - 0.3 * max(0, len(clips) - 1)
        print(f"  -> Tersusun {len(clips)} klip, total durasi: {tot:.1f} detik.")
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
        t1 = float(ask(f"  Sampai detik (t1, maks {v['dur']:.1f})", f"{min(v['dur'], t0 + 10.0):.1f}"))
        dur = round(max(1.0, t1 - t0), 2)
        censors = ask_censors() if ask_yes_no("  Tambah sensor visual di klip ini?", default=False) else []
        mute = ask_yes_no("  Bisukan audio khusus klip ini? (default: tidak, audio asli tetap utuh)", default=False)
        clips.append({
            "name": f"{idx:02d}_{Path(v['name']).stem[:18]}",
            "src": v["path"],
            "t0": t0,
            "t1": t1,
            "dur": dur,
            "zoom": [1.0, 1.03],
            "mute_audio": mute,
            "censors": censors,
        })
        idx += 1
    return clips


def main():
    print("=================================================================")
    print("  REPOSTIUM MEDIA (@repostium.id) — STUDIO (AUDIO ASLI + TEKS)   ")
    print("=================================================================")
    print("Tip: Untuk editor visual (gambar kotak sensor pakai mouse/jari),")
    print("     jalankan: python studio_web.py\n")

    videos = scan_bahan()
    if not videos:
        return

    print("\n=== [2/5] SUMBER & KARTU TEKS KETERANGAN (PENGGANTI VOICEOVER) ===")
    print("Cara input keterangan:")
    print("  1. Tempel langsung / baca file .txt format timestamp (00–05 DETIK Judul, 05–10 DETIK Keterangan, ...)")
    print("  2. Input manual satu per satu per kartu")
    imode = ask("Pilih cara input", "1")

    cards = []
    if imode == "1":
        path_or_empty = ask("Path file .txt (kosongkan untuk tempel teks langsung di terminal)", "")
        if path_or_empty:
            raw_script = Path(path_or_empty).read_text(encoding="utf-8")
        else:
            print("Tempel seluruh teks format 00–05 DETIK di bawah ini, lalu ketik 'END' di baris baru untuk selesai:")
            buf = []
            while True:
                ln = input()
                if ln.strip().upper() == "END":
                    break
                buf.append(ln)
            raw_script = "\n".join(buf)
        parsed = parse_timestamped_script(raw_script)
        print(f"  -> Saran deteksi sumber dari teks: {parsed['source']}")
        source = ask("Label sumber di tab gelap kotak kuning (kosong/default: sc/)", "sc/").strip() or "sc/"
        title = parsed["title"]
        slug = ask("Slug/nama project", parsed["slug"])
        print(f"  -> Terdeteksi {len(parsed['cards'])} kartu (Kartu #1 = 5 detik judul, Kartu #2..N = keterangan).")
        for i, c in enumerate(parsed["cards"], 1):
            clean_txt = check_and_confirm_text(f"Kartu #{i}", c["text"]).upper()
            cards.append({"text": clean_txt, "dur": c["dur"]})
    else:
        source = ask("Label sumber di tab gelap kotak kuning (default: sc/, contoh: sc/srirahmaw)", "sc/").strip() or "sc/"
        title = ask("Kartu #1 — JUDUL UTAMA (0-5 detik, ALL-CAPS)")
        title = check_and_confirm_text("Kartu #1 (Judul)", title).upper()
        cards.append({"text": title, "dur": float(ask("  Durasi tampil Kartu #1 (detik)", "5.0"))})
        slug = ask("Slug/nama project", slugify(title))

        print("\nTambahkan Kartu #2..N (teks keterangan kronologi & CTA yang berganti di kotak kuning statis).")
        print("Kosongkan teks jika sudah selesai menambah kartu.\n")
        idx = 2
        while True:
            txt = ask(f"Kartu #{idx} — Teks keterangan (kosongkan untuk selesai)", "")
            if not txt:
                break
            txt = check_and_confirm_text(f"Kartu #{idx}", txt).upper()
            dur = float(ask(f"  Durasi tampil Kartu #{idx} (detik)", "5.0"))
            cards.append({"text": txt, "dur": dur})
            idx += 1

    total_raw_vis = sum(v["dur"] for v in videos)
    default_target = 59.5 if total_raw_vis >= 59.5 else min(59.5, max(10.0, total_raw_vis))
    script_target = float(ask("Target durasi video akhir (detik, maks 59.5)", f"{default_target:.1f}"))
    clips = build_clips_interactive(videos, target_dur=script_target)

    print("\n=== [4/5] BACKSOUND IDENTITAS & METADATA UPLOAD (YOUTUBE SHORTS & REELS) ===")
    print("Pilih suasana backsound identitas Repostium (halus di bawah audio asli, 100% bebas hak cipta):")
    print("  0. Tanpa backsound (audio asli murni)")
    print("  1. Berita   (tegas & informatif)")
    print("  2. Kriminal (tegang & investigasi)")
    print("  3. Sedih    (haru & empatik)")
    print("  4. Bahagia  (positif & hangat)")
    print("  5. Lucu     (ceria & unik)")
    print("  6. Audio Custom (file audio mp3/wav/m4a/ogg/flac/aac/opus/dll)")
    mood_map = {"0": "none", "1": "berita", "2": "kriminal", "3": "sedih", "4": "bahagia", "5": "lucu", "6": "custom"}
    m_choice = ask("Pilih nomor suasana backsound", "0")
    bgm_mood = mood_map.get(m_choice.strip(), m_choice.strip().lower() if m_choice.strip().lower() in mood_map.values() else "none")
    bgm_src = ""
    if bgm_mood == "custom":
        bgm_src = ask("Path file audio custom (misal bahan/music.mp3 atau path lengkap)")
    bgm_vol = 0.22 if (bgm_mood == "none" or (bgm_mood == "custom" and not bgm_src)) else float(ask("Volume backsound (0.10 - 0.45, saran 0.22)", "0.22"))

    yt_title = ask("Judul YouTube Shorts (maks 70 karakter)", title.title()[:70])
    hashtags = ask("Hashtag", "#Repostium #RepostiumMedia #BeritaTerkini #KabarDaerah")
    cap_budget = max(120, 495 - len(hashtags) - 2)
    caption_default = "\n\n".join(c["text"].capitalize() for c in cards)
    if len(caption_default) > cap_budget:
        caption_default = caption_default[:cap_budget - 1].rsplit(" ", 1)[0] + "…"
    pinned = ask("Pinned comment pemicu diskusi", "Menurut kamu gimana soal kejadian ini? Tulis pendapatmu di kolom komentar!")
    has_censor = any(c.get("censors") for c in clips)
    notice = "Sebagian visual & identitas disensor demi privasi dan kenyamanan" if has_censor else ""

    cfg = {
        "slug": slug,
        "source": source,
        "textbox_template": "repostium_textbox.png",
        "bgm": {"mood": bgm_mood, "volume": bgm_vol, "src": bgm_src},
        "censor_notice": notice,
        "cards": cards,
        "clips": clips,
        "metadata": {
            "youtube_title": yt_title,
            "facebook_caption": caption_default,
            "hashtags": hashtags,
            "pinned_comment": pinned,
        },
    }

    proj_dir = REPO_ROOT / "projects" / slug
    proj_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = proj_dir / "project.json"
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  -> Blueprint tersimpan: {cfg_path}")

    print("\n=== [5/5] RENDER VIDEO KE hasil/ (AUDIO ASLI UTUH) & QC ===")
    subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "make_video.py"), "--config", str(cfg_path), "--keep-tmp"], check=True)

    print(f"\nSilakan cek pratinjau QC di: tmp/{slug}/qc_contact_sheet.jpg")
    print(f"Video final tersedia di   : hasil/repostium_{slug}_final.mp4")
    if ask_yes_no("\nApakah hasil sudah lulus QC dan siap bersihkan folder bahan/ & tmp/ sekarang?", default=True):
        stats = cleanup_workspace(clean_bahan=True, clean_tmp=True)
        print(f"✓ Selesai! bahan/ & tmp/ dibersihkan ({stats}). Hasil akhir siap di folder hasil/.")
    else:
        print(f"Oke, tmp/ & bahan/ dipertahankan dulu. Edit {cfg_path} lalu render ulang, atau jalankan: python scripts/cleanup.py")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nDibatalkan.")
