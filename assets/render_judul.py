#!/usr/bin/env python3
"""Repostium Media — pengisi teks pada TEMPLATE KOTAK KUNING ORNAMEN resmi.

TIDAK membuat ulang kotak/banner dari nol: selalu memakai template PNG resmi
`assets/repostium_judul_ornamen_template_kosong.png`, lalu mengisi:
  1) Tab gelap di pojok kiri atas (posisi HEADLINE) dengan label SUMBER (misal: SUMBER: IG @AKUN)
  2) Area teks utama dengan JUDUL atau TEKS KETERANGAN (ALL-CAPS, maks 5 baris, auto-fit)

Pakai:
  python3 assets/render_judul.py "TEKS JUDUL ATAU KETERANGAN" --label "SUMBER: IG @KOSMETIKFANNY88" --out tmp/card_01.png
"""
import argparse
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ASSETS_DIR = Path(__file__).resolve().parent
REPO_ROOT = ASSETS_DIR.parent
DEFAULT_OUT_DIR = REPO_ROOT / "tmp"
TEMPLATE_KOSONG = ASSETS_DIR / "repostium_judul_ornamen_template_kosong.png"
FONT_TITLE_PATH = ASSETS_DIR / "fonts" / "PlusJakartaSans-ExtraBold.ttf"
FONT_LABEL_PATH = ASSETS_DIR / "fonts" / "NotoSans-Bold.ttf"

MAX_LINES = 5
BOX_X, BOX_W, BOX_H = 40, 1000, 440
BOX_BOTTOM = 1768 - 16          # 1752 (16px tepat di atas repostium_footer_ringkas_kuning.png)
BOX_TOP = BOX_BOTTOM - BOX_H    # 1312
PAD_X = 44
PAD_TOP, PAD_BOTTOM = 84, 38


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


