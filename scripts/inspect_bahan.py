#!/usr/bin/env python3
"""Inspect raw videos/audio in a directory and generate timestamped gridded contact sheets.

Grid lines mark 25%, 50%, 75% on X and Y axes to make normalized censor box coordinates
[x1, y1, x2, y2] easy to read for project.json.

Usage:
  python3 scripts/inspect_bahan.py bahan/ --out output/inspect
"""
import argparse
import json
import subprocess
from pathlib import Path
import cv2
import numpy as np

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
AUDIO_EXTS = {".m4a", ".mp3", ".wav", ".ogg", ".aac", ".opus"}


def ffprobe_info(path: Path) -> dict:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]).decode("utf-8")
    return json.loads(out)


def make_contact_sheet(video_path: Path, out_jpg: Path, max_frames: int = 36):
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"  [WARN] Cannot open video: {video_path}")
        return
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    dur = total / max(1e-6, fps)

    step = 1.0 if dur <= 20 else (2.0 if dur <= 70 else max(2.0, dur / max_frames))
    times = np.arange(0.0, max(0.1, dur - 0.1), step)[:max_frames]

    tw, th = 240, 426
    tiles = []
    for t in times:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
        ok, fr = cap.read()
        if not ok:
            continue
        im = cv2.resize(fr, (tw, th))
        for g in (0.25, 0.50, 0.75):
            cv2.line(im, (int(tw * g), 0), (int(tw * g), th), (90, 90, 90), 1)
            cv2.line(im, (0, int(th * g)), (tw, int(th * g)), (90, 90, 90), 1)
        cv2.rectangle(im, (0, 0), (110, 28), (0, 0, 0), -1)
        cv2.putText(im, f"{t:04.1f}s", (6, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 255), 2)
        tiles.append(im)
    cap.release()
    if not tiles:
        return

    cols = min(6, max(1, len(tiles)))
    rows = (len(tiles) + cols - 1) // cols
    blank = np.zeros((th, tw, 3), dtype=np.uint8)
    while len(tiles) < rows * cols:
        tiles.append(blank)
    grid = np.vstack([np.hstack(tiles[r * cols:(r + 1) * cols]) for r in range(rows)])
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_jpg), grid, [cv2.IMWRITE_JPEG_QUALITY, 86])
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
            vs = vstreams[0]
            print(f"[VIDEO] {p.name} | {vs.get('width')}x{vs.get('height')} | {dur:.2f}s | {size_mb:.2f} MB")
            make_contact_sheet(p, out_dir / f"sheet_{p.stem}.jpg")
        else:
            print(f"[AUDIO] {p.name} | {dur:.2f}s | {size_mb:.2f} MB")


if __name__ == "__main__":
    main()
