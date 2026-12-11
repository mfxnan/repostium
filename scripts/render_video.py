#!/usr/bin/env python3
"""Render Repostium Media 1080x1920 30fps video — NO voiceover, ORIGINAL clip audio preserved,
static yellow ornament textbox (with SOURCE label in dark tab) cycling through timed caption cards
above the slim yellow footer, with keyframed visual censoring and single-pass H.264 encoding.

Works natively on desktop (OpenCV/Pillow) AND Termux/Android (FFmpeg + Pillow + NumPy).
"""
import argparse
import json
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
    probe_video_meta,
    read_clip_frames_rgb,
    save_contact_sheet,
)

W, H, FPS = 1080, 1920, 30
XFADE = 0.30
CARD_XFADE = 0.25

_yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
_top_v = np.clip(_yy / 0.14, 0.0, 1.0) * 0.30 + 0.70
_bot_v = np.clip((1.0 - _yy) / 0.28, 0.0, 1.0) * 0.35 + 0.65
VIGNETTE = np.minimum(_top_v, _bot_v)[:, :, None]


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


def _rgba_to_precomp(img: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    """Convert 1080x1920 RGBA PIL image to (rgb_f32, alpha_f32_3ch) for fast compositing."""
    arr = np.asarray(img.convert("RGBA"), dtype=np.float32)
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3:4] / 255.0
    return rgb, alpha


def _make_notice_overlay(text: str) -> tuple[np.ndarray, np.ndarray] | None:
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
    return _rgba_to_precomp(img)


def _composite_overlay(base_rgb: np.ndarray, ov_rgb: np.ndarray, ov_alpha: np.ndarray,
                       opacity: float = 1.0, y_slice: slice = slice(None)) -> np.ndarray:
    """Fast ROI alpha-composite over base_rgb in-place."""
    if opacity <= 0.0:
        return base_rgb
    a = ov_alpha[y_slice] * opacity
    sub = base_rgb[y_slice].astype(np.float32)
    blended = sub * (1.0 - a) + ov_rgb[y_slice] * a
    base_rgb[y_slice] = blended.astype(np.uint8)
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