def render(text: str, label: str, out_path: Path, template_path: Path | None = None, **_kwargs) -> dict:
    """Isi teks & label sumber langsung di atas template PNG ornamen resmi (tanpa membuat ulang kotak)."""
    tpl = Path(template_path) if template_path else TEMPLATE_KOSONG
    if not tpl.exists():
        raise FileNotFoundError(f"Template kotak kuning tidak ditemukan: {tpl}")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Gunakan template PNG asli apa adanya (termasuk gradasi, shadow, ornamen garis diagonal & 3 slash)
    img = Image.open(tpl).convert("RGBA")
    draw = ImageDraw.Draw(img)

    # Ganti teks di tab gelap (posisi HEADLINE) dengan label SUMBER sambil menjaga 3 slash tetap utuh
    label_up = (label or "SUMBER: WARGA").strip().upper()
    if label_up != "HEADLINE":
        hdr_y = BOX_TOP + 24          # 1336
        hdr_h = 38                    # 1336..1374
        tab_x = BOX_X + PAD_X         # 84
        rule_end_x = BOX_X + BOX_W - PAD_X - 58  # biarkan 3 slash di kanan tetap asli dari template

        # Bersihkan hanya strip tab HEADLINE lama & garis penghubungnya memakai warna gradasi template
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
            sheen = max(0.0, 1.0 - (x - BOX_X) / 520.0) * 0.08
            r = min(255, int(round(r + (255 - r) * sheen)))
            g = min(255, int(round(g + (255 - g) * sheen)))
            b = min(255, int(round(b + (255 - b) * sheen)))
            for y in range(strip_y1, strip_y2):
                img.putpixel((x, y), (r, g, b, 255))

        # Auto-fit label sumber agar selalu muat rapi & menyisakan ruang untuk garis + 3 slash
        max_tab_w = (rule_end_x - 28) - tab_x
        lbl_size = 15
        tracking = 3.2 if len(label_up) > 16 else 4.2
        lbl_font = _load_font(FONT_LABEL_PATH, lbl_size)
        while lbl_size >= 11:
            lbl_font = _load_font(FONT_LABEL_PATH, lbl_size)
            lbl_w = _measure_tracked(draw, label_up, lbl_font, tracking)
            tab_w = int(round(15 + 9 + 10 + lbl_w + 18))
            if tab_w <= max_tab_w:
                break
            lbl_size -= 1
            tracking = max(1.0, tracking - 0.4)

        tab_x2 = min(rule_end_x - 24, tab_x + tab_w)

        shadow_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(shadow_layer).rounded_rectangle(
            (tab_x, hdr_y + 4, tab_x2, hdr_y + hdr_h + 4), radius=10, fill=(0, 0, 0, 56)
        )
        img = Image.alpha_composite(img, shadow_layer)
        draw = ImageDraw.Draw(img)

        draw.rounded_rectangle(
            (tab_x, hdr_y, tab_x2, hdr_y + hdr_h),
            radius=10,
            fill=(15, 18, 25, 255),
            outline=(255, 255, 255, 26),
            width=1,
        )
        dot_cx = tab_x + 15 + 4
        dot_cy = hdr_y + hdr_h // 2
        draw.ellipse((dot_cx - 7, dot_cy - 7, dot_cx + 7, dot_cy + 7), fill=(254, 216, 21, 56))
        draw.ellipse((dot_cx - 4, dot_cy - 4, dot_cx + 4, dot_cy + 4), fill=(254, 216, 21, 255))

        bbox = draw.textbbox((0, 0), "Ag", font=lbl_font)
        text_h = bbox[3] - bbox[1]
        lbl_y = hdr_y + (hdr_h - text_h) / 2 - bbox[1]
        _draw_tracked(draw, (tab_x + 15 + 9 + 10, lbl_y), label_up, lbl_font, (255, 255, 255, 255), tracking)

        rule_x1 = tab_x2 + 16
        rule_y = hdr_y + hdr_h // 2
        if rule_end_x > rule_x1 + 8:
            rule_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(rule_layer).line((rule_x1, rule_y, rule_end_x, rule_y), fill=(11, 13, 17, 68), width=2)
            img = Image.alpha_composite(img, rule_layer)
            draw = ImageDraw.Draw(img)

    # Isi teks judul / keterangan di dalam area isi template (auto-fit maks 5 baris)
    title_up = text.strip().upper()
    if not title_up:
        img.save(out_path, "PNG")
        return {"size": 0, "lines": 0, "template": tpl.name}

    inner_x = BOX_X + PAD_X
    inner_w = BOX_W - 2 * PAD_X
    inner_top = BOX_TOP + PAD_TOP
    inner_bot = BOX_BOTTOM - PAD_BOTTOM
    inner_h = inner_bot - inner_top

    chosen_size, chosen_lines = 28, [title_up]
    for size in range(96, 27, -1):
        fnt = _load_font(FONT_TITLE_PATH, size)
        tr = -0.015 * size
        lines = _wrap_text(draw, title_up, fnt, inner_w, tr)
        lh = size * 1.14
        if len(lines) <= MAX_LINES and len(lines) * lh <= inner_h:
            chosen_size, chosen_lines = size, lines
            break

    fnt = _load_font(FONT_TITLE_PATH, chosen_size)
    tr = -0.015 * chosen_size
    lh = chosen_size * 1.14
    total_h = len(chosen_lines) * lh
    y_cursor = inner_top + (inner_h - total_h) / 2.0
    ab = draw.textbbox((0, 0), "H", font=fnt)
    cap_top = ab[1]
    cap_h = ab[3] - ab[1]
    y_offset = (lh - cap_h) / 2.0 - cap_top

    for line in chosen_lines:
        _draw_tracked(draw, (inner_x, y_cursor + y_offset), line, fnt, (11, 13, 17, 255), tr)
        y_cursor += lh

    img.save(out_path, "PNG")
    return {"size": chosen_size, "lines": len(chosen_lines), "template": tpl.name}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Isi teks & sumber pada template kotak kuning resmi Repostium Media.")
    ap.add_argument("text", nargs="*", help="Teks judul atau keterangan (otomatis ALL-CAPS)")
    ap.add_argument("--label", default="SUMBER: WARGA", help="Label sumber di tab gelap (menggantikan HEADLINE)")
    ap.add_argument("--template", default=str(TEMPLATE_KOSONG), help="Path template PNG kotak kuning kosong")
    ap.add_argument("--out", default="", help="Path output PNG")
    a = ap.parse_args()
    text = " ".join(a.text).strip()
    if a.out:
        out = Path(a.out)
    else:
        slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "template-kosong"
        out = DEFAULT_OUT_DIR / f"repostium_card_{slug}.png"
    print(out, render(text, a.label, out, Path(a.template)))
