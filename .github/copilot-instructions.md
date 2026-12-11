# GitHub Copilot Instructions — Repostium Media

Follow all production standards in `AGENTS.md`, `docs/brand-repostium.md`, and `docs/meta-compliance.md`:
- Always use existing PNG templates directly (`assets/repostium_footer_ringkas_kuning.png` and `assets/repostium_judul_ornamen_template_kosong.png` via `assets/render_judul.py`); never recreate the footer or yellow box from HTML/CSS.
- Never add TTS/voiceover; preserve original clip audio (`1.0x`, `acrossfade`, `loudnorm`).
- Place source attribution (`SUMBER: ...`) in the dark label tab replacing `HEADLINE`.
- Keep Card #1 locked to the first 5 seconds (`00–05 DETIK`) as the title, and cycle Cards #2..N for captions (max `< 60s`).
- Keep raw materials in `bahan/`, temporary/QC files in `tmp/`, final outputs in `hasil/`, and clean `bahan/` + `tmp/` via `scripts/cleanup.py` after visual QC passes.
- Ensure all code remains cross-platform across Windows, Linux, macOS, and native Termux (Python + FFmpeg + NumPy + Pillow only, no Playwright/SciPy required).
