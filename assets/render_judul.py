#!/usr/bin/env python3
"""Repostium Media - generator kotak judul (headline textbox) 1080x1920 PNG transparan, versi ORNAMEN.

Mendukung 2 engine dengan kualitas visual identik:
  1. Playwright + Chrome/Chromium (desktop, otomatis dipakai bila tersedia)
  2. Pillow + Template PNG Ornamen + Font PlusJakartaSans-ExtraBold (100% native Termux/Android, tanpa browser!)

Pakai:
  python3 assets/render_judul.py "JUDUL BERITA KAMU DI SINI" --label "PURBALINGGA" --out tmp/judul.png
  python3 assets/render_judul.py "JUDUL" --label "BERITA TERKINI" --engine pillow
"""
import argparse
import os
import re
import shutil
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ASSETS_DIR = Path(__file__).resolve().parent
REPO_ROOT = ASSETS_DIR.parent
DEFAULT_OUT_DIR = REPO_ROOT / "tmp"
TEMPLATE_KOSONG = ASSETS_DIR / "repostium_judul_ornamen_template_kosong.png"
FONT_TITLE_PATH = ASSETS_DIR / "fonts" / "PlusJakartaSans-ExtraBold.ttf"
FONT_LABEL_PATH = ASSETS_DIR / "fonts" / "NotoSans-Bold.ttf"

MAX_LINES = 5
BOX_W, BOX_H = 1000, 440
BOX_X = 40
FOOTER_TOP = {"besar": 1650, "ringkas": 1768}
PAD_X = 44
PAD_TOP, PAD_BOTTOM = 84, 38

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


def is_termux() -> bool:
    return bool(os.environ.get("TERMUX_VERSION")) or Path("/data/data/com.termux").exists()


def _load_font(primary: Path, size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        primary,
        FONT_TITLE_PATH,
        FONT_LABEL_PATH,
        Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/system/fonts/Roboto-Bold.ttf"),
    ]
    for p in candidates:
        if p and p.exists():
            return ImageFont.truetype(str(p), size=size)
    return ImageFont.load_default()


def _measure_tracked(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, tracking: float) -> float:
    if not text:
        return 0.0
    total = 0.0
    for i, ch in enumerate(text):
        total += draw.textlength(ch, font=font)
        if i + 1 < len(text):
            total += tracking
    return total


