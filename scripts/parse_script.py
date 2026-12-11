#!/usr/bin/env python3
"""Parse Repostium timestamped caption/script blocks into structured cards + auto-detected source.

Bulletproof parser for Android/Termux/WhatsApp/ChatGPT copy-paste:
  - Strips zero-width characters & NBSP, normalizes all Unicode dashes (– — − - ~)
  - Supports standalone timestamp lines ("00–05 DETIK", "**00–05 DETIK**", "[00-05 DETIK]:")
  - Supports inline timestamps ("00–05 DETIK ULAR BESAR...", "05–10 DETIK: Warga di...")
  - Guarantees timestamp tokens NEVER leak into caption text or project slug
  - Auto-detects source attribution ("Instagram @kosmetikfanny88" -> "SUMBER: IG @KOSMETIKFANNY88")
"""
import argparse
import json
import re
from pathlib import Path

# Normalize weird invisible chars & all dash variants
ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\u2060]")
DASH_RE = re.compile(r"[\u2010-\u2015\u2212\uFE58\uFE63\uFF0D~]")

# Matches timestamp at start of line, optionally followed by caption text on the SAME line!
# Examples matched:
#   "00–05 DETIK"
#   "**00–05 DETIK**"
#   "[00:00 - 00:05]"
#   "00-05 DETIK: ULAR BESAR..."
#   "05-10 DETIK Warga di kawasan..."
TS_START_RE = re.compile(
    r"^\s*[\*\[\(\-\•]*\s*"
    r"(?:(\d{1,2}):)?(\d{1,2})\s*-\s*(?:(\d{1,2}):)?(\d{1,2})"
    r"\s*(?:detik|dtk|sec|s)?\b"
    r"[\*\]\)]*\s*[:\-|]?\s*(.*)$",
    re.IGNORECASE,
)

# Safety guard to strip any leftover leading timestamp prefix from any card text
LEADING_TS_STRIP_RE = re.compile(
    r"^\s*[\*\[\(]*\s*(?:\d{1,2}:)?\d{1,2}\s*-\s*(?:\d{1,2}:)?\d{1,2}\s*(?:detik|dtk|sec|s)\b[\*\]\)]*\s*[:\-|]?\s*",
    re.IGNORECASE,
)


def _clean_text(s: str) -> str:
    s = ZERO_WIDTH_RE.sub("", s)
    s = s.replace("\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n")
    s = DASH_RE.sub("-", s)
    return s


def _to_sec(mm: str | None, ss: str) -> float:
    return (int(mm) * 60 if mm else 0) + int(ss)


def _strip_any_leading_ts(text: str) -> str:
    t = _clean_text(text).strip()
    t = LEADING_TS_STRIP_RE.sub("", t).strip()
    return re.sub(r"\s+", " ", t)


def detect_source_from_text(raw_text: str) -> str:
    """Heuristically extract source attribution for the dark tab label (e.g. SUMBER: IG @AKUN)."""
    cleaned = _clean_text(raw_text)
    # 1. Explicit "Sumber: ..." line
    m_exp = re.search(r"(?:^|\n)\s*sumber\s*:\s*([^\n]+)", cleaned, re.IGNORECASE)
    if m_exp:
        val = m_exp.group(1).strip().rstrip(".,;:!?)").upper()
        return val if val.startswith("SUMBER") else f"SUMBER: {val}"

    # 2. Platform + @handle mention (Instagram/TikTok/YouTube/Facebook/X)
    m_plat = re.search(
        r"(instagram|ig|tiktok|tt|youtube|yt|facebook|fb|twitter|x)\s*(?:akun\s*)?(@[A-Za-z0-9._]+)",
        cleaned,
        re.IGNORECASE,
    )
    if m_plat:
        plat = m_plat.group(1).lower()
        handle = m_plat.group(2).rstrip(".,;:!?)").upper()
        short = {
            "instagram": "IG", "ig": "IG",
            "tiktok": "TT", "tt": "TT",
            "youtube": "YT", "yt": "YT",
            "facebook": "FB", "fb": "FB",
            "twitter": "X", "x": "X",
        }.get(plat, plat.upper())
        return f"SUMBER: {short} {handle}"

    # 3. Bare @handle mention
    m_at = re.search(r"(@[A-Za-z0-9._]{3,})", cleaned)
    if m_at:
        return f"SUMBER: {m_at.group(1).rstrip('.,;:!?)').upper()}"

    return "SUMBER: WARGA"


