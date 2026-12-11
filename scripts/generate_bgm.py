#!/usr/bin/env python3
"""Synthesize original royalty-free emotional minor-key piano BGM and sidechain-mix with voiceover.

Zero SciPy dependency (uses Python stdlib wave + NumPy + FFmpeg 2nd-order Butterworth lowpass)
so it installs and runs natively on Termux/Android as well as desktop OSes.
"""
import argparse
import subprocess
import wave
from pathlib import Path
import numpy as np


def _write_wav_stereo_16bit(path: Path, sr: int, stereo_float: np.ndarray):
    pcm = np.clip(stereo_float * 32767.0, -32768, 32767).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def synthesize_bgm(out_wav: Path, duration: float, sr: int = 48000):
    """Synthesize warm felt piano + ambient pad in D minor (100% original, zero copyright risk)."""
    N = int(sr * duration)
    chords = [
        (73.42, [293.66, 349.23, 440.00, 523.25]),  # Dm7
        (58.27, [233.08, 293.66, 349.23, 440.00]),  # Bbmaj7
        (87.31, [261.63, 349.23, 440.00, 523.25]),  # Fmaj
        (65.41, [261.63, 329.63, 392.00, 493.88]),  # Cmaj7
    ]
    left = np.zeros(N, dtype=np.float64)
    right = np.zeros(N, dtype=np.float64)

    def piano_note(freq, length_s, amp=0.18):
        n = int(length_s * sr)
        tt = np.linspace(0, length_s, n, endpoint=False)
        attack = np.minimum(1.0, tt / 0.025)
        decay = np.exp(-tt * (1.1 + freq / 900.0))
        sig = (
            1.00 * np.sin(2 * np.pi * freq * tt)
            + 0.38 * np.sin(2 * np.pi * 2 * freq * tt) * np.exp(-tt * 1.8)
            + 0.14 * np.sin(2 * np.pi * 3 * freq * tt) * np.exp(-tt * 3.0)
            + 0.05 * np.sin(2 * np.pi * 4 * freq * tt) * np.exp(-tt * 4.5)
        )
        return sig * attack * decay * amp

    bar_len = 4.0
    num_bars = int(np.ceil(duration / bar_len))
    for b in range(num_bars):
        bass_f, notes = chords[b % len(chords)]
        bar_start = b * bar_len
        s0 = int(bar_start * sr)
        s1 = min(N, int((bar_start + bar_len + 0.6) * sr))
        if s1 > s0:
            tt = np.linspace(0, (s1 - s0) / sr, s1 - s0, endpoint=False)
            env = np.sin(np.pi * np.minimum(1.0, tt / ((s1 - s0) / sr))) ** 0.7
            pad_l = (
                0.09 * np.sin(2 * np.pi * bass_f * tt)
                + 0.06 * np.sin(2 * np.pi * notes[0] * 0.5 * tt)
                + 0.04 * np.sin(2 * np.pi * notes[2] * 0.5 * tt + 0.3)
            ) * env
            pad_r = (
                0.09 * np.sin(2 * np.pi * (bass_f * 1.0015) * tt)
                + 0.06 * np.sin(2 * np.pi * (notes[1] * 0.5) * tt + 0.2)
                + 0.04 * np.sin(2 * np.pi * (notes[2] * 0.501) * tt)
            ) * env
            left[s0:s1] += pad_l
            right[s0:s1] += pad_r

        p_bass = piano_note(bass_f * 2, 3.8, amp=0.14)
        end = min(N, s0 + len(p_bass))
        left[s0:end] += p_bass[:end - s0] * 0.9
        right[s0:end] += p_bass[:end - s0] * 0.9

        pattern = [(0.0, 0, 0.13, -0.2), (1.0, 2, 0.11, 0.25), (2.0, 1, 0.12, -0.15), (3.0, 3, 0.09, 0.3)]
        for beat_off, note_idx, amp, pan in pattern:
            pos = int((bar_start + beat_off) * sr)
            if pos >= N:
                continue
            pn = piano_note(notes[note_idx], 3.2, amp=amp)
            end = min(N, pos + len(pn))
            left[pos:end] += pn[:end - pos] * np.sqrt(0.5 * (1 - pan))
            right[pos:end] += pn[:end - pos] * np.sqrt(0.5 * (1 + pan))

    for d_ms, g in [(95, 0.28), (185, 0.18), (310, 0.11)]:
        d = int(sr * d_ms / 1000)
        if d < N:
            left[d:] += right[:-d] * g
            right[d:] += left[:-d] * g

    fi = min(N, int(0.8 * sr))
    fo = min(N, int(2.5 * sr))
    left[:fi] *= np.linspace(0, 1, fi)
    right[:fi] *= np.linspace(0, 1, fi)
    left[-fo:] *= np.linspace(1, 0, fo)
    right[-fo:] *= np.linspace(1, 0, fo)

    stereo = np.stack([left, right], axis=1)
    peak = np.max(np.abs(stereo))
    if peak > 0:
        stereo = stereo / peak * 0.45
    _write_wav_stereo_16bit(out_wav, sr, stereo)


def mix_voice_and_bgm(voice_wav: Path, bgm_wav: Path, out_m4a: Path, bgm_volume: float = 0.22) -> float:
    """Warm 2400Hz lowpass + sidechain ducking + broadcast loudnorm (-14 LUFS) via FFmpeg."""
    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(voice_wav),
        "-i", str(bgm_wav),
        "-filter_complex",
        f"[0:a]asplit=2[vo][vo_sc];"
        f"[1:a]lowpass=f=2400:p=2,volume={bgm_volume}[bgm_lvl];"
        "[bgm_lvl][vo_sc]sidechaincompress=threshold=0.02:ratio=4:attack=40:release=450[bgm_duck];"
        "[vo][bgm_duck]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-14:TP=-1.2:LRA=8[aout]",
        "-map", "[aout]",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        str(out_m4a),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(out_m4a),
    ]).decode().strip())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Synthesize original piano BGM and mix with voiceover.")
    ap.add_argument("--voice", required=True, help="Path to voice_eq.wav")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--bgm-volume", type=float, default=0.22)
    args = ap.parse_args()

    voice = Path(args.voice)
    out_dir = Path(args.out_dir)
    dur = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(voice),
    ]).decode().strip())
    bgm = out_dir / "bgm.wav"
    final_audio = out_dir / "final_audio.m4a"
    synthesize_bgm(bgm, dur + 0.5)
    final_dur = mix_voice_and_bgm(voice, bgm, final_audio, args.bgm_volume)
    print(f"Wrote {final_audio} ({final_dur:.2f}s)")
