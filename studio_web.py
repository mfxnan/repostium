#!/usr/bin/env python3
"""Repostium Media — Interactive Local Web Studio (Zero-build Python stdlib + OpenCV).

Jalankan di komputer lokal:
  python3 studio_web.py
  python3 studio_web.py --port 8765

Fitur interaktif:
  - Upload / scan video, foto, & audio mentah di folder bahan/
  - Frame scrubber + gambar kotak sensor blur/mosaic langsung dengan mouse di canvas 9:16
  - Live Meta-Safe Word Scanner + tombol perhalus kata otomatis + meteran durasi < 60 detik
  - Pratinjau langsung Banner Judul Ornamen + Footer Ringkas Kuning Repostium
  - Render 1-klik ke hasil/ dengan live progress log + pemutar video + pratinjau QC
  - Tombol 1-klik bersihkan folder bahan/ & tmp/ setelah lulus QC
"""
import argparse
from email.parser import BytesParser
from email.policy import default as email_default_policy
import io
import json
import mimetypes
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

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from inspect_bahan import VIDEO_EXTS, AUDIO_EXTS, ffprobe_info
from media_backend import extract_single_frame_pil, is_termux, probe_video_meta
from meta_checker import check_meta_safety, auto_soften_text, estimate_duration_s
from cleanup import cleanup_workspace

BAHAN_DIR = REPO_ROOT / "bahan"
HASIL_DIR = REPO_ROOT / "hasil"
TMP_DIR = REPO_ROOT / "tmp"
PROJECTS_DIR = REPO_ROOT / "projects"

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


def safe_resolve(base: Path, name: str) -> Path | None:
    try:
        p = (base / name).resolve()
        if base.resolve() in p.parents or p == base.resolve():
            return p
    except Exception:
        pass
    return None


