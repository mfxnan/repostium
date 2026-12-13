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
from urllib.parse import parse_qs, urlparse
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
SOUNDS_DIR = REPO_ROOT / "assets" / "sounds"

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
<title>Repostium Studio — Original Audio + Textbox</title>
<style>
  :root{--bg:#0b0d12;--card:#141821;--line:#252c3b;--yellow:#FED815;--y2:#E0B80B;--text:#eef2f8;--muted:#93a0b8;--red:#ff5a5f;--green:#2ecc71;}
  *{box-sizing:border-box;margin:0;padding:0;font-family:Inter,system-ui,-apple-system,sans-serif}
  body{background:var(--bg);color:var(--text);min-height:100vh;padding:16px}
  header{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;padding:14px 18px;background:var(--card);border:1px solid var(--line);border-radius:16px;margin-bottom:16px}
  .brand{display:flex;align-items:center;gap:12px}
  .logo{background:#090b0f;border:1px solid rgba(255,255,255,.12);padding:8px 14px;border-radius:10px;font-weight:900;font-size:20px;letter-spacing:-.5px}
  .logo em{font-style:normal;color:var(--yellow)}
  .badge{font-size:11.5px;color:#0b0d11;background:var(--yellow);padding:4px 10px;border-radius:99px;font-weight:800}
  .grid{display:grid;grid-template-columns:340px 1fr;gap:16px;align-items:start}
  .grid.show-censor{grid-template-columns:340px 1fr 370px}
  @media(max-width:1180px){.grid,.grid.show-censor{grid-template-columns:1fr}}
  .card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;margin-bottom:14px}
  h2{font-size:13.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--yellow);margin-bottom:12px;display:flex;align-items:center;justify-content:space-between;gap:8px}
  label{display:block;font-size:12px;color:var(--muted);margin:9px 0 4px}
  input,textarea,select{width:100%;background:#0c0f16;color:var(--text);border:1px solid var(--line);border-radius:10px;padding:8px 10px;font-size:13px;outline:none}
  input:focus,textarea:focus,select:focus{border-color:var(--yellow)}
  textarea{resize:vertical;min-height:66px;line-height:1.4}
  .row{display:flex;gap:8px;align-items:center}
  .btn{border:none;border-radius:10px;padding:8px 13px;font-weight:700;font-size:12.5px;cursor:pointer;transition:.15s}
  .btn-yellow{background:linear-gradient(90deg,var(--yellow),var(--y2));color:#0b0d11}
  .btn-ghost{background:#1c2230;color:var(--text);border:1px solid var(--line)}
  .btn-red{background:rgba(255,90,95,.15);color:#ff8a8e;border:1px solid rgba(255,90,95,.35)}
  .btn-green{background:rgba(46,204,113,.16);color:#65e69b;border:1px solid rgba(46,204,113,.38)}
  .btn-sm{padding:5px 9px;font-size:11.5px}
  .media-item{display:flex;justify-content:space-between;align-items:center;padding:8px 10px;background:#0c0f16;border:1px solid var(--line);border-radius:10px;margin-bottom:7px;cursor:pointer}
  .media-item.active{border-color:var(--yellow);background:#171b24}
  .meta-box{margin-top:8px;padding:10px;border-radius:10px;font-size:12px;line-height:1.45}
  .meta-ok{background:rgba(46,204,113,.12);border:1px solid rgba(46,204,113,.35);color:#9bf2be}
  .meta-warn{background:rgba(255,90,95,.12);border:1px solid rgba(255,90,95,.38);color:#ffb3b5}
  .canvas-wrap{position:relative;width:300px;height:533px;margin:0 auto;border-radius:14px;overflow:hidden;background:#050608;border:2px solid var(--line);user-select:none}
  canvas{display:block;width:300px;height:533px;cursor:crosshair;touch-action:none}
  .preview-banner{position:absolute;left:11px;right:11px;bottom:48px;background:linear-gradient(90deg,#EAC91B,#E0B80B);color:#0b0d11;border-radius:8px;padding:10px;pointer-events:none;box-shadow:0 6px 18px rgba(0,0,0,.45)}
  .preview-banner .ptab{display:inline-block;background:#0b0d11;color:#fff;font-size:8px;letter-spacing:.18em;padding:3px 7px;border-radius:4px;font-weight:800;margin-bottom:6px;text-transform:none}
  .preview-banner .ptxt{font-size:12.5px;font-weight:900;line-height:1.15;text-transform:uppercase}
  .preview-footer{position:absolute;left:11px;right:11px;bottom:13px;height:29px;background:linear-gradient(90deg,#EAC91B,#E0B80B);border-radius:6px;display:flex;align-items:center;justify-content:space-between;padding:0 8px;color:#0b0d11;font-size:9px;font-weight:800;pointer-events:none}
  .clip-row,.card-row{padding:9px 10px;background:#0c0f16;border:1px solid var(--line);border-radius:10px;margin-bottom:8px;font-size:12px}
  .card-row.selected{border-color:var(--yellow)}
  .log-box{background:#07090e;border:1px solid var(--line);border-radius:10px;padding:10px;height:150px;overflow:auto;font-family:ui-monospace,monospace;font-size:11.5px;color:#b8c6de;white-space:pre-wrap}
  .pill{display:inline-block;padding:2px 8px;border-radius:99px;font-size:11px;background:#1e2534;color:var(--muted)}
  .dropzone{border:1.5px dashed var(--line);border-radius:12px;padding:11px;text-align:center;font-size:12px;color:var(--muted);cursor:pointer;margin-bottom:10px}
  .dropzone:hover{border-color:var(--yellow);color:var(--text)}
</style>
</head>
<body>
<header>
  <div class="brand">
    <div class="logo">Repost<em>ium</em></div>
    <div>
      <div style="font-weight:800;font-size:15px">Interactive Studio (Audio Asli + Textbox Statis)</div>
      <div style="font-size:12px;color:var(--muted)">Tanpa Voiceover • bahan/ → tmp/ (QC) → hasil/ (auto-bersih)</div>
    </div>
  </div>
  <div class="row">
    <span class="badge">9:16 • MAX 60s • ORIGINAL AUDIO</span>
    <button class="btn btn-red btn-sm" onclick="runCleanup()">🧹 Bersihkan bahan/ &amp; tmp/</button>
  </div>
</header>

<div class="grid" id="mainGrid">
  <!-- COLUMN 1: BAHAN & CLIPS -->
  <div>
    <div class="card">
      <h2>1. Bahan Mentah (bahan/) <button class="btn btn-ghost btn-sm" onclick="loadBahan()">Refresh</button></h2>
      <div class="dropzone" onclick="document.getElementById('fileIn').click()">
        + Upload video / foto ke <b>bahan/</b>
        <input id="fileIn" type="file" multiple style="display:none" onchange="uploadFiles(this.files)">
      </div>
      <div id="bahanList"><div class="pill">Memuat...</div></div>
    </div>

    <div class="card">
      <h2>2. Timeline Klip (Audio Asli Utuh) <span id="totalClipDur" class="pill">0.0s</span></h2>
      <div class="row" style="margin-bottom:8px">
        <label style="margin:0;white-space:nowrap">Target Durasi Akhir:</label>
        <select id="targetDurIn" autocomplete="off" onchange="if(clipsAuto)autoFillClips(lastAutoMode);else renderClipsList();saveDraft();" style="padding:5px 8px;font-size:12px">
          <option value="59.5" selected>~1 Menit (59.5s — Standar Repostium)</option>
          <option value="45">45 Detik</option>
          <option value="30">30 Detik</option>
          <option value="cards">Ikuti Total Detik Kartu Teks</option>
        </select>
      </div>
      <div id="clipsList" style="max-height:310px;overflow:auto"></div>
      <div class="row" style="margin-top:8px;flex-wrap:wrap">
        <button class="btn btn-yellow btn-sm" style="flex:1" onclick="autoFillClips('highlights')">⚡ Highlight ~60s</button>
        <button class="btn btn-ghost btn-sm" onclick="autoFillClips('continuous')">▶ 1 Klip Utuh</button>
        <button class="btn btn-ghost btn-sm" onclick="blurTopTextAll()">🕶 Blur Teks Atas</button>
        <button class="btn btn-red btn-sm" onclick="clips=[];clipsAuto=false;renderClipsList()">✕</button>
      </div>
      <div style="margin-top:8px">
        <button class="btn btn-ghost btn-sm" id="toggleCensorBtn" style="width:100%" onclick="toggleManualCensor()">🎛 Tampilkan Sensor &amp; Potong Manual</button>
      </div>
    </div>
  </div>

  <!-- COLUMN 2: SUMBER, KARTU TEKS BERGANTI & RENDER -->
  <div>
    <div class="card">
      <h2>3. Sumber &amp; Kartu Teks Kotak Kuning <span id="cardCountPill" class="pill">2 kartu</span></h2>
      <div class="row" style="align-items:flex-end;flex-wrap:wrap">
        <div style="flex:1.4;min-width:210px">
          <label>Label Sumber di Tab Gelap (default: sc/)</label>
          <div class="row">
            <input id="sourceIn" value="sc/" oninput="updateLivePreview();saveDraft()">
            <button class="btn btn-ghost btn-sm" style="white-space:nowrap" onclick="detectSourceOnly()" title="Deteksi @akun dari naskah di bawah">🔍 Deteksi</button>
            <button class="btn btn-ghost btn-sm" onclick="document.getElementById('sourceIn').value='sc/';updateLivePreview();saveDraft()" title="Reset ke sc/">↺</button>
          </div>
        </div>
        <div style="flex:1;min-width:160px">
          <label>Slug Project</label>
          <input id="slugIn" value="berita_repostium">
        </div>
      </div>

      <label>Tempel Cepat Format Timestamp (00–05 DETIK Judul, 05–10 DETIK Keterangan, ...)</label>
      <textarea id="rawScriptIn" style="min-height:92px" placeholder="00–05 DETIK&#10;JUDUL BERITA UTAMA&#10;&#10;05–10 DETIK&#10;Keterangan pertama..."></textarea>
      <div class="row" style="margin-top:6px;margin-bottom:8px">
        <button class="btn btn-yellow btn-sm" onclick="parseRawScript()">⚡ Parse Otomatis (Kartu &amp; Judul Saja)</button>
      </div>

      <label>Daftar Kartu Teks Keterangan (Kartu #1 = 5 Detik Judul, Kartu #2..N = Keterangan)</label>
      <div id="cardsEditor"></div>
      <div class="row" style="margin-top:6px">
        <button class="btn btn-ghost btn-sm" onclick="addCard()">+ Tambah Kartu Keterangan</button>
        <button class="btn btn-ghost btn-sm" onclick="softenAllCards()">✨ Perhalus Kata Sensitif Meta</button>
      </div>

      <div id="metaBox" class="meta-box meta-ok">✓ Semua teks kartu aman dari kata pemicu moderasi Meta.</div>
    </div>

    <div class="card">
      <h2>4. Backsound Identitas, Metadata &amp; Render ke hasil/</h2>
      <div class="row" style="align-items:flex-end;flex-wrap:wrap">
        <div style="flex:2;min-width:180px">
          <label>Suasana Backsound Identitas Repostium (100% Bebas Hak Cipta)</label>
          <select id="bgmMoodIn" onchange="onBgmChange()">
            <option value="none">Tanpa Backsound (Audio Asli Murni)</option>
            <option value="berita">📰 Berita (Tegas &amp; Informatif)</option>
            <option value="kriminal">🚨 Kriminal (Tegang &amp; Investigasi)</option>
            <option value="sedih">😢 Sedih (Haru &amp; Empatik)</option>
            <option value="bahagia">😊 Bahagia (Positif &amp; Hangat)</option>
            <option value="lucu">😄 Lucu (Ceria &amp; Unik)</option>
          </select>
        </div>
        <div style="flex:1;min-width:120px">
          <label>Volume Backsound (<span id="bgmVolVal">22</span>%)</label>
          <input id="bgmVolIn" type="range" min="8" max="45" step="1" value="22" oninput="onBgmVolChange()">
        </div>
      </div>
      <audio id="bgmPreview" controls style="display:none;width:100%;height:34px;margin-top:8px"></audio>

      <label>Judul YouTube Shorts (≤ 70 karakter)</label>
      <input id="ytTitleIn" placeholder="Otomatis dari Kartu #1 jika dikosongkan">
      <div class="row">
        <div style="flex:1">
          <label>Hashtag</label>
          <input id="tagsIn" value="#Repostium #RepostiumMedia #BeritaTerkini #KabarDaerah">
        </div>
        <div style="flex:1">
          <label>Pinned Comment</label>
          <input id="pinIn" value="Menurut kamu bagaimana soal peristiwa ini? Tulis pendapatmu di kolom komentar 👇">
        </div>
      </div>
      <div class="row" style="margin-top:12px">
        <button class="btn btn-yellow" style="flex:1" id="renderBtn" onclick="startRender(false)">🎬 Render ke hasil/ &amp; Tahan tmp/ untuk QC</button>
        <button class="btn btn-green" id="renderCleanBtn" onclick="startRender(true)">🚀 Render + Auto-Bersih</button>
      </div>
      <div style="margin-top:10px">
        <div class="log-box" id="logBox">Siap merender video Repostium (audio asli utuh + kotak teks statis)...</div>
      </div>
    </div>

    <div class="card" id="resultCard" style="display:none">
      <h2>5. Hasil Akhir &amp; QC Visual <button class="btn btn-green btn-sm" onclick="runCleanup()">✓ Lulus QC &amp; Bersihkan bahan/ + tmp/</button></h2>
      <div class="row" style="align-items:flex-start;flex-wrap:wrap">
        <video id="resVideo" controls style="width:210px;border-radius:12px;border:1px solid var(--line)"></video>
        <div style="flex:1;min-width:220px">
          <label style="margin-top:0">QC Contact Sheet (klik gambar untuk perbesar)</label>
          <a id="qcLink" target="_blank"><img id="qcImg" style="width:100%;border-radius:10px;border:1px solid var(--line)"></a>
          <label>Paket Metadata Upload</label>
          <textarea id="resMeta" style="min-height:110px;font-size:11.5px"></textarea>
        </div>
      </div>
    </div>
  </div>

  <!-- COLUMN 3: VISUAL CENSOR BOX EDITOR (HIDDEN BY DEFAULT, TOGGLEABLE) -->
  <div class="card" id="manualCensorCard" style="display:none">
    <h2>Editor Sensor Manual (Mouse / Jari) <button class="btn btn-ghost btn-sm" onclick="toggleManualCensor(false)">✖ Tutup</button></h2>
    <div style="font-size:12px;color:var(--muted);margin-bottom:8px" id="activeMediaLabel">Pilih video/foto di kolom Bahan untuk menggambar kotak blur sensor.</div>
    <div class="canvas-wrap">
      <canvas id="censorCanvas" width="300" height="533"></canvas>
      <div class="preview-banner" id="prevBanner">
        <div class="ptab" id="prevSource">sc/</div>
        <div class="ptxt" id="prevTitle">JUDUL BERITA REPOSTIUM MEDIA</div>
      </div>
      <div class="preview-footer">
        <span><b>Repostium</b> MEDIA</span>
        <span>@repostium.id</span>
      </div>
    </div>

    <div style="margin-top:10px">
      <div class="row">
        <div style="flex:1">
          <label style="margin-top:0">Scrub Frame (<span id="scrubVal">0.0</span>s)</label>
          <input type="range" id="scrubRange" min="0" max="10" step="0.2" value="0" oninput="onScrub()">
        </div>
      </div>
      <div class="row" style="margin-top:6px">
        <div style="flex:1"><label style="margin-top:0">t0 (s)</label><input id="clipT0" type="number" step="0.1" value="0"></div>
        <div style="flex:1"><label style="margin-top:0">t1 (s)</label><input id="clipT1" type="number" step="0.1" value="6"></div>
        <label style="margin:18px 0 0;display:flex;align-items:center;gap:5px;white-space:nowrap">
          <input type="checkbox" id="muteClipChk" style="width:auto"> Mute
        </label>
      </div>
      <div class="row" style="margin-top:8px">
        <button class="btn btn-yellow btn-sm" style="flex:1" onclick="addCurrentClip()">+ Tambah Klip &amp; Sensor</button>
        <button class="btn btn-red btn-sm" onclick="drawnBoxes=[];redrawCanvas()">Hapus Kotak</button>
      </div>
      <div id="boxesInfo" style="margin-top:6px;font-size:11.5px;color:var(--muted)">Kotak sensor: 0 (seret di gambar untuk area blur)</div>
    </div>
  </div>
</div>

<script>
let bahan = [];
let activeMedia = null;
let clips = [];
let clipsAuto = false;
let lastAutoMode = 'highlights';
let drawnBoxes = [];
let bgImage = null;
let dragging = false, sx = 0, sy = 0, cx = 0, cy = 0;
let selectedCardIdx = 0;
let cards = [
  { text: 'JUDUL UTAMA BERITA REPOSTIUM DI SINI', dur: 5.0 },
  { text: 'KETERANGAN LOKASI & KRONOLOGI KEJADIAN BERGANTI DI KOTAK KUNING STATIS INI.', dur: 5.0 },
  { text: 'MENURUT KAMU BAGAIMANA SOAL PERISTIWA INI? TULIS PENDAPATMU DI KOLOM KOMENTAR!', dur: 5.0 },
];

const canvas = document.getElementById('censorCanvas');
const ctx = canvas.getContext('2d');

function renderCardsEditor() {
  const wrap = document.getElementById('cardsEditor');
  document.getElementById('cardCountPill').textContent = `${cards.length} kartu`;
  wrap.innerHTML = cards.map((c, i) => `
    <div class="card-row ${i === selectedCardIdx ? 'selected' : ''}" onclick="selectedCardIdx=${i};updateLivePreview()">
      <div class="row" style="justify-content:space-between;margin-bottom:5px">
        <b>${i === 0 ? 'Kartu #1 (Judul Utama)' : 'Kartu #' + (i+1) + ' (Keterangan)'}</b>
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
  if (typeof saveDraft === 'function') saveDraft();
}

function addCard() {
  cards.push({ text: '', dur: 5.0 });
  selectedCardIdx = cards.length - 1;
  renderCardsEditor();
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

function toggleManualCensor(forceState) {
  const card = document.getElementById('manualCensorCard');
  const grid = document.getElementById('mainGrid');
  const btn = document.getElementById('toggleCensorBtn');
  const show = (typeof forceState === 'boolean') ? forceState : (card.style.display === 'none');
  card.style.display = show ? 'block' : 'none';
  grid.classList.toggle('show-censor', show);
  btn.textContent = show ? '✖ Sembunyikan Sensor & Potong Manual' : '🎛 Tampilkan Sensor & Potong Manual';
  if (show && activeMedia) loadFrame(parseFloat(document.getElementById('scrubRange').value) || 0);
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

function updateLivePreview() {
  const s = document.getElementById('sourceIn').value.trim();
  document.getElementById('prevSource').textContent = s || 'sc/';
  const cur = cards[selectedCardIdx] || cards[0] || { text: '' };
  document.getElementById('prevTitle').textContent = (cur.text || 'TEKS KETERANGAN REPOSTIUM').toUpperCase();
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

function renderBahanList() {
  const box = document.getElementById('bahanList');
  if (!bahan.length) {
    box.innerHTML = '<div class="pill">Folder bahan/ kosong. Upload file atau taruh di bahan/.</div>';
    return;
  }
  box.innerHTML = bahan.map((b, i) => `
    <div class="media-item ${activeMedia && activeMedia.name === b.name ? 'active' : ''}" onclick="selectMedia(${i})">
      <div>
        <div style="font-weight:700;font-size:12.5px">${b.name}</div>
        <div style="font-size:11px;color:var(--muted)">${b.type.toUpperCase()} • ${b.dur}s • ${b.size_mb} MB</div>
      </div>
      <span class="pill">${b.type === 'audio' ? 'Ref Audio' : 'Pilih'}</span>
    </div>
  `).join('');
}

async function loadBahan() {
  const res = await fetch('/api/bahan');
  bahan = await res.json();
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
  if (!m || m.type === 'audio') return;
  activeMedia = m;
  drawnBoxes = [];
  document.getElementById('activeMediaLabel').textContent = `Aktif: ${m.name} (${m.dur}s) — seret untuk kotak blur`;
  const range = document.getElementById('scrubRange');
  range.max = Math.max(0.5, m.dur - 0.1).toFixed(1);
  range.value = 0;
  document.getElementById('clipT0').value = 0;
  document.getElementById('clipT1').value = Math.min(m.dur, 6.0).toFixed(1);
  renderBahanList();
  loadFrame(0);
}

function onScrub() {
  const t = parseFloat(document.getElementById('scrubRange').value);
  document.getElementById('scrubVal').textContent = t.toFixed(1);
  document.getElementById('clipT0').value = t.toFixed(1);
  if (activeMedia) document.getElementById('clipT1').value = Math.min(activeMedia.dur, t + 6.0).toFixed(1);
  loadFrame(t);
}

function loadFrame(t) {
  if (!activeMedia) return;
  const img = new Image();
  img.onload = () => { bgImage = img; redrawCanvas(); };
  img.src = `/api/frame?file=${encodeURIComponent(activeMedia.name)}&t=${t}&_=${Date.now()}`;
}

function redrawCanvas() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (bgImage) ctx.drawImage(bgImage, 0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = 'rgba(255,255,255,0.14)'; ctx.lineWidth = 1;
  [0.25, 0.5, 0.75].forEach(g => {
    ctx.beginPath(); ctx.moveTo(canvas.width*g, 0); ctx.lineTo(canvas.width*g, canvas.height); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, canvas.height*g); ctx.lineTo(canvas.width, canvas.height*g); ctx.stroke();
  });
  drawnBoxes.forEach((b, i) => {
    const x = b[0]*canvas.width, y = b[1]*canvas.height, w = (b[2]-b[0])*canvas.width, h = (b[3]-b[1])*canvas.height;
    ctx.fillStyle = 'rgba(254,216,21,0.28)'; ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = '#FED815'; ctx.lineWidth = 2; ctx.strokeRect(x, y, w, h);
    ctx.fillStyle = '#0b0d11'; ctx.fillRect(x, y, 56, 16);
    ctx.fillStyle = '#FED815'; ctx.font = 'bold 10px sans-serif'; ctx.fillText(`BLUR #${i+1}`, x+4, y+11);
  });
  if (dragging) {
    ctx.strokeStyle = '#fff'; ctx.setLineDash([4,4]);
    ctx.strokeRect(Math.min(sx,cx), Math.min(sy,cy), Math.abs(cx-sx), Math.abs(cy-sy));
    ctx.setLineDash([]);
  }
  document.getElementById('boxesInfo').textContent = `Kotak sensor: ${drawnBoxes.length} (seret di gambar untuk area blur)`;
}

function getCanvasPos(e) {
  const r = canvas.getBoundingClientRect();
  const pt = e.touches && e.touches.length ? e.touches[0] : (e.changedTouches && e.changedTouches.length ? e.changedTouches[0] : e);
  return { x: (pt.clientX - r.left) * (canvas.width / r.width), y: (pt.clientY - r.top) * (canvas.height / r.height) };
}
function startDrag(e) { if (e.cancelable) e.preventDefault(); const p = getCanvasPos(e); sx = cx = p.x; sy = cy = p.y; dragging = true; }
function moveDrag(e) { if (!dragging) return; if (e.cancelable) e.preventDefault(); const p = getCanvasPos(e); cx = p.x; cy = p.y; redrawCanvas(); }
function endDrag(e) {
  if (!dragging) return;
  if (e && e.cancelable) e.preventDefault();
  dragging = false;
  const x1 = Math.max(0, Math.min(sx, cx) / canvas.width), y1 = Math.max(0, Math.min(sy, cy) / canvas.height);
  const x2 = Math.min(1, Math.max(sx, cx) / canvas.width), y2 = Math.min(1, Math.max(sy, cy) / canvas.height);
  if ((x2 - x1) > 0.03 && (y2 - y1) > 0.03) drawnBoxes.push([+x1.toFixed(3), +y1.toFixed(3), +x2.toFixed(3), +y2.toFixed(3)]);
  redrawCanvas();
}
canvas.addEventListener('mousedown', startDrag);
canvas.addEventListener('mousemove', moveDrag);
window.addEventListener('mouseup', endDrag);
canvas.addEventListener('touchstart', startDrag, { passive: false });
canvas.addEventListener('touchmove', moveDrag, { passive: false });
canvas.addEventListener('touchend', endDrag, { passive: false });

function addCurrentClip() {
  if (!activeMedia) return alert('Pilih media di bahan/ dulu.');
  const t0 = parseFloat(document.getElementById('clipT0').value) || 0;
  const t1 = parseFloat(document.getElementById('clipT1').value) || Math.min(activeMedia.dur, t0 + 6);
  const dur = Math.max(1.0, +(t1 - t0).toFixed(2));
  clipsAuto = false;
  clips.push({
    name: `${String(clips.length+1).padStart(2,'0')}_${activeMedia.name.slice(0,16)}`,
    src: activeMedia.src, t0, t1, dur, zoom: [1.0, 1.03],
    mute_audio: document.getElementById('muteClipChk').checked,
    censors: drawnBoxes.map(b => ({ boxes: [[0.0, b], [1.0, b]], strong: true, block: 28 })),
  });
  drawnBoxes = []; redrawCanvas(); renderClipsList();
}

function getTargetVideoDur() {
  const sel = document.getElementById('targetDurIn');
  const mode = sel ? sel.value : '59.5';
  if (mode === 'cards') {
    const sum = cards.reduce((s, c) => s + (parseFloat(c.dur) || 5), 0);
    return Math.min(59.5, Math.max(10.0, sum || 59.5));
  }
  return Math.min(59.5, Math.max(10.0, parseFloat(mode) || 59.5));
}

function blurTopTextAll() {
  if (!clips.length) autoFillClips('highlights');
  const topBox = { boxes: [[0.0, [0.05, 0.02, 0.95, 0.24]], [1.0, [0.05, 0.02, 0.95, 0.24]]], strong: true, block: 24 };
  clips.forEach(c => { c.censors = c.censors || []; c.censors.push(topBox); });
  renderClipsList();
  alert('Blur teks/watermark bawaan di bagian atas ditambahkan ke semua klip!');
}

function autoFillClips(mode = 'highlights') {
  const visuals = bahan.filter(b => b.type !== 'audio');
  if (!visuals.length) return alert('Belum ada video/foto di bahan/.');
  const target = getTargetVideoDur();
  clipsAuto = true;
  lastAutoMode = mode;
  clips = [];
  if (visuals.length === 1) {
    const v = visuals[0];
    if (mode === 'highlights' && v.dur > target + 3.0) {
      // Spread 6 highlights evenly across any video longer than target (e.g. 80s or 9m -> 6 x ~10.17s = 59.5s!)
      const nSeg = 6;
      const segDur = +((target + 0.3 * (nSeg - 1)) / nSeg).toFixed(2);
      const maxStart = Math.max(0, v.dur - segDur);
      for (let i = 0; i < nSeg; i++) {
        const t0 = +((maxStart * i) / Math.max(1, nSeg - 1)).toFixed(2);
        const t1 = +Math.min(v.dur, t0 + segDur).toFixed(2);
        clips.push({ name: `${String(i+1).padStart(2,'0')}_hl_${Math.round(t0)}s`, src: v.src, t0, t1, dur: +(t1 - t0).toFixed(2), zoom: [1.0, 1.03], censors: [] });
      }
    } else {
      const span = +Math.min(v.dur, target).toFixed(2);
      clips.push({ name: `01_${v.name.slice(0,16)}`, src: v.src, t0: 0, t1: span, dur: span, zoom: [1.0, 1.03], censors: [] });
    }
  } else {
    const totalAvail = visuals.reduce((s, v) => s + v.dur, 0);
    const needSum = target + 0.3 * Math.max(0, visuals.length - 1);
    for (let i = 0; i < visuals.length; i++) {
      const v = visuals[i];
      const share = totalAvail <= needSum ? v.dur : Math.min(v.dur, Math.max(2.5, needSum * (v.dur / totalAvail)));
      const span = +share.toFixed(2);
      clips.push({ name: `${String(i+1).padStart(2,'0')}_${v.name.slice(0,16)}`, src: v.src, t0: 0, t1: span, dur: span, zoom: [1.0, 1.03], censors: [] });
    }
  }
  renderClipsList();
}

function renderClipsList() {
  const el = document.getElementById('clipsList');
  const total = Math.max(0, clips.reduce((s, c) => s + c.dur, 0) - 0.3 * Math.max(0, clips.length - 1));
  const target = getTargetVideoDur();
  const pill = document.getElementById('totalClipDur');
  pill.textContent = `${clips.length} klip • ${total.toFixed(1)}s / ${target.toFixed(0)}s`;
  pill.style.color = (total > 59.8 || (clips.length && total < target * 0.75)) ? '#ff8a8e' : '#65e69b';
  if (!clips.length) {
    el.innerHTML = `<div class="pill">Belum ada klip. Klik <b>⚡ Highlight ~60s</b> atau tambah manual (target saat ini: ${target.toFixed(1)}s).</div>`;
    return;
  }
  const warn = (total < target * 0.75) ? `<div class="meta-box meta-warn" style="margin-bottom:8px">⚠ Total klip (${total.toFixed(1)}s) lebih pendek dari target (${target.toFixed(0)}s). Klik <b>⚡ Highlight ~60s</b> atau tambah klip lagi agar penuh ~1 menit!</div>` : '';
  el.innerHTML = warn + clips.map((c, i) => `
    <div class="clip-row">
      <div class="row" style="justify-content:space-between">
        <b>#${i+1} ${c.src.replace('bahan/','')}</b>
        <button class="btn btn-red btn-sm" style="padding:2px 7px" onclick="clips.splice(${i},1);clipsAuto=false;renderClipsList()">✕</button>
      </div>
      <div style="color:var(--muted);margin-top:3px">${c.t0}s → ${c.t1}s (${c.dur}s, ${c.mute_audio ? 'mute' : 'audio asli'}) • sensor: ${c.censors.length} kotak</div>
    </div>
  `).join('');
  if (typeof saveDraft === 'function') saveDraft();
}

function onBgmChange() {
  const mood = document.getElementById('bgmMoodIn').value;
  const aud = document.getElementById('bgmPreview');
  if (mood === 'none') {
    aud.pause();
    aud.removeAttribute('src');
    aud.style.display = 'none';
  } else {
    aud.src = `/files/sounds/repostium_${mood}.m4a`;
    aud.volume = Math.min(1.0, (parseInt(document.getElementById('bgmVolIn').value, 10) || 22) / 100.0);
    aud.style.display = 'block';
  }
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
  if (!clips.length) autoFillClips('highlights');
  if (!clips.length) return alert('Tambahkan minimal 1 klip video/foto dari bahan/.');
  const totalClip = Math.max(0, clips.reduce((s, c) => s + c.dur, 0) - 0.3 * Math.max(0, clips.length - 1));
  const targetDur = getTargetVideoDur();
  if (totalClip < targetDur * 0.70) {
    if (!confirm(`Total klip saat ini baru ${totalClip.toFixed(1)}s (target ${targetDur.toFixed(0)}s). Klik Cancel lalu tekan '⚡ Highlight ~60s' jika ingin penuh ~1 menit, atau OK untuk tetap render ${totalClip.toFixed(1)}s.`)) return;
  }

  const slug = document.getElementById('slugIn').value.trim() || 'berita_repostium';
  const hasCensor = clips.some(c => c.censors && c.censors.length > 0);
  const bgmMood = document.getElementById('bgmMoodIn').value || 'none';
  const bgmVol = (parseInt(document.getElementById('bgmVolIn').value, 10) || 22) / 100.0;
  const tagsStr = document.getElementById('tagsIn').value.trim() || '#Repostium #RepostiumMedia';
  const capBudget = Math.max(120, 495 - tagsStr.length - 2);
  let rawCap = validCards.map(c => c.text).join('\n\n');
  if (rawCap.length > capBudget) rawCap = rawCap.slice(0, capBudget - 1).replace(/\s+\S*$/, '') + '…';
  const cfg = {
    slug,
    source: document.getElementById('sourceIn').value.trim() || 'sc/',
    textbox_template: 'repostium_textbox.png',
    bgm: { mood: bgmMood, volume: bgmVol },
    censor_notice: hasCensor ? 'Sebagian visual & identitas disensor demi privasi dan kenyamanan' : '',
    cards: validCards,
    clips,
    metadata: {
      youtube_title: (document.getElementById('ytTitleIn').value.trim() || validCards[0].text).slice(0, 70),
      facebook_caption: rawCap,
      hashtags: tagsStr,
      pinned_comment: document.getElementById('pinIn').value.trim(),
    },
  };
  const rBtns = [document.getElementById('renderBtn'), document.getElementById('renderCleanBtn')].filter(Boolean);
  rBtns.forEach(b => b.disabled = true);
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
  const rBtns = [document.getElementById('renderBtn'), document.getElementById('renderCleanBtn')].filter(Boolean);
  if (st.logs && st.logs.length) {
    lb.textContent = st.logs.join('\n') + (st.error ? `\nERROR: ${st.error}` : '');
    lb.scrollTop = lb.scrollHeight;
  }
  if (st.running) {
    rBtns.forEach(b => b.disabled = true);
    document.getElementById('renderBtn').textContent = '⏳ Sedang merender di server (aman refresh)...';
    setTimeout(pollStatus, 1000);
  } else {
    rBtns.forEach(b => b.disabled = false);
    document.getElementById('renderBtn').textContent = '🎬 Render ke hasil/ & Tahan tmp/ untuk QC';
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
  activeMedia = null; bgImage = null; clips = []; clipsAuto = false; drawnBoxes = [];
  saveDraft();
  redrawCanvas(); renderClipsList(); loadBahan();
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
      targetDur: document.getElementById('targetDurIn').value,
      cards,
      clips,
      clipsAuto,
      lastAutoMode,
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
    if (d.bgmMood) { document.getElementById('bgmMoodIn').value = d.bgmMood; onBgmChange(); }
    if (d.bgmVol) { document.getElementById('bgmVolIn').value = d.bgmVol; onBgmVolChange(); }
    if (d.targetDur) document.getElementById('targetDurIn').value = d.targetDur;
    if (Array.isArray(d.cards) && d.cards.length) cards = d.cards;
    if (Array.isArray(d.clips)) clips = d.clips;
    clipsAuto = !!d.clipsAuto;
    if (d.lastAutoMode) lastAutoMode = d.lastAutoMode;
  } catch (e) {}
}

['rawScriptIn','sourceIn','slugIn','ytTitleIn','tagsIn','pinIn','bgmMoodIn','bgmVolIn'].forEach(id => {
  const el = document.getElementById(id);
  if (el) el.addEventListener('input', saveDraft);
});

restoreDraft();
renderCardsEditor();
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

        if path.startswith("/files/hasil/") or path.startswith("/files/tmp/") or path.startswith("/files/sounds/"):
            if path.startswith("/files/hasil/"):
                base, rel = HASIL_DIR, path[len("/files/hasil/"):]
            elif path.startswith("/files/tmp/"):
                base, rel = TMP_DIR, path[len("/files/tmp/"):]
            else:
                base, rel = SOUNDS_DIR, path[len("/files/sounds/"):]
            target = safe_resolve(base, rel)
            if not target or not target.exists() or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            ctype, _ = mimetypes.guess_type(str(target))
            if target.suffix.lower() == ".m4a":
                ctype = "audio/mp4"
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
