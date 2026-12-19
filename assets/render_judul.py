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
STRIP_TOP = 1400
STRIP_H = OUT_H - STRIP_TOP  # 520
MAX_LINES = 5

# Koordinat presisi template `repostium_textbox.png` (1080x1920 full-frame):
# - Tab gelap kosong: x=115..264, y=1469..1502 (dot kuning x=130..137 -> ruang teks x=142..256)
TAB_TEXT_X1, TAB_TEXT_X2 = 142, 256
TAB_Y1, TAB_Y2 = 1469, 1502

# - Area isi teks utama (di bawah tab gelap y=1502 dan di atas garis footer y=1756)
TEXT_X1, TEXT_X2 = 104, 976     # lebar 872px, rata tengah
TEXT_Y1, TEXT_Y2 = 1518, 1738   # tinggi 220px


def _parse_hex_rgba(hex_str: str, alpha_scale: float = 1.0, fallback: tuple[int, int, int, int] = (254, 216, 21, 255)) -> tuple[int, int, int, int]:
    s = (hex_str or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) not in (6, 8):
        r, g, b, a = fallback
    else:
        try:
            r = int(s[0:2], 16)
            g = int(s[2:4], 16)
            b = int(s[4:6], 16)
            a = int(s[6:8], 16) if len(s) == 8 else 255
        except ValueError:
            r, g, b, a = fallback
    a = max(0, min(255, int(round(a * max(0.0, min(1.0, float(alpha_scale)))))))
    return (r, g, b, a)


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
    paragraphs = [p.strip() for p in text.splitlines() if p.strip()]
    if not paragraphs:
        return []
    lines = []
    for para in paragraphs:
        words = para.split()
        if not words:
            continue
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


def _resolve_asset_path(raw_path: str, base_dir: Path | None = None) -> Path | None:
    s = (raw_path or "").strip()
    if not s:
        return None
    p = Path(s)
    if p.is_absolute() and p.exists():
        return p
    for root in (base_dir, REPO_ROOT, ASSETS_DIR):
        if root is None:
            continue
        cand = root / s
        if cand.exists():
            return cand
    return None


def load_unified_template(template_path: Path | None = None) -> Image.Image:
    tpl = Path(template_path) if template_path else TEMPLATE_UNIFIED
    if not tpl.exists():
        raise FileNotFoundError(f"Template gabungan Repostium tidak ditemukan: {tpl}")
    img = Image.open(tpl).convert("RGBA")
    if img.size == (OUT_W, STRIP_H):
        full = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
        full.paste(img, (0, STRIP_TOP))
        return full
    if img.size != (OUT_W, OUT_H):
        img = img.resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)
    return img


