#!/usr/bin/env python3
"""Repostium Media — Lightweight Native Desktop Studio (Windows / Linux / macOS).

100% tanpa web server (memakai tkinter bawaan Python — hanya ~35-50 MB RAM saat idle).
Siap dijalankan langsung (`python studio_desktop.py`) maupun dibuild jadi `.exe` (PyInstaller).

Fitur:
  - Default label sumber huruf kecil (`sc/`), terpisah dari tombol Parse Otomatis (punya tombol Deteksi Sumber sendiri).
  - Panel Sensor & Potong Manual tersembunyi secara default (bisa di-Show / Hide kapan saja).
  - Target durasi default ~1 Menit (59.5s) walau jumlah kartu teks singkat.
  - 5 Suasana Backsound Identitas Repostium bebas hak cipta + tombol Tes Dengar.
  - Streaming render O(1) RAM ke hasil/ + Putar Video / Buka QC / Salin Metadata / Cleanup.
"""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk
from PIL import Image, ImageTk

# Resolve root cleanly for both source execution and frozen PyInstaller .exe
if getattr(sys, "frozen", False):
    _EXE_DIR = Path(sys.executable).resolve().parent
    if (_EXE_DIR / "assets").exists():
        REPO_ROOT = _EXE_DIR
    elif (_EXE_DIR.parent / "assets").exists():
        REPO_ROOT = _EXE_DIR.parent
    else:
        REPO_ROOT = Path.cwd()
    _BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", REPO_ROOT))
else:
    REPO_ROOT = Path(__file__).resolve().parent
    _BUNDLE_ROOT = REPO_ROOT

for _sub in ("scripts", "assets"):
    p1 = REPO_ROOT / _sub
    p2 = _BUNDLE_ROOT / _sub
    if p1.exists() and str(p1) not in sys.path:
        sys.path.insert(0, str(p1))
    elif p2.exists() and str(p2) not in sys.path:
        sys.path.insert(0, str(p2))

# On Windows GUI (pythonw / .exe), prevent child ffmpeg/ffprobe calls from flashing console windows
if sys.platform == "win32":
    _CREATE_NO_WINDOW = 0x08000000
    _ORIG_POPEN = subprocess.Popen

    class _QuietPopen(_ORIG_POPEN):
        def __init__(self, *args, **kwargs):
            kwargs.setdefault("creationflags", 0)
            if not (kwargs["creationflags"] & _CREATE_NO_WINDOW):
                kwargs["creationflags"] |= _CREATE_NO_WINDOW
            super().__init__(*args, **kwargs)

    subprocess.Popen = _QuietPopen  # type: ignore

import numpy as np
from cleanup import cleanup_workspace
from inspect_bahan import AUDIO_EXTS, VIDEO_EXTS, ffprobe_info
from make_video import _compact_social_post, run_project_pipeline
from media_backend import extract_single_frame_pil, probe_video_meta, transform_canvas_rgb
from meta_checker import auto_soften_text, check_meta_safety
from parse_script import detect_source_from_text, parse_timestamped_script

THEMES = {
    "dark": {
        "BG": "#090A0D",
        "CARD": "#111319",
        "FIELD": "#181B23",
        "LINE": "#232734",
        "YELLOW": "#F5C518",
        "TEXT": "#F1F3F7",
        "MUTED": "#8791A4",
        "GREEN": "#22C55E",
        "RED": "#EF4444",
        "GHOST_BG": "#1A1E28",
        "GHOST_ACT": "#242938",
        "DANGER_BG": "#2C1519",
        "DANGER_FG": "#FCA5A5",
        "SUCC_BG": "#142B1E",
        "SUCC_FG": "#86EFAC",
        "PILL_BG": "#1A1E28",
        "META_OK_BG": "#12261B",
        "META_OK_FG": "#86EFAC",
        "META_WARN_BG": "#2C1519",
        "META_WARN_FG": "#FCA5A5",
        "LOG_BG": "#07080C",
        "LOG_FG": "#9BA6BC",
        "STAGE_BG": "#060709",
        "HEAD_FG": "#8791A4",
        "VTRACK": "#334155",
        "VTRACK_ACT": "#38BDF8",
        "TTRACK": "#785A14",
        "TTRACK_ACT": "#F5C518",
    },
    "light": {
        "BG": "#F2F4F8",
        "CARD": "#FFFFFF",
        "FIELD": "#EEF1F6",
        "LINE": "#D8DEE9",
        "YELLOW": "#EAB308",
        "TEXT": "#0F172A",
        "MUTED": "#5B6577",
        "GREEN": "#16A34A",
        "RED": "#DC2626",
        "GHOST_BG": "#EAEFF6",
        "GHOST_ACT": "#DCE3EE",
        "DANGER_BG": "#FEE2E2",
        "DANGER_FG": "#B91C1C",
        "SUCC_BG": "#DCFCE7",
        "SUCC_FG": "#15803D",
        "PILL_BG": "#EEF1F6",
        "META_OK_BG": "#DCFCE7",
        "META_OK_FG": "#166534",
        "META_WARN_BG": "#FEE2E2",
        "META_WARN_FG": "#991B1B",
        "LOG_BG": "#F4F6FA",
        "LOG_FG": "#334155",
        "STAGE_BG": "#E4E8F0",
        "HEAD_FG": "#5B6577",
        "VTRACK": "#CBD5E1",
        "VTRACK_ACT": "#0284C7",
        "TTRACK": "#FDE68A",
        "TTRACK_ACT": "#D97706",
    },
}

BG = THEMES["dark"]["BG"]
CARD = THEMES["dark"]["CARD"]
FIELD = THEMES["dark"]["FIELD"]
LINE = THEMES["dark"]["LINE"]
YELLOW = THEMES["dark"]["YELLOW"]
TEXT = THEMES["dark"]["TEXT"]
MUTED = THEMES["dark"]["MUTED"]
GREEN = THEMES["dark"]["GREEN"]
RED = THEMES["dark"]["RED"]

CANVAS_W, CANVAS_H = 270, 480
TARGET_OPTIONS = [
    ("~1 Menit (59.5s — Default)", "59.5"),
    ("45 Detik", "45"),
    ("30 Detik", "30"),
    ("90 Detik (1,5 Menit)", "90"),
    ("120 Detik (2 Menit)", "120"),
    ("180 Detik (3 Menit)", "180"),
    ("Ikuti Durasi Teks Naskah (Bebas >1 Menit)", "cards"),
    ("Ikuti Durasi Klip Video Asli", "orig"),
]
MOOD_OPTIONS = [
    ("Tanpa Backsound (Audio Asli Murni)", "none"),
    ("Berita (Tegas & Informatif)", "berita"),
    ("Kriminal (Tegang & Investigasi)", "kriminal"),
    ("Sedih (Haru & Empatik)", "sedih"),
    ("Bahagia (Positif & Hangat)", "bahagia"),
    ("Lucu (Ceria & Unik)", "lucu"),
    ("Audio Custom (Semua Format Audio)", "custom"),
]


