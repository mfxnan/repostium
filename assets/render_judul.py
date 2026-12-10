#!/usr/bin/env python3
"""Repostium Media - generator kotak judul (headline textbox) 1080x1920 PNG transparan, versi ORNAMEN.

Pakai:
  python3 assets/render_judul.py "JUDUL BERITA KAMU DI SINI" --label "PURBALINGGA" --out output/judul.png
  python3 assets/render_judul.py "JUDUL" --label "BERITA TERKINI"
  python3 assets/render_judul.py                                    -> template kosong (tanpa teks)

Aturan: maksimal 5 baris, ukuran font otomatis menyesuaikan kotak kuning.
Warna kotak = warna footer kuning (#E6C212, gradasi #EAC91B -> #E0B80B).
Ornamen: tab label gelap + garis tipis + 3 slash diagonal (header), tekstur garis diagonal halus di kanan bawah.
"""
import argparse
import os
import re
import shutil
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = REPO_ROOT / "output"

MAX_LINES = 5
BOX_W, BOX_H = 1000, 440
BOX_X = 40
# posisi bawah kotak judul: 16px di atas footer
FOOTER_TOP = {"besar": 1650, "ringkas": 1768}  # footer besar mulai y=1650, ringkas mulai y=1768
PAD_X = 44
PAD_TOP, PAD_BOTTOM = 84, 38  # ruang header ornamen di atas teks

