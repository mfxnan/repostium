#!/usr/bin/env python3
"""One-command Repostium Media video production orchestrator.

Folder concept:
  - bahan/  : Raw videos/audio/photos (auto-deleted after final video succeeds!)
  - tmp/    : Temporary/intermediate files (frames, voice, BGM, subtitles, base video, QC sheet; auto-deleted after finish!)
  - hasil/  : Final video (.mp4) and upload metadata (.md) ONLY.

Usage:
  python3 scripts/make_video.py --config projects/<slug>/project.json
  python3 scripts/make_video.py --config projects/<slug>/project.json --keep-tmp   # keep tmp/ & bahan/ temporarily for manual QC, then run: python3 scripts/cleanup.py
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "assets"))

import render_judul
from generate_voice import generate_voice
from generate_bgm import synthesize_bgm, mix_voice_and_bgm
from build_subtitles import build_subtitles
from render_video import render_project_video
from cleanup import cleanup_workspace


def write_metadata(cfg: dict, out_md: Path, video_path: Path, duration: float):
    meta = cfg.get("metadata", {})
    md = f"""# Paket Upload — Repostium Media (@repostium.id)

## Spesifikasi Video
- **File Video:** `{video_path.name}`
- **Format:** 1080×1920 (9:16 Vertikal), 30 fps, H.264 + AAC 48kHz stereo
- **Durasi:** `{duration:.2f} detik`

---

## Judul YouTube Shorts (≤ 70 karakter)
```text
{meta.get("youtube_title", cfg.get("title_banner", ""))}
```

## Caption Facebook Reels / Instagram Reels (Meta-Safe)
```text
{meta.get("facebook_caption", "")}

{meta.get("hashtags", "#Repostium #RepostiumMedia")}
```

## Pinned Comment
```text
{meta.get("pinned_comment", "")}
```
"""
    out_md.write_text(md, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Build Repostium Media vertical video into hasil/ and auto-clean bahan/ & tmp/.")
    ap.add_argument("--config", required=True, help="Path to project.json")
    ap.add_argument("--hasil-dir", default="", help="Override hasil directory (default: hasil/)")
    ap.add_argument("--keep-tmp", action="store_true", help="Tahan pembersihan tmp/ dan bahan/ sementara (untuk QC visual dulu sebelum jalankan scripts/cleanup.py)")
    args = ap.parse_args()

    cfg_path = Path(args.config).resolve()
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    slug = cfg.get("slug", cfg_path.parent.name)

    tmp_dir = REPO_ROOT / "tmp" / slug
    hasil_dir = Path(args.hasil_dir) if args.hasil_dir else (REPO_ROOT / "hasil")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    hasil_dir.mkdir(parents=True, exist_ok=True)

    print(f"=== Repostium Media Pipeline: {slug} ===", flush=True)

    # 1. Render Official Title Banner -> tmp/<slug>/
    title_png = tmp_dir / "title_banner.png"
    print("[1/5] Rendering official Repostium Title Banner...", flush=True)
    info = render_judul.render(
        text=cfg["title_banner"],
        label=cfg.get("label", "PERISTIWA"),
        out_path=title_png,
        footer="ringkas",
    )
    print(f"  -> {title_png} {info}", flush=True)

    # 2. Generate Baritone Voiceover + Word Timings -> tmp/<slug>/
    print("[2/5] Generating baritone voiceover + word timings...", flush=True)
    vcfg = cfg.get("voice", {})
    vres = generate_voice(
        text=cfg["narration"],
        out_dir=tmp_dir,
        voice=vcfg.get("name", "id-ID-ArdiNeural"),
        rate=vcfg.get("rate", "-5%"),
        pitch=vcfg.get("pitch", "-6Hz"),
        lead_delay_ms=int(vcfg.get("lead_delay_ms", 350)),
        tail_pad_s=float(vcfg.get("tail_pad_s", 1.2)),
    )
    print(f"  -> Voice duration: {vres['duration']:.2f}s ({vres['word_count']} words)", flush=True)
    if vres["duration"] > 59.5:
        print(f"  [WARN] Duration {vres['duration']:.2f}s exceeds 60s! Consider trimming narration.", flush=True)

    # 3. Synthesize Original Piano BGM & Sidechain Mix -> tmp/<slug>/
    print("[3/5] Synthesizing original minor-key piano BGM & mixing audio...", flush=True)
    bgm_wav = tmp_dir / "bgm.wav"
    final_audio = tmp_dir / "final_audio.m4a"
    synthesize_bgm(bgm_wav, vres["duration"] + 0.5)
    audio_dur = mix_voice_and_bgm(
        Path(vres["voice_eq"]), bgm_wav, final_audio,
        bgm_volume=float(cfg.get("bgm_volume", 0.22)),
    )
    print(f"  -> Final audio: {final_audio} ({audio_dur:.2f}s)", flush=True)

    # 4. Build Overlap-Free Yellow-Highlighted ASS Subtitles -> tmp/<slug>/
    print("[4/5] Building yellow-highlighted ASS subtitles...", flush=True)
    subs_ass = tmp_dir / "subtitles.ass"
    banner_dur = float(cfg.get("banner_duration", 5.10))
    n_chunks = build_subtitles(
        timings_path=Path(vres["word_timings"]),
        out_ass=subs_ass,
        audio_offset=vres["lead_delay_s"],
        start_after=banner_dur + 0.10,
        total_duration=audio_dur,
        censor_notice=cfg.get("censor_notice", "Sebagian visual & identitas disensor demi privasi dan kenyamanan"),
    )
    print(f"  -> {subs_ass} ({n_chunks} chunks)", flush=True)

    # 5. Render Censored Video -> hasil/ & QC sheet -> tmp/<slug>/
    print("[5/5] Rendering censored 1080x1920 video into hasil/...", flush=True)
    footer_png = REPO_ROOT / "assets" / cfg.get("footer_asset", "repostium_footer_ringkas_kuning.png")
    final_mp4, qc_jpg = render_project_video(
        clips=cfg["clips"],
        base_dir=REPO_ROOT,
        title_png=title_png,
        footer_png=footer_png,
        subs_ass=subs_ass,
        audio_m4a=final_audio,
        tmp_dir=tmp_dir,
        hasil_dir=hasil_dir,
        out_name=f"repostium_{slug}_final.mp4",
        banner_duration=banner_dur,
        target_duration=audio_dur,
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

    meta_md = hasil_dir / f"repostium_{slug}_metadata.md"
    write_metadata(cfg, meta_md, final_mp4, audio_dur)

    if args.keep_tmp:
        print(
            f"\nDone (mode --keep-tmp aktif untuk QC)!\n"
            f"- Video final : {final_mp4}\n"
            f"- Metadata    : {meta_md}\n"
            f"- QC preview  : {qc_jpg}\n"
            f"-> Setelah QC lulus, jalankan: python3 scripts/cleanup.py"
        )
    else:
        stats = cleanup_workspace(clean_bahan=True, clean_tmp=True)
        print(
            f"\nDone & Auto-Cleanup selesai ({stats})!\n"
            f"- Video final : {final_mp4}\n"
            f"- Metadata    : {meta_md}\n"
            f"- bahan/ & tmp/ sudah dibersihkan otomatis."
        )


if __name__ == "__main__":
    main()
