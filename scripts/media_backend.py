#!/usr/bin/env python3
"""Cross-platform image/video frame backend for Repostium Media.

Uses OpenCV (cv2) when installed, and seamlessly falls back to FFmpeg + Pillow + NumPy
so Termux (Android ARM64) runs natively with ZERO quality loss and ZERO OpenCV compilation.
All arrays exchanged through this module are uint8 RGB (H, W, 3).
"""
import io
import json
import os
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    import cv2  # type: ignore
    HAS_CV2 = True
except ImportError:
    cv2 = None
    HAS_CV2 = False

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def is_termux() -> bool:
    return bool(os.environ.get("TERMUX_VERSION")) or Path("/data/data/com.termux").exists()


def probe_video_meta(path: Path) -> tuple[int, int, float]:
    """Return (width, height, duration_s) via ffprobe."""
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]).decode("utf-8")
    info = json.loads(out)
    dur = float(info.get("format", {}).get("duration", 0.0))
    for s in info.get("streams", []):
        if s.get("codec_type") == "video":
            w = int(s.get("width", 0))
            h = int(s.get("height", 0))
            # Respect rotation metadata (common on phone vertical videos)
            for sd in s.get("side_data_list", []):
                rot = abs(int(sd.get("rotation", 0)))
                if rot in (90, 270):
                    w, h = h, w
            return w, h, dur
    return 0, 0, dur


def extract_single_frame_pil(path: Path, t: float) -> Image.Image | None:
    """Fast single-frame extraction at timestamp t (seconds) as PIL RGB Image."""
    if path.suffix.lower() in IMAGE_EXTS:
        try:
            return Image.open(path).convert("RGB")
        except Exception:
            return None
    if HAS_CV2 and not os.environ.get("REPOSTIUM_FORCE_PIL"):
        cap = cv2.VideoCapture(str(path))
        if cap.isOpened():
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            idx = min(max(0, int(t * fps)), max(0, total - 1))
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, fr = cap.read()
            cap.release()
            if ok and fr is not None:
                return Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
    # Native FFmpeg single-frame seek (works everywhere, including Termux)
    try:
        raw = subprocess.check_output([
            "ffmpeg", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(path),
            "-frames:v", "1", "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "3", "-",
        ])
        return Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception:
        return None


def iter_clip_frames_rgb(path: Path, t_start: float, t_end: float, n_out: int, target_fps: int = 30):
    """Yield n_out RGB uint8 frames one-by-one from [t_start..t_end] with O(1) RAM.

    Essential for Termux Android where loading 55s of 1080x1920 frames into RAM (>10 GB)
    triggers Android OOM SIGKILL (-9).
    """
    n_out = max(1, int(n_out))
    if path.suffix.lower() in IMAGE_EXTS:
        im = Image.open(path).convert("RGB")
        fr = np.asarray(im, dtype=np.uint8)
        for _ in range(n_out):
            yield fr
        return

    span = max(0.15, float(t_end) - float(t_start))
    out_dur = max(0.1, n_out / float(target_fps))
    dec_fps = max(1.0, float(target_fps) * (span / out_dur))

    if HAS_CV2 and not os.environ.get("REPOSTIUM_FORCE_PIL"):
        cap = cv2.VideoCapture(str(path))
        if cap.isOpened():
            src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            f_start = max(0, int(t_start * src_fps))
            f_end = min(max(0, total - 1), int(np.ceil(t_end * src_fps)) + 2)
            cap.set(cv2.CAP_PROP_POS_FRAMES, f_start)
            cur_idx = f_start - 1
            last_fr = None
            try:
                for i in range(n_out):
                    u = i / max(1, n_out - 1)
                    want = min(f_end, f_start + int(round(u * max(0.0, (t_end - t_start) * src_fps))))
                    while cur_idx < want:
                        ok, fr = cap.read()
                        if not ok or fr is None:
                            break
                        cur_idx += 1
                        last_fr = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
                    if last_fr is None:
                        break
                    yield last_fr
            finally:
                cap.release()
            if last_fr is not None:
                return

    # Native FFmpeg streaming raw RGB pipe (O(1) RAM: 1 frame in memory at a time!)
    w, h, _ = probe_video_meta(path)
    if w <= 0 or h <= 0:
        raise RuntimeError(f"Cannot read dimensions of {path}")
    frame_bytes = w * h * 3
    cmd = [
        "ffmpeg", "-v", "error",
        "-ss", f"{max(0.0, t_start):.3f}", "-t", f"{span + 0.15:.3f}",
        "-i", str(path),
        "-vf", f"fps={dec_fps:.6f}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert proc.stdout is not None
    last_fr = None
    yielded = 0
    try:
        while yielded < n_out:
            buf = bytearray()
            while len(buf) < frame_bytes:
                chunk = proc.stdout.read(frame_bytes - len(buf))
                if not chunk:
                    break
                buf.extend(chunk)
            if len(buf) < frame_bytes:
                break
            last_fr = np.frombuffer(buf, dtype=np.uint8).reshape((h, w, 3)).copy()
            yield last_fr
            yielded += 1
    finally:
        try:
            proc.stdout.close()
        except Exception:
            pass
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2.0)
            except Exception:
                proc.kill()
                proc.wait()

    if last_fr is None:
        raise RuntimeError(f"No frames decoded from {path} [{t_start}..{t_end}]")
    while yielded < n_out:
        yield last_fr
        yielded += 1


