#!/usr/bin/env python3
"""Generate 100% original, royalty-free Repostium Media mood backsound tracks.

Pure Python + NumPy + FFmpeg (zero SciPy / zero external audio dependencies).
Runs natively on Windows, Linux, macOS, and Termux Android ARM64.

Each track embeds a subtle Repostium Media sonic identity motif at the opening
and provides 65 seconds of stereo 48kHz seamless mood backing across 5 news moods:
  - berita   : Modern authoritative newsroom pulse (D minor / Dorian, 112 BPM)
  - kriminal : Tense investigative true-crime suspense (C minor, 86 BPM)
  - sedih    : Warm empathetic felt-piano & strings (A minor, 68 BPM)
  - bahagia  : Uplifting warm acoustic-marimba & pad (G major, 114 BPM)
  - lucu     : Playful pizzicato bass & quirky marimba (C major, 118 BPM)
"""
import argparse
import shutil
import subprocess
import sys
import wave
from pathlib import Path
import numpy as np

SR = 48000
DEFAULT_DURATION = 65.0

MOOD_INFO = {
    "berita": {
        "label": "Berita (Tegas & Informatif)",
        "desc": "Pulse newsroom modern, ritme marimba ringan & pad hangat.",
    },
    "kriminal": {
        "label": "Kriminal (Tegang & Investigasi)",
        "desc": "Drone cello gelap, piano minor misterius, detak investigasi.",
    },
    "sedih": {
        "label": "Sedih (Haru & Empatik)",
        "desc": "Piano felt lembut & string pad hangat yang menyentuh.",
    },
    "bahagia": {
        "label": "Bahagia (Positif & Hangat)",
        "desc": "Petikan hangat & harmoni mayor cerah yang inspiratif.",
    },
    "lucu": {
        "label": "Lucu (Ceria & Unik)",
        "desc": "Bass pizzicato lincah & melodi marimba jenaka.",
    },
}


def midi_to_hz(m: float) -> float:
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def _one_pole_lp(x: np.ndarray, cutoff_hz: float) -> np.ndarray:
    """Fast vectorized 1-pole low-pass filter (works on 1D or 2D array)."""
    # Use FFT-based soft lowpass for zero-loop speed and smooth roll-off in NumPy
    n = x.shape[0]
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    resp = 1.0 / np.sqrt(1.0 + (freqs / max(20.0, cutoff_hz)) ** 4)
    if x.ndim == 1:
        return np.fft.irfft(np.fft.rfft(x) * resp, n=n).astype(np.float32)
    out = np.empty_like(x, dtype=np.float32)
    for ch in range(x.shape[1]):
        out[:, ch] = np.fft.irfft(np.fft.rfft(x[:, ch]) * resp, n=n)
    return out


def _stereo_reverb(sig: np.ndarray, wet: float = 0.28) -> np.ndarray:
    """Lush multi-tap stereo diffuser/reverb using pure NumPy array shifts."""
    n = sig.shape[0]
    dry = sig.astype(np.float32)
    wet_buf = np.zeros_like(dry)
    # Prime-number millisecond taps for smooth stereo ambience without metallic ringing
    taps = [
        (0.029, 0.42, 0.25),
        (0.047, 0.22, 0.40),
        (0.071, 0.34, 0.18),
        (0.103, 0.16, 0.32),
        (0.149, 0.26, 0.14),
        (0.197, 0.12, 0.24),
        (0.263, 0.18, 0.10),
        (0.347, 0.09, 0.15),
    ]
    for delay_s, gl, gr in taps:
        d = int(delay_s * SR)
        if d >= n:
            continue
        # Cross-feed L/R slightly for wide natural space
        wet_buf[d:, 0] += dry[:-d, 0] * gl + dry[:-d, 1] * (gl * 0.4)
        wet_buf[d:, 1] += dry[:-d, 1] * gr + dry[:-d, 0] * (gr * 0.4)
    wet_buf = _one_pole_lp(wet_buf, 3200.0)
    return dry * (1.0 - wet * 0.35) + wet_buf * wet


