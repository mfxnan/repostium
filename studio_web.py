#!/usr/bin/env python3
"""Repostium Media — Interactive Local Web Studio (No Voiceover / Original Audio / Termux-Ready).

Jalankan di komputer lokal atau Termux (Android):
  python studio_web.py
  python studio_web.py --port 8765

Fitur interaktif:
  - Audio asli video bawaan dipertahankan utuh (tanpa voiceover).
  - Kotak kuning ornamen statis di atas footer kuning:
      * Tab gelap (posisi HEADLINE) diisi SUMBER (misal: SUMBER: WARGA).
      * Teks di dalam kotak kuning berganti-ganti per kartu (Kartu 1 = Judul, Kartu 2..N = Keterangan & CTA).
  - Frame scrubber + gambar kotak sensor blur/mosaic dengan mouse atau jari (touchscreen Android).
  - Live Meta-Safe Word Scanner + tombol perhalus kata otomatis.
  - Render 1-klik ke hasil/ + pemutar video + QC sheet + tombol bersihkan bahan/ & tmp/.
"""
import argparse
from email.parser import BytesParser
from email.policy import default as email_default_policy
import io
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse
from PIL import Image

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from inspect_bahan import VIDEO_EXTS, AUDIO_EXTS, ffprobe_info
from media_backend import extract_single_frame_pil, is_termux, probe_video_meta
from meta_checker import check_meta_safety, auto_soften_text
from parse_script import detect_source_from_text, parse_timestamped_script
from cleanup import cleanup_workspace

import atexit
import signal
import socket
import time

BAHAN_DIR = REPO_ROOT / "bahan"
HASIL_DIR = REPO_ROOT / "hasil"
TMP_DIR = REPO_ROOT / "tmp"
PROJECTS_DIR = REPO_ROOT / "projects"
ASSETS_DIR = REPO_ROOT / "assets"
SOUNDS_DIR = ASSETS_DIR / "sounds"
BGM_CUSTOM_DIR = REPO_ROOT / ".studio" / "bgm_custom"
BANNER_ASSETS_DIR = REPO_ROOT / ".studio" / "banner_assets"

JOB_LOCK = threading.Lock()
JOB_STATE = {
    "running": False,
    "status": "idle",
    "slug": "",
    "logs": [],
    "video_url": "",
    "qc_url": "",
    "metadata_text": "",
    "error": "",
}


def _log(msg: str):
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def safe_resolve(base: Path, name: str) -> Path | None:
    try:
        p = (base / name).resolve()
        if base.resolve() in p.parents or p == base.resolve():
            return p
    except Exception:
        pass
    return None


BAHAN_META_CACHE: dict[tuple[str, int, int], dict] = {}


def list_bahan_items() -> list[dict]:
    BAHAN_DIR.mkdir(exist_ok=True)
    items = []
    for p in sorted(BAHAN_DIR.iterdir()):
        if not p.is_file() or p.name.startswith("."):
            continue
        st = p.stat()
        key = (p.name, getattr(st, "st_mtime_ns", int(st.st_mtime * 1e9)), st.st_size)
        cached = BAHAN_META_CACHE.get(key)
        if cached is not None:
            items.append(dict(cached))
            continue
        ext = p.suffix.lower()
        size_mb = round(st.st_size / (1024 * 1024), 2)
        item = None
        if ext in VIDEO_EXTS:
            w, h, dur = probe_video_meta(p)
            item = {"name": p.name, "src": f"bahan/{p.name}", "type": "video", "dur": round(dur, 2), "width": w, "height": h, "size_mb": size_mb}
        elif ext in {".jpg", ".jpeg", ".png", ".webp"}:
            item = {"name": p.name, "src": f"bahan/{p.name}", "type": "image", "dur": 5.0, "width": 0, "height": 0, "size_mb": size_mb}
        elif ext in AUDIO_EXTS:
            info = ffprobe_info(p)
            dur = round(float(info.get("format", {}).get("duration", 0)), 2)
            item = {"name": p.name, "src": f"bahan/{p.name}", "type": "audio", "dur": dur, "width": 0, "height": 0, "size_mb": size_mb}
        if item is not None:
            BAHAN_META_CACHE[key] = item
            items.append(dict(item))
    return items