HTML = """<!DOCTYPE html><html lang="id"><head><meta charset="UTF-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@600;700&family=Plus+Jakarta+Sans:wght@800&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1920px;background:transparent!important;overflow:hidden;-webkit-font-smoothing:antialiased}
.box{position:absolute;left:%(x)dpx;top:%(top)dpx;width:%(w)dpx;height:%(h)dpx;border-radius:22px;
 background:linear-gradient(90deg,#EAC91B 0%%,#E6C212 55%%,#E0B80B 100%%);
 border:1.5px solid rgba(255,255,255,.38);
 box-shadow:0 22px 54px rgba(0,0,0,.50),0 4px 16px rgba(0,0,0,.28)}
.deco{position:absolute;inset:0;border-radius:21px;overflow:hidden;pointer-events:none}
.stripes{position:absolute;inset:0;
 background:repeating-linear-gradient(-45deg,rgba(11,13,17,.085) 0 2px,transparent 2px 15px);
 -webkit-mask-image:radial-gradient(120%% 130%% at 100%% 100%%,#000 0%%,rgba(0,0,0,.55) 38%%,transparent 70%%);
         mask-image:radial-gradient(120%% 130%% at 100%% 100%%,#000 0%%,rgba(0,0,0,.55) 38%%,transparent 70%%)}
.sheen{position:absolute;inset:0;background:radial-gradient(520px 200px at 0%% 0%%,rgba(255,255,255,.16),transparent 70%%)}
.baseline{position:absolute;left:%(px)dpx;right:%(px)dpx;bottom:22px;height:1.5px;background:rgba(11,13,17,.16)}
.header{position:absolute;left:%(px)dpx;right:%(px)dpx;top:24px;height:38px;display:flex;align-items:center;gap:16px}
.tab{display:flex;align-items:center;gap:10px;height:38px;padding:0 18px 0 15px;border-radius:10px;
 background:linear-gradient(160deg,#13161E,#090B0F);box-shadow:0 5px 14px rgba(0,0,0,.22);
 border:1px solid rgba(255,255,255,.08)}
.dot{width:9px;height:9px;border-radius:50%%;background:#FED815;box-shadow:0 0 0 3px rgba(254,216,21,.22)}
.lbl{font-family:'Inter',sans-serif;font-weight:700;font-size:15px;letter-spacing:.30em;color:#fff;text-transform:uppercase;line-height:1;margin-right:-.30em}
.rule{flex:1;height:1.5px;background:linear-gradient(90deg,rgba(11,13,17,.34),rgba(11,13,17,.10))}
.slashes{display:flex;gap:8px;align-items:center}
.slashes i{display:block;width:8px;height:26px;background:#0B0D11;transform:skewX(-32deg);border-radius:1px}
.slashes i:nth-child(1){opacity:.28}.slashes i:nth-child(2){opacity:.55}.slashes i:nth-child(3){opacity:.92}
.title-wrap{position:absolute;left:%(px)dpx;right:%(px)dpx;top:%(pt)dpx;bottom:%(pb)dpx;display:flex;align-items:center}
.title{width:100%%;font-family:'Plus Jakarta Sans','Inter',sans-serif;font-weight:800;color:#0B0D11;
 text-transform:uppercase;letter-spacing:-0.015em;line-height:1.14;text-align:left;overflow-wrap:break-word}
</style></head><body>
<div class="box">
  <div class="deco"><div class="sheen"></div><div class="stripes"></div></div>
  <div class="header">
    <div class="tab"><span class="dot"></span><span class="lbl">%(label)s</span></div>
    <div class="rule"></div>
    <div class="slashes"><i></i><i></i><i></i></div>
  </div>
  <div class="title-wrap"><div class="title" id="t">%(text)s</div></div>
  <div class="baseline"></div>
</div>
</body></html>"""


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def launch_browser(p):
    """Launch system Chrome/Chromium if present, otherwise Playwright bundled Chromium."""
    candidates = [
        os.environ.get("CHROME_PATH"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        "/usr/bin/google-chrome",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if path and Path(path).exists():
            try:
                return p.chromium.launch(executable_path=str(path))
            except Exception:
                continue
    return p.chromium.launch()


def render(text: str, label: str, out_path: Path, footer: str = "ringkas"):
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    box_bottom = FOOTER_TOP[footer] - 16
    html = HTML % dict(
        x=BOX_X, top=box_bottom - BOX_H, w=BOX_W, h=BOX_H,
        px=PAD_X, pt=PAD_TOP, pb=PAD_BOTTOM,
        text=esc(text), label=esc(label),
    )
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "judul.html"
        f.write_text(html, encoding="utf-8")
        with sync_playwright() as p:
            b = launch_browser(p)
            pg = b.new_page(viewport={"width": 1080, "height": 1920})
            pg.goto(f.as_uri(), wait_until="networkidle")
            pg.evaluate("document.fonts.ready")
            info = pg.evaluate(
                """([maxLines]) => {
                  const t = document.getElementById('t');
                  const innerH = t.parentElement.getBoundingClientRect().height;
                  if (!t.textContent.trim()) return {size: 0, lines: 0};
                  let size = 96, lines = 99;
                  for (; size >= 28; size -= 1) {
                    t.style.fontSize = size + 'px';
                    const lh = parseFloat(getComputedStyle(t).lineHeight);
                    const h = t.getBoundingClientRect().height;
                    lines = Math.round(h / lh);
                    if (lines <= maxLines && h <= innerH) break;
                  }
                  return {size, lines};
                }""",
                [MAX_LINES],
            )
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(out_path), omit_background=True)
            b.close()
    return info


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Render banner judul ornamen Repostium Media (1080x1920 PNG).")
    ap.add_argument("text", nargs="*", help="Teks judul berita (ALL-CAPS otomatis)")
    ap.add_argument("--label", default="HEADLINE", help="Label kecil pada tab gelap (misal: PURBALINGGA, PERISTIWA)")
    ap.add_argument("--footer", choices=["ringkas", "besar"], default="ringkas")
    ap.add_argument("--out", default="", help="Path output PNG khusus")
    a = ap.parse_args()
    text = " ".join(a.text).strip()
    if a.out:
        out = Path(a.out)
    else:
        slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "template-kosong"
        out = DEFAULT_OUT_DIR / f"repostium_judul_ornamen_{slug}.png"
    print(out, render(text, a.label, out, a.footer))
