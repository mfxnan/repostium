#!/usr/bin/env python3
"""Render Repostium Media 1080x1920 30fps video — NO voiceover, ORIGINAL clip audio preserved,
static yellow ornament textbox (with SOURCE label in dark tab) cycling through timed caption cards
above the slim yellow footer, with keyframed visual censoring and single-pass H.264 encoding.

Works natively on desktop (OpenCV/Pillow) AND Termux/Android (FFmpeg + Pillow + NumPy).
"""
import argparse
from functools import lru_cache
import json
import os
import subprocess
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from media_backend import (
    IMAGE_EXTS,
    apply_censor_rgb,
    blend_rgb,
    fill_resize_rgb,
    is_termux,
    iter_clip_frames_rgb,
    probe_video_meta,
    save_contact_sheet,
    transform_canvas_rgb,
)

W, H, FPS = 1080, 1920, 30
XFADE = 0.30
CARD_XFADE = 0.25

_yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
_top_v = np.clip(_yy / 0.14, 0.0, 1.0) * 0.30 + 0.70
_bot_v = np.clip((1.0 - _yy) / 0.28, 0.0, 1.0) * 0.35 + 0.65
VIGNETTE = np.minimum(_top_v, _bot_v)[:, :, None]


@lru_cache(maxsize=1)
def _available_ffmpeg_encoders() -> set[str]:
    try:
        out = subprocess.check_output(
            ["ffmpeg", "-hide_banner", "-encoders"],
            stderr=subprocess.STDOUT,
            timeout=5,
        ).decode("utf-8", errors="replace")
        names = set()
        for line in out.splitlines():
            parts = line.strip().split()
            if len(parts) >= 2 and len(parts[0]) == 6 and parts[0].startswith("V"):
                names.add(parts[1])
        return names
    except Exception:
        return set()


def _probe_rawvideo_encoder(enc_args: list[str]) -> bool:
    """Verify hardware encoder opens and encodes 2 rawvideo 128x128 rgb24 frames cleanly."""
    try:
        blank_frames = b"\x00" * (128 * 128 * 3) * 2
        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "rawvideo", "-vcodec", "rawvideo",
                "-s", "128x128", "-pix_fmt", "rgb24", "-r", "30",
                "-i", "-",
                *enc_args,
                "-f", "null", "-",
            ],
            input=blank_frames,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=6,
        )
        return proc.returncode == 0
    except Exception:
        return False


@lru_cache(maxsize=1)
def select_video_encoder_args() -> tuple[str, list[str]]:
    """Auto-detect fastest hardware H.264 GPU encoder (NVIDIA/AMD/Intel/Apple), falling back to libx264."""
    x264_preset = "veryfast" if is_termux() else "fast"
    cpu_args = [
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
        "-preset", x264_preset, "-crf", "19", "-pix_fmt", "yuv420p",
    ]

    forced = os.environ.get("REPOSTIUM_VIDEO_ENCODER", "").strip().lower()
    if forced == "libx264" or is_termux():
        return f"libx264 ({x264_preset} CPU)", cpu_args

    avail = _available_ffmpeg_encoders()
    candidates: list[tuple[str, str, list[str]]] = []

    if sys.platform == "darwin":
        candidates.append((
            "h264_videotoolbox",
            "h264_videotoolbox (Apple GPU)",
            ["-c:v", "h264_videotoolbox", "-profile:v", "high", "-b:v", "6M", "-pix_fmt", "yuv420p"],
        ))
    candidates.extend([
        (
            "h264_nvenc",
            "h264_nvenc (NVIDIA GPU)",
            ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "20", "-b:v", "0", "-profile:v", "high", "-pix_fmt", "yuv420p"],
        ),
        (
            "h264_amf",
            "h264_amf (AMD GPU)",
            ["-c:v", "h264_amf", "-quality", "balanced", "-rc", "cqp", "-qp_i", "20", "-qp_p", "20", "-profile:v", "high", "-pix_fmt", "yuv420p"],
        ),
        (
            "h264_qsv",
            "h264_qsv (Intel QuickSync GPU)",
            ["-c:v", "h264_qsv", "-preset", "medium", "-global_quality", "20", "-pix_fmt", "nv12"],
        ),
    ])

    if forced:
        candidates.sort(key=lambda item: 0 if item[0] == forced else 1)

    for codec_name, label, args in candidates:
        if codec_name in avail and _probe_rawvideo_encoder(args):
            return label, args

    return f"libx264 ({x264_preset} CPU)", cpu_args


