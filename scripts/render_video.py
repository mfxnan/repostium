#!/usr/bin/env python3
"""Render Repostium Media 1080x1920 30fps video from a JSON clip plan with keyframed censoring,
smooth crossfades, official Title Banner (0-5s), Footer Ringkas Kuning, ASS subtitles, and QC sheet.
"""
import argparse
import json
import subprocess
from pathlib import Path
import cv2
import numpy as np

W, H, FPS = 1080, 1920, 30
XFADE = 0.30

_yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
_top_v = np.clip(_yy / 0.16, 0.0, 1.0) * 0.32 + 0.68
_bot_v = np.clip((1.0 - _yy) / 0.28, 0.0, 1.0) * 0.38 + 0.62
VIGNETTE = np.minimum(_top_v, _bot_v)[:, :, None]


def escape_ffmpeg_filter_path(p: Path) -> str:
    """Escape path safely for FFmpeg ass= filter across Linux/macOS/Windows."""
    s = str(p.resolve()).replace("\\", "/")
    s = s.replace(":", r"\:").replace("'", r"\'")
    return s


def fill_resize(frame: np.ndarray, zoom: float = 1.0) -> np.ndarray:
    fh, fw = frame.shape[:2]
    target_ar = W / H
    src_ar = fw / fh
    if src_ar > target_ar:
        crop_h = fh / zoom
        crop_w = crop_h * target_ar
    else:
        crop_w = fw / zoom
        crop_h = crop_w / target_ar
    x0 = max(0, int(round((fw - crop_w) / 2)))
    y0 = max(0, int(round((fh - crop_h) / 2)))
    x1 = min(fw, int(round(x0 + crop_w)))
    y1 = min(fh, int(round(y0 + crop_h)))
    return cv2.resize(frame[y0:y1, x0:x1], (W, H), interpolation=cv2.INTER_LINEAR)


def color_grade(frame: np.ndarray) -> np.ndarray:
    f = frame.astype(np.float32)
    f = np.clip((f - 128.0) * 1.07 + 131.0, 0, 255)
    f *= VIGNETTE
    return f.astype(np.uint8)


def interp_box(keyframes, u: float):
    if len(keyframes) == 1:
        return keyframes[0][1]
    if u <= keyframes[0][0]:
        return keyframes[0][1]
    if u >= keyframes[-1][0]:
        return keyframes[-1][1]
    for i in range(len(keyframes) - 1):
        t0, b0 = keyframes[i]
        t1, b1 = keyframes[i + 1]
        if t0 <= u <= t1:
            a = (u - t0) / max(1e-6, (t1 - t0))
            return tuple(b0[k] * (1.0 - a) + b1[k] * a for k in range(4))
    return keyframes[-1][1]


