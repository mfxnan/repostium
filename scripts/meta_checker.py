#!/usr/bin/env python3
"""Meta-Safe Indonesian word scanner for Repostium Media (ASR & OCR compliance)."""
import re

# (regex_pattern, label, safe_replacement_suggestion)
META_TRIGGER_RULES = [
    (r"\btabrak\s+lari\b", "tabrak lari", "diduga terserempet dan langsung meninggalkan lokasi"),
    (r"\bkecelakaan\s+maut\b", "kecelakaan maut", "insiden lalu lintas"),
    (r"\bkecelakaan\b", "kecelakaan", "insiden lalu lintas"),
    (r"\bterkapar\b", "terkapar", "terjatuh di jalan"),
    (r"\bsekarat\b", "sekarat", "membutuhkan penanganan medis segera"),
    (r"\bberdarah\b", "berdarah", "(hapus detail grafis; fokus ke evakuasi medis)"),
    (r"\bdarah\b", "darah", "(hapus detail grafis)"),
    (r"\bluka\s+parah\b", "luka parah", "mendapatkan penanganan medis"),
    (r"\btewas\b", "tewas", "dinyatakan tidak tertolong (hanya jika ada konfirmasi resmi)"),
    (r"\bmati\b", "mati", "meninggal dunia / tidak tertolong"),
    (r"\bkabur\b", "kabur", "meninggalkan lokasi tanpa berhenti"),
    (r"\bpelaku\b", "pelaku", "pengemudi kendaraan tersebut / pihak yang diduga terlibat"),
    (r"\bkorban\b", "korban", "pengendara / warga yang terdampak"),
    (r"\bmengerikan\b", "mengerikan", "memicu keprihatinan warga"),
    (r"\btragis\b", "tragis", "memprihatinkan"),
    (r"\bbunuh\b|\bmembunuh\b", "bunuh/membunuh", "(hindari kata kekerasan eksplisit)"),
    (r"\bbacok\b|\bmembacok\b", "bacok", "tindakan kekerasan fisik"),
]


def check_meta_safety(text: str) -> list[dict]:
    """Return list of flagged Meta trigger terms found in text."""
    findings = []
    seen = set()
    for pat, label, suggestion in META_TRIGGER_RULES:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            key = (label, m.group(0).lower())
            if key in seen:
                continue
            seen.add(key)
            findings.append({
                "found": m.group(0),
                "label": label,
                "suggestion": suggestion,
            })
    return findings


def auto_soften_text(text: str) -> str:
    """Apply safe automatic journalistic replacements for common high-risk Meta words."""
    replacements = [
        (r"\btabrak\s+lari\b", "meninggalkan lokasi usai insiden"),
        (r"\bkecelakaan\s+maut\b", "insiden lalu lintas"),
        (r"\bkecelakaan\b", "insiden lalu lintas"),
        (r"\bterkapar\b", "terjatuh"),
        (r"\bsekarat\b", "membutuhkan penanganan medis"),
        (r"\bluka\s+parah\b", "membutuhkan penanganan medis"),
        (r"\bkabur\b", "meninggalkan lokasi"),
        (r"\bpelaku\b", "pihak yang diduga terlibat"),
        (r"\bkorban\b", "pengendara"),
        (r"\bmengerikan\b", "memprihatinkan"),
    ]
    out = text
    for pat, rep in replacements:
        out = re.sub(pat, rep, out, flags=re.IGNORECASE)
    return out


def estimate_duration_s(narration: str) -> tuple[int, float]:
    words = [w for w in re.split(r"\s+", narration.strip()) if w]
    # Calibrated to id-ID-ArdiNeural rate=-5% (~130 words/min + lead/tail padding)
    est = round(len(words) / 2.15 + 1.55, 1)
    return len(words), est
