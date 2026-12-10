#!/usr/bin/env python3
"""Generate Repostium Media warm baritone Indonesian voiceover + word-level timings."""
import argparse
import asyncio
import json
import subprocess
from pathlib import Path
import edge_tts


async def synth(text: str, out_raw: Path, out_timings: Path, voice: str, rate: str, pitch: str):
    comm = edge_tts.Communicate(
        text,
        voice=voice,
        rate=rate,
        pitch=pitch,
        boundary="WordBoundary",
    )
    timings = []
    out_raw.parent.mkdir(parents=True, exist_ok=True)
    with open(out_raw, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7
                dur = chunk["duration"] / 1e7
                timings.append({
                    "word": chunk["text"],
                    "start": round(start, 3),
                    "end": round(start + dur, 3),
                })
    out_timings.write_text(json.dumps(timings, ensure_ascii=False, indent=2), encoding="utf-8")
    return timings


def generate_voice(
    text: str,
    out_dir: Path,
    voice: str = "id-ID-ArdiNeural",
    rate: str = "-5%",
    pitch: str = "-6Hz",
    lead_delay_ms: int = 350,
    tail_pad_s: float = 1.2,
) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_raw = out_dir / "voice_raw.mp3"
    out_eq = out_dir / "voice_eq.wav"
    out_timings = out_dir / "word_timings.json"

    timings = asyncio.run(synth(text, out_raw, out_timings, voice, rate, pitch))

    # Warm baritone broadcast EQ + gentle compression + loudnorm (-15 LUFS)
    af = (
        f"adelay={lead_delay_ms}|{lead_delay_ms},"
        "highpass=f=75,"
        "equalizer=f=150:width_type=o:width=1.2:g=2.5,"
        "equalizer=f=320:width_type=o:width=1.0:g=-1.5,"
        "equalizer=f=3200:width_type=o:width=1.2:g=1.8,"
        "acompressor=threshold=-18dB:ratio=3:attack=15:release=180:makeup=2,"
        "loudnorm=I=-15:TP=-1.5:LRA=7,"
        f"apad=pad_dur={tail_pad_s}"
    )
    subprocess.run([
        "ffmpeg", "-y", "-i", str(out_raw),
        "-af", af, "-ar", "48000", "-ac", "2", str(out_eq),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    dur = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(out_eq),
    ]).decode().strip())

    return {
        "voice_eq": str(out_eq),
        "word_timings": str(out_timings),
        "word_count": len(timings),
        "duration": dur,
        "lead_delay_s": lead_delay_ms / 1000.0,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Generate Repostium baritone voiceover + word timings.")
    ap.add_argument("--text", default="", help="Narration text directly")
    ap.add_argument("--text-file", default="", help="Path to text file containing narration")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--voice", default="id-ID-ArdiNeural")
    ap.add_argument("--rate", default="-5%")
    ap.add_argument("--pitch", default="-6Hz")
    args = ap.parse_args()

    text = args.text.strip()
    if args.text_file:
        text = Path(args.text_file).read_text(encoding="utf-8").strip()
    if not text:
        raise SystemExit("Error: provide --text or --text-file")

    res = generate_voice(text, Path(args.out_dir), args.voice, args.rate, args.pitch)
    print(json.dumps(res, indent=2))