def apply_censor(frame: np.ndarray, box, strong: bool = True, mosaic_block: int = 24) -> np.ndarray:
    """Fast 1/4-scale mosaic + feathered Gaussian blur censoring inside normalized [x1, y1, x2, y2]."""
    x1 = max(0, int(box[0] * W))
    y1 = max(0, int(box[1] * H))
    x2 = min(W, int(box[2] * W))
    y2 = min(H, int(box[3] * H))
    if x2 - x1 < 8 or y2 - y1 < 8:
        return frame

    pad = 40
    px1, py1 = max(0, x1 - pad), max(0, y1 - pad)
    px2, py2 = min(W, x2 + pad), min(H, y2 + pad)
    roi = frame[py1:py2, px1:px2]
    rh, rw = roi.shape[:2]

    sw = max(2, rw // mosaic_block)
    sh = max(2, rh // mosaic_block)
    small = cv2.resize(roi, (sw, sh), interpolation=cv2.INTER_AREA)

    qw, qh = max(4, rw // 4), max(4, rh // 4)
    cens_q = cv2.resize(small, (qw, qh), interpolation=cv2.INTER_NEAREST)
    sigma_q = 7.0 if strong else 4.5
    cens_q = cv2.GaussianBlur(cens_q, (0, 0), sigmaX=sigma_q, sigmaY=sigma_q)
    cens = cv2.resize(cens_q, (rw, rh), interpolation=cv2.INTER_LINEAR)

    mask_q = np.zeros((qh, qw), dtype=np.float32)
    mx1 = int((x1 - px1) * qw / rw)
    mx2 = int((x2 - px1) * qw / rw)
    my1 = int((y1 - py1) * qh / rh)
    my2 = int((y2 - py1) * qh / rh)
    mask_q[my1:my2, mx1:mx2] = 1.0
    mask_q = cv2.GaussianBlur(mask_q, (0, 0), sigmaX=6.0, sigmaY=6.0)
    mask_q = np.clip(mask_q * 1.35, 0.0, 1.0)
    mask = cv2.resize(mask_q, (rw, rh), interpolation=cv2.INTER_LINEAR)[:, :, None]

    blended = roi.astype(np.float32) * (1.0 - mask) + cens.astype(np.float32) * mask
    frame[py1:py2, px1:px2] = blended.astype(np.uint8)
    return frame


def render_clip(src_path: Path, t_start: float, t_end: float, out_dur: float,
                censors=None, zoom_range=(1.00, 1.045)):
    """Yield processed 1080x1920 BGR frames one-by-one (supports both video and still images)."""
    n_out = int(round(out_dur * FPS))
    if src_path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
        img = cv2.imread(str(src_path))
        if img is None:
            raise RuntimeError(f"Cannot read image: {src_path}")
        src_frames = [img]
    else:
        cap = cv2.VideoCapture(str(src_path))
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video: {src_path}")
        src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_src = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        f_start = max(0, int(t_start * src_fps))
        f_end = min(total_src - 1, int(np.ceil(t_end * src_fps)) + 2)
        cap.set(cv2.CAP_PROP_POS_FRAMES, f_start)
        src_frames = []
        for _ in range(f_start, f_end + 1):
            ok, fr = cap.read()
            if not ok:
                break
            src_frames.append(fr)
        cap.release()
        if not src_frames:
            raise RuntimeError(f"No frames read from {src_path} [{t_start}..{t_end}]")

    for i in range(n_out):
        u = i / max(1, n_out - 1)
        idx = min(len(src_frames) - 1, int(round(u * (len(src_frames) - 1))))
        zoom = zoom_range[0] + (zoom_range[1] - zoom_range[0]) * u
        fr = fill_resize(src_frames[idx], zoom=zoom)
        if censors:
            for c in censors:
                u_min, u_max = c.get("active", [0.0, 1.0])
                if u_min <= u <= u_max:
                    raw_boxes = c["boxes"]
                    kfs = [(float(k[0]), tuple(k[1])) for k in raw_boxes]
                    box = interp_box(kfs, u)
                    fr = apply_censor(
                        fr, box,
                        strong=c.get("strong", True),
                        mosaic_block=c.get("block", 24),
                    )
        fr = color_grade(fr)
        yield i, n_out, fr


def build_qc_sheet(video_path: Path, out_jpg: Path):
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    dur = total / fps
    # Always inspect t=1.5s (Banner+Footer check) plus 11 evenly spaced frames across the rest
    times = [min(1.5, dur * 0.05)] + list(np.linspace(min(6.0, dur * 0.15), max(6.5, dur - 1.5), 11))
    tw, th = 270, 480
    tiles = []
    for t in times:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
        ok, fr = cap.read()
        if not ok:
            continue
        im = cv2.resize(fr, (tw, th))
        cv2.rectangle(im, (0, 0), (105, 30), (0, 0, 0), -1)
        cv2.putText(im, f"{t:04.1f}s", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        tiles.append(im)
    cap.release()
    cols = 4
    rows = (len(tiles) + cols - 1) // cols
    blank = np.zeros((th, tw, 3), dtype=np.uint8)
    while len(tiles) < rows * cols:
        tiles.append(blank)
    grid = np.vstack([np.hstack(tiles[r * cols:(r + 1) * cols]) for r in range(rows)])
    cv2.imwrite(str(out_jpg), grid, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"Wrote QC sheet: {out_jpg}", flush=True)


def render_project_video(
    clips: list,
    base_dir: Path,
    title_png: Path,
    footer_png: Path,
    subs_ass: Path,
    audio_m4a: Path,
    tmp_dir: Path,
    hasil_dir: Path,
    out_name: str,
    banner_duration: float = 5.10,
    target_duration: float = None,
) -> tuple[Path, Path]:
    tmp_dir = Path(tmp_dir)
    hasil_dir = Path(hasil_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    hasil_dir.mkdir(parents=True, exist_ok=True)
    base_mp4 = tmp_dir / "video_base.mp4"
    qc_jpg = tmp_dir / "qc_contact_sheet.jpg"
    final_mp4 = hasil_dir / out_name

    # Auto-fit clip durations cleanly to target audio duration if provided
    plan = [dict(c) for c in clips]
    xfade_total = XFADE * max(0, len(plan) - 1)
    raw_total = sum(float(c["dur"]) for c in plan) - xfade_total
    if target_duration and abs(raw_total - target_duration) > 0.25:
        scale = (target_duration + xfade_total) / max(1.0, sum(float(c["dur"]) for c in plan))
        for c in plan:
            c["dur"] = max(1.0, round(float(c["dur"]) * scale, 2))

    xfade_frames = int(round(XFADE * FPS))
    cmd_base = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "bgr24", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17",
        "-pix_fmt", "yuv420p",
        str(base_mp4),
    ]
    proc = subprocess.Popen(cmd_base, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    prev_tail = None
    total_written = 0
    fi = int(0.25 * FPS)
    fo = int(0.60 * FPS)

    for idx, item in enumerate(plan):
        src = Path(item["src"])
        if not src.is_absolute():
            src = (base_dir / src).resolve()
        print(f"  [{idx+1}/{len(plan)}] {item.get('name', src.name)} ({item['dur']:.2f}s)...", flush=True)
        next_tail = []
        is_first = (idx == 0)
        is_last = (idx == len(plan) - 1)

        for i, n_out, fr in render_clip(
            src,
            float(item.get("t0", 0.0)),
            float(item.get("t1", 3.0)),
            float(item["dur"]),
            censors=item.get("censors", []),
            zoom_range=tuple(item.get("zoom", [1.00, 1.045])),
        ):
            if is_first and i < fi:
                fr = (fr.astype(np.float32) * (i / max(1, fi))).astype(np.uint8)
            if is_last and i >= n_out - fo:
                k = i - (n_out - fo)
                fr = (fr.astype(np.float32) * max(0.0, 1.0 - (k + 1) / fo)).astype(np.uint8)

            if prev_tail is not None and i < xfade_frames:
                alpha = (i + 1) / (xfade_frames + 1)
                blended = cv2.addWeighted(prev_tail[i], 1.0 - alpha, fr, alpha, 0.0)
                proc.stdin.write(blended.tobytes())
                total_written += 1
            elif not is_last and i >= n_out - xfade_frames:
                next_tail.append(fr)
            else:
                proc.stdin.write(fr.tobytes())
                total_written += 1

        prev_tail = next_tail if not is_last else None

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("Base video encoding failed.")

    base_dur = total_written / FPS
    fade_out_start = max(0.0, base_dur - 0.60)
    ttl_fade_st = max(0.5, banner_duration - 0.35)
    ass_escaped = escape_ffmpeg_filter_path(subs_ass)

    filter_complex = (
        f"[1:v]format=rgba,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={fade_out_start:.2f}:d=0.60:alpha=1[ftr];"
        f"[2:v]format=rgba,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={ttl_fade_st:.2f}:d=0.35:alpha=1[ttl];"
        f"[0:v][ftr]overlay=0:0:shortest=1[v1];"
        f"[v1][ttl]overlay=0:0:enable='between(t,0,{banner_duration + 0.05:.2f})'[v2];"
        f"[v2]ass='{ass_escaped}'[vout]"
    )

    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(base_mp4),
        "-loop", "1", "-t", f"{base_dur:.2f}", "-i", str(footer_png),
        "-loop", "1", "-t", f"{banner_duration + 0.15:.2f}", "-i", str(title_png),
        "-i", str(audio_m4a),
        "-filter_complex", filter_complex,
        "-map", "[vout]", "-map", "3:a",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
        "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart",
        "-shortest",
        str(final_mp4),
    ], check=True)

    build_qc_sheet(final_mp4, qc_jpg)
    print(f"SUCCESS: {final_mp4}", flush=True)
    return final_mp4, qc_jpg


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Render Repostium video from clips JSON.")
    ap.add_argument("--config", required=True)
    ap.add_argument("--title-png", required=True)
    ap.add_argument("--footer-png", required=True)
    ap.add_argument("--subs-ass", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--tmp-dir", default="tmp")
    ap.add_argument("--hasil-dir", default="hasil")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    audio_dur = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", args.audio,
    ]).decode().strip())

    render_project_video(
        clips=cfg["clips"],
        base_dir=Path.cwd(),
        title_png=Path(args.title_png),
        footer_png=Path(args.footer_png),
        subs_ass=Path(args.subs_ass),
        audio_m4a=Path(args.audio),
        tmp_dir=Path(args.tmp_dir),
        hasil_dir=Path(args.hasil_dir),
        out_name=f"repostium_{cfg.get('slug', 'video')}_final.mp4",
        banner_duration=float(cfg.get("banner_duration", 5.10)),
        target_duration=audio_dur,
    )