def _draw_tracked(draw: ImageDraw.ImageDraw, xy: tuple[float, float], text: str, font: ImageFont.FreeTypeFont,
                  fill, tracking: float):
    x, y = xy
    for i, ch in enumerate(text):
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font)
        if i + 1 < len(text):
            x += tracking


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: float, tracking: float) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines = []
    cur = words[0]
    for w in words[1:]:
        trial = cur + " " + w
        if _measure_tracked(draw, trial, font, tracking) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def render_pillow(text: str, label: str, out_path: Path, footer: str = "ringkas") -> dict:
    """Pixel-matched native Pillow renderer on top of the official template PNG (zero browser needed)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    box_bottom = FOOTER_TOP[footer] - 16
    box_top = box_bottom - BOX_H  # 1312 for footer="ringkas"

    if TEMPLATE_KOSONG.exists() and footer == "ringkas":
        img = Image.open(TEMPLATE_KOSONG).convert("RGBA")
    else:
        img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        d0 = ImageDraw.Draw(img)
        d0.rounded_rectangle((BOX_X, box_top, BOX_X + BOX_W, box_bottom), radius=22, fill=(230, 194, 18, 255))

    draw = ImageDraw.Draw(img)

    # Redraw header tab + horizontal rule cleanly if label differs from default template "HEADLINE"
    label_up = (label or "HEADLINE").strip().upper()
    if label_up != "HEADLINE" or not TEMPLATE_KOSONG.exists():
        hdr_y = box_top + 24          # 1336
        hdr_h = 38                    # 1336..1374
        tab_x = BOX_X + PAD_X         # 84
        rule_end_x = BOX_X + BOX_W - PAD_X - 58  # leave the 3 diagonal slashes untouched!

        # Repaint header strip with exact Repostium linear gradient (#EAC91B -> #E6C212 -> #E0B80B)
        strip_y1, strip_y2 = hdr_y - 6, hdr_y + hdr_h + 14
        for x in range(tab_x - 8, rule_end_x):
            u = max(0.0, min(1.0, (x - BOX_X) / float(BOX_W)))
            if u <= 0.55:
                a = u / 0.55
                r = int(round(234 * (1 - a) + 230 * a))
                g = int(round(201 * (1 - a) + 194 * a))
                b = int(round(27 * (1 - a) + 18 * a))
            else:
                a = (u - 0.55) / 0.45
                r = int(round(230 * (1 - a) + 224 * a))
                g = int(round(194 * (1 - a) + 184 * a))
                b = int(round(18 * (1 - a) + 11 * a))
            # Subtle top-left white sheen matching CSS radial-gradient
            sheen = max(0.0, 1.0 - (x - BOX_X) / 520.0) * 0.08
            r = min(255, int(round(r + (255 - r) * sheen)))
            g = min(255, int(round(g + (255 - g) * sheen)))
            b = min(255, int(round(b + (255 - b) * sheen)))
            for y in range(strip_y1, strip_y2):
                img.putpixel((x, y), (r, g, b, 255))

        # Measure custom label with 0.30em tracking (15px -> 4.5px tracking)
        lbl_font = _load_font(FONT_LABEL_PATH, 15)
        tracking = 4.5
        lbl_w = _measure_tracked(draw, label_up, lbl_font, tracking)
        tab_w = int(round(15 + 9 + 10 + lbl_w + 18))
        tab_x2 = min(rule_end_x - 24, tab_x + tab_w)

        # Subtle drop shadow under dark tab
        shadow_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow_layer)
        sd.rounded_rectangle((tab_x, hdr_y + 4, tab_x2, hdr_y + hdr_h + 4), radius=10, fill=(0, 0, 0, 56))
        img = Image.alpha_composite(img, shadow_layer)
        draw = ImageDraw.Draw(img)

        # Dark pill tab
        draw.rounded_rectangle(
            (tab_x, hdr_y, tab_x2, hdr_y + hdr_h),
            radius=10,
            fill=(15, 18, 25, 255),
            outline=(255, 255, 255, 26),
            width=1,
        )
        # Yellow dot with subtle glow ring
        dot_cx = tab_x + 15 + 4
        dot_cy = hdr_y + hdr_h // 2
        draw.ellipse((dot_cx - 7, dot_cy - 7, dot_cx + 7, dot_cy + 7), fill=(254, 216, 21, 56))
        draw.ellipse((dot_cx - 4, dot_cy - 4, dot_cx + 4, dot_cy + 4), fill=(254, 216, 21, 255))

        # Label text vertically centered
        bbox = draw.textbbox((0, 0), "Ag", font=lbl_font)
        text_h = bbox[3] - bbox[1]
        lbl_y = hdr_y + (hdr_h - text_h) / 2 - bbox[1]
        _draw_tracked(draw, (tab_x + 15 + 9 + 10, lbl_y), label_up, lbl_font, (255, 255, 255, 255), tracking)

        # Thin horizontal rule from tab to slashes (fading slightly left->right)
        rule_x1 = tab_x2 + 16
        rule_y = hdr_y + hdr_h // 2
        if rule_end_x > rule_x1 + 8:
            rule_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
            rd = ImageDraw.Draw(rule_layer)
            rd.line((rule_x1, rule_y, rule_end_x, rule_y), fill=(11, 13, 17, 68), width=2)
            img = Image.alpha_composite(img, rule_layer)
            draw = ImageDraw.Draw(img)

    # Auto-fit ALL-CAPS title inside title-wrap area
    title_up = text.strip().upper()
    if not title_up:
        img.save(out_path, "PNG")
        return {"size": 0, "lines": 0, "engine": "pillow"}

    inner_x = BOX_X + PAD_X               # 84
    inner_w = BOX_W - 2 * PAD_X           # 912
    inner_top = box_top + PAD_TOP         # 1396
    inner_bot = box_bottom - PAD_BOTTOM   # 1714
    inner_h = inner_bot - inner_top       # 318

    chosen_size, chosen_lines = 28, [title_up]
    for size in range(96, 27, -1):
        fnt = _load_font(FONT_TITLE_PATH, size)
        tr = -0.015 * size
        lines = _wrap_text(draw, title_up, fnt, inner_w, tr)
        lh = size * 1.14
        total_h = len(lines) * lh
        if len(lines) <= MAX_LINES and total_h <= inner_h:
            chosen_size, chosen_lines = size, lines
            break

    fnt = _load_font(FONT_TITLE_PATH, chosen_size)
    tr = -0.015 * chosen_size
    lh = chosen_size * 1.14
    total_h = len(chosen_lines) * lh
    y_cursor = inner_top + (inner_h - total_h) / 2.0
    # Compensate ascender offset so visual block centers identically to CSS flex align-items:center
    ab = draw.textbbox((0, 0), "H", font=fnt)
    cap_top = ab[1]
    cap_h = ab[3] - ab[1]
    y_offset = (lh - cap_h) / 2.0 - cap_top

    for line in chosen_lines:
        _draw_tracked(draw, (inner_x, y_cursor + y_offset), line, fnt, (11, 13, 17, 255), tr)
        y_cursor += lh

    img.save(out_path, "PNG")
    return {"size": chosen_size, "lines": len(chosen_lines), "engine": "pillow"}


def _launch_playwright_browser(p):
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


def render_playwright(text: str, label: str, out_path: Path, footer: str = "ringkas") -> dict:
    from playwright.sync_api import sync_playwright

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
            b = _launch_playwright_browser(p)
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
    info["engine"] = "playwright"
    return info


def render(text: str, label: str, out_path: Path, footer: str = "ringkas", engine: str = "auto") -> dict:
    if engine == "pillow" or (engine == "auto" and is_termux()):
        return render_pillow(text, label, out_path, footer)
    if engine == "playwright":
        return render_playwright(text, label, out_path, footer)
    # auto on desktop: prefer Playwright if installed & browser works, else fallback seamlessly to Pillow
    try:
        return render_playwright(text, label, out_path, footer)
    except Exception:
        return render_pillow(text, label, out_path, footer)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Render banner judul ornamen Repostium Media (1080x1920 PNG).")
    ap.add_argument("text", nargs="*", help="Teks judul berita (ALL-CAPS otomatis)")
    ap.add_argument("--label", default="HEADLINE", help="Label kecil pada tab gelap (misal: PURBALINGGA, PERISTIWA)")
    ap.add_argument("--footer", choices=["ringkas", "besar"], default="ringkas")
    ap.add_argument("--engine", choices=["auto", "playwright", "pillow"], default="auto")
    ap.add_argument("--out", default="", help="Path output PNG khusus")
    a = ap.parse_args()
    text = " ".join(a.text).strip()
    if a.out:
        out = Path(a.out)
    else:
        slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "template-kosong"
        out = DEFAULT_OUT_DIR / f"repostium_judul_ornamen_{slug}.png"
    print(out, render(text, a.label, out, a.footer, a.engine))