def render_clip(src_path: Path, t_start: float, t_end: float, out_dur: float,
                censors=None, zoom_range=(1.00, 1.03)):
    """Yield processed 1080x1920 RGB uint8 frames one-by-one."""
    src_frames = read_clip_frames_rgb(src_path, t_start, t_end, target_fps=FPS)
    n_out = int(round(out_dur * FPS))

    for i in range(n_out):
        u = i / max(1, n_out - 1)
        idx = min(len(src_frames) - 1, int(round(u * (len(src_frames) - 1))))
        zoom = zoom_range[0] + (zoom_range[1] - zoom_range[0]) * u
        fr = fill_resize_rgb(src_frames[idx], W, H, zoom=zoom)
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
    footer_png: Path,
    censor_notice: str,
    tmp_dir: Path,
    hasil_dir: Path,
    out_name: str,
) -> tuple[Path, Path]:
    """Single-pass render preserving original clip audio + static cycling textbox + footer."""
    tmp_dir = Path(tmp_dir)
    hasil_dir = Path(hasil_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    hasil_dir.mkdir(parents=True, exist_ok=True)
    audio_m4a = tmp_dir / "original_audio.m4a"
    qc_jpg = tmp_dir / "qc_contact_sheet.jpg"
    final_mp4 = hasil_dir / out_name

    # Normalize clip durations (default = natural 1.0x t1 - t0 so original audio stays natural!)
    plan = []
    for c in clips:
        item = dict(c)
        t0 = float(item.get("t0", 0.0))
        if "dur" not in item:
            t1 = float(item.get("t1", t0 + 5.0))
            item["dur"] = max(1.0, round(t1 - t0, 2))
        if "t1" not in item:
            item["t1"] = round(t0 + float(item["dur"]), 2)
        plan.append(item)

    # Cap total timeline strictly <= 59.8s (Meta Reels / YouTube Shorts < 1 minute)
    xfade_total = XFADE * max(0, len(plan) - 1)
    total_dur = sum(float(c["dur"]) for c in plan) - xfade_total
    if total_dur > 59.8:
        scale = (59.5 + xfade_total) / sum(float(c["dur"]) for c in plan)
        for c in plan:
            c["dur"] = max(1.0, round(float(c["dur"]) * scale, 2))
            c["t1"] = round(float(c["t0"]) + float(c["dur"]), 2)
        total_dur = sum(float(c["dur"]) for c in plan) - xfade_total

    print(f"Building original clip audio track ({total_dur:.2f}s)...", flush=True)
    build_original_audio(plan, base_dir, tmp_dir, audio_m4a)

    # Card schedule: keep Card #1 (Judul) locked to its exact first 5 seconds (00-05s)
    # whenever total_dur > card1_dur + 1.0, and smoothly adapt Cards #2..N across the rest!
    card_schedule = []
    if len(card_pngs) == 1:
        rgb, alpha = _rgba_to_precomp(Image.open(card_pngs[0][0]))
        card_schedule.append({"start": 0.0, "end": total_dur, "rgb": rgb, "alpha": alpha})
    else:
        c1_png, c1_raw_dur = card_pngs[0]
        c1_dur = min(float(c1_raw_dur), max(2.0, total_dur * 0.45)) if total_dur <= float(c1_raw_dur) + 1.0 else float(c1_raw_dur)
        rgb0, alpha0 = _rgba_to_precomp(Image.open(c1_png))
        card_schedule.append({"start": 0.0, "end": c1_dur, "rgb": rgb0, "alpha": alpha0})

        rest = card_pngs[1:]
        rem_video = max(1.0, total_dur - c1_dur)
        rest_raw_sum = sum(max(0.5, float(d)) for _, d in rest)
        rest_scale = rem_video / max(1e-6, rest_raw_sum)
        t_cur = c1_dur
        for idx, (png_path, c_dur) in enumerate(rest):
            seg_d = max(0.5, float(c_dur)) * rest_scale
            st = t_cur
            en = total_dur if idx == len(rest) - 1 else (t_cur + seg_d)
            rgb, alpha = _rgba_to_precomp(Image.open(png_path))
            card_schedule.append({"start": st, "end": en, "rgb": rgb, "alpha": alpha})
            t_cur = en

    ftr_rgb, ftr_alpha = _rgba_to_precomp(Image.open(footer_png))
    notice_ov = _make_notice_overlay(censor_notice)
    # Blank textbox with same yellow background (used during crisp 0.14s fade-out -> 0.14s fade-in so two texts NEVER ghost/overlap!)
    tpl_blank_path = REPO_ROOT / "assets" / "repostium_judul_ornamen_template_kosong.png"
    blank_rgb, blank_alpha = _rgba_to_precomp(Image.open(tpl_blank_path)) if tpl_blank_path.exists() else (card_schedule[0]["rgb"], card_schedule[0]["alpha"])

    # Pre-sliced vertical ROIs for ultra-fast NumPy compositing
    BOX_SLICE = slice(1270, 1800)   # Yellow ornament textbox + drop shadow
    TEXT_SLICE = slice(1392, 1730)  # Inner text region only (keeps dark SUMBER tab & 3 slashes 100% rock-steady!)
    FTR_SLICE = slice(1720, 1920)   # Slim yellow footer + drop shadow
    TOP_SLICE = slice(120, 210)     # Subtle top censor notice

    x264_preset = "veryfast" if is_termux() else "fast"
    xfade_frames = int(round(XFADE * FPS))

    # Single-pass FFmpeg: pipes raw RGB video frames + mixes original_audio.m4a directly into final MP4!
    cmd_final = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-i", str(audio_m4a),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
        "-preset", x264_preset, "-crf", "19", "-pix_fmt", "yuv420p",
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

        # 2. Static yellow ornament textbox: box & SUMBER tab stay 100% solid; text fades out cleanly then fades in!
        active_idx = len(card_schedule) - 1
        for ci, c in enumerate(card_schedule):
            if c["start"] <= t < c["end"]:
                active_idx = ci
                break
        cur_c = card_schedule[active_idx]
        _composite_overlay(fr, cur_c["rgb"], cur_c["alpha"], opacity=ui_op, y_slice=BOX_SLICE)

        # Crisp dip-to-yellow-background ONLY on TEXT_SLICE at card boundaries (zero double-text overlap!)
        fade_to_blank = 0.0
        if active_idx + 1 < len(card_schedule) and (cur_c["end"] - t) < half_xf:
            fade_to_blank = 1.0 - (cur_c["end"] - t) / half_xf
        elif active_idx > 0 and (t - cur_c["start"]) < half_xf:
            fade_to_blank = 1.0 - (t - cur_c["start"]) / half_xf
        if fade_to_blank > 0.01:
            _composite_overlay(fr, blank_rgb, blank_alpha, opacity=fade_to_blank * ui_op, y_slice=TEXT_SLICE)

        # 3. Slim yellow footer (@repostium.id)
        _composite_overlay(fr, ftr_rgb, ftr_alpha, opacity=ui_op, y_slice=FTR_SLICE)
        return fr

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
            float(item.get("t1", float(item.get("t0", 0.0)) + float(item["dur"]))),
            float(item["dur"]),
            censors=item.get("censors", []),
            zoom_range=tuple(item.get("zoom", [1.00, 1.03])),
        ):
            if is_first and i < fi:
                fr = (fr.astype(np.float32) * (i / max(1, fi))).astype(np.uint8)
            if is_last and i >= n_out - fo:
                k = i - (n_out - fo)
                fr = (fr.astype(np.float32) * max(0.0, 1.0 - (k + 1) / fo)).astype(np.uint8)

            if prev_tail is not None and i < xfade_frames:
                alpha = (i + 1) / (xfade_frames + 1)
                blended = blend_rgb(prev_tail[i], fr, alpha)
                blended = stamp_overlays(blended, frame_idx)
                proc.stdin.write(blended.tobytes())
                frame_idx += 1
            elif not is_last and i >= n_out - xfade_frames:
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
    ap = argparse.ArgumentParser(description="Render no-voiceover Repostium video with original audio and cycling textbox cards.")
    ap.add_argument("--config", required=True)
    ap.add_argument("--cards-dir", required=True)
    ap.add_argument("--footer-png", required=True)
    ap.add_argument("--tmp-dir", default="tmp")
    ap.add_argument("--hasil-dir", default="hasil")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    cdir = Path(args.cards_dir)
    card_pngs = [(cdir / f"card_{i+1:02d}.png", float(c.get("dur", 6.0))) for i, c in enumerate(cfg["cards"])]
    render_project_video(
        clips=cfg["clips"],
        card_pngs=card_pngs,
        base_dir=Path.cwd(),
        footer_png=Path(args.footer_png),
        censor_notice=cfg.get("censor_notice", ""),
        tmp_dir=Path(args.tmp_dir),
        hasil_dir=Path(args.hasil_dir),
        out_name=f"repostium_{cfg.get('slug', 'video')}_final.mp4",
    )