def slugify(text: str) -> str:
    clean = _strip_any_leading_ts(text)
    s = re.sub(r"[^a-z0-9]+", "_", clean.lower()).strip("_")
    return s[:36] or "berita_repostium"


def parse_timestamped_script(raw_text: str) -> dict:
    """Parse pasted script into {title, slug, source, cards: [{start, end, dur, text, is_title}]}."""
    cleaned = _clean_text(raw_text)
    lines = [ln.rstrip() for ln in cleaned.split("\n")]
    cards = []
    pre_header_lines = []
    cur = None

    for ln in lines:
        s = ln.strip()
        m = TS_START_RE.match(s)
        # Ensure matched numbers look like real video timestamps (end > start, end <= 300)
        is_ts = False
        if m:
            st = _to_sec(m.group(1), m.group(2))
            en = _to_sec(m.group(3), m.group(4))
            # Require either explicit unit (detik/dtk/s/colon) OR pure timestamp line to avoid false positives on dates/scores
            has_unit = bool(re.search(r"(detik|dtk|sec|s|:)", s[:24], re.IGNORECASE))
            rest_txt = (m.group(5) or "").strip()
            if en > st and en <= 300 and (has_unit or not rest_txt):
                is_ts = True

        if is_ts:
            if cur is not None and cur["lines"]:
                cards.append(cur)
            dur = max(1.0, float(en - st))
            cur = {"start": st, "end": en, "dur": dur, "lines": [rest_txt] if rest_txt else []}
        else:
            if cur is None:
                if s:
                    pre_header_lines.append(s)
            else:
                if s:
                    cur["lines"].append(s)

    if cur is not None and cur["lines"]:
        cards.append(cur)

    # Fallback: if no timestamp markers found at all, split by blank lines (5s title + 5s each)
    if not cards:
        blocks = [b.strip() for b in re.split(r"\n\s*\n+", cleaned.strip()) if b.strip()]
        t = 0.0
        for i, blk in enumerate(blocks):
            d = 5.0
            txt = _strip_any_leading_ts(blk)
            if txt:
                cards.append({"start": t, "end": t + d, "dur": d, "lines": [txt]})
                t += d

    out_cards = []
    for i, c in enumerate(cards):
        txt = _strip_any_leading_ts(" ".join(c["lines"]))
        if not txt:
            continue
        out_cards.append({
            "start": c["start"],
            "end": c["end"],
            "dur": c["dur"],
            "text": txt.upper(),
            "is_title": (len(out_cards) == 0),
        })

    # If there was a header title before 00-05 DETIK and Card 0 didn't repeat it, prepend as 5s title
    if pre_header_lines and out_cards:
        hdr = _strip_any_leading_ts(" ".join(pre_header_lines)).upper()
        if hdr and hdr != out_cards[0]["text"] and out_cards[0]["start"] >= 5.0:
            out_cards.insert(0, {"start": 0.0, "end": 5.0, "dur": 5.0, "text": hdr, "is_title": True})
            for k in range(1, len(out_cards)):
                out_cards[k]["is_title"] = False

    if out_cards and out_cards[0]["dur"] <= 0:
        out_cards[0]["dur"] = 5.0

    title = out_cards[0]["text"] if out_cards else ""
    source = detect_source_from_text(cleaned)

    return {
        "title": title,
        "slug": slugify(title),
        "source": source,
        "cards": out_cards,
        "total_script_dur": round(sum(c["dur"] for c in out_cards), 2),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Parse Repostium timestamped caption script into JSON cards.")
    ap.add_argument("input_file", help="Path to text file containing timestamped script")
    args = ap.parse_args()
    res = parse_timestamped_script(Path(args.input_file).read_text(encoding="utf-8"))
    print(json.dumps(res, ensure_ascii=False, indent=2))
