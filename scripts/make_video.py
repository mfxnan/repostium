#!/usr/bin/env python3
"""One-command Repostium Media video production orchestrator (No Voiceover / Original Audio).

Format Resmi Repostium:
  - TANPA voiceover — audio asli video bawaan tetap utuh (disambung halus dengan acrossfade + loudnorm).
  - Kotak kuning ornamen STATIS di atas footer kuning:
      * Tab gelap (posisi HEADLINE) menampilkan SUMBER video/informasi (misal: SUMBER: WARGA).
      * Kartu 1 = Judul Berita; Kartu 2..N = Teks Keterangan kronologi & CTA yang berganti-ganti halus.
  - Sensor visual keyframed (blur/mosaic) + diksi aman Meta.
  - bahan/ & tmp/ otomatis dibersihkan setelah video final selesai ke hasil/.

Usage:
  python3 scripts/make_video.py --config projects/<slug>/project.json
  python3 scripts/make_video.py --config projects/<slug>/project.json --keep-tmp
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "assets"))

import render_judul
from render_video import render_project_video
from cleanup import cleanup_workspace


def _parse_bgm(cfg: dict) -> tuple[str, float, str]:
    bgm_cfg = cfg.get("bgm", {})
    if isinstance(bgm_cfg, str):
        return bgm_cfg.strip() or "none", float(cfg.get("bgm_volume", 0.22)), ""
    return (
        str(bgm_cfg.get("mood", cfg.get("bgm_mood", "none"))).strip() or "none",
        float(bgm_cfg.get("volume", cfg.get("bgm_volume", 0.22))),
        str(bgm_cfg.get("src", "")).strip(),
    )


def _compact_social_post(caption: str, hashtags: str, limit: int = 500) -> str:
    cap = (caption or "").strip()
    tags = (hashtags or "#Repostium #RepostiumMedia").strip()
    combined = f"{cap}\n\n{tags}".strip() if cap else tags
    if len(combined) <= limit:
        return combined
    # Reserve space for hashtags (+2 newlines) and trim caption cleanly at word boundary
    tag_block = f"\n\n{tags}" if tags else ""
    budget = max(80, limit - len(tag_block))
    if len(cap) > budget:
        trimmed = cap[:budget - 1].rsplit(" ", 1)[0].rstrip(" ,;:")
        cap = (trimmed or cap[:budget - 1]) + "…"
    out = f"{cap}{tag_block}".strip()
    return out[:limit]


def write_metadata(cfg: dict, out_md: Path, video_path: Path, duration: float):
    meta = cfg.get("metadata", {})
    source = cfg.get("source", "SC/warga")
    bgm_mood, bgm_vol, bgm_src = _parse_bgm(cfg)
    bgm_label = "Tanpa Backsound (Audio Asli Murni)" if (bgm_mood == "none" and not bgm_src) else f"{bgm_src or bgm_mood} ({int(round(bgm_vol * 100))}%)"
    first_card = cfg["cards"][0]["text"] if cfg.get("cards") else ""
    social_post = _compact_social_post(
        meta.get("facebook_caption", ""),
        meta.get("hashtags", "#Repostium #RepostiumMedia"),
        limit=500,
    )
    md = f"""# Paket Upload — Repostium Media (@repostium.id)

## Spesifikasi Video
- **File Video:** `{video_path.name}`
- **Format:** 1080×1920 (9:16 Vertikal), 30 fps, H.264 + Audio Asli Video Bawaan (AAC 48kHz stereo)
- **Durasi:** `{duration:.2f} detik`
- **Label Sumber di Textbox:** `{source}`
- **Backsound Identitas:** `{bgm_label}`
- **Jumlah Kartu Keterangan:** `{len(cfg.get("cards", []))} kartu` (tanpa voiceover)

---

## Judul YouTube Shorts (≤ 70 karakter)
```text
{meta.get("youtube_title", first_card[:70])}
```

## Caption IG / FB Reels / Threads ({len(social_post)} / 500 karakter — Meta-Safe)
```text
{social_post}
```