def _has_audio_stream(path: Path) -> bool:
    if path.suffix.lower() in IMAGE_EXTS:
        return False
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a",
        "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path),
    ]).decode("utf-8").strip()
    return bool(out)


def _atempo_chain(speed: float) -> str:
    """Build valid FFmpeg atempo filter chain for any positive playback speed ratio."""
    parts = []
    s = max(0.25, min(4.0, speed))
    while s < 0.5:
        parts.append("atempo=0.5")
        s /= 0.5
    while s > 2.0:
        parts.append("atempo=2.0")
        s /= 2.0
    parts.append(f"atempo={s:.4f}")
    return ",".join(parts)


def build_original_audio(plan: list[dict], base_dir: Path, tmp_dir: Path, out_m4a: Path) -> float:
    """Extract and join original clip audio tracks with smooth 0.30s acrossfade & loudnorm."""
    clip_wavs = []
    for idx, item in enumerate(plan):
        src = Path(item["src"])
        if not src.is_absolute():
            src = (base_dir / src).resolve()
        dur = float(item["dur"])
        t0 = float(item.get("t0", 0.0))
        t1 = float(item.get("t1", t0 + dur))
        span = max(0.1, t1 - t0)
        wav = tmp_dir / f"aud_{idx:02d}.wav"

        if item.get("mute_audio", False) or not _has_audio_stream(src):
            subprocess.run([
                "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                "-t", f"{dur:.3f}", "-ar", "48000", "-ac", "2", str(wav),
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            speed = span / dur  # 1.0 when dur == t1 - t0 (natural original audio!)
            af_parts = ["aresample=48000"]
            if abs(speed - 1.0) > 0.03:
                af_parts.append(_atempo_chain(speed))
            af_parts.append(f"atrim=0:{dur:.3f}")
            af_parts.append("asetpts=PTS-STARTPTS")
            af_parts.append("apad")
            subprocess.run([
                "ffmpeg", "-y",
                "-ss", f"{max(0.0, t0):.3f}", "-t", f"{span + 0.15:.3f}",
                "-i", str(src),
                "-vn", "-af", ",".join(af_parts),
                "-t", f"{dur:.3f}", "-ar", "48000", "-ac", "2", str(wav),
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clip_wavs.append(wav)

    # Chain acrossfade=d=XFADE across all clips + clean fade-in & fade-out so audio never cuts abruptly
    total_audio_est = max(1.0, sum(float(c["dur"]) for c in plan) - XFADE * max(0, len(plan) - 1))
    a_fade_out_st = max(0.2, total_audio_est - 0.45)
    tail_af = f"highpass=f=60,loudnorm=I=-15:TP=-1.5:LRA=9,afade=t=in:st=0:d=0.20,afade=t=out:st={a_fade_out_st:.2f}:d=0.45"

    if len(clip_wavs) == 1:
        subprocess.run([
            "ffmpeg", "-y", "-i", str(clip_wavs[0]),
            "-af", tail_af,
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(out_m4a),
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        inputs = []
        for w in clip_wavs:
            inputs += ["-i", str(w)]
        filters = []
        cur = "[0:a]"
        for i in range(1, len(clip_wavs)):
            nxt = f"[{i}:a]"
            out_lbl = f"[a{i}]"
            filters.append(f"{cur}{nxt}acrossfade=d={XFADE:.2f}:c1=tri:c2=tri{out_lbl}")
            cur = out_lbl
        filters.append(f"{cur}{tail_af}[aout]")
        subprocess.run([
            "ffmpeg", "-y", *inputs,
            "-filter_complex", ";".join(filters),
            "-map", "[aout]",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(out_m4a),
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(out_m4a),
    ]).decode().strip())


def resolve_bgm_source(bgm_mood: str = "none", bgm_src: str = "", base_dir: Path = REPO_ROOT, tmp_dir: Path | None = None, dur: float = 65.0) -> Path | None:
    """Resolve Repostium mood backsound or custom audio file path."""
    if bgm_src:
        p = Path(bgm_src)
        candidates = [p] if p.is_absolute() else [(base_dir / p).resolve(), (REPO_ROOT / p).resolve()]
        for cand in candidates:
            if cand.exists() and cand.is_file():
                return cand
        print(f"Warning: file audio custom tidak ditemukan: {bgm_src}", flush=True)
    mood = (bgm_mood or "none").strip().lower()
    if not mood or mood in ("none", "custom"):
        return None
    preset = REPO_ROOT / "assets" / "sounds" / f"repostium_{mood}.m4a"
    if preset.exists():
        return preset
    try:
        from generate_bgm import BUILDERS, generate_mood_audio
        if mood in BUILDERS:
            out_dir = tmp_dir if tmp_dir else (REPO_ROOT / "assets" / "sounds")
            return generate_mood_audio(mood, out_dir / f"repostium_{mood}.m4a", dur=max(65.0, dur + 2.0))
    except Exception as exc:
        print(f"Warning: gagal membuat backsound '{mood}': {exc}", flush=True)
    return None


def mix_original_with_bgm(orig_m4a: Path, bgm_path: Path, out_m4a: Path, orig_dur: float, bgm_volume: float = 0.22) -> float:
    """Blend subtle Repostium mood or custom audio backsound beneath original clip audio."""
    vol = max(0.02, min(1.0, float(bgm_volume)))
    fade_st = max(0.2, orig_dur - 0.80)
    fc = (
        f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo[orig];"
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
        f"atrim=0:{orig_dur:.3f},asetpts=PTS-STARTPTS,"
        f"afade=t=in:st=0:d=0.30,afade=t=out:st={fade_st:.2f}:d=0.80,"
        f"volume={vol:.3f}[bgm];"
        f"[orig][bgm]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
        f"alimiter=limit=0.92:attack=5:release=60[aout]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-i", str(orig_m4a),
        "-vn", "-stream_loop", "-1", "-i", str(bgm_path),
        "-filter_complex", fc, "-map", "[aout]",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(out_m4a),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(out_m4a),
    ]).decode().strip())


def _rgba_to_precomp(img: Image.Image, y_slice: slice = slice(None)) -> tuple[np.ndarray, np.ndarray]:
    """Convert RGBA PIL image (optionally cropped vertically to y_slice) to (rgb_f32, alpha_f32_3ch)."""
    im = img.convert("RGBA")
    if y_slice != slice(None):
        y0 = 0 if y_slice.start is None else y_slice.start
        y1 = im.height if y_slice.stop is None else y_slice.stop
        im = im.crop((0, y0, im.width, y1))
    arr = np.asarray(im, dtype=np.float32)
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3:4] / 255.0
    return rgb, alpha


def _make_notice_overlay(text: str, y_slice: slice = slice(120, 210)) -> tuple[np.ndarray, np.ndarray] | None:
    if not text.strip():
        return None
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    font_path = REPO_ROOT / "assets" / "fonts" / "NotoSans-Bold.ttf"
    try:
        font = ImageFont.truetype(str(font_path), 24) if font_path.exists() else ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()
    bbox = dr.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    x = (W - tw) / 2.0
    y = 148
    # Subtle dark outline + translucent white text (no heavy box)
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (2, 2)):
        dr.text((x + dx, y + dy), text, font=font, fill=(0, 0, 0, 150))
    dr.text((x, y), text, font=font, fill=(255, 255, 255, 205))
    return _rgba_to_precomp(img, y_slice=y_slice)


def _composite_overlay(base_rgb: np.ndarray, ov_rgb: np.ndarray, ov_alpha: np.ndarray,
                       opacity: float = 1.0, y_slice: slice = slice(None),
                       x_slice: slice = slice(None)) -> np.ndarray:
    """Fast ROI alpha-composite over base_rgb[y_slice, x_slice] in-place."""
    if opacity <= 0.0:
        return base_rgb
    a = ov_alpha * opacity
    sub = base_rgb[y_slice, x_slice].astype(np.float32)
    blended = sub * (1.0 - a) + ov_rgb * a
    base_rgb[y_slice, x_slice] = blended.astype(np.uint8)
    return base_rgb


def color_grade(frame: np.ndarray) -> np.ndarray:
    f = frame.astype(np.float32)
    f = np.clip((f - 128.0) * 1.06 + 130.5, 0, 255)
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


def render_clip(
    src_path: Path,
    t_start: float,
    t_end: float,
    out_dur: float,
    censors=None,
    zoom_range=(1.00, 1.03),
    fit_mode: str = "fill",
    video_zoom: float = 1.0,
    pan_x: float = 0.0,
    pan_y: float = 0.0,
    bg_blur: float = 65.0,
):
    """Yield processed 1080x1920 RGB uint8 frames one-by-one with O(1) RAM."""
    n_out = max(1, int(round(out_dur * FPS)))
    mode = (fit_mode or "fill").strip().lower()
    vz = max(0.35, min(3.0, float(video_zoom or 1.0)))
    px = max(-0.55, min(0.55, float(pan_x or 0.0)))
    py = max(-0.55, min(0.55, float(pan_y or 0.0)))
    blur = max(0.0, min(100.0, float(bg_blur if bg_blur is not None else 65.0)))
    custom_canvas = (mode != "fill") or abs(px) > 1e-4 or abs(py) > 1e-4 or abs(vz - 1.0) > 1e-3

    for i, src_fr in enumerate(iter_clip_frames_rgb(src_path, t_start, t_end, n_out=n_out, target_fps=FPS)):
        u = i / max(1, n_out - 1)
        if custom_canvas:
            fr = transform_canvas_rgb(src_fr, W, H, fit_mode=mode, zoom=vz, pan_x=px, pan_y=py, bg_blur=blur)
        else:
            zoom = zoom_range[0] + (zoom_range[1] - zoom_range[0]) * u
            fr = fill_resize_rgb(src_fr, W, H, zoom=zoom)
        if censors:
            for c in censors:
                u_min, u_max = c.get("active", [0.0, 1.0])
                if u_min <= u <= u_max:
                    kfs = [(float(k[0]), tuple(k[1])) for k in c["boxes"]]
                    box = interp_box(kfs, u)
                    fr = apply_censor_rgb(
                        fr, box,
                        strong=c.get("strong", True),
                        mosaic_block=c.get("block", 24),
                    )
        fr = color_grade(fr)
        yield i, n_out, fr


def build_qc_sheet(video_path: Path, out_jpg: Path, card_midpoints: list[float] | None = None):
    _, _, dur = probe_video_meta(video_path)
    dur = max(2.0, dur)
    # Inspect midpoints of every caption card + evenly spaced points (total 12 frames)
    pts = list(card_midpoints or [])
    if len(pts) < 12:
        extra = list(np.linspace(min(1.2, dur * 0.05), max(1.5, dur - 0.8), 12 - len(pts)))
        pts = sorted(set(round(min(dur - 0.2, max(0.2, x)), 2) for x in (pts + extra)))[:12]
    else:
        pts = pts[:12]
    save_contact_sheet(video_path, out_jpg, pts, tile_size=(270, 480), cols=4, draw_grid=False)
    print(f"Wrote QC sheet: {out_jpg}", flush=True)


def render_project_video(
    clips: list[dict],
    card_pngs: list[tuple[Path, float]],
    base_dir: Path,
    censor_notice: str,
    tmp_dir: Path,
    hasil_dir: Path,
    out_name: str,
    template_png: Path | None = None,
    bgm_mood: str = "none",
    bgm_volume: float = 0.22,
    bgm_src: str = "",
    box_x: float = 0.0,
    box_y: float = 0.864583,
    box_scale: float = 1.0,
    cap_duration: bool = True,
) -> tuple[Path, Path]:
    """Single-pass render preserving original clip audio (+ optional subtle Repostium mood BGM) + unified static textbox/footer template."""
    tmp_dir = Path(tmp_dir)
    hasil_dir = Path(hasil_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    hasil_dir.mkdir(parents=True, exist_ok=True)
    audio_orig_m4a = tmp_dir / "original_audio.m4a"
    audio_m4a = tmp_dir / "final_audio.m4a"
    qc_jpg = tmp_dir / "qc_contact_sheet.jpg"
    final_mp4 = hasil_dir / out_name

    # Normalize clip durations and clamp video clips strictly to actual source duration
    plan = []
    for c in clips:
        item = dict(c)
        src_p = Path(item["src"])
        if not src_p.is_absolute():
            src_p = (base_dir / src_p).resolve()
        is_img = src_p.suffix.lower() in IMAGE_EXTS
        t0 = max(0.0, float(item.get("t0", 0.0)))
        if "dur" not in item:
            t1 = float(item.get("t1", t0 + 5.0))
            dur = max(0.5, round(t1 - t0, 2))
        else:
            dur = max(0.5, float(item["dur"]))
        t1 = float(item.get("t1", round(t0 + dur, 2)))
        if not is_img and src_p.exists():
            try:
                src_dur_str = subprocess.check_output([
                    "ffprobe", "-v", "error", "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1", str(src_p),
                ], stderr=subprocess.DEVNULL).decode("utf-8").strip()
                src_dur = float(src_dur_str) if src_dur_str else 0.0
                if src_dur > 0.35:
                    t0 = min(t0, max(0.0, src_dur - 0.35))
                    t1 = min(max(t0 + 0.35, t1), src_dur)
                    dur = max(0.35, round(t1 - t0, 2))
            except Exception:
                pass
        item["t0"] = round(t0, 2)
        item["t1"] = round(t0 + dur, 2)
        item["dur"] = round(dur, 2)
        plan.append(item)

    # Cap total timeline strictly <= 59.8s ONLY when cap_duration is True
    xfade_total = XFADE * max(0, len(plan) - 1)
    total_dur = max(0.5, sum(float(c["dur"]) for c in plan) - xfade_total)
    if cap_duration and total_dur > 59.8:
        scale = (59.5 + xfade_total) / max(0.5, sum(float(c["dur"]) for c in plan))
        for c in plan:
            c["dur"] = max(0.5, round(float(c["dur"]) * scale, 2))
            c["t1"] = round(float(c["t0"]) + float(c["dur"]), 2)
        total_dur = max(0.5, sum(float(c["dur"]) for c in plan) - xfade_total)

    print(f"Building original clip audio track ({total_dur:.2f}s)...", flush=True)
    orig_dur = build_original_audio(plan, base_dir, tmp_dir, audio_orig_m4a)
    bgm_path = resolve_bgm_source(bgm_mood=bgm_mood, bgm_src=bgm_src, base_dir=base_dir, tmp_dir=tmp_dir, dur=orig_dur)
    if bgm_path is not None and float(bgm_volume) > 0.005:
        print(f"Mixing Repostium backsound '{bgm_path.stem}' (volume {float(bgm_volume)*100:.0f}%)...", flush=True)
        mix_original_with_bgm(audio_orig_m4a, bgm_path, audio_m4a, orig_dur=orig_dur, bgm_volume=float(bgm_volume))
    else:
        audio_m4a = audio_orig_m4a

    first_card_im = Image.open(card_pngs[0][0]).convert("RGBA")
    if first_card_im.size not in ((W, 520), (W, H)):
        first_card_im = first_card_im.resize((W, H), Image.Resampling.LANCZOS)
    is_full_frame = (first_card_im.size == (W, H)) and (int(np.asarray(first_card_im)[:1400, :, 3].max()) > 4)

    if is_full_frame:
        fx0, fy0, fx1, fy1 = 0, 0, W, H
        BOX_Y_SLICE = slice(0, H)
        BOX_X_SLICE = slice(0, W)
        tfy0, tfy1 = 1512, 1744
        tfx0, tfx1 = 88, 992
        TEXT_Y_SLICE = slice(tfy0, tfy1)
        TEXT_X_SLICE = slice(tfx0, tfx1)

        def _prep_card(im_rgba: Image.Image) -> tuple[np.ndarray, np.ndarray]:
            im_rgba = im_rgba.convert("RGBA")
            if im_rgba.size != (W, H):
                im_rgba = im_rgba.resize((W, H), Image.Resampling.LANCZOS)
            arr = np.asarray(im_rgba, dtype=np.float32)
            return arr[:, :, :3], arr[:, :, 3:4] / 255.0
    else:
        # Compute target placement on 1080x1920 for unified Repostium strip (originally 1080x520 at y=1400..1920)
        sc = max(0.60, min(1.15, float(box_scale)))
        bx = max(-0.35, min(0.35, float(box_x)))
        by = max(0.10, min(0.90, float(box_y)))
        dst_w = max(120, int(round(W * sc)))
        dst_h = max(60, int(round(520 * sc)))
        cx = int(round((0.5 + bx) * W))
        cy = int(round(by * H))
        x0 = cx - dst_w // 2
        y0 = cy - dst_h // 2
        fx0, fy0 = max(0, x0), max(0, y0)
        fx1, fy1 = min(W, x0 + dst_w), min(H, y0 + dst_h)
        ox0, oy0 = fx0 - x0, fy0 - y0
        ox1, oy1 = ox0 + (fx1 - fx0), oy0 + (fy1 - fy0)

        BOX_Y_SLICE = slice(fy0, fy1)
        BOX_X_SLICE = slice(fx0, fx1)

        # Inner text body region (rows 108..402 inside 520px strip: clears source tab, covers all shapes cleanly)
        ty0_rel = int(round(dst_h * (108.0 / 520.0)))
        ty1_rel = int(round(dst_h * (402.0 / 520.0)))
        tfy0 = max(fy0, y0 + ty0_rel)
        tfy1 = min(fy1, y0 + ty1_rel)
        toy0, toy1 = tfy0 - y0, tfy1 - y0
        tfx0, tfx1 = fx0, fx1
        TEXT_Y_SLICE = slice(tfy0, tfy1)
        TEXT_X_SLICE = BOX_X_SLICE

        def _prep_card(im_rgba: Image.Image) -> tuple[np.ndarray, np.ndarray]:
            im_rgba = im_rgba.convert("RGBA")
            if im_rgba.size == (W, 520):
                strip = im_rgba
            else:
                if im_rgba.size != (W, H):
                    im_rgba = im_rgba.resize((W, H), Image.Resampling.LANCZOS)
                strip = im_rgba.crop((0, 1400, W, H))
            if (dst_w, dst_h) != (W, 520):
                strip = strip.resize((dst_w, dst_h), Image.Resampling.LANCZOS)
            strip = strip.crop((ox0, oy0, ox1, oy1))
            arr = np.asarray(strip, dtype=np.float32)
            return arr[:, :, :3], arr[:, :, 3:4] / 255.0

    TOP_SLICE = slice(120, 210)  # Subtle top censor notice if ever provided via CLI

    # Card schedule: keep Card #1 (Judul) locked to its exact first 5 seconds (00-05s)
    # whenever total_dur > card1_dur + 1.0, and smoothly adapt Cards #2..N across any total_dur!
    card_schedule = []
    if len(card_pngs) == 1:
        rgb, alpha = _prep_card(Image.open(card_pngs[0][0]))
        card_schedule.append({"start": 0.0, "end": total_dur, "rgb": rgb, "alpha": alpha})
    else:
        c1_png, c1_raw_dur = card_pngs[0]
        all_raw_sum = max(0.5, sum(max(0.5, float(d)) for _, d in card_pngs))
        c1_raw_f = max(0.5, float(c1_raw_dur))
        c1_dur = c1_raw_f if total_dur > c1_raw_f + 1.0 else min(c1_raw_f, max(0.3, total_dur * (c1_raw_f / all_raw_sum)))
        c1_dur = min(c1_dur, max(0.2, total_dur - 0.2))
        rgb0, alpha0 = _prep_card(Image.open(c1_png))
        card_schedule.append({"start": 0.0, "end": c1_dur, "rgb": rgb0, "alpha": alpha0})

        rest = card_pngs[1:]
        rem_video = max(0.2, total_dur - c1_dur)
        rest_raw_sum = sum(max(0.5, float(d)) for _, d in rest)
        rest_scale = rem_video / max(1e-6, rest_raw_sum)
        t_cur = c1_dur
        for idx, (png_path, c_dur) in enumerate(rest):
            seg_d = max(0.1, max(0.5, float(c_dur)) * rest_scale)
            st = t_cur
            en = max(st + 0.1, total_dur) if idx == len(rest) - 1 else (t_cur + seg_d)
            rgb, alpha = _prep_card(Image.open(png_path))
            card_schedule.append({"start": st, "end": en, "rgb": rgb, "alpha": alpha})
            t_cur = en

    notice_ov = _make_notice_overlay(censor_notice, y_slice=TOP_SLICE)
    tpl_blank_path = Path(template_png) if template_png else (REPO_ROOT / "assets" / "repostium_textbox.png")
    blank_im = Image.open(tpl_blank_path).convert("RGBA")
    if is_full_frame:
        if blank_im.size != (W, H):
            blank_im = blank_im.resize((W, H), Image.Resampling.LANCZOS)
        blank_text_crop = blank_im.crop((tfx0, tfy0, tfx1, tfy1))
    else:
        if blank_im.size == (W, 520):
            blank_strip = blank_im
        else:
            if blank_im.size != (W, H):
                blank_im = blank_im.resize((W, H), Image.Resampling.LANCZOS)
            blank_strip = blank_im.crop((0, 1400, W, H))
        if (dst_w, dst_h) != (W, 520):
            blank_strip = blank_strip.resize((dst_w, dst_h), Image.Resampling.LANCZOS)
        blank_text_crop = blank_strip.crop((ox0, toy0, ox1, toy1))
    blank_arr = np.asarray(blank_text_crop, dtype=np.float32)
    blank_rgb, blank_alpha = blank_arr[:, :, :3], blank_arr[:, :, 3:4] / 255.0

    enc_label, enc_args = select_video_encoder_args()
    print(f"Video Encoder: {enc_label}", flush=True)
    xfade_frames = int(round(XFADE * FPS))

    cmd_final = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-i", str(audio_m4a),
        "-map", "0:v", "-map", "1:a",
        *enc_args,
        "-c:a", "copy",
        "-movflags", "+faststart",
        "-shortest",
        str(final_mp4),
    ]
    proc = subprocess.Popen(cmd_final, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    prev_tail = None
    frame_idx = 0
    fi = int(0.25 * FPS)
    fo = int(0.50 * FPS)
    est_total_frames = int(round(total_dur * FPS))
    half_xf = 0.10  # 0.10s fade-out old text -> 0.10s fade-in new text (crisp, ZERO ghosting!)

    def stamp_overlays(fr: np.ndarray, f_num: int) -> np.ndarray:
        t = f_num / FPS
        ui_op = 1.0
        if f_num < fi:
            ui_op = f_num / max(1, fi)
        elif f_num > est_total_frames - fo:
            ui_op = max(0.0, (est_total_frames - f_num) / max(1, fo))

        # 1. Subtle top censor notice
        if notice_ov is not None and 0.4 <= t <= max(1.0, total_dur - 0.6):
            _composite_overlay(fr, notice_ov[0], notice_ov[1], opacity=ui_op, y_slice=TOP_SLICE)

        # 2. Unified static textbox + integrated footer at configured (box_x, box_y, box_scale)
        active_idx = len(card_schedule) - 1
        for ci, c in enumerate(card_schedule):
            if c["start"] <= t < c["end"]:
                active_idx = ci
                break
        cur_c = card_schedule[active_idx]
        if fy1 > fy0 and fx1 > fx0:
            _composite_overlay(fr, cur_c["rgb"], cur_c["alpha"], opacity=ui_op, y_slice=BOX_Y_SLICE, x_slice=BOX_X_SLICE)

        fade_to_blank = 0.0
        if active_idx + 1 < len(card_schedule) and (cur_c["end"] - t) < half_xf:
            fade_to_blank = 1.0 - (cur_c["end"] - t) / half_xf
        elif active_idx > 0 and (t - cur_c["start"]) < half_xf:
            fade_to_blank = 1.0 - (t - cur_c["start"]) / half_xf
        if fade_to_blank > 0.01 and tfy1 > tfy0 and fx1 > fx0:
            _composite_overlay(fr, blank_rgb, blank_alpha, opacity=fade_to_blank * ui_op, y_slice=TEXT_Y_SLICE, x_slice=TEXT_X_SLICE)

        return fr

    for idx, item in enumerate(plan):
        src = Path(item["src"])
        if not src.is_absolute():
            src = (base_dir / src).resolve()
        print(f"  [{idx+1}/{len(plan)}] {item.get('name', src.name)} ({item['dur']:.2f}s)...", flush=True)
        next_tail = []
        is_first = (idx == 0)
        is_last = (idx == len(plan) - 1)

        raw_zoom = item.get("zoom", [1.00, 1.03])
        if isinstance(raw_zoom, (int, float)):
            z_range = (float(raw_zoom), float(raw_zoom))
            vz_default = float(raw_zoom)
        else:
            z_range = tuple(raw_zoom) if isinstance(raw_zoom, (list, tuple)) and len(raw_zoom) >= 2 else (1.00, 1.03)
            vz_default = 1.0

        for i, n_out, fr in render_clip(
            src,
            float(item.get("t0", 0.0)),
            float(item.get("t1", float(item.get("t0", 0.0)) + float(item["dur"]))),
            float(item["dur"]),
            censors=item.get("censors", []),
            zoom_range=z_range,
            fit_mode=str(item.get("fit_mode", item.get("fitMode", "fill"))),
            video_zoom=float(item.get("video_zoom", item.get("videoZoom", vz_default))),
            pan_x=float(item.get("pan_x", item.get("panX", 0.0))),
            pan_y=float(item.get("pan_y", item.get("panY", 0.0))),
            bg_blur=float(item.get("bg_blur", item.get("bgBlur", 65.0))),
        ):
            if is_first and i < fi:
                fr = (fr.astype(np.float32) * (i / max(1, fi))).astype(np.uint8)
            if is_last and i >= n_out - fo:
                k = i - (n_out - fo)
                fr = (fr.astype(np.float32) * max(0.0, 1.0 - (k + 1) / fo)).astype(np.uint8)

            if prev_tail is not None and i < len(prev_tail):
                alpha = (i + 1) / (len(prev_tail) + 1)
                blended = blend_rgb(prev_tail[i], fr, alpha)
                blended = stamp_overlays(blended, frame_idx)
                proc.stdin.write(blended.tobytes())
                frame_idx += 1
            elif not is_last and i >= max(0, n_out - xfade_frames):
                next_tail.append(fr)
            else:
                fr = stamp_overlays(fr, frame_idx)
                proc.stdin.write(fr.tobytes())
                frame_idx += 1

        prev_tail = next_tail if not is_last else None

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("Final video encoding failed.")

    card_mids = [(c["start"] + c["end"]) * 0.5 for c in card_schedule]
    build_qc_sheet(final_mp4, qc_jpg, card_midpoints=card_mids)
    print(f"SUCCESS: {final_mp4} ({frame_idx / FPS:.2f}s)", flush=True)
    return final_mp4, qc_jpg


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Render no-voiceover Repostium video with original audio and unified template cards.")
    ap.add_argument("--config", required=True)
    ap.add_argument("--cards-dir", required=True)
    ap.add_argument("--template-png", default=str(REPO_ROOT / "assets" / "repostium_textbox.png"))
    ap.add_argument("--tmp-dir", default="tmp")
    ap.add_argument("--hasil-dir", default="hasil")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    cdir = Path(args.cards_dir)
    card_pngs = [(cdir / f"card_{i+1:02d}.png", float(c.get("dur", 5.0))) for i, c in enumerate(cfg["cards"])]
    bgm_cfg = cfg.get("bgm", {})
    if isinstance(bgm_cfg, str):
        bgm_mood, bgm_vol, bgm_src = bgm_cfg, float(cfg.get("bgm_volume", 0.22)), ""
    else:
        bgm_mood = str(bgm_cfg.get("mood", cfg.get("bgm_mood", "none")))
        bgm_vol = float(bgm_cfg.get("volume", cfg.get("bgm_volume", 0.22)))
        bgm_src = str(bgm_cfg.get("src", ""))
    render_project_video(
        clips=cfg["clips"],
        card_pngs=card_pngs,
        base_dir=Path.cwd(),
        censor_notice=cfg.get("censor_notice", ""),
        tmp_dir=Path(args.tmp_dir),
        hasil_dir=Path(args.hasil_dir),
        out_name=f"repostium_{cfg.get('slug', 'video')}_final.mp4",
        template_png=Path(args.template_png),
        bgm_mood=bgm_mood,
        bgm_volume=bgm_vol,
        bgm_src=bgm_src,
        box_x=float(cfg.get("box_x", 0.0)),
        box_y=float(cfg.get("box_y", 0.864583)),
        box_scale=float(cfg.get("box_scale", 1.0)),
    )
