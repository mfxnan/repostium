#!/usr/bin/env python3
"""Parse Repostium timestamped caption/script blocks into structured cards + auto-detected source.

Supports input like:
  ULAR BESAR DITEMUKAN DI LANTAI DUA RUKO, EVAKUASI JADI PERHATIAN WARGA

  00–05 DETIK
  ULAR BESAR DITEMUKAN DI LANTAI DUA RUKO, EVAKUASI JADI PERHATIAN WARGA

  05–10 DETIK
  Warga di kawasan Jalan Thamrin, Kota Medan, dibuat geger...

Also supports: 00-05 DETIK, 0-5s, 00:00-00:05, etc.
Auto-detects source mentions (e.g. "Instagram @kosmetikfanny88" -> "SUMBER: IG @KOSMETIKFANNY88").
"""
import argparse
import json
import re
from pathlib import Path

# Matches lines like: "00–05 DETIK", "00-05 DETIK", "00:05 - 00:10", "5-10s", "05 – 10 dtk"
TS_LINE_RE = re.compile(
    r"^\s*(?:(\d{1,2}):)?(\d{1,2})\s*[–—\-]\s*(?:(\d{1,2}):)?(\d{1,2})\s*(?:detik|dtk|s|sec)?\s*$",
    re.IGNORECASE,
)


def _to_sec(mm: str | None, ss: str) -> float:
    return (int(mm) * 60 if mm else 0) + int(ss)


def detect_source_from_text(raw_text: str) -> str:
    """Heuristically extract source attribution for the dark tab label (e.g. SUMBER: IG @AKUN)."""
    # 1. Explicit "Sumber: ..." line
    m_exp = re.search(r"(?:^|\n)\s*sumber\s*:\s*([^\n]+)", raw_text, re.IGNORECASE)
    if m_exp:
        val = m_exp.group(1).strip().upper()
        return val if val.startswith("SUMBER") else f"SUMBER: {val}"

    # 2. Platform + @handle mention (Instagram/TikTok/YouTube/Facebook/X)
    m_plat = re.search(
        r"(instagram|ig|tiktok|tt|youtube|yt|facebook|fb|twitter|x)\s*(?:akun\s*)?(@[A-Za-z0-9._]+)",
        raw_text,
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
    m_at = re.search(r"(@[A-Za-z0-9._]{3,})", raw_text)
    if m_at:
        return f"SUMBER: {m_at.group(1).rstrip('.,;:!?)').upper()}"

    return "SUMBER: WARGA"


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:36] or "berita_repostium"


def parse_timestamped_script(raw_text: str) -> dict:
    """Parse pasted script into {title, slug, source, cards: [{start, end, dur, text, is_title}]}."""
    lines = [ln.rstrip() for ln in raw_text.replace("\r\n", "\n").split("\n")]
    cards = []
    pre_header_lines = []
    cur = None

    for ln in lines:
        s = ln.strip()
        m = TS_LINE_RE.match(s)
        if m:
            if cur is not None and cur["lines"]:
                cards.append(cur)
            st = _to_sec(m.group(1), m.group(2))
            en = _to_sec(m.group(3), m.group(4))
            dur = max(1.0, float(en - st))
            cur = {"start": st, "end": en, "dur": dur, "lines": []}
        else:
            if cur is None:
                if s:
                    pre_header_lines.append(s)
            else:
                if s:
                    cur["lines"].append(s)

    if cur is not None and cur["lines"]:
        cards.append(cur)

    # Fallback: if user pasted paragraphs without timestamps, split by blank lines (5s title + 6s each)
    if not cards:
        blocks = [b.strip() for b in re.split(r"\n\s*\n+", raw_text.strip()) if b.strip()]
        t = 0.0
        for i, blk in enumerate(blocks):
            d = 5.0 if i == 0 else 6.0
            cards.append({"start": t, "end": t + d, "dur": d, "lines": [re.sub(r"\s+", " ", blk)]})
            t += d

    out_cards = []
    for i, c in enumerate(cards):
        txt = re.sub(r"\s+", " ", " ".join(c["lines"])).strip()
        out_cards.append({
            "start": c["start"],
            "end": c["end"],
            "dur": c["dur"],
            "text": txt.upper(),
            "is_title": (i == 0),
        })

    # If there was a header title before 00-05 DETIK and Card 0 didn't repeat it, prepend as 5s title
    if pre_header_lines and out_cards:
        hdr = re.sub(r"\s+", " ", " ".join(pre_header_lines)).strip().upper()
        if hdr and hdr != out_cards[0]["text"] and out_cards[0]["start"] >= 5.0:
            out_cards.insert(0, {"start": 0.0, "end": 5.0, "dur": 5.0, "text": hdr, "is_title": True})
            for k in range(1, len(out_cards)):
                out_cards[k]["is_title"] = False

    # Enforce rule: first card is always 5-second title (00-05s) unless explicitly set otherwise
    if out_cards and out_cards[0]["start"] == 0.0 and out_cards[0]["dur"] <= 0:
        out_cards[0]["dur"] = 5.0

    title = out_cards[0]["text"] if out_cards else ""
    source = detect_source_from_text(raw_text)

    return {
        "title": title,
        "slug": slugify(title),
        "source": source,
        "cards": out_cards,
        "total_script_dur": sum(c["dur"] for c in out_cards),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Parse Repostium timestamped caption script into JSON cards.")
    ap.add_argument("input_file", help="Path to text file containing timestamped script")
    args = ap.parse_args()
    res = parse_timestamped_script(Path(args.input_file).read_text(encoding="utf-8"))
    print(json.dumps(res, ensure_ascii=False, indent=2))