def list_bahan_items() -> list[dict]:
    BAHAN_DIR.mkdir(exist_ok=True)
    items = []
    for p in sorted(BAHAN_DIR.iterdir()):
        if not p.is_file() or p.name.startswith("."):
            continue
        ext = p.suffix.lower()
        size_mb = round(p.stat().st_size / (1024 * 1024), 2)
        if ext in VIDEO_EXTS:
            w, h, dur = probe_video_meta(p)
            items.append({"name": p.name, "src": f"bahan/{p.name}", "type": "video", "dur": round(dur, 2), "width": w, "height": h, "size_mb": size_mb})
        elif ext in {".jpg", ".jpeg", ".png", ".webp"}:
            items.append({"name": p.name, "src": f"bahan/{p.name}", "type": "image", "dur": 5.0, "width": 0, "height": 0, "size_mb": size_mb})
        elif ext in AUDIO_EXTS:
            info = ffprobe_info(p)
            dur = round(float(info.get("format", {}).get("duration", 0)), 2)
            items.append({"name": p.name, "src": f"bahan/{p.name}", "type": "audio", "dur": dur, "width": 0, "height": 0, "size_mb": size_mb})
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

    with JOB_LOCK:
        JOB_STATE.update({
            "running": True, "status": "rendering", "slug": slug,
            "logs": [f"Blueprint disimpan: projects/{slug}/project.json", f"Menjalankan: {' '.join(cmd)}"],
            "video_url": "", "qc_url": "", "metadata_text": "", "error": "",
        })

    try:
        proc = subprocess.Popen(cmd, cwd=str(REPO_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        assert proc.stdout is not None
        for line in proc.stdout:
            with JOB_LOCK:
                JOB_STATE["logs"].append(line.rstrip())
                if len(JOB_STATE["logs"]) > 200:
                    JOB_STATE["logs"] = JOB_STATE["logs"][-200:]
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"make_video.py keluar dengan kode {ret}")

        vid_name = f"repostium_{slug}_final.mp4"
        meta_path = HASIL_DIR / f"repostium_{slug}_metadata.md"
        qc_path = TMP_DIR / slug / "qc_contact_sheet.jpg"
        with JOB_LOCK:
            JOB_STATE.update({
                "running": False,
                "status": "done",
                "video_url": f"/files/hasil/{vid_name}" if (HASIL_DIR / vid_name).exists() else "",
                "qc_url": f"/files/tmp/{slug}/qc_contact_sheet.jpg" if qc_path.exists() else "",
                "metadata_text": meta_path.read_text(encoding="utf-8") if meta_path.exists() else "",
            })
    except Exception as e:
        with JOB_LOCK:
            JOB_STATE.update({"running": False, "status": "error", "error": str(e)})


HTML_UI = r"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Repostium Studio — Interactive Shorts Creator</title>
<style>
  :root{--bg:#0b0d12;--card:#141821;--line:#252c3b;--yellow:#FED815;--y2:#E0B80B;--text:#eef2f8;--muted:#93a0b8;--red:#ff5a5f;--green:#2ecc71;}
  *{box-sizing:border-box;margin:0;padding:0;font-family:Inter,system-ui,-apple-system,sans-serif}
  body{background:var(--bg);color:var(--text);min-height:100vh;padding:18px}
  header{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:14px 20px;background:var(--card);border:1px solid var(--line);border-radius:16px;margin-bottom:16px}
  .brand{display:flex;align-items:center;gap:12px}
  .logo{background:#090b0f;border:1px solid rgba(255,255,255,.12);padding:8px 14px;border-radius:10px;font-weight:900;font-size:20px;letter-spacing:-.5px}
  .logo em{font-style:normal;color:var(--yellow)}
  .badge{font-size:12px;color:#0b0d11;background:var(--yellow);padding:4px 10px;border-radius:99px;font-weight:800}
  .grid{display:grid;grid-template-columns:360px 1fr 390px;gap:16px;align-items:start}
  @media(max-width:1200px){.grid{grid-template-columns:1fr}}
  .card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;margin-bottom:14px}
  h2{font-size:14px;text-transform:uppercase;letter-spacing:.08em;color:var(--yellow);margin-bottom:12px;display:flex;align-items:center;justify-content:space-between}
  label{display:block;font-size:12px;color:var(--muted);margin:10px 0 4px}
  input,textarea,select{width:100%;background:#0c0f16;color:var(--text);border:1px solid var(--line);border-radius:10px;padding:9px 11px;font-size:13px;outline:none}
  input:focus,textarea:focus{border-color:var(--yellow)}
  textarea{resize:vertical;min-height:110px;line-height:1.45}
  .row{display:flex;gap:8px;align-items:center}
  .btn{border:none;border-radius:10px;padding:9px 14px;font-weight:700;font-size:13px;cursor:pointer;transition:.15s}
  .btn-yellow{background:linear-gradient(90deg,var(--yellow),var(--y2));color:#0b0d11}
  .btn-yellow:hover{filter:brightness(1.06)}
  .btn-ghost{background:#1c2230;color:var(--text);border:1px solid var(--line)}
  .btn-ghost:hover{border-color:var(--yellow)}
  .btn-red{background:rgba(255,90,95,.15);color:#ff8a8e;border:1px solid rgba(255,90,95,.35)}
  .btn-green{background:rgba(46,204,113,.16);color:#65e69b;border:1px solid rgba(46,204,113,.38)}
  .btn-sm{padding:6px 10px;font-size:12px}
  .media-item{display:flex;justify-content:space-between;align-items:center;padding:8px 10px;background:#0c0f16;border:1px solid var(--line);border-radius:10px;margin-bottom:7px;cursor:pointer}
  .media-item.active{border-color:var(--yellow);background:#171b24}
  .meta-box{margin-top:8px;padding:10px;border-radius:10px;font-size:12px;line-height:1.45}
  .meta-ok{background:rgba(46,204,113,.12);border:1px solid rgba(46,204,113,.35);color:#9bf2be}
  .meta-warn{background:rgba(255,90,95,.12);border:1px solid rgba(255,90,95,.38);color:#ffb3b5}
  .canvas-wrap{position:relative;width:300px;height:533px;margin:0 auto;border-radius:14px;overflow:hidden;background:#050608;border:2px solid var(--line);user-select:none}
  canvas{display:block;width:300px;height:533px;cursor:crosshair}
  .preview-banner{position:absolute;left:11px;right:11px;bottom:48px;background:linear-gradient(90deg,#EAC91B,#E0B80B);color:#0b0d11;border-radius:8px;padding:10px;pointer-events:none;box-shadow:0 6px 18px rgba(0,0,0,.45)}
  .preview-banner .ptab{display:inline-block;background:#0b0d11;color:#fff;font-size:8px;letter-spacing:.2em;padding:3px 7px;border-radius:4px;font-weight:800;margin-bottom:6px}
  .preview-banner .ptxt{font-size:13px;font-weight:900;line-height:1.15;text-transform:uppercase}
  .preview-footer{position:absolute;left:11px;right:11px;bottom:13px;height:29px;background:linear-gradient(90deg,#EAC91B,#E0B80B);border-radius:6px;display:flex;align-items:center;justify-content:space-between;padding:0 8px;color:#0b0d11;font-size:9px;font-weight:800;pointer-events:none}
  .clip-row{padding:9px 10px;background:#0c0f16;border:1px solid var(--line);border-radius:10px;margin-bottom:7px;font-size:12px}
  .log-box{background:#07090e;border:1px solid var(--line);border-radius:10px;padding:10px;height:160px;overflow:auto;font-family:ui-monospace,monospace;font-size:11.5px;color:#b8c6de;white-space:pre-wrap}
  .pill{display:inline-block;padding:2px 8px;border-radius:99px;font-size:11px;background:#1e2534;color:var(--muted)}
  .dropzone{border:1.5px dashed var(--line);border-radius:12px;padding:12px;text-align:center;font-size:12px;color:var(--muted);cursor:pointer;margin-bottom:10px}
  .dropzone:hover{border-color:var(--yellow);color:var(--text)}
</style>
</head>
<body>
<header>
  <div class="brand">
    <div class="logo">Repost<em>ium</em></div>
    <div>
      <div style="font-weight:800;font-size:15px">Interactive Shorts Studio</div>
      <div style="font-size:12px;color:var(--muted)">bahan/ → tmp/ (QC) → hasil/ (auto-bersih)</div>
    </div>
  </div>
  <div class="row">
    <span class="badge">9:16 • MAX 60s • META-SAFE</span>
    <button class="btn btn-red btn-sm" onclick="runCleanup()">🧹 Bersihkan bahan/ &amp; tmp/</button>
  </div>
</header>

<div class="grid">
  <!-- COLUMN 1: BAHAN & STORYBOARD CLIPS -->
  <div>
    <div class="card">
      <h2>1. Bahan Mentah (bahan/) <button class="btn btn-ghost btn-sm" onclick="loadBahan()">Refresh</button></h2>
      <div class="dropzone" onclick="document.getElementById('fileIn').click()">
        + Klik untuk upload video / foto / audio ke <b>bahan/</b>
        <input id="fileIn" type="file" multiple style="display:none" onchange="uploadFiles(this.files)">
      </div>
      <div id="bahanList"><div class="pill">Memuat...</div></div>
    </div>

    <div class="card">
      <h2>2. Daftar Klip Video <span id="totalClipDur" class="pill">0.0s</span></h2>
      <div id="clipsList" style="max-height:310px;overflow:auto"></div>
      <div class="row" style="margin-top:8px">
        <button class="btn btn-ghost btn-sm" style="flex:1" onclick="autoFillClips()">⚡ Isi Otomatis dari Bahan</button>
        <button class="btn btn-red btn-sm" onclick="clips=[];renderClipsList()">Kosongkan</button>
      </div>
    </div>
  </div>

  <!-- COLUMN 2: NASKAH, BANNER, META CHECKER & RENDER -->
  <div>
    <div class="card">
      <h2>3. Judul Banner &amp; Naskah Berita <span id="durGauge" class="pill">0 kata • ~0s</span></h2>
      <div class="row">
        <div style="flex:1">
          <label>Label Tab Banner (1-2 kata)</label>
          <input id="labelIn" value="PERISTIWA" oninput="updateLivePreview()">
        </div>
        <div style="flex:1">
          <label>Slug Project</label>
          <input id="slugIn" value="berita_repostium">
        </div>
      </div>
      <label>Judul di Banner Kuning (0–5 detik, ALL-CAPS)</label>
      <input id="titleIn" placeholder="Contoh: PENGENDARA MOTOR DIDUGA TERSEREMPET PIKAP DI KARANGLEWAS" oninput="onTitleChange()">

      <label>Narasi Voiceover Bahasa Indonesia (target 100–120 kata / 45–56 detik)</label>
      <textarea id="narrationIn" placeholder="Buka langsung dengan hook (tanpa halo guys), jelaskan lokasi, kronologi faktual (pakai 'diduga'), dan tutup dengan pertanyaan pemicu komentar..." oninput="checkMetaLive()"></textarea>

      <div id="metaBox" class="meta-box meta-ok">✓ Ketik judul &amp; narasi untuk cek otomatis kata aman Meta.</div>
      <div class="row" style="margin-top:8px">
        <button class="btn btn-ghost btn-sm" onclick="softenMeta()">✨ Perhalus Kata Sensitif Otomatis</button>
        <label style="margin:0 0 0 auto;display:flex;align-items:center;gap:6px;cursor:pointer">
          <input type="checkbox" id="showBannerToggle" checked style="width:auto" onchange="updateLivePreview()"> Pratinjau Banner
        </label>
      </div>
    </div>

    <div class="card">
      <h2>4. Metadata Upload &amp; Render ke hasil/</h2>
      <label>Judul YouTube Shorts (≤ 70 karakter)</label>
      <input id="ytTitleIn" placeholder="Otomatis dari judul banner jika dikosongkan">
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
        <button class="btn btn-green" onclick="startRender(true)">🚀 Render + Auto-Bersih</button>
      </div>
      <div style="margin-top:10px">
        <div class="log-box" id="logBox">Siap merender video Repostium Media...</div>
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

  <!-- COLUMN 3: VISUAL CENSOR BOX EDITOR -->
  <div class="card">
    <h2>Editor Sensor Visual (Seret Mouse)</h2>
    <div style="font-size:12px;color:var(--muted);margin-bottom:8px" id="activeMediaLabel">Pilih video/foto di kolom Bahan untuk menggambar kotak blur sensor.</div>
    <div class="canvas-wrap">
      <canvas id="censorCanvas" width="300" height="533"></canvas>
      <div class="preview-banner" id="prevBanner">
        <div class="ptab" id="prevLabel">PERISTIWA</div>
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
        <div style="flex:1"><label style="margin-top:0">t1 (s)</label><input id="clipT1" type="number" step="0.1" value="4"></div>
        <div style="flex:1"><label style="margin-top:0">Durasi (s)</label><input id="clipDur" type="number" step="0.1" value="5"></div>
      </div>
      <div class="row" style="margin-top:8px">
        <button class="btn btn-yellow btn-sm" style="flex:1" onclick="addCurrentClip()">+ Tambah Klip &amp; Sensor ke Timeline</button>
        <button class="btn btn-red btn-sm" onclick="drawnBoxes=[];redrawCanvas()">Hapus Kotak</button>
      </div>
      <div id="boxesInfo" style="margin-top:6px;font-size:11.5px;color:var(--muted)">Kotak sensor: 0 (klik &amp; seret pada gambar untuk menggambar blur)</div>
    </div>
  </div>
</div>

<script>
let bahan = [];
let activeMedia = null;
let clips = [];
let drawnBoxes = [];
let bgImage = null;
let dragging = false, sx = 0, sy = 0, cx = 0, cy = 0;

const canvas = document.getElementById('censorCanvas');
const ctx = canvas.getContext('2d');

async function loadBahan() {
  const res = await fetch('/api/bahan');
  bahan = await res.json();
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
      <span class="pill">${b.type === 'audio' ? 'Audio' : 'Pilih'}</span>
    </div>
  `).join('');
  if (!activeMedia) {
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
  document.getElementById('activeMediaLabel').textContent = `Aktif: ${m.name} (${m.dur}s) — seret mouse untuk area sensor`;
  const range = document.getElementById('scrubRange');
  range.max = Math.max(0.5, m.dur - 0.1).toFixed(1);
  range.value = 0;
  document.getElementById('clipT0').value = 0;
  document.getElementById('clipT1').value = Math.min(m.dur, 4.0).toFixed(1);
  document.getElementById('clipDur').value = 5.0;
  loadBahan();
  loadFrame(0);
}

function onScrub() {
  const t = parseFloat(document.getElementById('scrubRange').value);
  document.getElementById('scrubVal').textContent = t.toFixed(1);
  document.getElementById('clipT0').value = t.toFixed(1);
  if (activeMedia) document.getElementById('clipT1').value = Math.min(activeMedia.dur, t + 4.0).toFixed(1);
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
  // 25% helper grid
  ctx.strokeStyle = 'rgba(255,255,255,0.14)';
  ctx.lineWidth = 1;
  [0.25, 0.5, 0.75].forEach(g => {
    ctx.beginPath(); ctx.moveTo(canvas.width*g, 0); ctx.lineTo(canvas.width*g, canvas.height); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, canvas.height*g); ctx.lineTo(canvas.width, canvas.height*g); ctx.stroke();
  });
  // Existing censor boxes
  drawnBoxes.forEach((b, i) => {
    const x = b[0]*canvas.width, y = b[1]*canvas.height, w = (b[2]-b[0])*canvas.width, h = (b[3]-b[1])*canvas.height;
    ctx.fillStyle = 'rgba(254,216,21,0.28)';
    ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = '#FED815';
    ctx.lineWidth = 2;
    ctx.strokeRect(x, y, w, h);
    ctx.fillStyle = '#0b0d11';
    ctx.fillRect(x, y, 56, 16);
    ctx.fillStyle = '#FED815';
    ctx.font = 'bold 10px sans-serif';
    ctx.fillText(`BLUR #${i+1}`, x+4, y+11);
  });
  if (dragging) {
    ctx.strokeStyle = '#fff'; ctx.setLineDash([4,4]);
    ctx.strokeRect(Math.min(sx,cx), Math.min(sy,cy), Math.abs(cx-sx), Math.abs(cy-sy));
    ctx.setLineDash([]);
  }
  document.getElementById('boxesInfo').textContent = `Kotak sensor: ${drawnBoxes.length} (klik & seret pada gambar untuk menggambar blur)`;
}

function getCanvasPos(e) {
  const r = canvas.getBoundingClientRect();
  const pt = e.touches && e.touches.length ? e.touches[0] : (e.changedTouches && e.changedTouches.length ? e.changedTouches[0] : e);
  return {
    x: (pt.clientX - r.left) * (canvas.width / r.width),
    y: (pt.clientY - r.top) * (canvas.height / r.height),
  };
}
function startDrag(e) {
  if (e.cancelable) e.preventDefault();
  const p = getCanvasPos(e);
  sx = cx = p.x; sy = cy = p.y; dragging = true;
}
function moveDrag(e) {
  if (!dragging) return;
  if (e.cancelable) e.preventDefault();
  const p = getCanvasPos(e);
  cx = p.x; cy = p.y; redrawCanvas();
}
function endDrag(e) {
  if (!dragging) return;
  if (e && e.cancelable) e.preventDefault();
  dragging = false;
  const x1 = Math.max(0, Math.min(sx, cx) / canvas.width);
  const y1 = Math.max(0, Math.min(sy, cy) / canvas.height);
  const x2 = Math.min(1, Math.max(sx, cx) / canvas.width);
  const y2 = Math.min(1, Math.max(sy, cy) / canvas.height);
  if ((x2 - x1) > 0.03 && (y2 - y1) > 0.03) {
    drawnBoxes.push([+x1.toFixed(3), +y1.toFixed(3), +x2.toFixed(3), +y2.toFixed(3)]);
  }
  redrawCanvas();
}
canvas.style.touchAction = 'none';
canvas.addEventListener('mousedown', startDrag);
canvas.addEventListener('mousemove', moveDrag);
window.addEventListener('mouseup', endDrag);
canvas.addEventListener('touchstart', startDrag, { passive: false });
canvas.addEventListener('touchmove', moveDrag, { passive: false });
canvas.addEventListener('touchend', endDrag, { passive: false });

function addCurrentClip() {
  if (!activeMedia) return alert('Pilih media di bahan/ dulu.');
  const t0 = parseFloat(document.getElementById('clipT0').value) || 0;
  const t1 = parseFloat(document.getElementById('clipT1').value) || Math.min(activeMedia.dur, t0 + 4);
  const dur = parseFloat(document.getElementById('clipDur').value) || 5;
  clips.push({
    name: `${String(clips.length+1).padStart(2,'0')}_${activeMedia.name.slice(0,16)}`,
    src: activeMedia.src,
    t0, t1, dur,
    zoom: [1.0, 1.045],
    censors: drawnBoxes.map(b => ({ boxes: [[0.0, b], [1.0, b]], strong: true, block: 28 })),
  });
  drawnBoxes = [];
  redrawCanvas();
  renderClipsList();
}

function autoFillClips() {
  const visuals = bahan.filter(b => b.type !== 'audio');
  if (!visuals.length) return alert('Belum ada video/foto di bahan/.');
  clips = visuals.map((v, i) => ({
    name: `${String(i+1).padStart(2,'0')}_${v.name.slice(0,16)}`,
    src: v.src, t0: 0, t1: Math.min(v.dur, 8), dur: 8.0,
    zoom: [1.0, 1.045], censors: [],
  }));
  renderClipsList();
}

function renderClipsList() {
  const el = document.getElementById('clipsList');
  const total = Math.max(0, clips.reduce((s, c) => s + c.dur, 0) - 0.3 * Math.max(0, clips.length - 1));
  document.getElementById('totalClipDur').textContent = `${clips.length} klip • ~${total.toFixed(1)}s`;
  if (!clips.length) {
    el.innerHTML = '<div class="pill">Belum ada klip. Tambah dari Editor Sensor atau klik Isi Otomatis.</div>';
    return;
  }
  el.innerHTML = clips.map((c, i) => `
    <div class="clip-row">
      <div class="row" style="justify-content:space-between">
        <b>#${i+1} ${c.src.replace('bahan/','')}</b>
        <button class="btn btn-red btn-sm" style="padding:2px 7px" onclick="clips.splice(${i},1);renderClipsList()">✕</button>
      </div>
      <div style="color:var(--muted);margin-top:3px">${c.t0}s → ${c.t1}s | tampil ${c.dur}s | sensor: ${c.censors.length} kotak</div>
    </div>
  `).join('');
}

function onTitleChange() {
  const t = document.getElementById('titleIn').value;
  document.getElementById('slugIn').value = t.toLowerCase().replace(/[^a-z0-9]+/g,'_').replace(/^_|_$/g,'').slice(0,36) || 'berita_repostium';
  updateLivePreview();
  checkMetaLive();
}

function updateLivePreview() {
  const show = document.getElementById('showBannerToggle').checked;
  document.getElementById('prevBanner').style.display = show ? 'block' : 'none';
  document.getElementById('prevLabel').textContent = (document.getElementById('labelIn').value || 'PERISTIWA').toUpperCase();
  document.getElementById('prevTitle').textContent = (document.getElementById('titleIn').value || 'JUDUL BERITA REPOSTIUM MEDIA').toUpperCase();
}

let metaTimer = null;
function checkMetaLive() {
  clearTimeout(metaTimer);
  metaTimer = setTimeout(async () => {
    const res = await fetch('/api/check-meta', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({
        title: document.getElementById('titleIn').value,
        narration: document.getElementById('narrationIn').value,
      }),
    });
    const d = await res.json();
    const g = document.getElementById('durGauge');
    g.textContent = `${d.word_count} kata • ~${d.est_duration}s`;
    g.style.color = d.est_duration > 58 ? '#ff8a8e' : '#65e69b';
    const box = document.getElementById('metaBox');
    if (!d.issues.length && d.est_duration <= 58) {
      box.className = 'meta-box meta-ok';
      box.textContent = '✓ Judul & narasi aman dari kata pemicu moderasi Meta dan durasi di bawah 1 menit.';
    } else {
      box.className = 'meta-box meta-warn';
      const lines = d.issues.map(x => `• "${x.found}" → saran: ${x.suggestion}`);
      if (d.est_duration > 58) lines.push(`• Perkiraan durasi ~${d.est_duration}s mendekati/melebihi batas 60 detik!`);
      box.innerHTML = '<b>⚠ Peringatan Meta / Durasi:</b><br>' + lines.join('<br>');
    }
  }, 200);
}

async function softenMeta() {
  const res = await fetch('/api/soften-meta', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({
      title: document.getElementById('titleIn').value,
      narration: document.getElementById('narrationIn').value,
    }),
  });
  const d = await res.json();
  document.getElementById('titleIn').value = d.title.toUpperCase();
  document.getElementById('narrationIn').value = d.narration;
  updateLivePreview();
  checkMetaLive();
}

async function startRender(autoCleanup) {
  const title = document.getElementById('titleIn').value.trim().toUpperCase();
  const narration = document.getElementById('narrationIn').value.trim();
  if (!title || !narration) return alert('Isi Judul Banner dan Narasi terlebih dahulu.');
  if (!clips.length) autoFillClips();
  if (!clips.length) return alert('Tambahkan minimal 1 klip video/foto dari bahan/.');

  const slug = document.getElementById('slugIn').value.trim() || 'berita_repostium';
  const hasCensor = clips.some(c => c.censors && c.censors.length > 0);
  const cfg = {
    slug,
    label: (document.getElementById('labelIn').value.trim() || 'PERISTIWA').toUpperCase(),
    title_banner: title,
    banner_duration: 5.1,
    footer_asset: 'repostium_footer_ringkas_kuning.png',
    censor_notice: hasCensor ? 'Sebagian visual & identitas disensor demi privasi dan kenyamanan' : '',
    bgm_volume: 0.22,
    voice: { name: 'id-ID-ArdiNeural', rate: '-5%', pitch: '-6Hz', lead_delay_ms: 350, tail_pad_s: 1.2 },
    narration,
    clips,
    metadata: {
      youtube_title: (document.getElementById('ytTitleIn').value.trim() || title).slice(0, 70),
      facebook_caption: narration,
      hashtags: document.getElementById('tagsIn').value.trim(),
      pinned_comment: document.getElementById('pinIn').value.trim(),
    },
  };
  document.getElementById('renderBtn').disabled = true;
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
  lb.textContent = (st.logs || []).join('\n') + (st.error ? `\nERROR: ${st.error}` : '');
  lb.scrollTop = lb.scrollHeight;
  if (st.running) {
    setTimeout(pollStatus, 1000);
  } else {
    document.getElementById('renderBtn').disabled = false;
    if (st.status === 'done') {
      document.getElementById('resultCard').style.display = 'block';
      document.getElementById('resVideo').src = st.video_url + '?_=' + Date.now();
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
  activeMedia = null; bgImage = null; clips = []; drawnBoxes = [];
  redrawCanvas(); renderClipsList(); loadBahan();
}

loadBahan();
renderClipsList();
updateLivePreview();
</script>
</body>
</html>
"""


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # Keep terminal clean

    def _send_json(self, obj, code=200):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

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
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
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
            self.wfile.write(jpg)
            return

        if path.startswith("/files/hasil/") or path.startswith("/files/tmp/"):
            is_hasil = path.startswith("/files/hasil/")
            base = HASIL_DIR if is_hasil else TMP_DIR
            rel = path[len("/files/hasil/"):] if is_hasil else path[len("/files/tmp/"):]
            target = safe_resolve(base, rel)
            if not target or not target.exists() or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            ctype, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        path = urlparse(self.path).path

        if path == "/api/check-meta":
            data = self._read_json()
            combined = f"{data.get('title', '')} {data.get('narration', '')}"
            wc, est = estimate_duration_s(data.get("narration", ""))
            self._send_json({"issues": check_meta_safety(combined), "word_count": wc, "est_duration": est})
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
            self._send_json(stats)
            return

        self.send_error(HTTPStatus.NOT_FOUND)


def main():
    ap = argparse.ArgumentParser(description="Repostium Media Interactive Local Web Studio.")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    url = f"http://{args.host}:{args.port}"
    srv = ThreadingHTTPServer((args.host, args.port), StudioHandler)
    print(f"Repostium Interactive Web Studio berjalan di {url} (Tekan Ctrl+C untuk berhenti)")
    if is_termux():
        print(f"Tip Termux: Buka {url} di Chrome/browser Android kamu.")
    if not args.no_browser:
        def _open():
            if is_termux():
                opener = shutil.which("termux-open-url")
                if opener:
                    subprocess.Popen([opener, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            try:
                webbrowser.open(url)
            except Exception:
                pass
        threading.Timer(0.6, _open).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStudio dihentikan.")


if __name__ == "__main__":
    main()