def extract_frame_jpeg(path: Path, t: float) -> bytes | None:
    im = extract_single_frame_pil(path, t)
    if im is None:
        return None
    fw, fh = im.size
    target_ar = 9.0 / 16.0
    if (fw / fh) > target_ar:
        ch = fh
        cw = int(round(ch * target_ar))
    else:
        cw = fw
        ch = int(round(cw / target_ar))
    x0 = max(0, (fw - cw) // 2)
    y0 = max(0, (fh - ch) // 2)
    cropped = im.crop((x0, y0, x0 + cw, y0 + ch)).resize((360, 640), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    cropped.save(buf, format="JPEG", quality=82)
    return buf.getvalue()


def run_render_thread(cfg: dict, auto_cleanup: bool):
    slug = cfg["slug"]
    proj_dir = PROJECTS_DIR / slug
    proj_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = proj_dir / "project.json"
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    cmd = [sys.executable, "-u", str(REPO_ROOT / "scripts" / "make_video.py"), "--config", str(cfg_path)]
    if not auto_cleanup:
        cmd.append("--keep-tmp")

    _log(f"[RENDER:{slug}] Mulai render (auto_cleanup={auto_cleanup})")
    with JOB_LOCK:
        JOB_STATE.update({
            "running": True, "status": "rendering", "slug": slug,
            "logs": [f"Blueprint disimpan: projects/{slug}/project.json", f"Menjalankan: {' '.join(cmd)}"],
            "video_url": "", "qc_url": "", "metadata_text": "", "error": "",
        })

    try:
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        proc = subprocess.Popen(
            cmd, cwd=str(REPO_ROOT), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            clean_line = line.rstrip()
            if clean_line:
                _log(f"[RENDER:{slug}] {clean_line}")
            with JOB_LOCK:
                JOB_STATE["logs"].append(clean_line)
                if len(JOB_STATE["logs"]) > 200:
                    JOB_STATE["logs"] = JOB_STATE["logs"][-200:]
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"make_video.py keluar dengan kode {ret}")

        vid_name = f"repostium_{slug}_final.mp4"
        meta_path = HASIL_DIR / f"repostium_{slug}_metadata.md"
        qc_path = TMP_DIR / slug / "qc_contact_sheet.jpg"
        _log(f"[RENDER:{slug}] SELESAI -> hasil/{vid_name}")
        with JOB_LOCK:
            JOB_STATE.update({
                "running": False,
                "status": "done",
                "video_url": f"/files/hasil/{vid_name}" if (HASIL_DIR / vid_name).exists() else "",
                "qc_url": f"/files/tmp/{slug}/qc_contact_sheet.jpg" if qc_path.exists() else "",
                "metadata_text": meta_path.read_text(encoding="utf-8") if meta_path.exists() else "",
            })
    except Exception as e:
        _log(f"[ERROR:{slug}] {e}")
        with JOB_LOCK:
            JOB_STATE.update({"running": False, "status": "error", "error": str(e)})


HTML_UI = r"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" type="image/png" href="/files/assets/logo.png">
<title>Repostium Studio — Original Audio + Textbox</title>
<style>
  @font-face{font-family:"RepostiumTitle";src:url("/files/assets/fonts/PlusJakartaSans-ExtraBold.ttf") format("truetype");font-weight:800;font-style:normal}
  @font-face{font-family:"RepostiumLabel";src:url("/files/assets/fonts/NotoSans-Bold.ttf") format("truetype");font-weight:700;font-style:normal}
  @font-face{font-family:"FontSteady";src:url("/files/assets/fonts/SteadyCapCut-Black.ttf") format("truetype");font-weight:900;font-style:normal}
  @font-face{font-family:"FontBebas";src:url("/files/assets/fonts/BebasNeue-Regular.ttf") format("truetype");font-weight:400;font-style:normal}
  @font-face{font-family:"FontAnton";src:url("/files/assets/fonts/Anton-Regular.ttf") format("truetype");font-weight:400;font-style:normal}
  @font-face{font-family:"FontOswald";src:url("/files/assets/fonts/Oswald-Bold.ttf") format("truetype");font-weight:700;font-style:normal}
  @font-face{font-family:"FontArchivo";src:url("/files/assets/fonts/ArchivoBlack-Regular.ttf") format("truetype");font-weight:400;font-style:normal}
  @font-face{font-family:"FontSpartan";src:url("/files/assets/fonts/LeagueSpartan-Bold.ttf") format("truetype");font-weight:700;font-style:normal}
  @font-face{font-family:"FontMontserrat";src:url("/files/assets/fonts/Montserrat-SemiBold.ttf") format("truetype");font-weight:600;font-style:normal}
  @font-face{font-family:"FontMontserratBold";src:url("/files/assets/fonts/Montserrat-Bold.ttf") format("truetype");font-weight:700;font-style:normal}
  @font-face{font-family:"FontSora";src:url("/files/assets/fonts/Sora-Bold.ttf") format("truetype");font-weight:700;font-style:normal}
  @font-face{font-family:"FontSpace";src:url("/files/assets/fonts/SpaceGrotesk-Bold.ttf") format("truetype");font-weight:700;font-style:normal}
  @font-face{font-family:"FontBarlow";src:url("/files/assets/fonts/BarlowCondensed-Bold.ttf") format("truetype");font-weight:700;font-style:normal}
  @font-face{font-family:"FontPlayfair";src:url("/files/assets/fonts/PlayfairDisplay-Bold.ttf") format("truetype");font-weight:700;font-style:normal}
  @font-face{font-family:"FontInter";src:url("/files/assets/fonts/Inter-Bold.ttf") format("truetype");font-weight:700;font-style:normal}
  @font-face{font-family:"FontInterReg";src:url("/files/assets/fonts/Inter-Regular.ttf") format("truetype");font-weight:400;font-style:normal}
  :root{--bg:#090a0d;--card:#111319;--surface:#181b23;--surface2:#212531;--input-bg:#161922;--ghost-bg:#1a1e28;--active-bg:rgba(245,197,24,.09);--pill-bg:#1a1e28;--log-bg:#07080c;--log-text:#9ba6bc;--monitor-bg:#060709;--stage-bg:#0a0b0f;--line:rgba(255,255,255,.075);--line-strong:rgba(255,255,255,.14);--yellow:#f5c518;--y2:#e0b20c;--text:#f1f3f7;--muted:#8791a4;--red:#ef4444;--green:#22c55e;--vtrack:#334155;--vtrack-act:#38bdf8;--ttrack:#785a14;--ttrack-act:#f5c518;}
  [data-theme="light"]{--bg:#f2f4f8;--card:#ffffff;--surface:#eef1f6;--surface2:#e2e7f0;--input-bg:#f6f8fb;--ghost-bg:#eaeff6;--active-bg:rgba(234,179,8,.11);--pill-bg:#eef1f6;--log-bg:#f4f6fa;--log-text:#334155;--monitor-bg:#e4e8f0;--stage-bg:#0c0e13;--line:rgba(15,23,42,.09);--line-strong:rgba(15,23,42,.16);--yellow:#eab308;--y2:#ca8a04;--text:#0f172a;--muted:#5b6577;--red:#dc2626;--green:#16a34a;--vtrack:#cbd5e1;--vtrack-act:#0284c7;--ttrack:#fde68a;--ttrack-act:#d97706;}
  *{box-sizing:border-box;margin:0;padding:0;font-family:"Inter",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
  body{background:var(--bg);color:var(--text);min-height:100vh;-webkit-text-size-adjust:none;font-size:13px;line-height:1.42}
  svg.ico{width:14px;height:14px;stroke:currentColor;fill:none;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round;flex-shrink:0}
  .tpl-canvas{position:absolute;left:0;top:0;width:1080px;height:1920px;transform-origin:top left;pointer-events:none;overflow:hidden}
  .tpl-bg{position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:fill;display:block;pointer-events:none;user-select:none}
  .tpl-tab-box{position:absolute;left:142px;top:1469px;width:114px;height:33px;display:flex;align-items:center;justify-content:center;overflow:hidden;pointer-events:none}
  #prevSource{color:#ffffff;font-family:"RepostiumLabel","Noto Sans",sans-serif;font-weight:700;font-size:15px;line-height:1;white-space:nowrap;text-align:center}
  .tpl-title-box{position:absolute;left:104px;top:1518px;width:872px;height:220px;display:flex;align-items:center;justify-content:center;overflow:hidden;pointer-events:none}
  #prevTitle{display:block;width:100%;text-align:center;color:#0b0d11;font-family:"RepostiumTitle","Plus Jakarta Sans",sans-serif;font-weight:800;font-size:52px;line-height:1.18;word-break:normal;overflow-wrap:break-word}

  /* Pro Top Studio Bar */
  .studio-bar{position:sticky;top:0;z-index:40;height:52px;padding:0 16px;background:var(--card);border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:12px}
  .brand{display:flex;align-items:center;gap:10px;min-width:0}
  .brand-logo{width:28px;height:28px;border-radius:8px;border:1px solid var(--line-strong);object-fit:cover;display:block;flex-shrink:0}
  .brand-name{font-weight:700;font-size:14px;letter-spacing:-0.015em;white-space:nowrap}
  .badge{font-size:10.5px;color:var(--muted);background:var(--surface);border:1px solid var(--line);padding:3px 8px;border-radius:6px;font-weight:600;letter-spacing:.02em;white-space:nowrap}
  .bar-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap}

  /* 3-Pane NLE Shell */
  .nle-shell{display:grid;grid-template-columns:360px minmax(300px,1fr) 350px;gap:12px;padding:12px;max-width:1680px;margin:0 auto;align-items:start}
  .pane-card{background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden}
  .pane-tabs{display:grid;grid-template-columns:repeat(4,1fr);gap:3px;padding:6px;background:var(--bg);border-bottom:1px solid var(--line)}
  .pane-tabs.two{grid-template-columns:repeat(2,1fr)}
  .pane-tab{border:0;background:transparent;color:var(--muted);padding:7px 6px;border-radius:8px;font-size:11.5px;font-weight:600;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:5px;transition:background .12s,color .12s}
  .pane-tab:hover{color:var(--text)}
  .pane-tab.active{background:var(--surface2);color:var(--text);box-shadow:0 1px 3px rgba(0,0,0,.22)}
  .pane-body{padding:14px;max-height:calc(100vh - 122px);overflow:auto}
  .nle-panel{display:none}
  .nle-panel.active{display:block}

  /* Center Studio Monitor & Timeline (Pinned on Desktop & Mobile!) */
  .nle-center{position:sticky;top:64px;background:var(--monitor-bg);border:1px solid var(--line);border-radius:14px;padding:12px 14px;display:flex;flex-direction:column;align-items:center;gap:10px;z-index:20}
  .stage-toolbar{width:100%;display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
  .snap-group{display:inline-flex;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:2px;gap:2px}
  .snap-group button{border:0;background:transparent;color:var(--muted);padding:5px 10px;border-radius:6px;font-size:11px;font-weight:600;cursor:pointer}
  .snap-group button.active{background:var(--surface2);color:var(--text)}
  .stage-viewport{position:relative;width:258px;height:458.67px;background:var(--stage-bg);border:1px solid var(--line-strong);border-radius:12px;overflow:hidden;touch-action:none;user-select:none;box-shadow:0 18px 42px rgba(0,0,0,.48)}
  @media(max-width:1120px){
    .nle-shell{grid-template-columns:1fr;padding:8px;gap:8px}
    .nle-center{order:-1;position:sticky;top:52px;z-index:35;padding:8px 10px;gap:6px;border-radius:12px;box-shadow:0 10px 26px rgba(0,0,0,.45)}
    .stage-viewport{height:clamp(185px,33dvh,270px);aspect-ratio:9/16;width:auto}
    .pane-body{max-height:none}
  }
  .play-btn{border:0;background:transparent;color:var(--text);width:32px;height:28px;border-radius:99px;font-size:13px;font-weight:800;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;padding:0;flex-shrink:0}
  .play-btn:hover{background:var(--surface)}
  .play-btn.playing{color:var(--yellow)}
  .timecode{font-size:11.5px;font-weight:700;color:var(--text);font-variant-numeric:tabular-nums;white-space:nowrap}
  .tl-tools{display:flex;align-items:center;gap:2px;flex-shrink:0}
  .tl-ico{border:0;background:transparent;color:var(--muted);height:26px;min-width:26px;padding:0 6px;border-radius:7px;font-size:11px;font-weight:700;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;line-height:1}
  .tl-ico:hover{background:var(--surface);color:var(--text)}
  .tl-ico.on{color:var(--yellow)}
  [data-theme="light"] .tl-ico.on{color:#b45309}
  .tl-ico:disabled{opacity:.28;pointer-events:none}

  .nle-timeline{position:relative;width:100%;background:#111113;border:1px solid #303034;border-radius:12px;padding:6px;display:flex;align-items:stretch;gap:6px;user-select:none;-webkit-user-select:none}
  [data-theme="light"] .nle-timeline{background:#f0f2f5;border-color:var(--line)}
  .tl-rail{width:36px;flex-shrink:0;display:flex;flex-direction:column;gap:4px;padding-top:0;border-right:1px solid #303034;padding-right:4px}
  .tl-lbl{width:100%;font-size:9px;font-weight:700;color:var(--muted);display:flex;align-items:center;justify-content:center;border-radius:5px}
  .tl-lbl.h-ruler{height:30px}
  .tl-lbl.h-v1{height:58px;color:var(--text)}
  .tl-lbl.h-t1{height:38px;color:#eab308}
  .tl-lbl.h-a1{height:42px;color:#55D6A5;cursor:pointer}

  .tl-viewport{flex:1;min-width:0;overflow-x:auto;overflow-y:hidden;position:relative;scrollbar-width:thin;touch-action:pan-x}
  .tl-viewport::-webkit-scrollbar{height:4px}
  .tl-viewport::-webkit-scrollbar-thumb{background:rgba(148,163,184,.3);border-radius:4px}
  .tl-canvas{position:relative;min-width:100%;display:flex;flex-direction:column;gap:4px;padding-bottom:6px}

  .tl-ruler-bar{position:relative;height:30px;background:#151517;border-bottom:1px solid #303034;cursor:ew-resize;touch-action:none;overflow:hidden;border-radius:6px 6px 0 0}
  [data-theme="light"] .tl-ruler-bar{background:#e4e7ec;border-bottom-color:var(--line)}
  .tl-tick{position:absolute;bottom:4px;width:1px;height:6px;background:rgba(161,161,170,.45);pointer-events:none}
  .tl-tick.major{width:1px;height:11px;bottom:0;background:rgba(212,212,216,.65)}
  .tl-tick-lbl{position:absolute;top:4px;font-size:10px;font-weight:600;color:var(--muted);transform:translateX(3px);pointer-events:none;font-variant-numeric:tabular-nums;white-space:nowrap}
  .tl-marker{position:absolute;top:2px;width:10px;height:18px;transform:translateX(-5px);cursor:pointer;z-index:6;display:flex;align-items:flex-start;justify-content:center}
  .tl-marker::after{content:'';width:0;height:0;border-left:4px solid transparent;border-right:4px solid transparent;border-top:7px solid #42A5FF}

  .tl-playhead{position:absolute;top:22px;bottom:0;left:0;width:2px;background:#ffffff;pointer-events:none;z-index:12;box-shadow:0 0 8px rgba(0,0,0,.75)}
  [data-theme="light"] .tl-playhead{background:#09090b}
  .tl-playhead::before{content:'';position:absolute;top:-7px;left:-6px;width:14px;height:12px;border-radius:3px 3px 6px 6px;background:#ffffff}
  [data-theme="light"] .tl-playhead::before{background:#09090b}
  .tl-snap-line{position:absolute;top:22px;bottom:0;left:0;width:1px;border-left:1.5px dashed #42A5FF;pointer-events:none;z-index:11;display:none}
  .tl-drag-tip{position:absolute;top:28px;left:6px;z-index:20;background:rgba(13,13,15,.94);color:#42A5FF;border:1px solid rgba(66,165,255,.45);border-radius:6px;padding:2px 8px;font-size:10px;font-weight:700;pointer-events:none;display:none;white-space:nowrap;font-variant-numeric:tabular-nums}

  .tl-lane{position:relative;width:100%;overflow:visible;background:#202023;border-radius:6px}
  [data-theme="light"] .tl-lane{background:#e5e7eb}
  .tl-lane.v1{height:58px}
  .tl-lane.t1{height:38px}
  .tl-lane.a1{height:42px;cursor:pointer}

  .tl-seg{position:absolute;top:2px;bottom:2px;border-radius:6px;background-color:#315B83;background-size:auto 100%;background-repeat:repeat-x;background-position:left center;color:#ffffff;font-size:10px;font-weight:700;display:flex;align-items:flex-end;justify-content:flex-start;padding:4px 7px;white-space:nowrap;overflow:visible;cursor:pointer;box-sizing:border-box;border:1px solid rgba(255,255,255,.14)}
  .tl-seg::before{content:'';position:absolute;inset:0;border-radius:inherit;background:linear-gradient(180deg,rgba(0,0,0,.08) 35%,rgba(0,0,0,.72) 100%);pointer-events:none}
  .tl-seg > span{position:relative;z-index:1;display:block;max-width:100%;overflow:hidden;text-overflow:ellipsis;text-shadow:0 1px 3px rgba(0,0,0,.9);pointer-events:none}
  .tl-seg.active{border:2px solid #ffffff;box-shadow:0 0 0 1px rgba(0,0,0,.6);z-index:8;padding:4px 16px}
  .tl-seg.muted{opacity:.48}
  .tl-seg.muted > span{text-decoration:line-through}

  .tl-seg.card-seg{top:2px;bottom:2px;background:#87642F;color:#ffffff;border:1px solid rgba(255,255,255,.16);font-size:10.5px;font-weight:600;align-items:center;padding:0 9px;border-radius:6px}
  .tl-seg.card-seg::before{display:none}
  .tl-seg.card-seg > span{text-shadow:none}
  .tl-seg.card-seg.active{background:#A87B36;color:#ffffff;border:2px solid #ffffff;z-index:8;padding:0 16px}

  .tl-handle{position:absolute;top:-2px;bottom:-2px;width:12px;background:#ffffff;z-index:12;cursor:ew-resize;touch-action:none;display:flex;align-items:center;justify-content:center}
  .tl-handle::before{content:'';position:absolute;top:-8px;bottom:-8px;left:-11px;right:-11px;touch-action:none}
  .tl-handle::after{content:'';width:2.5px;height:14px;border-radius:2px;background:#09090b;pointer-events:none}
  .tl-handle.left{left:-2px;border-radius:5px 0 0 5px}
  .tl-handle.right{right:-2px;border-radius:0 5px 5px 0}

  .tl-aud-wave{position:absolute;top:2px;bottom:2px;left:0;border-radius:6px;background-color:#194A3D;background-image:repeating-linear-gradient(90deg,#55D6A5 0px,#55D6A5 2px,transparent 2px,transparent 5px);background-size:5px 56%;background-position:left center;background-repeat:repeat-x;display:flex;align-items:center;padding:0 10px;font-size:10.5px;font-weight:700;color:#d1fae5;white-space:nowrap;overflow:hidden;border:1px solid rgba(85,214,165,.35)}
  [data-theme="light"] .tl-aud-wave{background-color:rgba(16,185,129,.16);color:#065f46}

  .tl-edit-bar{display:none;width:100%;gap:5px;align-items:center;overflow-x:auto;scrollbar-width:none;padding:3px 0}
  .tl-edit-bar.show{display:flex}
  .tl-edit-bar::-webkit-scrollbar{display:none}
  .tl-act{flex-shrink:0;border:1px solid var(--line);background:var(--surface);color:var(--text);border-radius:8px;padding:5px 9px;font-size:10.5px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;gap:4px;white-space:nowrap}
  .tl-act.accent{background:var(--yellow);color:#090a0d;border-color:transparent}
  .tl-act.danger{color:var(--red);border-color:rgba(239,68,68,.3)}

  .sec-title{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-bottom:8px;display:flex;align-items:center;justify-content:space-between;gap:8px}
  .sec-gap{margin-top:14px;padding-top:12px;border-top:1px solid var(--line)}
  label{display:flex;align-items:center;justify-content:space-between;font-size:11.5px;color:var(--muted);margin:10px 0 4px;font-weight:500}
  label:first-child{margin-top:0}
  .val-pill{font-size:11px;font-weight:700;color:var(--text);background:var(--surface);border:1px solid var(--line);padding:1px 7px;border-radius:5px;font-variant-numeric:tabular-nums}
  input[type="text"],input[type="number"],input:not([type]),textarea,select{width:100%;background:var(--input-bg);color:var(--text);border:1px solid var(--line);border-radius:9px;padding:8px 10px;font-size:12.5px;outline:none;transition:border-color .15s}
  input:focus,textarea:focus,select:focus{border-color:rgba(245,197,24,.65)}
  textarea{resize:vertical;min-height:66px;line-height:1.4}
  input[type="range"]{-webkit-appearance:none;appearance:none;width:100%;height:4px;background:var(--surface2);border-radius:999px;outline:none;margin:7px 0}
  input[type="range"]::-webkit-slider-thumb{-webkit-appearance:none;appearance:none;width:15px;height:15px;border-radius:50%;background:var(--yellow);border:2px solid var(--card);box-shadow:0 1px 4px rgba(0,0,0,.45);cursor:pointer}
  .row{display:flex;gap:8px;align-items:center}
  .btn{border:1px solid var(--line);border-radius:9px;padding:7px 12px;font-weight:600;font-size:12px;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:6px;transition:background .12s,transform .08s;background:var(--ghost-bg);color:var(--text)}
  .btn:hover{background:var(--surface2)}
  .btn:active{transform:scale(.985)}
  .btn:disabled{opacity:.42;cursor:not-allowed}
  .btn-yellow{background:var(--yellow);color:#090a0d;border-color:transparent;font-weight:700}
  .btn-yellow:hover{background:var(--y2)}
  .btn-ghost{background:var(--ghost-bg);color:var(--text);border:1px solid var(--line)}
  .btn-red{background:rgba(239,68,68,.1);color:var(--red);border:1px solid rgba(239,68,68,.24)}
  .btn-green{background:rgba(34,197,94,.12);color:var(--green);border:1px solid rgba(34,197,94,.28)}
  .btn-sm{padding:5px 9px;font-size:11.5px;border-radius:8px}
  .media-item{position:relative;display:flex;justify-content:space-between;align-items:center;padding:8px 32px 8px 10px;background:var(--input-bg);border:1px solid var(--line);border-radius:10px;margin-bottom:7px;cursor:pointer}
  .media-item.active{border-color:var(--yellow);background:var(--active-bg)}
  .corner-del{position:absolute;top:5px;right:5px;width:19px;height:19px;border-radius:999px;border:1px solid rgba(239,68,68,.42);background:rgba(24,14,16,.92);color:#fca5a5;font-size:10px;font-weight:800;line-height:1;display:flex;align-items:center;justify-content:center;cursor:pointer;padding:0;z-index:3}
  .meta-box{margin-top:8px;padding:9px 10px;border-radius:9px;font-size:11.5px;line-height:1.45}
  .meta-ok{background:rgba(34,197,94,.09);border:1px solid rgba(34,197,94,.24);color:#86efac}
  .meta-warn{background:rgba(239,68,68,.1);border:1px solid rgba(239,68,68,.28);color:#fca5a5}
  [data-theme="light"] .meta-ok{color:#15803d}
  [data-theme="light"] .meta-warn{color:#b91c1c}
  .clip-row,.card-row{position:relative;padding:9px 32px 9px 10px;background:var(--input-bg);border:1px solid var(--line);border-radius:10px;margin-bottom:8px;font-size:12px;cursor:pointer}
  .clip-row.selected,.card-row.selected{border-color:var(--yellow);background:var(--active-bg)}
  .log-box{background:var(--log-bg);border:1px solid var(--line);border-radius:10px;padding:10px;height:150px;overflow:auto;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11px;color:var(--log-text);white-space:pre-wrap}
  .pill{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:6px;font-size:11px;font-weight:600;background:var(--pill-bg);color:var(--muted);border:1px solid var(--line);font-variant-numeric:tabular-nums}
  .dropzone{border:1.5px dashed var(--line-strong);border-radius:11px;padding:12px;text-align:center;font-size:12px;color:var(--muted);cursor:pointer;margin-bottom:10px;transition:border-color .15s,color .15s}
  .dropzone:hover{border-color:var(--yellow);color:var(--text)}
  .seg{display:grid;grid-template-columns:repeat(3,1fr);gap:3px;background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:3px;margin-bottom:10px}
  .seg button{border:none;background:transparent;color:var(--muted);padding:7px 4px;border-radius:7px;font-size:11.5px;font-weight:600;cursor:pointer}
  .seg button.active{background:var(--surface2);color:var(--text);box-shadow:0 1px 3px rgba(0,0,0,.22)}
  .swatch-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:4px}
  .swatch-btn{display:flex;align-items:center;gap:6px;padding:7px 8px;border-radius:9px;border:1px solid var(--line);background:var(--input-bg);color:var(--text);font-size:11px;font-weight:600;cursor:pointer}
  .swatch-btn:hover{border-color:var(--yellow)}
  .swatch-dot{width:14px;height:14px;border-radius:999px;border:1px solid rgba(255,255,255,.28);flex-shrink:0}
  .color-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:6px;margin-top:4px}
  .color-cell{display:flex;flex-direction:column;align-items:center;gap:4px;font-size:10px;color:var(--muted)}
  .color-cell input[type="color"]{-webkit-appearance:none;appearance:none;width:100%;height:32px;padding:2px;border-radius:10px;border:1px solid var(--line-strong);background:var(--input-bg);cursor:pointer;overflow:hidden}
  .color-cell input[type="color"]::-webkit-color-swatch-wrapper{padding:0}
  .color-cell input[type="color"]::-webkit-color-swatch{border:none;border-radius:7px}
  .chk-row{display:inline-flex;align-items:center;gap:6px;font-size:11.5px;color:var(--text);cursor:pointer;margin:0;justify-content:flex-start}
  .chk-row input{width:15px;height:15px;accent-color:var(--yellow)}
</style>
</head>
<body>
<header class="studio-bar">
  <div class="brand">
    <img class="brand-logo" src="/files/assets/logo.png" alt="Repostium">
    <span class="brand-name">Repostium Studio</span>
    <span class="badge">1080×1920 • Original Audio</span>
  </div>
  <div class="bar-actions">
    <button class="btn btn-ghost btn-sm" id="themeToggleBtn" type="button" onclick="toggleTheme()">
      <svg id="themeIcon" class="ico" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>
      <span id="themeLabel">Terang</span>
    </button>
    <button class="btn btn-red btn-sm" type="button" onclick="runCleanup()">
      <svg class="ico" viewBox="0 0 24 24"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/></svg>
      Bersihkan
    </button>
    <button class="btn btn-yellow btn-sm" id="topExportBtn" type="button" onclick="switchLeftTab('export');startRender(false)">
      <svg class="ico" viewBox="0 0 24 24"><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/></svg>
      Ekspor Video
    </button>
  </div>
</header>

<div class="nle-shell" id="mainGrid">
  <!-- PANE 1 (LEFT): MEDIA, TEKS, AUDIO, EKSPOR -->
  <div class="pane-card">
    <div class="pane-tabs">
      <button class="pane-tab active" data-ltab="media" type="button" onclick="switchLeftTab('media')">Media</button>
      <button class="pane-tab" data-ltab="text" type="button" onclick="switchLeftTab('text')">Teks</button>
      <button class="pane-tab" data-ltab="audio" type="button" onclick="switchLeftTab('audio')">Audio</button>
      <button class="pane-tab" data-ltab="export" type="button" onclick="switchLeftTab('export')">Ekspor</button>
    </div>
    <div class="pane-body">
      <section class="nle-panel active" id="lpanel-media">
        <div class="sec-title"><span>Bahan Mentah (bahan/)</span><button class="btn btn-ghost btn-sm" type="button" onclick="loadBahan()">Muat Ulang</button></div>
        <div class="dropzone" onclick="document.getElementById('fileIn').click()">
          + Pilih / Unggah Video, Foto &amp; Audio ke <b>bahan/</b>
          <input id="fileIn" type="file" multiple accept="video/*,image/*,audio/*,.mp3,.wav,.m4a,.aac,.ogg,.oga,.opus,.flac,.wma,.mka,.amr,.3gp,.aiff" style="display:none" onchange="uploadFiles(this.files)">
        </div>
        <div id="bahanList"><div class="pill">Memuat...</div></div>

        <div class="sec-gap">
          <div class="sec-title"><span>Timeline Klip</span><span style="font-weight:500;text-transform:none">Audio asli utuh</span></div>
          <label style="margin-top:0">Target Durasi Output</label>
          <select id="targetDurIn" autocomplete="off" onchange="onTargetDurChange()" style="margin-bottom:8px">
            <option value="59.5" selected>~1 Menit (59.5s — Default)</option>
            <option value="45">45 Detik</option>
            <option value="30">30 Detik</option>
            <option value="cards">Ikuti Durasi Teks Naskah (Bebas &gt;1 Menit)</option>
            <option value="orig">Ikuti Durasi Klip Video Asli</option>
            <option value="custom">Custom Durasi (Atur Detik Sendiri)</option>
          </select>
          <div id="customDurWrap" style="display:none;margin-bottom:8px">
            <label style="margin-top:0"><span>Durasi Custom (detik)</span><span class="val-pill"><span id="customDurVal">90</span>s</span></label>
            <input id="customDurIn" type="number" min="5" max="1800" step="1" value="90" oninput="onCustomDurInput()">
          </div>
          <div class="row" style="margin-bottom:8px">
            <button class="btn btn-yellow btn-sm" style="flex:1" type="button" onclick="autoFillClips('highlights')">Sorotan ~60s</button>
            <button class="btn btn-ghost btn-sm" style="flex:1" type="button" onclick="autoFillClips('continuous')">Pakai Utuh</button>
            <button class="btn btn-red btn-sm" type="button" onclick="clips=[];clipsAuto=false;renderClipsList()">✕</button>
          </div>
          <div id="clipsList" style="max-height:280px;overflow:auto"></div>
        </div>
      </section>

      <section class="nle-panel" id="lpanel-text">
        <div class="sec-title"><span>Sumber &amp; Naskah</span><span id="cardCountPill" class="pill">3 kartu</span></div>
        <label style="margin-top:0">Label Sumber (Tab Gelap)</label>
        <div class="row">
          <input id="sourceIn" value="sc/" oninput="updateLivePreview();saveDraft()">
          <button class="btn btn-ghost btn-sm" style="white-space:nowrap" type="button" onclick="detectSourceOnly()" title="Deteksi @akun dari naskah"><svg class="ico" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/></svg>Deteksi</button>
          <button class="btn btn-ghost btn-sm" type="button" onclick="document.getElementById('sourceIn').value='sc/';updateLivePreview();saveDraft()" title="Reset ke sc/">↺</button>
        </div>
        <input type="hidden" id="slugIn" value="berita_repostium">

        <label>Pilihan Font Teks (Bawaan Offline)</label>
        <select id="titleFontIn" onchange="onTitleFontChange(this.value)">
          <option value="default">Plus Jakarta Sans (Default Repostium)</option>
          <option value="steady">Steady — CapCut Style (Tebal &amp; Tegas)</option>
          <optgroup label="Headline Tebal &amp; Mencolok">
            <option value="bebas">Bebas Neue (Tinggi &amp; Ramping)</option>
            <option value="anton">Anton (Headline Utama · Sangat Tebal)</option>
            <option value="oswald">Oswald Bold (Headline Panjang / Koran)</option>
            <option value="archivo">Archivo Black (Judul Berita · Editorial)</option>
            <option value="spartan">League Spartan Bold (Breaking News)</option>
          </optgroup>
          <optgroup label="Modern &amp; Profesional">
            <option value="montserrat">Montserrat SemiBold (Subheadline Modern)</option>
            <option value="montserrat_bold">Montserrat Bold (Berita Nasional)</option>
            <option value="sora">Sora Bold (Digital &amp; Futuristik)</option>
            <option value="space">Space Grotesk Bold (Kontemporer / Tech)</option>
            <option value="barlow">Barlow Condensed Bold (Headline Panjang)</option>
            <option value="playfair">Playfair Display Bold (Majalah / Elegan)</option>
            <option value="inter">Inter Bold (Bersih &amp; Mudah Dibaca)</option>
            <option value="inter_reg">Inter Regular (Keterangan / Sumber)</option>
          </optgroup>
        </select>

        <label>Tempel Format Timestamp (00–05 DETIK...)</label>
        <div class="row" style="margin-bottom:6px">
          <button class="btn btn-ghost btn-sm" type="button" onclick="pasteRawScript()"><svg class="ico" viewBox="0 0 24 24"><rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/></svg>Tempel Clipboard</button>
          <button class="btn btn-red btn-sm" type="button" onclick="clearRawScript()">Bersihkan</button>
        </div>
        <textarea id="rawScriptIn" style="min-height:84px" placeholder="00–05 DETIK&#10;JUDUL BERITA UTAMA&#10;&#10;05–10 DETIK&#10;Keterangan pertama..."></textarea>
        <div class="row" style="margin-top:6px;margin-bottom:10px">
          <button class="btn btn-yellow btn-sm" style="flex:1" type="button" onclick="parseRawScript()">Parse Otomatis</button>
          <button class="btn btn-ghost btn-sm" type="button" onclick="softenAllCards()">Haluskan Meta</button>
        </div>

        <div class="sec-title"><span>Kartu Teks Berganti</span><button class="btn btn-ghost btn-sm" type="button" onclick="addCard()">+ Kartu</button></div>
        <div id="cardsEditor"></div>
        <div id="metaBox" class="meta-box meta-ok">✓ Semua teks kartu aman dari kata pemicu moderasi Meta.</div>
      </section>

      <section class="nle-panel" id="lpanel-audio">
        <div class="sec-title"><span>Backsound Identitas</span><span style="font-weight:500;text-transform:none">Bebas Hak Cipta</span></div>
        <label style="margin-top:0">Suasana Audio</label>
        <select id="bgmMoodIn" onchange="onBgmChange()">
          <option value="none">Tanpa Backsound (Audio Asli Murni)</option>
          <option value="berita">Berita (Tegas &amp; Informatif)</option>
          <option value="kriminal">Kriminal (Tegang &amp; Investigasi)</option>
          <option value="sedih">Sedih (Haru &amp; Empatik)</option>
          <option value="bahagia">Bahagia (Positif &amp; Hangat)</option>
          <option value="lucu">Lucu (Ceria &amp; Unik)</option>
          <option value="custom">Audio Custom (Upload / Dari bahan/)</option>
        </select>

        <label style="margin-top:12px"><span>Volume Backsound</span><span class="val-pill"><span id="bgmVolVal">22</span>%</span></label>
        <input id="bgmVolIn" type="range" min="8" max="45" step="1" value="22" oninput="onBgmVolChange()">

        <div id="bgmCustomWrap" style="display:none;margin-top:8px;padding:10px;background:var(--input-bg);border:1px solid var(--line);border-radius:10px">
          <div class="row" style="flex-wrap:wrap">
            <button class="btn btn-yellow btn-sm" type="button" onclick="document.getElementById('bgmFileIn').click()">+ Upload Audio</button>
            <input id="bgmFileIn" type="file" accept="audio/*,.mp3,.wav,.m4a,.aac,.ogg,.oga,.opus,.flac,.wma,.mka,.amr,.3gp,.3gpp,.aiff,.aif,.alac,.mp2,.ac3,.caf" style="display:none" onchange="uploadCustomBgm(this.files)">
            <select id="bgmBahanSelect" onchange="onPickBahanAudio(this.value)" style="flex:1;min-width:140px;padding:6px 8px;font-size:12px">
              <option value="">-- Pilih dari bahan/ --</option>
            </select>
            <button class="btn btn-red btn-sm" type="button" onclick="clearCustomBgm()" title="Hapus audio custom">✕</button>
          </div>
          <div id="bgmCustomName" style="font-size:11px;color:var(--muted);margin-top:6px">Mendukung MP3, WAV, M4A, AAC, OGG, OPUS, FLAC, AMR, dll.</div>
        </div>
        <audio id="bgmPreview" controls style="display:none;width:100%;height:34px;margin-top:10px"></audio>
      </section>

      <section class="nle-panel" id="lpanel-export">
        <div class="sec-title"><span>Metadata &amp; Render</span><span style="font-weight:500;text-transform:none">Output hasil/</span></div>
        <label style="margin-top:0">Judul YouTube Shorts (≤ 70 karakter)</label>
        <input id="ytTitleIn" placeholder="Otomatis dari Kartu #1 jika dikosongkan">
        <label>Hashtag</label>
        <input id="tagsIn" value="#Repostium #RepostiumMedia #BeritaTerkini #KabarDaerah">
        <label>Pinned Comment</label>
        <input id="pinIn" value="Menurut kamu bagaimana soal peristiwa ini? Tulis pendapatmu di kolom komentar.">

        <div class="row" style="margin-top:12px">
          <button class="btn btn-yellow" style="flex:1" id="renderBtn" type="button" onclick="startRender(false)"><svg class="ico" viewBox="0 0 24 24"><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/></svg>Ekspor ke hasil/ (Tahan QC)</button>
          <button class="btn btn-green btn-sm" id="renderCleanBtn" type="button" onclick="startRender(true)">+ Auto-Bersih</button>
        </div>
        <div style="margin-top:10px">
          <div class="log-box" id="logBox">Siap merender video Repostium (audio asli utuh + banner statis)...</div>
        </div>

        <div id="resultCard" style="display:none;margin-top:12px;padding-top:12px;border-top:1px solid var(--line)">
          <div class="sec-title"><span>Hasil Akhir &amp; QC</span><button class="btn btn-green btn-sm" type="button" onclick="runCleanup()">✓ Lulus QC &amp; Bersihkan</button></div>
          <div class="row" style="align-items:flex-start;flex-wrap:wrap">
            <video id="resVideo" controls style="width:150px;border-radius:10px;border:1px solid var(--line)"></video>
            <div style="flex:1;min-width:150px">
              <label style="margin-top:0">QC Contact Sheet</label>
              <a id="qcLink" target="_blank"><img id="qcImg" style="width:100%;border-radius:8px;border:1px solid var(--line)"></a>
            </div>
          </div>
          <label>Paket Metadata Upload</label>
          <textarea id="resMeta" style="min-height:105px;font-size:11.5px"></textarea>
        </div>
      </section>
    </div>
  </div>

  <!-- PANE 2 (CENTER): DEDICATED 9:16 MONITOR + TIMELINE -->
  <div class="nle-center" id="centerStagePane">
    <div class="stage-toolbar">
      <div class="snap-group">
        <button id="btnPosTop" type="button" onclick="setBoxPreset('top')">Atas</button>
        <button id="btnPosMid" type="button" onclick="setBoxPreset('mid')">Tengah</button>
        <button id="btnPosBottom" class="active" type="button" onclick="setBoxPreset('bottom')">Bawah</button>
      </div>
      <div class="row" style="gap:6px">
        <span id="totalClipDur" class="pill">0.0s</span>
        <span class="pill" id="posPill">Bawah (Default)</span>
      </div>
    </div>

    <div id="stageWrap" class="stage-viewport">
      <img id="stageBgBlurImg" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transform:scale(1.12);display:none;pointer-events:none">
      <img id="stageBgImg" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:none;pointer-events:none">
      <video id="stageBgBlurVid" playsinline webkit-playsinline muted preload="auto" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transform:scale(1.12);display:none;pointer-events:none"></video>
      <video id="stageVideo" playsinline webkit-playsinline preload="auto" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:none;pointer-events:none"></video>
      <div id="stageEmptyHint" style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;color:#667085;font-size:11px;text-align:center;padding:16px;pointer-events:none">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="3" y="3" width="18" height="18" rx="3"/><path d="m10 8 6 4-6 4V8Z"/></svg>
        <span>Monitor 9:16<br>Pilih media di panel Media</span>
      </div>
      <div id="dragBox" style="position:absolute;left:50%;top:50%;width:100%;height:100%;transform:translate(-50%,-50%);transform-origin:center center;overflow:hidden;cursor:grab;touch-action:none;user-select:none">
        <div class="tpl-canvas" id="tplCanvas">
          <img class="tpl-bg" id="tplBgImg" src="/files/assets/repostium_textbox.png" alt="" draggable="false">
          <div class="tpl-tab-box" id="tplTabBox"><span id="prevSource">sc/</span></div>
          <div class="tpl-title-box" id="tplTitleBox"><span id="prevTitle">JUDUL UTAMA BERITA REPOSTIUM DI SINI</span></div>
          <canvas id="tplCustomCanvas" width="1080" height="520" style="position:absolute;inset:0;width:1080px;height:520px;display:none;pointer-events:none"></canvas>
        </div>
      </div>
    </div>

    <div id="frameScrubWrap" style="display:none;width:100%">
      <label style="margin-top:0"><span>Cek Frame Background</span><span class="val-pill"><span id="scrubVal">0.0</span>s</span></label>
      <input type="range" id="scrubRange" min="0" max="10" step="0.5" value="0" oninput="onScrub()">
    </div>

    <div class="row" style="width:100%;justify-content:space-between;gap:6px">
      <div class="row" style="gap:6px">
        <button class="tl-ico" type="button" onclick="stepFrame(-1)" title="Frame Sebelumnya (←)">⏮</button>
        <button class="play-btn" id="tlPlayBtn" type="button" onclick="toggleTimelinePlay()" title="Putar / Jeda Preview (Space)">▶</button>
        <button class="tl-ico" type="button" onclick="stepFrame(1)" title="Frame Berikutnya (→)">⏭</button>
        <span class="timecode" id="playheadTimeLbl">00:00.0 / 00:00.0</span>
      </div>
      <div class="tl-tools">
        <button class="tl-ico" id="tlUndoBtn" type="button" onclick="undoTimeline()" title="Undo" disabled>↩</button>
        <button class="tl-ico" id="tlRedoBtn" type="button" onclick="redoTimeline()" title="Redo" disabled>↪</button>
        <button class="tl-ico" type="button" onclick="zoomTimeline(0.75)" title="Zoom Out">−</button>
        <button class="tl-ico" type="button" onclick="zoomTimeline(1.35)" title="Zoom In">+</button>
        <button class="tl-ico" type="button" onclick="fitTimelineZoom()" title="Fit Timeline">Fit</button>
        <button class="tl-ico on" id="tlSnapBtn" type="button" onclick="toggleTimelineSnap()" title="Magnetic Snap">🧲</button>
        <button class="tl-ico" id="tlMarkerBtn" type="button" onclick="toggleTimelineMarker()" title="Tambah/Hapus Marker">🚩</button>
      </div>
    </div>

    <div class="nle-timeline" id="nleTimeline" aria-label="Timeline Multi-Track Pro">
      <div class="tl-rail">
        <span class="tl-lbl h-ruler">⏱</span>
        <span class="tl-lbl h-v1">V1</span>
        <span class="tl-lbl h-t1">T1</span>
        <span class="tl-lbl h-a1" onclick="switchLeftTab('audio')" title="Pengaturan Audio & BGM">A1</span>
      </div>
      <div class="tl-viewport" id="tlViewport">
        <div class="tl-canvas" id="tlCanvas">
          <div class="tl-ruler-bar" id="tlRulerBar" title="Geser atau klik untuk pindah posisi playhead"></div>
          <div class="tl-lane v1" id="tlVideoTrack"></div>
          <div class="tl-lane t1" id="tlTextTrack"></div>
          <div class="tl-lane a1" id="tlAudioTrack" onclick="switchLeftTab('audio')"></div>
          <div class="tl-snap-line" id="tlSnapLine"></div>
          <div class="tl-playhead" id="tlPlayheadLine"></div>
          <div class="tl-drag-tip" id="tlDragTip"></div>
        </div>
      </div>
    </div>

    <div class="tl-edit-bar" id="tlEditBar"></div>
  </div>

  <!-- PANE 3 (RIGHT): INSPECTOR (FRAME & POSISI | BANNER & BRAND) -->
  <div class="pane-card" id="boxPosCard">
    <div class="pane-tabs two">
      <button class="pane-tab active" data-rtab="frame" type="button" onclick="switchRightTab('frame')">Frame &amp; Posisi</button>
      <button class="pane-tab" data-rtab="banner" type="button" onclick="switchRightTab('banner')">Banner &amp; Brand</button>
    </div>
    <div class="pane-body">
      <section class="nle-panel active" id="rpanel-frame">
        <div class="sec-title"><span>Crop, Zoom &amp; Blur Video</span><span class="pill" id="vidEditScopePill">Default</span></div>
        <div class="row" style="margin-bottom:8px">
          <button class="btn btn-yellow btn-sm" id="btnFitFill" style="flex:1" type="button" onclick="setVideoFitMode('fill')">Fill 9:16</button>
          <button class="btn btn-ghost btn-sm" id="btnFitContain" style="flex:1" type="button" onclick="setVideoFitMode('fit')">Fit + Blur (CapCut)</button>
        </div>
        <label><span>Zoom Video</span><span class="val-pill"><span id="vidZoomVal">100</span>%</span></label>
        <input id="vidZoomIn" type="range" min="50" max="250" step="2" value="100" oninput="onVideoEditSlider()">
        <div class="row">
          <div style="flex:1">
            <label><span>Crop X</span><span class="val-pill"><span id="vidPanXVal">0</span>%</span></label>
            <input id="vidPanXIn" type="range" min="-50" max="50" step="1" value="0" oninput="onVideoEditSlider()">
          </div>
          <div style="flex:1">
            <label><span>Crop Y</span><span class="val-pill"><span id="vidPanYVal">0</span>%</span></label>
            <input id="vidPanYIn" type="range" min="-50" max="50" step="1" value="0" oninput="onVideoEditSlider()">
          </div>
        </div>
        <label><span>Background Blur</span><span class="val-pill"><span id="vidBlurVal">65</span>%</span></label>
        <input id="vidBlurIn" type="range" min="0" max="100" step="2" value="65" oninput="onVideoEditSlider()">
        <div class="row" style="margin-top:8px">
          <button class="btn btn-ghost btn-sm" type="button" onclick="resetVideoEdit()">Reset Frame</button>
          <button class="btn btn-ghost btn-sm" style="flex:1" type="button" onclick="applyVideoEditToAll()">Terapkan ke Semua</button>
        </div>

        <div class="sec-gap">
          <div class="sec-title"><span>Posisi &amp; Ukuran Textbox</span><span style="font-weight:500;text-transform:none">Atau seret</span></div>
          <label style="margin-top:0"><span>Posisi Vertikal</span><span class="val-pill"><span id="boxYVal">86</span>%</span></label>
          <input id="boxYIn" type="range" min="14" max="87" step="0.5" value="86.5" oninput="onPosSlider()">
          <div class="row">
            <div style="flex:1">
              <label><span>Kiri / Kanan</span><span class="val-pill"><span id="boxXVal">0</span>%</span></label>
              <input id="boxXIn" type="range" min="-25" max="25" step="1" value="0" oninput="onPosSlider()">
            </div>
            <div style="flex:1">
              <label><span>Ukuran</span><span class="val-pill"><span id="boxScaleVal">100</span>%</span></label>
              <input id="boxScaleIn" type="range" min="65" max="105" step="1" value="100" oninput="onPosSlider()">
            </div>
          </div>
        </div>
      </section>

      <section class="nle-panel" id="rpanel-banner">
        <div class="sec-title"><span>Gaya, Warna &amp; Branding</span><span class="pill" id="banModePill">Resmi</span></div>
        <div class="seg">
          <button id="banModeOfficial" class="active" type="button" onclick="setBannerMode('official')">Resmi</button>
          <button id="banModeBuilder" type="button" onclick="setBannerMode('builder')">Custom</button>
          <button id="banModePng" type="button" onclick="setBannerMode('custom_png')">Upload PNG</button>
        </div>

        <div id="bannerBuilderWrap" style="display:none">
          <label style="margin-top:2px">Preset Warna Cepat</label>
          <div class="swatch-grid">
            <button class="swatch-btn" type="button" onclick="applyBannerThemePreset('repostium')"><span class="swatch-dot" style="background:#FED815"></span>Kuning</button>
            <button class="swatch-btn" type="button" onclick="applyBannerThemePreset('breaking')"><span class="swatch-dot" style="background:#DC2626"></span>Breaking</button>
            <button class="swatch-btn" type="button" onclick="applyBannerThemePreset('blue')"><span class="swatch-dot" style="background:#1D4ED8"></span>Biru</button>
            <button class="swatch-btn" type="button" onclick="applyBannerThemePreset('dark')"><span class="swatch-dot" style="background:#141821"></span>Gelap</button>
            <button class="swatch-btn" type="button" onclick="applyBannerThemePreset('white')"><span class="swatch-dot" style="background:#F8FAFC"></span>Putih</button>
            <button class="swatch-btn" type="button" onclick="applyBannerThemePreset('green')"><span class="swatch-dot" style="background:#047857"></span>Hijau</button>
          </div>

          <label>Bentuk Banner</label>
          <select id="banShapeIn" onchange="onBannerInput()">
            <option value="classic">Classic Repostium</option>
            <option value="rounded">Rounded Modern</option>
            <option value="breaking">Breaking News TV</option>
            <option value="minimal">Minimal Glass</option>
            <option value="pill_ribbon">Pill Ribbon</option>
          </select>

          <label>Warna Kustom</label>
          <div class="color-grid">
            <div class="color-cell"><input type="color" id="banBgIn" value="#FED815" oninput="onBannerInput()"><span>Kotak</span></div>
            <div class="color-cell"><input type="color" id="banTextIn" value="#0B0D11" oninput="onBannerInput()"><span>Teks</span></div>
            <div class="color-cell"><input type="color" id="banAccentIn" value="#11141B" oninput="onBannerInput()"><span>Aksen</span></div>
            <div class="color-cell"><input type="color" id="banTabBgIn" value="#0E1117" oninput="onBannerInput()"><span>Tab</span></div>
            <div class="color-cell"><input type="color" id="banTabTextIn" value="#FFFFFF" oninput="onBannerInput()"><span>Label</span></div>
          </div>

          <div class="row">
            <div style="flex:1">
              <label><span>Sudut</span><span class="val-pill"><span id="banRadVal">24</span>px</span></label>
              <input type="range" id="banRadIn" min="0" max="48" step="2" value="24" oninput="onBannerInput()">
            </div>
            <div style="flex:1">
              <label><span>Opacity</span><span class="val-pill"><span id="banOpVal">100</span>%</span></label>
              <input type="range" id="banOpIn" min="35" max="100" step="5" value="100" oninput="onBannerInput()">
            </div>
          </div>
        </div>

        <div id="bannerPngWrap" style="display:none">
          <label style="margin-top:2px">Template PNG / Desain Sendiri</label>
          <input type="file" id="banTplFileIn" accept="image/*" style="display:none" onchange="uploadBannerAsset(this.files,'template')">
          <div class="row">
            <button class="btn btn-yellow btn-sm" style="flex:1" type="button" onclick="document.getElementById('banTplFileIn').click()">Pilih PNG / Gambar</button>
            <button class="btn btn-red btn-sm" type="button" onclick="clearBannerTemplate()">✕</button>
          </div>
          <div id="banTplName" style="font-size:11px;color:var(--muted);margin-top:5px">Disarankan PNG transparan 1080×1920 atau strip 1080×520.</div>
        </div>

        <div id="bannerBrandWrap" style="display:none;margin-top:8px;padding-top:8px;border-top:1px solid var(--line)">
          <div class="row" style="justify-content:space-between">
            <label class="chk-row"><input type="checkbox" id="banShowSrcIn" checked onchange="onBannerInput()"> Tab Sumber</label>
            <label class="chk-row"><input type="checkbox" id="banShowBrandIn" checked onchange="onBannerInput()"> Footer Brand</label>
          </div>
          <label>Nama / Handle Branding</label>
          <input id="banBrandTextIn" value="@repostium.id" placeholder="@media_kamu atau kosongkan" oninput="onBannerInput()">
          <label>Logo Kecil di Banner (Opsional)</label>
          <input type="file" id="banLogoFileIn" accept="image/*" style="display:none" onchange="uploadBannerAsset(this.files,'logo')">
          <div class="row">
            <button class="btn btn-ghost btn-sm" type="button" onclick="useAppLogoInBanner()">Logo App</button>
            <button class="btn btn-ghost btn-sm" style="flex:1" type="button" onclick="document.getElementById('banLogoFileIn').click()">Upload Logo</button>
            <button class="btn btn-red btn-sm" type="button" onclick="clearBannerLogo()">✕</button>
          </div>
          <div id="banLogoName" style="font-size:11px;color:var(--muted);margin-top:4px">Tanpa logo tambahan.</div>

          <label><span>Geser Teks Vertikal</span><span class="val-pill"><span id="banTextYOffVal">0</span>px</span></label>
          <input type="range" id="banTextYOffIn" min="-60" max="60" step="2" value="0" oninput="onBannerInput()">

          <label>Preset Brand Tersimpan</label>
          <div class="row">
            <select id="banPresetSel" style="flex:1" onchange="applySavedBannerPreset(this.value)"><option value="">-- Pilih Preset --</option></select>
            <button class="btn btn-ghost btn-sm" type="button" onclick="saveBannerPreset()">Simpan</button>
            <button class="btn btn-red btn-sm" type="button" onclick="deleteBannerPreset()">✕</button>
          </div>
        </div>
      </section>
    </div>
  </div>
</div>

<script>
function switchLeftTab(tab) {
  document.querySelectorAll('[data-ltab]').forEach(b => b.classList.toggle('active', b.dataset.ltab === tab));
  document.querySelectorAll('[id^="lpanel-"]').forEach(p => p.classList.toggle('active', p.id === 'lpanel-' + tab));
}

function switchRightTab(tab) {
  document.querySelectorAll('[data-rtab]').forEach(b => b.classList.toggle('active', b.dataset.rtab === tab));
  document.querySelectorAll('[id^="rpanel-"]').forEach(p => p.classList.toggle('active', p.id === 'rpanel-' + tab));
}

let bahan = [];
let activeMedia = null;
let clips = [];
let clipsAuto = false;
let lastAutoMode = 'highlights';
let selectedCardIdx = 0;
let boxX = 0.0;
let boxY = 0.864583;
let boxScale = 1.0;
let bgmCustomSrc = '';
let bgmCustomName = '';
let bgmCustomUrl = '';
let boxDragging = false, dragStartX = 0, dragStartY = 0, origBoxX = 0, origBoxY = 0;
let cards = [
  { text: 'JUDUL UTAMA BERITA REPOSTIUM DI SINI', dur: 5.0 },
  { text: 'KETERANGAN LOKASI & KRONOLOGI KEJADIAN BERGANTI DI KOTAK KUNING STATIS INI.', dur: 5.0 },
  { text: 'MENURUT KAMU BAGAIMANA SOAL PERISTIWA INI? TULIS PENDAPATMU DI KOLOM KOMENTAR!', dur: 5.0 },
];

function renderCardsEditor() {
  const wrap = document.getElementById('cardsEditor');
  document.getElementById('cardCountPill').textContent = `${cards.length} kartu`;
  wrap.innerHTML = cards.map((c, i) => `
    <div class="card-row ${i === selectedCardIdx ? 'selected' : ''}" onclick="selectedCardIdx=${i};updateLivePreview();if(typeof renderNleTimeline==='function')renderNleTimeline()">
      <div class="row" style="justify-content:space-between;margin-bottom:5px">
        <b style="font-size:12px">${i === 0 ? 'Kartu #1 · Judul' : 'Kartu #' + (i+1)}</b>
        <div class="row">
          <span style="font-size:11px;color:var(--muted)">Durasi(s):</span>
          <input type="number" step="0.5" value="${c.dur}" style="width:60px;padding:3px 6px;font-size:12px" oninput="cards[${i}].dur=parseFloat(this.value)||5;if(clipsAuto)autoFillClips(lastAutoMode);else renderClipsList()">
          ${cards.length > 1 ? `<button class="btn btn-red btn-sm" style="padding:2px 7px" onclick="event.stopPropagation();cards.splice(${i},1);selectedCardIdx=Math.min(selectedCardIdx,cards.length-1);renderCardsEditor();checkMetaLive()">✕</button>` : ''}
        </div>
      </div>
      <textarea oninput="onCardEdit(${i}, this.value)">${c.text}</textarea>
    </div>
  `).join('');
  updateLivePreview();
  if (typeof renderClipsList === 'function') renderClipsList();
  if (typeof renderNleTimeline === 'function') renderNleTimeline();
  if (typeof saveDraft === 'function') saveDraft();
}

function addCard() {
  cards.push({ text: '', dur: 5.0 });
  selectedCardIdx = cards.length - 1;
  renderCardsEditor();
}

async function pasteRawScript() {
  if (!navigator.clipboard || !navigator.clipboard.readText) {
    return alert('Browser memblokir akses clipboard otomatis. Tempel manual ke kotak teks (Ctrl+V / Tempel).');
  }
  try {
    const txt = await navigator.clipboard.readText();
    if (!txt || !txt.trim()) return alert('Clipboard kosong atau belum ada teks yang disalin.');
    const el = document.getElementById('rawScriptIn');
    el.value = txt;
    saveDraft();
    el.focus();
  } catch (e) {
    alert('Izin clipboard ditolak browser. Tempel manual ke kotak teks (Ctrl+V / Tempel).');
  }
}

function clearRawScript() {
  const el = document.getElementById('rawScriptIn');
  el.value = '';
  saveDraft();
  el.focus();
}

async function parseRawScript() {
  const raw = document.getElementById('rawScriptIn').value.trim();
  if (!raw) return alert('Tempel teks format 00–05 DETIK dulu di kotak atas.');
  const res = await fetch('/api/parse-script', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ raw_text: raw }),
  });
  const d = await res.json();
  if (!d.cards || !d.cards.length) return alert('Gagal mem-parse kartu teks.');
  cards = d.cards.map(c => ({ text: c.text, dur: c.dur }));
  document.getElementById('slugIn').value = d.slug;
  document.getElementById('ytTitleIn').value = (d.title || '').slice(0, 70);
  selectedCardIdx = 0;
  if (clipsAuto) autoFillClips(lastAutoMode);
  renderCardsEditor();
  checkMetaLive();
  saveDraft();
}

async function detectSourceOnly() {
  const raw = (document.getElementById('rawScriptIn').value + '\n' + cards.map(c => c.text).join('\n')).trim();
  if (!raw) return alert('Isi naskah/kartu dulu untuk mendeteksi akun sumber.');
  const res = await fetch('/api/detect-source', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ raw_text: raw }),
  });
  const d = await res.json();
  document.getElementById('sourceIn').value = (d.source || 'sc/').toLowerCase();
  updateLivePreview();
  saveDraft();
}

function onCardEdit(i, val) {
  cards[i].text = val;
  selectedCardIdx = i;
  if (i === 0) {
    document.getElementById('slugIn').value = val.toLowerCase().replace(/[^a-z0-9]+/g,'_').replace(/^_|_$/g,'').slice(0,36) || 'berita_repostium';
  }
  updateLivePreview();
  checkMetaLive();
}

function syncTemplateScale() {
  const stage = document.getElementById('stageWrap');
  const cvs = document.getElementById('tplCanvas');
  if (!stage || !cvs) return;
  const w = stage.clientWidth || 240;
  cvs.style.transform = `scale(${(w / 1080).toFixed(5)})`;
}

const BANNER_PRESETS = {
  repostium: { bgColor:'#FED815', textColor:'#0B0D11', accentColor:'#11141B', tabBgColor:'#0E1117', tabTextColor:'#FFFFFF' },
  breaking:  { bgColor:'#DC2626', textColor:'#FFFFFF', accentColor:'#FACC15', tabBgColor:'#111318', tabTextColor:'#FFFFFF' },
  blue:      { bgColor:'#1D4ED8', textColor:'#FFFFFF', accentColor:'#38BDF8', tabBgColor:'#0F172A', tabTextColor:'#FFFFFF' },
  dark:      { bgColor:'#141821', textColor:'#F8FAFC', accentColor:'#FACC15', tabBgColor:'#FACC15', tabTextColor:'#0B0D11' },
  white:     { bgColor:'#F8FAFC', textColor:'#0F172A', accentColor:'#E11D48', tabBgColor:'#0F172A', tabTextColor:'#FFFFFF' },
  green:     { bgColor:'#047857', textColor:'#FFFFFF', accentColor:'#A7F3D0', tabBgColor:'#064E3B', tabTextColor:'#FFFFFF' },
};

const FONT_CATALOG = {
  default:         { css: '"RepostiumTitle","Plus Jakarta Sans",sans-serif', weight: '800' },
  steady:          { css: '"FontSteady",sans-serif', weight: '900' },
  bebas:           { css: '"FontBebas",sans-serif', weight: '400' },
  anton:           { css: '"FontAnton",sans-serif', weight: '400' },
  oswald:          { css: '"FontOswald",sans-serif', weight: '700' },
  archivo:         { css: '"FontArchivo",sans-serif', weight: '400' },
  spartan:         { css: '"FontSpartan",sans-serif', weight: '700' },
  montserrat:      { css: '"FontMontserrat",sans-serif', weight: '600' },
  montserrat_bold: { css: '"FontMontserratBold",sans-serif', weight: '700' },
  sora:            { css: '"FontSora",sans-serif', weight: '700' },
  space:           { css: '"FontSpace",sans-serif', weight: '700' },
  barlow:          { css: '"FontBarlow",sans-serif', weight: '700' },
  playfair:        { css: '"FontPlayfair",serif', weight: '700' },
  inter:           { css: '"FontInter",sans-serif', weight: '700' },
  inter_reg:       { css: '"FontInterReg",sans-serif', weight: '400' },
};

function getActiveFontSpec() {
  const key = (bannerCfg && bannerCfg.fontFamily) || 'default';
  return FONT_CATALOG[key] || FONT_CATALOG.default;
}

function onTitleFontChange(val) {
  bannerCfg.fontFamily = val || 'default';
  updateLivePreview();
  saveDraft();
}

let bannerCfg = {
  mode: 'official',
  shape: 'classic',
  bgColor: '#FED815',
  textColor: '#0B0D11',
  accentColor: '#11141B',
  tabBgColor: '#0E1117',
  tabTextColor: '#FFFFFF',
  opacity: 1.0,
  cornerRadius: 24,
  brandText: '@repostium.id',
  fontFamily: 'default',
  showBrand: true,
  showSourceTab: true,
  brandLogo: '',
  brandLogoName: '',
  brandLogoUrl: '',
  customTemplate: '',
  customTemplateName: '',
  customTemplateUrl: '',
  textYOffset: 0,
};
const _bannerImgCache = {};

function getCachedBannerImg(src) {
  if (!src) return null;
  if (_bannerImgCache[src] && _bannerImgCache[src].complete) return _bannerImgCache[src];
  if (!_bannerImgCache[src]) {
    const im = new Image();
    im.onload = () => updateLivePreview();
    im.src = src;
    _bannerImgCache[src] = im;
  }
  return _bannerImgCache[src].complete ? _bannerImgCache[src] : null;
}

function hexToRgbaStr(hex, alpha = 1.0, fb = '#FED815') {
  let s = String(hex || fb).trim().replace('#', '');
  if (s.length === 3) s = s.split('').map(c => c + c).join('');
  if (s.length !== 6) s = fb.replace('#', '');
  const r = parseInt(s.slice(0, 2), 16) || 0;
  const g = parseInt(s.slice(2, 4), 16) || 0;
  const b = parseInt(s.slice(4, 6), 16) || 0;
  return `rgba(${r},${g},${b},${Math.max(0, Math.min(1, alpha)).toFixed(3)})`;
}

function rrectPath(ctx, x, y, w, h, r) {
  const rad = Math.max(0, Math.min(r, w / 2, h / 2));
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.arcTo(x + w, y, x + w, y + h, rad);
  ctx.arcTo(x + w, y + h, x, y + h, rad);
  ctx.arcTo(x, y + h, x, y, rad);
  ctx.arcTo(x, y, x + w, y, rad);
  ctx.closePath();
}

function drawCanvasBrand(ctx, txt, color, cy, logoImg, fontSize = 26, alignRightX = null) {
  const t = String(txt || '').trim();
  if (!t && !logoImg) return;
  ctx.font = `700 ${fontSize}px "RepostiumLabel","Noto Sans",sans-serif`;
  const tw = t ? ctx.measureText(t).width : 0;
  const lsz = logoImg ? 34 : 0;
  const gap = (logoImg && t) ? 10 : 0;
  const totalW = lsz + gap + tw;
  const startX = alignRightX !== null ? (alignRightX - totalW) : ((1080 - totalW) / 2);
  if (logoImg) {
    ctx.save();
    ctx.beginPath();
    ctx.arc(startX + lsz / 2, cy, lsz / 2, 0, Math.PI * 2);
    ctx.clip();
    ctx.drawImage(logoImg, startX, cy - lsz / 2, lsz, lsz);
    ctx.restore();
  }
  if (t) {
    ctx.fillStyle = color;
    ctx.textBaseline = 'middle';
    ctx.textAlign = 'left';
    ctx.fillText(t, startX + lsz + gap, cy);
  }
}

function drawCanvasSourceLabel(ctx, srcRaw, color, x1, x2, y1, y2) {
  let s = String(srcRaw || '').trim();
  if (!s) return;
  const maxW = x2 - x1;
  let sz = 16;
  for (; sz >= 9; sz -= 1) {
    ctx.font = `700 ${sz}px "RepostiumLabel","Noto Sans",sans-serif`;
    if (ctx.measureText(s).width <= maxW) break;
  }
  while (ctx.measureText(s).width > maxW && s.length > 4) s = s.slice(0, -2) + '…';
  ctx.fillStyle = color;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(s, (x1 + x2) / 2, (y1 + y2) / 2);
}

function drawCustomBannerPreview() {
  const cvs = document.getElementById('tplCustomCanvas');
  if (!cvs) return;
  const mode = bannerCfg.mode;
  const shape = bannerCfg.shape || 'classic';
  const tplImg = (mode === 'custom_png' && bannerCfg.customTemplateUrl) ? getCachedBannerImg(bannerCfg.customTemplateUrl) : null;
  const fullFrame = (mode === 'custom_png' && tplImg && Math.abs((tplImg.height / Math.max(1, tplImg.width)) - (1920 / 1080)) < 0.22);
  const cvsH = fullFrame ? 1920 : 520;
  const yOff = fullFrame ? 1400 : 0;
  if (cvs.height !== cvsH) {
    cvs.height = cvsH;
    cvs.style.height = cvsH + 'px';
  }
  const ctx = cvs.getContext('2d');
  ctx.clearRect(0, 0, 1080, cvsH);

  const src = document.getElementById('sourceIn').value.trim() || 'sc/';
  const cur = cards[selectedCardIdx] || cards[0] || { text: '' };
  const titleUp = (cur.text || 'TEKS KETERANGAN REPOSTIUM').trim().toUpperCase();
  const op = Math.max(0.35, Math.min(1.0, Number(bannerCfg.opacity) || 1.0));
  const rad = Math.max(0, Math.min(48, Number(bannerCfg.cornerRadius ?? 24)));
  const bg = hexToRgbaStr(bannerCfg.bgColor, op, '#FED815');
  const txtCol = hexToRgbaStr(bannerCfg.textColor, 1.0, '#0B0D11');
  const accCol = hexToRgbaStr(bannerCfg.accentColor, 1.0, '#11141B');
  const tabBg = hexToRgbaStr(bannerCfg.tabBgColor, 1.0, '#0E1117');
  const tabTxt = hexToRgbaStr(bannerCfg.tabTextColor, 1.0, '#FFFFFF');
  const shadow = `rgba(0,0,0,${(0.35 * op).toFixed(3)})`;
  const logoSrc = bannerCfg.brandLogo === 'assets/logo.png' ? '/files/assets/logo.png' : (bannerCfg.brandLogoUrl || '');
  const logoImg = (bannerCfg.showBrand && logoSrc) ? getCachedBannerImg(logoSrc) : null;

  if (mode === 'builder') {
    const hasSrc = bannerCfg.showSourceTab && !!src;
    const hasBrand = bannerCfg.showBrand && (!!String(bannerCfg.brandText || '').trim() || !!logoImg);
    if (shape === 'minimal') {
      ctx.fillStyle = shadow; rrectPath(ctx, 62, 86, 968, 358, rad); ctx.fill();
      ctx.fillStyle = bg; rrectPath(ctx, 56, 78, 968, 360, rad); ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.28)'; ctx.lineWidth = 2; ctx.stroke();
      if (hasSrc) {
        ctx.fillStyle = tabBg; rrectPath(ctx, 88, 90, 162, 36, 14); ctx.fill();
        ctx.fillStyle = accCol; ctx.beginPath(); ctx.arc(106, 108, 6, 0, Math.PI * 2); ctx.fill();
        drawCanvasSourceLabel(ctx, src, tabTxt, 118, 242, 90, 126);
      }
      if (hasBrand) drawCanvasBrand(ctx, bannerCfg.brandText, hexToRgbaStr(bannerCfg.textColor, 0.82), 396, logoImg, 22);
    } else if (shape === 'breaking') {
      const rb = Math.min(10, rad);
      ctx.fillStyle = shadow; rrectPath(ctx, 46, 56, 1000, 420, rb); ctx.fill();
      ctx.fillStyle = bg; rrectPath(ctx, 40, 50, 1000, 420, rb); ctx.fill();
      ctx.fillStyle = accCol; ctx.fillRect(40, 50, 1000, 12); ctx.fillRect(40, 50, 16, 420);
      if (hasSrc) {
        ctx.fillStyle = tabBg; rrectPath(ctx, 84, 70, 168, 36, 6); ctx.fill();
        ctx.fillStyle = accCol; ctx.beginPath(); ctx.arc(104, 88, 6, 0, Math.PI * 2); ctx.fill();
        drawCanvasSourceLabel(ctx, src, tabTxt, 116, 244, 70, 106);
      }
      if (hasBrand) {
        ctx.strokeStyle = hexToRgbaStr(bannerCfg.textColor, 0.28); ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(88, 366); ctx.lineTo(992, 366); ctx.stroke();
        drawCanvasBrand(ctx, bannerCfg.brandText, txtCol, 416, logoImg, 25);
      }
    } else if (shape === 'pill_ribbon') {
      ctx.fillStyle = shadow; rrectPath(ctx, 46, 98, 1000, 368, rad); ctx.fill();
      ctx.fillStyle = bg; rrectPath(ctx, 40, 92, 1000, 368, rad); ctx.fill();
      ctx.strokeStyle = hexToRgbaStr(bannerCfg.accentColor, 0.55); ctx.lineWidth = 3; ctx.stroke();
      ctx.fillStyle = tabBg; rrectPath(ctx, 80, 48, 920, 56, 28); ctx.fill();
      if (hasSrc) {
        ctx.fillStyle = accCol; ctx.beginPath(); ctx.arc(108, 76, 6, 0, Math.PI * 2); ctx.fill();
        drawCanvasSourceLabel(ctx, src, tabTxt, 122, 320, 56, 96);
      }
      if (hasBrand) drawCanvasBrand(ctx, bannerCfg.brandText, tabTxt, 76, logoImg, 22, 968);
    } else if (shape === 'rounded') {
      ctx.fillStyle = shadow; rrectPath(ctx, 46, 58, 1000, 418, rad); ctx.fill();
      ctx.fillStyle = bg; rrectPath(ctx, 40, 50, 1000, 420, rad); ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.22)'; ctx.lineWidth = 2; ctx.stroke();
      if (hasSrc) {
        ctx.fillStyle = tabBg; rrectPath(ctx, 86, 62, 164, 36, 18); ctx.fill();
        ctx.fillStyle = accCol; ctx.beginPath(); ctx.arc(106, 80, 6, 0, Math.PI * 2); ctx.fill();
        drawCanvasSourceLabel(ctx, src, tabTxt, 118, 242, 62, 98);
      }
      if (hasBrand) {
        ctx.strokeStyle = hexToRgbaStr(bannerCfg.textColor, 0.26); ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(88, 364); ctx.lineTo(992, 364); ctx.stroke();
        drawCanvasBrand(ctx, bannerCfg.brandText, txtCol, 414, logoImg, 25);
      }
    } else {
      ctx.fillStyle = shadow; rrectPath(ctx, 46, 70, 999, 409, rad); ctx.fill();
      ctx.fillStyle = bg; rrectPath(ctx, 40, 62, 999, 411, rad); ctx.fill();
      ctx.strokeStyle = accCol; ctx.lineWidth = 3; ctx.stroke();
      if (hasSrc) {
        ctx.fillStyle = tabBg; rrectPath(ctx, 86, 54, 162, 44, 16); ctx.fill();
        ctx.fillStyle = accCol; ctx.beginPath(); ctx.arc(106, 76, 6, 0, Math.PI * 2); ctx.fill();
        drawCanvasSourceLabel(ctx, src, tabTxt, 118, 240, 54, 98);
      }
      ctx.strokeStyle = accCol; ctx.lineWidth = 5;
      [948, 968, 988].forEach(sx => { ctx.beginPath(); ctx.moveTo(sx, 92); ctx.lineTo(sx + 12, 74); ctx.stroke(); });
      if (hasBrand) {
        ctx.strokeStyle = hexToRgbaStr(bannerCfg.accentColor, 0.47); ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(88, 363); ctx.lineTo(992, 363); ctx.stroke();
        drawCanvasBrand(ctx, bannerCfg.brandText, txtCol, 412, logoImg, 26);
      }
    }
  } else if (mode === 'custom_png') {
    if (tplImg) {
      if (fullFrame) {
        ctx.drawImage(tplImg, 0, 0, 1080, 1920);
      } else {
        ctx.drawImage(tplImg, 0, 0, 1080, 520);
      }
    } else {
      ctx.strokeStyle = 'rgba(255,255,255,0.45)'; ctx.lineWidth = 3; ctx.setLineDash([12, 8]);
      rrectPath(ctx, 44, 44, 992, 432, 20); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = 'rgba(255,255,255,0.75)'; ctx.font = '700 26px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('PILIH FILE PNG TEMPLATE ANDA', 540, 260);
    }
    if (bannerCfg.showSourceTab && src) {
      ctx.fillStyle = hexToRgbaStr(bannerCfg.tabBgColor, 0.92); rrectPath(ctx, 86, yOff + 59, 158, 36, 14); ctx.fill();
      drawCanvasSourceLabel(ctx, src, tabTxt, 96, 234, yOff + 59, yOff + 95);
    }
    if (bannerCfg.showBrand && (String(bannerCfg.brandText || '').trim() || logoImg)) {
      drawCanvasBrand(ctx, bannerCfg.brandText, txtCol, yOff + 412, logoImg, 24);
    }
  }

  if (titleUp) {
    const offY = Math.max(-60, Math.min(60, Number(bannerCfg.textYOffset) || 0));
    let x1 = 104, x2 = 976, ty1 = yOff + 118 + offY, ty2 = yOff + 338 + offY;
    if (mode === 'builder') {
      if (shape === 'minimal') { x1 = 96; x2 = 984; ty1 = 136 + offY; ty2 = 344 + offY; }
      else if (shape === 'pill_ribbon') { x1 = 88; x2 = 992; ty1 = 130 + offY; ty2 = 396 + offY; }
      else if (shape === 'breaking') { x1 = 96; x2 = 984; ty1 = 124 + offY; ty2 = 344 + offY; }
      else if (shape === 'rounded') { x1 = 88; x2 = 992; ty1 = 122 + offY; ty2 = 342 + offY; }
      else { x1 = 88; x2 = 992; ty1 = 124 + offY; ty2 = 342 + offY; }
    }
    const innerW = x2 - x1, innerH = Math.max(80, ty2 - ty1);
    const centerX = (x1 + x2) / 2;
    const paras = titleUp.split(/\n+/).map(p => p.trim()).filter(Boolean);
    const fSpec = getActiveFontSpec();
    let chosenSz = 16, chosenLines = [], lastLines = [titleUp];
    for (let sz = 60; sz >= 16; sz -= 2) {
      ctx.font = `${fSpec.weight} ${sz}px ${fSpec.css}`;
      const lines = [];
      for (const para of paras) {
        const words = para.split(/\s+/).filter(Boolean);
        if (!words.length) continue;
        let cur = words[0];
        for (let wi = 1; wi < words.length; wi++) {
          const trial = cur + ' ' + words[wi];
          if (ctx.measureText(trial).width <= innerW) cur = trial;
          else { lines.push(cur); cur = words[wi]; }
        }
        lines.push(cur);
      }
      lastLines = lines;
      const maxLn = sz >= 24 ? 5 : 7;
      if (lines.length <= maxLn && lines.length * sz * 1.22 <= innerH) {
        chosenSz = sz; chosenLines = lines; break;
      }
    }
    if (!chosenLines.length) { chosenSz = 16; chosenLines = lastLines; }
    ctx.font = `${fSpec.weight} ${chosenSz}px ${fSpec.css}`;
    ctx.fillStyle = txtCol;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    const lh = chosenSz * 1.22;
    let yCur = ty1 + Math.max(0, (innerH - chosenLines.length * lh) / 2) + lh / 2;
    for (const ln of chosenLines) {
      if (yCur + lh / 2 > ty2 + 12) break;
      ctx.fillText(ln, centerX, yCur);
      yCur += lh;
    }
  }
}

function syncBannerUI() {
  const mode = bannerCfg.mode || 'official';
  const pill = document.getElementById('banModePill');
  if (pill) pill.textContent = mode === 'official' ? 'Resmi' : (mode === 'builder' ? 'Custom' : 'PNG Sendiri');
  document.getElementById('banModeOfficial').className = mode === 'official' ? 'active' : '';
  document.getElementById('banModeBuilder').className = mode === 'builder' ? 'active' : '';
  document.getElementById('banModePng').className = mode === 'custom_png' ? 'active' : '';
  document.getElementById('bannerBuilderWrap').style.display = mode === 'builder' ? 'block' : 'none';
  document.getElementById('bannerPngWrap').style.display = mode === 'custom_png' ? 'block' : 'none';
  document.getElementById('bannerBrandWrap').style.display = mode === 'official' ? 'none' : 'block';

  document.getElementById('banShapeIn').value = bannerCfg.shape || 'classic';
  document.getElementById('banBgIn').value = bannerCfg.bgColor || '#FED815';
  document.getElementById('banTextIn').value = bannerCfg.textColor || '#0B0D11';
  document.getElementById('banAccentIn').value = bannerCfg.accentColor || '#11141B';
  document.getElementById('banTabBgIn').value = bannerCfg.tabBgColor || '#0E1117';
  document.getElementById('banTabTextIn').value = bannerCfg.tabTextColor || '#FFFFFF';
  document.getElementById('banRadIn').value = bannerCfg.cornerRadius ?? 24;
  document.getElementById('banRadVal').textContent = bannerCfg.cornerRadius ?? 24;
  document.getElementById('banOpIn').value = Math.round((bannerCfg.opacity ?? 1.0) * 100);
  document.getElementById('banOpVal').textContent = Math.round((bannerCfg.opacity ?? 1.0) * 100);
  document.getElementById('banShowSrcIn').checked = bannerCfg.showSourceTab !== false;
  document.getElementById('banShowBrandIn').checked = bannerCfg.showBrand !== false;
  document.getElementById('banBrandTextIn').value = bannerCfg.brandText ?? '@repostium.id';
  document.getElementById('banTextYOffIn').value = bannerCfg.textYOffset ?? 0;
  document.getElementById('banTextYOffVal').textContent = bannerCfg.textYOffset ?? 0;
  const fSel = document.getElementById('titleFontIn');
  if (fSel) fSel.value = bannerCfg.fontFamily || 'default';
  document.getElementById('banTplName').textContent = bannerCfg.customTemplateName ? `Template aktif: ${bannerCfg.customTemplateName}` : 'Disarankan PNG transparan 1080×1920 atau strip 1080×520.';
  document.getElementById('banLogoName').textContent = bannerCfg.brandLogo === 'assets/logo.png' ? 'Logo aktif: logo.png (Repostium)' : (bannerCfg.brandLogoName ? `Logo aktif: ${bannerCfg.brandLogoName}` : 'Tanpa logo tambahan.');
}

function setBannerMode(mode) {
  bannerCfg.mode = mode;
  syncBannerUI();
  updateLivePreview();
  saveDraft();
}

function applyBannerThemePreset(name) {
  const p = BANNER_PRESETS[name];
  if (!p) return;
  Object.assign(bannerCfg, p);
  if (bannerCfg.mode === 'official') bannerCfg.mode = 'builder';
  syncBannerUI();
  updateLivePreview();
  saveDraft();
}

function onBannerInput() {
  bannerCfg.shape = document.getElementById('banShapeIn').value;
  bannerCfg.bgColor = document.getElementById('banBgIn').value;
  bannerCfg.textColor = document.getElementById('banTextIn').value;
  bannerCfg.accentColor = document.getElementById('banAccentIn').value;
  bannerCfg.tabBgColor = document.getElementById('banTabBgIn').value;
  bannerCfg.tabTextColor = document.getElementById('banTabTextIn').value;
  bannerCfg.cornerRadius = parseInt(document.getElementById('banRadIn').value, 10) || 0;
  bannerCfg.opacity = (parseInt(document.getElementById('banOpIn').value, 10) || 100) / 100.0;
  bannerCfg.showSourceTab = document.getElementById('banShowSrcIn').checked;
  bannerCfg.showBrand = document.getElementById('banShowBrandIn').checked;
  bannerCfg.brandText = document.getElementById('banBrandTextIn').value;
  bannerCfg.textYOffset = parseInt(document.getElementById('banTextYOffIn').value, 10) || 0;
  document.getElementById('banRadVal').textContent = bannerCfg.cornerRadius;
  document.getElementById('banOpVal').textContent = Math.round(bannerCfg.opacity * 100);
  document.getElementById('banTextYOffVal').textContent = bannerCfg.textYOffset;
  updateLivePreview();
  saveDraft();
}

async function uploadBannerAsset(files, kind) {
  if (!files || !files.length) return;
  const f = files[0];
  const fd = new FormData();
  fd.append('file', f);
  const res = await fetch('/api/upload-banner-asset', { method: 'POST', body: fd });
  const d = await res.json();
  if (!res.ok || !d.src) return alert(d.error || 'Gagal mengunggah gambar banner.');
  if (kind === 'logo') {
    bannerCfg.brandLogo = d.src;
    bannerCfg.brandLogoName = d.name || f.name;
    bannerCfg.brandLogoUrl = d.url;
    bannerCfg.showBrand = true;
  } else {
    bannerCfg.customTemplate = d.src;
    bannerCfg.customTemplateName = d.name || f.name;
    bannerCfg.customTemplateUrl = d.url;
    bannerCfg.mode = 'custom_png';
  }
  syncBannerUI();
  updateLivePreview();
  saveDraft();
}

function useAppLogoInBanner() {
  bannerCfg.brandLogo = 'assets/logo.png';
  bannerCfg.brandLogoName = 'logo.png';
  bannerCfg.brandLogoUrl = '/files/assets/logo.png';
  syncBannerUI();
  updateLivePreview();
  saveDraft();
}

function clearBannerLogo() {
  bannerCfg.brandLogo = '';
  bannerCfg.brandLogoName = '';
  bannerCfg.brandLogoUrl = '';
  const el = document.getElementById('banLogoFileIn');
  if (el) el.value = '';
  syncBannerUI();
  updateLivePreview();
  saveDraft();
}

function clearBannerTemplate() {
  bannerCfg.customTemplate = '';
  bannerCfg.customTemplateName = '';
  bannerCfg.customTemplateUrl = '';
  const el = document.getElementById('banTplFileIn');
  if (el) el.value = '';
  syncBannerUI();
  updateLivePreview();
  saveDraft();
}

function _escBanOpt(s) {
  return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;');
}

function getSavedBannerPresets() {
  try { return JSON.parse(localStorage.getItem('repostium_web_banner_presets_v1') || '{}'); } catch (e) { return {}; }
}

function refreshBannerPresetDropdown(selName = '') {
  const sel = document.getElementById('banPresetSel');
  if (!sel) return;
  const map = getSavedBannerPresets();
  const names = Object.keys(map);
  sel.innerHTML = '<option value="">-- Pilih Preset --</option>' + names.map(n => `<option value="${_escBanOpt(n)}">${_escBanOpt(n)}</option>`).join('');
  if (selName && map[selName]) sel.value = selName;
}

function saveBannerPreset() {
  const def = (bannerCfg.brandText || 'Brand Saya').replace(/^@/, '');
  const name = prompt('Nama preset branding:', def);
  if (!name || !name.trim()) return;
  const k = name.trim();
  const map = getSavedBannerPresets();
  map[k] = Object.assign({}, bannerCfg);
  try { localStorage.setItem('repostium_web_banner_presets_v1', JSON.stringify(map)); } catch (e) {}
  refreshBannerPresetDropdown(k);
}

function applySavedBannerPreset(name) {
  if (!name) return;
  const map = getSavedBannerPresets();
  if (!map[name]) return;
  bannerCfg = Object.assign({}, bannerCfg, map[name]);
  syncBannerUI();
  updateLivePreview();
  saveDraft();
}

function deleteBannerPreset() {
  const sel = document.getElementById('banPresetSel');
  const k = sel ? sel.value : '';
  if (!k) return;
  const map = getSavedBannerPresets();
  delete map[k];
  try { localStorage.setItem('repostium_web_banner_presets_v1', JSON.stringify(map)); } catch (e) {}
  refreshBannerPresetDropdown('');
}

function fitTemplateText() {
  const srcEl = document.getElementById('prevSource');
  if (srcEl) {
    for (let sz = 16; sz >= 9; sz -= 1) {
      srcEl.style.fontSize = sz + 'px';
      if (srcEl.scrollWidth <= 114) break;
    }
  }
  const titleEl = document.getElementById('prevTitle');
  if (titleEl) {
    for (let sz = 60; sz >= 16; sz -= 2) {
      titleEl.style.fontSize = sz + 'px';
      if (titleEl.offsetHeight <= 220 && titleEl.scrollWidth <= 872) break;
    }
  }
}

function updateLivePreview() {
  applyBoxPosition();
  const isOfficial = !bannerCfg || bannerCfg.mode === 'official';
  const bgEl = document.getElementById('tplBgImg');
  const tabEl = document.getElementById('tplTabBox');
  const titleBoxEl = document.getElementById('tplTitleBox');
  const cusEl = document.getElementById('tplCustomCanvas');
  if (bgEl) bgEl.style.display = isOfficial ? 'block' : 'none';
  if (tabEl) tabEl.style.display = isOfficial ? 'flex' : 'none';
  if (titleBoxEl) titleBoxEl.style.display = isOfficial ? 'flex' : 'none';
  if (cusEl) cusEl.style.display = isOfficial ? 'none' : 'block';
  if (isOfficial) {
    const s = document.getElementById('sourceIn').value.trim();
    document.getElementById('prevSource').textContent = s || 'sc/';
    const cur = cards[selectedCardIdx] || cards[0] || { text: '' };
    const titleEl = document.getElementById('prevTitle');
    const fSpec = getActiveFontSpec();
    titleEl.style.fontFamily = fSpec.css;
    titleEl.style.fontWeight = fSpec.weight;
    titleEl.textContent = (cur.text || 'TEKS KETERANGAN REPOSTIUM').toUpperCase();
    fitTemplateText();
  } else {
    drawCustomBannerPreview();
  }
}

window.addEventListener('resize', () => { syncTemplateScale(); updateLivePreview(); });
if (document.fonts && document.fonts.ready) {
  document.fonts.ready.then(() => updateLivePreview()).catch(() => {});
}

let metaTimer = null;
function checkMetaLive() {
  clearTimeout(metaTimer);
  metaTimer = setTimeout(async () => {
    const allText = cards.map(c => c.text).join(' ');
    const res = await fetch('/api/check-meta', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ title: document.getElementById('sourceIn').value, narration: allText }),
    });
    const d = await res.json();
    const box = document.getElementById('metaBox');
    if (!d.issues.length) {
      box.className = 'meta-box meta-ok';
      box.textContent = '✓ Semua teks kartu keterangan aman dari kata pemicu moderasi Meta.';
    } else {
      box.className = 'meta-box meta-warn';
      box.innerHTML = '<b>⚠ Kata Sensitif Meta Terdeteksi:</b><br>' + d.issues.map(x => `• "${x.found}" → saran: ${x.suggestion}`).join('<br>');
    }
  }, 200);
}

async function softenAllCards() {
  for (let i = 0; i < cards.length; i++) {
    const res = await fetch('/api/soften-meta', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ title: '', narration: cards[i].text }),
    });
    const d = await res.json();
    cards[i].text = d.narration.toUpperCase();
  }
  renderCardsEditor();
  checkMetaLive();
}

function refreshBahanAudioSelect() {
  const sel = document.getElementById('bgmBahanSelect');
  if (!sel) return;
  const audios = bahan.filter(b => b.type === 'audio');
  sel.innerHTML = '<option value="">-- Atau pilih audio di bahan/ --</option>' +
    audios.map(a => `<option value="${a.src}">${a.name} (${a.dur}s)</option>`).join('');
  if (bgmCustomSrc && audios.some(a => a.src === bgmCustomSrc)) {
    sel.value = bgmCustomSrc;
  }
}

var selectedClipIdx = -1;
var defaultVideoEdit = { fit_mode: 'fill', video_zoom: 1.0, pan_x: 0.0, pan_y: 0.0, bg_blur: 65 };

function cloneVfx(src) {
  const s = src || defaultVideoEdit;
  return {
    fit_mode: ((s.fit_mode || s.fitMode) === 'fit') ? 'fit' : 'fill',
    video_zoom: Math.max(0.5, Math.min(2.5, Number(s.video_zoom !== undefined ? s.video_zoom : (s.videoZoom || 1.0)) || 1.0)),
    pan_x: Math.max(-0.5, Math.min(0.5, Number(s.pan_x !== undefined ? s.pan_x : (s.panX || 0.0)) || 0.0)),
    pan_y: Math.max(-0.5, Math.min(0.5, Number(s.pan_y !== undefined ? s.pan_y : (s.panY || 0.0)) || 0.0)),
    bg_blur: Math.max(0, Math.min(100, Number(s.bg_blur !== undefined ? s.bg_blur : (s.bgBlur !== undefined ? s.bgBlur : 65)))),
  };
}

function getActiveVideoEditTarget() {
  if (selectedClipIdx >= 0 && clips[selectedClipIdx]) return clips[selectedClipIdx];
  if (activeMedia) return activeMedia;
  return defaultVideoEdit;
}

function applyStageVideoTransform() {
  const cfg = cloneVfx(getActiveVideoEditTarget());
  const img = document.getElementById('stageBgImg');
  const blurImg = document.getElementById('stageBgBlurImg');
  const vid = document.getElementById('stageVideo');
  const blurVid = document.getElementById('stageBgBlurVid');
  const fitVal = (cfg.fit_mode === 'fit') ? 'contain' : 'cover';
  const tfVal = `translate(${(cfg.pan_x * 100).toFixed(2)}%, ${(cfg.pan_y * 100).toFixed(2)}%) scale(${cfg.video_zoom.toFixed(3)})`;
  if (img) {
    img.style.objectFit = fitVal;
    img.style.transform = tfVal;
  }
  if (vid) {
    vid.style.objectFit = fitVal;
    vid.style.transform = tfVal;
  }
  const needBg = (cfg.fit_mode === 'fit') || (cfg.video_zoom < 0.995) || Math.abs(cfg.pan_x) > 0.005 || Math.abs(cfg.pan_y) > 0.005;
  const blurCss = `blur(${Math.max(2, Math.round(cfg.bg_blur * 0.22))}px) brightness(0.85)`;
  const vidVisible = vid && vid.style.display !== 'none' && vid.getAttribute('src');
  if (blurVid) {
    if (needBg && cfg.bg_blur > 0.5 && vidVisible) {
      if (blurVid.getAttribute('src') !== vid.getAttribute('src')) blurVid.src = vid.getAttribute('src');
      blurVid.style.display = 'block';
      blurVid.style.filter = blurCss;
    } else {
      blurVid.style.display = 'none';
      if (!blurVid.paused) blurVid.pause();
    }
  }
  if (blurImg) {
    if (!vidVisible && needBg && cfg.bg_blur > 0.5 && img && img.style.display !== 'none' && img.src) {
      blurImg.src = img.src;
      blurImg.style.display = 'block';
      blurImg.style.filter = blurCss;
    } else {
      blurImg.style.display = 'none';
    }
  }
  const fBtn = document.getElementById('btnFitFill');
  const cBtn = document.getElementById('btnFitContain');
  if (fBtn && cBtn) {
    fBtn.className = 'btn btn-sm ' + (cfg.fit_mode === 'fill' ? 'btn-yellow' : 'btn-ghost');
    cBtn.className = 'btn btn-sm ' + (cfg.fit_mode === 'fit' ? 'btn-yellow' : 'btn-ghost');
  }
  const zmEl = document.getElementById('vidZoomIn');
  const pxEl = document.getElementById('vidPanXIn');
  const pyEl = document.getElementById('vidPanYIn');
  const blEl = document.getElementById('vidBlurIn');
  if (zmEl) zmEl.value = Math.round(cfg.video_zoom * 100);
  if (pxEl) pxEl.value = Math.round(cfg.pan_x * 100);
  if (pyEl) pyEl.value = Math.round(cfg.pan_y * 100);
  if (blEl) blEl.value = Math.round(cfg.bg_blur);
  document.getElementById('vidZoomVal').textContent = Math.round(cfg.video_zoom * 100);
  document.getElementById('vidPanXVal').textContent = Math.round(cfg.pan_x * 100);
  document.getElementById('vidPanYVal').textContent = Math.round(cfg.pan_y * 100);
  document.getElementById('vidBlurVal').textContent = Math.round(cfg.bg_blur);

  const scope = document.getElementById('vidEditScopePill');
  if (scope) {
    if (selectedClipIdx >= 0 && clips[selectedClipIdx]) scope.textContent = `Klip #${selectedClipIdx + 1}`;
    else if (activeMedia) scope.textContent = activeMedia.name.slice(0, 16);
    else scope.textContent = 'Default';
  }
}

function commitVideoEditToTarget(next) {
  if (selectedClipIdx >= 0 && clips[selectedClipIdx]) {
    Object.assign(clips[selectedClipIdx], next);
  } else if (activeMedia) {
    Object.assign(activeMedia, next);
    clips.forEach(c => {
      if (c.src === activeMedia.src) Object.assign(c, next);
    });
  } else {
    Object.assign(defaultVideoEdit, next);
  }
  applyStageVideoTransform();
  renderClipsList();
}

function setVideoFitMode(mode) {
  const cur = cloneVfx(getActiveVideoEditTarget());
  cur.fit_mode = (mode === 'fit') ? 'fit' : 'fill';
  if (cur.fit_mode === 'fit' && cur.bg_blur <= 0) cur.bg_blur = 65;
  commitVideoEditToTarget(cur);
}

function onVideoEditSlider() {
  const next = {
    fit_mode: cloneVfx(getActiveVideoEditTarget()).fit_mode,
    video_zoom: (parseFloat(document.getElementById('vidZoomIn').value) || 100) / 100.0,
    pan_x: (parseFloat(document.getElementById('vidPanXIn').value) || 0) / 100.0,
    pan_y: (parseFloat(document.getElementById('vidPanYIn').value) || 0) / 100.0,
    bg_blur: parseFloat(document.getElementById('vidBlurIn').value) || 0,
  };
  commitVideoEditToTarget(next);
}

function resetVideoEdit() {
  commitVideoEditToTarget({ fit_mode: 'fill', video_zoom: 1.0, pan_x: 0.0, pan_y: 0.0, bg_blur: 65 });
}

function applyVideoEditToAll() {
  const vfx = cloneVfx(getActiveVideoEditTarget());
  Object.assign(defaultVideoEdit, vfx);
  bahan.forEach(b => Object.assign(b, vfx));
  clips.forEach(c => Object.assign(c, vfx));
  applyStageVideoTransform();
  renderClipsList();
}

function renderBahanList() {
  refreshBahanAudioSelect();
  const box = document.getElementById('bahanList');
  if (!bahan.length) {
    box.innerHTML = '<div class="pill">Folder bahan/ kosong. Upload file atau taruh di bahan/.</div>';
    return;
  }
  box.innerHTML = bahan.map((b, i) => `
    <div class="media-item ${(activeMedia && activeMedia.name === b.name) || (b.type === 'audio' && bgmCustomSrc === b.src) ? 'active' : ''}" onclick="selectMedia(${i})">
      <button class="corner-del" type="button" title="Hapus file ini dari bahan/" onclick="event.stopPropagation();removeBahan(${i})">✕</button>
      <div class="row" style="flex:1;overflow:hidden">
        ${b.type === 'audio' ? '<div style="width:36px;height:48px;border-radius:6px;flex-shrink:0;background:var(--ghost-bg);border:1px solid var(--line);display:flex;align-items:center;justify-content:center;color:var(--yellow)"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg></div>' : `<img src="/api/frame?file=${encodeURIComponent(b.name)}&t=0.5" style="width:36px;height:48px;object-fit:cover;border-radius:6px;flex-shrink:0;background:var(--stage-bg)">`}
        <div style="overflow:hidden">
          <div style="font-weight:700;font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${b.name}</div>
          <div style="font-size:11px;color:var(--muted)">${b.type.toUpperCase()} • ${b.dur}s • ${b.size_mb} MB</div>
        </div>
      </div>
      <span class="pill">${b.type === 'audio' ? 'Jadikan BGM' : 'Preview'}</span>
    </div>
  `).join('');
}

async function removeBahan(idx) {
  const target = bahan[idx];
  if (!target) return;
  await fetch('/api/delete-bahan', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ name: target.name }),
  });
  clips = clips.filter(c => c.src !== target.src);
  if (selectedClipIdx >= clips.length) selectedClipIdx = -1;
  if (activeMedia && activeMedia.name === target.name) {
    activeMedia = null;
    document.getElementById('stageBgImg').style.display = 'none';
    document.getElementById('stageBgImg').removeAttribute('src');
    const blurImg = document.getElementById('stageBgBlurImg');
    if (blurImg) { blurImg.style.display = 'none'; blurImg.removeAttribute('src'); }
    document.getElementById('stageEmptyHint').style.display = 'flex';
    document.getElementById('frameScrubWrap').style.display = 'none';
  }
  await loadBahan();
  renderClipsList();
  applyStageVideoTransform();
}

async function loadBahan() {
  const res = await fetch('/api/bahan');
  const prevMap = {};
  bahan.forEach(x => { prevMap[x.name] = cloneVfx(x); });
  const fresh = await res.json();
  bahan = fresh.map(x => Object.assign(prevMap[x.name] || cloneVfx(defaultVideoEdit), x));
  renderBahanList();
  if (!activeMedia || !bahan.some(x => x.name === activeMedia.name)) {
    activeMedia = null;
    const firstVisual = bahan.findIndex(x => x.type !== 'audio');
    if (firstVisual >= 0) selectMedia(firstVisual);
  }
}

async function uploadFiles(files) {
  if (!files.length) return;
  const fd = new FormData();
  for (const f of files) fd.append('files', f);
  await fetch('/api/upload', { method: 'POST', body: fd });
  await loadBahan();
}

function selectMedia(idx) {
  const m = bahan[idx];
  if (!m) return;
  if (m.type === 'audio') {
    onPickBahanAudio(m.src);
    renderBahanList();
    return;
  }
  activeMedia = m;
  selectedClipIdx = -1;
  const range = document.getElementById('scrubRange');
  range.max = Math.max(0.5, m.dur - 0.1).toFixed(1);
  range.value = Math.min(1.0, m.dur * 0.2).toFixed(1);
  document.getElementById('scrubVal').textContent = range.value;
  document.getElementById('frameScrubWrap').style.display = (m.type === 'video') ? 'block' : 'none';
  renderBahanList();
  renderClipsList();
  applyStageVideoTransform();
  loadFrame(parseFloat(range.value) || 0);
}

function onScrub() {
  const t = parseFloat(document.getElementById('scrubRange').value) || 0;
  document.getElementById('scrubVal').textContent = t.toFixed(1);
  loadFrame(t);
}

function loadFrame(t) {
  if (!activeMedia) return;
  const img = document.getElementById('stageBgImg');
  img.onload = () => {
    img.style.display = 'block';
    document.getElementById('stageEmptyHint').style.display = 'none';
    applyStageVideoTransform();
  };
  img.src = `/api/frame?file=${encodeURIComponent(activeMedia.name)}&t=${t}&_=${Date.now()}`;
}

function isFullFrameBanner() {
  if (!bannerCfg || bannerCfg.mode === 'official') return true;
  if (bannerCfg.mode === 'custom_png' && bannerCfg.customTemplateUrl) {
    const im = getCachedBannerImg(bannerCfg.customTemplateUrl);
    if (im) return Math.abs((im.height / Math.max(1, im.width)) - (1920 / 1080)) < 0.22;
  }
  return false;
}

function applyBoxPosition() {
  boxX = Math.max(-0.25, Math.min(0.25, boxX));
  boxY = Math.max(0.14, Math.min(0.87, boxY));
  boxScale = Math.max(0.65, Math.min(1.05, boxScale));

  const dragBox = document.getElementById('dragBox');
  const tplCvs = document.getElementById('tplCanvas');
  const fullFrame = isFullFrameBanner();
  if (fullFrame) {
    dragBox.style.left = '50%';
    dragBox.style.top = '50%';
    dragBox.style.height = '100%';
    dragBox.style.transform = 'translate(-50%, -50%) scale(1)';
    if (tplCvs) tplCvs.style.height = '1920px';
  } else {
    dragBox.style.left = ((0.5 + boxX) * 100).toFixed(2) + '%';
    dragBox.style.top = (boxY * 100).toFixed(2) + '%';
    dragBox.style.height = '27.0833%';
    dragBox.style.transform = `translate(-50%, -50%) scale(${boxScale.toFixed(3)})`;
    if (tplCvs) tplCvs.style.height = '520px';
  }
  syncTemplateScale();

  document.getElementById('boxYIn').value = (boxY * 100).toFixed(1);
  document.getElementById('boxYVal').textContent = Math.round(boxY * 100);
  document.getElementById('boxXIn').value = Math.round(boxX * 100);
  document.getElementById('boxXVal').textContent = Math.round(boxX * 100);
  document.getElementById('boxScaleIn').value = Math.round(boxScale * 100);
  document.getElementById('boxScaleVal').textContent = Math.round(boxScale * 100);

  let label = fullFrame ? 'Full Frame (9:16)' : `Y=${Math.round(boxY * 100)}%`;
  let activeKey = '';
  if (Math.abs(boxY - 0.864583) < 0.015 && Math.abs(boxX) < 0.015 && Math.abs(boxScale - 1.0) < 0.02) { if (!fullFrame) label = 'Bawah (Default)'; activeKey = 'bottom'; }
  else if (Math.abs(boxY - 0.19) < 0.02 && Math.abs(boxX) < 0.015) { if (!fullFrame) label = 'Atas'; activeKey = 'top'; }
  else if (Math.abs(boxY - 0.50) < 0.02 && Math.abs(boxX) < 0.015) { if (!fullFrame) label = 'Tengah'; activeKey = 'mid'; }
  document.getElementById('posPill').textContent = label;
  ['top', 'mid', 'bottom'].forEach(k => {
    const b = document.getElementById('btnPos' + k.charAt(0).toUpperCase() + k.slice(1));
    if (b) b.classList.toggle('active', k === activeKey);
  });
  if (typeof saveDraft === 'function') saveDraft();
}

function setBoxPreset(pos) {
  if (pos === 'top') { boxX = 0.0; boxY = 0.19; }
  else if (pos === 'mid') { boxX = 0.0; boxY = 0.50; }
  else { boxX = 0.0; boxY = 0.864583; boxScale = 1.0; }
  applyBoxPosition();
}

function onPosSlider() {
  boxY = (parseFloat(document.getElementById('boxYIn').value) || 86.5) / 100.0;
  boxX = (parseFloat(document.getElementById('boxXIn').value) || 0) / 100.0;
  boxScale = (parseFloat(document.getElementById('boxScaleIn').value) || 100) / 100.0;
  applyBoxPosition();
}

(function initStageDrag() {
  const dragBox = document.getElementById('dragBox');
  const stage = document.getElementById('stageWrap');
  function pt(e) {
    const t = e.touches && e.touches.length ? e.touches[0] : (e.changedTouches && e.changedTouches.length ? e.changedTouches[0] : e);
    return { x: t.clientX, y: t.clientY };
  }
  function onStart(e) {
    if (isFullFrameBanner()) return;
    if (e.cancelable) e.preventDefault();
    const p = pt(e);
    boxDragging = true;
    dragStartX = p.x; dragStartY = p.y;
    origBoxX = boxX; origBoxY = boxY;
  }
  function onMove(e) {
    if (!boxDragging) return;
    if (e.cancelable) e.preventDefault();
    const p = pt(e);
    const rect = stage.getBoundingClientRect();
    boxX = origBoxX + (p.x - dragStartX) / Math.max(1, rect.width);
    boxY = origBoxY + (p.y - dragStartY) / Math.max(1, rect.height);
    applyBoxPosition();
  }
  function onEnd() { boxDragging = false; }
  dragBox.addEventListener('touchstart', onStart, { passive: false });
  window.addEventListener('touchmove', onMove, { passive: false });
  window.addEventListener('touchend', onEnd);
  dragBox.addEventListener('mousedown', onStart);
  window.addEventListener('mousemove', onMove);
  window.addEventListener('mouseup', onEnd);
})();

function isOriginalDurationMode() {
  const sel = document.getElementById('targetDurIn');
  return sel && sel.value === 'orig';
}

function isCardsDurationMode() {
  const sel = document.getElementById('targetDurIn');
  return sel && sel.value === 'cards';
}

function isCustomDurationMode() {
  const sel = document.getElementById('targetDurIn');
  return sel && sel.value === 'custom';
}

function allowsOver60() {
  return isOriginalDurationMode() || isCardsDurationMode() || isCustomDurationMode() || !clipsAuto;
}

function onCustomDurInput() {
  const inp = document.getElementById('customDurIn');
  const val = Math.max(5, Math.min(1800, parseFloat(inp ? inp.value : 90) || 90));
  const pill = document.getElementById('customDurVal');
  if (pill) pill.textContent = Math.round(val);
  if (isCustomDurationMode() && bahan.some(b => b.type !== 'audio')) autoFillClips(lastAutoMode);
  else renderClipsList();
  saveDraft();
}

function onTargetDurChange() {
  const cw = document.getElementById('customDurWrap');
  if (cw) cw.style.display = isCustomDurationMode() ? 'block' : 'none';
  const hasVisual = bahan.some(b => b.type !== 'audio');
  if (isOriginalDurationMode()) {
    if (hasVisual) autoFillClips('continuous');
    else renderClipsList();
  } else {
    if ((clipsAuto || isCardsDurationMode() || isCustomDurationMode()) && hasVisual) autoFillClips(lastAutoMode);
    else renderClipsList();
  }
  saveDraft();
}

function getTargetVideoDur() {
  const sel = document.getElementById('targetDurIn');
  const mode = sel ? sel.value : '59.5';
  if (mode === 'orig') {
    if (clips.length) return Math.max(0, clips.reduce((s, c) => s + (parseFloat(c.dur) || 0), 0) - 0.3 * Math.max(0, clips.length - 1));
    const visuals = bahan.filter(b => b.type !== 'audio');
    return visuals.reduce((s, v) => s + (v.type === 'image' ? 5 : (parseFloat(v.dur) || 5)), 0);
  }
  if (mode === 'cards') {
    const sum = cards.reduce((s, c) => s + Math.max(0.5, parseFloat(c.dur) || 5), 0);
    return Math.max(3.0, sum || 15.0);
  }
  if (mode === 'custom') {
    const inp = document.getElementById('customDurIn');
    return Math.max(5.0, Math.min(1800.0, parseFloat(inp ? inp.value : 90) || 90));
  }
  return Math.min(59.5, Math.max(5.0, parseFloat(mode) || 59.5));
}

function autoFillClips(mode = 'highlights') {
  const visuals = bahan.filter(b => b.type !== 'audio');
  if (!visuals.length) return alert('Belum ada video/foto di bahan/.');
  const origMode = isOriginalDurationMode();
  const target = getTargetVideoDur();
  clipsAuto = true;
  lastAutoMode = origMode ? 'continuous' : mode;
  clips = [];
  selectedClipIdx = -1;

  function appendLooped(items, targetSec) {
    if (items.every(v => v.type === 'image')) {
      const each = +Math.max(1.0, (targetSec + 0.3 * Math.max(0, items.length - 1)) / items.length).toFixed(2);
      for (let i = 0; i < items.length; i++) {
        const v = items[i];
        clips.push(Object.assign({ name: `${String(i+1).padStart(2,'0')}_${v.name.slice(0,16)}`, src: v.src, t0: 0, t1: each, dur: each, zoom: [1.0, 1.03], censors: [] }, cloneVfx(v)));
      }
      return;
    }
    let rem = targetSec;
    let segI = 0;
    while (rem > 0.35 && segI < 24) {
      for (const v of items) {
        if (rem <= 0.35 || segI >= 24) break;
        const baseD = v.type === 'image' ? 5.0 : Math.max(0.5, Number(v.dur || 5) - 0.05);
        const need = rem + (segI > 0 ? 0.3 : 0);
        const span = +Math.min(baseD, Math.max(0.5, need)).toFixed(2);
        if (span < 0.45) break;
        segI += 1;
        clips.push(Object.assign({ name: `${String(segI).padStart(2,'0')}_${v.name.slice(0,16)}`, src: v.src, t0: 0, t1: span, dur: span, zoom: [1.0, 1.03], censors: [] }, cloneVfx(v)));
        rem -= (span - (segI > 1 ? 0.3 : 0));
      }
    }
  }

  if (origMode) {
    for (let i = 0; i < visuals.length; i++) {
      const v = visuals[i];
      const span = (visuals.length === 1 && v.type === 'image')
        ? Math.max(5.0, cards.reduce((s, c) => s + (parseFloat(c.dur) || 5), 0) || 15.0)
        : (v.type === 'image' ? 5.0 : Math.max(0.5, +Number(v.dur || 5).toFixed(2)));
      clips.push(Object.assign({ name: `${String(i+1).padStart(2,'0')}_${v.name.slice(0,16)}`, src: v.src, t0: 0, t1: span, dur: span, zoom: [1.0, 1.03], censors: [] }, cloneVfx(v)));
    }
  } else if (visuals.length === 1) {
    const v = visuals[0];
    const vfx = cloneVfx(v);
    const vDur = Number(v.dur || 5);
    if (v.type === 'image') {
      const span = +Math.max(1.0, target).toFixed(2);
      clips.push(Object.assign({ name: `01_${v.name.slice(0,16)}`, src: v.src, t0: 0, t1: span, dur: span, zoom: [1.0, 1.03], censors: [] }, vfx));
    } else if (mode === 'highlights' && vDur > target + 3.0) {
      const nSeg = Math.min(12, Math.max(6, Math.round(target / 10)));
      const segDur = +((target + 0.3 * (nSeg - 1)) / nSeg).toFixed(2);
      const maxStart = Math.max(0, vDur - segDur);
      for (let i = 0; i < nSeg; i++) {
        const t0 = +((maxStart * i) / Math.max(1, nSeg - 1)).toFixed(2);
        const t1 = +Math.min(vDur, t0 + segDur).toFixed(2);
        clips.push(Object.assign({ name: `${String(i+1).padStart(2,'0')}_hl_${Math.round(t0)}s`, src: v.src, t0, t1, dur: +(t1 - t0).toFixed(2), zoom: [1.0, 1.03], censors: [] }, vfx));
      }
    } else if (vDur < target - 0.5) {
      appendLooped([v], target);
    } else {
      const span = +Math.min(vDur, target).toFixed(2);
      clips.push(Object.assign({ name: `01_${v.name.slice(0,16)}`, src: v.src, t0: 0, t1: span, dur: span, zoom: [1.0, 1.03], censors: [] }, vfx));
    }
  } else {
    const totalAvail = visuals.reduce((s, v) => s + (v.type === 'image' ? 5 : Number(v.dur || 5)), 0);
    const needSum = target + 0.3 * Math.max(0, visuals.length - 1);
    if (totalAvail < needSum - 0.5) {
      appendLooped(visuals, target);
    } else {
      for (let i = 0; i < visuals.length; i++) {
        const v = visuals[i];
        const vd = v.type === 'image' ? 5 : Number(v.dur || 5);
        const share = Math.min(vd, Math.max(2.0, needSum * (vd / Math.max(0.5, totalAvail))));
        const span = +share.toFixed(2);
        clips.push(Object.assign({ name: `${String(i+1).padStart(2,'0')}_${v.name.slice(0,16)}`, src: v.src, t0: 0, t1: span, dur: span, zoom: [1.0, 1.03], censors: [] }, cloneVfx(v)));
      }
    }
  }
  renderClipsList();
  applyStageVideoTransform();
}

let playheadSec = 0.0;
let tlPlayTimer = null;

function fmtTimecode(sec) {
  const s = Math.max(0, Number(sec) || 0);
  const mm = Math.floor(s / 60);
  const ss = (s % 60).toFixed(1).padStart(4, '0');
  return String(mm).padStart(2, '0') + ':' + ss;
}

function getTimelineTotalDur() {
  return Math.max(0, clips.reduce((s, c) => s + (parseFloat(c.dur) || 0), 0) - 0.3 * Math.max(0, clips.length - 1));
}

function getCardIdxAtTime(tSec, totalDur) {
  if (!cards.length) return 0;
  if (cards.length === 1 || totalDur <= 0.1) return 0;
  const allSum = Math.max(0.5, cards.reduce((s, c) => s + Math.max(0.5, parseFloat(c.dur) || 5), 0));
  const c1Raw = Math.max(0.5, parseFloat(cards[0].dur) || 5);
  const c1Dur = totalDur > c1Raw + 1.0 ? c1Raw : Math.min(c1Raw, Math.max(0.3, totalDur * (c1Raw / allSum)));
  if (tSec < c1Dur) return 0;
  const rest = cards.slice(1);
  const rem = Math.max(0.2, totalDur - c1Dur);
  const restSum = Math.max(0.01, rest.reduce((s, c) => s + Math.max(0.5, parseFloat(c.dur) || 5), 0));
  let acc = c1Dur;
  for (let i = 0; i < rest.length; i++) {
    acc += (Math.max(0.5, parseFloat(rest[i].dur) || 5) / restSum) * rem;
    if (tSec < acc || i === rest.length - 1) return i + 1;
  }
  return cards.length - 1;
}

let tlPlaying = false;
let tlRafId = null;
let tlLastTs = 0;
let tlCurClipIdx = -1;
let tlCurVidUrl = '';

function getClipStreamUrl(clip) {
  if (!clip || !clip.src) return '';
  const m = bahan.find(x => x.src === clip.src);
  if (m && m.type === 'image') return '';
  const rel = String(clip.src).replace(/^bahan\//, '');
  return `/files/bahan/${encodeURIComponent(rel)}`;
}

function getClipAtTimelineTime(tSec) {
  let acc = 0;
  for (let i = 0; i < clips.length; i++) {
    const c = clips[i];
    const d = Math.max(0.1, parseFloat(c.dur) || 1);
    if (tSec < acc + d || i === clips.length - 1) {
      const localT = Math.max(0, (c.t0 || 0) + Math.max(0, Math.min(d, tSec - acc)));
      return { idx: i, clip: c, startOnTl: acc, endOnTl: acc + d, localT };
    }
    acc += d;
  }
  return null;
}

function hideStageVideo() {
  const vid = document.getElementById('stageVideo');
  const bvid = document.getElementById('stageBgBlurVid');
  if (vid) {
    if (!vid.paused) vid.pause();
    vid.style.display = 'none';
  }
  if (bvid) {
    if (!bvid.paused) bvid.pause();
    bvid.style.display = 'none';
  }
}

function syncVideoToTimeline(tSec, shouldPlay) {
  const hit = getClipAtTimelineTime(tSec);
  if (!hit) { hideStageVideo(); return; }
  const { idx, clip, localT } = hit;
  const vid = document.getElementById('stageVideo');
  const bvid = document.getElementById('stageBgBlurVid');
  const img = document.getElementById('stageBgImg');
  const hint = document.getElementById('stageEmptyHint');
  const m = bahan.find(x => x.src === clip.src);
  const isImg = m && m.type === 'image';
  if (m) activeMedia = m;

  if (isImg || !vid) {
    hideStageVideo();
    if (m) loadFrame(0);
    tlCurClipIdx = idx;
    return;
  }

  const url = getClipStreamUrl(clip);
  if (!url) {
    hideStageVideo();
    if (m) loadFrame(localT);
    return;
  }

  if (hint) hint.style.display = 'none';
  if (img) img.style.display = 'none';
  vid.style.display = 'block';
  vid.muted = !!clip.mute_audio;

  const needLoad = tlCurVidUrl !== url || vid.getAttribute('src') !== url;
  if (needLoad) {
    tlCurVidUrl = url;
    vid.src = url;
    vid.load();
    const onMeta = () => {
      vid.removeEventListener('loadedmetadata', onMeta);
      try { vid.currentTime = localT; } catch (e) {}
      if (bvid && bvid.style.display !== 'none') { try { bvid.currentTime = localT; } catch (e) {} }
      if (tlPlaying) {
        vid.play().catch(() => {});
        if (bvid && bvid.style.display !== 'none') bvid.play().catch(() => {});
      }
    };
    vid.addEventListener('loadedmetadata', onMeta);
  } else {
    if (Math.abs((vid.currentTime || 0) - localT) > (shouldPlay ? 0.35 : 0.04)) {
      try { vid.currentTime = localT; } catch (e) {}
    }
    if (shouldPlay && vid.paused) vid.play().catch(() => {});
    if (!shouldPlay && !vid.paused) vid.pause();
  }

  tlCurClipIdx = idx;
  applyStageVideoTransform();
  if (bvid && bvid.style.display !== 'none') {
    if (Math.abs((bvid.currentTime || 0) - (vid.currentTime || localT)) > 0.25) {
      try { bvid.currentTime = vid.currentTime || localT; } catch (e) {}
    }
    if (shouldPlay && bvid.paused) bvid.play().catch(() => {});
    if (!shouldPlay && !bvid.paused) bvid.pause();
  }
}

let tlZoomPx = 28;
let tlSnapEnabled = true;
let tlUndoStack = [];
let tlRedoStack = [];
let tlMarkers = [];
let tlSelType = 'clip';
let tlSnapTimer = null;
let tlInitDone = false;

function tlEsc(s) {
  return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function updateUndoRedoBtns() {
  const ub = document.getElementById('tlUndoBtn');
  const rb = document.getElementById('tlRedoBtn');
  if (ub) ub.disabled = tlUndoStack.length === 0;
  if (rb) rb.disabled = tlRedoStack.length === 0;
}

function captureTimelineSnapshot() {
  return JSON.stringify({
    clips,
    cards,
    selectedClipIdx,
    selectedCardIdx,
    clipsAuto,
    tlSelType,
    tlMarkers,
  });
}

function pushTimelineUndo() {
  tlUndoStack.push(captureTimelineSnapshot());
  if (tlUndoStack.length > 30) tlUndoStack.shift();
  tlRedoStack = [];
  updateUndoRedoBtns();
}

function applyTimelineSnapshot(raw) {
  try {
    const s = JSON.parse(raw);
    clips = Array.isArray(s.clips) ? s.clips : clips;
    cards = Array.isArray(s.cards) ? s.cards : cards;
    selectedClipIdx = typeof s.selectedClipIdx === 'number' ? s.selectedClipIdx : -1;
    selectedCardIdx = typeof s.selectedCardIdx === 'number' ? s.selectedCardIdx : 0;
    clipsAuto = !!s.clipsAuto;
    tlSelType = s.tlSelType || 'clip';
    tlMarkers = Array.isArray(s.tlMarkers) ? s.tlMarkers : tlMarkers;
    renderClipsList();
    renderCardsEditor();
    applyStageVideoTransform();
    saveDraft();
  } catch (e) {}
}

function undoTimeline() {
  if (!tlUndoStack.length) return;
  tlRedoStack.push(captureTimelineSnapshot());
  const prev = tlUndoStack.pop();
  applyTimelineSnapshot(prev);
  updateUndoRedoBtns();
}

function redoTimeline() {
  if (!tlRedoStack.length) return;
  tlUndoStack.push(captureTimelineSnapshot());
  const next = tlRedoStack.pop();
  applyTimelineSnapshot(next);
  updateUndoRedoBtns();
}

function zoomTimeline(factor) {
  tlZoomPx = Math.max(10, Math.min(120, +(tlZoomPx * factor).toFixed(1)));
  renderNleTimeline();
  const vp = document.getElementById('tlViewport');
  if (vp) vp.scrollLeft = Math.max(0, playheadSec * tlZoomPx - vp.clientWidth * 0.35);
}

function fitTimelineZoom() {
  const vp = document.getElementById('tlViewport');
  const tot = Math.max(5, getTimelineTotalDur());
  const vw = vp ? Math.max(180, vp.clientWidth - 28) : 280;
  tlZoomPx = Math.max(10, Math.min(120, +(vw / tot).toFixed(1)));
  renderNleTimeline();
  if (vp) vp.scrollLeft = 0;
}

function toggleTimelineSnap() {
  tlSnapEnabled = !tlSnapEnabled;
  const btn = document.getElementById('tlSnapBtn');
  if (btn) btn.classList.toggle('on', tlSnapEnabled);
}

function toggleTimelineMarker() {
  const t = +playheadSec.toFixed(1);
  const existing = tlMarkers.findIndex(m => Math.abs(m - t) <= 0.35);
  pushTimelineUndo();
  if (existing >= 0) tlMarkers.splice(existing, 1);
  else {
    tlMarkers.push(t);
    tlMarkers.sort((a, b) => a - b);
  }
  renderNleTimeline();
}

function jumpToMarker(tSec) {
  if (tlPlaying) stopTimelinePlay();
  playheadSec = Math.max(0, Math.min(getTimelineTotalDur(), tSec));
  syncPlayheadUI(true);
}

function showSnapGuide(sec) {
  const el = document.getElementById('tlSnapLine');
  if (!el) return;
  if (sec === null || sec === undefined) {
    el.style.display = 'none';
    return;
  }
  el.style.left = `${(sec * tlZoomPx).toFixed(1)}px`;
  el.style.display = 'block';
  clearTimeout(tlSnapTimer);
  tlSnapTimer = setTimeout(() => { el.style.display = 'none'; }, 420);
}

function showDragTip(txt, pxLeft) {
  const tip = document.getElementById('tlDragTip');
  if (!tip) return;
  if (!txt) { tip.style.display = 'none'; return; }
  tip.textContent = txt;
  tip.style.left = `${Math.max(4, pxLeft)}px`;
  tip.style.display = 'block';
}

function getCardTimelineLayout(tot) {
  if (!cards.length) return [];
  const baseDur = Math.max(tot, cards.reduce((s, c) => s + Math.max(0.5, parseFloat(c.dur) || 5), 0), 1);
  const useDur = tot > 0.1 ? tot : baseDur;
  const out = [];
  if (cards.length === 1) {
    out.push({ start: 0, dur: useDur });
    return out;
  }
  const allSum = Math.max(0.5, cards.reduce((s, c) => s + Math.max(0.5, parseFloat(c.dur) || 5), 0));
  const c1Raw = Math.max(0.5, parseFloat(cards[0].dur) || 5);
  const c1Dur = useDur > c1Raw + 1.0 ? c1Raw : Math.min(c1Raw, Math.max(0.3, useDur * (c1Raw / allSum)));
  out.push({ start: 0, dur: c1Dur });
  const rest = cards.slice(1);
  const rem = Math.max(0.2, useDur - c1Dur);
  const restSum = Math.max(0.01, rest.reduce((s, c) => s + Math.max(0.5, parseFloat(c.dur) || 5), 0));
  let acc = c1Dur;
  for (let i = 0; i < rest.length; i++) {
    const d = (Math.max(0.5, parseFloat(rest[i].dur) || 5) / restSum) * rem;
    out.push({ start: acc, dur: d });
    acc += d;
  }
  return out;
}

function snapTimelineSec(sec) {
  if (!tlSnapEnabled) return sec;
  const thresh = Math.max(0.12, 8 / tlZoomPx);
  const pts = [0, playheadSec];
  let acc = 0;
  for (const c of clips) {
    pts.push(acc);
    acc += (parseFloat(c.dur) || 0);
    pts.push(acc);
  }
  const tot = getTimelineTotalDur();
  for (const l of getCardTimelineLayout(tot)) {
    pts.push(l.start, l.start + l.dur);
  }
  for (const m of tlMarkers) pts.push(m);
  let best = sec;
  let bestDist = thresh;
  let snapped = false;
  for (const p of pts) {
    const d = Math.abs(sec - p);
    if (d < bestDist) { bestDist = d; best = p; snapped = true; }
  }
  if (!snapped) {
    const grid = Math.round(sec * 2) / 2;
    if (Math.abs(sec - grid) < Math.min(0.09, thresh * 0.5)) {
      best = grid;
      snapped = true;
    }
  }
  if (snapped) showSnapGuide(best);
  return +best.toFixed(2);
}

function initTimelineInteractions() {
  if (tlInitDone) return;
  tlInitDone = true;
  const ruler = document.getElementById('tlRulerBar');
  const vp = document.getElementById('tlViewport');
  if (ruler) {
    const scrubAtEvent = (ev) => {
      const rect = ruler.getBoundingClientRect();
      const x = Math.max(0, ev.clientX - rect.left);
      const tot = getTimelineTotalDur();
      const rawSec = Math.max(0, Math.min(tot, x / tlZoomPx));
      playheadSec = snapTimelineSec(rawSec);
      syncPlayheadUI(true);
    };
    ruler.addEventListener('pointerdown', (ev) => {
      if (ev.target.closest('.tl-marker')) return;
      if (tlPlaying) stopTimelinePlay();
      try { ruler.setPointerCapture(ev.pointerId); } catch (e) {}
      scrubAtEvent(ev);
      const onMove = (me) => scrubAtEvent(me);
      const onUp = () => {
        ruler.removeEventListener('pointermove', onMove);
        ruler.removeEventListener('pointerup', onUp);
        ruler.removeEventListener('pointercancel', onUp);
      };
      ruler.addEventListener('pointermove', onMove);
      ruler.addEventListener('pointerup', onUp);
      ruler.addEventListener('pointercancel', onUp);
    });
  }
  if (vp) {
    vp.addEventListener('wheel', (ev) => {
      if (ev.ctrlKey || ev.metaKey || ev.altKey) {
        ev.preventDefault();
        zoomTimeline(ev.deltaY < 0 ? 1.18 : 0.85);
      }
    }, { passive: false });
  }
  document.addEventListener('keydown', (ev) => {
    const tag = (document.activeElement && document.activeElement.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || tag === 'select' || (document.activeElement && document.activeElement.isContentEditable)) return;
    const mod = ev.ctrlKey || ev.metaKey;
    if (ev.code === 'Space') { ev.preventDefault(); toggleTimelinePlay(); }
    else if (mod && ev.key.toLowerCase() === 'z' && !ev.shiftKey) { ev.preventDefault(); undoTimeline(); }
    else if (mod && ((ev.key.toLowerCase() === 'z' && ev.shiftKey) || ev.key.toLowerCase() === 'y')) { ev.preventDefault(); redoTimeline(); }
    else if (mod && ev.key.toLowerCase() === 'b') { ev.preventDefault(); splitSelectedClip(); }
    else if (ev.key === 'ArrowLeft') { ev.preventDefault(); stepFrame(-1); }
    else if (ev.key === 'ArrowRight') { ev.preventDefault(); stepFrame(1); }
    else if (ev.key === 'Home') { ev.preventDefault(); if (tlPlaying) stopTimelinePlay(); playheadSec = 0; syncPlayheadUI(true); }
    else if (ev.key === 'End') { ev.preventDefault(); if (tlPlaying) stopTimelinePlay(); playheadSec = getTimelineTotalDur(); syncPlayheadUI(true); }
    else if ((ev.key === 'Delete' || ev.key === 'Backspace') && tlSelType === 'clip' && selectedClipIdx >= 0) { ev.preventDefault(); removeClip(selectedClipIdx); }
  });
}

function stepFrame(dir) {
  if (tlPlaying) stopTimelinePlay();
  const tot = getTimelineTotalDur();
  if (tot <= 0) return;
  playheadSec = Math.max(0, Math.min(tot, +(playheadSec + dir * (1 / 30)).toFixed(3)));
  syncPlayheadUI(true);
}

let _webTrimActive = false;
function _getEvClientX(e) {
  if (e.touches && e.touches.length) return e.touches[0].clientX;
  if (e.changedTouches && e.changedTouches.length) return e.changedTouches[0].clientX;
  return e.clientX;
}
function _bindWebWindowTrim(onMoveFn, onUpFn) {
  const vp = document.getElementById('tlViewport');
  _webTrimActive = true;
  if (vp) vp.style.overflowX = 'hidden';
  const moveWrap = (me) => { if (me.cancelable) me.preventDefault(); onMoveFn(_getEvClientX(me)); };
  const upWrap = () => {
    _webTrimActive = false;
    if (vp) vp.style.overflowX = '';
    window.removeEventListener('pointermove', moveWrap);
    window.removeEventListener('pointerup', upWrap);
    window.removeEventListener('pointercancel', upWrap);
    window.removeEventListener('touchmove', moveWrap);
    window.removeEventListener('touchend', upWrap);
    window.removeEventListener('touchcancel', upWrap);
    showDragTip('');
    onUpFn();
  };
  window.addEventListener('pointermove', moveWrap, { passive: false });
  window.addEventListener('pointerup', upWrap);
  window.addEventListener('pointercancel', upWrap);
  window.addEventListener('touchmove', moveWrap, { passive: false });
  window.addEventListener('touchend', upWrap);
  window.addEventListener('touchcancel', upWrap);
}

function startClipTrimDrag(ev, idx, edge) {
  ev.stopPropagation();
  if (ev.cancelable) ev.preventDefault();
  if (_webTrimActive) return;
  const c = clips[idx];
  if (!c) return;
  if (tlPlaying) stopTimelinePlay();
  pushTimelineUndo();
  selectedClipIdx = idx;
  tlSelType = 'clip';
  const startX = _getEvClientX(ev);
  const origT0 = Number(c.t0) || 0;
  const origT1 = Number(c.t1) || (origT0 + (Number(c.dur) || 1));
  const origDur = Number(c.dur) || 1;
  const m = bahan.find(x => x.src === c.src);
  const isImg = m && m.type === 'image';
  const maxDur = isImg ? 600 : Math.max(origT1, Number(m ? m.dur : origT1) || origT1);
  let startOnTl = 0;
  for (let i = 0; i < idx; i++) startOnTl += (parseFloat(clips[i].dur) || 0);

  _bindWebWindowTrim((cx) => {
    const dSec = (cx - startX) / tlZoomPx;
    if (isImg) {
      const nd = +Math.max(0.5, Math.min(600, origDur + (edge === 'right' ? dSec : -dSec))).toFixed(2);
      c.t0 = 0; c.t1 = nd; c.dur = nd;
      showDragTip(`Foto ${nd.toFixed(1)}s`, (startOnTl + nd) * tlZoomPx);
    } else if (edge === 'left') {
      const targetEdgeTl = snapTimelineSec(Math.max(startOnTl - origT0, startOnTl + dSec));
      const nt0 = +Math.max(0, Math.min(origT1 - 0.4, origT0 + (targetEdgeTl - startOnTl))).toFixed(2);
      c.t0 = nt0;
      c.dur = +(c.t1 - c.t0).toFixed(2);
      playheadSec = startOnTl;
      showDragTip(`In ${c.t0.toFixed(1)}s • ${c.dur.toFixed(1)}s`, startOnTl * tlZoomPx);
      syncVideoToTimeline(playheadSec, false);
    } else {
      const rawEndTl = startOnTl + origDur + dSec;
      const snappedEndTl = snapTimelineSec(rawEndTl);
      const nt1 = +Math.max(origT0 + 0.4, Math.min(maxDur, origT0 + (snappedEndTl - startOnTl))).toFixed(2);
      c.t1 = nt1;
      c.dur = +(c.t1 - c.t0).toFixed(2);
      playheadSec = Math.max(startOnTl, startOnTl + c.dur - 0.05);
      showDragTip(`Out ${c.t1.toFixed(1)}s • ${c.dur.toFixed(1)}s`, (startOnTl + c.dur) * tlZoomPx);
      syncVideoToTimeline(playheadSec, false);
    }
    clipsAuto = false;
    renderNleTimeline();
  }, () => {
    renderClipsList();
    saveDraft();
  });
}

function startCardResizeDrag(ev, idx, edge = 'right') {
  ev.stopPropagation();
  if (ev.cancelable) ev.preventDefault();
  if (_webTrimActive) return;
  const card = cards[idx];
  if (!card) return;
  if (tlPlaying) stopTimelinePlay();
  pushTimelineUndo();
  selectedCardIdx = idx;
  tlSelType = 'card';
  const startX = _getEvClientX(ev);
  const origDur = Math.max(0.5, parseFloat(card.dur) || 5);

  _bindWebWindowTrim((cx) => {
    const dSec = (edge === 'left' ? -(cx - startX) : (cx - startX)) / tlZoomPx;
    const nd = +Math.max(0.5, Math.min(180, origDur + dSec)).toFixed(1);
    card.dur = nd;
    showDragTip(`Kartu #${idx + 1}: ${nd.toFixed(1)}s`, Math.max(8, cx - (document.getElementById('tlCanvas')?.getBoundingClientRect().left || 0)));
    renderNleTimeline();
  }, () => {
    renderCardsEditor();
    saveDraft();
  });
}

function selectTimelineCard(idx) {
  if (idx < 0 || idx >= cards.length) return;
  selectedCardIdx = idx;
  tlSelType = 'card';
  const lay = getCardTimelineLayout(getTimelineTotalDur())[idx];
  if (lay) playheadSec = lay.start;
  renderCardsEditor();
  renderNleTimeline();
  syncPlayheadUI(true);
}

function nudgeSelectedCardDur(delta) {
  if (selectedCardIdx < 0 || selectedCardIdx >= cards.length) return;
  pushTimelineUndo();
  const cur = parseFloat(cards[selectedCardIdx].dur) || 5;
  cards[selectedCardIdx].dur = +Math.max(0.5, Math.min(180, cur + delta)).toFixed(1);
  renderCardsEditor();
  renderNleTimeline();
  saveDraft();
}

function duplicateSelectedCard() {
  if (selectedCardIdx < 0 || selectedCardIdx >= cards.length) return;
  pushTimelineUndo();
  const copy = Object.assign({}, cards[selectedCardIdx]);
  cards.splice(selectedCardIdx + 1, 0, copy);
  selectedCardIdx += 1;
  renderCardsEditor();
  renderNleTimeline();
  saveDraft();
}

function deleteSelectedCard() {
  if (cards.length <= 1 || selectedCardIdx < 0 || selectedCardIdx >= cards.length) return;
  pushTimelineUndo();
  cards.splice(selectedCardIdx, 1);
  selectedCardIdx = Math.max(0, Math.min(cards.length - 1, selectedCardIdx));
  renderCardsEditor();
  renderNleTimeline();
  saveDraft();
}

function syncPlayheadUI(previewFrame = false) {
  const tot = getTimelineTotalDur();
  const lbl = document.getElementById('playheadTimeLbl');
  const line = document.getElementById('tlPlayheadLine');
  const vp = document.getElementById('tlViewport');
  playheadSec = Math.max(0, Math.min(tot || 0, playheadSec));
  if (lbl) lbl.textContent = `${fmtTimecode(playheadSec)} / ${fmtTimecode(tot)}`;
  const px = playheadSec * tlZoomPx;
  if (line) {
    line.style.left = `${px.toFixed(1)}px`;
  }
  if (tlPlaying && vp) {
    const viewLeft = vp.scrollLeft;
    const viewRight = viewLeft + vp.clientWidth;
    if (px > viewRight - 36 || px < viewLeft + 12) {
      vp.scrollLeft = Math.max(0, px - vp.clientWidth * 0.25);
    }
  }
  if (tot > 0.05) {
    const cIdx = getCardIdxAtTime(playheadSec, tot);
    if (cIdx !== selectedCardIdx) {
      selectedCardIdx = cIdx;
      updateLivePreview();
    }
    if (previewFrame) {
      syncVideoToTimeline(playheadSec, tlPlaying);
    }
  }
}

function onPlayheadInput(val) {
  if (tlPlaying) stopTimelinePlay();
  playheadSec = parseFloat(val) || 0;
  syncPlayheadUI(true);
}

function stopTimelinePlay() {
  tlPlaying = false;
  if (tlRafId) { cancelAnimationFrame(tlRafId); tlRafId = null; }
  const btn = document.getElementById('tlPlayBtn');
  if (btn) { btn.textContent = '▶'; btn.classList.remove('playing'); }
  const vid = document.getElementById('stageVideo');
  const bvid = document.getElementById('stageBgBlurVid');
  if (vid && !vid.paused) vid.pause();
  if (bvid && !bvid.paused) bvid.pause();
}

function tlPlaybackTick(now) {
  if (!tlPlaying) return;
  const tot = getTimelineTotalDur();
  if (tot <= 0.05) { stopTimelinePlay(); return; }
  const hit = getClipAtTimelineTime(playheadSec);
  if (!hit) { stopTimelinePlay(); return; }
  const dt = Math.min(0.1, Math.max(0, (now - tlLastTs) / 1000));
  tlLastTs = now;

  const m = bahan.find(x => x.src === hit.clip.src);
  const isImg = m && m.type === 'image';
  const vid = document.getElementById('stageVideo');
  if (!isImg && vid && vid.style.display !== 'none' && vid.readyState >= 2 && !vid.paused) {
    const relInClip = Math.max(0, (vid.currentTime || hit.clip.t0) - (hit.clip.t0 || 0));
    playheadSec = hit.startOnTl + relInClip;
    if (vid.currentTime >= (hit.clip.t1 || hit.clip.dur) - 0.03 || vid.ended) {
      playheadSec = hit.endOnTl + 0.02;
      if (playheadSec >= tot) {
        playheadSec = tot;
        syncPlayheadUI(false);
        stopTimelinePlay();
        return;
      }
      syncVideoToTimeline(playheadSec, true);
    }
  } else {
    playheadSec += dt;
    if (playheadSec >= tot) {
      playheadSec = tot;
      syncPlayheadUI(false);
      stopTimelinePlay();
      return;
    }
    const nextHit = getClipAtTimelineTime(playheadSec);
    if (nextHit && nextHit.idx !== tlCurClipIdx) {
      syncVideoToTimeline(playheadSec, true);
    }
  }

  syncPlayheadUI(false);
  tlRafId = requestAnimationFrame(tlPlaybackTick);
}

function toggleTimelinePlay() {
  if (tlPlaying) {
    stopTimelinePlay();
    return;
  }
  const tot = getTimelineTotalDur();
  if (tot <= 0.1) return;
  if (playheadSec >= tot - 0.15) playheadSec = 0;
  tlPlaying = true;
  tlLastTs = performance.now();
  const btn = document.getElementById('tlPlayBtn');
  if (btn) { btn.textContent = '⏸'; btn.classList.add('playing'); }
  syncVideoToTimeline(playheadSec, true);
  tlRafId = requestAnimationFrame(tlPlaybackTick);
}

function splitSelectedClip() {
  if (selectedClipIdx < 0 || selectedClipIdx >= clips.length) return alert('Ketuk salah satu klip di track V1 dulu.');
  const c = clips[selectedClipIdx];
  const d = parseFloat(c.dur) || 0;
  if (d < 1.0) return alert('Klip terlalu pendek untuk dibagi (< 1 detik).');
  pushTimelineUndo();
  const m = bahan.find(x => x.src === c.src);
  const isImg = m && m.type === 'image';
  let startOnTl = 0;
  for (let i = 0; i < selectedClipIdx; i++) startOnTl += (parseFloat(clips[i].dur) || 0);
  const rel = playheadSec - startOnTl;
  const cutOffset = (rel >= 0.45 && rel <= d - 0.45) ? +rel.toFixed(2) : +(d / 2).toFixed(2);
  const midSrc = +(c.t0 + cutOffset).toFixed(2);
  const first = Object.assign({}, c, { t1: midSrc, dur: cutOffset });
  const second = Object.assign({}, c, { t0: isImg ? 0 : midSrc, t1: isImg ? +(d - cutOffset).toFixed(2) : c.t1, dur: +(d - cutOffset).toFixed(2) });
  clips.splice(selectedClipIdx, 1, first, second);
  clipsAuto = false;
  selectedClipIdx = selectedClipIdx + 1;
  tlSelType = 'clip';
  renderClipsList();
  applyStageVideoTransform();
  saveDraft();
}

function nudgeClipTrim(edge, delta) {
  if (selectedClipIdx < 0 || selectedClipIdx >= clips.length) return;
  pushTimelineUndo();
  const c = clips[selectedClipIdx];
  const m = bahan.find(x => x.src === c.src);
  const isImg = m && m.type === 'image';
  const maxDur = isImg ? 600 : Math.max(1.0, Number(m ? m.dur : c.t1) || c.t1);
  if (isImg) {
    const nd = +Math.max(0.5, Math.min(600, (c.dur || 5) + delta)).toFixed(2);
    c.t0 = 0; c.t1 = nd; c.dur = nd;
  } else if (edge === 'in') {
    const nt0 = +Math.max(0, Math.min(c.t1 - 0.5, (c.t0 || 0) + delta)).toFixed(2);
    c.t0 = nt0;
    c.dur = +(c.t1 - c.t0).toFixed(2);
    loadFrame(c.t0);
  } else {
    const nt1 = +Math.max(c.t0 + 0.5, Math.min(maxDur, (c.t1 || maxDur) + delta)).toFixed(2);
    c.t1 = nt1;
    c.dur = +(c.t1 - c.t0).toFixed(2);
    loadFrame(Math.max(c.t0, c.t1 - 0.1));
  }
  clipsAuto = false;
  renderClipsList();
  saveDraft();
}

function toggleSelectedClipMute() {
  if (selectedClipIdx < 0 || selectedClipIdx >= clips.length) return;
  pushTimelineUndo();
  clips[selectedClipIdx].mute_audio = !clips[selectedClipIdx].mute_audio;
  clipsAuto = false;
  renderClipsList();
  saveDraft();
}

function moveSelectedClip(dir) {
  const ni = selectedClipIdx + dir;
  if (selectedClipIdx < 0 || ni < 0 || ni >= clips.length) return;
  pushTimelineUndo();
  const tmp = clips[selectedClipIdx];
  clips[selectedClipIdx] = clips[ni];
  clips[ni] = tmp;
  selectedClipIdx = ni;
  clipsAuto = false;
  renderClipsList();
  saveDraft();
}

function duplicateSelectedClip() {
  if (selectedClipIdx < 0 || selectedClipIdx >= clips.length) return;
  pushTimelineUndo();
  const copy = Object.assign({}, clips[selectedClipIdx]);
  clips.splice(selectedClipIdx + 1, 0, copy);
  selectedClipIdx += 1;
  clipsAuto = false;
  renderClipsList();
  saveDraft();
}

function selectClip(idx) {
  const c = clips[idx];
  if (!c) return;
  selectedClipIdx = idx;
  tlSelType = 'clip';
  let startOnTl = 0;
  for (let i = 0; i < idx; i++) startOnTl += (parseFloat(clips[i].dur) || 0);
  playheadSec = startOnTl;
  const m = bahan.find(x => x.src === c.src);
  if (m) {
    activeMedia = m;
    renderBahanList();
    loadFrame(c.t0 || 0);
  }
  renderClipsList();
  applyStageVideoTransform();
}

function removeClip(idx) {
  if (idx < 0 || idx >= clips.length) return;
  pushTimelineUndo();
  clips.splice(idx, 1);
  clipsAuto = false;
  if (selectedClipIdx === idx) selectedClipIdx = -1;
  else if (selectedClipIdx > idx) selectedClipIdx -= 1;
  renderClipsList();
  applyStageVideoTransform();
  saveDraft();
}

function renderNleTimeline() {
  initTimelineInteractions();
  const vp = document.getElementById('tlViewport');
  const canvas = document.getElementById('tlCanvas');
  const ruler = document.getElementById('tlRulerBar');
  const vt = document.getElementById('tlVideoTrack');
  const tt = document.getElementById('tlTextTrack');
  const at = document.getElementById('tlAudioTrack');
  const bar = document.getElementById('tlEditBar');

  const tot = getTimelineTotalDur();
  const cardTot = cards.reduce((s, c) => s + Math.max(0.5, parseFloat(c.dur) || 5), 0);
  const spanSec = Math.max(tot, cardTot, 10);
  const minW = vp ? Math.max(240, vp.clientWidth) : 320;
  const canvasW = Math.max(minW, Math.ceil(spanSec * tlZoomPx + 64));
  if (canvas) canvas.style.width = `${canvasW}px`;

  if (ruler) {
    const majorStep = tlZoomPx >= 55 ? 1 : tlZoomPx >= 30 ? 2 : tlZoomPx >= 15 ? 5 : 10;
    const minorStep = majorStep >= 5 ? 1 : 0.5;
    const maxTickSec = Math.ceil(canvasW / tlZoomPx);
    let html = '';
    for (let s = 0; s <= maxTickSec; s = +(s + minorStep).toFixed(2)) {
      const left = (s * tlZoomPx).toFixed(1);
      const isMajor = Math.abs(s % majorStep) < 0.01;
      html += `<div class="tl-tick ${isMajor ? 'major' : 'minor'}" style="left:${left}px"></div>`;
      if (isMajor) {
        const mm = Math.floor(s / 60);
        const ss = String(Math.floor(s % 60)).padStart(2, '0');
        html += `<span class="tl-tick-lbl" style="left:${left}px">${mm}:${ss}</span>`;
      }
    }
    for (const m of tlMarkers) {
      html += `<div class="tl-marker" style="left:${(m * tlZoomPx).toFixed(1)}px" onclick="event.stopPropagation();jumpToMarker(${m})" title="Marker ${fmtTimecode(m)}"></div>`;
    }
    ruler.innerHTML = html;
  }

  if (vt) {
    if (!clips.length) {
      vt.innerHTML = '<div style="font-size:10px;color:var(--muted);padding:0 8px;height:100%;display:flex;align-items:center">Belum ada klip di timeline</div>';
    } else {
      let acc = 0;
      vt.innerHTML = clips.map((c, i) => {
        const dur = Math.max(0.2, Number(c.dur) || 1);
        const left = acc * tlZoomPx;
        const width = Math.max(24, dur * tlZoomPx - 2);
        acc += dur;
        const isAct = tlSelType === 'clip' && selectedClipIdx === i;
        const nm = String(c.src || '').replace('bahan/', '');
        const bm = bahan.find(x => x.src === c.src);
        const thumbBg = (bm && bm.type === 'image') ? `background-image:url('/files/bahan/${encodeURIComponent(nm)}');` : '';
        const handles = isAct
          ? `<div class="tl-handle left" ontouchstart="startClipTrimDrag(event,${i},'left')" onpointerdown="startClipTrimDrag(event,${i},'left')" title="Geser Trim In"></div><div class="tl-handle right" ontouchstart="startClipTrimDrag(event,${i},'right')" onpointerdown="startClipTrimDrag(event,${i},'right')" title="Geser Trim Out"></div>`
          : '';
        return `<div class="tl-seg ${isAct ? 'active' : ''} ${c.mute_audio ? 'muted' : ''}" style="left:${left.toFixed(1)}px;width:${width.toFixed(1)}px;${thumbBg}" onclick="selectClip(${i})" title="${tlEsc(nm)} (${dur.toFixed(1)}s)">${handles}<span>${c.mute_audio ? '🔇 ' : ''}#${i + 1} ${dur.toFixed(1)}s</span></div>`;
      }).join('');
    }
  }

  if (tt) {
    if (!cards.length) {
      tt.innerHTML = '';
    } else {
      const lay = getCardTimelineLayout(tot);
      tt.innerHTML = cards.map((c, i) => {
        const l = lay[i] || { start: 0, dur: 5 };
        const left = l.start * tlZoomPx;
        const width = Math.max(28, l.dur * tlZoomPx - 2);
        const isAct = tlSelType === 'card' && selectedCardIdx === i;
        const snip = String(c.text || '').replace(/\s+/g, ' ').trim().slice(0, 18);
        const handle = isAct
          ? `<div class="tl-handle left" ontouchstart="startCardResizeDrag(event,${i},'left')" onpointerdown="startCardResizeDrag(event,${i},'left')" title="Geser Awal Teks"></div><div class="tl-handle right" ontouchstart="startCardResizeDrag(event,${i},'right')" onpointerdown="startCardResizeDrag(event,${i},'right')" title="Geser Durasi Teks"></div>`
          : '';
        return `<div class="tl-seg card-seg ${isAct ? 'active' : ''}" style="left:${left.toFixed(1)}px;width:${width.toFixed(1)}px" onclick="selectTimelineCard(${i})" title="Kartu #${i + 1} (${Number(c.dur || 5).toFixed(1)}s)">${handle}<span>#${i + 1} ${tlEsc(snip || 'Teks')}</span></div>`;
      }).join('');
    }
  }

  if (at) {
    const moodEl = document.getElementById('bgmMoodIn');
    const volEl = document.getElementById('bgmVolIn');
    const mood = moodEl ? moodEl.value : 'none';
    const vol = volEl ? volEl.value : '22';
    const mutedCount = clips.filter(c => c.mute_audio).length;
    const origTxt = mutedCount === clips.length && clips.length ? 'Audio Asli (Mute)' : (mutedCount > 0 ? `Audio Asli (${mutedCount} mute)` : 'Audio Asli');
    const bgmTxt = mood === 'none' ? '' : ` + BGM ${mood === 'custom' ? 'Custom' : mood} ${vol}%`;
    const audW = Math.max(120, tot * tlZoomPx);
    at.innerHTML = `<div class="tl-aud-wave" style="width:${audW.toFixed(1)}px">🎵 ${tlEsc(origTxt + bgmTxt)}</div>`;
  }

  if (bar) {
    if (tlSelType === 'card' && selectedCardIdx >= 0 && selectedCardIdx < cards.length) {
      const cd = cards[selectedCardIdx];
      bar.classList.add('show');
      bar.innerHTML = `
        <button class="tl-act accent" type="button" onclick="switchLeftTab('text')">✎ Edit Teks #${selectedCardIdx + 1}</button>
        <button class="tl-act" type="button" onclick="nudgeSelectedCardDur(-0.5)">Teks -0.5s</button>
        <button class="tl-act" type="button" onclick="nudgeSelectedCardDur(0.5)">Teks +0.5s</button>
        <span class="val-pill" style="flex-shrink:0">${Number(cd.dur || 5).toFixed(1)}s</span>
        <button class="tl-act" type="button" onclick="duplicateSelectedCard()">⧉ Duplikat</button>
        <button class="tl-act danger" type="button" onclick="deleteSelectedCard()">✕ Hapus</button>
      `;
    } else if (selectedClipIdx >= 0 && selectedClipIdx < clips.length) {
      const cl = clips[selectedClipIdx];
      bar.classList.add('show');
      bar.innerHTML = `
        <button class="tl-act accent" type="button" onclick="splitSelectedClip()">✂ Bagi</button>
        <button class="tl-act" type="button" onclick="nudgeClipTrim('in', -0.5)">In -0.5s</button>
        <button class="tl-act" type="button" onclick="nudgeClipTrim('in', 0.5)">In +0.5s</button>
        <button class="tl-act" type="button" onclick="nudgeClipTrim('out', -0.5)">Out -0.5s</button>
        <button class="tl-act" type="button" onclick="nudgeClipTrim('out', 0.5)">Out +0.5s</button>
        <button class="tl-act" type="button" id="tlMuteBtn" onclick="toggleSelectedClipMute()">${cl.mute_audio ? '🔇 Unmute' : '🔊 Mute'}</button>
        <button class="tl-act" type="button" onclick="moveSelectedClip(-1)">◀</button>
        <button class="tl-act" type="button" onclick="moveSelectedClip(1)">▶</button>
        <button class="tl-act" type="button" onclick="duplicateSelectedClip()">⧉ Duplikat</button>
        <button class="tl-act danger" type="button" onclick="removeClip(selectedClipIdx)">✕ Hapus</button>
      `;
    } else {
      bar.classList.remove('show');
    }
  }
  updateUndoRedoBtns();
  syncPlayheadUI(false);
}

function renderClipsList() {
  const el = document.getElementById('clipsList');
  const total = Math.max(0, clips.reduce((s, c) => s + c.dur, 0) - 0.3 * Math.max(0, clips.length - 1));
  const origMode = isOriginalDurationMode();
  const cardsMode = isCardsDurationMode();
  const customMode = isCustomDurationMode();
  const allowOver = allowsOver60();
  const target = getTargetVideoDur();
  const pill = document.getElementById('totalClipDur');
  pill.textContent = origMode
    ? `${clips.length} klip • ${total.toFixed(1)}s (Asli)`
    : cardsMode
      ? `${clips.length} klip • ${total.toFixed(1)}s / ${target.toFixed(0)}s (Teks)`
      : customMode
        ? `${clips.length} klip • ${total.toFixed(1)}s / ${target.toFixed(0)}s (Custom)`
        : `${clips.length} klip • ${total.toFixed(1)}s / ${target.toFixed(0)}s`;
  pill.style.color = (!allowOver && total > 59.8) ? 'var(--red)' : 'var(--green)';
  renderNleTimeline();
  if (!clips.length) {
    el.innerHTML = origMode
      ? `<div class="pill">Belum ada klip. Klik <b>Pakai Utuh</b> untuk ikuti durasi klip aslinya.</div>`
      : `<div class="pill">Belum ada klip. Klik <b>Sorotan ~60s</b> (target saat ini: ${target.toFixed(1)}s).</div>`;
    return;
  }
  const warn = (!allowOver && total < target * 0.75) ? `<div class="meta-box meta-warn" style="margin-bottom:8px">Total klip (${total.toFixed(1)}s) lebih pendek dari target (${target.toFixed(0)}s). Klik <b>Sorotan ~60s</b> untuk auto-loop atau tambah klip.</div>` : '';
  el.innerHTML = warn + clips.map((c, i) => {
    const modeTag = ((c.fit_mode || c.fitMode) === 'fit') ? 'Fit+Blur' : 'Fill';
    const zoomTag = Math.round((c.video_zoom || 1) * 100) + '%';
    return `
      <div class="clip-row ${selectedClipIdx === i ? 'selected' : ''}" onclick="selectClip(${i})">
        <button class="corner-del" type="button" title="Hapus klip dari timeline" onclick="event.stopPropagation();removeClip(${i})">✕</button>
        <div><b>#${i+1} ${c.src.replace('bahan/','')}</b></div>
        <div style="color:var(--muted);margin-top:3px">${c.t0}s → ${c.t1}s (${c.dur}s, ${c.mute_audio ? 'mute' : 'audio asli'}) • ${modeTag} ${zoomTag}</div>
      </div>
    `;
  }).join('');
  if (typeof saveDraft === 'function') saveDraft();
}

function onBgmChange() {
  const mood = document.getElementById('bgmMoodIn').value;
  const aud = document.getElementById('bgmPreview');
  const wrap = document.getElementById('bgmCustomWrap');
  const vol = Math.min(1.0, (parseInt(document.getElementById('bgmVolIn').value, 10) || 22) / 100.0);
  if (mood === 'custom') {
    wrap.style.display = 'block';
    const nameEl = document.getElementById('bgmCustomName');
    if (bgmCustomSrc && bgmCustomUrl) {
      nameEl.textContent = `Aktif: ${bgmCustomName || bgmCustomSrc}`;
      nameEl.style.color = 'var(--text)';
      aud.src = bgmCustomUrl;
      aud.volume = vol;
      aud.style.display = 'block';
    } else {
      nameEl.textContent = 'Mendukung semua format audio: MP3, WAV, M4A, AAC, OGG, OPUS, FLAC, AMR, dll.';
      nameEl.style.color = 'var(--muted)';
      aud.pause();
      aud.removeAttribute('src');
      aud.style.display = 'none';
    }
    return;
  }
  wrap.style.display = 'none';
  if (mood === 'none') {
    aud.pause();
    aud.removeAttribute('src');
    aud.style.display = 'none';
  } else {
    aud.src = `/files/sounds/repostium_${mood}.m4a`;
    aud.volume = vol;
    aud.style.display = 'block';
  }
}

async function uploadCustomBgm(files) {
  if (!files || !files.length) return;
  const f = files[0];
  const nameEl = document.getElementById('bgmCustomName');
  nameEl.textContent = `Mengunggah ${f.name}...`;
  const fd = new FormData();
  fd.append('file', f);
  const res = await fetch('/api/upload-bgm', { method: 'POST', body: fd });
  const d = await res.json();
  if (!res.ok || !d.src) {
    alert(d.error || 'Gagal mengunggah file audio custom.');
    onBgmChange();
    return;
  }
  bgmCustomSrc = d.src;
  bgmCustomUrl = d.url;
  bgmCustomName = d.dur > 0 ? `${d.name} (${d.dur}s)` : d.name;
  document.getElementById('bgmMoodIn').value = 'custom';
  onBgmChange();
  saveDraft();
}

function onPickBahanAudio(src) {
  if (!src) return;
  const m = bahan.find(b => b.src === src);
  if (!m) return;
  bgmCustomSrc = m.src;
  bgmCustomUrl = `/files/bahan/${encodeURIComponent(m.name)}`;
  bgmCustomName = m.dur > 0 ? `${m.name} (${m.dur}s)` : m.name;
  document.getElementById('bgmMoodIn').value = 'custom';
  const sel = document.getElementById('bgmBahanSelect');
  if (sel) sel.value = m.src;
  onBgmChange();
  saveDraft();
}

function clearCustomBgm() {
  bgmCustomSrc = '';
  bgmCustomUrl = '';
  bgmCustomName = '';
  const sel = document.getElementById('bgmBahanSelect');
  if (sel) sel.value = '';
  const fin = document.getElementById('bgmFileIn');
  if (fin) fin.value = '';
  document.getElementById('bgmMoodIn').value = 'none';
  onBgmChange();
  renderBahanList();
  saveDraft();
}

function onBgmVolChange() {
  const v = parseInt(document.getElementById('bgmVolIn').value, 10) || 22;
  document.getElementById('bgmVolVal').textContent = v;
  const aud = document.getElementById('bgmPreview');
  aud.volume = Math.min(1.0, v / 100.0);
}

async function startRender(autoCleanup) {
  const validCards = cards.filter(c => c.text.trim()).map(c => ({ text: c.text.trim().toUpperCase(), dur: parseFloat(c.dur) || 5.0 }));
  if (!validCards.length) return alert('Isi minimal 1 kartu teks.');
  const bgmMood = document.getElementById('bgmMoodIn').value || 'none';
  if (bgmMood === 'custom' && !bgmCustomSrc) {
    return alert('Mode Audio Custom dipilih. Upload file audio custom atau pilih audio dari bahan/ terlebih dahulu.');
  }
  if (!clips.length) autoFillClips('highlights');
  if (!clips.length) return alert('Tambahkan minimal 1 klip video/foto dari bahan/.');
  const totalClip = Math.max(0, clips.reduce((s, c) => s + c.dur, 0) - 0.3 * Math.max(0, clips.length - 1));
  const origMode = isOriginalDurationMode();
  const targetDur = getTargetVideoDur();
  if (!origMode && totalClip < targetDur * 0.70) {
    if (!confirm(`Total klip saat ini baru ${totalClip.toFixed(1)}s (target ${targetDur.toFixed(0)}s). Klik Cancel lalu tekan 'Highlight ~60s' jika ingin penuh ~1 menit, atau OK untuk tetap render ${totalClip.toFixed(1)}s.`)) return;
  }

  const slug = document.getElementById('slugIn').value.trim() || 'berita_repostium';
  if (bannerCfg.mode === 'custom_png' && !bannerCfg.customTemplate) {
    return alert('Mode Upload PNG dipilih. Pilih file PNG/gambar template terlebih dahulu.');
  }
  const bgmVol = (parseInt(document.getElementById('bgmVolIn').value, 10) || 22) / 100.0;
  const tagsStr = document.getElementById('tagsIn').value.trim() || '#Repostium #RepostiumMedia';
  const capBudget = Math.max(120, 495 - tagsStr.length - 2);
  let rawCap = validCards.map(c => c.text).join('\n\n');
  if (rawCap.length > capBudget) rawCap = rawCap.slice(0, capBudget - 1).replace(/\s+\S*$/, '') + '…';
  const cfg = {
    slug,
    source: document.getElementById('sourceIn').value.trim() || 'sc/',
    textbox_template: 'repostium_textbox.png',
    bgm: { mood: bgmMood, volume: bgmVol, src: bgmMood === 'custom' ? bgmCustomSrc : '' },
    box_x: +boxX.toFixed(4),
    box_y: +boxY.toFixed(6),
    box_scale: +boxScale.toFixed(3),
    cap_duration: !allowsOver60(),
    banner: {
      mode: bannerCfg.mode || 'official',
      shape: bannerCfg.shape || 'classic',
      bg_color: bannerCfg.bgColor || '#FED815',
      text_color: bannerCfg.textColor || '#0B0D11',
      accent_color: bannerCfg.accentColor || '#11141B',
      tab_bg_color: bannerCfg.tabBgColor || '#0E1117',
      tab_text_color: bannerCfg.tabTextColor || '#FFFFFF',
      opacity: +(Number(bannerCfg.opacity) || 1.0).toFixed(2),
      corner_radius: parseInt(bannerCfg.cornerRadius, 10) || 0,
      brand_text: (bannerCfg.brandText || '').trim(),
      font_family: bannerCfg.fontFamily || 'default',
      show_brand: bannerCfg.showBrand !== false,
      show_source_tab: bannerCfg.showSourceTab !== false,
      brand_logo: bannerCfg.brandLogo || '',
      custom_template: bannerCfg.customTemplate || '',
      text_y_offset: parseInt(bannerCfg.textYOffset, 10) || 0,
    },
    cards: validCards,
    clips,
    metadata: {
      youtube_title: (document.getElementById('ytTitleIn').value.trim() || validCards[0].text).slice(0, 70),
      facebook_caption: rawCap,
      hashtags: tagsStr,
      pinned_comment: document.getElementById('pinIn').value.trim(),
    },
  };
  const rBtns = [document.getElementById('renderBtn'), document.getElementById('renderCleanBtn'), document.getElementById('topExportBtn')].filter(Boolean);
  rBtns.forEach(b => b.disabled = true);
  switchLeftTab('export');
  document.getElementById('resultCard').style.display = 'none';
  await fetch('/api/render', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ config: cfg, auto_cleanup: autoCleanup }),
  });
  pollStatus();
}

async function pollStatus() {
  const res = await fetch('/api/status');
  const st = await res.json();
  const lb = document.getElementById('logBox');
  const rBtns = [document.getElementById('renderBtn'), document.getElementById('renderCleanBtn'), document.getElementById('topExportBtn')].filter(Boolean);
  if (st.logs && st.logs.length) {
    lb.textContent = st.logs.join('\n') + (st.error ? `\nERROR: ${st.error}` : '');
    lb.scrollTop = lb.scrollHeight;
  }
  if (st.running) {
    rBtns.forEach(b => b.disabled = true);
    document.getElementById('renderBtn').textContent = 'Sedang merender di server...';
    setTimeout(pollStatus, 1000);
  } else {
    rBtns.forEach(b => b.disabled = false);
    document.getElementById('renderBtn').innerHTML = '<svg class="ico" viewBox="0 0 24 24"><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/></svg>Ekspor ke hasil/ (Tahan QC)';
    if (st.status === 'done' && st.video_url) {
      document.getElementById('resultCard').style.display = 'block';
      const curSrc = document.getElementById('resVideo').getAttribute('data-url') || '';
      if (curSrc !== st.video_url) {
        document.getElementById('resVideo').setAttribute('data-url', st.video_url);
        document.getElementById('resVideo').src = st.video_url + '?_=' + Date.now();
      }
      if (st.qc_url) {
        document.getElementById('qcImg').src = st.qc_url + '?_=' + Date.now();
        document.getElementById('qcLink').href = st.qc_url;
      }
      document.getElementById('resMeta').value = st.metadata_text || '';
      loadBahan();
    }
  }
}

async function runCleanup() {
  if (!confirm('Hapus semua file mentah di bahan/ dan file sementara di tmp/? (File di hasil/ tetap aman)')) return;
  const res = await fetch('/api/cleanup', { method: 'POST' });
  const d = await res.json();
  alert(`Selesai! bahan/ terhapus: ${d.bahan_removed}, tmp/ terhapus: ${d.tmp_removed}.`);
  activeMedia = null; clips = []; clipsAuto = false;
  document.getElementById('stageBgImg').style.display = 'none';
  document.getElementById('stageEmptyHint').style.display = 'flex';
  document.getElementById('frameScrubWrap').style.display = 'none';
  saveDraft();
  renderClipsList(); loadBahan();
}

function saveDraft() {
  try {
    localStorage.setItem('repostium_draft_v1', JSON.stringify({
      rawScript: document.getElementById('rawScriptIn').value,
      source: document.getElementById('sourceIn').value,
      slug: document.getElementById('slugIn').value,
      ytTitle: document.getElementById('ytTitleIn').value,
      tags: document.getElementById('tagsIn').value,
      pin: document.getElementById('pinIn').value,
      bgmMood: document.getElementById('bgmMoodIn').value,
      bgmVol: document.getElementById('bgmVolIn').value,
      bgmCustomSrc,
      bgmCustomName,
      bgmCustomUrl,
      targetDur: document.getElementById('targetDurIn').value,
      boxX,
      boxY,
      boxScale,
      cards,
      clips,
      clipsAuto,
      lastAutoMode,
      bannerCfg,
    }));
  } catch (e) {}
}

function restoreDraft() {
  try {
    const raw = localStorage.getItem('repostium_draft_v1');
    if (!raw) return;
    const d = JSON.parse(raw);
    if (d.rawScript !== undefined) document.getElementById('rawScriptIn').value = d.rawScript;
    if (d.source) document.getElementById('sourceIn').value = d.source;
    if (d.slug) document.getElementById('slugIn').value = d.slug;
    if (d.ytTitle !== undefined) document.getElementById('ytTitleIn').value = d.ytTitle;
    if (d.tags) document.getElementById('tagsIn').value = d.tags;
    if (d.pin) document.getElementById('pinIn').value = d.pin;
    if (d.bgmCustomSrc) bgmCustomSrc = d.bgmCustomSrc;
    if (d.bgmCustomName) bgmCustomName = d.bgmCustomName;
    if (d.bgmCustomUrl) bgmCustomUrl = d.bgmCustomUrl;
    if (d.bgmMood) { document.getElementById('bgmMoodIn').value = d.bgmMood; onBgmChange(); }
    if (d.bgmVol) { document.getElementById('bgmVolIn').value = d.bgmVol; onBgmVolChange(); }
    if (d.targetDur) document.getElementById('targetDurIn').value = d.targetDur;
    if (typeof d.boxX === 'number') boxX = d.boxX;
    if (typeof d.boxY === 'number') boxY = d.boxY;
    if (typeof d.boxScale === 'number') boxScale = d.boxScale;
    if (Array.isArray(d.cards) && d.cards.length) cards = d.cards;
    if (Array.isArray(d.clips)) clips = d.clips;
    clipsAuto = !!d.clipsAuto;
    if (d.lastAutoMode) lastAutoMode = d.lastAutoMode;
    if (d.bannerCfg && typeof d.bannerCfg === 'object') bannerCfg = Object.assign({}, bannerCfg, d.bannerCfg);
  } catch (e) {}
}

['rawScriptIn','sourceIn','slugIn','ytTitleIn','tagsIn','pinIn','bgmMoodIn','bgmVolIn'].forEach(id => {
  const el = document.getElementById(id);
  if (el) el.addEventListener('input', saveDraft);
});

function applyTheme(theme) {
  const t = theme === 'light' ? 'light' : 'dark';
  if (t === 'light') document.documentElement.setAttribute('data-theme', 'light');
  else document.documentElement.removeAttribute('data-theme');
  const icon = document.getElementById('themeIcon');
  const label = document.getElementById('themeLabel');
  if (icon) {
    icon.innerHTML = t === 'light'
      ? '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>'
      : '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>';
  }
  if (label) label.textContent = t === 'light' ? 'Gelap' : 'Terang';
  try { localStorage.setItem('repostium_web_theme', t); } catch (e) {}
}

function toggleTheme() {
  const cur = document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark';
  applyTheme(cur === 'light' ? 'dark' : 'light');
}

try { applyTheme(localStorage.getItem('repostium_web_theme') || 'dark'); } catch (e) { applyTheme('dark'); }
restoreDraft();
syncBannerUI();
refreshBannerPresetDropdown('');
applyBoxPosition();
renderCardsEditor();
updateLivePreview();
loadBahan().then(() => {
  const avail = new Set(bahan.map(b => b.src));
  const before = clips.length;
  clips = clips.filter(c => avail.has(c.src));
  if (clips.length !== before) { clipsAuto = false; saveDraft(); renderClipsList(); }
});
renderClipsList();
pollStatus();
</script>
</body>
</html>
"""


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _safe_write(self, data: bytes):
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    def _send_json(self, obj, code=200):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self._safe_write(raw)

    def _read_json(self) -> dict:
        n = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(n).decode("utf-8")) if n > 0 else {}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/":
            raw = HTML_UI.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self._safe_write(raw)
            return

        if path == "/api/bahan":
            self._send_json(list_bahan_items())
            return

        if path == "/api/status":
            with JOB_LOCK:
                self._send_json(dict(JOB_STATE))
            return

        if path == "/api/frame":
            qs = parse_qs(parsed.query)
            fname = qs.get("file", [""])[0]
            t = float(qs.get("t", ["0"])[0])
            target = safe_resolve(BAHAN_DIR, fname)
            if not target or not target.exists():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            jpg = extract_frame_jpeg(target, t)
            if not jpg:
                self.send_error(HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(jpg)))
            self.end_headers()
            self._safe_write(jpg)
            return

        if (
            path.startswith("/files/hasil/")
            or path.startswith("/files/tmp/")
            or path.startswith("/files/sounds/")
            or path.startswith("/files/bgm/")
            or path.startswith("/files/banner/")
            or path.startswith("/files/bahan/")
            or path.startswith("/files/assets/")
        ):
            if path.startswith("/files/hasil/"):
                base, rel = HASIL_DIR, unquote(path[len("/files/hasil/"):])
            elif path.startswith("/files/tmp/"):
                base, rel = TMP_DIR, unquote(path[len("/files/tmp/"):])
            elif path.startswith("/files/sounds/"):
                base, rel = SOUNDS_DIR, unquote(path[len("/files/sounds/"):])
            elif path.startswith("/files/bgm/"):
                base, rel = BGM_CUSTOM_DIR, unquote(path[len("/files/bgm/"):])
            elif path.startswith("/files/banner/"):
                base, rel = BANNER_ASSETS_DIR, unquote(path[len("/files/banner/"):])
            elif path.startswith("/files/assets/"):
                base, rel = ASSETS_DIR, unquote(path[len("/files/assets/"):])
            else:
                base, rel = BAHAN_DIR, unquote(path[len("/files/bahan/"):])
            target = safe_resolve(base, rel)
            if not target or not target.exists() or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            ctype, _ = mimetypes.guess_type(str(target))
            ext_map = {
                ".m4a": "audio/mp4",
                ".mp3": "audio/mpeg",
                ".wav": "audio/wav",
                ".ogg": "audio/ogg",
                ".oga": "audio/ogg",
                ".opus": "audio/opus",
                ".flac": "audio/flac",
                ".aac": "audio/aac",
                ".amr": "audio/amr",
                ".weba": "audio/webm",
                ".webm": "audio/webm",
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
                ".gif": "image/gif",
                ".ttf": "font/ttf",
            }
            ctype = ext_map.get(target.suffix.lower(), ctype)
            size = target.stat().st_size
            rng = self.headers.get("Range", "")
            if rng.startswith("bytes="):
                spec = rng[6:].split(",", 1)[0].strip()
                s_str, _, e_str = spec.partition("-")
                start = int(s_str) if s_str else 0
                end = int(e_str) if e_str else size - 1
                start = max(0, min(start, size - 1))
                end = max(start, min(end, size - 1))
                length = end - start + 1
                with open(target, "rb") as fp:
                    fp.seek(start)
                    chunk = fp.read(length)
                self.send_response(206)
                self.send_header("Content-Type", ctype or "application/octet-stream")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(len(chunk)))
                self.end_headers()
                self._safe_write(chunk)
                return

            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self._safe_write(data)
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        path = urlparse(self.path).path

        if path == "/api/parse-script":
            data = self._read_json()
            self._send_json(parse_timestamped_script(data.get("raw_text", "")))
            return

        if path == "/api/detect-source":
            data = self._read_json()
            self._send_json({"source": detect_source_from_text(data.get("raw_text", ""))})
            return

        if path == "/api/check-meta":
            data = self._read_json()
            combined = f"{data.get('title', '')} {data.get('narration', '')}"
            self._send_json({"issues": check_meta_safety(combined)})
            return

        if path == "/api/soften-meta":
            data = self._read_json()
            self._send_json({
                "title": auto_soften_text(data.get("title", "")),
                "narration": auto_soften_text(data.get("narration", "")),
            })
            return

        if path == "/api/delete-bahan":
            data = self._read_json()
            fname = Path(str(data.get("name", ""))).name
            target = safe_resolve(BAHAN_DIR, fname) if fname else None
            removed = False
            if target and target.exists() and target.is_file():
                target.unlink(missing_ok=True)
                removed = True
                _log(f"[BAHAN] Dihapus: {fname}")
            self._send_json({"removed": removed, "name": fname})
            return

        if path == "/api/upload":
            BAHAN_DIR.mkdir(exist_ok=True)
            ctype = self.headers.get("Content-Type", "")
            clen = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(clen)
            raw_msg = f"Content-Type: {ctype}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + body
            msg = BytesParser(policy=email_default_policy).parsebytes(raw_msg)
            saved = []
            if msg.is_multipart():
                for part in msg.iter_parts():
                    fname = part.get_filename()
                    if fname:
                        clean_name = Path(fname).name
                        payload = part.get_payload(decode=True) or b""
                        (BAHAN_DIR / clean_name).write_bytes(payload)
                        saved.append(clean_name)
            if saved:
                _log(f"[UPLOAD] Masuk ke bahan/: {', '.join(saved)}")
            self._send_json({"saved": saved})
            return

        if path == "/api/upload-bgm":
            BGM_CUSTOM_DIR.mkdir(parents=True, exist_ok=True)
            ctype = self.headers.get("Content-Type", "")
            clen = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(clen)
            raw_msg = f"Content-Type: {ctype}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + body
            msg = BytesParser(policy=email_default_policy).parsebytes(raw_msg)
            saved_path = None
            if msg.is_multipart():
                for part in msg.iter_parts():
                    fname = part.get_filename()
                    if fname:
                        clean_name = Path(fname).name
                        payload = part.get_payload(decode=True) or b""
                        dest = BGM_CUSTOM_DIR / clean_name
                        dest.write_bytes(payload)
                        saved_path = dest
                        break
            if not saved_path:
                self._send_json({"error": "Tidak ada file audio yang diterima."}, code=400)
                return
            dur = 0.0
            has_audio = False
            try:
                info = ffprobe_info(saved_path)
                streams = info.get("streams", [])
                has_audio = any(s.get("codec_type") == "audio" for s in streams)
                dur = round(float(info.get("format", {}).get("duration", 0)), 2)
            except Exception:
                has_audio = False
            if not has_audio:
                saved_path.unlink(missing_ok=True)
                self._send_json({"error": f"File '{saved_path.name}' tidak memiliki stream audio yang valid."}, code=400)
                return
            _log(f"[BGM CUSTOM] {saved_path.name} ({dur}s)")
            self._send_json({
                "src": f".studio/bgm_custom/{saved_path.name}",
                "url": f"/files/bgm/{quote(saved_path.name)}",
                "name": saved_path.name,
                "dur": dur,
            })
            return

        if path == "/api/upload-banner-asset":
            BANNER_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
            ctype = self.headers.get("Content-Type", "")
            clen = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(clen)
            raw_msg = f"Content-Type: {ctype}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + body
            msg = BytesParser(policy=email_default_policy).parsebytes(raw_msg)
            saved_path = None
            if msg.is_multipart():
                for part in msg.iter_parts():
                    fname = part.get_filename()
                    if fname:
                        clean_name = f"{int(time.time())}_{Path(fname).name}"
                        payload = part.get_payload(decode=True) or b""
                        dest = BANNER_ASSETS_DIR / clean_name
                        dest.write_bytes(payload)
                        saved_path = dest
                        break
            if not saved_path:
                self._send_json({"error": "Tidak ada file gambar yang diterima."}, code=400)
                return
            try:
                with Image.open(saved_path) as im:
                    im.verify()
            except Exception:
                saved_path.unlink(missing_ok=True)
                self._send_json({"error": f"File '{saved_path.name}' bukan gambar PNG/JPG/WEBP yang valid."}, code=400)
                return
            _log(f"[BANNER ASSET] {saved_path.name}")
            self._send_json({
                "src": f".studio/banner_assets/{saved_path.name}",
                "url": f"/files/banner/{quote(saved_path.name)}",
                "name": saved_path.name,
            })
            return

        if path == "/api/render":
            data = self._read_json()
            with JOB_LOCK:
                if JOB_STATE["running"]:
                    self._send_json({"error": "Render sedang berjalan"}, code=409)
                    return
            th = threading.Thread(target=run_render_thread, args=(data["config"], bool(data.get("auto_cleanup", False))), daemon=True)
            th.start()
            self._send_json({"started": True})
            return

        if path == "/api/cleanup":
            stats = cleanup_workspace(clean_bahan=True, clean_tmp=True)
            _log(f"[CLEANUP] {stats}")
            self._send_json(stats)
            return

        self.send_error(HTTPStatus.NOT_FOUND)


class ReusableHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)) or (
            isinstance(exc, OSError) and getattr(exc, "winerror", None) in (10053, 10054)
        ):
            return
        super().handle_error(request, client_address)


def _get_lan_ip() -> str:
    """Detect local WiFi/LAN IPv4 address for access from other devices on same WiFi."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return ""


def main():
    ap = argparse.ArgumentParser(description="Repostium Media Interactive Local Web Studio.")
    ap.add_argument("--host", default="0.0.0.0", help="Bind host (default 0.0.0.0 agar bisa diakses dari HP lain di WiFi yang sama)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--log-file", default="", help="Write stdout/stderr logs to file (for background mode)")
    ap.add_argument("--pid-file", default="", help="Write server PID to file and remove on exit")
    args = ap.parse_args()

    if args.log_file:
        lf = Path(args.log_file)
        lf.parent.mkdir(parents=True, exist_ok=True)
        fp = open(lf, "a", encoding="utf-8", buffering=1)
        sys.stdout = fp
        sys.stderr = fp

    pid_path = Path(args.pid_file) if args.pid_file else None
    if pid_path:
        pid_path.parent.mkdir(parents=True, exist_ok=True)
        pid_path.write_text(str(os.getpid()), encoding="utf-8")

        def _rm_pid():
            try:
                if pid_path.exists() and pid_path.read_text(encoding="utf-8").strip() == str(os.getpid()):
                    pid_path.unlink()
            except Exception:
                pass
        atexit.register(_rm_pid)

    local_host = "127.0.0.1" if args.host in ("0.0.0.0", "::", "") else args.host
    local_url = f"http://{local_host}:{args.port}"
    lan_ip = _get_lan_ip() if args.host in ("0.0.0.0", "::", "") else ""
    lan_url = f"http://{lan_ip}:{args.port}" if lan_ip else ""

    srv = ReusableHTTPServer((args.host, args.port), StudioHandler)

    def _on_sigterm(_signum, _frame):
        _log("[SERVER] Menerima sinyal berhenti, menutup server...")
        threading.Thread(target=srv.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _on_sigterm)

    _log(f"[SERVER] Repostium Studio aktif (PID: {os.getpid()}) | Lokal: {local_url}" + (f" | WiFi/HP Lain: {lan_url}" if lan_url else ""))
    if is_termux():
        _log(f"[SERVER] Tip Termux: Buka {local_url} di HP ini" + (f", atau {lan_url} dari HP lain di WiFi yang sama." if lan_url else "."))
    if not args.no_browser:
        def _open():
            if is_termux():
                opener = shutil.which("termux-open-url")
                if opener:
                    subprocess.Popen([opener, local_url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            try:
                webbrowser.open(local_url)
            except Exception:
                pass
        threading.Timer(0.6, _open).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        _log("[SERVER] Studio dihentikan (KeyboardInterrupt).")
    finally:
        srv.server_close()
        _log("[SERVER] Server berhenti.")


if __name__ == "__main__":
    main()