def _paste_brand_logo(img: Image.Image, logo_path: Path, cx: int, cy: int, size: int = 38):
    try:
        lg = Image.open(logo_path).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
        img.paste(lg, (int(cx - size // 2), int(cy - size // 2)), mask)
    except Exception:
        pass


def _draw_footer_brand(
    img: Image.Image,
    draw: ImageDraw.ImageDraw,
    brand_text: str,
    text_rgba: tuple[int, int, int, int],
    cy: int,
    logo_path: Path | None = None,
    font_size: int = 26,
    align_right_x: int | None = None,
):
    txt = (brand_text or "").strip()
    if not txt and logo_path is None:
        return
    fnt = _load_font(FONT_LABEL_PATH, font_size)
    tw = draw.textlength(txt, font=fnt) if txt else 0.0
    logo_sz = 34 if logo_path is not None else 0
    gap = 10 if (logo_path is not None and txt) else 0
    total_w = logo_sz + gap + tw
    if align_right_x is not None:
        start_x = align_right_x - total_w
    else:
        start_x = (OUT_W - total_w) / 2.0
    if logo_path is not None:
        _paste_brand_logo(img, logo_path, int(round(start_x + logo_sz / 2.0)), cy, size=logo_sz)
    if txt:
        tb = draw.textbbox((0, 0), txt, font=fnt)
        th = tb[3] - tb[1]
        draw.text((start_x + logo_sz + gap, cy - th / 2.0 - tb[1]), txt, font=fnt, fill=text_rgba)


def _build_procedural_banner(banner_cfg: dict, label: str, base_dir: Path | None = None) -> Image.Image:
    strip = Image.new("RGBA", (OUT_W, STRIP_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(strip)

    shape = str(banner_cfg.get("shape", "classic")).strip().lower() or "classic"
    opacity = max(0.35, min(1.0, float(banner_cfg.get("opacity", 1.0) or 1.0)))
    radius = max(0, min(48, int(banner_cfg.get("corner_radius", 24) if banner_cfg.get("corner_radius") is not None else 24)))

    bg_rgba = _parse_hex_rgba(banner_cfg.get("bg_color", "#FED815"), opacity, (254, 216, 21, 255))
    text_rgba = _parse_hex_rgba(banner_cfg.get("text_color", "#0B0D11"), 1.0, (11, 13, 17, 255))
    accent_rgba = _parse_hex_rgba(banner_cfg.get("accent_color", "#11141B"), 1.0, (17, 20, 27, 255))
    tab_bg_rgba = _parse_hex_rgba(banner_cfg.get("tab_bg_color", "#0E1117"), 1.0, (14, 17, 23, 255))
    tab_txt_rgba = _parse_hex_rgba(banner_cfg.get("tab_text_color", "#FFFFFF"), 1.0, (255, 255, 255, 255))

    show_brand = bool(banner_cfg.get("show_brand", True))
    brand_text = str(banner_cfg.get("brand_text", "@repostium.id") or "").strip()
    logo_path = _resolve_asset_path(str(banner_cfg.get("brand_logo", "")), base_dir=base_dir)
    show_source_tab = bool(banner_cfg.get("show_source_tab", True))
    src_text = (label if label is not None else "sc/").strip()

    # Subtle shadow helper
    shadow_rgba = (0, 0, 0, int(90 * opacity))

    if shape == "minimal":
        draw.rounded_rectangle((62, 86, 1030, 444), radius=radius, fill=shadow_rgba)
        draw.rounded_rectangle((56, 78, 1024, 438), radius=radius, fill=bg_rgba, outline=(255, 255, 255, 70), width=2)
        if show_source_tab and src_text:
            draw.rounded_rectangle((88, 90, 250, 126), radius=14, fill=tab_bg_rgba)
            draw.ellipse((100, 102, 112, 114), fill=accent_rgba)
        if show_brand and (brand_text or logo_path):
            f_col = (text_rgba[0], text_rgba[1], text_rgba[2], 210)
            _draw_footer_brand(strip, draw, brand_text, f_col, cy=396, logo_path=logo_path, font_size=22)

    elif shape == "breaking":
        r_b = min(10, radius)
        draw.rounded_rectangle((46, 56, 1046, 476), radius=r_b, fill=shadow_rgba)
        draw.rounded_rectangle((40, 50, 1040, 470), radius=r_b, fill=bg_rgba)
        # Bold top & left breaking accents
        draw.rectangle((40, 50, 1040, 62), fill=accent_rgba)
        draw.rectangle((40, 50, 56, 470), fill=accent_rgba)
        if show_source_tab and src_text:
            draw.rounded_rectangle((84, 70, 252, 106), radius=6, fill=tab_bg_rgba)
            draw.ellipse((98, 82, 110, 94), fill=accent_rgba)
        if show_brand and (brand_text or logo_path):
            div_col = (text_rgba[0], text_rgba[1], text_rgba[2], 70)
            draw.line((88, 366, 992, 366), fill=div_col, width=2)
            _draw_footer_brand(strip, draw, brand_text, text_rgba, cy=416, logo_path=logo_path, font_size=25)

    elif shape == "pill_ribbon":
        # Top header bar + lower rounded card
        draw.rounded_rectangle((46, 98, 1046, 466), radius=radius, fill=shadow_rgba)
        draw.rounded_rectangle((40, 92, 1040, 460), radius=radius, fill=bg_rgba, outline=(accent_rgba[0], accent_rgba[1], accent_rgba[2], 140), width=3)
        draw.rounded_rectangle((80, 48, 1000, 104), radius=28, fill=tab_bg_rgba)
        if show_source_tab and src_text:
            draw.ellipse((102, 70, 114, 82), fill=accent_rgba)
        if show_brand and (brand_text or logo_path):
            _draw_footer_brand(strip, draw, brand_text, tab_txt_rgba, cy=76, logo_path=logo_path, font_size=22, align_right_x=968)

    elif shape == "rounded":
        draw.rounded_rectangle((46, 58, 1046, 476), radius=radius, fill=shadow_rgba)
        draw.rounded_rectangle((40, 50, 1040, 470), radius=radius, fill=bg_rgba, outline=(255, 255, 255, 55), width=2)
        if show_source_tab and src_text:
            draw.rounded_rectangle((86, 62, 250, 98), radius=18, fill=tab_bg_rgba)
            draw.ellipse((100, 74, 112, 86), fill=accent_rgba)
        if show_brand and (brand_text or logo_path):
            div_col = (text_rgba[0], text_rgba[1], text_rgba[2], 65)
            draw.line((88, 364, 992, 364), fill=div_col, width=2)
            _draw_footer_brand(strip, draw, brand_text, text_rgba, cy=414, logo_path=logo_path, font_size=25)

    else:  # "classic" (Repostium custom-colored silhouette)
        draw.rounded_rectangle((46, 70, 1045, 479), radius=radius, fill=shadow_rgba)
        draw.rounded_rectangle((40, 62, 1039, 473), radius=radius, fill=bg_rgba, outline=accent_rgba, width=3)
        if show_source_tab and src_text:
            draw.rounded_rectangle((86, 54, 248, 98), radius=16, fill=tab_bg_rgba)
            draw.ellipse((100, 70, 112, 82), fill=accent_rgba)
        # 3 ornamental diagonal slashes top-right
        for sx in (948, 968, 988):
            draw.line((sx, 92, sx + 12, 74), fill=accent_rgba, width=5)
        if show_brand and (brand_text or logo_path):
            div_col = (accent_rgba[0], accent_rgba[1], accent_rgba[2], 120)
            draw.line((88, 363, 992, 363), fill=div_col, width=2)
            _draw_footer_brand(strip, draw, brand_text, text_rgba, cy=412, logo_path=logo_path, font_size=26)

    # Draw source label text in its unified slot (slightly shifted per shape)
    if show_source_tab and src_text:
        if shape == "minimal":
            tx1, tx2, ty1, ty2 = 118, 242, 90, 126
        elif shape == "breaking":
            tx1, tx2, ty1, ty2 = 116, 244, 70, 106
        elif shape == "pill_ribbon":
            tx1, tx2, ty1, ty2 = 122, 320, 56, 96
        elif shape == "rounded":
            tx1, tx2, ty1, ty2 = 118, 242, 62, 98
        else:  # classic
            tx1, tx2, ty1, ty2 = 118, 240, 54, 98

        max_tab_w = tx2 - tx1
        lbl_size = 15
        lbl_font = _load_font(FONT_LABEL_PATH, lbl_size)
        while lbl_size >= 9:
            lbl_font = _load_font(FONT_LABEL_PATH, lbl_size)
            if draw.textlength(src_text, font=lbl_font) <= max_tab_w:
                break
            lbl_size -= 1
        while draw.textlength(src_text, font=lbl_font) > max_tab_w and len(src_text) > 4:
            src_text = src_text[:-2] + "…"
        tw = draw.textlength(src_text, font=lbl_font)
        tb = draw.textbbox((0, 0), "Ag", font=lbl_font)
        th = tb[3] - tb[1]
        tx = tx1 + max(0.0, (max_tab_w - tw) / 2.0)
        ty = ty1 + (ty2 - ty1 - th) / 2.0 - tb[1]
        draw.text((tx, ty), src_text, font=lbl_font, fill=tab_txt_rgba)

    full = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    full.paste(strip, (0, STRIP_TOP))
    return full


def _build_custom_png_banner(banner_cfg: dict, label: str, base_dir: Path | None = None) -> Image.Image:
    tpl_path = _resolve_asset_path(str(banner_cfg.get("custom_template", "")), base_dir=base_dir)
    if tpl_path is None:
        return load_unified_template(None)
    raw = Image.open(tpl_path).convert("RGBA")
    rw, rh = raw.size
    full = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    if abs((rh / max(1, rw)) - (OUT_H / OUT_W)) < 0.22:
        full = raw.resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)
    else:
        strip = raw.resize((OUT_W, STRIP_H), Image.Resampling.LANCZOS)
        full.paste(strip, (0, STRIP_TOP))

    draw = ImageDraw.Draw(full)
    if bool(banner_cfg.get("show_source_tab", False)):
        src_text = (label if label is not None else "sc/").strip()
        if src_text:
            tab_txt_rgba = _parse_hex_rgba(banner_cfg.get("tab_text_color", "#FFFFFF"), 1.0, (255, 255, 255, 255))
            tab_bg_rgba = _parse_hex_rgba(banner_cfg.get("tab_bg_color", "#0E1117"), 0.92, (14, 17, 23, 235))
            draw.rounded_rectangle((86, STRIP_TOP + 59, 244, STRIP_TOP + 95), radius=14, fill=tab_bg_rgba)
            tx1, tx2, ty1, ty2 = 96, 234, STRIP_TOP + 59, STRIP_TOP + 95
            max_tab_w = tx2 - tx1
            lbl_size = 15
            lbl_font = _load_font(FONT_LABEL_PATH, lbl_size)
            while lbl_size >= 9:
                lbl_font = _load_font(FONT_LABEL_PATH, lbl_size)
                if draw.textlength(src_text, font=lbl_font) <= max_tab_w:
                    break
                lbl_size -= 1
            while draw.textlength(src_text, font=lbl_font) > max_tab_w and len(src_text) > 4:
                src_text = src_text[:-2] + "…"
            tw = draw.textlength(src_text, font=lbl_font)
            tb = draw.textbbox((0, 0), "Ag", font=lbl_font)
            th = tb[3] - tb[1]
            tx = tx1 + max(0.0, (max_tab_w - tw) / 2.0)
            ty = ty1 + (ty2 - ty1 - th) / 2.0 - tb[1]
            draw.text((tx, ty), src_text, font=lbl_font, fill=tab_txt_rgba)

    logo_path = _resolve_asset_path(str(banner_cfg.get("brand_logo", "")), base_dir=base_dir)
    brand_text = str(banner_cfg.get("brand_text", "") or "").strip()
    if bool(banner_cfg.get("show_brand", False)) and (brand_text or logo_path):
        text_rgba = _parse_hex_rgba(banner_cfg.get("text_color", "#0B0D11"), 1.0, (11, 13, 17, 255))
        _draw_footer_brand(full, draw, brand_text, text_rgba, cy=STRIP_TOP + 412, logo_path=logo_path, font_size=24)

    return full


def get_text_bounds(mode: str = "official", shape: str = "classic", text_y_offset: float = 0.0) -> tuple[int, int, int, int]:
    off = int(round(max(-60.0, min(60.0, float(text_y_offset or 0.0)))))
    m = (mode or "official").strip().lower()
    s = (shape or "classic").strip().lower()
    if m == "builder":
        if s == "minimal":
            return 96, 984, 1536 + off, 1744 + off
        if s == "pill_ribbon":
            return 88, 992, 1530 + off, 1796 + off
        if s == "breaking":
            return 96, 984, 1524 + off, 1744 + off
        if s == "rounded":
            return 88, 992, 1522 + off, 1742 + off
        return 88, 992, 1524 + off, 1742 + off
    return TEXT_X1, TEXT_X2, TEXT_Y1 + off, TEXT_Y2 + off


def build_banner_canvas(
    label: str = "sc/",
    template_path: Path | None = None,
    banner_cfg: dict | None = None,
    base_dir: Path | None = None,
) -> tuple[Image.Image, dict]:
    cfg = dict(banner_cfg or {})
    mode = str(cfg.get("mode", "official")).strip().lower() or "official"
    if mode == "builder":
        img = _build_procedural_banner(cfg, label, base_dir=base_dir)
        return img, {"mode": mode, "shape": cfg.get("shape", "classic"), "template": "custom_builder"}
    if mode == "custom_png":
        img = _build_custom_png_banner(cfg, label, base_dir=base_dir)
        return img, {"mode": mode, "template": str(cfg.get("custom_template", "custom_png"))}

    # Official mode: preserve official Repostium PNG (1080x1920 full-frame)
    img = load_unified_template(template_path)
    draw = ImageDraw.Draw(img)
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
        while draw.textlength(src_text, font=lbl_font) > max_tab_w and len(src_text) > 4:
            src_text = src_text[:-2] + "…"
        tw = draw.textlength(src_text, font=lbl_font)
        tb = draw.textbbox((0, 0), "Ag", font=lbl_font)
        th = tb[3] - tb[1]
        tx = TAB_TEXT_X1 + max(0.0, (max_tab_w - tw) / 2.0)
        ty = TAB_Y1 + (TAB_Y2 - TAB_Y1 - th) / 2.0 - tb[1]
        draw.text((tx, ty), src_text, font=lbl_font, fill=(255, 255, 255, 255))
    return img, {"mode": "official", "template": TEMPLATE_UNIFIED.name}


def render(
    text: str,
    label: str,
    out_path: Path,
    template_path: Path | None = None,
    banner_cfg: dict | None = None,
    base_dir: Path | None = None,
    out_blank_path: Path | None = None,
    **_kwargs,
) -> dict:
    """Isi teks sumber & judul/keterangan langsung di atas template resmi atau banner kustom."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cfg = dict(banner_cfg or {})
    mode = str(cfg.get("mode", "official")).strip().lower() or "official"

    img, tpl_info = build_banner_canvas(
        label=label,
        template_path=template_path,
        banner_cfg=cfg,
        base_dir=base_dir,
    )

    if out_blank_path is not None:
        bp = Path(out_blank_path)
        bp.parent.mkdir(parents=True, exist_ok=True)
        img.save(bp, "PNG")

    draw = ImageDraw.Draw(img)
    title_up = text.strip().upper()
    if not title_up:
        img.save(out_path, "PNG")
        return {"size": 0, "lines": 0, "label": label, **tpl_info}

    shape = str(cfg.get("shape", "classic")).strip().lower()
    x1, x2, y1, y2 = get_text_bounds(mode, shape, float(cfg.get("text_y_offset", 0) or 0) if mode != "official" else 0.0)

    text_rgba = (
        _parse_hex_rgba(cfg.get("text_color", "#0B0D11"), 1.0, (11, 13, 17, 255))
        if mode != "official"
        else (11, 13, 17, 255)
    )

    inner_w = x2 - x1
    inner_h = max(80, y2 - y1)
    center_x = (x1 + x2) / 2.0

    font_map = {
        "default": "PlusJakartaSans-ExtraBold.ttf",
        "steady": "SteadyCapCut-Black.ttf",
        "bebas": "BebasNeue-Regular.ttf",
        "anton": "Anton-Regular.ttf",
        "oswald": "Oswald-Bold.ttf",
        "archivo": "ArchivoBlack-Regular.ttf",
        "spartan": "LeagueSpartan-Bold.ttf",
        "montserrat": "Montserrat-SemiBold.ttf",
        "montserrat_bold": "Montserrat-Bold.ttf",
        "sora": "Sora-Bold.ttf",
        "space": "SpaceGrotesk-Bold.ttf",
        "barlow": "BarlowCondensed-Bold.ttf",
        "playfair": "PlayfairDisplay-Bold.ttf",
        "inter": "Inter-Bold.ttf",
        "inter_reg": "Inter-Regular.ttf",
    }
    font_key = str(cfg.get("font_family", "default") or "default").strip().lower()
    title_font_path = ASSETS_DIR / "fonts" / font_map.get(font_key, "PlusJakartaSans-ExtraBold.ttf")

    chosen_size, chosen_lines = 16, []
    last_lines = [title_up]
    for size in range(60, 15, -1):
        fnt = _load_font(title_font_path, size)
        lines = _wrap_text(draw, title_up, fnt, inner_w)
        last_lines = lines
        lh = size * 1.22
        max_ln = MAX_LINES if size >= 24 else 7
        if len(lines) <= max_ln and len(lines) * lh <= inner_h:
            chosen_size, chosen_lines = size, lines
            break
    if not chosen_lines:
        chosen_size, chosen_lines = 16, last_lines

    fnt = _load_font(title_font_path, chosen_size)
    lh = chosen_size * 1.22
    total_h = len(chosen_lines) * lh
    y_cursor = y1 + max(0.0, (inner_h - total_h) / 2.0)
    ab = draw.textbbox((0, 0), "H", font=fnt)
    cap_top = ab[1]
    cap_h = ab[3] - ab[1]
    y_offset = (lh - cap_h) / 2.0 - cap_top

    for line in chosen_lines:
        if y_cursor + lh > y2 + 12:
            break
        lw = draw.textlength(line, font=fnt)
        draw.text((center_x - lw / 2.0, y_cursor + y_offset), line, font=fnt, fill=text_rgba)
        y_cursor += lh

    img.save(out_path, "PNG")
    return {"size": chosen_size, "lines": len(chosen_lines), "label": label, **tpl_info}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Isi teks & sumber pada template gabungan resmi atau custom Repostium Media.")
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