def read_clip_frames_rgb(path: Path, t_start: float, t_end: float, target_fps: int = 30) -> list[np.ndarray]:
    """Compatibility wrapper returning a list of frames (prefer iter_clip_frames_rgb for low RAM)."""
    n_est = max(1, int(round(max(0.15, t_end - t_start) * target_fps)))
    return list(iter_clip_frames_rgb(path, t_start, t_end, n_out=n_est, target_fps=target_fps))


def fill_resize_rgb(frame: np.ndarray, out_w: int, out_h: int, zoom: float = 1.0) -> np.ndarray:
    """Aspect-fill crop + subtle center zoom to (out_w, out_h) RGB."""
    fh, fw = frame.shape[:2]
    target_ar = out_w / out_h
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
    cropped = frame[y0:y1, x0:x1]
    if HAS_CV2 and not os.environ.get("REPOSTIUM_FORCE_PIL"):
        return cv2.resize(cropped, (out_w, out_h), interpolation=cv2.INTER_LINEAR)
    im = Image.fromarray(cropped).resize((out_w, out_h), Image.Resampling.BILINEAR)
    return np.asarray(im, dtype=np.uint8).copy()


def transform_canvas_rgb(
    frame: np.ndarray,
    out_w: int,
    out_h: int,
    fit_mode: str = "fill",
    zoom: float = 1.0,
    pan_x: float = 0.0,
    pan_y: float = 0.0,
    bg_blur: float = 65.0,
) -> np.ndarray:
    """CapCut-style Fit/Fill + Zoom + Pan/Crop + Blurred Cover Background compositing."""
    mode = (fit_mode or "fill").strip().lower()
    zm = max(0.35, min(3.0, float(zoom)))
    px = max(-0.55, min(0.55, float(pan_x)))
    py = max(-0.55, min(0.55, float(pan_y)))
    blur_pct = max(0.0, min(100.0, float(bg_blur)))

    if mode == "fill" and zm >= 0.999 and abs(px) < 1e-4 and abs(py) < 1e-4:
        return fill_resize_rgb(frame, out_w, out_h, zoom=zm)

    fh, fw = frame.shape[:2]
    if fh <= 0 or fw <= 0:
        return np.zeros((out_h, out_w, 3), dtype=np.uint8)

    use_cv2 = HAS_CV2 and not os.environ.get("REPOSTIUM_FORCE_PIL")

    # 1. Build background (fast 1/8-scale blurred cover or solid black)
    if blur_pct <= 0.5:
        canvas = np.zeros((out_h, out_w, 3), dtype=np.uint8)
    else:
        bw_s = max(64, out_w // 8)
        bh_s = max(64, out_h // 8)
        bg_small = fill_resize_rgb(frame, bw_s, bh_s, zoom=1.0)
        sigma = max(1.5, (blur_pct / 100.0) * 14.0)
        if use_cv2:
            bg_small = cv2.GaussianBlur(bg_small, (0, 0), sigmaX=sigma, sigmaY=sigma)
            bg_small = np.clip(bg_small.astype(np.float32) * 0.85, 0, 255).astype(np.uint8)
            canvas = cv2.resize(bg_small, (out_w, out_h), interpolation=cv2.INTER_LINEAR)
        else:
            bg_im = Image.fromarray(bg_small).filter(ImageFilter.GaussianBlur(radius=sigma))
            arr = np.clip(np.asarray(bg_im, dtype=np.float32) * 0.85, 0, 255).astype(np.uint8)
            canvas = np.asarray(
                Image.fromarray(arr).resize((out_w, out_h), Image.Resampling.BILINEAR),
                dtype=np.uint8,
            ).copy()

    # 2. Compute foreground box on (out_w, out_h)
    base_scale = min(out_w / fw, out_h / fh) if mode == "fit" else max(out_w / fw, out_h / fh)
    eff_scale = base_scale * zm
    fg_w = max(2, int(round(fw * eff_scale)))
    fg_h = max(2, int(round(fh * eff_scale)))

    cx = int(round((0.5 + px) * out_w))
    cy = int(round((0.5 + py) * out_h))
    dx0 = cx - fg_w // 2
    dy0 = cy - fg_h // 2
    dx1 = dx0 + fg_w
    dy1 = dy0 + fg_h

    vx0, vy0 = max(0, dx0), max(0, dy0)
    vx1, vy1 = min(out_w, dx1), min(out_h, dy1)
    if vx1 <= vx0 or vy1 <= vy0:
        return canvas

    # Map visible destination rect [vx0:vx1, vy0:vy1] back to source coordinates to avoid resizing unseen pixels
    sx0 = max(0, int(np.floor((vx0 - dx0) * fw / fg_w)))
    sy0 = max(0, int(np.floor((vy0 - dy0) * fh / fg_h)))
    sx1 = min(fw, int(np.ceil((vx1 - dx0) * fw / fg_w)))
    sy1 = min(fh, int(np.ceil((vy1 - dy0) * fh / fg_h)))
    if sx1 <= sx0 or sy1 <= sy0:
        return canvas

    src_crop = frame[sy0:sy1, sx0:sx1]
    vw, vh = vx1 - vx0, vy1 - vy0
    if use_cv2:
        fg_vis = cv2.resize(src_crop, (vw, vh), interpolation=cv2.INTER_LINEAR)
    else:
        fg_vis = np.asarray(
            Image.fromarray(src_crop).resize((vw, vh), Image.Resampling.BILINEAR),
            dtype=np.uint8,
        )
    canvas[vy0:vy1, vx0:vx1] = fg_vis
    return canvas


def apply_censor_rgb(frame: np.ndarray, box, strong: bool = True, mosaic_block: int = 24) -> np.ndarray:
    """Fast 1/4-scale mosaic + feathered Gaussian blur censoring inside normalized [x1, y1, x2, y2]."""
    H, W = frame.shape[:2]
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
    qw, qh = max(4, rw // 4), max(4, rh // 4)
    sigma_q = 7.0 if strong else 4.5

    if HAS_CV2 and not os.environ.get("REPOSTIUM_FORCE_PIL"):
        small = cv2.resize(roi, (sw, sh), interpolation=cv2.INTER_AREA)
        cens_q = cv2.resize(small, (qw, qh), interpolation=cv2.INTER_NEAREST)
        cens_q = cv2.GaussianBlur(cens_q, (0, 0), sigmaX=sigma_q, sigmaY=sigma_q)
        cens = cv2.resize(cens_q, (rw, rh), interpolation=cv2.INTER_LINEAR)

        mask_q = np.zeros((qh, qw), dtype=np.float32)
        mx1, mx2 = int((x1 - px1) * qw / rw), int((x2 - px1) * qw / rw)
        my1, my2 = int((y1 - py1) * qh / rh), int((y2 - py1) * qh / rh)
        mask_q[my1:my2, mx1:mx2] = 1.0
        mask_q = cv2.GaussianBlur(mask_q, (0, 0), sigmaX=6.0, sigmaY=6.0)
        mask_q = np.clip(mask_q * 1.35, 0.0, 1.0)
        mask = cv2.resize(mask_q, (rw, rh), interpolation=cv2.INTER_LINEAR)[:, :, None]
    else:
        roi_im = Image.fromarray(roi)
        small = roi_im.resize((sw, sh), Image.Resampling.BOX)
        cens_q = small.resize((qw, qh), Image.Resampling.NEAREST).filter(ImageFilter.GaussianBlur(radius=sigma_q))
        cens = np.asarray(cens_q.resize((rw, rh), Image.Resampling.BILINEAR), dtype=np.float32)

        mask_im = Image.new("L", (qw, qh), 0)
        mx1, mx2 = int((x1 - px1) * qw / rw), int((x2 - px1) * qw / rw)
        my1, my2 = int((y1 - py1) * qh / rh), int((y2 - py1) * qh / rh)
        ImageDraw.Draw(mask_im).rectangle((mx1, my1, mx2, my2), fill=255)
        mask_im = mask_im.filter(ImageFilter.GaussianBlur(radius=6.0))
        mask_q = np.clip((np.asarray(mask_im, dtype=np.float32) / 255.0) * 1.35, 0.0, 1.0)
        mask = np.asarray(
            Image.fromarray((mask_q * 255).astype(np.uint8)).resize((rw, rh), Image.Resampling.BILINEAR),
            dtype=np.float32,
        )[:, :, None] / 255.0

    blended = roi.astype(np.float32) * (1.0 - mask) + cens.astype(np.float32) * mask
    frame[py1:py2, px1:px2] = blended.astype(np.uint8)
    return frame


def blend_rgb(a: np.ndarray, b: np.ndarray, alpha: float) -> np.ndarray:
    """Linear crossfade blend between two uint8 RGB frames."""
    if HAS_CV2 and not os.environ.get("REPOSTIUM_FORCE_PIL"):
        return cv2.addWeighted(a, 1.0 - alpha, b, alpha, 0.0)
    return (a.astype(np.float32) * (1.0 - alpha) + b.astype(np.float32) * alpha).astype(np.uint8)


def save_contact_sheet(
    video_path: Path,
    out_jpg: Path,
    times: list[float],
    tile_size: tuple[int, int] = (270, 480),
    cols: int = 4,
    draw_grid: bool = False,
):
    """Build a crisp timestamped JPEG contact sheet using Pillow (zero OpenCV needed)."""
    tw, th = tile_size
    font_path = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "NotoSans-Bold.ttf"
    try:
        font = ImageFont.truetype(str(font_path), 20) if font_path.exists() else ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()

    tiles = []
    for t in times:
        im = extract_single_frame_pil(video_path, float(t))
        if im is None:
            continue
        im = im.resize((tw, th), Image.Resampling.BILINEAR)
        dr = ImageDraw.Draw(im)
        if draw_grid:
            for g in (0.25, 0.50, 0.75):
                dr.line((int(tw * g), 0, int(tw * g), th), fill=(95, 95, 95), width=1)
                dr.line((0, int(th * g), tw, int(th * g)), fill=(95, 95, 95), width=1)
        dr.rectangle((0, 0, 100, 30), fill=(0, 0, 0))
        dr.text((8, 4), f"{t:04.1f}s", fill=(254, 216, 21), font=font)
        tiles.append(im)

    if not tiles:
        return
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), (0, 0, 0))
    for i, tile in enumerate(tiles):
        r, c = divmod(i, cols)
        sheet.paste(tile, (c * tw, r * th))
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_jpg, "JPEG", quality=88)