def _slugify(txt: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", (txt or "").lower()).strip("_")
    return s[:36] or "berita_repostium"


class QueueWriter:
    def __init__(self, q: queue.Queue):
        self.q = q
        self.buf = ""

    def write(self, s: str):
        self.buf += s
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            if line:
                self.q.put(("log", line))

    def flush(self):
        if self.buf.strip():
            self.q.put(("log", self.buf.strip()))
            self.buf = ""


class RepostiumDesktopApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Repostium Studio")
        self.root.geometry("1160x780")
        self.root.minsize(920, 660)
        self.theme_mode = self._load_saved_theme()
        self.root.configure(bg=THEMES[self.theme_mode]["BG"])

        self.bahan_items: list[dict] = []
        self.external_items: list[dict] = []
        self.active_media: dict | None = None
        self.selected_clip_idx: int = -1
        self.default_video_edit: dict = {
            "fit_mode": "fill",
            "video_zoom": 1.0,
            "pan_x": 0.0,
            "pan_y": 0.0,
            "bg_blur": 65.0,
        }
        self.raw_preview_pil = None
        self.clips: list[dict] = []
        self.clips_auto = False
        self.last_auto_mode = "highlights"
        self.cards: list[dict] = [
            {"text": "JUDUL UTAMA BERITA REPOSTIUM DI SINI", "dur": 5.0},
            {"text": "KETERANGAN LOKASI & SUDUT PANDANG KEJADIAN BERGANTI DI KOTAK KUNING STATIS INI.", "dur": 5.0},
            {"text": "MENURUT KAMU BAGAIMANA SOAL PERISTIWA INI? TULIS PENDAPATMU DI KOLOM KOMENTAR!", "dur": 5.0},
        ]
        self.selected_card_idx = 0
        self.box_x = 0.0
        self.box_y = 0.864583
        self.box_scale = 1.0
        self.banner_cfg: dict = {
            "mode": "official",
            "shape": "classic",
            "bg_color": "#FED815",
            "text_color": "#0B0D11",
            "accent_color": "#11141B",
            "tab_bg_color": "#0E1117",
            "tab_text_color": "#FFFFFF",
            "opacity": 1.0,
            "corner_radius": 24,
            "brand_text": "@repostium.id",
            "show_brand": True,
            "show_source_tab": True,
            "brand_logo": "",
            "custom_template": "",
            "text_y_offset": 0,
        }
        self.bgm_src_path = ""
        self.rendering = False
        self.log_queue: queue.Queue = queue.Queue()
        self.preview_photo = None
        self.app_icon_photo = None
        self.header_logo_photo = None
        self.drag_origin = None
        self.audio_proc: subprocess.Popen | None = None
        self.last_result: dict | None = None
        self.meta_has_warn = False

        self._load_logo_images()
        self._setup_styles()
        self._build_ui()
        self._sync_banner_ui()
        self._apply_theme()
        self.refresh_bahan()
        self.refresh_cards_list()
        self.refresh_clips_list()
        self.check_meta_live()
        self.root.after(120, self._poll_queue)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _load_saved_theme(self) -> str:
        try:
            p = REPO_ROOT / ".studio" / "desktop_theme.txt"
            if p.exists():
                val = p.read_text(encoding="utf-8").strip().lower()
                if val in ("dark", "light"):
                    return val
        except Exception:
            pass
        return "dark"

    def _save_theme(self):
        try:
            p = REPO_ROOT / ".studio" / "desktop_theme.txt"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(self.theme_mode, encoding="utf-8")
        except Exception:
            pass

    def _load_logo_images(self):
        for base in (REPO_ROOT, _BUNDLE_ROOT):
            lp = base / "assets" / "logo.png"
            if lp.exists():
                try:
                    im = Image.open(lp).convert("RGBA")
                    self.app_icon_photo = ImageTk.PhotoImage(im.resize((64, 64), Image.LANCZOS))
                    self.root.iconphoto(True, self.app_icon_photo)
                    self.header_logo_photo = ImageTk.PhotoImage(im.resize((30, 30), Image.LANCZOS))
                    break
                except Exception:
                    pass

    def _setup_styles(self):
        st = ttk.Style()
        try:
            st.theme_use("clam")
        except Exception:
            pass
        th = THEMES[self.theme_mode]
        st.configure("TCombobox", fieldbackground=th["FIELD"], background=th["CARD"], foreground=th["TEXT"], bordercolor=th["LINE"], arrowcolor=th["MUTED"])
        st.map("TCombobox", fieldbackground=[("readonly", th["FIELD"])], foreground=[("readonly", th["TEXT"])], selectbackground=[("readonly", th["FIELD"])], selectforeground=[("readonly", th["TEXT"])])
        st.configure("TNotebook", background=th["CARD"], borderwidth=0, tabmargins=[2, 2, 2, 0])
        st.configure("TNotebook.Tab", background=th["BG"], foreground=th["MUTED"], padding=[10, 5], font=("Segoe UI", 8, "bold"), borderwidth=0)
        st.map("TNotebook.Tab", background=[("selected", th["GHOST_ACT"])], foreground=[("selected", th["TEXT"])])
        st.configure("Horizontal.TScale", background=th["CARD"], troughcolor=th["FIELD"], sliderthickness=13, sliderlength=13, borderwidth=0)
        st.configure("Vertical.TScrollbar", background=th["GHOST_BG"], troughcolor=th["BG"], arrowcolor=th["MUTED"], bordercolor=th["BG"], width=8)

    def _btn(self, parent, text, cmd, bg="#1A1E28", fg=TEXT, width=None, role_override=None):
        role = role_override or "ghost"
        if role_override is None:
            if bg == YELLOW or bg == THEMES["dark"]["YELLOW"]:
                role = "yellow"
            elif bg in ("#3B1A1E", "#2C1519"):
                role = "danger"
            elif bg in ("#183A27", "#142B1E"):
                role = "success"
        kw = dict(
            text=text, command=cmd, bg=bg, fg=fg,
            activebackground=YELLOW if role == "yellow" else "#242938",
            activeforeground="#090A0D" if role == "yellow" else TEXT,
            relief="flat", bd=0, padx=10, pady=5, cursor="hand2",
            font=("Segoe UI", 8, "bold"),
        )
        if width:
            kw["width"] = width
        btn = tk.Button(parent, **kw)
        btn._rep_role = role  # type: ignore
        return btn

    def _slider(self, parent, label_text: str, var, frm: float, to: float, cmd, suffix: str = "%", is_int: bool = True, step: float = 1.0):
        th = THEMES[self.theme_mode]
        row = tk.Frame(parent, bg=th["CARD"])
        row.pack(fill="x", pady=(4, 0))
        lbl = tk.Label(row, text=label_text, bg=th["CARD"], fg=th["MUTED"], font=("Segoe UI", 8), anchor="w")
        lbl._rep_role = "muted"  # type: ignore
        lbl.pack(side="left")
        pill = tk.Label(row, text="", bg=th["PILL_BG"], fg=th["TEXT"], font=("Segoe UI", 8, "bold"), padx=6, pady=1)
        pill._rep_role = "pill_txt"  # type: ignore
        pill.pack(side="right")

        def _fmt():
            try:
                v = float(var.get())
                pill.configure(text=f"{int(round(v))}{suffix}" if is_int else f"{v:.1f}{suffix}")
            except Exception:
                pass

        _fmt()
        var.trace_add("write", lambda *_: _fmt())

        def _on_move(raw_val: str):
            val = float(raw_val)
            if step and step > 0:
                val = round(val / step) * step
            var.set(int(round(val)) if is_int else round(val, 2))
            if cmd:
                cmd()

        sc = ttk.Scale(parent, from_=frm, to=to, orient="horizontal", variable=var, command=_on_move)
        sc.pack(fill="x", pady=(0, 2))
        return sc

    def _label_frame(self, parent, title: str):
        th = THEMES[self.theme_mode]
        outer = tk.Frame(parent, bg=th["CARD"], highlightbackground=th["LINE"], highlightthickness=1, padx=10, pady=8)
        outer._rep_role = "card"  # type: ignore
        hdr = tk.Label(outer, text=title.upper(), bg=th["CARD"], fg=th["HEAD_FG"], font=("Segoe UI", 8, "bold"), anchor="w")
        hdr._rep_role = "heading"  # type: ignore
        hdr.pack(fill="x", pady=(0, 6))
        return outer

    def toggle_theme(self):
        self.theme_mode = "light" if self.theme_mode == "dark" else "dark"
        self._save_theme()
        self._apply_theme()

    def _apply_theme(self):
        th = THEMES[self.theme_mode]
        self._setup_styles()
        self.root.configure(bg=th["BG"])
        if hasattr(self, "theme_btn"):
            self.theme_btn.configure(text="Gelap" if self.theme_mode == "light" else "Terang")

        def _walk(w: tk.Widget):
            role = getattr(w, "_rep_role", None)
            if isinstance(w, (ttk.Entry, ttk.Combobox, ttk.Scale, ttk.Notebook, ttk.Scrollbar, ttk.Frame)):
                pass
            elif isinstance(w, tk.Canvas):
                w.configure(bg=th["CARD"] if role == "tl_canvas" else th["STAGE_BG"], highlightbackground=th["LINE"])
            elif isinstance(w, tk.Listbox):
                w.configure(
                    bg=th["FIELD"], fg=th["TEXT"],
                    selectbackground=th["YELLOW"] if role == "accent_sel" else th["LINE"],
                    selectforeground="#090A0D" if role == "accent_sel" else th["TEXT"],
                    highlightbackground=th["LINE"],
                )
            elif isinstance(w, tk.Text):
                if role == "log":
                    w.configure(bg=th["LOG_BG"], fg=th["LOG_FG"], highlightbackground=th["LINE"])
                else:
                    w.configure(bg=th["FIELD"], fg=th["TEXT"], insertbackground=th["YELLOW"], highlightbackground=th["LINE"])
            elif isinstance(w, tk.Entry):
                w.configure(bg=th["FIELD"], fg=th["TEXT"], insertbackground=th["YELLOW"], highlightbackground=th["LINE"])
            elif isinstance(w, tk.Scale):
                w.configure(bg=th["CARD"], fg=th["TEXT"], troughcolor=th["FIELD"])
            elif isinstance(w, tk.Checkbutton):
                w.configure(bg=th["CARD"], fg=th["TEXT"], selectcolor=th["FIELD"], activebackground=th["CARD"], activeforeground=th["TEXT"])
            elif isinstance(w, tk.Button):
                if role == "swatch":
                    pass
                elif role == "yellow":
                    w.configure(bg=th["YELLOW"], fg="#090A0D", activebackground=th["YELLOW"], activeforeground="#090A0D")
                elif role == "danger":
                    w.configure(bg=th["DANGER_BG"], fg=th["DANGER_FG"], activebackground=th["DANGER_BG"], activeforeground=th["DANGER_FG"])
                elif role == "success":
                    w.configure(bg=th["SUCC_BG"], fg=th["SUCC_FG"], activebackground=th["SUCC_BG"], activeforeground=th["SUCC_FG"])
                else:
                    w.configure(bg=th["GHOST_BG"], fg=th["TEXT"], activebackground=th["GHOST_ACT"], activeforeground=th["TEXT"])
            elif isinstance(w, tk.Label):
                if role == "heading":
                    w.configure(bg=th["CARD"], fg=th["HEAD_FG"])
                elif role == "pill":
                    w.configure(bg=th["PILL_BG"])
                elif role == "pill_txt":
                    w.configure(bg=th["PILL_BG"], fg=th["TEXT"])
                elif role == "meta":
                    w.configure(
                        bg=th["META_WARN_BG"] if self.meta_has_warn else th["META_OK_BG"],
                        fg=th["META_WARN_FG"] if self.meta_has_warn else th["META_OK_FG"],
                    )
                elif role == "muted":
                    w.configure(bg=th["CARD"], fg=th["MUTED"])
                else:
                    w.configure(bg=th["CARD"], fg=th["TEXT"])
            elif isinstance(w, tk.Frame):
                if role == "card":
                    w.configure(bg=th["CARD"], highlightbackground=th["LINE"])
                elif role == "bg":
                    w.configure(bg=th["BG"])
                elif role == "stage_wrap":
                    w.configure(bg=th["STAGE_BG"], highlightbackground=th["LINE"])
                else:
                    pbg = str(w.cget("bg"))
                    w.configure(bg=th["BG"] if pbg in (THEMES["dark"]["BG"], THEMES["light"]["BG"]) else th["CARD"])
            for ch in w.winfo_children():
                _walk(ch)

        _walk(self.root)
        if hasattr(self, "clips"):
            self.refresh_clips_list()
        if hasattr(self, "vid_fit_var"):
            self._sync_vid_edit_vars()
        if hasattr(self, "ban_mode_btns"):
            self._sync_banner_ui()
        if hasattr(self, "pos_btns"):
            self._sync_pos_vars()
        if hasattr(self, "tl_canvas"):
            self._redraw_timeline()

    def _build_ui(self):
        # Top Studio Header
        top = tk.Frame(self.root, bg=CARD, highlightbackground=LINE, highlightthickness=1, padx=12, pady=7)
        top._rep_role = "card"  # type: ignore
        top.pack(fill="x", padx=10, pady=(10, 6))
        if self.header_logo_photo is not None:
            tk.Label(top, image=self.header_logo_photo, bg=CARD, bd=0).pack(side="left", padx=(0, 8))
        else:
            tk.Label(top, text="R", bg=YELLOW, fg="#090A0D", font=("Segoe UI", 11, "bold"), padx=7, pady=2).pack(side="left", padx=(0, 8))
        tk.Label(top, text="Repostium Studio", bg=CARD, fg=TEXT, font=("Segoe UI", 11, "bold")).pack(side="left")
        res_pill = tk.Label(top, text="1080×1920 • NLE", bg=THEMES[self.theme_mode]["PILL_BG"], fg=MUTED, font=("Segoe UI", 8, "bold"), padx=8, pady=2)
        res_pill._rep_role = "pill"  # type: ignore
        res_pill.pack(side="left", padx=8)

        self.top_export_btn = self._btn(top, "Ekspor Video", lambda: self.start_render(False), bg=YELLOW, fg="#090A0D")
        self.top_export_btn.pack(side="right", padx=(6, 0))
        self._btn(top, "Bersihkan", self.run_cleanup, bg="#2C1519", fg="#FCA5A5").pack(side="right", padx=(6, 0))
        self.theme_btn = self._btn(top, "Terang", self.toggle_theme)
        self.theme_btn.pack(side="right")

        # Main 3-Pane NLE Shell (Left Assets/Script/Export | Center Monitor & Timeline | Right Inspector)
        self.body = tk.Frame(self.root, bg=BG)
        self.body._rep_role = "bg"  # type: ignore
        self.body.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.body.grid_rowconfigure(0, weight=1)
        self.body.grid_columnconfigure(0, weight=0, minsize=345)
        self.body.grid_columnconfigure(1, weight=1, minsize=340)
        self.body.grid_columnconfigure(2, weight=0, minsize=325)

        # ---- PANE 1 (LEFT): TABBED WORKSPACE (MEDIA | TEKS | AUDIO & EKSPOR) ----
        left_shell = tk.Frame(self.body, bg=CARD, highlightbackground=LINE, highlightthickness=1, padx=8, pady=8)
        left_shell._rep_role = "card"  # type: ignore
        left_shell.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        self.left_tabs = ttk.Notebook(left_shell)
        self.left_tabs.pack(fill="both", expand=True)
        t_media = tk.Frame(self.left_tabs, bg=CARD, padx=4, pady=6)
        t_text = tk.Frame(self.left_tabs, bg=CARD, padx=4, pady=6)
        t_export = tk.Frame(self.left_tabs, bg=CARD, padx=4, pady=6)
        self.left_tabs.add(t_media, text="Media & Klip")
        self.left_tabs.add(t_text, text="Teks & Naskah")
        self.left_tabs.add(t_export, text="Audio & Ekspor")

        # Tab 1: Media & Timeline Clips
        hdr_b = tk.Label(t_media, text="BAHAN MENTAH (BAHAN/)", bg=CARD, fg=MUTED, font=("Segoe UI", 8, "bold"), anchor="w")
        hdr_b._rep_role = "heading"  # type: ignore
        hdr_b.pack(fill="x", pady=(0, 4))
        r_b = tk.Frame(t_media, bg=CARD)
        r_b.pack(fill="x", pady=(0, 6))
        self._btn(r_b, "+ Pilih Media PC", self.pick_pc_files, bg=YELLOW, fg="#090A0D").pack(side="left", fill="x", expand=True, padx=(0, 4))
        self._btn(r_b, "↻", self.refresh_bahan).pack(side="left", padx=(0, 4))
        self._btn(r_b, "✕", self.remove_selected_bahan, bg="#2C1519", fg="#FCA5A5").pack(side="right")

        f_blb = tk.Frame(t_media, bg=CARD)
        f_blb.pack(fill="x", pady=(0, 10))
        self.bahan_lb = tk.Listbox(f_blb, height=6, bg=FIELD, fg=TEXT, selectbackground=YELLOW, selectforeground="#090A0D", bd=0, highlightthickness=1, highlightbackground=LINE, font=("Segoe UI", 9))
        self.bahan_lb._rep_role = "accent_sel"  # type: ignore
        sb_b = ttk.Scrollbar(f_blb, orient="vertical", command=self.bahan_lb.yview)
        self.bahan_lb.configure(yscrollcommand=sb_b.set)
        self.bahan_lb.pack(side="left", fill="both", expand=True)
        sb_b.pack(side="right", fill="y")
        self.bahan_lb.bind("<<ListboxSelect>>", self._on_bahan_select)
        self.bahan_lb.bind("<Double-Button-1>", self._on_bahan_double_click)
        self.bahan_lb.bind("<Delete>", lambda _e: self.remove_selected_bahan())

        r_tlh = tk.Frame(t_media, bg=CARD)
        r_tlh.pack(fill="x", pady=(2, 4))
        hdr_tl = tk.Label(r_tlh, text="TIMELINE KLIP (AUDIO ASLI)", bg=CARD, fg=MUTED, font=("Segoe UI", 8, "bold"), anchor="w")
        hdr_tl._rep_role = "heading"  # type: ignore
        hdr_tl.pack(side="left")
        self.clip_pill = tk.Label(r_tlh, text="0 klip • 0.0s / 60s", bg="#1A1E28", fg=GREEN, font=("Segoe UI", 8, "bold"), padx=7, pady=2)
        self.clip_pill._rep_role = "pill"  # type: ignore
        self.clip_pill.pack(side="right")

        r_td = tk.Frame(t_media, bg=CARD)
        r_td.pack(fill="x", pady=(0, 6))
        lbl_t = tk.Label(r_td, text="Target:", bg=CARD, fg=MUTED, font=("Segoe UI", 8))
        lbl_t._rep_role = "muted"  # type: ignore
        lbl_t.pack(side="left")
        self.target_var = tk.StringVar(value=TARGET_OPTIONS[0][0])
        self.target_cb = ttk.Combobox(r_td, textvariable=self.target_var, values=[x[0] for x in TARGET_OPTIONS], state="readonly", width=26)
        self.target_cb.pack(side="right", fill="x", expand=True, padx=(4, 0))
        self.target_cb.bind("<<ComboboxSelected>>", lambda _e: self._on_target_change())

        f_clb = tk.Frame(t_media, bg=CARD)
        f_clb.pack(fill="both", expand=True, pady=(0, 6))
        self.clips_lb = tk.Listbox(f_clb, height=11, bg=FIELD, fg=TEXT, selectbackground="#232734", bd=0, highlightthickness=1, highlightbackground=LINE, font=("Segoe UI", 9))
        sb_c = ttk.Scrollbar(f_clb, orient="vertical", command=self.clips_lb.yview)
        self.clips_lb.configure(yscrollcommand=sb_c.set)
        self.clips_lb.pack(side="left", fill="both", expand=True)
        sb_c.pack(side="right", fill="y")
        self.clips_lb.bind("<<ListboxSelect>>", self._on_clip_select)
        self.clips_lb.bind("<Delete>", lambda _e: self.remove_selected_clip())

        r_c1 = tk.Frame(t_media, bg=CARD)
        r_c1.pack(fill="x")
        self._btn(r_c1, "Sorotan ~60s", lambda: self.auto_fill_clips("highlights"), bg=YELLOW, fg="#090A0D").pack(side="left", fill="x", expand=True, padx=(0, 4))
        self._btn(r_c1, "Utuh", lambda: self.auto_fill_clips("continuous")).pack(side="left", padx=(0, 4))
        self._btn(r_c1, "✕ Klip", self.remove_selected_clip, bg="#2C1519", fg="#FCA5A5").pack(side="left", padx=(0, 4))
        self._btn(r_c1, "✕ All", self.clear_clips, bg="#2C1519", fg="#FCA5A5").pack(side="right")

        # Tab 2: Script, Source & Cards
        r_src = tk.Frame(t_text, bg=CARD)
        r_src.pack(fill="x", pady=(0, 6))
        lbl_s = tk.Label(r_src, text="Sumber:", bg=CARD, fg=MUTED, font=("Segoe UI", 8))
        lbl_s._rep_role = "muted"  # type: ignore
        lbl_s.pack(side="left")
        self.source_var = tk.StringVar(value="sc/")
        self.source_var.trace_add("write", lambda *_: self.update_card_preview_text())
        tk.Entry(r_src, textvariable=self.source_var, bg=FIELD, fg=TEXT, insertbackground=YELLOW, bd=0, highlightthickness=1, highlightbackground=LINE, width=18).pack(side="left", fill="x", expand=True, padx=4, ipady=4)
        self._btn(r_src, "Deteksi", self.detect_source_only).pack(side="left", padx=(0, 3))
        self._btn(r_src, "↺ sc/", lambda: self.source_var.set("sc/")).pack(side="left")
        self.slug_var = tk.StringVar(value="berita_repostium")

        r_raw_hdr = tk.Frame(t_text, bg=CARD)
        r_raw_hdr.pack(fill="x", pady=(2, 2))
        lbl_raw = tk.Label(r_raw_hdr, text="Naskah Timestamp (00–05 DETIK...)", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w")
        lbl_raw._rep_role = "muted"  # type: ignore
        lbl_raw.pack(side="left")
        self._btn(r_raw_hdr, "Bersih", self.clear_raw_script, bg="#2C1519", fg="#FCA5A5").pack(side="right", padx=(4, 0))
        self._btn(r_raw_hdr, "Tempel", self.paste_raw_script).pack(side="right")

        self.raw_script_txt = tk.Text(t_text, height=5, bg=FIELD, fg=TEXT, insertbackground=YELLOW, bd=0, highlightthickness=1, highlightbackground=LINE, font=("Segoe UI", 9), wrap="word")
        self.raw_script_txt.pack(fill="x", pady=(2, 6))
        r_parse = tk.Frame(t_text, bg=CARD)
        r_parse.pack(fill="x", pady=(0, 8))
        self._btn(r_parse, "Parse Otomatis", self.parse_raw_script, bg=YELLOW, fg="#090A0D").pack(side="left", fill="x", expand=True, padx=(0, 4))
        self._btn(r_parse, "Haluskan Meta", self.soften_all_cards).pack(side="right")

        hdr_c = tk.Label(t_text, text="KARTU TEKS BERGANTI", bg=CARD, fg=MUTED, font=("Segoe UI", 8, "bold"), anchor="w")
        hdr_c._rep_role = "heading"  # type: ignore
        hdr_c.pack(fill="x", pady=(2, 4))
        self.cards_lb = tk.Listbox(t_text, height=6, bg=FIELD, fg=TEXT, selectbackground=YELLOW, selectforeground="#090A0D", bd=0, highlightthickness=1, highlightbackground=LINE, font=("Segoe UI", 8))
        self.cards_lb._rep_role = "accent_sel"  # type: ignore
        self.cards_lb.pack(fill="x", pady=(0, 6))
        self.cards_lb.bind("<<ListboxSelect>>", self._on_card_select)

        self.card_edit_txt = tk.Text(t_text, height=4, bg=FIELD, fg=TEXT, insertbackground=YELLOW, bd=0, highlightthickness=1, highlightbackground=LINE, font=("Segoe UI", 9), wrap="word")
        self.card_edit_txt.pack(fill="x", pady=(0, 6))
        self.card_edit_txt.bind("<KeyRelease>", self._on_card_edit)
        c_btns = tk.Frame(t_text, bg=CARD)
        c_btns.pack(fill="x", pady=(0, 6))
        lbl_d = tk.Label(c_btns, text="Durasi(s):", bg=CARD, fg=MUTED, font=("Segoe UI", 8))
        lbl_d._rep_role = "muted"  # type: ignore
        lbl_d.pack(side="left")
        self.card_dur_var = tk.StringVar(value="5.0")
        e_dur = tk.Entry(c_btns, textvariable=self.card_dur_var, width=5, bg=FIELD, fg=TEXT, bd=0, highlightthickness=1, highlightbackground=LINE)
        e_dur.pack(side="left", padx=4, ipady=2)
        e_dur.bind("<KeyRelease>", self._on_card_dur_edit)
        self._btn(c_btns, "+ Kartu", self.add_card).pack(side="left", padx=2)
        self._btn(c_btns, "✕", self.del_card, bg="#2C1519", fg="#FCA5A5").pack(side="right")

        self.meta_lbl = tk.Label(t_text, text="✓ Semua teks kartu aman dari kata pemicu moderasi Meta.", bg="#12261B", fg="#86EFAC", font=("Segoe UI", 8), anchor="w", padx=8, pady=5, wraplength=310, justify="left")
        self.meta_lbl._rep_role = "meta"  # type: ignore
        self.meta_lbl.pack(fill="x")

        # Tab 3: Audio, Metadata & Export
        hdr_a = tk.Label(t_export, text="BACKSOUND IDENTITAS", bg=CARD, fg=MUTED, font=("Segoe UI", 8, "bold"), anchor="w")
        hdr_a._rep_role = "heading"  # type: ignore
        hdr_a.pack(fill="x", pady=(0, 4))
        self.mood_var = tk.StringVar(value=MOOD_OPTIONS[0][0])
        self.mood_cb = ttk.Combobox(t_export, textvariable=self.mood_var, values=[x[0] for x in MOOD_OPTIONS], state="readonly")
        self.mood_cb.pack(fill="x", pady=(0, 4))
        self.mood_cb.bind("<<ComboboxSelected>>", lambda _e: self._on_mood_change())

        self.bgm_vol_var = tk.IntVar(value=22)
        self._slider(t_export, "Volume Backsound", self.bgm_vol_var, 8, 45, None, suffix="%", is_int=True, step=1)

        r_bgm_c = tk.Frame(t_export, bg=CARD)
        r_bgm_c.pack(fill="x", pady=(4, 2))
        self._btn(r_bgm_c, "Audio Custom...", self.pick_custom_bgm).pack(side="left", fill="x", expand=True, padx=(0, 4))
        self._btn(r_bgm_c, "Tes/Stop", self.toggle_test_bgm).pack(side="left", padx=(0, 4))
        self._btn(r_bgm_c, "✕", self.clear_custom_bgm, bg="#2C1519", fg="#FCA5A5").pack(side="right")
        self.bgm_custom_var = tk.StringVar(value="Tanpa audio custom (klik Audio Custom atau 2x klik [AUD])")
        lbl_bc = tk.Label(t_export, textvariable=self.bgm_custom_var, bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w", wraplength=310, justify="left")
        lbl_bc._rep_role = "muted"  # type: ignore
        lbl_bc.pack(fill="x", pady=(0, 8))

        hdr_m = tk.Label(t_export, text="METADATA & EKSPOR", bg=CARD, fg=MUTED, font=("Segoe UI", 8, "bold"), anchor="w")
        hdr_m._rep_role = "heading"  # type: ignore
        hdr_m.pack(fill="x", pady=(2, 4))
        tk.Label(t_export, text="Judul YouTube Shorts (≤70)", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w").pack(fill="x")
        self.yt_var = tk.StringVar()
        tk.Entry(t_export, textvariable=self.yt_var, bg=FIELD, fg=TEXT, insertbackground=YELLOW, bd=0, highlightthickness=1, highlightbackground=LINE).pack(fill="x", pady=(1, 4), ipady=3)
        tk.Label(t_export, text="Hashtag", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w").pack(fill="x")
        self.tags_var = tk.StringVar(value="#Repostium #BeritaTerkini #Viral")
        tk.Entry(t_export, textvariable=self.tags_var, bg=FIELD, fg=TEXT, insertbackground=YELLOW, bd=0, highlightthickness=1, highlightbackground=LINE).pack(fill="x", pady=(1, 4), ipady=3)
        tk.Label(t_export, text="Pinned Comment", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w").pack(fill="x")
        self.pin_var = tk.StringVar(value="Menurut kamu bagaimana soal peristiwa ini? Tulis pendapatmu di kolom komentar.")
        tk.Entry(t_export, textvariable=self.pin_var, bg=FIELD, fg=TEXT, insertbackground=YELLOW, bd=0, highlightthickness=1, highlightbackground=LINE).pack(fill="x", pady=(1, 8), ipady=3)

        r_act = tk.Frame(t_export, bg=CARD)
        r_act.pack(fill="x", pady=(0, 6))
        self.render_btn = self._btn(r_act, "Ekspor ke hasil/ (Tahan QC)", lambda: self.start_render(False), bg=YELLOW, fg="#090A0D")
        self.render_btn.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.render_clean_btn = self._btn(r_act, "+ Bersih", lambda: self.start_render(True), bg="#142B1E", fg="#86EFAC")
        self.render_clean_btn.pack(side="right")

        self.log_txt = tk.Text(t_export, height=7, bg="#07080C", fg="#9BA6BC", bd=0, highlightthickness=1, highlightbackground=LINE, font=("Consolas", 8), state="disabled")
        self.log_txt._rep_role = "log"  # type: ignore
        self.log_txt.pack(fill="both", expand=True, pady=(0, 6))

        r_res = tk.Frame(t_export, bg=CARD)
        r_res.pack(fill="x")
        self.play_btn = self._btn(r_res, "Putar", self.play_result_video)
        self.play_btn.pack(side="left", fill="x", expand=True, padx=(0, 3))
        self.qc_btn = self._btn(r_res, "QC Sheet", self.open_qc_sheet)
        self.qc_btn.pack(side="left", fill="x", expand=True, padx=(0, 3))
        self.copy_meta_btn = self._btn(r_res, "Salin Meta", self.copy_metadata)
        self.copy_meta_btn.pack(side="left", fill="x", expand=True, padx=(0, 3))
        self._btn(r_res, "Folder", lambda: self._open_path(REPO_ROOT / "hasil")).pack(side="right")

        # ---- PANE 2 (CENTER): 9:16 MONITOR VIEWPORT + INTERACTIVE TIMELINE ----
        center = tk.Frame(self.body, bg=THEMES[self.theme_mode]["STAGE_BG"], highlightbackground=LINE, highlightthickness=1, padx=12, pady=10)
        center._rep_role = "stage_wrap"  # type: ignore
        center.grid(row=0, column=1, sticky="nsew")

        r_ctop = tk.Frame(center, bg=CARD, padx=8, pady=6, highlightbackground=LINE, highlightthickness=1)
        r_ctop._rep_role = "card"  # type: ignore
        r_ctop.pack(fill="x", pady=(0, 8))

        self.pos_btns = {
            "top": self._btn(r_ctop, "Atas", lambda: self.set_box_preset("top")),
            "mid": self._btn(r_ctop, "Tengah", lambda: self.set_box_preset("mid")),
            "bottom": self._btn(r_ctop, "Bawah", lambda: self.set_box_preset("bottom"), bg=YELLOW, fg="#090A0D"),
        }
        for k in ("top", "mid", "bottom"):
            self.pos_btns[k].pack(side="left", padx=(0, 4))

        self.media_lbl = tk.Label(r_ctop, text="Seret kotak banner di monitor 9:16", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="e")
        self.media_lbl._rep_role = "muted"  # type: ignore
        self.media_lbl.pack(side="right", fill="x", expand=True)

        self.canvas = tk.Canvas(center, width=CANVAS_W, height=CANVAS_H, bg="#050608", highlightthickness=1, highlightbackground=LINE, cursor="fleur")
        self.canvas.pack(pady=4)
        self.canvas.bind("<ButtonPress-1>", self._on_canvas_down)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_up)

        f_tl_box = tk.Frame(center, bg=CARD, highlightbackground=LINE, highlightthickness=1, padx=8, pady=6)
        f_tl_box._rep_role = "card"  # type: ignore
        f_tl_box.pack(fill="x", pady=(6, 0))

        self.scrub_var = tk.DoubleVar(value=0.0)
        self.scrub_scale = self._slider(f_tl_box, "Frame Background", self.scrub_var, 0.0, 10.0, self._on_scrub, suffix="s", is_int=False, step=0.5)

        self.tl_canvas = tk.Canvas(f_tl_box, height=54, bg=CARD, highlightthickness=0, cursor="hand2")
        self.tl_canvas._rep_role = "tl_canvas"  # type: ignore
        self.tl_canvas.pack(fill="x", pady=(4, 0))
        self.tl_canvas.bind("<Configure>", lambda _e: self._redraw_timeline())
        self.tl_canvas.bind("<Button-1>", self._on_timeline_click)

        # ---- PANE 3 (RIGHT): INSPECTOR (FRAME & POSISI | BANNER & BRAND) ----
        self.col3 = tk.Frame(self.body, bg=CARD, highlightbackground=LINE, highlightthickness=1, padx=8, pady=8)
        self.col3._rep_role = "card"  # type: ignore
        self.col3.grid(row=0, column=2, sticky="nsew", padx=(8, 0))

        self.col3_tabs = ttk.Notebook(self.col3)
        self.col3_tabs.pack(fill="both", expand=True)
        tab_pos = tk.Frame(self.col3_tabs, bg=CARD, padx=4, pady=6)
        tab_ban = tk.Frame(self.col3_tabs, bg=CARD, padx=4, pady=6)
        self.col3_tabs.add(tab_pos, text="Frame & Posisi")
        self.col3_tabs.add(tab_ban, text="Banner & Brand")

        # Video Crop / Resize / Zoom / Blur
        hdr_vf = tk.Label(tab_pos, text="CROP, ZOOM & BLUR VIDEO", bg=CARD, fg=MUTED, font=("Segoe UI", 8, "bold"), anchor="w")
        hdr_vf._rep_role = "heading"  # type: ignore
        hdr_vf.pack(fill="x", pady=(0, 4))
        r_vf = tk.Frame(tab_pos, bg=CARD)
        r_vf.pack(fill="x", pady=(0, 4))
        self.vid_fit_var = tk.StringVar(value="fill")
        self.btn_fit_fill = self._btn(r_vf, "Fill 9:16", lambda: self.set_video_fit_mode("fill"), bg=YELLOW, fg="#090A0D")
        self.btn_fit_fill.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.btn_fit_contain = self._btn(r_vf, "Fit + Blur", lambda: self.set_video_fit_mode("fit"))
        self.btn_fit_contain.pack(side="left", fill="x", expand=True)

        self.vid_zoom_var = tk.IntVar(value=100)
        self.vid_panx_var = tk.IntVar(value=0)
        self.vid_pany_var = tk.IntVar(value=0)
        self.vid_blur_var = tk.IntVar(value=65)

        self._slider(tab_pos, "Zoom Video", self.vid_zoom_var, 50, 250, self._on_vid_edit_slider, suffix="%", is_int=True, step=2)
        self._slider(tab_pos, "Background Blur", self.vid_blur_var, 0, 100, self._on_vid_edit_slider, suffix="%", is_int=True, step=2)
        self._slider(tab_pos, "Crop X", self.vid_panx_var, -50, 50, self._on_vid_edit_slider, suffix="%", is_int=True, step=1)
        self._slider(tab_pos, "Crop Y", self.vid_pany_var, -50, 50, self._on_vid_edit_slider, suffix="%", is_int=True, step=1)

        r_va = tk.Frame(tab_pos, bg=CARD)
        r_va.pack(fill="x", pady=(4, 10))
        self._btn(r_va, "Reset Frame", self.reset_video_edit).pack(side="left", padx=(0, 4))
        self._btn(r_va, "Terapkan ke Semua", self.apply_video_edit_all).pack(side="right", fill="x", expand=True)

        # Textbox Position & Scale
        hdr_bx = tk.Label(tab_pos, text="POSISI & SKALA TEXTBOX", bg=CARD, fg=MUTED, font=("Segoe UI", 8, "bold"), anchor="w")
        hdr_bx._rep_role = "heading"  # type: ignore
        hdr_bx.pack(fill="x", pady=(4, 2))
        self.box_y_var = tk.DoubleVar(value=86.5)
        self.box_x_var = tk.IntVar(value=0)
        self.box_scale_var = tk.IntVar(value=100)
        self._slider(tab_pos, "Posisi Vertikal (Y)", self.box_y_var, 14.0, 87.0, self._on_pos_slider, suffix="%", is_int=False, step=0.5)
        self._slider(tab_pos, "Geser Horizontal (X)", self.box_x_var, -25, 25, self._on_pos_slider, suffix="%", is_int=True, step=1)
        self._slider(tab_pos, "Skala Textbox", self.box_scale_var, 65, 105, self._on_pos_slider, suffix="%", is_int=True, step=1)

        # ---- TAB 2: CUSTOM BANNER STYLE & BRANDING ----
        r_bm = tk.Frame(tab_ban, bg=CARD)
        r_bm.pack(fill="x", pady=(0, 6))
        self.ban_mode_btns = {
            "official": self._btn(r_bm, "Resmi", lambda: self.set_banner_mode("official"), bg=YELLOW, fg="#090A0D"),
            "builder": self._btn(r_bm, "Custom", lambda: self.set_banner_mode("builder")),
            "custom_png": self._btn(r_bm, "Upload PNG", lambda: self.set_banner_mode("custom_png")),
        }
        for k in ("official", "builder", "custom_png"):
            self.ban_mode_btns[k].pack(side="left", fill="x", expand=True, padx=(0 if k == "official" else 3, 0))

        self.ban_official_hint = tk.Label(tab_ban, text="Memakai template resmi assets/repostium_textbox.png.\nPilih Custom atau Upload PNG untuk branding sendiri.", bg=CARD, fg=MUTED, font=("Segoe UI", 8), justify="left", anchor="w")
        self.ban_official_hint._rep_role = "muted"  # type: ignore

        self.ban_builder_frm = tk.Frame(tab_ban, bg=CARD)
        r_bp1 = tk.Frame(self.ban_builder_frm, bg=CARD)
        r_bp1.pack(fill="x", pady=(2, 3))
        for k, nm in (("repostium", "Kuning"), ("breaking", "Breaking"), ("blue", "Biru")):
            self._btn(r_bp1, nm, lambda key=k: self.apply_banner_preset_theme(key)).pack(side="left", fill="x", expand=True, padx=(0 if k == "repostium" else 3, 0))
        r_bp2 = tk.Frame(self.ban_builder_frm, bg=CARD)
        r_bp2.pack(fill="x", pady=(0, 6))
        for k, nm in (("dark", "Gelap"), ("white", "Putih"), ("green", "Hijau")):
            self._btn(r_bp2, nm, lambda key=k: self.apply_banner_preset_theme(key)).pack(side="left", fill="x", expand=True, padx=(0 if k == "dark" else 3, 0))

        r_bshp = tk.Frame(self.ban_builder_frm, bg=CARD)
        r_bshp.pack(fill="x", pady=(0, 6))
        tk.Label(r_bshp, text="Bentuk:", bg=CARD, fg=MUTED, font=("Segoe UI", 8)).pack(side="left")
        self._ban_shape_map = [
            ("Classic Repostium", "classic"),
            ("Rounded Modern", "rounded"),
            ("Breaking News TV", "breaking"),
            ("Minimal Glass", "minimal"),
            ("Pill Ribbon", "pill_ribbon"),
        ]
        self.ban_shape_var = tk.StringVar(value="Classic Repostium")
        cb_shp = ttk.Combobox(r_bshp, textvariable=self.ban_shape_var, values=[x[0] for x in self._ban_shape_map], state="readonly")
        cb_shp.pack(side="left", fill="x", expand=True, padx=(6, 0))
        cb_shp.bind("<<ComboboxSelected>>", lambda _e: self.on_banner_change())

        r_bcol = tk.Frame(self.ban_builder_frm, bg=CARD)
        r_bcol.pack(fill="x", pady=(0, 6))
        self.ban_color_btns = {}
        for key, lbl_c in (("bg_color", "Kotak"), ("text_color", "Teks"), ("accent_color", "Aksen"), ("tab_bg_color", "Tab"), ("tab_text_color", "Label")):
            cell = tk.Frame(r_bcol, bg=CARD)
            cell.pack(side="left", fill="x", expand=True, padx=2)
            sw = tk.Button(cell, text="", relief="flat", bd=1, height=1, cursor="hand2", command=lambda ck=key: self.pick_banner_color(ck))
            sw._rep_role = "swatch"  # type: ignore
            sw.pack(fill="x")
            lbl_sw = tk.Label(cell, text=lbl_c, bg=CARD, fg=MUTED, font=("Segoe UI", 7))
            lbl_sw._rep_role = "muted"  # type: ignore
            lbl_sw.pack()
            self.ban_color_btns[key] = sw

        self.ban_rad_var = tk.IntVar(value=24)
        self.ban_op_var = tk.IntVar(value=100)
        self._slider(self.ban_builder_frm, "Radius Sudut", self.ban_rad_var, 0, 48, self.on_banner_change, suffix="px", is_int=True, step=2)
        self._slider(self.ban_builder_frm, "Opacity Banner", self.ban_op_var, 35, 100, self.on_banner_change, suffix="%", is_int=True, step=5)

        self.ban_png_frm = tk.Frame(tab_ban, bg=CARD)
        r_png = tk.Frame(self.ban_png_frm, bg=CARD)
        r_png.pack(fill="x", pady=(2, 3))
        self._btn(r_png, "Pilih PNG / Gambar", self.pick_banner_template, bg=YELLOW, fg="#090A0D").pack(side="left", fill="x", expand=True, padx=(0, 4))
        self._btn(r_png, "✕", self.clear_banner_template, bg="#2C1519", fg="#FCA5A5").pack(side="right")
        self.ban_tpl_lbl = tk.Label(self.ban_png_frm, text="Disarankan PNG transparan 1080×1920 atau 1080×520.", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w")
        self.ban_tpl_lbl._rep_role = "muted"  # type: ignore
        self.ban_tpl_lbl.pack(fill="x")

        self.ban_brand_frm = tk.Frame(tab_ban, bg=CARD)
        r_bchk = tk.Frame(self.ban_brand_frm, bg=CARD)
        r_bchk.pack(fill="x", pady=(6, 2))
        self.ban_show_src_var = tk.BooleanVar(value=True)
        self.ban_show_brand_var = tk.BooleanVar(value=True)
        tk.Checkbutton(r_bchk, text="Tab Sumber", variable=self.ban_show_src_var, command=self.on_banner_change, bg=CARD, fg=TEXT, selectcolor=FIELD, font=("Segoe UI", 8)).pack(side="left", padx=(0, 10))
        tk.Checkbutton(r_bchk, text="Footer Brand", variable=self.ban_show_brand_var, command=self.on_banner_change, bg=CARD, fg=TEXT, selectcolor=FIELD, font=("Segoe UI", 8)).pack(side="left")

        r_btxt = tk.Frame(self.ban_brand_frm, bg=CARD)
        r_btxt.pack(fill="x", pady=(0, 4))
        tk.Label(r_btxt, text="Brand:", bg=CARD, fg=MUTED, font=("Segoe UI", 8)).pack(side="left")
        self.ban_brand_var = tk.StringVar(value="@repostium.id")
        ent_brand = tk.Entry(r_btxt, textvariable=self.ban_brand_var, bg=FIELD, fg=TEXT, insertbackground=YELLOW, bd=0, highlightthickness=1, highlightbackground=LINE)
        ent_brand.pack(side="left", fill="x", expand=True, padx=(6, 0), ipady=3)
        ent_brand.bind("<KeyRelease>", lambda _e: self.on_banner_change())

        r_blg = tk.Frame(self.ban_brand_frm, bg=CARD)
        r_blg.pack(fill="x", pady=(0, 2))
        self._btn(r_blg, "Logo App", self.use_app_logo_banner).pack(side="left", padx=(0, 3))
        self._btn(r_blg, "Upload Logo", self.pick_banner_logo).pack(side="left", fill="x", expand=True, padx=(0, 3))
        self._btn(r_blg, "✕", self.clear_banner_logo, bg="#2C1519", fg="#FCA5A5").pack(side="right")
        self.ban_logo_lbl = tk.Label(self.ban_brand_frm, text="Tanpa logo tambahan.", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w")
        self.ban_logo_lbl._rep_role = "muted"  # type: ignore
        self.ban_logo_lbl.pack(fill="x")

        self.ban_yoff_var = tk.IntVar(value=0)
        self._slider(self.ban_brand_frm, "Geser Teks Y", self.ban_yoff_var, -60, 60, self.on_banner_change, suffix="px", is_int=True, step=2)

        r_bps = tk.Frame(self.ban_brand_frm, bg=CARD)
        r_bps.pack(fill="x", pady=(4, 0))
        self.ban_preset_var = tk.StringVar(value="")
        self.ban_preset_cb = ttk.Combobox(r_bps, textvariable=self.ban_preset_var, values=[], state="readonly")
        self.ban_preset_cb.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.ban_preset_cb.bind("<<ComboboxSelected>>", lambda _e: self.apply_saved_banner_preset())
        self._btn(r_bps, "Simpan", self.save_banner_preset).pack(side="left", padx=(0, 3))
        self._btn(r_bps, "✕", self.delete_banner_preset, bg="#2C1519", fg="#FCA5A5").pack(side="right")

    def set_box_preset(self, pos: str):
        if pos == "top":
            self.box_x, self.box_y = 0.0, 0.19
        elif pos == "mid":
            self.box_x, self.box_y = 0.0, 0.50
        else:
            self.box_x, self.box_y, self.box_scale = 0.0, 0.864583, 1.0
        self._sync_pos_vars()
        self._redraw_canvas(fetch_frame=False)

    def _sync_pos_buttons(self):
        if not hasattr(self, "pos_btns"):
            return
        th = THEMES[self.theme_mode]
        active_key = ""
        if abs(self.box_x) < 0.015:
            if abs(self.box_y - 0.19) < 0.025:
                active_key = "top"
            elif abs(self.box_y - 0.50) < 0.025:
                active_key = "mid"
            elif abs(self.box_y - 0.864583) < 0.02:
                active_key = "bottom"
        for k, b in self.pos_btns.items():
            is_act = (k == active_key)
            b._rep_role = "yellow" if is_act else "ghost"  # type: ignore
            b.configure(
                bg=th["YELLOW"] if is_act else th["GHOST_BG"],
                fg="#090A0D" if is_act else th["TEXT"],
                activebackground=th["YELLOW"] if is_act else th["GHOST_ACT"],
                activeforeground="#090A0D" if is_act else th["TEXT"],
            )

    def _sync_pos_vars(self):
        self.box_y_var.set(round(self.box_y * 100.0, 1))
        self.box_x_var.set(int(round(self.box_x * 100.0)))
        self.box_scale_var.set(int(round(self.box_scale * 100.0)))
        self._sync_pos_buttons()

    def _on_pos_slider(self):
        self.box_y = max(0.14, min(0.87, float(self.box_y_var.get()) / 100.0))
        self.box_x = max(-0.25, min(0.25, float(self.box_x_var.get()) / 100.0))
        self.box_scale = max(0.65, min(1.05, float(self.box_scale_var.get()) / 100.0))
        self._sync_pos_buttons()
        self._redraw_canvas(fetch_frame=False)

    def _redraw_timeline(self):
        if not hasattr(self, "tl_canvas"):
            return
        th = THEMES[self.theme_mode]
        c = self.tl_canvas
        c.delete("all")
        self._tl_hits: list[tuple[float, float, float, float, str, int]] = []
        w = max(240, int(c.winfo_width() or 320))
        track_x0 = 30.0
        track_w = max(40.0, float(w - 34))

        # V1 Track (Klip Video)
        c.create_rectangle(2, 4, 26, 24, fill=th["FIELD"], outline=th["LINE"], width=1)
        c.create_text(14, 14, text="V1", fill=th["MUTED"], font=("Segoe UI", 7, "bold"))
        c.create_rectangle(track_x0, 4, track_x0 + track_w, 24, fill=th["FIELD"], outline=th["LINE"], width=1)
        if self.clips:
            tot_v = sum(max(0.1, float(cl.get("dur") or 0.1)) for cl in self.clips) or 1.0
            cur_x = track_x0 + 2
            avail_w = track_w - 4
            for i, cl in enumerate(self.clips):
                d = max(0.1, float(cl.get("dur") or 0.1))
                seg_w = max(6.0, (d / tot_v) * avail_w - (2.0 if len(self.clips) > 1 else 0.0))
                x2 = min(track_x0 + track_w - 2, cur_x + seg_w)
                is_act = (i == self.selected_clip_idx)
                fill = th["VTRACK_ACT"] if is_act else th["VTRACK"]
                c.create_rectangle(cur_x, 6, x2, 22, fill=fill, outline=th["YELLOW"] if is_act else "", width=1 if is_act else 0)
                if seg_w >= 26:
                    c.create_text((cur_x + x2) / 2, 14, text=f"K{i+1}", fill="#090A0D" if is_act else th["TEXT"], font=("Segoe UI", 7, "bold"))
                self._tl_hits.append((cur_x, 4, x2, 24, "clip", i))
                cur_x = x2 + 2.0
        else:
            c.create_text(track_x0 + track_w / 2, 14, text="Belum ada klip video", fill=th["MUTED"], font=("Segoe UI", 7))

        # T1 Track (Kartu Teks)
        c.create_rectangle(2, 30, 26, 50, fill=th["FIELD"], outline=th["LINE"], width=1)
        c.create_text(14, 40, text="T1", fill=th["MUTED"], font=("Segoe UI", 7, "bold"))
        c.create_rectangle(track_x0, 30, track_x0 + track_w, 50, fill=th["FIELD"], outline=th["LINE"], width=1)
        if self.cards:
            tot_t = sum(max(0.5, float(cd.get("dur") or 5.0)) for cd in self.cards) or 1.0
            cur_x = track_x0 + 2
            avail_w = track_w - 4
            for i, cd in enumerate(self.cards):
                d = max(0.5, float(cd.get("dur") or 5.0))
                seg_w = max(6.0, (d / tot_t) * avail_w - (2.0 if len(self.cards) > 1 else 0.0))
                x2 = min(track_x0 + track_w - 2, cur_x + seg_w)
                is_act = (i == self.selected_card_idx)
                fill = th["TTRACK_ACT"] if is_act else th["TTRACK"]
                c.create_rectangle(cur_x, 32, x2, 48, fill=fill, outline=th["TEXT"] if is_act else "", width=1 if is_act else 0)
                if seg_w >= 22:
                    lbl = "J" if i == 0 else f"{i+1}"
                    c.create_text((cur_x + x2) / 2, 40, text=lbl, fill="#090A0D" if is_act else th["TEXT"], font=("Segoe UI", 7, "bold"))
                self._tl_hits.append((cur_x, 30, x2, 50, "card", i))
                cur_x = x2 + 2.0
        else:
            c.create_text(track_x0 + track_w / 2, 40, text="Belum ada kartu teks", fill=th["MUTED"], font=("Segoe UI", 7))

    def _on_timeline_click(self, ev):
        for x1, y1, x2, y2, kind, idx in getattr(self, "_tl_hits", []):
            if x1 <= ev.x <= x2 and y1 <= ev.y <= y2:
                if kind == "clip" and 0 <= idx < len(self.clips):
                    self.clips_lb.selection_clear(0, "end")
                    self.clips_lb.selection_set(idx)
                    self.clips_lb.see(idx)
                    self._on_clip_select()
                elif kind == "card" and 0 <= idx < len(self.cards):
                    self.selected_card_idx = idx
                    self.cards_lb.selection_clear(0, "end")
                    self.cards_lb.selection_set(idx)
                    self.cards_lb.see(idx)
                    self._on_card_select()
                return

    def _append_log(self, line: str):
        self.log_txt.configure(state="normal")
        self.log_txt.insert("end", line + "\n")
        self.log_txt.see("end")
        self.log_txt.configure(state="disabled")

    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.log_queue.get_nowait()
                if kind == "log":
                    self._append_log(payload)
                elif kind == "done":
                    self.rendering = False
                    self.render_btn.configure(state="normal", text="Ekspor ke hasil/ (Tahan QC)")
                    self.render_clean_btn.configure(state="normal")
                    if hasattr(self, "top_export_btn"):
                        self.top_export_btn.configure(state="normal", text="Ekspor Video")
                    self.last_result = payload
                    self.refresh_bahan()
                    messagebox.showinfo("Render Selesai", f"Video selesai!\n{payload['final_mp4']}")
                elif kind == "error":
                    self.rendering = False
                    self.render_btn.configure(state="normal", text="Ekspor ke hasil/ (Tahan QC)")
                    self.render_clean_btn.configure(state="normal")
                    if hasattr(self, "top_export_btn"):
                        self.top_export_btn.configure(state="normal", text="Ekspor Video")
                    self._append_log(f"[ERROR] {payload}")
                    messagebox.showerror("Render Gagal", str(payload))
        except queue.Empty:
            pass
        self.root.after(120, self._poll_queue)

    def _probe_file(self, p: Path, src_ref: str) -> dict | None:
        ext = p.suffix.lower()
        size_mb = round(p.stat().st_size / (1024 * 1024), 2)
        if ext in VIDEO_EXTS:
            w, h, dur = probe_video_meta(p)
            return {"name": p.name, "path": str(p), "src": src_ref, "type": "video", "dur": round(dur, 2), "width": w, "height": h, "size_mb": size_mb}
        if ext in {".jpg", ".jpeg", ".png", ".webp"}:
            return {"name": p.name, "path": str(p), "src": src_ref, "type": "image", "dur": 5.0, "width": 0, "height": 0, "size_mb": size_mb}
        if ext in AUDIO_EXTS:
            info = ffprobe_info(p)
            dur = round(float(info.get("format", {}).get("duration", 0)), 2)
            return {"name": p.name, "path": str(p), "src": src_ref, "type": "audio", "dur": dur, "width": 0, "height": 0, "size_mb": size_mb}
        return None

    def pick_pc_files(self):
        paths = filedialog.askopenfilenames(
            title="Pilih Video / Foto / Audio Mentah",
            filetypes=[
                ("Media & Audio", "*.mp4 *.mov *.mkv *.avi *.webm *.jpg *.jpeg *.png *.webp *.mp3 *.wav *.m4a *.aac *.ogg *.oga *.opus *.flac *.wma *.mka *.amr *.3gp *.aiff"),
                ("All Files", "*.*"),
            ],
        )
        if not paths:
            return
        added = 0
        for raw_p in paths:
            p = Path(raw_p)
            if any(it["path"] == str(p) for it in self.external_items):
                continue
            item = self._probe_file(p, str(p))
            if item:
                self.external_items.append(item)
                added += 1
        if added:
            self.refresh_bahan()

    def _clone_vfx(self, src: dict | None) -> dict:
        s = src or self.default_video_edit
        return {
            "fit_mode": "fit" if str(s.get("fit_mode", "fill")).lower() == "fit" else "fill",
            "video_zoom": max(0.5, min(2.5, float(s.get("video_zoom", 1.0) or 1.0))),
            "pan_x": max(-0.5, min(0.5, float(s.get("pan_x", 0.0) or 0.0))),
            "pan_y": max(-0.5, min(0.5, float(s.get("pan_y", 0.0) or 0.0))),
            "bg_blur": max(0.0, min(100.0, float(s.get("bg_blur", 65.0) if s.get("bg_blur") is not None else 65.0))),
        }

    def _active_vfx_target(self) -> dict:
        if 0 <= self.selected_clip_idx < len(self.clips):
            return self.clips[self.selected_clip_idx]
        if self.active_media is not None:
            return self.active_media
        return self.default_video_edit

    def _sync_vid_edit_vars(self):
        th = THEMES[self.theme_mode]
        cfg = self._clone_vfx(self._active_vfx_target())
        self.vid_fit_var.set(cfg["fit_mode"])
        if hasattr(self, "btn_fit_fill"):
            self.btn_fit_fill._rep_role = "yellow" if cfg["fit_mode"] == "fill" else "ghost"  # type: ignore
            self.btn_fit_contain._rep_role = "yellow" if cfg["fit_mode"] == "fit" else "ghost"  # type: ignore
            self.btn_fit_fill.configure(
                bg=th["YELLOW"] if cfg["fit_mode"] == "fill" else th["GHOST_BG"],
                fg="#0B0D11" if cfg["fit_mode"] == "fill" else th["TEXT"],
            )
            self.btn_fit_contain.configure(
                bg=th["YELLOW"] if cfg["fit_mode"] == "fit" else th["GHOST_BG"],
                fg="#0B0D11" if cfg["fit_mode"] == "fit" else th["TEXT"],
            )
        self.vid_zoom_var.set(int(round(cfg["video_zoom"] * 100)))
        self.vid_panx_var.set(int(round(cfg["pan_x"] * 100)))
        self.vid_pany_var.set(int(round(cfg["pan_y"] * 100)))
        self.vid_blur_var.set(int(round(cfg["bg_blur"])))

    def _commit_vid_edit(self, next_vfx: dict):
        if 0 <= self.selected_clip_idx < len(self.clips):
            self.clips[self.selected_clip_idx].update(next_vfx)
        elif self.active_media is not None:
            self.active_media.update(next_vfx)
            for c in self.clips:
                if c.get("src") == self.active_media.get("src"):
                    c.update(next_vfx)
        else:
            self.default_video_edit.update(next_vfx)
        self._sync_vid_edit_vars()
        self.refresh_clips_list()
        self._redraw_canvas(fetch_frame=False)

    def set_video_fit_mode(self, mode: str):
        cur = self._clone_vfx(self._active_vfx_target())
        cur["fit_mode"] = "fit" if mode == "fit" else "fill"
        if cur["fit_mode"] == "fit" and cur["bg_blur"] <= 0:
            cur["bg_blur"] = 65.0
        self._commit_vid_edit(cur)

    def _on_vid_edit_slider(self):
        cur = self._clone_vfx(self._active_vfx_target())
        cur.update({
            "video_zoom": float(self.vid_zoom_var.get()) / 100.0,
            "pan_x": float(self.vid_panx_var.get()) / 100.0,
            "pan_y": float(self.vid_pany_var.get()) / 100.0,
            "bg_blur": float(self.vid_blur_var.get()),
        })
        self._commit_vid_edit(cur)

    def reset_video_edit(self):
        self._commit_vid_edit({"fit_mode": "fill", "video_zoom": 1.0, "pan_x": 0.0, "pan_y": 0.0, "bg_blur": 65.0})

    def apply_video_edit_all(self):
        vfx = self._clone_vfx(self._active_vfx_target())
        self.default_video_edit.update(vfx)
        for it in self.bahan_items:
            it.update(vfx)
        for c in self.clips:
            c.update(vfx)
        self._sync_vid_edit_vars()
        self.refresh_clips_list()
        self._redraw_canvas(fetch_frame=False)

    def refresh_bahan(self):
        bahan_dir = REPO_ROOT / "bahan"
        bahan_dir.mkdir(exist_ok=True)
        prev_vfx = {it["path"]: self._clone_vfx(it) for it in self.bahan_items}
        items = []
        for it in self.external_items:
            merged = dict(it)
            merged.update(prev_vfx.get(it["path"], self._clone_vfx(None)))
            items.append(merged)
        for p in sorted(bahan_dir.iterdir()):
            if not p.is_file() or p.name.startswith("."):
                continue
            item = self._probe_file(p, f"bahan/{p.name}")
            if item:
                item.update(prev_vfx.get(item["path"], self._clone_vfx(None)))
                items.append(item)
        self.bahan_items = items
        self.bahan_lb.delete(0, "end")
        for it in items:
            self.bahan_lb.insert("end", f"[{it['type'][:3].upper()}] {it['name']} ({it['dur']}s, {it['size_mb']}MB)")
        if items and (not self.active_media or not any(x["path"] == self.active_media["path"] for x in items)):
            for idx, it in enumerate(items):
                if it["type"] != "audio":
                    self.bahan_lb.selection_set(idx)
                    self._select_media(it)
                    break

    def remove_selected_bahan(self):
        sel = self.bahan_lb.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < 0 or idx >= len(self.bahan_items):
            return
        target = self.bahan_items[idx]
        self.external_items = [x for x in self.external_items if x["path"] != target["path"]]
        if str(target.get("src", "")).startswith("bahan/"):
            try:
                Path(target["path"]).unlink(missing_ok=True)
            except Exception:
                pass
        self.clips = [c for c in self.clips if c.get("src") != target.get("src")]
        if self.selected_clip_idx >= len(self.clips):
            self.selected_clip_idx = -1
        if self.active_media and self.active_media.get("path") == target.get("path"):
            self.active_media = None
            self.raw_preview_pil = None
            self.preview_photo = None
        self.refresh_bahan()
        self.refresh_clips_list()
        if not self.active_media:
            self._redraw_canvas(fetch_frame=False)

    def remove_selected_clip(self):
        sel = self.clips_lb.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < 0 or idx >= len(self.clips):
            return
        self.clips.pop(idx)
        self.clips_auto = False
        self.selected_clip_idx = -1
        self.refresh_clips_list()
        self._sync_vid_edit_vars()
        self._redraw_canvas(fetch_frame=False)

    def _on_clip_select(self, _evt=None):
        sel = self.clips_lb.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < 0 or idx >= len(self.clips):
            return
        self.selected_clip_idx = idx
        c = self.clips[idx]
        m = next((x for x in self.bahan_items if x.get("src") == c.get("src")), None)
        if m is not None and m.get("type") != "audio":
            self.active_media = m
            self.media_lbl.configure(text=f"Klip #{idx+1}: {m['name'][:26]} ({c['t0']}→{c['t1']}s)")
            self.scrub_scale.configure(to=max(0.5, m["dur"] - 0.1))
            self.scrub_var.set(round(min(max(0.0, m["dur"] - 0.1), float(c.get("t0", 0.0)) + 0.2), 1))
            self._sync_vid_edit_vars()
            self._redraw_canvas(fetch_frame=True)
        else:
            self._sync_vid_edit_vars()
            self._redraw_canvas(fetch_frame=False)
        self._redraw_timeline()

    def _on_bahan_select(self, _evt=None):
        sel = self.bahan_lb.curselection()
        if not sel:
            return
        it = self.bahan_items[sel[0]]
        if it["type"] != "audio":
            self._select_media(it)

    def _on_bahan_double_click(self, _evt=None):
        sel = self.bahan_lb.curselection()
        if not sel:
            return
        it = self.bahan_items[sel[0]]
        if it["type"] == "audio":
            self._set_custom_bgm_path(it["path"], it["name"], it["dur"])

    def _select_media(self, it: dict):
        self.active_media = it
        self.selected_clip_idx = -1
        self.media_lbl.configure(text=f"Preview: {it['name'][:28]} ({it['dur']}s)")
        self.scrub_scale.configure(to=max(0.5, it["dur"] - 0.1))
        self.scrub_var.set(round(min(1.0, it["dur"] * 0.2), 1))
        self._sync_vid_edit_vars()
        self._redraw_canvas(fetch_frame=True)

    def _on_scrub(self):
        self._redraw_canvas(fetch_frame=True)

    def _banner_presets_path(self) -> Path:
        return REPO_ROOT / ".studio" / "banner_presets.json"

    def _load_banner_presets(self) -> dict:
        try:
            p = self._banner_presets_path()
            if p.exists():
                d = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    return d
        except Exception:
            pass
        return {}

    def _save_banner_presets(self, data: dict):
        try:
            p = self._banner_presets_path()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _sync_banner_ui(self):
        if not hasattr(self, "ban_mode_btns"):
            return
        self._ban_syncing = True
        try:
            th = THEMES[self.theme_mode]
            mode = self.banner_cfg.get("mode", "official")
            for k, btn in self.ban_mode_btns.items():
                act = k == mode
                btn._rep_role = "yellow" if act else "ghost"  # type: ignore
                btn.configure(
                    bg=th["YELLOW"] if act else th["GHOST_BG"],
                    fg="#0B0D11" if act else th["TEXT"],
                    activebackground=th["YELLOW"] if act else th["GHOST_ACT"],
                    activeforeground="#0B0D11" if act else th["TEXT"],
                )
            self.ban_official_hint.pack_forget()
            self.ban_builder_frm.pack_forget()
            self.ban_png_frm.pack_forget()
            self.ban_brand_frm.pack_forget()
            if mode == "builder":
                self.ban_builder_frm.pack(fill="x")
                self.ban_brand_frm.pack(fill="x")
            elif mode == "custom_png":
                self.ban_png_frm.pack(fill="x")
                self.ban_brand_frm.pack(fill="x")
            else:
                self.ban_official_hint.pack(fill="x", pady=(6, 2))

            shp_code = self.banner_cfg.get("shape", "classic")
            for lbl_s, code_s in self._ban_shape_map:
                if code_s == shp_code:
                    self.ban_shape_var.set(lbl_s)
                    break
            for key, btn in self.ban_color_btns.items():
                c_val = str(self.banner_cfg.get(key) or "#FED815")
                btn.configure(bg=c_val, activebackground=c_val)
            self.ban_rad_var.set(int(self.banner_cfg.get("corner_radius", 24)))
            self.ban_op_var.set(int(round(float(self.banner_cfg.get("opacity", 1.0)) * 100)))
            self.ban_show_src_var.set(bool(self.banner_cfg.get("show_source_tab", True)))
            self.ban_show_brand_var.set(bool(self.banner_cfg.get("show_brand", True)))
            self.ban_brand_var.set(str(self.banner_cfg.get("brand_text", "@repostium.id")))
            self.ban_yoff_var.set(int(self.banner_cfg.get("text_y_offset", 0)))

            tpl_p = str(self.banner_cfg.get("custom_template") or "")
            self.ban_tpl_lbl.configure(text=f"Template: {Path(tpl_p).name[:34]}" if tpl_p else "Disarankan PNG transparan 1080×1920 atau 1080×520.")
            lg_p = str(self.banner_cfg.get("brand_logo") or "")
            if lg_p == "assets/logo.png":
                self.ban_logo_lbl.configure(text="Logo aktif: logo.png (Repostium)")
            elif lg_p:
                self.ban_logo_lbl.configure(text=f"Logo: {Path(lg_p).name[:34]}")
            else:
                self.ban_logo_lbl.configure(text="Tanpa logo tambahan.")

            presets = list(self._load_banner_presets().keys())
            self.ban_preset_cb.configure(values=presets)
        finally:
            self._ban_syncing = False

    def set_banner_mode(self, mode: str):
        self.banner_cfg["mode"] = mode if mode in ("official", "builder", "custom_png") else "official"
        self._sync_banner_ui()
        self._redraw_canvas(fetch_frame=False)

    def apply_banner_preset_theme(self, key: str):
        presets = {
            "repostium": {"bg_color": "#FED815", "text_color": "#0B0D11", "accent_color": "#11141B", "tab_bg_color": "#0E1117", "tab_text_color": "#FFFFFF"},
            "breaking":  {"bg_color": "#DC2626", "text_color": "#FFFFFF", "accent_color": "#FACC15", "tab_bg_color": "#111318", "tab_text_color": "#FFFFFF"},
            "blue":      {"bg_color": "#1D4ED8", "text_color": "#FFFFFF", "accent_color": "#38BDF8", "tab_bg_color": "#0F172A", "tab_text_color": "#FFFFFF"},
            "dark":      {"bg_color": "#141821", "text_color": "#F8FAFC", "accent_color": "#FACC15", "tab_bg_color": "#FACC15", "tab_text_color": "#0B0D11"},
            "white":     {"bg_color": "#F8FAFC", "text_color": "#0F172A", "accent_color": "#E11D48", "tab_bg_color": "#0F172A", "tab_text_color": "#FFFFFF"},
            "green":     {"bg_color": "#047857", "text_color": "#FFFFFF", "accent_color": "#A7F3D0", "tab_bg_color": "#064E3B", "tab_text_color": "#FFFFFF"},
        }
        p = presets.get(key)
        if not p:
            return
        self.banner_cfg.update(p)
        if self.banner_cfg.get("mode") == "official":
            self.banner_cfg["mode"] = "builder"
        self._sync_banner_ui()
        self._redraw_canvas(fetch_frame=False)

    def pick_banner_color(self, key: str):
        cur = str(self.banner_cfg.get(key) or "#FED815")
        _rgb, hx = colorchooser.askcolor(color=cur, title=f"Pilih Warna ({key})")
        if not hx:
            return
        self.banner_cfg[key] = hx.upper()
        self._sync_banner_ui()
        self._redraw_canvas(fetch_frame=False)

    def on_banner_change(self):
        if getattr(self, "_ban_syncing", False) or not hasattr(self, "ban_shape_var"):
            return
        shp_lbl = self.ban_shape_var.get()
        shp_code = dict(self._ban_shape_map).get(shp_lbl, "classic")
        self.banner_cfg["shape"] = shp_code
        self.banner_cfg["corner_radius"] = int(self.ban_rad_var.get())
        self.banner_cfg["opacity"] = round(float(self.ban_op_var.get()) / 100.0, 2)
        self.banner_cfg["show_source_tab"] = bool(self.ban_show_src_var.get())
        self.banner_cfg["show_brand"] = bool(self.ban_show_brand_var.get())
        self.banner_cfg["brand_text"] = self.ban_brand_var.get()
        self.banner_cfg["text_y_offset"] = int(self.ban_yoff_var.get())
        self._redraw_canvas(fetch_frame=False)

    def pick_banner_template(self):
        p = filedialog.askopenfilename(title="Pilih Template Banner PNG / Gambar", filetypes=[("Gambar PNG/JPG/WEBP", "*.png *.jpg *.jpeg *.webp"), ("Semua File", "*.*")])
        if not p:
            return
        self.banner_cfg["custom_template"] = p
        self.banner_cfg["mode"] = "custom_png"
        self._sync_banner_ui()
        self._redraw_canvas(fetch_frame=False)

    def clear_banner_template(self):
        self.banner_cfg["custom_template"] = ""
        self._sync_banner_ui()
        self._redraw_canvas(fetch_frame=False)

    def use_app_logo_banner(self):
        self.banner_cfg["brand_logo"] = "assets/logo.png"
        self.banner_cfg["show_brand"] = True
        self._sync_banner_ui()
        self._redraw_canvas(fetch_frame=False)

    def pick_banner_logo(self):
        p = filedialog.askopenfilename(title="Pilih Logo Branding (PNG/JPG)", filetypes=[("Gambar PNG/JPG/WEBP", "*.png *.jpg *.jpeg *.webp"), ("Semua File", "*.*")])
        if not p:
            return
        self.banner_cfg["brand_logo"] = p
        self.banner_cfg["show_brand"] = True
        self._sync_banner_ui()
        self._redraw_canvas(fetch_frame=False)

    def clear_banner_logo(self):
        self.banner_cfg["brand_logo"] = ""
        self._sync_banner_ui()
        self._redraw_canvas(fetch_frame=False)

    def save_banner_preset(self):
        from tkinter import simpledialog
        default_nm = (self.banner_cfg.get("brand_text") or "Brand Saya").strip("@ ") or "Brand Saya"
        nm = simpledialog.askstring("Simpan Preset Brand", "Nama preset branding:", initialvalue=default_nm, parent=self.root)
        if not nm or not nm.strip():
            return
        k = nm.strip()
        data = self._load_banner_presets()
        data[k] = dict(self.banner_cfg)
        self._save_banner_presets(data)
        self.ban_preset_var.set(k)
        self._sync_banner_ui()

    def apply_saved_banner_preset(self):
        k = self.ban_preset_var.get().strip()
        if not k:
            return
        data = self._load_banner_presets()
        if k in data and isinstance(data[k], dict):
            self.banner_cfg.update(data[k])
            self._sync_banner_ui()
            self._redraw_canvas(fetch_frame=False)

    def delete_banner_preset(self):
        k = self.ban_preset_var.get().strip()
        if not k:
            return
        data = self._load_banner_presets()
        if k in data:
            del data[k]
            self._save_banner_presets(data)
            self.ban_preset_var.set("")
            self._sync_banner_ui()

    def _render_template_preview_pil(self, cur_txt: str, src_txt: str, out_w: int, out_h: int, full_screen: bool = False):
        try:
            from PIL import ImageDraw
            import render_judul as rj
            bcfg = dict(self.banner_cfg)
            cache_key = (cur_txt, src_txt, out_w, out_h, full_screen, json.dumps(bcfg, sort_keys=True))
            if getattr(self, "_tpl_cache_key", None) == cache_key and getattr(self, "_tpl_cache_img", None) is not None:
                return self._tpl_cache_img

            mode = bcfg.get("mode", "official")
            full_tpl, _ = rj.build_banner_canvas(
                label=(src_txt or "sc/").strip(),
                banner_cfg=bcfg,
                base_dir=REPO_ROOT,
            )
            if full_screen:
                img = full_tpl
                y_shift = 0.0
            else:
                img = full_tpl.crop((0, 1400, rj.OUT_W, rj.OUT_H))
                y_shift = -1400.0
            draw = ImageDraw.Draw(img)
            txt_fill = (11, 13, 17, 255) if mode == "official" else rj._parse_hex_rgba(bcfg.get("text_color"), 1.0, "#0B0D11")

            title_up = (cur_txt or "").strip().upper()
            if title_up:
                off_y = float(bcfg.get("text_y_offset") or 0) if mode != "official" else 0.0
                shape = bcfg.get("shape", "classic")
                tx1, tx2, ty1, ty2 = rj.get_text_bounds(mode, shape, off_y)
                inner_w = tx2 - tx1
                inner_h = max(80, ty2 - ty1)
                center_x = (tx1 + tx2) / 2.0
                chosen_size, chosen_lines = 16, []
                last_lines = [title_up]
                for size in range(60, 15, -2):
                    fnt = rj._load_font(rj.FONT_TITLE_PATH, size)
                    lines = rj._wrap_text(draw, title_up, fnt, inner_w)
                    last_lines = lines
                    max_ln = rj.MAX_LINES if size >= 24 else 7
                    if len(lines) <= max_ln and len(lines) * (size * 1.22) <= inner_h:
                        chosen_size, chosen_lines = size, lines
                        break
                if not chosen_lines:
                    chosen_size, chosen_lines = 16, last_lines
                fnt = rj._load_font(rj.FONT_TITLE_PATH, chosen_size)
                lh = chosen_size * 1.22
                total_h = len(chosen_lines) * lh
                y_cursor = (ty1 + y_shift) + max(0.0, (inner_h - total_h) / 2.0)
                ab = draw.textbbox((0, 0), "H", font=fnt)
                y_offset = (lh - (ab[3] - ab[1])) / 2.0 - ab[1]
                for line in chosen_lines:
                    if y_cursor + lh > (ty2 + y_shift) + 12:
                        break
                    lw = draw.textlength(line, font=fnt)
                    draw.text((center_x - lw / 2.0, y_cursor + y_offset), line, font=fnt, fill=txt_fill)
                    y_cursor += lh

            resized = img.resize((out_w, out_h), Image.Resampling.BILINEAR)
            self._tpl_cache_key = cache_key
            self._tpl_cache_img = resized
            return resized
        except Exception:
            return None

    def _is_full_frame_banner(self) -> bool:
        mode = str(self.banner_cfg.get("mode", "official")).strip().lower()
        if mode == "official":
            return True
        if mode == "custom_png":
            try:
                import render_judul as rj
                p = rj._resolve_asset_path(str(self.banner_cfg.get("custom_template", "")), base_dir=REPO_ROOT)
                if p and p.exists():
                    with Image.open(p) as im:
                        return abs((im.height / max(1, im.width)) - (1920.0 / 1080.0)) < 0.22
            except Exception:
                pass
        return False

    def _redraw_canvas(self, fetch_frame: bool = False):
        self.canvas.delete("all")
        if fetch_frame and self.active_media:
            self.raw_preview_pil = extract_single_frame_pil(Path(self.active_media["path"]), float(self.scrub_var.get()))
        if self.raw_preview_pil is not None:
            cfg = self._clone_vfx(self._active_vfx_target())
            arr = np.asarray(self.raw_preview_pil.convert("RGB"), dtype=np.uint8)
            comp = transform_canvas_rgb(
                arr,
                CANVAS_W,
                CANVAS_H,
                fit_mode=cfg["fit_mode"],
                zoom=cfg["video_zoom"],
                pan_x=cfg["pan_x"],
                pan_y=cfg["pan_y"],
                bg_blur=cfg["bg_blur"],
            )
            self.preview_photo = ImageTk.PhotoImage(Image.fromarray(comp))
            self.canvas.create_image(0, 0, anchor="nw", image=self.preview_photo)
        else:
            self.preview_photo = None
            self.canvas.create_text(CANVAS_W // 2, CANVAS_H // 2, text="Preview Video 9:16\n(Pilih media di kiri)", fill="#52607A", font=("Segoe UI", 9), justify="center")

        full_screen = self._is_full_frame_banner()
        cur_txt = (self.cards[self.selected_card_idx]["text"] if self.cards else "").upper()
        src_txt = self.source_var.get().strip() or "sc/"
        if full_screen:
            tpl_card = self._render_template_preview_pil(
                cur_txt=cur_txt,
                src_txt=src_txt,
                out_w=CANVAS_W,
                out_h=CANVAS_H,
                full_screen=True,
            )
            if tpl_card is not None:
                self.card_preview_photo = ImageTk.PhotoImage(tpl_card)
                self.canvas.create_image(0, 0, anchor="nw", image=self.card_preview_photo)
                return

        sc = self.box_scale
        bw = max(40, int(round(CANVAS_W * sc)))
        bh = max(20, int(round(CANVAS_H * (520.0 / 1920.0) * sc)))
        cx = (0.5 + self.box_x) * CANVAS_W
        cy = self.box_y * CANVAS_H

        tpl_card = self._render_template_preview_pil(
            cur_txt=cur_txt,
            src_txt=src_txt,
            out_w=bw,
            out_h=bh,
            full_screen=False,
        )
        if tpl_card is not None:
            self.card_preview_photo = ImageTk.PhotoImage(tpl_card)
            self.canvas.create_image(cx, cy, anchor="center", image=self.card_preview_photo)
        else:
            x1, y1 = cx - bw / 2.0, cy - bh / 2.0
            x2, y2 = cx + bw / 2.0, cy + bh / 2.0
            self.canvas.create_rectangle(x1, y1, x2, y2, fill="#EAC91B", outline="#0B0D11", width=1)

    def update_card_preview_text(self):
        self._redraw_canvas(fetch_frame=False)

    def _on_canvas_down(self, ev):
        self.drag_origin = (ev.x, ev.y, self.box_x, self.box_y)

    def _on_canvas_drag(self, ev):
        if not self.drag_origin:
            return
        sx, sy, ox, oy = self.drag_origin
        self.box_x = max(-0.25, min(0.25, ox + (ev.x - sx) / CANVAS_W))
        self.box_y = max(0.14, min(0.87, oy + (ev.y - sy) / CANVAS_H))
        self._sync_pos_vars()
        self._redraw_canvas(fetch_frame=False)

    def _on_canvas_up(self, _ev):
        self.drag_origin = None

    def is_orig_dur_mode(self) -> bool:
        return dict(TARGET_OPTIONS).get(self.target_var.get(), "59.5") == "orig"

    def is_cards_dur_mode(self) -> bool:
        return dict(TARGET_OPTIONS).get(self.target_var.get(), "59.5") == "cards"

    def allows_over_60(self) -> bool:
        mode = dict(TARGET_OPTIONS).get(self.target_var.get(), "59.5")
        if mode in ("orig", "cards"):
            return True
        try:
            return float(mode) > 59.8 or not self.clips_auto
        except Exception:
            return False

    def get_target_dur(self) -> float:
        label = self.target_var.get()
        mode = dict(TARGET_OPTIONS).get(label, "59.5")
        if mode == "orig":
            if self.clips:
                return max(0.0, sum(float(c.get("dur") or 0.0) for c in self.clips) - 0.3 * max(0, len(self.clips) - 1))
            visuals = [x for x in self.bahan_items if x["type"] != "audio"]
            return sum((5.0 if v["type"] == "image" else float(v.get("dur") or 5.0)) for v in visuals)
        if mode == "cards":
            s = sum(max(0.5, float(c.get("dur") or 5.0)) for c in self.cards)
            return max(3.0, s or 15.0)
        return max(5.0, min(1800.0, float(mode)))

    def _on_target_change(self):
        if self.is_orig_dur_mode():
            if any(x["type"] != "audio" for x in self.bahan_items):
                self.auto_fill_clips("continuous")
            else:
                self.refresh_clips_list()
        elif self.clips_auto or self.is_cards_dur_mode():
            if any(x["type"] != "audio" for x in self.bahan_items):
                self.auto_fill_clips(self.last_auto_mode)
            else:
                self.refresh_clips_list()
        else:
            self.refresh_clips_list()

    def auto_fill_clips(self, mode: str = "highlights"):
        visuals = [x for x in self.bahan_items if x["type"] != "audio"]
        if not visuals:
            messagebox.showwarning("Bahan Kosong", "Tambahkan video/foto lewat tombol '+ Pilih Video/Foto PC' atau taruh di folder bahan/.")
            return
        orig_mode = self.is_orig_dur_mode()
        target = self.get_target_dur()
        self.clips_auto = True
        self.last_auto_mode = "continuous" if orig_mode else mode
        self.clips = []
        self.selected_clip_idx = -1

        def _append_looped(items: list[dict], target_sec: float):
            if all(v["type"] == "image" for v in items):
                each = round(max(1.0, (target_sec + 0.3 * max(0, len(items) - 1)) / len(items)), 2)
                for idx_i, v in enumerate(items):
                    self.clips.append({"name": f"{idx_i+1:02d}_{Path(v['name']).stem[:16]}", "src": v["src"], "t0": 0.0, "t1": each, "dur": each, "zoom": [1.0, 1.03], "censors": [], **self._clone_vfx(v)})
                return
            rem = target_sec
            seg_i = 0
            while rem > 0.35 and seg_i < 24:
                for v in items:
                    if rem <= 0.35 or seg_i >= 24:
                        break
                    base_d = 5.0 if v["type"] == "image" else max(0.5, float(v.get("dur") or 5.0) - 0.05)
                    need = rem + (0.3 if seg_i > 0 else 0.0)
                    span = round(min(base_d, max(0.5, need)), 2)
                    if span < 0.45:
                        break
                    seg_i += 1
                    self.clips.append({"name": f"{seg_i:02d}_{Path(v['name']).stem[:16]}", "src": v["src"], "t0": 0.0, "t1": span, "dur": span, "zoom": [1.0, 1.03], "censors": [], **self._clone_vfx(v)})
                    rem -= (span - (0.3 if seg_i > 1 else 0.0))

        if orig_mode:
            for idx, v in enumerate(visuals):
                if len(visuals) == 1 and v["type"] == "image":
                    span = max(5.0, sum(float(c.get("dur") or 5.0) for c in self.cards) or 15.0)
                else:
                    span = 5.0 if v["type"] == "image" else max(0.5, round(float(v.get("dur") or 5.0), 2))
                self.clips.append({"name": f"{idx+1:02d}_{Path(v['name']).stem[:16]}", "src": v["src"], "t0": 0.0, "t1": span, "dur": span, "zoom": [1.0, 1.03], "censors": [], **self._clone_vfx(v)})
        elif len(visuals) == 1:
            v = visuals[0]
            vfx = self._clone_vfx(v)
            v_dur = float(v.get("dur") or 5.0)
            if v["type"] == "image":
                span = round(max(1.0, target), 2)
                self.clips.append({"name": f"01_{Path(v['name']).stem[:16]}", "src": v["src"], "t0": 0.0, "t1": span, "dur": span, "zoom": [1.0, 1.03], "censors": [], **vfx})
            elif mode == "highlights" and v_dur > target + 3.0:
                n_seg = min(12, max(6, int(round(target / 10.0))))
                seg_dur = round((target + 0.3 * (n_seg - 1)) / n_seg, 2)
                max_st = max(0.0, v_dur - seg_dur)
                for i in range(n_seg):
                    t0 = round((max_st * i) / max(1, n_seg - 1), 2)
                    t1 = round(min(v_dur, t0 + seg_dur), 2)
                    self.clips.append({"name": f"{i+1:02d}_hl_{int(round(t0))}s", "src": v["src"], "t0": t0, "t1": t1, "dur": round(t1 - t0, 2), "zoom": [1.0, 1.03], "censors": [], **vfx})
            elif v_dur < target - 0.5:
                _append_looped([v], target)
            else:
                span = round(min(v_dur, target), 2)
                self.clips.append({"name": f"01_{Path(v['name']).stem[:16]}", "src": v["src"], "t0": 0.0, "t1": span, "dur": span, "zoom": [1.0, 1.03], "censors": [], **vfx})
        else:
            tot_avail = sum((5.0 if v["type"] == "image" else float(v.get("dur") or 5.0)) for v in visuals)
            need_sum = target + 0.3 * max(0, len(visuals) - 1)
            if tot_avail < need_sum - 0.5:
                _append_looped(visuals, target)
            else:
                for idx, v in enumerate(visuals):
                    vd = 5.0 if v["type"] == "image" else float(v.get("dur") or 5.0)
                    share = min(vd, max(2.0, need_sum * (vd / max(0.5, tot_avail))))
                    span = round(share, 2)
                    self.clips.append({"name": f"{idx+1:02d}_{Path(v['name']).stem[:16]}", "src": v["src"], "t0": 0.0, "t1": span, "dur": span, "zoom": [1.0, 1.03], "censors": [], **self._clone_vfx(v)})
        self.refresh_clips_list()
        self._sync_vid_edit_vars()
        self._redraw_canvas(fetch_frame=False)

    def clear_clips(self):
        self.clips = []
        self.clips_auto = False
        self.selected_clip_idx = -1
        self.refresh_clips_list()
        self._sync_vid_edit_vars()
        self._redraw_canvas(fetch_frame=False)

    def refresh_clips_list(self):
        th = THEMES[self.theme_mode]
        self.clips_lb.delete(0, "end")
        total = max(0.0, sum(c["dur"] for c in self.clips) - 0.3 * max(0, len(self.clips) - 1))
        orig_mode = self.is_orig_dur_mode()
        cards_mode = self.is_cards_dur_mode()
        allow_over = self.allows_over_60()
        target = self.get_target_dur()
        ok_color = th["RED"] if (not allow_over and total > 59.8) else th["GREEN"]
        if orig_mode:
            pill_txt = f"{len(self.clips)} klip • {total:.1f}s (Asli)"
        elif cards_mode:
            pill_txt = f"{len(self.clips)} klip • {total:.1f}s / {target:.0f}s (Teks)"
        else:
            pill_txt = f"{len(self.clips)} klip • {total:.1f}s / {target:.0f}s"
        self.clip_pill.configure(text=pill_txt, fg=ok_color, bg=th["PILL_BG"])
        for i, c in enumerate(self.clips, 1):
            nm = Path(c["src"]).name[:20]
            mode_tag = "Fit+Blur" if c.get("fit_mode") == "fit" else "Fill"
            zm_tag = f"{int(round(float(c.get('video_zoom', 1.0)) * 100))}%"
            self.clips_lb.insert("end", f"#{i} {nm} | {c['t0']}→{c['t1']}s ({mode_tag} {zm_tag})")
        if 0 <= self.selected_clip_idx < len(self.clips):
            self.clips_lb.selection_set(self.selected_clip_idx)
        self._redraw_timeline()

    def paste_raw_script(self):
        try:
            txt = self.root.clipboard_get()
        except Exception:
            txt = ""
        if not str(txt).strip():
            return messagebox.showinfo("Info", "Clipboard kosong atau belum ada teks yang disalin.")
        self.raw_script_txt.delete("1.0", "end")
        self.raw_script_txt.insert("1.0", txt)

    def clear_raw_script(self):
        self.raw_script_txt.delete("1.0", "end")
        self.raw_script_txt.focus_set()

    def parse_raw_script(self):
        raw = self.raw_script_txt.get("1.0", "end").strip()
        if not raw:
            return messagebox.showinfo("Info", "Tempel teks format 00–05 DETIK terlebih dahulu.")
        parsed = parse_timestamped_script(raw)
        if not parsed.get("cards"):
            return messagebox.showwarning("Gagal", "Tidak ada blok kartu teks yang terdeteksi.")
        self.cards = [{"text": c["text"], "dur": c["dur"]} for c in parsed["cards"]]
        self.slug_var.set(parsed["slug"])
        if not self.yt_var.get().strip():
            self.yt_var.set((parsed["title"] or "")[:70])
        self.selected_card_idx = 0
        if self.clips_auto:
            self.auto_fill_clips(self.last_auto_mode)
        self.refresh_cards_list()
        self.check_meta_live()

    def detect_source_only(self):
        raw = (self.raw_script_txt.get("1.0", "end") + "\n" + "\n".join(c["text"] for c in self.cards)).strip()
        if not raw:
            return messagebox.showinfo("Info", "Isi naskah atau kartu dulu untuk mendeteksi @akun sumber.")
        src = detect_source_from_text(raw).lower()
        self.source_var.set(src)

    def refresh_cards_list(self):
        self.cards_lb.delete(0, "end")
        for i, c in enumerate(self.cards, 1):
            tag = "JUDUL" if i == 1 else f"#{i}"
            self.cards_lb.insert("end", f"[{tag} {c['dur']:.1f}s] {c['text'][:42]}")
        if self.cards:
            idx = min(self.selected_card_idx, len(self.cards) - 1)
            self.selected_card_idx = idx
            self.cards_lb.selection_set(idx)
            self.card_edit_txt.delete("1.0", "end")
            self.card_edit_txt.insert("1.0", self.cards[idx]["text"])
            self.card_dur_var.set(str(self.cards[idx]["dur"]))
        self.update_card_preview_text()
        self._redraw_timeline()

    def _on_card_select(self, _evt=None):
        sel = self.cards_lb.curselection()
        if not sel:
            return
        self.selected_card_idx = sel[0]
        c = self.cards[self.selected_card_idx]
        self.card_edit_txt.delete("1.0", "end")
        self.card_edit_txt.insert("1.0", c["text"])
        self.card_dur_var.set(str(c["dur"]))
        self.update_card_preview_text()
        self._redraw_timeline()

    def _on_card_edit(self, _evt=None):
        if not self.cards:
            return
        txt = self.card_edit_txt.get("1.0", "end").strip()
        self.cards[self.selected_card_idx]["text"] = txt
        if self.selected_card_idx == 0 and txt:
            self.slug_var.set(_slugify(txt))
        self.cards_lb.delete(self.selected_card_idx)
        tag = "JUDUL" if self.selected_card_idx == 0 else f"#{self.selected_card_idx + 1}"
        self.cards_lb.insert(self.selected_card_idx, f"[{tag} {self.cards[self.selected_card_idx]['dur']:.1f}s] {txt[:42]}")
        self.cards_lb.selection_set(self.selected_card_idx)
        self.check_meta_live()
        self.update_card_preview_text()

    def _on_card_dur_edit(self, _evt=None):
        if not self.cards:
            return
        try:
            d = float(self.card_dur_var.get())
            if d > 0:
                self.cards[self.selected_card_idx]["dur"] = d
                if self.clips_auto:
                    self.auto_fill_clips(self.last_auto_mode)
                else:
                    self.refresh_clips_list()
                self._redraw_timeline()
        except ValueError:
            pass

    def add_card(self):
        self.cards.append({"text": "", "dur": 5.0})
        self.selected_card_idx = len(self.cards) - 1
        self.refresh_cards_list()

    def del_card(self):
        if len(self.cards) <= 1:
            return
        self.cards.pop(self.selected_card_idx)
        self.selected_card_idx = max(0, min(self.selected_card_idx, len(self.cards) - 1))
        self.refresh_cards_list()
        self.check_meta_live()

    def check_meta_live(self):
        th = THEMES[self.theme_mode]
        combined = " ".join(c["text"] for c in self.cards)
        issues = check_meta_safety(combined)
        if not issues:
            self.meta_has_warn = False
            self.meta_lbl.configure(text="✓ Semua teks kartu aman dari kata pemicu moderasi Meta.", bg=th["META_OK_BG"], fg=th["META_OK_FG"])
        else:
            self.meta_has_warn = True
            s = "; ".join(f'"{x["found"]}" → {x["suggestion"]}' for x in issues[:4])
            self.meta_lbl.configure(text=f"⚠ Kata Sensitif Meta: {s}", bg=th["META_WARN_BG"], fg=th["META_WARN_FG"])

    def soften_all_cards(self):
        for c in self.cards:
            c["text"] = auto_soften_text(c["text"]).upper()
        self.refresh_cards_list()
        self.check_meta_live()

    def _on_mood_change(self):
        mood = dict(MOOD_OPTIONS).get(self.mood_var.get(), "none")
        if mood == "custom" and not self.bgm_src_path:
            self.pick_custom_bgm()

    def _set_custom_bgm_path(self, path_str: str, label_name: str = "", dur: float | None = None):
        self.bgm_src_path = str(path_str)
        disp = label_name or Path(path_str).name
        if dur and dur > 0:
            self.bgm_custom_var.set(f"Audio: {disp[:34]} ({dur:.1f}s)")
        else:
            self.bgm_custom_var.set(f"Audio: {disp[:38]}")
        for label, code in MOOD_OPTIONS:
            if code == "custom":
                self.mood_var.set(label)
                break

    def pick_custom_bgm(self):
        p = filedialog.askopenfilename(
            title="Pilih File Audio Backsound Custom (Semua Format Audio)",
            filetypes=[
                ("Semua File Audio", "*.mp3 *.wav *.m4a *.aac *.ogg *.oga *.opus *.flac *.wma *.mka *.amr *.3gp *.3gpp *.aiff *.aif *.alac *.mp2 *.ac3 *.caf"),
                ("Video / Ekstrak Audio", "*.mp4 *.webm *.mkv *.mov"),
                ("Semua File", "*.*"),
            ],
        )
        if not p:
            return
        fp = Path(p)
        dur = None
        try:
            info = ffprobe_info(fp)
            dur = round(float(info.get("format", {}).get("duration", 0)), 2)
        except Exception:
            pass
        self._set_custom_bgm_path(str(fp), fp.name, dur)

    def clear_custom_bgm(self):
        self.bgm_src_path = ""
        self.bgm_custom_var.set("Belum ada audio custom (klik Pilih Audio atau klik 2x file [AUD])")
        if dict(MOOD_OPTIONS).get(self.mood_var.get()) == "custom":
            self.mood_var.set(MOOD_OPTIONS[0][0])

    def toggle_test_bgm(self):
        if self.audio_proc and self.audio_proc.poll() is None:
            self.audio_proc.terminate()
            self.audio_proc = None
            return
        mood = dict(MOOD_OPTIONS).get(self.mood_var.get(), "none")
        if mood == "none":
            return messagebox.showinfo("Info", "Pilih suasana backsound atau Audio Custom terlebih dahulu.")
        if mood == "custom":
            if not self.bgm_src_path or not Path(self.bgm_src_path).exists():
                return messagebox.showinfo("Info", "Pilih file audio custom terlebih dahulu.")
            snd = Path(self.bgm_src_path)
        else:
            snd = REPO_ROOT / "assets" / "sounds" / f"repostium_{mood}.m4a"
            if not snd.exists():
                snd = _BUNDLE_ROOT / "assets" / "sounds" / f"repostium_{mood}.m4a"
            if not snd.exists():
                return messagebox.showwarning("File Hilang", f"Sound {snd.name} tidak ditemukan.")
        vol = max(10, min(100, int(self.bgm_vol_var.get())))
        ffplay = shutil.which("ffplay")
        if ffplay:
            self.audio_proc = subprocess.Popen([ffplay, "-vn", "-nodisp", "-autoexit", "-volume", str(vol), str(snd)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            self._open_path(snd)

    def start_render(self, auto_cleanup: bool):
        if self.rendering:
            return
        valid_cards = [{"text": c["text"].strip().upper(), "dur": float(c.get("dur") or 5.0)} for c in self.cards if c["text"].strip()]
        if not valid_cards:
            return messagebox.showwarning("Validasi", "Isi minimal 1 kartu teks.")
        mood = dict(MOOD_OPTIONS).get(self.mood_var.get(), "none")
        if mood == "custom" and (not self.bgm_src_path or not Path(self.bgm_src_path).exists()):
            return messagebox.showwarning("Validasi Backsound", "Mode Audio Custom dipilih, silakan pilih file audio terlebih dahulu.")
        if not self.clips:
            self.auto_fill_clips("highlights")
        if not self.clips:
            return
        total_clip = max(0.0, sum(c["dur"] for c in self.clips) - 0.3 * max(0, len(self.clips) - 1))
        orig_mode = self.is_orig_dur_mode()
        target_dur = self.get_target_dur()
        if not orig_mode and total_clip < target_dur * 0.70:
            if not messagebox.askyesno("Konfirmasi Durasi", f"Total klip baru {total_clip:.1f}s (target {target_dur:.0f}s). Tetap lanjut render?"):
                return

        slug = _slugify(self.slug_var.get().strip())
        if self.banner_cfg.get("mode") == "custom_png" and not self.banner_cfg.get("custom_template"):
            return messagebox.showwarning("Validasi Banner PNG", "Mode Upload PNG dipilih. Silakan pilih file PNG template terlebih dahulu.")
        vol = round(float(self.bgm_vol_var.get()) / 100.0, 2)
        tags = self.tags_var.get().strip() or "#Repostium #RepostiumMedia"
        cap = _compact_social_post("\n\n".join(c["text"] for c in valid_cards), tags, limit=500)

        cfg = {
            "slug": slug,
            "source": self.source_var.get().strip() or "sc/",
            "textbox_template": "repostium_textbox.png",
            "bgm": {"mood": mood, "volume": vol, "src": self.bgm_src_path if mood == "custom" else ""},
            "box_x": round(float(self.box_x), 4),
            "box_y": round(float(self.box_y), 6),
            "box_scale": round(float(self.box_scale), 3),
            "cap_duration": not self.allows_over_60(),
            "banner": dict(self.banner_cfg),
            "cards": valid_cards,
            "clips": self.clips,
            "metadata": {
                "youtube_title": (self.yt_var.get().strip() or valid_cards[0]["text"])[:70],
                "facebook_caption": cap,
                "hashtags": tags,
                "pinned_comment": self.pin_var.get().strip(),
            },
        }
        proj_dir = REPO_ROOT / "projects" / slug
        proj_dir.mkdir(parents=True, exist_ok=True)
        (proj_dir / "project.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

        self.rendering = True
        self.render_btn.configure(state="disabled", text="Merender video...")
        self.render_clean_btn.configure(state="disabled")
        if hasattr(self, "top_export_btn"):
            self.top_export_btn.configure(state="disabled", text="Merender...")
        if hasattr(self, "left_tabs"):
            self.left_tabs.select(2)
        self._append_log(f"--- Mulai render: {slug} ---")

        def _worker():
            old_out, old_err = sys.stdout, sys.stderr
            w = QueueWriter(self.log_queue)
            sys.stdout = w  # type: ignore
            sys.stderr = w  # type: ignore
            try:
                res = run_project_pipeline(cfg, slug=slug, base_dir=REPO_ROOT, hasil_dir=REPO_ROOT / "hasil", keep_tmp=not auto_cleanup)
                w.flush()
                self.log_queue.put(("done", res))
            except Exception as exc:
                w.flush()
                self.log_queue.put(("error", str(exc)))
            finally:
                sys.stdout = old_out
                sys.stderr = old_err

        threading.Thread(target=_worker, daemon=True).start()

    def _open_path(self, p: Path):
        if not p.exists():
            return messagebox.showinfo("Info", f"Belum ada: {p}")
        if sys.platform == "win32":
            os.startfile(str(p))  # type: ignore
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])

    def play_result_video(self):
        if self.last_result and Path(self.last_result["final_mp4"]).exists():
            self._open_path(Path(self.last_result["final_mp4"]))
        else:
            self._open_path(REPO_ROOT / "hasil")

    def open_qc_sheet(self):
        if self.last_result and Path(self.last_result["qc_jpg"]).exists():
            self._open_path(Path(self.last_result["qc_jpg"]))
        else:
            messagebox.showinfo("Info", "QC sheet belum tersedia (atau sudah dibersihkan otomatis).")

    def copy_metadata(self):
        if not self.last_result or not Path(self.last_result["meta_md"]).exists():
            return messagebox.showinfo("Info", "Metadata hasil render belum tersedia.")
        txt = Path(self.last_result["meta_md"]).read_text(encoding="utf-8")
        self.root.clipboard_clear()
        self.root.clipboard_append(txt)
        messagebox.showinfo("Tersalin", "Paket metadata upload sudah disalin ke clipboard!")

    def run_cleanup(self):
        if not messagebox.askyesno("Bersihkan", "Hapus isi folder bahan/ dan tmp/? (Video di hasil/ & file di luar bahan/ tetap aman)"):
            return
        stats = cleanup_workspace(clean_bahan=True, clean_tmp=True)
        self.clips = []
        self.clips_auto = False
        self.refresh_bahan()
        self.refresh_clips_list()
        messagebox.showinfo("Selesai", f"Dibebaskan: {stats}")

    def _on_close(self):
        if self.audio_proc and self.audio_proc.poll() is None:
            self.audio_proc.terminate()
        self.root.destroy()


def main():
    root = tk.Tk()
    RepostiumDesktopApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
