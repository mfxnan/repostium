#!/usr/bin/env python3
"""Repostium Media — pengisi teks pada TEMPLATE GABUNGAN (Textbox + Footer) resmi.

TIDAK membuat ulang kotak maupun footer dari nol: selalu membuka langsung file PNG resmi
`assets/repostium_textbox.png` (yang sudah menyatukan kotak kuning ornamen, tab sumber gelap
kosong, 3 slash, dan footer @repostium.id dalam 1 file), lalu hanya mengisi:
  1) Teks sumber singkat di dalam tab gelap yang sudah ada (misal: SC/srirahmaw, SC/kosmetikfanny88, SC/warga)
  2) Teks judul / keterangan ALL-CAPS rata tengah di area isi kuning (di atas garis footer)

Pakai:
  python3 assets/render_judul.py "BARU PERTAMA KALI NAIK TRANSJAKARTA..." --label "SC/srirahmaw" --out tmp/card_01.png
"""
import argparse
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ASSETS_DIR = Path(__file__).resolve().parent
REPO_ROOT = ASSETS_DIR.parent
DEFAULT_OUT_DIR = REPO_ROOT / "tmp"
TEMPLATE_UNIFIED = ASSETS_DIR / "repostium_textbox.png"
FONT_TITLE_PATH = ASSETS_DIR / "fonts" / "PlusJakartaSans-ExtraBold.ttf"
FONT_LABEL_PATH = ASSETS_DIR / "fonts" / "NotoSans-Bold.ttf"

OUT_W, OUT_H = 1080, 1920
MAX_LINES = 5

# Koordinat presisi template `repostium_textbox.png` pada resolusi 1080x1920:
# - Kartu gabungan: x=40..1039, y=1435..1873
# - Tab gelap kosong: x=86..244, y=1459..1495 (titik kuning di kiri x~100..112 -> ruang teks x=118..236)
TAB_TEXT_X1, TAB_TEXT_X2 = 118, 237
TAB_Y1, TAB_Y2 = 1459, 1495

# - Area isi teks utama (di bawah tab gelap y=1495 dan di atas garis footer y=1763)
TEXT_X1, TEXT_X2 = 88, 992      # lebar 904px, rata tengah
TEXT_Y1, TEXT_Y2 = 1516, 1744   # tinggi 228px


def _load_font(primary: Path, size: int) -> ImageFont.FreeTypeFont:
    for p in (
        primary,
        FONT_TITLE_PATH,
        FONT_LABEL_PATH,
        Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/system/fonts/Roboto-Bold.ttf"),
    ):
        if p and p.exists():
            return ImageFont.truetype(str(p), size=size)
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: float) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines = []
    cur = words[0]
    for w in words[1:]:
        trial = cur + " " + w
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def load_unified_template(template_path: Path | None = None) -> Image.Image:
    tpl = Path(template_path) if template_path else TEMPLATE_UNIFIED
    if not tpl.exists():
        raise FileNotFoundError(f"Template gabungan Repostium tidak ditemukan: {tpl}")
    img = Image.open(tpl).convert("RGBA")
    if img.size != (OUT_W, OUT_H):
        img = img.resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)
    return img


def render(text: str, label: str, out_path: Path, template_path: Path | None = None, **_kwargs) -> dict:
    """Isi teks sumber & judul/keterangan langsung di atas template gabungan PNG resmi."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    img = load_unified_template(template_path)
    draw = ImageDraw.Draw(img)

    # 1. Isi label sumber langsung di dalam tab gelap yang sudah kosong (tanpa menggambar ulang tab!)
    src_text = (label if label is not None else "sc/").strip()
    if src_text:
        max_tab_w = TAB_TEXT_X2 - TAB_TEXT_X1
        lbl_size = 15
        lbl_font = _load_font(FONT_LABEL_PATH, lbl_size)
        while lbl_size >= 9:
            lbl_font = _load_font(FONT_LABEL_PATH, lbl_size)
            if draw.textlength(src_text, font=lbl_font) <= max_tab_w:
                break
            lbl_size -= 1
        # Potong elipsis jika sumber luar biasa panjang agar tidak pernah keluar dari tab gelap
        while draw.textlength(src_text, font=lbl_font) > max_tab_w and len(src_text) > 4:
            src_text = src_text[:-2] + "…"
        tw = draw.textlength(src_text, font=lbl_font)
        tb = draw.textbbox((0, 0), "Ag", font=lbl_font)
        th = tb[3] - tb[1]
        tx = TAB_TEXT_X1 + max(0.0, (max_tab_w - tw) / 2.0)
        ty = TAB_Y1 + (TAB_Y2 - TAB_Y1 - th) / 2.0 - tb[1]
        draw.text((tx, ty), src_text, font=lbl_font, fill=(255, 255, 255, 255))

    # 2. Isi teks judul / keterangan ALL-CAPS rata tengah di area isi kuning (seperti Contoh.PNG)
    title_up = text.strip().upper()
    if not title_up:
        img.save(out_path, "PNG")
        return {"size": 0, "lines": 0, "label": src_text, "template": TEMPLATE_UNIFIED.name}

    inner_w = TEXT_X2 - TEXT_X1
    inner_h = TEXT_Y2 - TEXT_Y1
    center_x = (TEXT_X1 + TEXT_X2) / 2.0

    chosen_size, chosen_lines = 24, [title_up]
    for size in range(60, 23, -1):
        fnt = _load_font(FONT_TITLE_PATH, size)
        lines = _wrap_text(draw, title_up, fnt, inner_w)
        lh = size * 1.22
        if len(lines) <= MAX_LINES and len(lines) * lh <= inner_h:
            chosen_size, chosen_lines = size, lines
            break

    fnt = _load_font(FONT_TITLE_PATH, chosen_size)
    lh = chosen_size * 1.22
    total_h = len(chosen_lines) * lh
    y_cursor = TEXT_Y1 + (inner_h - total_h) / 2.0
    ab = draw.textbbox((0, 0), "H", font=fnt)
    cap_top = ab[1]
    cap_h = ab[3] - ab[1]
    y_offset = (lh - cap_h) / 2.0 - cap_top

    for line in chosen_lines:
        lw = draw.textlength(line, font=fnt)
        draw.text((center_x - lw / 2.0, y_cursor + y_offset), line, font=fnt, fill=(11, 13, 17, 255))
        y_cursor += lh

    img.save(out_path, "PNG")
    return {"size": chosen_size, "lines": len(chosen_lines), "label": src_text, "template": TEMPLATE_UNIFIED.name}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Isi teks & sumber pada template gabungan resmi Repostium Media.")
    ap.add_argument("text", nargs="*", help="Teks judul atau keterangan (otomatis ALL-CAPS, rata tengah)")
    ap.add_argument("--label", default="sc/", help="Label sumber di tab gelap (contoh: sc/srirahmaw)")
    ap.add_argument("--template", default=str(TEMPLATE_UNIFIED), help="Path template PNG gabungan")
    ap.add_argument("--out", default="", help="Path output PNG")
    a = ap.parse_args()
    text = " ".join(a.text).strip()
    if a.out:
        out = Path(a.out)
    else:
        slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "template-kosong"
        out = DEFAULT_OUT_DIR / f"repostium_card_{slug}.png"
    print(out, render(text, a.label, out, Path(a.template)))
