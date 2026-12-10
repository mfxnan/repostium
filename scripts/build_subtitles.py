#!/usr/bin/env python3
"""Generate overlap-free Repostium ASS subtitles with yellow active-word highlight (#FED815)."""
import argparse
import json
from pathlib import Path

# ASS colors are &HAABBGGRR& -> Repostium Yellow #FED815 = &H0015D8FE&
YELLOW = r"{\c&H0015D8FE&\fscx106\fscy106}"
WHITE = r"{\c&H00FFFFFF&\fscx100\fscy100}"


def fmt_ts(t: float) -> str:
    t = max(0.0, t)
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    cs = int(round((t - int(t)) * 100))
    if cs == 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_subtitles(
    timings_path: Path,
    out_ass: Path,
    audio_offset: float = 0.35,
    start_after: float = 5.20,
    total_duration: float = 55.0,
    censor_notice: str = "Sebagian visual & identitas disensor demi privasi dan kenyamanan",
    font_name: str = "Noto Sans",
    font_size: int = 74,
) -> int:
    words = json.loads(Path(timings_path).read_text(encoding="utf-8"))
    shifted = []
    for w in words:
        s = w["start"] + audio_offset
        e = w["end"] + audio_offset
        if s >= start_after:
            shifted.append({"word": w["word"], "start": s, "end": e})

    chunks = []
    cur = []
    for i, w in enumerate(shifted):
        cur.append(w)
        next_gap = (shifted[i + 1]["start"] - w["end"]) if i + 1 < len(shifted) else 1.0
        cur_chars = sum(len(x["word"]) + 1 for x in cur)
        if len(cur) >= 3 or (len(cur) >= 2 and (next_gap > 0.32 or cur_chars >= 20)) or i == len(shifted) - 1:
            chunks.append(cur)
            cur = []

    header = f"""[Script Info]
Title: Repostium Media Subtitles
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},&H00FFFFFF,&H0015D8FE,&H00000000,&H96000000,-1,0,0,0,100,100,0.5,0,1,7.5,3.5,2,70,70,395,1
Style: Notice,{font_name},26,&H99FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0.4,0,1,2.4,1.2,8,60,60,152,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]

    if censor_notice:
        notice_end = max(2.0, total_duration - 1.0)
        lines.append(f"Dialogue: 0,0:00:00.50,{fmt_ts(notice_end)},Notice,,0,0,0,,{censor_notice}\n")

    for c_idx, chunk in enumerate(chunks):
        next_chunk_start = chunks[c_idx + 1][0]["start"] if c_idx + 1 < len(chunks) else 9999.0
        for idx, active in enumerate(chunk):
            st = active["start"]
            if idx + 1 < len(chunk):
                en = max(active["end"], chunk[idx + 1]["start"])
            else:
                en = min(active["end"] + 0.14, next_chunk_start - 0.02)
            if en <= st:
                en = st + 0.05
            parts = []
            for j, item in enumerate(chunk):
                txt = item["word"].upper()
                parts.append(f"{YELLOW}{txt}{WHITE}" if j == idx else f"{WHITE}{txt}")
            lines.append(f"Dialogue: 1,{fmt_ts(st)},{fmt_ts(en)},Default,,0,0,0,,{' '.join(parts)}\n")

    out_ass = Path(out_ass)
    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text("".join(lines), encoding="utf-8")
    return len(chunks)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Build Repostium yellow-highlighted ASS subtitles.")
    ap.add_argument("--timings", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--audio-offset", type=float, default=0.35)
    ap.add_argument("--start-after", type=float, default=5.20)
    ap.add_argument("--duration", type=float, default=55.0)
    ap.add_argument("--censor-notice", default="Sebagian visual & identitas disensor demi privasi dan kenyamanan")
    args = ap.parse_args()

    n = build_subtitles(
        Path(args.timings), Path(args.out),
        audio_offset=args.audio_offset,
        start_after=args.start_after,
        total_duration=args.duration,
        censor_notice=args.censor_notice,
    )
    print(f"Wrote {args.out} ({n} chunks)")