## Pinned Comment
```text
{meta.get("pinned_comment", "")}
```
"""
    out_md.write_text(md, encoding="utf-8")


def run_project_pipeline(cfg: dict, slug: str = "", base_dir: Path | None = None, hasil_dir: Path | None = None, keep_tmp: bool = False) -> dict:
    root = Path(base_dir) if base_dir else REPO_ROOT
    slug = (slug or cfg.get("slug") or "berita_repostium").strip()
    source_label = cfg.get("source", cfg.get("label", "sc/")).strip()
    cards = cfg.get("cards", [])
    if not cards:
        raise ValueError("project.json harus memiliki daftar 'cards' (minimal 1 kartu judul/keterangan).")

    bgm_mood, bgm_vol, bgm_src = _parse_bgm(cfg)
    tmp_dir = root / "tmp" / slug
    hasil_out = Path(hasil_dir) if hasil_dir else (root / "hasil")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    hasil_out.mkdir(parents=True, exist_ok=True)

    print(f"=== Repostium Media Pipeline (Original Audio + Unified Textbox/Footer): {slug} ===", flush=True)
    print(f"    Label Sumber: {source_label} | Kartu Teks: {len(cards)} | Backsound: {bgm_src or bgm_mood}", flush=True)

    # 1. Fill source & centered text directly onto unified template PNG or custom banner
    banner_cfg = cfg.get("banner") or {}
    banner_mode = str(banner_cfg.get("mode", "official"))
    print(f"[1/2] Rendering card overlays (banner mode: {banner_mode})...", flush=True)
    tpl_path = root / "assets" / cfg.get("textbox_template", "repostium_textbox.png")
    if not tpl_path.exists():
        tpl_path = REPO_ROOT / "assets" / cfg.get("textbox_template", "repostium_textbox.png")
    blank_tpl_path = tmp_dir / "banner_blank.png"
    card_pngs = []
    for i, card in enumerate(cards, 1):
        out_png = tmp_dir / f"card_{i:02d}.png"
        info = render_judul.render(
            text=card["text"],
            label=source_label,
            out_path=out_png,
            template_path=tpl_path,
            banner_cfg=banner_cfg,
            base_dir=root,
            out_blank_path=blank_tpl_path if i == 1 else None,
        )
        dur = float(card.get("dur", 5.0))
        print(f"  -> Card {i:02d} ({dur:.1f}s): {info}", flush=True)
        card_pngs.append((out_png, dur))

    # 2. Single-pass render: original clip audio + optional BGM + censored clips + unified static textbox/footer + QC
    print("[2/2] Rendering censored 1080x1920 video into hasil/...", flush=True)
    final_mp4, qc_jpg = render_project_video(
        clips=cfg["clips"],
        card_pngs=card_pngs,
        base_dir=root,
        censor_notice=cfg.get("censor_notice", ""),
        tmp_dir=tmp_dir,
        hasil_dir=hasil_out,
        out_name=f"repostium_{slug}_final.mp4",
        template_png=blank_tpl_path if blank_tpl_path.exists() else tpl_path,
        bgm_mood=bgm_mood,
        bgm_volume=bgm_vol,
        bgm_src=bgm_src,
        box_x=float(cfg.get("box_x", 0.0)),
        box_y=float(cfg.get("box_y", 0.864583)),
        box_scale=float(cfg.get("box_scale", 1.0)),
        cap_duration=bool(cfg.get("cap_duration", True)),
    )

    # Verify with ffprobe
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration,size",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate",
        "-of", "default=noprint_wrappers=1", str(final_mp4),
    ]).decode()
    print("\n=== FFPROBE QC ===\n" + probe.strip(), flush=True)

    if not final_mp4.exists() or final_mp4.stat().st_size == 0:
        raise RuntimeError("Final MP4 missing or empty; skipping cleanup.")

    final_dur = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(final_mp4),
    ]).decode().strip())

    meta_md = hasil_out / f"repostium_{slug}_metadata.md"
    write_metadata(cfg, meta_md, final_mp4, final_dur)

    if keep_tmp:
        print(
            f"\nDone (mode --keep-tmp aktif untuk QC)!\n"
            f"- Video final : {final_mp4}\n"
            f"- Metadata    : {meta_md}\n"
            f"- QC preview  : {qc_jpg}\n"
            f"-> Setelah QC lulus, jalankan: python3 scripts/cleanup.py",
            flush=True,
        )
    else:
        stats = cleanup_workspace(clean_bahan=True, clean_tmp=True)
        print(
            f"\nDone & Auto-Cleanup selesai ({stats})!\n"
            f"- Video final : {final_mp4}\n"
            f"- Metadata    : {meta_md}\n"
            f"- bahan/ & tmp/ sudah dibersihkan otomatis.",
            flush=True,
        )

    return {
        "final_mp4": final_mp4,
        "meta_md": meta_md,
        "qc_jpg": qc_jpg,
        "duration": final_dur,
    }


def main():
    ap = argparse.ArgumentParser(description="Build no-voiceover Repostium video into hasil/ and auto-clean bahan/ & tmp/.")
    ap.add_argument("--config", required=True, help="Path to project.json")
    ap.add_argument("--hasil-dir", default="", help="Override hasil directory (default: hasil/)")
    ap.add_argument("--keep-tmp", action="store_true", help="Tahan pembersihan tmp/ dan bahan/ sementara untuk QC visual dulu")
    args = ap.parse_args()

    cfg_path = Path(args.config).resolve()
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    slug = cfg.get("slug", cfg_path.parent.name)
    hasil_dir = Path(args.hasil_dir) if args.hasil_dir else (REPO_ROOT / "hasil")
    try:
        run_project_pipeline(cfg, slug=slug, base_dir=REPO_ROOT, hasil_dir=hasil_dir, keep_tmp=args.keep_tmp)
    except ValueError as exc:
        raise SystemExit(f"Error: {exc}")


if __name__ == "__main__":
    main()
