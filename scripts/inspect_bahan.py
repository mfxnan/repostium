#!/usr/bin/env python3
"""Inspect raw videos/audio in a directory and generate timestamped gridded contact sheets.

Works with OpenCV if installed, or natively via FFmpeg + Pillow on Termux/Android.
Grid lines mark 25%, 50%, 75% on X and Y axes to make normalized censor box coordinates
[x1, y1, x2, y2] easy to read for project.json.

Usage:
  python3 scripts/inspect_bahan.py bahan/ --out tmp/inspect
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from media_backend import probe_video_meta, save_contact_sheet

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
AUDIO_EXTS = {
    ".m4a", ".mp3", ".wav", ".ogg", ".oga", ".aac", ".opus", ".flac",
    ".wma", ".mka", ".amr", ".3gp", ".3gpp", ".aiff", ".aif", ".aifc",
    ".alac", ".mp2", ".mp1", ".ac3", ".eac3", ".dts", ".caf", ".wv",
    ".ape", ".tta", ".spx", ".au", ".snd", ".mid", ".midi", ".ra", ".rm",
    ".weba",
}


def ffprobe_info(path: Path) -> dict:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]).decode("utf-8")
    return json.loads(out)


def make_contact_sheet(video_path: Path, out_jpg: Path, max_frames: int = 36):
    _, _, dur = probe_video_meta(video_path)
    if dur <= 0:
        print(f"  [WARN] Cannot read duration for: {video_path}")
        return
    step = 1.0 if dur <= 20 else (2.0 if dur <= 70 else max(2.0, dur / max_frames))
    times = list(np.arange(0.0, max(0.1, dur - 0.1), step)[:max_frames])
    cols = min(6, max(1, len(times)))
    save_contact_sheet(video_path, out_jpg, times, tile_size=(240, 426), cols=cols, draw_grid=True)
    print(f"  -> Contact sheet: {out_jpg} ({len(times)} frames, step={step:.1f}s)")


def main():
    ap = argparse.ArgumentParser(description="Inspect raw media folder and build contact sheets.")
    ap.add_argument("bahan_dir", nargs="?", default="bahan", help="Folder containing raw video/audio files (default: bahan)")
    ap.add_argument("--out", default="tmp/inspect", help="Output folder for temporary contact sheets (default: tmp/inspect)")
    args = ap.parse_args()

    bahan = Path(args.bahan_dir)
    out_dir = Path(args.out)
    files = sorted(p for p in bahan.iterdir() if p.is_file() and not p.name.startswith("."))

    print(f"Scanning {bahan} ({len(files)} files)...")
    for p in files:
        ext = p.suffix.lower()
        if ext not in VIDEO_EXTS and ext not in AUDIO_EXTS:
            continue
        info = ffprobe_info(p)
        dur = float(info.get("format", {}).get("duration", 0))
        size_mb = p.stat().st_size / (1024 * 1024)
        vstreams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
        if vstreams:
            w, h, _ = probe_video_meta(p)
            print(f"[VIDEO] {p.name} | {w}x{h} | {dur:.2f}s | {size_mb:.2f} MB")
            make_contact_sheet(p, out_dir / f"sheet_{p.stem}.jpg")
        else:
            print(f"[AUDIO] {p.name} | {dur:.2f}s | {size_mb:.2f} MB")


if __name__ == "__main__":
    main()
