# GitHub Copilot Instructions — Repostium Media

Follow all production standards in `AGENTS.md`, `docs/brand-repostium.md`, and `docs/meta-compliance.md`:
- Always use the single unified PNG template `assets/repostium_textbox.png` directly (combined yellow textbox + empty dark source tab + `@repostium.id` footer; visual reference in `assets/contoh_penggunaan.png`) via `assets/render_judul.py`; never recreate boxes, tabs, or footers from HTML/CSS.
- Never add TTS/voiceover; preserve original clip audio (`1.0x`, `acrossfade`, `loudnorm`, `afade`), optionally layered subtly beneath with a royalty-free Repostium identity mood track (`bgm.mood`: `berita`, `kriminal`, `sedih`, `bahagia`, `lucu` from `assets/sounds/` or `scripts/generate_bgm.py`).
- Place concise source attribution (`SC/<handle>`, e.g. `SC/srirahmaw`, `SC/warga`) inside the existing dark tab, and center-align ALL-CAPS captions inside the yellow area.
- Keep Card #1 locked to the first 5 seconds (`00–05 DETIK`) as the title, and cycle Cards #2..N for captions (max `< 60s`).
- Follow Meta Original Content Guidelines (`docs/meta-compliance.md` & `docs/hook-formulas.md`): without changing the card template, write Cards #2..N to bring a **fresh angle or relevant context suited to the video topic** (editorial perspective/analysis, background context, public reaction/pro-contra, everyday impact, or education only when relevant) rather than purely describing what is already visible on screen; blur 100% of third-party watermarks and use multi-clip highlights.
- Keep raw materials in `bahan/`, temporary/QC files in `tmp/`, final outputs in `hasil/`, and clean `bahan/` + `tmp/` via `scripts/cleanup.py` after visual QC passes.
- Ensure all code remains cross-platform across Windows, Linux, macOS, and native Termux (Python + FFmpeg + NumPy + Pillow only, no Playwright/SciPy required).