def _add_stereo(buf: np.ndarray, start_s: float, mono: np.ndarray, pan: float = 0.0, gain: float = 1.0):
    """Place a mono signal into stereo buffer at start_s with equal-power pan (-1..+1)."""
    i0 = int(round(start_s * SR))
    if i0 >= buf.shape[0] or i0 + len(mono) <= 0:
        return
    src_st = max(0, -i0)
    dst_st = max(0, i0)
    count = min(len(mono) - src_st, buf.shape[0] - dst_st)
    if count <= 0:
        return
    angle = (np.clip(pan, -1.0, 1.0) + 1.0) * (np.pi / 4.0)
    gl = float(np.cos(angle) * gain)
    gr = float(np.sin(angle) * gain)
    seg = mono[src_st:src_st + count]
    buf[dst_st:dst_st + count, 0] += seg * gl
    buf[dst_st:dst_st + count, 1] += seg * gr


def _env_adsr(n: int, attack_s: float, decay_s: float, sustain: float = 0.0, release_s: float = 0.08) -> np.ndarray:
    a = min(n, max(1, int(attack_s * SR)))
    r = min(n, max(1, int(release_s * SR)))
    env = np.zeros(n, dtype=np.float32)
    env[:a] = np.linspace(0.0, 1.0, a, dtype=np.float32)
    if sustain > 0.0 and n > a + r:
        d = min(n - a - r, max(1, int(decay_s * SR)))
        env[a:a + d] = np.linspace(1.0, sustain, d, dtype=np.float32)
        env[a + d:n - r] = sustain
        env[n - r:] = np.linspace(sustain, 0.0, r, dtype=np.float32)
    else:
        rem = max(1, n - a)
        t_dec = np.arange(rem, dtype=np.float32) / SR
        tau = max(0.03, decay_s / 3.0)
        tail = np.exp(-t_dec / tau)
        # Smooth release at end
        fade = min(rem, r)
        tail[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        env[a:] = tail
    return env


def synth_felt_piano(midi: float, dur: float, brightness: float = 1.0) -> np.ndarray:
    n = max(16, int(dur * SR))
    t = np.arange(n, dtype=np.float32) / SR
    f0 = midi_to_hz(midi)
    # Warm piano harmonics with slight inharmonicity & faster decay on high partials
    sig = (
        1.00 * np.sin(2 * np.pi * f0 * t) * np.exp(-t * 1.4)
        + 0.42 * brightness * np.sin(2 * np.pi * (f0 * 2.001) * t) * np.exp(-t * 2.4)
        + 0.18 * brightness * np.sin(2 * np.pi * (f0 * 3.004) * t) * np.exp(-t * 3.8)
        + 0.07 * brightness * np.sin(2 * np.pi * (f0 * 4.01) * t) * np.exp(-t * 5.5)
    )
    # Subtle soft hammer thump
    thump = np.sin(2 * np.pi * (f0 * 0.5) * t) * np.exp(-t * 45.0) * 0.12
    env = _env_adsr(n, 0.008, dur * 0.85, sustain=0.0, release_s=0.08)
    return ((sig + thump) * env * 0.45).astype(np.float32)


def synth_marimba(midi: float, dur: float = 0.45) -> np.ndarray:
    n = max(16, int(dur * SR))
    t = np.arange(n, dtype=np.float32) / SR
    f0 = midi_to_hz(midi)
    sig = (
        1.00 * np.sin(2 * np.pi * f0 * t) * np.exp(-t * 7.5)
        + 0.25 * np.sin(2 * np.pi * (f0 * 3.98) * t) * np.exp(-t * 24.0)
        + 0.08 * np.sin(2 * np.pi * (f0 * 9.2) * t) * np.exp(-t * 45.0)
    )
    env = _env_adsr(n, 0.003, dur * 0.9, sustain=0.0, release_s=0.04)
    return (sig * env * 0.55).astype(np.float32)


def synth_warm_pad(midis: list[float], dur: float, bright: float = 0.5) -> np.ndarray:
    n = max(16, int(dur * SR))
    t = np.arange(n, dtype=np.float32) / SR
    sig = np.zeros(n, dtype=np.float32)
    for m in midis:
        f0 = midi_to_hz(m)
        # Dual detuned soft voices per note for lush analog warmth
        sig += np.sin(2 * np.pi * (f0 * 0.997) * t)
        sig += np.sin(2 * np.pi * (f0 * 1.003) * t)
        sig += 0.28 * bright * np.sin(2 * np.pi * (f0 * 2.002) * t)
        sig += 0.09 * bright * np.sin(2 * np.pi * (f0 * 3.0) * t)
    sig /= max(1, len(midis) * 2.2)
    # Slow breathing LFO
    lfo = 0.88 + 0.12 * np.sin(2 * np.pi * 0.35 * t)
    env = _env_adsr(n, min(0.55, dur * 0.28), dur * 0.3, sustain=0.82, release_s=min(0.65, dur * 0.30))
    return (sig * lfo * env * 0.38).astype(np.float32)


def synth_bass(midi: float, dur: float, pluck: bool = False) -> np.ndarray:
    n = max(16, int(dur * SR))
    t = np.arange(n, dtype=np.float32) / SR
    f0 = midi_to_hz(midi)
    if pluck:
        sig = (
            1.00 * np.sin(2 * np.pi * f0 * t) * np.exp(-t * 4.5)
            + 0.45 * np.sin(2 * np.pi * (f0 * 2.0) * t) * np.exp(-t * 8.5)
            + 0.18 * np.sin(2 * np.pi * (f0 * 3.0) * t) * np.exp(-t * 14.0)
        )
        env = _env_adsr(n, 0.004, dur * 0.8, sustain=0.0, release_s=0.03)
    else:
        sig = (
            1.00 * np.sin(2 * np.pi * f0 * t)
            + 0.32 * np.sin(2 * np.pi * (f0 * 2.0) * t)
            + 0.10 * np.sin(2 * np.pi * (f0 * 3.0) * t)
        )
        env = _env_adsr(n, 0.02, 0.25, sustain=0.72, release_s=0.12)
    return (sig * env * 0.42).astype(np.float32)


def synth_kick(dur: float = 0.22, pitch_start: float = 105.0, pitch_end: float = 46.0) -> np.ndarray:
    n = max(16, int(dur * SR))
    t = np.arange(n, dtype=np.float32) / SR
    freq = pitch_end + (pitch_start - pitch_end) * np.exp(-t * 36.0)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    sig = np.sin(phase) * np.exp(-t * 13.0)
    return (sig * 0.45).astype(np.float32)


def synth_shaker(rng: np.random.Generator, dur: float = 0.055) -> np.ndarray:
    n = max(16, int(dur * SR))
    t = np.arange(n, dtype=np.float32) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    # Simple high-pass character via 1st difference
    hp = np.diff(noise, prepend=0.0)
    hp = np.diff(hp, prepend=0.0)
    env = np.exp(-t * 58.0) * _env_adsr(n, 0.002, dur, sustain=0.0, release_s=0.01)
    return (hp * env * 0.14).astype(np.float32)


def _add_repostium_ident(buf: np.ndarray, root_notes: list[float], gain: float = 0.26):
    """Embed subtle 3-note Repostium sonic identity motif at the start (0.12s..1.4s)."""
    offsets = [0.12, 0.34, 0.60]
    pans = [-0.22, 0.18, 0.0]
    for st, midi, pan in zip(offsets, root_notes, pans):
        tone = synth_marimba(midi, dur=1.25) * 0.65 + synth_felt_piano(midi, dur=1.25, brightness=1.15) * 0.55
        _add_stereo(buf, st, tone, pan=pan, gain=gain)


def build_berita(dur: float) -> np.ndarray:
    """Modern authoritative newsroom pulse (D minor / Dorian, 112 BPM)."""
    buf = np.zeros((int(dur * SR), 2), dtype=np.float32)
    rng = np.random.default_rng(101)
    beat = 60.0 / 112.0  # ~0.5357s
    step = beat / 2.0    # 8th note

    # Repostium sonic ident (D5 - A5 - E6)
    _add_repostium_ident(buf, [74, 81, 88], gain=0.28)

    chords = [
        ([50, 57, 62, 65, 69], 38),  # Dm9
        ([46, 53, 58, 62, 69], 34),  # Bbmaj7
        ([43, 50, 55, 58, 65], 31),  # Gm7
        ([45, 52, 57, 62, 67], 33),  # Asus4 -> A7sus4
    ]
    arp_pattern = [0, 2, 3, 2, 4, 3, 2, 1]

    bar_dur = beat * 4.0
    n_bars = int(np.ceil(dur / bar_dur)) + 1
    for b in range(n_bars):
        t0 = b * bar_dur
        if t0 >= dur:
            break
        chord, bass_m = chords[b % len(chords)]
        _add_stereo(buf, t0, synth_warm_pad(chord, bar_dur + 0.3, bright=0.55), pan=0.0, gain=0.38)
        _add_stereo(buf, t0, synth_bass(bass_m, bar_dur * 0.9, pluck=False), pan=0.0, gain=0.45)

        for s in range(8):
            ts = t0 + s * step
            if ts >= dur:
                break
            # Crisp newsroom marimba/pluck pulse
            idx = arp_pattern[s]
            m_note = chord[idx % len(chord)] + 12
            pan = -0.35 if (s % 2 == 0) else 0.35
            vel = 0.24 if (s % 2 == 0) else 0.16
            _add_stereo(buf, ts, synth_marimba(m_note, dur=0.34), pan=pan, gain=vel)
            # Soft news kick on beats 1 & 3 + ghost on 4.5
            if s in (0, 4):
                _add_stereo(buf, ts, synth_kick(0.18, 95, 48), pan=0.0, gain=0.36)
            if s % 2 == 1:
                _add_stereo(buf, ts, synth_shaker(rng, 0.04), pan=0.22, gain=0.22)

    return _stereo_reverb(buf, wet=0.24)


def build_kriminal(dur: float) -> np.ndarray:
    """Tense investigative suspense (C minor, 86 BPM)."""
    buf = np.zeros((int(dur * SR), 2), dtype=np.float32)
    rng = np.random.default_rng(202)
    beat = 60.0 / 86.0  # ~0.6977s
    bar_dur = beat * 4.0

    # Repostium dark ident (C5 - G5 - Db5)
    _add_repostium_ident(buf, [72, 79, 73], gain=0.24)

    chords = [
        ([48, 55, 60, 63], 36),      # Cm
        ([44, 51, 56, 60], 32),      # Ab
        ([41, 48, 53, 56], 29),      # Fm
        ([43, 49, 55, 59], 31),      # G7b9/G tension
    ]
    n_bars = int(np.ceil(dur / bar_dur)) + 1
    for b in range(n_bars):
        t0 = b * bar_dur
        if t0 >= dur:
            break
        chord, bass_m = chords[b % len(chords)]
        _add_stereo(buf, t0, synth_warm_pad(chord, bar_dur + 0.5, bright=0.32), pan=0.0, gain=0.42)
        _add_stereo(buf, t0, synth_bass(bass_m, bar_dur * 0.95, pluck=False), pan=0.0, gain=0.52)

        # Moody sparse piano hits
        _add_stereo(buf, t0 + 0.02, synth_felt_piano(chord[-1] + 12, 2.2, brightness=0.8), pan=-0.28, gain=0.32)
        _add_stereo(buf, t0 + beat * 2.5, synth_felt_piano(chord[1] + 12, 1.8, brightness=0.7), pan=0.30, gain=0.25)

        # Heartbeat low thumps (lub-dub) every bar
        _add_stereo(buf, t0, synth_kick(0.24, 78, 42), pan=0.0, gain=0.45)
        _add_stereo(buf, t0 + beat * 0.55, synth_kick(0.20, 70, 40), pan=0.0, gain=0.30)
        _add_stereo(buf, t0 + beat * 2.0, synth_kick(0.24, 78, 42), pan=0.0, gain=0.40)

        # Subtle investigative sonar ping every 2 bars
        if b % 2 == 1:
            ping = synth_marimba(84, dur=1.6) * 0.5 + synth_felt_piano(84, dur=1.6, brightness=0.6) * 0.4
            _add_stereo(buf, t0 + beat * 3.0, ping, pan=0.42, gain=0.16)
        # Soft ticking clock texture
        for s in range(8):
            ts = t0 + s * (beat * 0.5)
            if ts < dur and s % 2 == 1:
                _add_stereo(buf, ts, synth_shaker(rng, 0.025), pan=-0.32, gain=0.14)

    return _stereo_reverb(buf, wet=0.36)


def build_sedih(dur: float) -> np.ndarray:
    """Emotional empathetic felt-piano & warm strings (A minor, 68 BPM)."""
    buf = np.zeros((int(dur * SR), 2), dtype=np.float32)
    beat = 60.0 / 68.0  # ~0.8824s
    bar_dur = beat * 4.0

    # Repostium gentle ident (E5 - C5 - A4)
    _add_repostium_ident(buf, [76, 72, 69], gain=0.22)

    # Am9 -> Fmaj7 -> C/E -> G6
    progression = [
        ([57, 60, 64, 71], [69, 71, 72, 76], 45),
        ([53, 57, 60, 64], [69, 67, 65, 64], 41),
        ([52, 55, 60, 64], [67, 64, 60, 62], 40),
        ([55, 59, 62, 64], [64, 62, 59, 62], 43),
    ]
    n_bars = int(np.ceil(dur / bar_dur)) + 1
    for b in range(n_bars):
        t0 = b * bar_dur
        if t0 >= dur:
            break
        chord, melody, bass_m = progression[b % len(progression)]
        _add_stereo(buf, t0, synth_warm_pad(chord, bar_dur + 0.7, bright=0.35), pan=0.0, gain=0.44)
        _add_stereo(buf, t0, synth_bass(bass_m - 12, bar_dur * 0.95, pluck=False), pan=0.0, gain=0.34)

        # Warm broken piano chords
        for i, m in enumerate(chord):
            _add_stereo(buf, t0 + i * (beat * 0.5), synth_felt_piano(m, 2.8, brightness=0.72), pan=-0.2 + 0.13 * i, gain=0.34)
        # Expressive top piano melody
        for j, m in enumerate(melody):
            tm = t0 + j * beat + (0.04 if j % 2 else 0.0)
            if tm < dur:
                _add_stereo(buf, tm, synth_felt_piano(m, 2.6, brightness=0.88), pan=0.18, gain=0.36)

    return _stereo_reverb(buf, wet=0.42)


def build_bahagia(dur: float) -> np.ndarray:
    """Uplifting warm feel-good news bed (G major, 114 BPM)."""
    buf = np.zeros((int(dur * SR), 2), dtype=np.float32)
    rng = np.random.default_rng(303)
    beat = 60.0 / 114.0
    step = beat / 2.0
    bar_dur = beat * 4.0

    # Repostium bright ident (G5 - B5 - D6)
    _add_repostium_ident(buf, [79, 83, 86], gain=0.28)

    # Gmaj7 -> D/F# -> Em7 -> Cadd9
    progression = [
        ([55, 59, 62, 66], [67, 71, 74, 71, 78, 74, 71, 67], 43),
        ([54, 57, 62, 66], [66, 69, 74, 69, 78, 74, 69, 66], 42),
        ([52, 55, 59, 62], [64, 67, 71, 67, 74, 71, 67, 64], 40),
        ([48, 55, 60, 62], [60, 64, 67, 62, 72, 67, 64, 62], 36),
    ]
    n_bars = int(np.ceil(dur / bar_dur)) + 1
    for b in range(n_bars):
        t0 = b * bar_dur
        if t0 >= dur:
            break
        chord, arp, bass_m = progression[b % len(progression)]
        _add_stereo(buf, t0, synth_warm_pad(chord, bar_dur + 0.3, bright=0.62), pan=0.0, gain=0.34)
        _add_stereo(buf, t0, synth_bass(bass_m, beat * 1.8, pluck=True), pan=0.0, gain=0.42)
        _add_stereo(buf, t0 + beat * 2.0, synth_bass(bass_m, beat * 1.8, pluck=True), pan=0.0, gain=0.38)

        for s in range(8):
            ts = t0 + s * step
            if ts >= dur:
                break
            m = arp[s % len(arp)]
            pan = -0.32 if s % 2 == 0 else 0.32
            _add_stereo(buf, ts, synth_marimba(m, dur=0.42), pan=pan, gain=0.26)
            _add_stereo(buf, ts, synth_felt_piano(m - 12, dur=0.55, brightness=1.05), pan=-pan * 0.5, gain=0.16)
            if s in (0, 4):
                _add_stereo(buf, ts, synth_kick(0.16, 100, 52), pan=0.0, gain=0.34)
            if s % 2 == 1:
                _add_stereo(buf, ts, synth_shaker(rng, 0.045), pan=0.25, gain=0.24)

    return _stereo_reverb(buf, wet=0.28)


def build_lucu(dur: float) -> np.ndarray:
    """Playful & quirky pizzicato / marimba comedy bed (C major, 118 BPM)."""
    buf = np.zeros((int(dur * SR), 2), dtype=np.float32)
    rng = np.random.default_rng(404)
    beat = 60.0 / 118.0
    step = beat / 2.0
    bar_dur = beat * 4.0

    # Repostium playful ident (C5 - E5 - G5)
    _add_repostium_ident(buf, [72, 76, 79], gain=0.28)

    # Quirky 2-bar loop: C -> G -> Am -> F/G
    bass_lines = [
        [48, None, 52, None, 55, None, 57, 55],
        [43, None, 47, None, 50, None, 55, 50],
        [45, None, 48, None, 52, None, 55, 52],
        [41, None, 45, None, 43, None, 47, 50],
    ]
    melodies = [
        [72, 76, None, 79, 76, None, 74, 72],
        [71, None, 74, 79, None, 74, 71, None],
        [72, 76, 79, None, 81, 79, 76, None],
        [77, None, 76, 74, 72, None, 74, 79],
    ]
    n_bars = int(np.ceil(dur / bar_dur)) + 1
    for b in range(n_bars):
        t0 = b * bar_dur
        if t0 >= dur:
            break
        b_line = bass_lines[b % len(bass_lines)]
        m_line = melodies[b % len(melodies)]

        for s in range(8):
            ts = t0 + s * step
            if ts >= dur:
                break
            bm = b_line[s]
            if bm is not None:
                _add_stereo(buf, ts, synth_bass(bm - 12, dur=0.22, pluck=True), pan=-0.10, gain=0.52)
            mm = m_line[s]
            if mm is not None:
                pan = -0.35 + 0.70 * ((s % 3) / 2.0)
                _add_stereo(buf, ts, synth_marimba(mm, dur=0.22), pan=pan, gain=0.38)
            if s in (0, 4):
                _add_stereo(buf, ts, synth_kick(0.14, 115, 56), pan=0.0, gain=0.30)
            if s in (2, 6):
                _add_stereo(buf, ts, synth_shaker(rng, 0.035), pan=0.35, gain=0.28)
            elif s % 2 == 1:
                _add_stereo(buf, ts, synth_shaker(rng, 0.025), pan=-0.30, gain=0.14)

        # Comic upward pluck accent at end of every 2nd bar
        if b % 2 == 1 and t0 + beat * 3.5 < dur:
            n_boing = int(0.18 * SR)
            tb = np.arange(n_boing, dtype=np.float32) / SR
            f_boing = 420.0 + 380.0 * (tb / 0.18) ** 0.7
            boing = np.sin(2 * np.pi * np.cumsum(f_boing) / SR) * np.exp(-tb * 14.0) * 0.25
            _add_stereo(buf, t0 + beat * 3.5, boing, pan=0.45, gain=0.35)

    return _stereo_reverb(buf, wet=0.18)


BUILDERS = {
    "berita": build_berita,
    "kriminal": build_kriminal,
    "sedih": build_sedih,
    "bahagia": build_bahagia,
    "lucu": build_lucu,
}


def generate_mood_audio(mood: str, out_path: Path, dur: float = DEFAULT_DURATION) -> Path:
    mood = mood.lower().strip()
    if mood not in BUILDERS:
        raise ValueError(f"Mood tidak dikenal '{mood}'. Pilihan: {', '.join(BUILDERS)}")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    buf = BUILDERS[mood](dur)
    # Soft fade in/out + peak normalize to -2 dBFS
    fi = min(len(buf), int(0.15 * SR))
    fo = min(len(buf), int(1.0 * SR))
    buf[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    buf[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]
    peak = float(np.max(np.abs(buf)))
    if peak > 1e-6:
        buf = np.tanh(buf / peak * 1.15) * 0.78

    pcm = (np.clip(buf, -1.0, 1.0) * 32767.0).astype("<i2")
    wav_tmp = out_path.with_suffix(".tmp.wav")
    with wave.open(str(wav_tmp), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    if out_path.suffix.lower() == ".wav":
        shutil.move(str(wav_tmp), str(out_path))
        return out_path

    # Loudness-normalize to -16 LUFS so all 5 mood tracks have consistent reference loudness
    subprocess.run([
        "ffmpeg", "-y", "-i", str(wav_tmp),
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=8",
        "-c:a", "aac", "-b:a", "128k", "-ar", str(SR), "-ac", "2",
        str(out_path),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wav_tmp.unlink(missing_ok=True)
    return out_path


def main():
    ap = argparse.ArgumentParser(description="Generate Repostium Media mood backsound tracks.")
    ap.add_argument("--mood", default="all", help="berita | kriminal | sedih | bahagia | lucu | all")
    ap.add_argument("--dur", type=float, default=DEFAULT_DURATION)
    ap.add_argument("--out-dir", default=str(Path(__file__).resolve().parent.parent / "assets" / "sounds"))
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    targets = list(BUILDERS.keys()) if args.mood == "all" else [args.mood]
    for m in targets:
        out_file = out_dir / f"repostium_{m}.m4a"
        generate_mood_audio(m, out_file, dur=args.dur)
        size_kb = out_file.stat().st_size / 1024.0
        print(f"Generated {out_file} ({size_kb:.1f} KB) — {MOOD_INFO[m]['label']}")


if __name__ == "__main__":
    main()
