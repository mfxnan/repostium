#!/usr/bin/env python3
"""Repostium Media - footer RINGKAS (slim, 1 baris) 1080x1920 PNG transparan.
Dua versi: kuning (warna sama dengan kotak judul) dan gelap.

Pakai:
  python3 assets/render_footer_ringkas.py
  python3 assets/render_footer_ringkas.py --out-dir assets
"""
import argparse
import os
import shutil
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent

X, W, H = 40, 1000, 104
BOTTOM_MARGIN = 48  # footer: y = 1920-48-104 = 1768 .. 1872

SVG = {
    "yt": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg>',
    "tt": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M19.59 6.69a4.83 4.83 0 0 1-3.77-4.25V2h-3.45v13.67a2.89 2.89 0 0 1-5.2 1.74 2.89 2.89 0 0 1 2.31-4.64 2.93 2.93 0 0 1 .88.13V9.4a6.84 6.84 0 0 0-1-.05A6.33 6.33 0 0 0 5 20.1a6.34 6.34 0 0 0 10.86-4.43v-7a8.16 8.16 0 0 0 4.77 1.52v-3.4a4.85 4.85 0 0 1-1-.1z"/></svg>',
    "ig": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zM12 0C8.741 0 8.333.014 7.053.072 2.695.272.273 2.69.073 7.052.014 8.333 0 8.741 0 12c0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98C8.333 23.986 8.741 24 12 24c3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98C15.668.014 15.259 0 12 0zm0 5.838a6.162 6.162 0 1 0 0 12.324 6.162 6.162 0 0 0 0-12.324zM12 16a4 4 0 1 1 0-8 4 4 0 0 1 0 8zm6.406-11.845a1.44 1.44 0 1 0 0 2.881 1.44 1.44 0 0 0 0-2.881z"/></svg>',
    "fb": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/></svg>',
}
ICONS = "".join(SVG[k] for k in ("yt", "tt", "ig", "fb"))

HTML = """<!DOCTYPE html><html lang="id"><head><meta charset="UTF-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1920px;background:transparent!important;overflow:hidden;-webkit-font-smoothing:antialiased}
.bar{position:absolute;left:%(x)dpx;top:%(top)dpx;width:%(w)dpx;height:%(h)dpx;border-radius:20px;overflow:hidden;
 display:flex;align-items:center;padding:0 24px 0 16px;gap:22px;%(barcss)s}
.sheen{position:absolute;inset:0;background:radial-gradient(420px 120px at 0%% 0%%,%(sheen)s,transparent 70%%);pointer-events:none}
.plate{position:relative;flex-shrink:0;background:linear-gradient(160deg,#13161E,#090B0F);border-radius:12px;
 padding:11px 20px 10px 20px;border:1px solid rgba(255,255,255,.09);box-shadow:0 5px 14px rgba(0,0,0,.22)}
.brand{font-family:'Plus Jakarta Sans',sans-serif;font-weight:800;font-size:40px;line-height:.98;letter-spacing:-.025em;display:flex;align-items:baseline}
.brand b{font-weight:800;color:#fff}.brand em{font-style:normal;color:#FED815;margin-left:1px}
.sub{display:flex;align-items:center;justify-content:flex-end;gap:8px;margin-top:6px}
.sub .l{flex:1;height:1px;background:linear-gradient(90deg,rgba(255,255,255,.05),rgba(254,216,21,.5))}
.sub .m{font-family:'Inter',sans-serif;font-weight:600;font-size:9.5px;letter-spacing:.5em;margin-right:-.5em;color:rgba(255,255,255,.8);line-height:1}
.div{width:1.5px;height:44px;flex-shrink:0;background:%(divc)s}
.tag{position:relative;flex:1;font-family:'Plus Jakarta Sans',sans-serif;font-size:21px;line-height:1.2;letter-spacing:-.015em;white-space:nowrap;color:%(tagc)s;font-weight:600}
.tag span{font-weight:800;color:%(accc)s;%(accu)s}
.right{position:relative;display:flex;align-items:center;gap:14px;flex-shrink:0}
.ic{display:flex;gap:11px;color:%(icc)s}.ic svg{width:21px;height:21px;display:block}
.sep{width:1.5px;height:20px;background:%(sepc)s}
.handle{font-family:'Plus Jakarta Sans',sans-serif;font-weight:800;font-size:22px;letter-spacing:-.015em;color:%(hc)s}
.handle i{font-style:normal;font-weight:700;color:%(atc)s}
</style></head><body>
<div class="bar"><div class="sheen"></div>
  <div class="plate"><div class="brand"><b>Repost</b><em>ium</em></div><div class="sub"><div class="l"></div><div class="m">MEDIA</div></div></div>
  <div class="div"></div>
  <div class="tag">Dari Peristiwa menjadi <span>Informasi</span></div>
  <div class="right"><div class="ic">%(icons)s</div><div class="sep"></div><div class="handle"><i>@</i>repostium.id</div></div>
</div></body></html>"""

THEMES = {
    "kuning": dict(
        barcss="background:linear-gradient(90deg,#EAC91B 0%,#E6C212 55%,#E0B80B 100%);border:1.5px solid rgba(255,255,255,.38);box-shadow:0 18px 44px rgba(0,0,0,.45),0 4px 14px rgba(0,0,0,.26);",
        sheen="rgba(255,255,255,.16)", divc="rgba(11,13,17,.28)", tagc="#14171F", accc="#07080B",
        accu="border-bottom:3px solid #0B0D11;padding-bottom:1px;", icc="#0D0F14", sepc="rgba(11,13,17,.34)",
        hc="#0B0D11", atc="rgba(11,13,17,.72)"),
    "gelap": dict(
        barcss="background:linear-gradient(155deg,rgba(16,19,26,.95),rgba(9,11,16,.97));border:1.5px solid rgba(255,255,255,.14);box-shadow:0 18px 44px rgba(0,0,0,.5),0 4px 14px rgba(0,0,0,.3);",
        sheen="rgba(254,216,21,.07)", divc="linear-gradient(180deg,rgba(254,216,21,0),rgba(254,216,21,.6),rgba(254,216,21,0))",
        tagc="#EAEFF6", accc="#FED815", accu="", icc="rgba(255,255,255,.92)", sepc="rgba(254,216,21,.48)",
        hc="#FFFFFF", atc="#FED815"),
}


def launch_browser(p):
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


def render(theme: str, out_path: Path):
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    t = dict(THEMES[theme])
    html = HTML % dict(x=X, top=1920 - BOTTOM_MARGIN - H, w=W, h=H, icons=ICONS, **t)
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / f"footer_{theme}.html"
        f.write_text(html, encoding="utf-8")
        with sync_playwright() as p:
            b = launch_browser(p)
            pg = b.new_page(viewport={"width": 1080, "height": 1920})
            pg.goto(f.as_uri(), wait_until="networkidle")
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(300)
            ov = pg.evaluate("""() => { const b=document.querySelector('.bar'); return b.scrollWidth - b.clientWidth; }""")
            pg.screenshot(path=str(out_path), omit_background=True)
            b.close()
    return ov


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Render footer ringkas Repostium Media (1080x1920 PNG).")
    ap.add_argument("--out-dir", default=str(REPO_ROOT / "assets"))
    ap.add_argument("--theme", choices=["kuning", "gelap", "both"], default="both")
    args = ap.parse_args()
    out_dir = Path(args.out_dir)
    themes = ("kuning", "gelap") if args.theme == "both" else (args.theme,)
    for th in themes:
        out = out_dir / f"repostium_footer_ringkas_{th}.png"
        print(out, "overflow px:", render(th, out))
