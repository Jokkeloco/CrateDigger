from collections import OrderedDict
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
import ctypes
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import sqlite3
import subprocess
import threading
import time
import tkinter as tk
from urllib.parse import quote
from urllib.request import Request, urlopen
import zipfile
from tkinter import filedialog, messagebox
import customtkinter as ctk
from mutagen import File as MutagenFile
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageTk

try:
    import pygame
    HAS_PYGAME = True
except Exception:
    HAS_PYGAME = False

# --- Configuration & Local Cache (Strictly AppData or User Cache Dir; NEVER writes to music folders) ---
DEFAULT_CACHE_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
    "RockyFotesenCrateDigger",
)
CACHE_POINTER_FILE = os.path.join(DEFAULT_CACHE_DIR, "cache_config.json")
BOOTSTRAP_POINTER_FILE = os.path.join(
    os.environ.get("APPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Roaming")),
    "RockyFotesenCrateDigger",
    "bootstrap_settings.json",
)


def _validate_and_prepare_cache_dir(raw_path: str) -> tuple[bool, str | None, str]:
    import tempfile
    cleaned = (raw_path or "").strip()
    if not cleaned:
        return False, None, "Please select a valid cache folder path."
    try:
        target = Path(cleaned).expanduser().resolve()
    except OSError as exc:
        return False, None, f"Invalid folder path: {exc}"
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return False, None, f"Could not create folder: {exc}"
    try:
        with tempfile.NamedTemporaryFile(dir=target, prefix=".write_test_", delete=True) as tmp:
            tmp.write(b"ok")
            tmp.flush()
    except OSError as exc:
        return False, None, f"Folder is not writable: {exc}"
    return True, os.path.normpath(str(target)), ""


def _get_saved_cache_dir_or_none() -> str | None:
    for ptr_file in (BOOTSTRAP_POINTER_FILE, CACHE_POINTER_FILE):
        if not os.path.exists(ptr_file):
            continue
        try:
            with open(ptr_file, "r", encoding="utf-8") as pf:
                cfg = json.load(pf)
            custom_dir = (cfg.get("cache_dir") or "").strip()
            if custom_dir:
                ok, resolved, _ = _validate_and_prepare_cache_dir(custom_dir)
                if ok and resolved:
                    return resolved
        except Exception:
            pass
    return None


def _load_configured_cache_dir() -> str:
    saved = _get_saved_cache_dir_or_none()
    if saved:
        return saved
    return DEFAULT_CACHE_DIR


def _save_configured_cache_dir(cache_dir: str):
    norm_dir = os.path.normpath(cache_dir)
    os.makedirs(DEFAULT_CACHE_DIR, exist_ok=True)
    with open(CACHE_POINTER_FILE, "w", encoding="utf-8") as pf:
        json.dump({"cache_dir": norm_dir}, pf, indent=2)
    try:
        os.makedirs(os.path.dirname(BOOTSTRAP_POINTER_FILE), exist_ok=True)
        with open(BOOTSTRAP_POINTER_FILE, "w", encoding="utf-8") as bf:
            json.dump({"cache_dir": norm_dir}, bf, indent=2)
    except Exception:
        pass


def _seed_visual_styles_dir(styles_dir: str):
    os.makedirs(styles_dir, exist_ok=True)
    f_ui = globals().get("FONT_UI", "Segoe UI")
    f_disp = globals().get("FONT_DISPLAY", "Impact")
    f_mono = globals().get("FONT_MONO", "Consolas")
    base_theme = dict(globals().get("THEME") or {
        "bg_app": "#0B1417",
        "bg_panel": "#101D21",
        "bg_card": "#16272C",
        "bg_card_alt": "#132227",
        "bg_card_hover": "#1E343B",
        "bg_elevated": "#1B2F35",
        "border": "#263F47",
        "border_subtle": "#1A2D33",
        "text_primary": "#EBF3F5",
        "text_secondary": "#8EA6AD",
        "text_muted": "#5E747B",
        "accent_amber": "#8EC5D1",
        "accent_amber_hover": "#74B2C0",
        "accent_magenta": "#79AEB9",
        "accent_violet": "#639AA6",
        "accent_cyan": "#9FD2DD",
        "accent_cyan_hover": "#86C2CF",
        "accent_green": "#6FC3B2",
        "accent_red": "#D97272",
        "selected_bg": "#1B333A",
        "divider": "#2A454E",
        "divider_hover": "#9FD2DD",
        "wave_unplayed": "#3A4E54",
        "wave_played": "#9AD0DC",
        "wave_axis": "#263B41",
        "knob_zero": "#79AEB9",
        "knob_active": "#9FD2DD",
    })
    cam_colors = dict(globals().get("CAMELOT_COLORS") or {})

    slate_path = os.path.join(styles_dir, "slate_teal_blur.json")
    if not os.path.exists(slate_path):
        try:
            with open(slate_path, "w", encoding="utf-8") as sf:
                json.dump({
                    "name": "Slate Teal Blurred Gradient",
                    "font_ui": f_ui,
                    "font_display": f_disp,
                    "font_mono": f_mono,
                    "theme": dict(base_theme),
                    "camelot_colors": dict(cam_colors),
                    "gradient_blur": {
                        "enabled": True,
                        "grid_size": 72,
                        "blur_radius": 24,
                        "darkness": 0.42,
                        "saturation": 0.85,
                    },
                }, sf, indent=2)
        except Exception:
            pass

    synth_path = os.path.join(styles_dir, "synthwave_sunset.json")
    if not os.path.exists(synth_path):
        synth_theme = dict(base_theme)
        synth_theme.update({
            "bg_app": "#090A14",
            "bg_panel": "#101324",
            "bg_card": "#171C33",
            "bg_card_alt": "#13172B",
            "bg_card_hover": "#212847",
            "bg_elevated": "#1D2340",
            "border": "#2C355E",
            "border_subtle": "#1B213D",
            "text_primary": "#F3F5FF",
            "text_secondary": "#9BA7CC",
            "text_muted": "#657199",
            "accent_amber": "#F97316",
            "accent_amber_hover": "#EA580C",
            "accent_magenta": "#EC4899",
            "accent_violet": "#A855F7",
            "accent_cyan": "#4A678A",
            "accent_cyan_hover": "#0EA5E9",
            "accent_green": "#22C55E",
            "accent_red": "#EF4444",
            "selected_bg": "#241B3D",
            "divider": "#364070",
            "divider_hover": "#EC4899",
            "wave_unplayed": "#4C334D",
            "wave_played": "#F97316",
            "wave_axis": "#A855F7",
            "knob_zero": "#EC4899",
            "knob_active": "#F97316",
        })
        try:
            with open(synth_path, "w", encoding="utf-8") as sf:
                json.dump({
                    "name": "Synthwave Sunset",
                    "font_ui": f_ui,
                    "font_display": f_disp,
                    "font_mono": f_mono,
                    "theme": synth_theme,
                    "camelot_colors": dict(cam_colors),
                    "gradient_blur": {
                        "enabled": True,
                        "grid_size": 72,
                        "blur_radius": 24,
                        "darkness": 0.48,
                        "saturation": 0.90,
                    },
                }, sf, indent=2)
        except Exception:
            pass

def _apply_cache_paths(cache_dir: str):
    global APP_DATA_DIR, DB_FILE, THUMBS_DIR, UI_PREFS_FILE, ANALYSIS_CACHE_FILE, VISUAL_STYLES_DIR
    APP_DATA_DIR = os.path.normpath(cache_dir)
    os.makedirs(APP_DATA_DIR, exist_ok=True)
    DB_FILE = os.path.join(APP_DATA_DIR, "library.db")
    THUMBS_DIR = os.path.join(APP_DATA_DIR, "thumbs")
    os.makedirs(THUMBS_DIR, exist_ok=True)
    UI_PREFS_FILE = os.path.join(APP_DATA_DIR, "ui_layout.json")
    ANALYSIS_CACHE_FILE = os.path.join(APP_DATA_DIR, "analysis_cache.json")
    YEAR_CACHE_FILE = os.path.join(APP_DATA_DIR, "year_cache.json")
    RATINGS_CACHE_FILE = os.path.join(APP_DATA_DIR, "track_ratings.json")
    FAVORITES_CACHE_FILE = os.path.join(APP_DATA_DIR, "favorite_tracks.json")
    VISUAL_STYLES_DIR = os.path.join(APP_DATA_DIR, "visual_styles")


APP_DATA_DIR = DEFAULT_CACHE_DIR
DB_FILE = os.path.join(APP_DATA_DIR, "library.db")
THUMBS_DIR = os.path.join(APP_DATA_DIR, "thumbs")
UI_PREFS_FILE = os.path.join(APP_DATA_DIR, "ui_layout.json")
ANALYSIS_CACHE_FILE = os.path.join(APP_DATA_DIR, "analysis_cache.json")
YEAR_CACHE_FILE = os.path.join(APP_DATA_DIR, "year_cache.json")
RATINGS_CACHE_FILE = os.path.join(APP_DATA_DIR, "track_ratings.json")
FAVORITES_CACHE_FILE = os.path.join(APP_DATA_DIR, "favorite_tracks.json")
VISUAL_STYLES_DIR = os.path.join(APP_DATA_DIR, "visual_styles")
_apply_cache_paths(_load_configured_cache_dir())

SUPPORTED_EXTS = {".mp3", ".flac", ".aiff", ".aif", ".wav"}
COVER_FILENAMES = {
    "cover.jpg", "cover.jpeg", "cover.png", "cover.webp",
    "folder.jpg", "folder.jpeg", "folder.png",
    "front.jpg", "front.jpeg", "front.png",
    "album.jpg", "album.png", "artwork.jpg", "artwork.png",
}

CAMELOT_MAP = {
    (0, "major"): "8B",  (0, "minor"): "5A",
    (1, "major"): "3B",  (1, "minor"): "12A",
    (2, "major"): "10B", (2, "minor"): "7A",
    (3, "major"): "5B",  (3, "minor"): "2A",
    (4, "major"): "12B", (4, "minor"): "9A",
    (5, "major"): "7B",  (5, "minor"): "4A",
    (6, "major"): "2B",  (6, "minor"): "11A",
    (7, "major"): "9B",  (7, "minor"): "6A",
    (8, "major"): "4B",  (8, "minor"): "1A",
    (9, "major"): "11B", (9, "minor"): "8A",
    (10, "major"): "6B", (10, "minor"): "3A",
    (11, "major"): "1B", (11, "minor"): "10A",
}
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

CAMELOT_COLORS = {
    "1A":  "#6B3334",
    "1B":  "#933233",
    "2A":  "#6D5236",
    "2B":  "#966734",
    "3A":  "#6B6D36",
    "3B":  "#959736",
    "4A":  "#4D6D36",
    "4B":  "#669635",
    "5A":  "#356C38",
    "5B":  "#349539",
    "6A":  "#366D52",
    "6B":  "#359668",
    "7A":  "#366B6D",
    "7B":  "#369597",
    "8A":  "#37526D",
    "8B":  "#366997",
    "9A":  "#38366C",
    "9B":  "#393495",
    "10A": "#52366D",
    "10B": "#683596",
    "11A": "#6B366D",
    "11B": "#953697",
    "12A": "#6D3652",
    "12B": "#973668",
}

# --- Retro Synthwave / Sunset Crate-Digger Theme (Inspired by Reference Images) ---
THEME = {
    "bg_app": "#0A090E",
    "bg_panel": "#120F16",
    "bg_card": "#1A151F",
    "bg_card_alt": "#16111A",
    "bg_card_hover": "#261E2E",
    "bg_elevated": "#211A28",
    "border": "#120F16",
    "border_subtle": "#120F16",
    "text_primary": "#F7EFE6",
    "text_secondary": "#C2ACA0",
    "text_muted": "#78665E",
    "accent_amber": "#F59E0B",
    "accent_amber_hover": "#D97706",
    "accent_magenta": "#C86A37",
    "accent_violet": "#6E4C7A",
    "accent_cyan": "#8E6B5E",
    "accent_cyan_hover": "#73554A",
    "accent_green": "#E08A3C",
    "accent_red": "#C94A4A",
    "selected_bg": "#241B2B",
    "divider": "#362940",
    "divider_hover": "#F59E0B",
    "wave_unplayed": "#382A42",
    "wave_played": "#A855F7",
    "wave_axis": "#6E4C7A",
    "knob_zero": "#8E6B5E",
    "knob_active": "#F59E0B",
}
_BASE_THEME = dict(THEME)
_BASE_CAMELOT_COLORS = dict(CAMELOT_COLORS)
FONT_UI = "Segoe UI"
FONT_DISPLAY = "Impact"
FONT_MONO = "Consolas"
COVER_SIZE = 152
DETAIL_COVER_SIZE = 176
TRACK_ROW_HEIGHT = 32
ALBUM_CARD_POOL_SIZE = 72
RAM_CACHE_MAX_TRACKS = 5000
WAVEFORM_BINS = 220
MIXER_SR = 44100

if "VISUAL_STYLES_DIR" in globals():
    _seed_visual_styles_dir(VISUAL_STYLES_DIR)


_SILHOUETTE_CTK_CACHE = OrderedDict()
_SILHOUETTE_TK_CACHE = OrderedDict()


def _hex_to_rgba_tuple(hex_str: str | None, alpha: int = 255, fallback=(247, 239, 230)) -> tuple[int, int, int, int]:
    h = (hex_str or "").strip().lstrip("#")
    if len(h) == 6:
        try:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), max(0, min(255, int(alpha))))
        except Exception:
            pass
    return (fallback[0], fallback[1], fallback[2], max(0, min(255, int(alpha))))


def _draw_silhouette_on_pil(kind: str, size: int, color_hex: str, filled: bool = True) -> Image.Image:
    """Renders a clean, unified vector-like silhouette glyph onto a transparent supersampled PIL image."""
    sz = max(10, int(size))
    scale = 4
    s = sz * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    fg = _hex_to_rgba_tuple(color_hex, 255)
    stroke_w = max(2, int(round(s * 0.085)))
    pad = s * 0.14
    w_box = s - pad * 2.0
    h_box = s - pad * 2.0
    x0, y0 = pad, pad
    x1, y1 = s - pad, s - pad
    cx, cy = s * 0.5, s * 0.5

    if kind == "star":
        r_out = min(w_box, h_box) * 0.52
        r_in = r_out * 0.42
        pts = []
        for k in range(10):
            ang = -math.pi * 0.5 + k * (math.pi / 5.0)
            rad = r_out if (k % 2 == 0) else r_in
            pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
        if filled:
            draw.polygon(pts, fill=fg)
        draw.line(pts + [pts[0]], fill=fg, width=stroke_w, joint="curve")

    elif kind == "heart":
        # Clean symmetric heart silhouette
        top_y = y0 + h_box * 0.12
        bot_y = y1 - h_box * 0.06
        mid_y = y0 + h_box * 0.34
        lobe_r = w_box * 0.255
        l_cx = cx - lobe_r * 0.92
        r_cx = cx + lobe_r * 0.92
        tri_pts = [
            (x0 + w_box * 0.03, mid_y),
            (x1 - w_box * 0.03, mid_y),
            (cx, bot_y),
        ]
        if filled:
            draw.ellipse([l_cx - lobe_r, top_y, l_cx + lobe_r, top_y + lobe_r * 2.0], fill=fg)
            draw.ellipse([r_cx - lobe_r, top_y, r_cx + lobe_r, top_y + lobe_r * 2.0], fill=fg)
            draw.polygon(tri_pts, fill=fg)
        else:
            # Draw clean outer heart silhouette outline
            outline_pts = []
            for a_deg in range(180, 361, 10):
                rad = math.radians(a_deg)
                outline_pts.append((l_cx + math.cos(rad) * lobe_r, (top_y + lobe_r) + math.sin(rad) * lobe_r))
            for a_deg in range(180, 361, 10):
                rad = math.radians(a_deg)
                outline_pts.append((r_cx + math.cos(rad) * lobe_r, (top_y + lobe_r) + math.sin(rad) * lobe_r))
            outline_pts.append((x1 - w_box * 0.02, mid_y + stroke_w * 0.2))
            outline_pts.append((cx, bot_y))
            outline_pts.append((x0 + w_box * 0.02, mid_y + stroke_w * 0.2))
            outline_pts.append(outline_pts[0])
            draw.line(outline_pts, fill=fg, width=stroke_w, joint="curve")

    elif kind == "playlist_add":
        # Playlist lines + crisp plus silhouette
        ln_h = max(2, stroke_w)
        for idx_l, frac_y in enumerate((0.24, 0.48, 0.72)):
            ly = y0 + h_box * frac_y
            end_x = x0 + w_box * (0.56 if idx_l == 2 else 0.68)
            draw.rounded_rectangle([x0, ly - ln_h * 0.5, end_x, ly + ln_h * 0.5], radius=ln_h * 0.5, fill=fg)
        plus_cx = x0 + w_box * 0.78
        plus_cy = y0 + h_box * 0.72
        plus_r = w_box * 0.20
        draw.rounded_rectangle([plus_cx - plus_r, plus_cy - ln_h * 0.55, plus_cx + plus_r, plus_cy + ln_h * 0.55], radius=ln_h * 0.5, fill=fg)
        draw.rounded_rectangle([plus_cx - ln_h * 0.55, plus_cy - plus_r, plus_cx + ln_h * 0.55, plus_cy + plus_r], radius=ln_h * 0.5, fill=fg)

    elif kind == "albums":
        # 2x2 rounded grid silhouette
        gap = max(2.0, s * 0.055)
        cell_w = (w_box - gap) * 0.5
        cell_h = (h_box - gap) * 0.5
        rad = max(2, int(cell_w * 0.22))
        for r_i in range(2):
            for c_i in range(2):
                rx1 = x0 + c_i * (cell_w + gap)
                ry1 = y0 + r_i * (cell_h + gap)
                rx2 = rx1 + cell_w
                ry2 = ry1 + cell_h
                if filled:
                    draw.rounded_rectangle([rx1, ry1, rx2, ry2], radius=rad, fill=fg)
                else:
                    draw.rounded_rectangle([rx1, ry1, rx2, ry2], radius=rad, outline=fg, width=max(2, stroke_w - 1))

    elif kind == "tracks":
        # Clean horizontal track-list bars silhouette
        bar_h = max(2, stroke_w)
        for frac_y in (0.22, 0.50, 0.78):
            by = y0 + h_box * frac_y
            draw.rounded_rectangle([x0, by - bar_h * 0.5, x1, by + bar_h * 0.5], radius=bar_h * 0.5, fill=fg)

    elif kind == "history":
        # Clean clock silhouette
        r_clk = min(w_box, h_box) * 0.46
        draw.ellipse([cx - r_clk, cy - r_clk, cx + r_clk, cy + r_clk], outline=fg, width=stroke_w)
        draw.line([cx, cy, cx, cy - r_clk * 0.56], fill=fg, width=stroke_w)
        draw.line([cx, cy, cx + r_clk * 0.42, cy + r_clk * 0.12], fill=fg, width=stroke_w)

    elif kind == "folder":
        # Clean folder tab + body silhouette
        tab_w = w_box * 0.42
        tab_h = h_box * 0.20
        body_y0 = y0 + tab_h * 0.65
        rad = max(2, int(w_box * 0.10))
        draw.rounded_rectangle([x0, y0 + h_box * 0.08, x0 + tab_w, body_y0 + rad], radius=rad, fill=fg)
        draw.rounded_rectangle([x0, body_y0, x1, y1], radius=rad, fill=fg)

    elif kind == "music_note":
        # Clean eighth-note silhouette
        head_rx = w_box * 0.17
        head_ry = h_box * 0.13
        n1_x = x0 + w_box * 0.28
        n2_x = x0 + w_box * 0.72
        n_y = y1 - head_ry * 1.15
        stem_top = y0 + h_box * 0.14
        draw.ellipse([n1_x - head_rx, n_y - head_ry, n1_x + head_rx, n_y + head_ry], fill=fg)
        draw.ellipse([n2_x - head_rx, n_y - head_ry, n2_x + head_rx, n_y + head_ry], fill=fg)
        draw.line([n1_x + head_rx * 0.75, n_y, n1_x + head_rx * 0.75, stem_top], fill=fg, width=stroke_w)
        draw.line([n2_x + head_rx * 0.75, n_y, n2_x + head_rx * 0.75, stem_top], fill=fg, width=stroke_w)
        draw.line([n1_x + head_rx * 0.75, stem_top, n2_x + head_rx * 0.75, stem_top], fill=fg, width=stroke_w)

    elif kind == "plus":
        arm_t = max(2, stroke_w)
        arm_l = min(w_box, h_box) * 0.42
        draw.rounded_rectangle([cx - arm_l, cy - arm_t * 0.5, cx + arm_l, cy + arm_t * 0.5], radius=arm_t * 0.5, fill=fg)
        draw.rounded_rectangle([cx - arm_t * 0.5, cy - arm_l, cx + arm_t * 0.5, cy + arm_l], radius=arm_t * 0.5, fill=fg)

    elif kind == "close":
        d_len = min(w_box, h_box) * 0.36
        draw.line([cx - d_len, cy - d_len, cx + d_len, cy + d_len], fill=fg, width=stroke_w)
        draw.line([cx - d_len, cy + d_len, cx + d_len, cy - d_len], fill=fg, width=stroke_w)

    elif kind == "edit":
        # Clean pencil silhouette
        p1 = (x1 - w_box * 0.12, y0 + h_box * 0.12)
        p2 = (x0 + w_box * 0.24, y1 - h_box * 0.24)
        p3 = (x0 + w_box * 0.08, y1 - h_box * 0.08)
        draw.line([p1, p2], fill=fg, width=stroke_w * 2)
        draw.polygon([p2, (x0 + w_box * 0.14, y1 - h_box * 0.34), p3], fill=fg)

    elif kind == "menu":
        bar_h = max(2, stroke_w)
        for frac_y in (0.24, 0.50, 0.76):
            by = y0 + h_box * frac_y
            draw.rounded_rectangle([x0, by - bar_h * 0.5, x1, by + bar_h * 0.5], radius=bar_h * 0.5, fill=fg)

    elif kind == "back":
        aw = w_box * 0.38
        ah = h_box * 0.34
        draw.line([x1, cy, x0 + aw * 0.4, cy], fill=fg, width=stroke_w)
        draw.line([x0 + aw, cy - ah, x0 + aw * 0.2, cy, x0 + aw, cy + ah], fill=fg, width=stroke_w, joint="curve")

    elif kind == "play":
        pts = [(x0 + w_box * 0.22, y0 + h_box * 0.14), (x0 + w_box * 0.22, y1 - h_box * 0.14), (x1 - w_box * 0.12, cy)]
        draw.polygon(pts, fill=fg)

    elif kind == "pause":
        bw = w_box * 0.22
        draw.rounded_rectangle([x0 + w_box * 0.18, y0 + h_box * 0.16, x0 + w_box * 0.18 + bw, y1 - h_box * 0.16], radius=bw * 0.35, fill=fg)
        draw.rounded_rectangle([x1 - w_box * 0.18 - bw, y0 + h_box * 0.16, x1 - w_box * 0.18, y1 - h_box * 0.16], radius=bw * 0.35, fill=fg)

    elif kind == "stop":
        draw.rounded_rectangle([x0 + w_box * 0.18, y0 + h_box * 0.18, x1 - w_box * 0.18, y1 - h_box * 0.18], radius=max(2, stroke_w), fill=fg)

    elif kind == "prev":
        mid_x = cx - w_box * 0.04
        draw.polygon([(mid_x, y0 + h_box * 0.22), (mid_x, y1 - h_box * 0.22), (x0 + w_box * 0.14, cy)], fill=fg)
        draw.polygon([(x1 - w_box * 0.12, y0 + h_box * 0.22), (x1 - w_box * 0.12, y1 - h_box * 0.22), (mid_x + w_box * 0.04, cy)], fill=fg)

    elif kind == "next":
        mid_x = cx + w_box * 0.04
        draw.polygon([(x0 + w_box * 0.12, y0 + h_box * 0.22), (x0 + w_box * 0.12, y1 - h_box * 0.22), (mid_x - w_box * 0.04, cy)], fill=fg)
        draw.polygon([(mid_x, y0 + h_box * 0.22), (mid_x, y1 - h_box * 0.22), (x1 - w_box * 0.14, cy)], fill=fg)

    elif kind == "bolt":
        pts = [
            (cx + w_box * 0.08, y0 + h_box * 0.06),
            (x0 + w_box * 0.18, cy + h_box * 0.05),
            (cx + w_box * 0.02, cy + h_box * 0.05),
            (cx - w_box * 0.08, y1 - h_box * 0.06),
            (x1 - w_box * 0.18, cy - h_box * 0.05),
            (cx - w_box * 0.02, cy - h_box * 0.05),
        ]
        draw.polygon(pts, fill=fg)

    elif kind == "scan":
        r_arc = min(w_box, h_box) * 0.42
        draw.arc([cx - r_arc, cy - r_arc, cx + r_arc, cy + r_arc], start=35, end=315, fill=fg, width=stroke_w)
        draw.polygon([(cx + r_arc * 0.85, cy - r_arc * 0.15), (cx + r_arc * 1.25, cy + r_arc * 0.28), (cx + r_arc * 0.45, cy + r_arc * 0.35)], fill=fg)

    elif kind == "save":
        r_box = max(2, int(w_box * 0.10))
        draw.rounded_rectangle([x0 + w_box * 0.08, y0 + h_box * 0.08, x1 - w_box * 0.08, y1 - h_box * 0.08], radius=r_box, fill=fg)
        draw.rectangle([x0 + w_box * 0.26, y0 + h_box * 0.14, x1 - w_box * 0.26, y0 + h_box * 0.42], fill=(0, 0, 0, 0))
        draw.rectangle([x0 + w_box * 0.26, y0 + h_box * 0.56, x1 - w_box * 0.26, y1 - h_box * 0.14], fill=(0, 0, 0, 0))

    elif kind == "info":
        r_c = min(w_box, h_box) * 0.45
        draw.ellipse([cx - r_c, cy - r_c, cx + r_c, cy + r_c], outline=fg, width=stroke_w)
        draw.ellipse([cx - stroke_w * 0.6, cy - r_c * 0.58, cx + stroke_w * 0.6, cy - r_c * 0.26], fill=fg)
        draw.rounded_rectangle([cx - stroke_w * 0.55, cy - r_c * 0.05, cx + stroke_w * 0.55, cy + r_c * 0.58], radius=stroke_w * 0.4, fill=fg)

    elif kind == "shuffle":
        draw.line([x0 + w_box * 0.08, y0 + h_box * 0.28, x0 + w_box * 0.42, y0 + h_box * 0.28], fill=fg, width=stroke_w)
        draw.line([x0 + w_box * 0.42, y0 + h_box * 0.28, x0 + w_box * 0.72, y1 - h_box * 0.28], fill=fg, width=stroke_w)
        draw.line([x0 + w_box * 0.72, y1 - h_box * 0.28, x1 - w_box * 0.16, y1 - h_box * 0.28], fill=fg, width=stroke_w)
        draw.line([x0 + w_box * 0.08, y1 - h_box * 0.28, x0 + w_box * 0.42, y1 - h_box * 0.28], fill=fg, width=stroke_w)
        draw.line([x0 + w_box * 0.42, y1 - h_box * 0.28, x0 + w_box * 0.72, y0 + h_box * 0.28], fill=fg, width=stroke_w)
        draw.line([x0 + w_box * 0.72, y0 + h_box * 0.28, x1 - w_box * 0.16, y0 + h_box * 0.28], fill=fg, width=stroke_w)
        draw.polygon([(x1 - w_box * 0.20, y0 + h_box * 0.12), (x1 - w_box * 0.20, y0 + h_box * 0.44), (x1, y0 + h_box * 0.28)], fill=fg)
        draw.polygon([(x1 - w_box * 0.20, y1 - h_box * 0.44), (x1 - w_box * 0.20, y1 - h_box * 0.12), (x1, y1 - h_box * 0.28)], fill=fg)

    elif kind == "harmonic":
        for idx_b, h_f in enumerate((0.45, 0.78, 0.58, 0.92, 0.50)):
            bx = x0 + w_box * (0.12 + idx_b * 0.19)
            bh = h_box * h_f
            draw.rounded_rectangle([bx - stroke_w * 0.55, cy - bh * 0.5, bx + stroke_w * 0.55, cy + bh * 0.5], radius=stroke_w * 0.4, fill=fg)

    elif kind == "blend":
        r_k = min(w_box, h_box) * 0.36
        draw.ellipse([cx - r_k, cy - r_k, cx + r_k, cy + r_k], outline=fg, width=stroke_w)
        draw.line([cx, cy, cx + r_k * 0.65, cy - r_k * 0.65], fill=fg, width=stroke_w)

    elif kind == "image":
        r_im = max(2, int(w_box * 0.10))
        draw.rounded_rectangle([x0 + w_box * 0.08, y0 + h_box * 0.16, x1 - w_box * 0.08, y1 - h_box * 0.16], radius=r_im, outline=fg, width=stroke_w)
        draw.polygon([(x0 + w_box * 0.16, y1 - h_box * 0.24), (x0 + w_box * 0.42, y0 + h_box * 0.48), (x0 + w_box * 0.62, y1 - h_box * 0.24)], fill=fg)
        draw.polygon([(x0 + w_box * 0.52, y1 - h_box * 0.24), (x0 + w_box * 0.70, y0 + h_box * 0.56), (x1 - w_box * 0.16, y1 - h_box * 0.24)], fill=fg)

    elif kind == "zip":
        r_z = max(2, int(w_box * 0.10))
        draw.rounded_rectangle([x0 + w_box * 0.14, y0 + h_box * 0.08, x1 - w_box * 0.14, y1 - h_box * 0.08], radius=r_z, outline=fg, width=stroke_w)
        for step_y in (0.24, 0.40, 0.56):
            draw.rectangle([cx - stroke_w * 0.7, y0 + h_box * step_y, cx + stroke_w * 0.7, y0 + h_box * (step_y + 0.09)], fill=fg)

    elif kind == "check_all":
        r_cb = max(2, int(w_box * 0.10))
        draw.rounded_rectangle([x0 + w_box * 0.12, y0 + h_box * 0.12, x1 - w_box * 0.12, y1 - h_box * 0.12], radius=r_cb, outline=fg, width=stroke_w)
        draw.line([x0 + w_box * 0.28, cy + h_box * 0.04, cx - w_box * 0.04, y1 - h_box * 0.28, x1 - w_box * 0.24, y0 + h_box * 0.28], fill=fg, width=stroke_w, joint="curve")

    return img.resize((sz, sz), Image.Resampling.LANCZOS)


def get_silhouette_ctk(kind: str, size: int, color_hex: str, filled: bool = True) -> ctk.CTkImage:
    key = (kind, int(size), (color_hex or "").upper(), bool(filled))
    if key in _SILHOUETTE_CTK_CACHE:
        _SILHOUETTE_CTK_CACHE.move_to_end(key)
        return _SILHOUETTE_CTK_CACHE[key]
    pil_im = _draw_silhouette_on_pil(kind, size, color_hex, filled=filled)
    ctk_im = ctk.CTkImage(light_image=pil_im, dark_image=pil_im, size=(int(size), int(size)))
    _SILHOUETTE_CTK_CACHE[key] = ctk_im
    if len(_SILHOUETTE_CTK_CACHE) > 256:
        _SILHOUETTE_CTK_CACHE.popitem(last=False)
    return ctk_im


def get_silhouette_tk(kind: str, size: int, color_hex: str, bg_hex: str | None = None, filled: bool = True) -> tk.PhotoImage:
    key = (kind, int(size), (color_hex or "").upper(), (bg_hex or "").upper(), bool(filled))
    if key in _SILHOUETTE_TK_CACHE:
        _SILHOUETTE_TK_CACHE.move_to_end(key)
        return _SILHOUETTE_TK_CACHE[key]
    pil_fg = _draw_silhouette_on_pil(kind, size, color_hex, filled=filled)
    if bg_hex:
        bg_rgba = _hex_to_rgba_tuple(bg_hex, 255)
        bg_layer = Image.new("RGBA", pil_fg.size, bg_rgba)
        pil_fg = Image.alpha_composite(bg_layer, pil_fg)
    tk_im = ImageTk.PhotoImage(pil_fg)
    _SILHOUETTE_TK_CACHE[key] = tk_im
    if len(_SILHOUETTE_TK_CACHE) > 256:
        _SILHOUETTE_TK_CACHE.popitem(last=False)
    return tk_im


def _dim_hex_color(hex_str: str, factor: float = 0.70) -> str:
    h = (hex_str or "").strip().lstrip("#")
    if len(h) != 6:
        return hex_str or "#211A28"
    r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
    f = max(0.0, min(1.0, float(factor)))
    return f"#{int(round(r * f)):02X}{int(round(g * f)):02X}{int(round(b * f)):02X}"



def _clean_album_title_and_year(raw_title: str, existing_year: str = "") -> tuple[str, str]:
    """Strips leading release year prefixes (e.g. '(1970) ' or '1970 - ') from album titles, rescuing year if blank."""
    title_val = (raw_title or "").strip()
    year_val = (existing_year or "").strip()
    if not title_val:
        return ("", year_val)

    m = re.match(r"^\((\d{4})\)\s*[-–—:]*\s*(.+)$", title_val)
    if not m:
        m = re.match(r"^\[(\d{4})\]\s*[-–—:]*\s*(.+)$", title_val)
    if not m:
        m = re.match(r"^(\d{4})\s*[-–—:]+\s*(.+)$", title_val)

    if m:
        found_yr, rest_title = m.group(1), m.group(2).strip()
        if rest_title:
            if not year_val and re.match(r"^\d{4}$", found_yr):
                yr_num = int(found_yr)
                if 1900 <= yr_num <= 2099:
                    year_val = found_yr
            title_val = rest_title

    return (title_val, year_val)


def format_duration(seconds: float) -> str:
    if seconds is None or seconds < 0:
        return "0:00"
    total = int(seconds)
    mins, secs = divmod(total, 60)
    hrs, mins = divmod(mins, 60)
    if hrs > 0:
        return f"{hrs}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def parse_camelot(camelot_str: str):
    if not camelot_str or camelot_str == "—":
        return None
    m = re.match(r"^(\d+)([AB])$", camelot_str.strip().upper())
    if not m:
        return None
    num = int(m.group(1))
    ring = m.group(2)
    if 1 <= num <= 12:
        return (num, ring)
    return None


def camelot_rank(camelot_str: str) -> int:
    parsed = parse_camelot(camelot_str)
    if not parsed:
        return 999
    num, ring = parsed
    return num * 2 + (0 if ring == "A" else 1)


def compute_camelot_distance(ref_camelot: str, target_camelot: str) -> tuple[int, str]:
    ref = parse_camelot(ref_camelot)
    tgt = parse_camelot(target_camelot)
    if not ref or not tgt:
        return (999, "—")

    n1, r1 = ref
    n2, r2 = tgt
    raw_diff = abs(n1 - n2)
    circ_steps = min(raw_diff, 12 - raw_diff)
    ring_shift = 0 if r1 == r2 else 1
    dist = circ_steps + ring_shift

    if dist == 0:
        return (0, "0 (Exact)")
    if circ_steps == 0 and ring_shift == 1:
        return (1, "1 (Rel A/B)")
    if circ_steps == 1 and ring_shift == 0:
        signed = ((n2 - n1 + 6) % 12) - 6
        sign_txt = f"+{signed}" if signed > 0 else f"{signed}"
        return (1, f"1 ({sign_txt} step)")
    return (dist, f"{dist} steps")


def compatible_camelot_codes(ref_camelot: str) -> tuple[list[str], list[str]]:
    parsed = parse_camelot(ref_camelot)
    if not parsed:
        return ([], [])
    num, ring = parsed
    other_ring = "B" if ring == "A" else "A"
    prev1 = 12 if num == 1 else num - 1
    next1 = 1 if num == 12 else num + 1
    prev2 = 12 if prev1 == 1 else prev1 - 1
    next2 = 1 if next1 == 12 else next1 + 1

    tier_0_1 = [
        f"{num}{ring}",
        f"{num}{other_ring}",
        f"{prev1}{ring}",
        f"{next1}{ring}",
    ]
    tier_2 = [
        f"{prev1}{other_ring}",
        f"{next1}{other_ring}",
        f"{prev2}{ring}",
        f"{next2}{ring}",
    ]
    return (tier_0_1, tier_2)


def _extract_year_from_tags(audio_easy, raw_audio=None) -> str:
    year_str = ""
    try:
        if audio_easy and getattr(audio_easy, "tags", None):
            for tag_key in ("date", "year", "originaldate"):
                vals = audio_easy.tags.get(tag_key)
                if vals and str(vals[0]).strip():
                    m = re.search(r"(\d{4})", str(vals[0]).strip())
                    if m:
                        year_str = m.group(1)
                        break
    except Exception:
        pass

    if not year_str and raw_audio and getattr(raw_audio, "tags", None):
        try:
            for k, frame in raw_audio.tags.items():
                ks = str(k).upper()
                if ks in ("TDRC", "TYER", "TDOR", "DATE", "YEAR"):
                    txt = str(getattr(frame, "text", frame))
                    m = re.search(r"(\d{4})", txt)
                    if m:
                        year_str = m.group(1)
                        break
        except Exception:
            pass
    return year_str


def read_tags_readonly(path: Path) -> dict:
    """Strictly read-only ID3/Vorbis/RIFF tag extraction without touching audio waveforms or timestamps."""
    artist = ""
    album_artist = ""
    album = ""
    title = path.stem
    track_no = 9999
    duration = 0.0
    year = ""

    try:
        audio_easy = MutagenFile(path, easy=True)
        if audio_easy:
            if getattr(audio_easy, "info", None) and getattr(audio_easy.info, "length", None):
                duration = float(audio_easy.info.length)
            if audio_easy.tags:
                trk_artist = (audio_easy.tags.get("artist") or [""])[0].strip()
                alb_artist = (audio_easy.tags.get("albumartist") or [""])[0].strip()
                artist = trk_artist or alb_artist
                album_artist = alb_artist or trk_artist
                album = (audio_easy.tags.get("album") or [""])[0].strip()
                raw_title = (audio_easy.tags.get("title") or [""])[0].strip()
                if raw_title:
                    title = raw_title
                raw_trk = (audio_easy.tags.get("tracknumber") or [""])[0].strip()
                if raw_trk:
                    m = re.match(r"^(\d+)", raw_trk)
                    if m:
                        track_no = int(m.group(1))
            year = _extract_year_from_tags(audio_easy, None)
        if not year:
            raw_audio = MutagenFile(path)
            year = _extract_year_from_tags(None, raw_audio)
    except Exception:
        pass

    if not artist:
        artist = path.parent.parent.name if path.parent.parent != path.parent else "Unknown Artist"
    if not album_artist:
        album_artist = artist
    if not album:
        album = path.parent.name

    return {
        "artist": artist or "Unknown Artist",
        "album_artist": album_artist or artist or "Unknown Artist",
        "album": album or path.parent.name,
        "title": title or path.stem,
        "track_no": track_no,
        "duration": duration,
        "year": year,
    }


def extract_cover_bytes_readonly(album_dir: Path, track_paths: list) -> bytes | None:
    """Reads cover art bytes strictly read-only from folder artwork or embedded tags."""
    try:
        for entry in album_dir.iterdir():
            if entry.is_file() and entry.name.lower() in COVER_FILENAMES:
                return entry.read_bytes()
    except Exception:
        pass

    for tp in track_paths[:3]:
        try:
            raw_audio = MutagenFile(tp)
            if not raw_audio:
                continue
            pics = getattr(raw_audio, "pictures", None)
            if pics:
                return pics[0].data
            tags = getattr(raw_audio, "tags", None)
            if tags:
                for key in tags.keys():
                    if str(key).startswith(("APIC", "PIC")):
                        frame = tags[key]
                        if hasattr(frame, "data") and frame.data:
                            return frame.data
        except Exception:
            continue
    return None


def extract_cover_to_disk_cache(album_dir: Path, track_paths: list, thumb_path: Path) -> bool:
    """Extracts album art read-only and writes a small cached JPEG thumbnail to AppData."""
    if thumb_path.exists():
        return True

    img_bytes = None
    try:
        for entry in album_dir.iterdir():
            if entry.is_file() and entry.name.lower() in COVER_FILENAMES:
                img_bytes = entry.read_bytes()
                break
    except Exception:
        pass

    if not img_bytes:
        for tp in track_paths[:3]:
            try:
                raw_audio = MutagenFile(tp)
                if not raw_audio:
                    continue
                pics = getattr(raw_audio, "pictures", None)
                if pics:
                    img_bytes = pics[0].data
                    break
                tags = getattr(raw_audio, "tags", None)
                if tags:
                    for key in tags.keys():
                        if str(key).startswith(("APIC", "PIC")):
                            frame = tags[key]
                            if hasattr(frame, "data") and frame.data:
                                img_bytes = frame.data
                                break
                if img_bytes:
                    break
            except Exception:
                continue

    if not img_bytes:
        return False

    try:
        pil_img = Image.open(BytesIO(img_bytes)).convert("RGB")
        pil_img = pil_img.resize((DETAIL_COVER_SIZE, DETAIL_COVER_SIZE), Image.Resampling.LANCZOS)
        thumb_path.parent.mkdir(parents=True, exist_ok=True)
        pil_img.save(thumb_path, format="JPEG", quality=85)
        return True
    except Exception:
        return False


def fetch_album_art_bytes_from_web(artist: str, album: str) -> bytes | None:
    """Queries iTunes Search API and MusicBrainz / Cover Art Archive for album cover bytes."""
    clean_artist = (artist or "").strip()
    clean_album = (album or "").strip()
    if clean_artist.lower() in ("", "unknown artist"):
        clean_artist = ""
    if not clean_album and not clean_artist:
        return None

    headers = {"User-Agent": "RockyFotesenCrateDigger/1.0 (desktop-music-organizer)"}

    try:
        term = quote(f"{clean_artist} {clean_album}".strip())
        url = f"https://itunes.apple.com/search?term={term}&entity=album&limit=5"
        req = Request(url, headers=headers)
        with urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
        results = payload.get("results") or []
        for item in results:
            art_url = item.get("artworkUrl100") or item.get("artworkUrl60") or ""
            if art_url:
                hi_url = art_url.replace("100x100bb", "600x600bb").replace("60x60bb", "600x600bb")
                img_req = Request(hi_url, headers=headers)
                with urlopen(img_req, timeout=10) as img_resp:
                    raw = img_resp.read()
                test_img = Image.open(BytesIO(raw))
                test_img.verify()
                return raw
    except Exception:
        pass

    try:
        parts = []
        if clean_album:
            parts.append(f'release:"{clean_album.replace(chr(34), chr(39))}"')
        if clean_artist:
            parts.append(f'artist:"{clean_artist.replace(chr(34), chr(39))}"')
        mb_query = quote(" AND ".join(parts))
        mb_url = f"https://musicbrainz.org/ws/2/release/?query={mb_query}&fmt=json&limit=4"
        req = Request(mb_url, headers=headers)
        with urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        for rel in data.get("releases") or []:
            mbid = rel.get("id")
            if not mbid:
                continue
            caa_url = f"https://coverartarchive.org/release/{mbid}/front-500"
            caa_req = Request(caa_url, headers=headers)
            try:
                with urlopen(caa_req, timeout=10) as caa_resp:
                    raw = caa_resp.read()
                test_img = Image.open(BytesIO(raw))
                test_img.verify()
                return raw
            except Exception:
                continue
    except Exception:
        pass

    return None


def fetch_album_year_from_musicbrainz(artist: str, album: str) -> str:
    """Queries MusicBrainz release search API for a 4-digit release year."""
    clean_artist = (artist or "").strip()
    clean_album = (album or "").strip()
    if clean_artist.lower() in ("", "unknown artist"):
        clean_artist = ""
    if clean_album.lower() in ("", "unknown album"):
        clean_album = ""
    if not clean_album and not clean_artist:
        return ""

    headers = {"User-Agent": "RockyFotesenCrateDigger/1.0 (desktop-music-organizer)"}
    parts = []
    if clean_album:
        parts.append(f'release:"{clean_album.replace(chr(34), chr(39))}"')
    if clean_artist:
        parts.append(f'artist:"{clean_artist.replace(chr(34), chr(39))}"')
    mb_query = quote(" AND ".join(parts))
    mb_url = f"https://musicbrainz.org/ws/2/release/?query={mb_query}&fmt=json&limit=5"

    try:
        req = Request(mb_url, headers=headers)
        with urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        years = []
        for rel in data.get("releases") or []:
            for field_name in ("date", "first-release-date"):
                raw_val = str(rel.get(field_name) or "").strip()
                m = re.search(r"(\d{4})", raw_val)
                if m:
                    yr = int(m.group(1))
                    if 1900 <= yr <= 2099:
                        years.append(yr)
                        break
        if years:
            return str(min(years))
    except Exception:
        pass
    return ""


_MODULE_CORNER_MASK_CACHE = OrderedDict()


def _get_rounded_corner_mask_and_bg(w: int, h: int, radius: int, bg_hex: str | None = None):
    r = min(int(radius), w // 2, h // 2)
    key = (w, h, r, (bg_hex or "").strip().upper())
    if key in _MODULE_CORNER_MASK_CACHE:
        _MODULE_CORNER_MASK_CACHE.move_to_end(key)
        return _MODULE_CORNER_MASK_CACHE[key]

    scale = 2
    sw, sh, sr = w * scale, h * scale, r * scale
    mask = Image.new("L", (sw, sh), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0, 0, sw - 1, sh - 1], radius=sr, fill=255)
    mask_aa = mask.resize((w, h), Image.Resampling.BILINEAR)

    bg_rgb_img = None
    if bg_hex:
        bh = bg_hex.strip().lstrip("#")
        if len(bh) == 6:
            bg_rgb = tuple(int(bh[i:i+2], 16) for i in (0, 2, 4))
            bg_rgb_img = Image.new("RGB", (w, h), bg_rgb)

    entry = (mask_aa, bg_rgb_img)
    _MODULE_CORNER_MASK_CACHE[key] = entry
    if len(_MODULE_CORNER_MASK_CACHE) > 64:
        _MODULE_CORNER_MASK_CACHE.popitem(last=False)
    return entry


def _apply_rounded_corners_to_pil(pil_img: Image.Image, radius: int, bg_hex: str | None = None) -> Image.Image:
    """Applies cached anti-aliased rounded corners to a PIL cover image."""
    w, h = pil_img.size
    if w <= 2 or h <= 2 or radius <= 0:
        return pil_img
    mask_aa, bg_rgb_img = _get_rounded_corner_mask_and_bg(w, h, radius, bg_hex=bg_hex)
    if bg_rgb_img is not None:
        return Image.composite(pil_img.convert("RGB"), bg_rgb_img, mask_aa)
    rgba = pil_img.convert("RGBA")
    rgba.putalpha(mask_aa)
    return rgba


def make_placeholder_pil(title: str, size: int) -> Image.Image:
    """Clean, anti-aliased placeholder with a centered orange dot only."""
    sz = max(8, int(size))
    scale = 4
    hi_sz = sz * scale
    bg_hex = (THEME.get("bg_card_alt") or THEME.get("bg_card") or "#16111A").lstrip("#")
    bg_rgb = tuple(int(bg_hex[i : i + 2], 16) for i in (0, 2, 4)) if len(bg_hex) == 6 else (22, 17, 26)
    amb_hex = (THEME.get("accent_amber") or "#F59E0B").lstrip("#")
    amb_rgb = tuple(int(amb_hex[i : i + 2], 16) for i in (0, 2, 4)) if len(amb_hex) == 6 else (245, 158, 11)

    hi_img = Image.new("RGB", (hi_sz, hi_sz), color=bg_rgb)
    draw = ImageDraw.Draw(hi_img)
    cx, cy = hi_sz * 0.5, hi_sz * 0.5
    dot_r = max(2.0 * scale, hi_sz * 0.065)
    draw.ellipse([cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r], fill=amb_rgb)

    smooth_img = hi_img.resize((sz, sz), Image.Resampling.LANCZOS)
    rad = max(5, int(round(sz * 0.11)))
    return _apply_rounded_corners_to_pil(smooth_img, radius=rad, bg_hex=THEME["bg_card"])


def apply_dj_eq_full_buffer(
    pcm_stereo_f32: np.ndarray,
    sr: int,
    bass_db: float,
    mid_db: float,
    treble_db: float,
) -> np.ndarray:
    """Applies the 3-band DJ EQ (BASS <=200Hz, MID, TREBLE >=5000Hz) cleanly across the buffer."""
    if pcm_stereo_f32 is None or len(pcm_stereo_f32) == 0:
        return pcm_stereo_f32

    if abs(bass_db) < 0.05 and abs(mid_db) < 0.05 and abs(treble_db) < 0.05:
        return pcm_stereo_f32

    n_samples = len(pcm_stereo_f32)
    n_fft = 1 << int(math.ceil(math.log2(max(2, n_samples))))
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / float(sr))
    gain_curve_db = np.zeros_like(freqs, dtype=np.float32)

    if abs(bass_db) > 0.05:
        bass_mask = np.ones_like(freqs, dtype=np.float32)
        roll_zone = (freqs > 200.0) & (freqs < 260.0)
        bass_mask[freqs >= 260.0] = 0.0
        bass_mask[roll_zone] = 0.5 * (1.0 + np.cos(np.pi * (freqs[roll_zone] - 200.0) / 60.0))
        gain_curve_db += float(bass_db) * bass_mask

    if abs(treble_db) > 0.05:
        treble_mask = np.ones_like(freqs, dtype=np.float32)
        rise_zone = (freqs > 4400.0) & (freqs < 5000.0)
        treble_mask[freqs <= 4400.0] = 0.0
        treble_mask[rise_zone] = 0.5 * (1.0 - np.cos(np.pi * (freqs[rise_zone] - 4400.0) / 600.0))
        gain_curve_db += float(treble_db) * treble_mask

    if abs(mid_db) > 0.05:
        mid_mask = np.zeros_like(freqs, dtype=np.float32)
        in_mid = (freqs >= 200.0) & (freqs <= 5000.0)
        mid_mask[in_mid] = 1.0
        in_low = (freqs > 140.0) & (freqs < 200.0)
        mid_mask[in_low] = 0.5 * (1.0 - np.cos(np.pi * (freqs[in_low] - 140.0) / 60.0))
        in_high = (freqs > 5000.0) & (freqs < 6200.0)
        mid_mask[in_high] = 0.5 * (1.0 + np.cos(np.pi * (freqs[in_high] - 5000.0) / 1200.0))
        gain_curve_db += float(mid_db) * mid_mask

    if np.max(np.abs(gain_curve_db)) < 0.05:
        return pcm_stereo_f32

    gain_curve_db = np.clip(gain_curve_db, -24.0, 12.0)
    lin_gain = (10.0 ** (gain_curve_db / 20.0)).astype(np.float32)

    out = np.empty_like(pcm_stereo_f32, dtype=np.float32)
    for ch in range(pcm_stereo_f32.shape[1]):
        spec = np.fft.rfft(pcm_stereo_f32[:, ch], n=n_fft)
        shaped = np.fft.irfft(spec * lin_gain, n=n_fft)[:n_samples]
        out[:, ch] = shaped

    return np.clip(out, -1.0, 1.0)



def _waveform_cache_file_path(file_path: str, num_bins: int, trim_silence: bool) -> Path:
    norm_p = os.path.normpath(file_path)
    try:
        st = os.stat(norm_p)
        sig = f"{norm_p.lower()}|{int(st.st_size)}|{int(st.st_mtime)}|{int(num_bins)}|{int(bool(trim_silence))}"
    except Exception:
        sig = f"{norm_p.lower()}|{int(num_bins)}|{int(bool(trim_silence))}"
    digest = hashlib.sha1(sig.encode("utf-8", errors="ignore")).hexdigest()[:20]
    wave_dir = Path(APP_DATA_DIR) / "waveforms"
    return wave_dir / f"{digest}.json"


def _load_cached_waveform_peaks(file_path: str, num_bins: int, trim_silence: bool) -> list[float] | None:
    try:
        wf_path = _waveform_cache_file_path(file_path, num_bins, trim_silence)
        if not wf_path.exists():
            return None
        with open(wf_path, "r", encoding="utf-8") as wf:
            payload = json.load(wf)
        peaks = payload.get("peaks") if isinstance(payload, dict) else None
        if isinstance(peaks, list) and len(peaks) == int(num_bins):
            return [float(x) for x in peaks]
    except Exception:
        pass
    return None


def _save_cached_waveform_peaks(file_path: str, num_bins: int, trim_silence: bool, peaks: list[float]):
    try:
        wf_path = _waveform_cache_file_path(file_path, num_bins, trim_silence)
        wf_path.parent.mkdir(parents=True, exist_ok=True)
        with open(wf_path, "w", encoding="utf-8") as wf:
            json.dump({"peaks": peaks}, wf)
    except Exception:
        pass


def decode_audio_for_deck_readonly(
    file_path: str,
    trim_silence: bool = True,
    num_bins: int = WAVEFORM_BINS,
    bass_db: float = 0.0,
    mid_db: float = 0.0,
    treble_db: float = 0.0,
) -> tuple[np.ndarray, np.ndarray, float, list[float]]:
    """
    Strictly read-only decoder for a single loaded track.
    Returns (raw_stereo_float32, shaped_stereo_int16_44100hz, effective_duration_sec, waveform_peaks).
    """
    import librosa
    import soundfile as sf

    pcm_stereo = None
    try:
        with sf.SoundFile(file_path, mode="r") as f:
            native_sr = f.samplerate
            data = f.read(dtype="float32", always_2d=True)
            if len(data) > 0:
                if data.shape[1] == 1:
                    data = np.repeat(data, 2, axis=1)
                elif data.shape[1] > 2:
                    data = data[:, :2]

                if native_sr != MIXER_SR:
                    left = librosa.resample(data[:, 0], orig_sr=native_sr, target_sr=MIXER_SR)
                    right = librosa.resample(data[:, 1], orig_sr=native_sr, target_sr=MIXER_SR)
                    min_len = min(len(left), len(right))
                    data = np.column_stack((left[:min_len], right[:min_len]))

                pcm_stereo = data.astype(np.float32)
    except Exception:
        y, _sr = librosa.load(file_path, sr=MIXER_SR, mono=False)
        if y is not None and y.size > 0:
            if y.ndim == 1:
                pcm_stereo = np.column_stack((y, y)).astype(np.float32)
            else:
                pcm_stereo = y[:2, :].T.astype(np.float32)

    if pcm_stereo is None or len(pcm_stereo) == 0:
        empty_f = np.zeros((MIXER_SR, 2), dtype=np.float32)
        empty_i = np.zeros((MIXER_SR, 2), dtype=np.int16)
        return empty_f, empty_i, 1.0, [0.1] * num_bins

    if trim_silence and len(pcm_stereo) > MIXER_SR * 4:
        mono_abs = np.mean(np.abs(pcm_stereo), axis=1)
        thresh = 0.005
        win = MIXER_SR // 20
        n_win = len(mono_abs) // win
        if n_win > 10:
            env = np.max(mono_abs[: n_win * win].reshape(n_win, win), axis=1)
            audible = np.where(env > thresh)[0]
            if len(audible) > 0:
                start_idx = max(0, (int(audible[0]) - 1) * win)
                end_idx = min(len(pcm_stereo), (int(audible[-1]) + 2) * win)
                if end_idx - start_idx > MIXER_SR * 2:
                    pcm_stereo = pcm_stereo[start_idx:end_idx]

    dur_sec = len(pcm_stereo) / float(MIXER_SR)

    cached_wave = _load_cached_waveform_peaks(file_path, num_bins=num_bins, trim_silence=trim_silence)
    if cached_wave is not None:
        wave_list = cached_wave
    else:
        mono_env = np.mean(np.abs(pcm_stereo), axis=1)
        chunks = np.array_split(mono_env, num_bins)
        peaks = [float(np.percentile(ch, 90)) if len(ch) > 0 else 0.05 for ch in chunks]
        arr = np.array(peaks, dtype=np.float32)
        max_v = float(np.max(arr)) if len(arr) > 0 else 1.0
        if max_v > 1e-6:
            arr = arr / max_v
        arr = np.clip(arr, 0.05, 1.0)
        wave_list = [round(float(x), 3) for x in arr]
        _save_cached_waveform_peaks(file_path, num_bins=num_bins, trim_silence=trim_silence, peaks=wave_list)

    shaped_f32 = apply_dj_eq_full_buffer(
        pcm_stereo,
        sr=MIXER_SR,
        bass_db=bass_db,
        mid_db=mid_db,
        treble_db=treble_db,
    )
    pcm_int16 = np.clip(shaped_f32 * 32767.0, -32768, 32767).astype(np.int16)
    return pcm_stereo, np.ascontiguousarray(pcm_int16), dur_sec, wave_list


# --- Top-Level Multi-Core Worker Function (Must be picklable for ProcessPoolExecutor) ---
def _dsp_worker_analyze_single(task: tuple) -> tuple:
    """
    Runs in a separate CPU process ONLY when user explicitly presses Analyze.
    Strictly read-only: opens audio file for decoding only, never writes tags or modifies file.
    """
    track_id, path_str, duration = task
    try:
        import warnings
        warnings.filterwarnings("ignore")
        import librosa
        import soundfile as sf

        offset = 25.0 if duration and duration > 65.0 else 0.0
        slice_dur = 30.0

        y = None
        sr = 22050
        try:
            with sf.SoundFile(path_str, mode="r") as f:
                native_sr = f.samplerate
                start_frame = min(int(offset * native_sr), max(0, len(f) - 1))
                frames_to_read = int(slice_dur * native_sr)
                f.seek(start_frame)
                data = f.read(frames=frames_to_read, dtype="float32", always_2d=True)
                if len(data) > 0:
                    mono = np.mean(data, axis=1)
                    if native_sr != sr:
                        y = librosa.resample(mono, orig_sr=native_sr, target_sr=sr)
                    else:
                        y = mono
        except Exception:
            y, sr = librosa.load(path_str, sr=22050, mono=True, offset=offset, duration=slice_dur)

        if y is None or len(y) < sr * 2:
            return (track_id, 0.0, "ERR", "—", 999)

        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        bpm = round(float(np.atleast_1d(tempo)[0]), 1)

        chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
        profile = np.mean(chroma, axis=1)

        maj_weights = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
        min_weights = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

        best_score = -2.0
        best_pitch = 0
        best_mode = "major"

        if profile is None or len(profile) < 12 or float(np.std(profile)) < 1e-8:
            return (track_id, bpm, "—", "—", 999)

        for shift in range(12):
            rolled = np.roll(profile, -shift)
            maj_score = float(np.corrcoef(rolled, maj_weights)[0, 1])
            min_score = float(np.corrcoef(rolled, min_weights)[0, 1])
            if maj_score > best_score:
                best_score = maj_score
                best_pitch = shift
                best_mode = "major"
            if min_score > best_score:
                best_score = min_score
                best_pitch = shift
                best_mode = "minor"

        key_label = f"{NOTE_NAMES[best_pitch]} {'maj' if best_mode == 'major' else 'min'}"
        camelot = CAMELOT_MAP.get((best_pitch, best_mode), "—")
        rank = camelot_rank(camelot)
        return (track_id, bpm, key_label, camelot, rank)
    except Exception:
        return (track_id, 0.0, "ERR", "—", 999)


class LibraryDatabase:
    """SQLite backend in AppData capable of handling 5,000+ albums / 70,000+ tracks instantaneously."""

    def __init__(self, db_path: str):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._init_schema()

    def connect(self):
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA cache_size=-32000;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self):
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS root_folders (
                    path TEXT PRIMARY KEY,
                    label TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS albums (
                    album_dir TEXT PRIMARY KEY,
                    root_folder TEXT NOT NULL,
                    folder_name TEXT NOT NULL,
                    title TEXT NOT NULL,
                    artist TEXT NOT NULL,
                    year TEXT NOT NULL DEFAULT '',
                    track_count INTEGER NOT NULL DEFAULT 0,
                    thumb_path TEXT
                );

                CREATE TABLE IF NOT EXISTS tracks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT UNIQUE NOT NULL,
                    root_folder TEXT NOT NULL,
                    album_dir TEXT NOT NULL,
                    file_size INTEGER NOT NULL,
                    mtime INTEGER NOT NULL,
                    format TEXT NOT NULL,
                    artist TEXT NOT NULL,
                    album TEXT NOT NULL,
                    title TEXT NOT NULL,
                    track_no INTEGER NOT NULL DEFAULT 9999,
                    duration REAL NOT NULL DEFAULT 0.0,
                    bpm REAL NOT NULL DEFAULT 0.0,
                    musical_key TEXT NOT NULL DEFAULT '—',
                    camelot TEXT NOT NULL DEFAULT '—',
                    camelot_rank INTEGER NOT NULL DEFAULT 999
                );

                CREATE TABLE IF NOT EXISTS playlists (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL
                );

                CREATE TABLE IF NOT EXISTS playlist_tracks (
                    playlist_id INTEGER NOT NULL,
                    track_id INTEGER NOT NULL,
                    position INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (playlist_id, track_id),
                    FOREIGN KEY (playlist_id) REFERENCES playlists(id) ON DELETE CASCADE,
                    FOREIGN KEY (track_id) REFERENCES tracks(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_tracks_album_dir ON tracks(album_dir);
                CREATE INDEX IF NOT EXISTS idx_tracks_root ON tracks(root_folder);
                CREATE INDEX IF NOT EXISTS idx_tracks_camelot ON tracks(camelot_rank, bpm);
                CREATE INDEX IF NOT EXISTS idx_tracks_camelot_str ON tracks(camelot);
                CREATE INDEX IF NOT EXISTS idx_tracks_bpm ON tracks(bpm);
                CREATE INDEX IF NOT EXISTS idx_tracks_artist ON tracks(artist);
                CREATE INDEX IF NOT EXISTS idx_tracks_title ON tracks(title);
                CREATE INDEX IF NOT EXISTS idx_tracks_album ON tracks(album);
                CREATE INDEX IF NOT EXISTS idx_albums_root ON albums(root_folder);
                CREATE INDEX IF NOT EXISTS idx_albums_artist_title ON albums(artist, title);
                CREATE INDEX IF NOT EXISTS idx_playlist_tracks_pid ON playlist_tracks(playlist_id, position);
                """
            )
            cols = [r["name"] for r in conn.execute("PRAGMA table_info(albums)").fetchall()]
            if "year" not in cols:
                conn.execute("ALTER TABLE albums ADD COLUMN year TEXT NOT NULL DEFAULT ''")


class DualDeckDJEngine:
    """
    Two-deck read-only DJ playback engine (Deck A & Deck B) supporting seamless equal-power
    crossfading, zero-delay live DJ EQ updates, and sample-accurate waveform seeking.
    """

    def __init__(self):
        self.ready = False
        self.master_volume = 0.85
        self.crossfade_seconds = 4.0

        self.active_deck_idx = 0
        self.decks = [
            {
                "raw_pcm": None,
                "pcm": None,
                "sound": None,
                "channel": None,
                "path": None,
                "duration": 0.0,
                "offset": 0.0,
                "start_wall": 0.0,
            },
            {
                "raw_pcm": None,
                "pcm": None,
                "sound": None,
                "channel": None,
                "path": None,
                "duration": 0.0,
                "offset": 0.0,
                "start_wall": 0.0,
            },
        ]
        self.is_playing = False
        self.is_paused = False

        self.is_crossfading = False
        self._xfade_start_wall = 0.0
        self._xfade_duration = 0.0
        self._xfade_from_deck = None
        self._xfade_to_deck = None

        if HAS_PYGAME:
            try:
                pygame.mixer.init(frequency=MIXER_SR, size=-16, channels=2, buffer=2048)
                pygame.mixer.set_num_channels(4)
                self.decks[0]["channel"] = pygame.mixer.Channel(0)
                self.decks[1]["channel"] = pygame.mixer.Channel(1)
                self.ready = True
            except Exception:
                self.ready = False

    @property
    def current_path(self) -> str | None:
        return self.decks[self.active_deck_idx]["path"]

    @property
    def duration(self) -> float:
        return self.decks[self.active_deck_idx]["duration"]

    def _clear_deck(self, idx: int):
        d = self.decks[idx]
        if d["channel"]:
            try:
                d["channel"].stop()
            except Exception:
                pass
        d["sound"] = None
        d["raw_pcm"] = None
        d["pcm"] = None
        d["path"] = None
        d["duration"] = 0.0
        d["offset"] = 0.0
        d["start_wall"] = 0.0

    def load_and_play_pcm(
        self,
        file_path: str,
        raw_pcm_f32: np.ndarray,
        pcm_int16: np.ndarray,
        duration_sec: float,
        crossfade: bool = True,
        start_sec: float = 0.0,
    ):
        if not self.ready:
            return

        has_active_track = (
            self.current_path is not None
            and (self.is_playing or self.is_crossfading)
            and not self.is_paused
        )
        do_xfade = bool(
            self.crossfade_seconds > 0.5
            and bool(crossfade)
            and has_active_track
        )

        if not do_xfade:
            self.is_crossfading = False
            self._clear_deck(0)
            self._clear_deck(1)
            target_idx = 0
        else:
            outgoing_idx = self.active_deck_idx
            target_idx = 1 - outgoing_idx
            self._clear_deck(target_idx)

        d = self.decks[target_idx]
        d["raw_pcm"] = raw_pcm_f32
        d["pcm"] = pcm_int16
        d["path"] = file_path
        d["duration"] = duration_sec

        start_frame = int(max(0.0, start_sec) * MIXER_SR)
        sliced_pcm = pcm_int16[start_frame:] if start_frame < len(pcm_int16) else pcm_int16[-MIXER_SR:]
        snd = pygame.sndarray.make_sound(sliced_pcm)
        d["sound"] = snd
        d["offset"] = start_sec
        d["start_wall"] = time.monotonic()

        if do_xfade:
            for other_i in (0, 1):
                if other_i not in (outgoing_idx, target_idx):
                    self._clear_deck(other_i)
            d["channel"].set_volume(0.0)
            d["channel"].play(snd)
            self.active_deck_idx = target_idx
            self.is_crossfading = True
            self._xfade_start_wall = time.monotonic()
            self._xfade_duration = min(self.crossfade_seconds, max(0.8, duration_sec * 0.5))
            self._xfade_from_deck = outgoing_idx
            self._xfade_to_deck = target_idx
        else:
            d["channel"].set_volume(self.master_volume)
            d["channel"].play(snd)
            self.active_deck_idx = target_idx

        self.is_playing = True
        self.is_paused = False

    def apply_live_dj_eq_instant(self, bass_db: float, mid_db: float, treble_db: float):
        """Immediately applies 3-band DJ EQ to the active deck with zero debounce delay."""
        if not self.ready:
            return
        d = self.decks[self.active_deck_idx]
        if d["raw_pcm"] is None or not d["path"]:
            return

        cur_pos = self.get_position()
        was_paused = self.is_paused
        shaped_f32 = apply_dj_eq_full_buffer(
            d["raw_pcm"],
            sr=MIXER_SR,
            bass_db=bass_db,
            mid_db=mid_db,
            treble_db=treble_db,
        )
        new_int16 = np.ascontiguousarray(np.clip(shaped_f32 * 32767.0, -32768, 32767).astype(np.int16))
        d["pcm"] = new_int16

        start_frame = int(max(0.0, cur_pos) * MIXER_SR)
        sliced_pcm = new_int16[start_frame:] if start_frame < len(new_int16) else new_int16[-MIXER_SR:]
        d["channel"].stop()
        snd = pygame.sndarray.make_sound(sliced_pcm)
        d["sound"] = snd
        d["offset"] = cur_pos
        d["start_wall"] = time.monotonic()
        d["channel"].set_volume(self.master_volume)
        d["channel"].play(snd)
        self.is_playing = True
        self.is_paused = False
        if was_paused:
            self.toggle_pause()

    def update_crossfade(self):
        if not self.is_crossfading or not self.ready:
            return
        elapsed = time.monotonic() - self._xfade_start_wall
        t = max(0.0, min(1.0, elapsed / max(0.1, self._xfade_duration)))

        fade_out = math.cos(t * math.pi * 0.5) * self.master_volume
        fade_in = math.sin(t * math.pi * 0.5) * self.master_volume

        from_d = self.decks[self._xfade_from_deck]
        to_d = self.decks[self._xfade_to_deck]

        if from_d["channel"]:
            from_d["channel"].set_volume(fade_out)
        if to_d["channel"]:
            to_d["channel"].set_volume(fade_in)

        if t >= 1.0:
            self.is_crossfading = False
            self._clear_deck(self._xfade_from_deck)
            self._xfade_from_deck = None
            self._xfade_to_deck = None

    def seek(self, target_sec: float):
        if not self.ready:
            return
        d = self.decks[self.active_deck_idx]
        if d["pcm"] is None or not d["path"]:
            return

        if self.is_crossfading and self._xfade_from_deck is not None:
            self._clear_deck(self._xfade_from_deck)
            self.is_crossfading = False

        was_paused = self.is_paused
        clamped = max(0.0, min(float(target_sec), max(0.0, d["duration"] - 0.1)))
        start_frame = int(clamped * MIXER_SR)
        sliced_pcm = d["pcm"][start_frame:] if start_frame < len(d["pcm"]) else d["pcm"][-MIXER_SR:]

        d["channel"].stop()
        snd = pygame.sndarray.make_sound(sliced_pcm)
        d["sound"] = snd
        d["offset"] = clamped
        d["start_wall"] = time.monotonic()
        d["channel"].set_volume(self.master_volume)
        d["channel"].play(snd)

        self.is_playing = True
        self.is_paused = False
        if was_paused:
            self.toggle_pause()

    def toggle_pause(self):
        if not self.ready or not self.current_path:
            return
        if self.is_paused:
            for d in self.decks:
                if d["channel"] and d["path"]:
                    d["channel"].unpause()
                    d["start_wall"] = time.monotonic()
            if self.is_crossfading:
                self._xfade_start_wall = time.monotonic()
            self.is_paused = False
            self.is_playing = True
        elif self.is_playing:
            for d in self.decks:
                if d["channel"] and d["path"]:
                    d["offset"] = d["offset"] + (time.monotonic() - d["start_wall"])
                    d["channel"].pause()
            self.is_paused = True
            self.is_playing = False

    def stop(self):
        self.is_crossfading = False
        self._clear_deck(0)
        self._clear_deck(1)
        self.is_playing = False
        self.is_paused = False

    def set_volume(self, vol_0_to_1: float):
        self.master_volume = max(0.0, min(1.0, float(vol_0_to_1)))
        if not self.ready:
            return
        if self.is_crossfading:
            self.update_crossfade()
        else:
            d = self.decks[self.active_deck_idx]
            if d["channel"] and d["path"]:
                d["channel"].set_volume(self.master_volume)

    def get_position(self) -> float:
        d = self.decks[self.active_deck_idx]
        if not d["path"]:
            return 0.0
        if self.is_paused:
            return d["offset"]
        if self.is_playing:
            elapsed = d["offset"] + (time.monotonic() - d["start_wall"])
            if d["duration"] > 0 and elapsed >= d["duration"]:
                self.is_playing = False
                return d["duration"]
            return elapsed
        return 0.0


class CrateDiggerApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("Rocky Fotesen // Crate Digger — Audio Crate Organizer")
        self.geometry("1520x900")
        self.minsize(1240, 740)
        ctk.set_appearance_mode("dark")
        self.configure(fg_color=THEME["bg_app"])
        if hasattr(self, "_transport_icon_cache"):
            delattr(self, "_transport_icon_cache")

        os.makedirs(THUMBS_DIR, exist_ok=True)
        self.db = LibraryDatabase(DB_FILE)
        self.player = DualDeckDJEngine()
        self._read_conn = self.db.connect()


        # Navigation & Sort State
        self.view_mode = "ALBUMS"
        self.selected_root_filter = "ALL"
        self.expanded_folder_nodes = set()
        self.active_album_dir = None
        self.active_artist_name = ""
        self.active_playlist_id = None
        self.active_playlist_name = ""
        self._nav_history = []
        self.sort_col = "album"
        self.sort_asc = True

        # Playback Modes: "SEQ", "SHUFFLE", "HARMONIC"
        self.play_mode = "SEQ"
        self.play_history = []
        self.played_track_ids_session = set()
        self._auto_xfade_triggered_for = None
        self._deck_load_seq = 0

        # Background Standby Pre-Buffer
        self._standby_lock = threading.Lock()
        self._standby_ready = None
        self._standby_seq = 0

        # Currently Loaded/Playing Track Reference
        self.current_playing_track = None
        self.current_waveform_peaks = []
        self._wave_hover_x = None
        self._fs_wave_hover_x = None

        # Movable & Resizable Column Layout State
        self.col_order = ["fav", "artist", "title", "album", "key", "key_diff", "bpm", "time", "format"]
        self.col_widths = {
            "fav": 46,
            "artist": 215,
            "title": 250,
            "album": 220,
            "key": 134,
            "key_diff": 115,
            "bpm": 70,
            "time": 64,
            "format": 56,
        }
        self.col_min_widths = {
            "fav": 38,
            "artist": 85,
            "title": 95,
            "album": 85,
            "key": 92,
            "key_diff": 80,
            "bpm": 52,
            "time": 48,
            "format": 44,
        }
        self._load_ui_prefs()

        self._resizing_col = None
        self._resize_start_x = 0
        self._resize_start_w = 0

        self._drag_candidate_col = None
        self._drag_start_x = 0
        self._dragging_col = None
        self._drag_cursor_x = 0
        self._drag_drop_index = None
        self._v_scrollbar_hovered = False
        self._v_scrollbar_scrollable = False
        self._v_scrollbar_hide_after_id = None

        self._hovered_row_idx = -1
        self._hovered_link_cell = None  # (row_idx, col_key) when hovering artist or album link
        self._hovered_row_thumb_idx = -1
        self._row_thumb_fade_idx = -1
        self._row_thumb_fade_level = 0
        self._row_thumb_fade_after_id = None
        self._row_thumb_fade_tk = None
        self._context_target_track = None

        self.virtual_offset = 0
        self.virtual_total_items = 0
        self._ram_window_start = 0
        self._ram_window_rows = []
        self.visible_track_rows = []
        self.visible_album_rows = []
        self.selected_track_ids = set()

        self._pending_scroll_redraw = False
        self._track_scroll_px = 0.0
        self._track_target_scroll_px = 0.0
        self._track_scroll_anim_after_id = None
        self._scroll_x_offset = 0

        self.active_queue = []
        self.active_queue_index = -1

        self._ctk_thumb_lru = OrderedDict()
        self._tk_grid_thumb_lru = OrderedDict()
        self._tk_row_thumb_lru = OrderedDict()
        self._tk_grid_placeholder_thumb = None
        self._plex_all_albums = []
        self._plex_card_items = []
        self._plex_cols = 4
        self._plex_last_cols = 0
        self._plex_scroll_after_id = None
        self._plex_target_frac = None
        self._plex_scroll_anim_after_id = None
        self._album_resize_after_id = None
        self._pending_album_size = None
        self._text_wrap_cache = OrderedDict()
        self._corner_mask_cache = OrderedDict()
        self._thumb_decode_lock = threading.Lock()
        self._thumb_decode_gen = 0
        self._thumb_inflight = set()
        self._album_settle_after_id = None
        self._plex_scroll_settle_after_id = None
        self.session_history_entries = []
        self.session_notes_map = {}
        self._session_notes_file = os.path.join(APP_DATA_DIR, "session_notes.json")
        self._load_session_notes()
        self.selected_era_filter = "ALL"
        self._next_up_candidates = []
        self._next_up_for_track_id = None
        self.unanalyzed_only_filter = False
        self._track_ratings_map = {}
        self._favorite_paths_set = set()
        self._tk_row_placeholder_thumb = None
        self.show_track_thumbnails = True
        self._art_fetch_running = False
        self._cancel_art_fetch = False
        self._ctk_detail_image = None
        self._ctk_now_playing_image = None
        self._ctk_fullscreen_image = None
        self._placeholder_ctk_thumb = None
        self.is_now_playing_fullscreen = False
        self._prev_window_fullscreen = False

        self._player_minimized = False
        self._sidebar_minimized = False
        self._sidebar_expanded_width = 310
        self._sidebar_mini_width = 22
        self._font_size_delta = 0
        self._scan_running = False
        self._cancel_scan = False
        self._auto_watch_running = False
        self._auto_watch_enabled = True
        self._auto_watch_after_id = None
        self._auto_watch_pending_sigs = {}
        self._fs_event_lock = threading.Lock()
        self._fs_dirty_dirs = set()
        self._fs_debounce_after_id = None
        self._fs_watcher_threads = []
        self._fs_watcher_handles = []
        self._year_lookup_running = False
        self._year_cache_mem = None
        self._analysis_running = False
        self._cancel_analysis = False
        self._active_analysis_pool = None
        self._active_analysis_pids = set()
        self._analysis_pool_lock = threading.Lock()
        self._search_after_id = None

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.build_ui()
        self._bind_wheel_to_scrollable(self.folders_scroll)
        self._bind_wheel_to_scrollable(self.playlists_scroll)
        self.refresh_sidebar_folders()
        self.refresh_sidebar_playlists()
        self._restart_os_folder_watchers()
        self.sync_cache_thumbnails_on_startup()
        self.sync_cache_analysis_on_startup()
        self.sync_cache_years_on_startup()
        self._load_ratings_and_favorites()
        self._refresh_favorites_nav_label()
        self._sync_now_playing_rating_and_fav(None)
        self.reload_current_view(reset_offset=True)
        self.after(600, self.start_missing_years_lookup)
        self._schedule_blurred_backdrop_update()
        self._start_os_folder_watchers()
        self.after(80, self._poll_playback_ui)

    def _load_ui_prefs(self):
        if not os.path.exists(UI_PREFS_FILE):
            return
        try:
            with open(UI_PREFS_FILE, "r", encoding="utf-8") as f:
                prefs = json.load(f)
            saved_order = prefs.get("col_order")
            if isinstance(saved_order, list):
                valid = [c for c in saved_order if c in self.col_widths]
                for c in self.col_order:
                    if c not in valid:
                        valid.append(c)
                if "fav" not in valid:
                    valid = ["fav"] + valid
                if len(valid) == len(self.col_order):
                    self.col_order = valid
            saved_widths = prefs.get("col_widths")
            if isinstance(saved_widths, dict):
                for ck, w in saved_widths.items():
                    if ck in self.col_widths and isinstance(w, (int, float)):
                        self.col_widths[ck] = max(self.col_min_widths[ck], int(w))
        except Exception:
            pass

    def _save_ui_prefs(self):
        try:
            os.makedirs(APP_DATA_DIR, exist_ok=True)
            with open(UI_PREFS_FILE, "w", encoding="utf-8") as f:
                json.dump({"col_order": self.col_order, "col_widths": self.col_widths}, f, indent=2)
        except Exception:
            pass

    def _terminate_analysis_workers(self, graceful_wait_sec: float = 0.35):
        self._cancel_analysis = True
        with self._analysis_pool_lock:
            pool = self._active_analysis_pool
            pids = set(self._active_analysis_pids)
            self._active_analysis_pool = None
            self._active_analysis_pids.clear()

        if pool is not None:
            try:
                pool.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass
            procs = list(getattr(pool, "_processes", {}).values()) if hasattr(pool, "_processes") else []
            for pr in procs:
                try:
                    if pr.pid:
                        pids.add(int(pr.pid))
                    if pr.is_alive():
                        pr.terminate()
                except Exception:
                    pass

            deadline = time.monotonic() + max(0.0, float(graceful_wait_sec))
            for pr in procs:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    break
                try:
                    if pr.is_alive():
                        pr.join(timeout=rem)
                except Exception:
                    pass

            for pr in procs:
                try:
                    if pr.is_alive() and hasattr(pr, "kill"):
                        pr.kill()
                except Exception:
                    pass

        for pid in pids:
            if not pid:
                continue
            try:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/F", "/PID", str(int(pid))],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=1.5,
                    )
                else:
                    os.kill(int(pid), 9)
            except Exception:
                pass

    def _on_close(self):
        self._auto_watch_enabled = False
        self._stop_os_folder_watchers()
        self._cancel_scan = True
        self._terminate_analysis_workers(graceful_wait_sec=0.35)
        self._clear_standby_buffer()
        self._persist_analyzed_tracks_to_cache([], flush_disk=True)
        self._save_ui_prefs()
        self.player.stop()
        try:
            self._read_conn.close()
        except Exception:
            pass
        self.destroy()

    # --- LRU Image Loader ---
    def get_album_thumb_ctk(self, album_dir: str, thumb_path: str | None) -> ctk.CTkImage:
        if album_dir in self._ctk_thumb_lru:
            self._ctk_thumb_lru.move_to_end(album_dir)
            return self._ctk_thumb_lru[album_dir]

        if thumb_path and os.path.exists(thumb_path):
            try:
                pil_img = Image.open(thumb_path).convert("RGB")
                pil_img = pil_img.resize((COVER_SIZE, COVER_SIZE), Image.Resampling.LANCZOS)
                pil_img = _apply_rounded_corners_to_pil(pil_img, radius=14)
                ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(COVER_SIZE, COVER_SIZE))
                self._ctk_thumb_lru[album_dir] = ctk_img
                if len(self._ctk_thumb_lru) > 600:
                    self._ctk_thumb_lru.popitem(last=False)
                return ctk_img
            except Exception:
                pass

        if self._placeholder_ctk_thumb is None:
            ph = make_placeholder_pil("LP", COVER_SIZE)
            self._placeholder_ctk_thumb = ctk.CTkImage(light_image=ph, dark_image=ph, size=(COVER_SIZE, COVER_SIZE))
        return self._placeholder_ctk_thumb

    def get_album_detail_ctk(self, title: str, thumb_path: str | None) -> ctk.CTkImage:
        if thumb_path and os.path.exists(thumb_path):
            try:
                pil_img = Image.open(thumb_path).convert("RGB")
                pil_img = pil_img.resize((DETAIL_COVER_SIZE, DETAIL_COVER_SIZE), Image.Resampling.LANCZOS)
                pil_img = _apply_rounded_corners_to_pil(pil_img, radius=16)
                self._ctk_detail_image = ctk.CTkImage(
                    light_image=pil_img, dark_image=pil_img, size=(DETAIL_COVER_SIZE, DETAIL_COVER_SIZE)
                )
                return self._ctk_detail_image
            except Exception:
                pass
        ph = make_placeholder_pil(title, DETAIL_COVER_SIZE)
        self._ctk_detail_image = ctk.CTkImage(
            light_image=ph, dark_image=ph, size=(DETAIL_COVER_SIZE, DETAIL_COVER_SIZE)
        )
        return self._ctk_detail_image

    def get_now_playing_cover_ctk(self, title: str, thumb_path: str | None, size: int = 204) -> ctk.CTkImage:
        sz = max(120, min(260, int(size)))
        if thumb_path and os.path.exists(thumb_path):
            try:
                pil_img = Image.open(thumb_path).convert("RGB")
                pil_img = pil_img.resize((sz, sz), Image.Resampling.LANCZOS)
                pil_img = _apply_rounded_corners_to_pil(pil_img, radius=16)
                self._ctk_now_playing_image = ctk.CTkImage(
                    light_image=pil_img, dark_image=pil_img, size=(sz, sz)
                )
                return self._ctk_now_playing_image
            except Exception:
                pass
        ph = make_placeholder_pil(title or "LP", sz)
        self._ctk_now_playing_image = ctk.CTkImage(
            light_image=ph, dark_image=ph, size=(sz, sz)
        )
        return self._ctk_now_playing_image

    def get_fullscreen_cover_ctk(self, trk: dict | None, size: int = 440) -> ctk.CTkImage:
        if trk and trk.get("path"):
            p = Path(trk["path"])
            img_bytes = extract_cover_bytes_readonly(p.parent, [p])
            if img_bytes:
                try:
                    pil_img = Image.open(BytesIO(img_bytes)).convert("RGB")
                    pil_img = pil_img.resize((size, size), Image.Resampling.LANCZOS)
                    pil_img = _apply_rounded_corners_to_pil(pil_img, radius=22)
                    self._ctk_fullscreen_image = ctk.CTkImage(
                        light_image=pil_img, dark_image=pil_img, size=(size, size)
                    )
                    return self._ctk_fullscreen_image
                except Exception:
                    pass
            thumb_path = trk.get("thumb_path")
            if thumb_path and os.path.exists(thumb_path):
                try:
                    pil_img = Image.open(thumb_path).convert("RGB")
                    pil_img = pil_img.resize((size, size), Image.Resampling.LANCZOS)
                    pil_img = _apply_rounded_corners_to_pil(pil_img, radius=22)
                    self._ctk_fullscreen_image = ctk.CTkImage(
                        light_image=pil_img, dark_image=pil_img, size=(size, size)
                    )
                    return self._ctk_fullscreen_image
                except Exception:
                    pass
        title = (trk.get("album") or trk.get("title") or "LP") if trk else "LP"
        ph = make_placeholder_pil(title, size)
        self._ctk_fullscreen_image = ctk.CTkImage(
            light_image=ph, dark_image=ph, size=(size, size)
        )
        return self._ctk_fullscreen_image

    def _current_np_cover_size(self) -> int:
        return 154

    def _build_blurred_gradient_pil(self, source_pil: Image.Image, width: int, height: int) -> Image.Image:
        return Image.new("RGB", (max(64, int(width)), max(64, int(height))), color=(10, 9, 14))

    def _get_source_cover_pil_for_context(self, trk: dict | None) -> Image.Image:
        title = (trk.get("album") or trk.get("title") or "LP") if trk else "LP"
        return make_placeholder_pil(title, 192)

    def _schedule_blurred_backdrop_update(self):
        return

    def _sample_cover_tint_hex(self, pil_img: Image.Image, base_hex: str, mix_ratio: float = 0.0, darken: float = 1.0) -> str:
        return base_hex

    def _restyle_widget_tree(self, root_widget):
        return

    def _hex_to_rgb(self, hex_str: str, fallback=(13, 19, 40)):
        return [13, 19, 40]

    def _rgb_to_hex(self, rgb_arr) -> str:
        return THEME["bg_panel"]

    def _lerp_hex(self, start_hex: str, end_hex: str, t: float) -> str:
        return end_hex

    def _compute_target_theme_from_cover(self, source_pil: Image.Image) -> dict:
        return dict(THEME)

    def _apply_theme_snapshot_to_ui(self, snap_theme: dict, src_pil: Image.Image, grad_pil=None):
        return

    def _stop_style_fade_timer(self):
        return

    def _fast_apply_colors_only(self, snap_theme: dict):
        return

    def _step_style_fade(self):
        return

    def _refresh_blurred_backdrops(self):
        return

    def _update_now_playing_cover(self, trk: dict | None):
        if not hasattr(self, "now_cover_lbl"):
            return
        cov_sz = self._current_np_cover_size()
        if not trk:
            img = self.get_now_playing_cover_ctk("LP", None, size=cov_sz)
            self.now_cover_lbl.configure(image=img, width=cov_sz, height=cov_sz)
            if hasattr(self, "now_cover_box"):
                self.now_cover_box.configure(width=cov_sz, height=cov_sz)
            self._sync_now_playing_labels(None)
            if hasattr(self, "fs_cover_lbl"):
                self.fs_cover_lbl.configure(image=self.get_fullscreen_cover_ctk(None))
            self._sync_fullscreen_metadata(None)
            self._sync_now_playing_art_menu(None, has_art=False)
            return

        album_dir = trk.get("album_dir") or (str(Path(trk["path"]).parent) if trk.get("path") else "")
        if album_dir and not trk.get("album_dir"):
            trk["album_dir"] = album_dir

        thumb_path = trk.get("thumb_path")
        if not thumb_path and album_dir:
            row = self._read_conn.execute(
                "SELECT thumb_path FROM albums WHERE album_dir = ?",
                (album_dir,),
            ).fetchone()
            if row and row["thumb_path"]:
                thumb_path = row["thumb_path"]
                trk["thumb_path"] = thumb_path

        img = self.get_now_playing_cover_ctk(trk.get("album") or trk.get("title") or "LP", thumb_path, size=cov_sz)
        self.now_cover_lbl.configure(image=img, width=cov_sz, height=cov_sz)
        if hasattr(self, "now_cover_box"):
            self.now_cover_box.configure(width=cov_sz, height=cov_sz)
        self._sync_now_playing_labels(trk)
        if hasattr(self, "fs_cover_lbl"):
            self.fs_cover_lbl.configure(image=self.get_fullscreen_cover_ctk(trk))
        self._sync_fullscreen_metadata(trk)
        self._schedule_blurred_backdrop_update()
        self._sync_now_playing_art_menu(trk, has_art=bool(thumb_path and os.path.exists(thumb_path)))

    def _format_now_playing_key_bpm(self, trk: dict | None, suffix: str = "") -> str:
        if not trk:
            return ""
        cam = (trk.get("camelot") or "").strip()
        mkey = (trk.get("musical_key") or "").strip()
        bpm_val = float(trk.get("bpm") or 0.0)

        has_key = bool(cam and cam not in ("—", "-", "ERR"))
        has_bpm = bpm_val > 0.0

        parts = []
        if has_key:
            if mkey and mkey not in ("—", "-", "ERR"):
                parts.append(f"{cam} ({mkey})")
            else:
                parts.append(cam)
        if has_bpm:
            parts.append(f"{bpm_val:.1f}")

        base = " · ".join(parts)
        if suffix:
            return f"{base} · {suffix}" if base else suffix
        return base

    def _adjust_now_playing_title_font(self, title_txt: str):
        if not hasattr(self, "now_title_lbl") or not self.now_title_lbl.winfo_exists():
            return
        clean_len = len((title_txt or "").strip())
        if clean_len <= 20:
            f_sz = 13
        elif clean_len <= 36:
            f_sz = 12
        else:
            f_sz = 11
        self.now_title_lbl.configure(font=(FONT_UI, f_sz, "bold"))

    def _sync_transport_key_bpm_label(self, trk: dict | None):
        if not hasattr(self, "transport_key_bpm_lbl") or not self.transport_key_bpm_lbl.winfo_exists():
            return
        if not trk:
            self.transport_key_bpm_lbl.configure(text="", text_color=THEME["accent_cyan"])
            return
        cam = (trk.get("camelot") or "").strip().upper()
        mkey = (trk.get("musical_key") or "").strip()
        bpm_val = float(trk.get("bpm") or 0.0)

        has_key = bool(cam and cam not in ("—", "-", "ERR"))
        has_bpm = bpm_val > 0.0

        parts = []
        if has_key:
            if mkey and mkey not in ("—", "-", "ERR"):
                parts.append(f"{cam} ({mkey})")
            else:
                parts.append(cam)
        if has_bpm:
            parts.append(f"{bpm_val:.1f} BPM")

        self.transport_key_bpm_lbl.configure(
            text=" · ".join(parts),
            text_color=THEME["accent_amber"] if has_key else THEME["accent_cyan"],
        )


    def _resolve_album_dir_for_track(self, trk: dict | None) -> str:
        if not isinstance(trk, dict):
            return ""
        adir = (trk.get("album_dir") or "").strip()
        if adir:
            return adir
        raw_path = (trk.get("path") or "").strip()
        if raw_path:
            resolved = str(Path(raw_path).parent)
            trk["album_dir"] = resolved
            return resolved
        return ""

    def _resolve_display_track_artist(self, trk: dict | None) -> str:
        if not trk:
            return ""
        cur_artist = (trk.get("artist") or "").strip()
        generic_names = {"", "various artists", "various", "va", "v.a.", "unknown artist"}
        if cur_artist.lower() not in generic_names:
            return cur_artist
        raw_path = (trk.get("path") or "").strip()
        if raw_path and os.path.exists(raw_path):
            try:
                easy = MutagenFile(Path(raw_path), easy=True)
                if easy and getattr(easy, "tags", None):
                    tag_art = (easy.tags.get("artist") or [""])[0].strip()
                    if tag_art and tag_art.lower() not in generic_names:
                        trk["artist"] = tag_art
                        tid = trk.get("id")
                        if tid is not None:
                            try:
                                with self.db.connect() as conn:
                                    conn.execute("UPDATE tracks SET artist = ? WHERE id = ?", (tag_art, tid))
                            except Exception:
                                pass
                        return tag_art
            except Exception:
                pass
        return cur_artist or "UNKNOWN ARTIST"

    def _sync_now_playing_labels(self, trk: dict | None):
        if not hasattr(self, "now_title_lbl"):
            return
        if not trk:
            self._adjust_now_playing_title_font("NO TRACK PLAYING")
            self.now_title_lbl.configure(text="NO TRACK PLAYING")
            self.now_artist_btn.configure(text="")
            self.now_album_btn.configure(text="")
            self._sync_transport_key_bpm_label(None)
            self._render_next_up_candidate_label(None)
            return
        title_txt = (trk.get("title") or "UNTITLED").upper()
        artist_txt = self._resolve_display_track_artist(trk)
        album_txt = (trk.get("album") or "").strip()
        self._adjust_now_playing_title_font(title_txt)
        self.now_title_lbl.configure(text=title_txt)
        self.now_artist_btn.configure(text=artist_txt if artist_txt else "")
        self.now_album_btn.configure(text=album_txt if album_txt else "")
        self._sync_transport_key_bpm_label(trk)
        self._sync_now_playing_rating_and_fav(trk)
        if getattr(self, "_next_up_for_track_id", None) != (trk or {}).get("id"):
            self._next_up_history = []
            self._refresh_next_up_matches(trk)

    def _on_now_playing_artist_click(self):
        trk = self.current_playing_track
        if not trk or not trk.get("artist"):
            return
        if getattr(self, "is_now_playing_fullscreen", False):
            self.exit_now_playing_fullscreen()
        self.open_artist_detail(trk["artist"])

    def _refresh_next_up_nav_button_style(self, btn, kind: str, can_use: bool, is_hovered: bool):
        if btn is None or not btn.winfo_exists():
            return
        dim_amber = _dim_hex_color(THEME["accent_amber"], 0.65)
        if not can_use:
            glyph_col = THEME["text_muted"]
        elif is_hovered:
            glyph_col = THEME["accent_amber"]
        else:
            glyph_col = dim_amber
        btn.configure(
            text="",
            image=get_silhouette_ctk(kind, 14, glyph_col, filled=True),
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            text_color=glyph_col,
            state="normal" if can_use else "disabled",
        )

    def _bind_next_up_nav_hover(self, btn, kind: str, can_use_fn):
        if btn is None or getattr(btn, "_nav_hover_bound", False):
            return
        btn._nav_hover_bound = True
        btn._is_hovered = False

        def on_enter(_e):
            btn._is_hovered = True
            self._refresh_next_up_nav_button_style(btn, kind, bool(can_use_fn()), True)

        def on_leave(_e):
            btn._is_hovered = False
            self._refresh_next_up_nav_button_style(btn, kind, bool(can_use_fn()), False)

        btn.bind("<Enter>", on_enter, add="+")
        btn.bind("<Leave>", on_leave, add="+")

    def _sync_skip_next_up_visibility(self):
        prev_btn = getattr(self, "prev_next_up_btn", None)
        next_btn = getattr(self, "skip_next_up_btn", None)
        nav_row = getattr(self, "next_up_nav_row", None)
        history = getattr(self, "_next_up_history", None) or []

        has_active_track = bool(
            getattr(self, "current_playing_track", None)
            or getattr(self.player, "current_path", None)
        )
        has_next_candidate = bool(self._pick_queued_next_up_track())
        should_show = bool(has_active_track and has_next_candidate)
        can_go_back = bool(len(history) > 0)

        if nav_row is not None and nav_row.winfo_exists():
            if should_show:
                if not nav_row.winfo_ismapped() and hasattr(self, "waveform_canvas") and self.waveform_canvas.winfo_exists():
                    nav_row.pack(fill="x", padx=12, pady=(2, 0), before=self.waveform_canvas)
            else:
                if nav_row.winfo_ismapped():
                    nav_row.pack_forget()

        if prev_btn is not None and prev_btn.winfo_exists():
            if should_show:
                try:
                    prev_btn.pack_forget()
                except Exception:
                    pass
                prev_btn.pack(side="left", padx=(0, 4))
                self._bind_next_up_nav_hover(prev_btn, "prev", lambda: True)
                self._refresh_next_up_nav_button_style(
                    prev_btn,
                    "prev",
                    True,
                    bool(getattr(prev_btn, "_is_hovered", False)),
                )
            else:
                if prev_btn.winfo_ismapped():
                    prev_btn.pack_forget()

        if next_btn is not None and next_btn.winfo_exists():
            if should_show:
                try:
                    next_btn.pack_forget()
                except Exception:
                    pass
                next_btn.pack(side="left", padx=(0, 4))
                self._bind_next_up_nav_hover(next_btn, "next", lambda: True)
                self._refresh_next_up_nav_button_style(
                    next_btn,
                    "next",
                    True,
                    bool(getattr(next_btn, "_is_hovered", False)),
                )
            else:
                if next_btn.winfo_ismapped():
                    next_btn.pack_forget()

    def _clear_stale_next_up_chips(self):
        box = getattr(self, "next_up_chips_box", None)
        if box is None or not box.winfo_exists():
            return
        for ch in list(box.winfo_children()):
            try:
                ch.destroy()
            except Exception:
                pass

    def _render_next_up_candidate_label(self, trk: dict | None):
        self._clear_stale_next_up_chips()
        lbl = getattr(self, "next_up_lbl", None)
        if lbl is not None and lbl.winfo_exists():
            if not trk:
                lbl.configure(text="", text_color=THEME["text_muted"])
            else:
                artist_txt = (trk.get("artist") or "Unknown Artist").strip()
                title_txt = (trk.get("title") or "Untitled").strip()
                full_str = f"NEXT UP: {artist_txt} - {title_txt}"
                if len(full_str) > 58:
                    full_str = full_str[:55] + "..."
                lbl.configure(text=full_str, text_color=THEME["accent_amber"])
        self._sync_skip_next_up_visibility()
        self._bind_next_up_clickable()
        self._bind_next_up_dropup_hover()
        if getattr(self, '_next_up_dropup_win', None) is not None:
            self._show_next_up_dropup()

    def _pick_queued_next_up_track(self) -> dict | None:
        cands = getattr(self, "_next_up_candidates", None) or []
        for item in cands:
            if isinstance(item, dict):
                return item
        standby = getattr(self, "_standby_ready", None)
        if isinstance(standby, dict) and isinstance(standby.get("trk"), dict):
            return standby["trk"]
        return None


    def _build_random_shuffle_next_up_candidates(self, ref_trk: dict | None = None, limit: int = 24) -> list:
        ref_id = (ref_trk or {}).get("id")
        query = self.search_var.get().strip() if hasattr(self, "search_var") else ""
        from_sql, where_sql, params = self._build_track_query_parts(query)

        extra_where = where_sql
        extra_params = list(params)
        if ref_id is not None:
            conj = "AND" if extra_where else "WHERE"
            extra_where = f"{extra_where} {conj} t.id != ?"
            extra_params.append(ref_id)

        try:
            rows = self._read_conn.execute(
                f"""
                SELECT t.id, t.path, t.album_dir, t.format, t.artist, t.album, t.title, t.duration, t.bpm, t.musical_key, t.camelot
                {from_sql} {extra_where}
                ORDER BY RANDOM()
                LIMIT ?
                """,
                [*extra_params, int(limit)],
            ).fetchall()
            if rows:
                cands = [dict(r) for r in rows]
                random.shuffle(cands)
                return cands
        except Exception:
            pass

        try:
            fallback_sql = "SELECT id, path, album_dir, format, artist, album, title, duration, bpm, musical_key, camelot FROM tracks"
            fb_params = []
            if ref_id is not None:
                fallback_sql += " WHERE id != ?"
                fb_params.append(ref_id)
            fallback_sql += " ORDER BY RANDOM() LIMIT ?"
            fb_params.append(int(limit))
            fb_rows = self._read_conn.execute(fallback_sql, fb_params).fetchall()
            cands = [dict(r) for r in fb_rows]
            random.shuffle(cands)
            return cands
        except Exception:
            return []

    def _fetch_more_next_up_candidates(self, exclude_ids: set | None = None, limit: int = 24) -> list:
        ref_trk = self.current_playing_track or {}
        query = self.search_var.get().strip() if hasattr(self, "search_var") else ""
        from_sql, where_sql, params = self._build_track_query_parts(query)
        excl = set(exclude_ids or set())
        if ref_trk.get("id") is not None:
            excl.add(ref_trk["id"])

        extra_where = where_sql
        extra_params = list(params)
        if excl:
            placeholders = ",".join("?" for _ in excl)
            conj = "AND" if extra_where else "WHERE"
            extra_where = f"{extra_where} {conj} t.id NOT IN ({placeholders})"
            extra_params.extend(list(excl))

        try:
            rows = self._read_conn.execute(
                f"""
                SELECT t.id, t.path, t.album_dir, t.format, t.artist, t.album, t.title, t.duration, t.bpm, t.musical_key, t.camelot
                {from_sql} {extra_where}
                ORDER BY RANDOM()
                LIMIT ?
                """,
                [*extra_params, int(limit)],
            ).fetchall()
            if rows:
                return [dict(r) for r in rows]
        except Exception:
            pass

        try:
            fallback_rows = self._read_conn.execute(
                """
                SELECT id, path, album_dir, format, artist, album, title, duration, bpm, musical_key, camelot
                FROM tracks
                ORDER BY RANDOM()
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
            return [dict(r) for r in fallback_rows]
        except Exception:
            return []

    def _prev_queued_next_up_track(self):
        self._hide_next_up_dropup()
        history = [item for item in (getattr(self, "_next_up_history", None) or []) if isinstance(item, dict)]
        if not history:
            # Already at the first suggested track; stop without wrapping infinitely
            self._render_next_up_candidate_label(self._pick_queued_next_up_track())
            return

        prev_trk = history.pop()
        self._next_up_history = history

        cands = [item for item in (getattr(self, "_next_up_candidates", None) or []) if isinstance(item, dict)]
        prev_id = prev_trk.get("id")
        if prev_id is not None:
            cands = [c for c in cands if c.get("id") != prev_id]
        cands.insert(0, prev_trk)
        self._next_up_candidates = cands
        self._render_next_up_candidate_label(prev_trk)
        self._schedule_standby_prefetch()

    def _skip_queued_next_up_track(self):
        self._hide_next_up_dropup()
        cands = [item for item in (getattr(self, "_next_up_candidates", None) or []) if isinstance(item, dict)]
        history = [item for item in (getattr(self, "_next_up_history", None) or []) if isinstance(item, dict)]

        if not cands:
            cands = self._fetch_more_next_up_candidates(limit=24)

        if cands:
            current_sugg = cands.pop(0)
            if isinstance(current_sugg, dict):
                cur_id = current_sugg.get("id")
                if not history or history[-1].get("id") != cur_id:
                    history.append(current_sugg)

        if not cands:
            seen_ids = {h.get("id") for h in history if h.get("id") is not None}
            cands = self._fetch_more_next_up_candidates(exclude_ids=seen_ids, limit=24)
            if not cands:
                cands = self._fetch_more_next_up_candidates(limit=24)

        self._next_up_history = history
        self._next_up_candidates = cands
        nxt = cands[0] if cands else None
        self._render_next_up_candidate_label(nxt)
        self._schedule_standby_prefetch()

    def _open_album_for_track(self, trk: dict | None):
        if not trk:
            return
        adir = (trk.get("album_dir") or "").strip()
        raw_path = (trk.get("path") or "").strip()
        if not adir and raw_path:
            adir = str(Path(raw_path).parent)
        if not adir and trk.get("id") is not None:
            try:
                row = self._read_conn.execute(
                    "SELECT album_dir, path FROM tracks WHERE id = ?",
                    (trk["id"],),
                ).fetchone()
                if row:
                    adir = (row["album_dir"] or "").strip() or (
                        str(Path(row["path"]).parent) if row["path"] else ""
                    )
            except Exception:
                pass
        if not adir:
            return
        if getattr(self, "is_now_playing_fullscreen", False):
            self.exit_now_playing_fullscreen()
        # Only switch to the album detail view; never start, stop, or alter active playback
        self.open_album_detail(adir)


    def _resolve_cover_pil_for_track(self, trk: dict | None, size: int) -> Image.Image:
        sz = max(64, min(320, int(size)))
        if not isinstance(trk, dict):
            return make_placeholder_pil("LP", sz)

        adir = self._resolve_album_dir_for_track(trk)
        thumb_path = trk.get("thumb_path")
        if not thumb_path and adir:
            resolved_tp = self._resolve_album_thumb_path(adir, None)
            if resolved_tp:
                thumb_path = resolved_tp
                trk["thumb_path"] = resolved_tp

        if thumb_path and os.path.exists(thumb_path):
            try:
                pil_img = Image.open(thumb_path).convert("RGB")
                pil_img = pil_img.resize((sz, sz), Image.Resampling.LANCZOS)
                return _apply_rounded_corners_to_pil(pil_img, radius=16)
            except Exception:
                pass

        raw_path = (trk.get("path") or "").strip()
        if raw_path:
            p = Path(raw_path)
            img_bytes = extract_cover_bytes_readonly(p.parent, [p])
            if img_bytes:
                try:
                    pil_img = Image.open(BytesIO(img_bytes)).convert("RGB")
                    pil_img = pil_img.resize((sz, sz), Image.Resampling.LANCZOS)
                    return _apply_rounded_corners_to_pil(pil_img, radius=16)
                except Exception:
                    pass

        title_hint = (trk.get("album") or trk.get("title") or "LP").strip() or "LP"
        return make_placeholder_pil(title_hint, sz)

    def _get_next_up_dropup_tk(self, trk: dict | None, size: int) -> ImageTk.PhotoImage:
        sz = max(64, min(320, int(size)))
        cache = getattr(self, "_next_up_dropup_tk_cache", None)
        if not isinstance(cache, OrderedDict):
            cache = OrderedDict()
            self._next_up_dropup_tk_cache = cache

        adir = self._resolve_album_dir_for_track(trk)
        tpath = (trk or {}).get("thumb_path") or ""
        t_key = (os.path.normpath(adir).lower() if adir else "", os.path.normpath(tpath).lower() if tpath else "", sz)
        if t_key in cache:
            cache.move_to_end(t_key)
            return cache[t_key]

        pil_img = self._resolve_cover_pil_for_track(trk, sz)
        tk_img = ImageTk.PhotoImage(pil_img)
        cache[t_key] = tk_img
        if len(cache) > 64:
            cache.popitem(last=False)
        return tk_img

    def _cancel_next_up_dropup_hide(self):
        after_id = getattr(self, "_next_up_dropup_hide_after_id", None)
        if after_id is not None:
            try:
                self.after_cancel(after_id)
            except Exception:
                pass
            self._next_up_dropup_hide_after_id = None

    def _schedule_next_up_dropup_hide(self, delay_ms: int = 110):
        self._cancel_next_up_dropup_hide()
        try:
            self._next_up_dropup_hide_after_id = self.after(max(10, int(delay_ms)), self._hide_next_up_dropup)
        except Exception:
            self._hide_next_up_dropup()

    def _hide_next_up_dropup(self):
        self._cancel_next_up_dropup_hide()
        win = getattr(self, "_next_up_dropup_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
            self._next_up_dropup_win = None

    def _show_next_up_dropup(self, _event=None):
        self._cancel_next_up_dropup_hide()
        if getattr(self, "is_now_playing_fullscreen", False):
            return
        trk = self._pick_queued_next_up_track()
        if not isinstance(trk, dict):
            self._hide_next_up_dropup()
            return

        anchor = getattr(self, "next_up_lbl", None)
        if anchor is None or not anchor.winfo_exists() or not anchor.winfo_ismapped():
            return

        cov_sz = self._current_np_cover_size()
        pad = 10
        win_w = cov_sz + pad * 2
        win_h = cov_sz + pad * 2

        try:
            self.update_idletasks()
            ax = int(anchor.winfo_rootx())
            ay = int(anchor.winfo_rooty())
            aw = max(1, int(anchor.winfo_width()))
        except Exception:
            return

        mon_x, mon_y, mon_w, mon_h = self._get_current_monitor_bounds()
        px = ax + (aw // 2) - (win_w // 2)
        px = max(mon_x + 8, min(mon_x + mon_w - win_w - 8, int(px)))
        py = ay - win_h - 8
        if py < mon_y + 8:
            py = min(mon_y + mon_h - win_h - 8, ay + max(20, int(anchor.winfo_height())) + 8)

        tk_img = self._get_next_up_dropup_tk(trk, cov_sz)
        self._next_up_dropup_current_tk = tk_img

        win = getattr(self, "_next_up_dropup_win", None)
        if win is None or not win.winfo_exists():
            win = tk.Toplevel(self)
            self._next_up_dropup_win = win
            win.overrideredirect(True)
            win.configure(bg=THEME["bg_card"], bd=0, highlightthickness=0)
            try:
                win.transient(self)
            except Exception:
                pass

            outer = tk.Frame(win, bg=THEME["bg_card"], bd=0, highlightthickness=0)
            outer.pack(fill="both", expand=True)

            img_lbl = tk.Label(
                outer,
                image=tk_img,
                bg=THEME["bg_card"],
                bd=0,
                highlightthickness=0,
            )
            img_lbl.pack(padx=pad, pady=pad)
            win._dropup_img_lbl = img_lbl

            for w_bind in (win, outer, img_lbl):
                w_bind.bind("<Enter>", lambda _e: self._cancel_next_up_dropup_hide(), add="+")
                w_bind.bind("<Leave>", lambda _e: self._schedule_next_up_dropup_hide(90), add="+")
        else:
            img_lbl = getattr(win, "_dropup_img_lbl", None)
            if img_lbl is not None and img_lbl.winfo_exists():
                img_lbl.configure(image=tk_img)

        win.geometry(f"{win_w}x{win_h}+{int(px)}+{int(py)}")
        self._apply_rounded_window_region(win, win_w, win_h, radius=18)
        win.lift()

    def _bind_next_up_dropup_hover(self):
        targets = []
        if hasattr(self, "next_up_lbl") and self.next_up_lbl.winfo_exists():
            targets.append(self.next_up_lbl)
        if hasattr(self, "next_up_chips_box") and self.next_up_chips_box.winfo_exists():
            for ch in self.next_up_chips_box.winfo_children():
                if ch not in (getattr(self, "skip_next_up_btn", None), getattr(self, "prev_next_up_btn", None)):
                    targets.append(ch)
        for w in targets:
            if not getattr(w, "_next_up_dropup_bound", False):
                w._next_up_dropup_bound = True
                w.bind("<Enter>", self._show_next_up_dropup, add="+")
                w.bind("<Leave>", lambda _e: self._schedule_next_up_dropup_hide(110), add="+")
                w.bind("<ButtonPress-1>", lambda _e: self._hide_next_up_dropup(), add="+")

    def _bind_next_up_clickable(self):
        targets = []
        if hasattr(self, "next_up_lbl") and self.next_up_lbl.winfo_exists():
            targets.append(self.next_up_lbl)
        if hasattr(self, "next_up_chips_box") and self.next_up_chips_box.winfo_exists():
            targets.append(self.next_up_chips_box)
            for ch in self.next_up_chips_box.winfo_children():
                if ch in (getattr(self, "skip_next_up_btn", None), getattr(self, "prev_next_up_btn", None)):
                    continue
                targets.append(ch)
                for gch in ch.winfo_children():
                    if gch not in (getattr(self, "skip_next_up_btn", None), getattr(self, "prev_next_up_btn", None)):
                        targets.append(gch)

        def _on_click(_e=None):
            trk = self._pick_queued_next_up_track()
            if trk:
                self._open_album_for_track(trk)
            return "break"

        for w in targets:
            try:
                w.configure(cursor="hand2")
                if isinstance(w, ctk.CTkButton):
                    w.configure(command=lambda: self._open_album_for_track(self._pick_queued_next_up_track()))
            except Exception:
                pass
            if not getattr(w, "_next_up_click_bound", False):
                w._next_up_click_bound = True
                w.bind("<ButtonPress-1>", _on_click)

    def _on_now_playing_album_click(self):
        trk = self.current_playing_track
        if not trk:
            return
        adir = trk.get("album_dir") or (str(Path(trk["path"]).parent) if trk.get("path") else "")
        if not adir:
            return
        if getattr(self, "is_now_playing_fullscreen", False):
            self.exit_now_playing_fullscreen()
        self.open_album_detail(adir)


    def _apply_local_image_to_album(self, album_dir: str, image_file_path: str) -> bool:
        if not album_dir or not image_file_path or not os.path.exists(image_file_path):
            return False
        adir = Path(album_dir)
        src_img_path = Path(image_file_path)
        try:
            pil_full = Image.open(src_img_path).convert("RGB")
        except Exception as exc:
            messagebox.showerror("Invalid Image", f"Could not open image file:\n{exc}")
            return False

        saved_to_album_folder = False
        try:
            if adir.is_dir():
                dest_cover = adir / "cover.jpg"
                pil_full.save(dest_cover, format="JPEG", quality=92)
                saved_to_album_folder = True
        except Exception:
            saved_to_album_folder = False

        try:
            os.makedirs(THUMBS_DIR, exist_ok=True)
            thumb_hash = hashlib.sha1(os.path.normpath(album_dir).encode("utf-8", errors="ignore")).hexdigest()[:16]
            thumb_file = Path(THUMBS_DIR) / f"{thumb_hash}.jpg"
            pil_thumb = pil_full.resize((DETAIL_COVER_SIZE, DETAIL_COVER_SIZE), Image.Resampling.LANCZOS)
            pil_thumb.save(thumb_file, format="JPEG", quality=85)

            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE albums SET thumb_path = ? WHERE album_dir = ?",
                    (str(thumb_file), album_dir),
                )
            try:
                self._read_conn.commit()
            except Exception:
                pass

            self._ctk_thumb_lru.pop(album_dir, None)
            if hasattr(self, "_tk_row_thumb_lru"):
                self._tk_row_thumb_lru.pop(album_dir, None)
            self._tk_grid_thumb_lru.pop(album_dir, None)
            return True
        except Exception as exc:
            messagebox.showerror("Cache Error", f"Could not save cached thumbnail:\n{exc}")
            return saved_to_album_folder

    def choose_manual_album_art(self, album_dir: str, album_title: str = ""):
        if not album_dir:
            return
        initial_dir = album_dir if os.path.isdir(album_dir) else os.path.expanduser("~")
        chosen = filedialog.askopenfilename(
            title=f"Choose Cover Art Image for '{album_title or Path(album_dir).name}'",
            initialdir=initial_dir,
            filetypes=[
                ("Image Files", "*.jpg *.jpeg *.png *.webp *.bmp"),
                ("JPEG", "*.jpg *.jpeg"),
                ("PNG", "*.png"),
                ("All Files", "*.*"),
            ],
        )
        if not chosen:
            return
        if self._apply_local_image_to_album(album_dir, chosen):
            folder_note = "saved to album folder & cache" if os.path.exists(Path(album_dir) / "cover.jpg") else "saved to cache (album folder read-only)"
            self._set_progress(
                1.0,
                f"ART // Manual cover art {folder_note} for '{album_title or Path(album_dir).name}'.",
                accent=THEME["accent_green"],
            )
            self._update_now_playing_cover(self.current_playing_track)
            self.reload_current_view(reset_offset=False)

    def _load_analysis_cache_map(self) -> dict:
        if not os.path.exists(ANALYSIS_CACHE_FILE):
            return {}
        try:
            with open(ANALYSIS_CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_analysis_cache_map(self, cache_map: dict):
        try:
            os.makedirs(APP_DATA_DIR, exist_ok=True)
            with open(ANALYSIS_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(cache_map, f, indent=2)
        except Exception:
            pass

    def _persist_analyzed_tracks_to_cache(self, track_ids: list[int], flush_disk: bool = False):
        if not track_ids:
            if flush_disk and hasattr(self, "_analysis_cache_mem"):
                self._save_analysis_cache_map(self._analysis_cache_mem)
            return
        placeholders = ",".join("?" for _ in track_ids)
        rows = self._read_conn.execute(
            f"""
            SELECT path, file_size, mtime, bpm, musical_key, camelot, camelot_rank
            FROM tracks
            WHERE id IN ({placeholders})
            """,
            track_ids,
        ).fetchall()
        if not rows:
            return

        if not hasattr(self, "_analysis_cache_mem") or not isinstance(self._analysis_cache_mem, dict):
            self._analysis_cache_mem = self._load_analysis_cache_map()

        cache_map = self._analysis_cache_mem
        changed = False
        for r in rows:
            cam = (r["camelot"] or "").strip().upper()
            bpm_val = float(r["bpm"] or 0.0)
            if bpm_val <= 0.0 and cam in ("", "—", "ERR"):
                continue
            norm_p = os.path.normpath(r["path"]).lower()
            entry = {
                "path": os.path.normpath(r["path"]),
                "file_size": int(r["file_size"] or 0),
                "mtime": int(r["mtime"] or 0),
                "bpm": bpm_val,
                "musical_key": r["musical_key"] or "—",
                "camelot": cam or "—",
                "camelot_rank": int(r["camelot_rank"] if r["camelot_rank"] is not None else 999),
            }
            if cache_map.get(norm_p) != entry:
                cache_map[norm_p] = entry
                changed = True

        if flush_disk and changed:
            self._save_analysis_cache_map(cache_map)

    def sync_cache_analysis_on_startup(self):
        cache_map = self._load_analysis_cache_map()
        if not cache_map:
            return
        try:
            rows = self._read_conn.execute(
                """
                SELECT id, path, file_size, mtime, bpm, camelot
                FROM tracks
                WHERE bpm <= 0 OR camelot IS NULL OR camelot = '' OR camelot = '—' OR camelot = 'ERR'
                """
            ).fetchall()
            if not rows:
                return

            updates = []
            restored = 0
            for r in rows:
                norm_p = os.path.normpath(r["path"]).lower()
                cached = cache_map.get(norm_p)
                if not isinstance(cached, dict):
                    continue
                c_size = int(cached.get("file_size") or 0)
                c_mtime = int(cached.get("mtime") or 0)
                if c_size and int(r["file_size"] or 0) != c_size:
                    continue
                if c_mtime and int(r["mtime"] or 0) != c_mtime:
                    continue

                bpm_val = float(cached.get("bpm") or 0.0)
                cam_val = (cached.get("camelot") or "—").strip().upper()
                key_val = cached.get("musical_key") or "—"
                rank_val = int(cached.get("camelot_rank") if cached.get("camelot_rank") is not None else camelot_rank(cam_val))

                if bpm_val > 0.0 or (cam_val not in ("", "—", "ERR")):
                    updates.append((bpm_val, key_val, cam_val, rank_val, r["id"]))
                    restored += 1

            if updates:
                with self.db.connect() as conn:
                    conn.executemany(
                        """
                        UPDATE tracks
                        SET bpm = ?, musical_key = ?, camelot = ?, camelot_rank = ?
                        WHERE id = ?
                        """,
                        updates,
                    )
                try:
                    self._read_conn.commit()
                except Exception:
                    pass
                self._set_progress(
                    1.0,
                    f"CACHE // Restored {restored:,} cached BPM & harmonic key track(s) from cache folder on startup.",
                    accent=THEME["accent_cyan"],
                )
        except Exception:
            pass

    def sync_cache_thumbnails_on_startup(self):
        if not os.path.isdir(THUMBS_DIR):
            return
        try:
            rows = self._read_conn.execute(
                "SELECT album_dir, title, artist, folder_name, thumb_path FROM albums"
            ).fetchall()
            if not rows:
                return

            thumb_files = [
                p for p in Path(THUMBS_DIR).iterdir()
                if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
            ]
            if not thumb_files:
                return

            thumb_by_stem = {p.stem.lower(): str(p) for p in thumb_files}
            updates = []
            matched_count = 0

            for r in rows:
                adir = r["album_dir"]
                cur_tp = r["thumb_path"]
                if cur_tp and os.path.exists(cur_tp):
                    continue

                norm_adir = os.path.normpath(adir)
                h_norm = hashlib.sha1(norm_adir.encode("utf-8", errors="ignore")).hexdigest()[:16].lower()
                h_raw = hashlib.sha1(adir.encode("utf-8", errors="ignore")).hexdigest()[:16].lower()

                found_tp = thumb_by_stem.get(h_norm) or thumb_by_stem.get(h_raw)
                if found_tp:
                    updates.append((found_tp, adir))
                    matched_count += 1

            if updates:
                with self.db.connect() as conn:
                    conn.executemany(
                        "UPDATE albums SET thumb_path = ? WHERE album_dir = ?",
                        updates,
                    )
                try:
                    self._read_conn.commit()
                except Exception:
                    pass
                self._ctk_thumb_lru.clear()
                if hasattr(self, "_tk_row_thumb_lru"):
                    self._tk_row_thumb_lru.clear()
                self._tk_grid_thumb_lru.clear()
                self._set_progress(
                    1.0,
                    f"CACHE // Restored {matched_count:,} cached album thumbnail(s) from cache folder on startup.",
                    accent=THEME["accent_cyan"],
                )
        except Exception:
            pass

    def _load_year_cache_map(self) -> dict:
        if not os.path.exists(YEAR_CACHE_FILE):
            return {}
        try:
            with open(YEAR_CACHE_FILE, "r", encoding="utf-8") as yf:
                data = json.load(yf)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_year_cache_map(self, cache_map: dict):
        try:
            os.makedirs(APP_DATA_DIR, exist_ok=True)
            with open(YEAR_CACHE_FILE, "w", encoding="utf-8") as yf:
                json.dump(cache_map, yf, indent=2)
        except Exception:
            pass

    def sync_cache_years_on_startup(self):
        cache_map = self._load_year_cache_map()
        self._year_cache_mem = dict(cache_map)
        if not cache_map:
            return
        try:
            rows = self._read_conn.execute(
                "SELECT album_dir, year FROM albums WHERE year IS NULL OR TRIM(year) = ''"
            ).fetchall()
            if not rows:
                return
            updates = []
            for r in rows:
                norm_d = os.path.normpath(r["album_dir"]).lower()
                cached_yr = str(cache_map.get(norm_d) or "").strip()
                if re.match(r"^\d{4}$", cached_yr):
                    updates.append((cached_yr, r["album_dir"]))
            if updates:
                with self.db.connect() as conn:
                    conn.executemany("UPDATE albums SET year = ? WHERE album_dir = ?", updates)
                try:
                    self._read_conn.commit()
                except Exception:
                    pass
            # Clean leading year prefixes from existing album titles in SQLite without touching source audio files
            alb_rows = self._read_conn.execute("SELECT album_dir, title, year FROM albums").fetchall()
            title_updates = []
            for ar in alb_rows:
                c_title, c_year = _clean_album_title_and_year(ar["title"] or "", ar["year"] or "")
                if c_title and c_title != (ar["title"] or ""):
                    title_updates.append((c_title, c_year, ar["album_dir"]))
            if title_updates:
                with self.db.connect() as conn:
                    conn.executemany(
                        "UPDATE albums SET title = ?, year = CASE WHEN ? != '' THEN ? ELSE year END WHERE album_dir = ?",
                        [(ct, cy, cy, ad) for ct, cy, ad in title_updates],
                    )
                try:
                    self._read_conn.commit()
                except Exception:
                    pass
        except Exception:
            pass

    def start_missing_years_lookup(self):
        if getattr(self, "_year_lookup_running", False):
            return
        try:
            rows = self._read_conn.execute(
                """
                SELECT a.album_dir, a.title, a.artist, a.folder_name,
                       (SELECT t.artist FROM tracks t WHERE t.album_dir = a.album_dir AND TRIM(t.artist) != '' LIMIT 1) AS track_artist,
                       (SELECT t.album FROM tracks t WHERE t.album_dir = a.album_dir AND TRIM(t.album) != '' LIMIT 1) AS track_album
                FROM albums a
                WHERE a.year IS NULL OR TRIM(a.year) = ''
                ORDER BY a.title COLLATE NOCASE ASC
                """
            ).fetchall()
        except Exception:
            return

        if not rows:
            return

        if self._year_cache_mem is None:
            self._year_cache_mem = self._load_year_cache_map()

        targets = []
        cached_updates = []
        for r in rows:
            adir = r["album_dir"]
            norm_d = os.path.normpath(adir).lower()
            cached_yr = str(self._year_cache_mem.get(norm_d) or "").strip()
            if re.match(r"^\d{4}$", cached_yr):
                cached_updates.append((cached_yr, adir))
                continue
            art_nm = (r["artist"] or r["track_artist"] or "").strip()
            alb_nm = (r["title"] or r["track_album"] or r["folder_name"] or Path(adir).name).strip()
            targets.append((adir, art_nm, alb_nm))

        if cached_updates:
            with self.db.connect() as conn:
                conn.executemany("UPDATE albums SET year = ? WHERE album_dir = ?", cached_updates)
            try:
                self._read_conn.commit()
            except Exception:
                pass
            if self.view_mode == "ALBUMS":
                self._render_virtual_albums_page(self.search_var.get().strip())

        if not targets:
            return

        self._year_lookup_running = True
        threading.Thread(target=self._musicbrainz_year_worker, args=(targets,), daemon=True).start()

    def _musicbrainz_year_worker(self, targets: list):
        updated_batch = []
        total = len(targets)
        try:
            for idx, (adir_str, art_nm, alb_nm) in enumerate(targets, start=1):
                if not getattr(self, "_auto_watch_enabled", True) or self._cancel_scan:
                    break
                yr = fetch_album_year_from_musicbrainz(art_nm, alb_nm)
                if not yr and alb_nm != Path(adir_str).name:
                    yr = fetch_album_year_from_musicbrainz(art_nm, Path(adir_str).name)

                if yr:
                    updated_batch.append((yr, adir_str))
                    if isinstance(self._year_cache_mem, dict):
                        self._year_cache_mem[os.path.normpath(adir_str).lower()] = yr

                if len(updated_batch) >= 5 or idx == total:
                    if updated_batch:
                        to_write = list(updated_batch)
                        updated_batch.clear()
                        with self.db.connect() as conn:
                            conn.executemany("UPDATE albums SET year = ? WHERE album_dir = ?", to_write)
                        self._save_year_cache_map(self._year_cache_mem or {})
                        self.after(0, self._flush_musicbrainz_years_to_ui)

                # Respect MusicBrainz ~1 req/sec rate limit
                time.sleep(1.05)
        except Exception:
            pass
        finally:
            self._year_lookup_running = False
            self.after(0, self._flush_musicbrainz_years_to_ui)

    def _flush_musicbrainz_years_to_ui(self):
        try:
            self._read_conn.commit()
        except Exception:
            pass
        if self.view_mode == "ALBUMS" and not getattr(self, "_plex_drag_active", False):
            self._render_virtual_albums_page(self.search_var.get().strip())

    def _has_album_cover_art(self, album_dir: str, thumb_path: str | None) -> bool:
        if thumb_path and os.path.exists(thumb_path):
            return True
        try:
            p = Path(album_dir)
            if p.is_dir():
                for entry in p.iterdir():
                    if entry.is_file() and entry.name.lower() in COVER_FILENAMES:
                        return True
        except Exception:
            pass
        return False

    def _sync_now_playing_art_menu(self, trk: dict | None, has_art: bool):
        if not hasattr(self, "now_get_art_menu"):
            return
        if trk and trk.get("path") and not has_art:
            adir = trk.get("album_dir") or str(Path(trk["path"]).parent)
            art_nm = trk.get("artist") or ""
            alb_nm = trk.get("album") or Path(adir).name
            self.now_get_art_menu.configure(
                command=lambda choice, d=adir, a=art_nm, b=alb_nm: (
                    self.fetch_and_save_album_art(d, a, b) if choice == "Fetch & Save cover.jpg"
                    else self.fetch_missing_art_for_artist(a)
                )
            )
            self.now_get_art_menu.place(relx=1.0, rely=1.0, x=-6, y=-6, anchor="se")
            self.now_get_art_menu.lift()
        else:
            self.now_get_art_menu.place_forget()

    def _create_get_art_dropdown(self, parent, album_dir: str, artist: str, album: str) -> ctk.CTkOptionMenu:
        menu_var = ctk.StringVar(value="GET ART")

        def on_pick(choice: str):
            menu_var.set("GET ART")
            if choice == "Fetch & Save cover.jpg":
                self.fetch_and_save_album_art(album_dir, artist, album)
            elif choice == "Choose Image File...":
                self.choose_manual_album_art(album_dir, album)
            elif choice == "Fetch Missing Art (Artist)":
                self.fetch_missing_art_for_artist(artist)

        dropdown = ctk.CTkOptionMenu(
            parent,
            values=["Fetch & Save cover.jpg", "Choose Image File...", "Fetch Missing Art (Artist)"],
            variable=menu_var,
            command=on_pick,
            width=104,
            height=22,
            font=(FONT_MONO, 9, "bold"),
            fg_color=THEME["bg_elevated"],
            button_color=THEME["accent_magenta"],
            button_hover_color="#DB2777",
            dropdown_fg_color=THEME["bg_panel"],
            dropdown_hover_color=THEME["bg_card_hover"],
            text_color=THEME["text_primary"],
            corner_radius=6,
        )
        return dropdown

    def fetch_missing_art_for_artist(self, artist_name: str):
        if not artist_name:
            return
        rows = self._read_conn.execute(
            """
            SELECT a.album_dir, a.title, a.artist, a.thumb_path
            FROM albums a
            LEFT JOIN tracks t ON t.album_dir = a.album_dir
            WHERE LOWER(a.artist) = LOWER(?) OR LOWER(t.artist) = LOWER(?)
            """,
            (artist_name, artist_name),
        ).fetchall()
        missing = [
            (r["album_dir"], r["artist"], r["title"])
            for r in rows
            if not self._has_album_cover_art(r["album_dir"], r["thumb_path"])
        ]
        if not missing:
            messagebox.showinfo("Artwork Complete", f"All albums for '{artist_name}' already have cover art.")
            return
        self._batch_fetch_album_art(missing, label=f"{len(missing):,} missing album cover(s) for {artist_name}")

    def fetch_and_save_album_art(self, album_dir: str, artist: str, album: str):
        if not album_dir:
            return
        self._batch_fetch_album_art([(album_dir, artist, album)], label=f"'{album or Path(album_dir).name}'")

    def _set_missing_art_button_state(self, running: bool, stopping: bool = False):
        btn = getattr(self, "get_missing_art_btn", None)
        if btn is None or not btn.winfo_exists():
            return
        if running:
            btn.configure(
                text="STOPPING..." if stopping else "STOP",
                state="disabled" if stopping else "normal",
                fg_color=THEME["selected_bg"],
                hover_color=THEME["accent_red"],
                text_color=THEME["accent_red"],
            )
        else:
            btn.configure(
                text="GET MISSING ART",
                state="normal",
                fg_color=THEME["bg_elevated"],
                hover_color=THEME["bg_card_hover"],
                text_color=THEME["accent_magenta"],
            )

    def stop_missing_art_search(self):
        if not getattr(self, "_art_fetch_running", False):
            return
        self._cancel_art_fetch = True
        self._set_missing_art_button_state(running=True, stopping=True)
        self.status_lbl.configure(text="ART // Stopping cover art search...")

    def _batch_fetch_album_art(self, targets: list[tuple[str, str, str]], label: str):
        if self._art_fetch_running:
            self.stop_missing_art_search()
            return
        self._art_fetch_running = True
        self._cancel_art_fetch = False
        self._last_art_targets = list(targets)
        self._set_missing_art_button_state(running=True, stopping=False)
        self._set_progress(
            0.0,
            f"ART // Fetching cover art from web for {label}...",
            accent=THEME["accent_magenta"],
        )

        def worker():
            saved_count = 0
            checked_count = 0
            total = len(targets)
            stopped = False
            for idx, (adir_str, art_nm, alb_nm) in enumerate(targets, start=1):
                if getattr(self, "_cancel_art_fetch", False):
                    stopped = True
                    break
                checked_count = idx
                adir = Path(adir_str)
                query_album = alb_nm if alb_nm and alb_nm.lower() != adir.name.lower() else (alb_nm or adir.name)
                img_bytes = fetch_album_art_bytes_from_web(art_nm, query_album)
                if not img_bytes and alb_nm != adir.name and not getattr(self, "_cancel_art_fetch", False):
                    img_bytes = fetch_album_art_bytes_from_web(art_nm, adir.name)

                if getattr(self, "_cancel_art_fetch", False):
                    stopped = True
                    break

                if img_bytes:
                    try:
                        pil_full = Image.open(BytesIO(img_bytes)).convert("RGB")
                        dest_cover = adir / "cover.jpg"
                        pil_full.save(dest_cover, format="JPEG", quality=92)

                        thumb_hash = hashlib.sha1(adir_str.encode("utf-8", errors="ignore")).hexdigest()[:16]
                        thumb_file = Path(THUMBS_DIR) / f"{thumb_hash}.jpg"
                        pil_thumb = pil_full.resize((DETAIL_COVER_SIZE, DETAIL_COVER_SIZE), Image.Resampling.LANCZOS)
                        pil_thumb.save(thumb_file, format="JPEG", quality=85)

                        with self.db.connect() as conn:
                            conn.execute(
                                "UPDATE albums SET thumb_path = ? WHERE album_dir = ?",
                                (str(thumb_file), adir_str),
                            )
                        self._ctk_thumb_lru.pop(adir_str, None)
                        if hasattr(self, "_tk_row_thumb_lru"):
                            self._tk_row_thumb_lru.pop(adir_str, None)
                        self._tk_grid_thumb_lru.pop(adir_str, None)
                        saved_count += 1
                    except Exception:
                        pass

                frac = idx / float(max(1, total))
                self.after(
                    0,
                    lambda f=frac, c=idx, tot=total, nm=query_album: self._set_progress(
                        f,
                        f"ART [{c:,}/{tot:,}] // Checking web cover for '{nm}'...",
                        accent=THEME["accent_magenta"],
                    ),
                )

            self.after(
                0,
                lambda ok=saved_count, chk=checked_count, tot=total, was_stopped=stopped: self._on_batch_art_done(
                    ok, chk, tot, stopped=was_stopped
                ),
            )

        threading.Thread(target=worker, daemon=True).start()

    def fetch_all_missing_album_art(self):
        where_clauses = []
        params = []
        f_sql, f_params = self._folder_filter_sql("album_dir")
        if f_sql:
            where_clauses.append(f_sql)
            params.extend(f_params)
        query = self.search_var.get().strip()
        if query:
            where_clauses.append("(title LIKE ? OR artist LIKE ? OR folder_name LIKE ?)")
            like_q = f"%{query}%"
            params.extend([like_q, like_q, like_q])
        era_sel = getattr(self, "selected_era_filter", "ALL")
        if era_sel == "60S":
            where_clauses.append("CAST(year AS INTEGER) BETWEEN 1960 AND 1969")
        elif era_sel == "70S":
            where_clauses.append("CAST(year AS INTEGER) BETWEEN 1970 AND 1979")
        elif era_sel == "80S":
            where_clauses.append("CAST(year AS INTEGER) BETWEEN 1980 AND 1989")
        elif era_sel == "90S+":
            where_clauses.append("CAST(year AS INTEGER) >= 1990")

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        rows = self._read_conn.execute(
            f"SELECT album_dir, title, artist, thumb_path FROM albums {where_sql} ORDER BY title COLLATE NOCASE ASC",
            params,
        ).fetchall()
        missing = [
            (r["album_dir"], r["artist"], r["title"])
            for r in rows
            if not self._has_album_cover_art(r["album_dir"], r["thumb_path"])
        ]
        if not missing:
            messagebox.showinfo("Artwork Complete", "All albums in the current view already have cover art.")
            return
        self._batch_fetch_album_art(missing, label=f"{len(missing):,} missing album cover(s)")

    def get_grid_thumb_tk(self, album_dir: str, thumb_path: str | None) -> tk.PhotoImage:
        if album_dir and album_dir in self._tk_grid_thumb_lru:
            self._tk_grid_thumb_lru.move_to_end(album_dir)
            return self._tk_grid_thumb_lru[album_dir]

        if thumb_path and os.path.exists(thumb_path):
            try:
                pil_img = Image.open(thumb_path).convert("RGB").resize((COVER_SIZE, COVER_SIZE), Image.Resampling.BILINEAR)
                pil_img = _apply_rounded_corners_to_pil(pil_img, radius=14, bg_hex=THEME["bg_card"])
                tk_img = ImageTk.PhotoImage(pil_img)
                if album_dir:
                    self._tk_grid_thumb_lru[album_dir] = tk_img
                    if len(self._tk_grid_thumb_lru) > 650:
                        self._tk_grid_thumb_lru.popitem(last=False)
                return tk_img
            except Exception:
                pass

        if self._tk_grid_placeholder_thumb is None:
            ph = make_placeholder_pil("LP", COVER_SIZE)
            self._tk_grid_placeholder_thumb = ImageTk.PhotoImage(ph)
        return self._tk_grid_placeholder_thumb

    def _on_batch_art_done(self, saved_count: int, checked_count: int, total: int, stopped: bool = False):
        self._art_fetch_running = False
        self._cancel_art_fetch = False
        self._set_missing_art_button_state(running=False)
        self._sync_progress_bar_visibility()
        try:
            self._read_conn.commit()
        except Exception:
            pass
        if stopped:
            frac = checked_count / float(max(1, total))
            self._set_progress(
                frac,
                f"ART // Stopped search ({saved_count:,} saved · {checked_count:,}/{total:,} checked).",
                accent=THEME["accent_amber"],
            )
            if saved_count > 0:
                self._update_now_playing_cover(self.current_playing_track)
                self.reload_current_view(reset_offset=False)
            return
        if saved_count > 0:
            self._set_progress(
                1.0,
                f"ART // Saved {saved_count:,} of {total:,} cover.jpg file(s) to album folder(s) & updated cache.",
                accent=THEME["accent_green"],
            )
            self._update_now_playing_cover(self.current_playing_track)
            self.reload_current_view(reset_offset=False)
        else:
            self._set_progress(
                0.0,
                f"ART // No matching web cover art found ({total:,} checked).",
                accent=THEME["accent_amber"],
            )
            fallback_targets = getattr(self, "_last_art_targets", None) or []
            if fallback_targets:
                first_dir, _first_art, first_alb = fallback_targets[0]
                pick_manual = messagebox.askyesno(
                    "No Matching Web Cover Art Found",
                    f"No matching web cover art was found for '{first_alb or Path(first_dir).name}'.\n\nWould you like to choose an image file manually and store it in the album folder?",
                )
                if pick_manual:
                    self.choose_manual_album_art(first_dir, first_alb)

    def get_row_thumb_tk(self, album_dir: str, thumb_path: str | None, size: int = 24) -> tk.PhotoImage:
        sz = max(18, min(52, int(size)))
        if not hasattr(self, "_tk_row_thumb_lru"):
            self._tk_row_thumb_lru = OrderedDict()
        cache_key = (album_dir or "", sz)
        if album_dir and cache_key in self._tk_row_thumb_lru:
            self._tk_row_thumb_lru.move_to_end(cache_key)
            return self._tk_row_thumb_lru[cache_key]

        if thumb_path and os.path.exists(thumb_path):
            try:
                pil_img = Image.open(thumb_path).convert("RGB").resize((sz, sz), Image.Resampling.LANCZOS)
                pil_img = _apply_rounded_corners_to_pil(pil_img, radius=max(4, sz // 5))
                tk_img = ImageTk.PhotoImage(pil_img)
                if album_dir:
                    self._tk_row_thumb_lru[cache_key] = tk_img
                    if len(self._tk_row_thumb_lru) > 400:
                        self._tk_row_thumb_lru.popitem(last=False)
                return tk_img
            except Exception:
                pass

        ph = make_placeholder_pil("LP", sz)
        return ImageTk.PhotoImage(ph)

    def toggle_track_thumbnails(self):
        self.show_track_thumbnails = not self.show_track_thumbnails
        if hasattr(self, "toggle_thumbs_btn"):
            self.toggle_thumbs_btn.configure(
                text="THUMBS: ON" if self.show_track_thumbnails else "THUMBS: OFF",
                font=(FONT_MONO, 11, "bold"),
                height=34,
                corner_radius=6,
                fg_color=THEME["selected_bg"] if self.show_track_thumbnails else THEME["bg_card"],
                border_color=THEME["accent_cyan"] if self.show_track_thumbnails else THEME["border"],
                text_color=THEME["accent_cyan"] if self.show_track_thumbnails else THEME["text_muted"],
            )
        if self.view_mode != "ALBUMS":
            self._draw_track_canvas()

    def _sync_fullscreen_metadata(self, trk: dict | None):
        if not hasattr(self, "fs_title_lbl"):
            return
        if not trk:
            self.fs_artist_lbl.configure(text="READY TO SPIN")
            self.fs_title_lbl.configure(text="NO TRACK PLAYING")
            self.fs_album_lbl.configure(text="Select a track from your crate to begin")
            self.fs_key_badge.configure(text="—", fg_color=THEME["bg_elevated"])
            self.fs_bpm_badge.configure(text="—")
            return
        self.fs_artist_lbl.configure(text=self._resolve_display_track_artist(trk).upper())
        self.fs_title_lbl.configure(text=(trk.get("title") or "UNTITLED").upper())
        self.fs_album_lbl.configure(text=trk.get("album") or "")
        cam = (trk.get("camelot") or "—").strip().upper()
        mkey = trk.get("musical_key") or "—"
        bpm_val = trk.get("bpm", 0)
        has_key = bool(cam and cam not in ("—", "-", "ERR"))
        has_bpm = bool(bpm_val and bpm_val > 0)
        badge_bg = CAMELOT_COLORS.get(cam, THEME["bg_elevated"])
        key_txt = f"{cam} ({mkey})" if (has_key and mkey not in ("—", "-", "ERR")) else (cam if has_key else "")
        bpm_txt = f"{bpm_val:.1f}" if has_bpm else ""
        self.fs_key_badge.configure(text=key_txt, fg_color=badge_bg)
        self.fs_bpm_badge.configure(text=bpm_txt)
        if has_key:
            if not self.fs_key_badge.winfo_ismapped():
                self.fs_key_badge.pack(side="left", padx=(0, 12))
        else:
            self.fs_key_badge.pack_forget()
        if has_bpm:
            if not self.fs_bpm_badge.winfo_ismapped():
                self.fs_bpm_badge.pack(side="left")
        else:
            self.fs_bpm_badge.pack_forget()

    def toggle_now_playing_fullscreen(self):
        if self.is_now_playing_fullscreen:
            self.exit_now_playing_fullscreen()
        else:
            self.enter_now_playing_fullscreen()

    def _get_current_monitor_bounds(self) -> tuple[int, int, int, int]:
        """Returns (left, top, width, height) of the Windows monitor containing the app window."""
        try:
            user32 = ctypes.windll.user32

            class RECT(ctypes.Structure):
                _fields_ = [
                    ("left", ctypes.c_long),
                    ("top", ctypes.c_long),
                    ("right", ctypes.c_long),
                    ("bottom", ctypes.c_long),
                ]

            class MONITORINFO(ctypes.Structure):
                _fields_ = [
                    ("cbSize", ctypes.c_ulong),
                    ("rcMonitor", RECT),
                    ("rcWork", RECT),
                    ("dwFlags", ctypes.c_ulong),
                ]

            hwnd = user32.GetParent(self.winfo_id()) or self.winfo_id()
            hmon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                rc = mi.rcMonitor
                return (
                    int(rc.left),
                    int(rc.top),
                    max(640, int(rc.right - rc.left)),
                    max(480, int(rc.bottom - rc.top)),
                )
        except Exception:
            pass
        return (0, 0, self.winfo_screenwidth(), self.winfo_screenheight())

    def enter_now_playing_fullscreen(self):
        if self.is_now_playing_fullscreen:
            return
        self.is_now_playing_fullscreen = True
        self._prev_geometry = self.geometry()
        self._prev_state = self.state()

        self._update_now_playing_cover(self.current_playing_track)
        self._sync_fullscreen_controls()
        self._refresh_active_transport_tooltip(self.xfade_btn)

        mon_x, mon_y, mon_w, mon_h = self._get_current_monitor_bounds()
        try:
            if self.state() == "zoomed":
                self.state("normal")
            self.update_idletasks()
            self.overrideredirect(True)
            self.geometry(f"{mon_w}x{mon_h}+{mon_x}+{mon_y}")
            self.lift()
            self.focus_force()
        except Exception:
            try:
                self.attributes("-fullscreen", True)
            except Exception:
                pass

        self.fs_overlay.place(x=0, y=0, width=mon_w, height=mon_h)
        self._refresh_blurred_backdrops()
        self.fs_overlay.lift()
        self.update_idletasks()
        self.after(40, self._draw_fs_waveform_scrubber)

    def exit_now_playing_fullscreen(self):
        if not self.is_now_playing_fullscreen:
            return
        self.is_now_playing_fullscreen = False
        self.fs_overlay.place_forget()
        try:
            self.attributes("-fullscreen", False)
        except Exception:
            pass
        try:
            self.overrideredirect(False)
            if getattr(self, "_prev_geometry", None):
                self.geometry(self._prev_geometry)
            if getattr(self, "_prev_state", None) == "zoomed":
                self.state("zoomed")
        except Exception:
            pass
        self.update_idletasks()
        self._draw_waveform_scrubber()

    def _sync_fullscreen_controls(self):
        if not hasattr(self, "fs_play_pause_btn"):
            return
        self._set_play_pause_icon("playing" if getattr(self, "_play_pause_logical_state", "▶") == "⏸" else ("loading" if getattr(self, "_play_pause_logical_state", "▶") == "⏳" else "stopped"))
        self.fs_play_mode_btn.configure(
            text=self.play_mode_btn.cget("text"),
            fg_color=self.play_mode_btn.cget("fg_color"),
            border_color=self.play_mode_btn.cget("border_color"),
            text_color=self.play_mode_btn.cget("text_color"),
        )
        self.fs_xfade_btn.configure(
            text=self.xfade_btn.cget("text"),
            fg_color=self.xfade_btn.cget("fg_color"),
            border_color=self.xfade_btn.cget("border_color"),
            text_color=self.xfade_btn.cget("text_color"),
        )
        if hasattr(self, "fs_vol_slider"):
            self.fs_vol_slider.set(self.vol_slider.get())

    # --- UI Construction ---
    def _make_two_line_handle_icon(
        self,
        width: int = 22,
        height: int = 16,
        line_color: str = "#4A3359",
        orientation: str = "vertical",
    ) -> ctk.CTkImage:
        """Draws a subtle two-line grip handle ('||' vertical or '=' horizontal) in dark purple."""
        scale = 4
        w_px = max(8, int(width)) * scale
        h_px = max(8, int(height)) * scale
        img = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        if orientation == "horizontal":
            line_h = max(2, int(2.2 * scale))
            gap = max(2, int(3.4 * scale))
            line_w = max(6, int(w_px * 0.58))
            left_x = (w_px - line_w) * 0.5
            right_x = left_x + line_w

            total_h = line_h * 2 + gap
            top_y1 = (h_px - total_h) * 0.5
            top_y2 = top_y1 + line_h
            bot_y1 = top_y2 + gap
            bot_y2 = bot_y1 + line_h

            rad = max(1, line_h // 2)
            draw.rounded_rectangle([left_x, top_y1, right_x, top_y2], radius=rad, fill=line_color)
            draw.rounded_rectangle([left_x, bot_y1, right_x, bot_y2], radius=rad, fill=line_color)
        else:
            bar_w = max(2, int(2.2 * scale))
            gap = max(2, int(3.4 * scale))
            bar_h = max(4, int(h_px * 0.56))
            top_y = (h_px - bar_h) * 0.5
            bot_y = top_y + bar_h

            total_bars_w = bar_w * 2 + gap
            left_x1 = (w_px - total_bars_w) * 0.5
            left_x2 = left_x1 + bar_w
            right_x1 = left_x2 + gap
            right_x2 = right_x1 + bar_w

            rad = max(1, bar_w // 2)
            draw.rounded_rectangle([left_x1, top_y, left_x2, bot_y], radius=rad, fill=line_color)
            draw.rounded_rectangle([right_x1, top_y, right_x2, bot_y], radius=rad, fill=line_color)

        aa = img.resize((max(8, int(width)), max(8, int(height))), Image.Resampling.LANCZOS)
        return ctk.CTkImage(light_image=aa, dark_image=aa, size=(max(8, int(width)), max(8, int(height))))

    def _get_two_line_handle_icons(self, orientation: str = "vertical") -> dict:
        cache = getattr(self, "_two_line_handle_cache", None)
        if not isinstance(cache, dict):
            cache = {}
            self._two_line_handle_cache = cache
        key = "horizontal" if orientation == "horizontal" else "vertical"
        if key not in cache:
            if key == "vertical":
                cache[key] = {
                    "idle": self._make_two_line_handle_icon(width=10, height=38, line_color="#4A3359", orientation=key),
                    "hover": self._make_two_line_handle_icon(width=10, height=38, line_color="#6E4C7A", orientation=key),
                }
            else:
                cache[key] = {
                    "idle": self._make_two_line_handle_icon(width=22, height=16, line_color="#4A3359", orientation=key),
                    "hover": self._make_two_line_handle_icon(width=22, height=16, line_color="#6E4C7A", orientation=key),
                }
        return cache[key]

    def _bind_two_line_handle_hover(self, btn: ctk.CTkButton, orientation: str = "vertical"):
        icons = self._get_two_line_handle_icons(orientation=orientation)
        btn.bind("<Enter>", lambda _e, b=btn, ic=icons["hover"]: b.configure(image=ic), add="+")
        btn.bind("<Leave>", lambda _e, b=btn, ic=icons["idle"]: b.configure(image=ic), add="+")

    def _make_circle_transport_icon(
        self,
        kind: str,
        size: int = 38,
        filled: bool = False,
        ring_color: str = THEME["accent_amber"],
        glyph_color: str = "#FFFFFF",
    ) -> ctk.CTkImage:
        """Generates circular transport icons (prev, play, pause, stop, next) in the reference style using THEME colors."""
        scale = 3
        s = size * scale
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        pad = 2 * scale
        ring_w = max(2, int(2.6 * scale))
        if filled:
            draw.ellipse([pad, pad, s - pad, s - pad], fill=ring_color, outline=ring_color, width=ring_w)
        else:
            draw.ellipse([pad, pad, s - pad, s - pad], fill=THEME["bg_card"], outline=ring_color, width=ring_w)

        cx, cy = s / 2.0, s / 2.0
        r = s * 0.24

        if kind == "play":
            pts = [
                (cx - r * 0.65, cy - r * 0.95),
                (cx - r * 0.65, cy + r * 0.95),
                (cx + r * 1.05, cy),
            ]
            draw.polygon(pts, fill=glyph_color)
        elif kind == "pause":
            bar_w = max(2.0, r * 0.45)
            bar_h = r * 1.75
            gap = r * 0.35
            draw.rectangle([cx - gap - bar_w, cy - bar_h / 2.0, cx - gap, cy + bar_h / 2.0], fill=glyph_color)
            draw.rectangle([cx + gap, cy - bar_h / 2.0, cx + gap + bar_w, cy + bar_h / 2.0], fill=glyph_color)
        elif kind == "stop":
            sq = r * 1.35
            draw.rectangle([cx - sq / 2.0, cy - sq / 2.0, cx + sq / 2.0, cy + sq / 2.0], fill=glyph_color)
        elif kind == "prev":
            # Double left-pointing triangles like reference image
            w_tri = r * 0.78
            h_tri = r * 0.78
            off = r * 0.42
            for shift_x in (-off, +off * 0.55):
                c1x = cx + shift_x
                pts = [
                    (c1x + w_tri * 0.55, cy - h_tri),
                    (c1x + w_tri * 0.55, cy + h_tri),
                    (c1x - w_tri * 0.55, cy),
                ]
                draw.polygon(pts, fill=glyph_color)
        elif kind == "next":
            # Double right-pointing triangles like reference image
            w_tri = r * 0.78
            h_tri = r * 0.78
            off = r * 0.42
            for shift_x in (-off * 0.55, +off):
                c1x = cx + shift_x
                pts = [
                    (c1x - w_tri * 0.55, cy - h_tri),
                    (c1x - w_tri * 0.55, cy + h_tri),
                    (c1x + w_tri * 0.55, cy),
                ]
                draw.polygon(pts, fill=glyph_color)

        final_img = img.resize((size, size), Image.Resampling.LANCZOS)
        return ctk.CTkImage(light_image=final_img, dark_image=final_img, size=(size, size))

    def _get_transport_icons(self) -> dict:
        if not hasattr(self, "_transport_icon_cache"):
            self._transport_icon_cache = {
                "prev": self._make_circle_transport_icon(
                    "prev", size=38, filled=False, ring_color=THEME["accent_cyan"], glyph_color=THEME["text_primary"]
                ),
                "play": self._make_circle_transport_icon(
                    "play", size=42, filled=True, ring_color=THEME["accent_amber"], glyph_color="#090A14"
                ),
                "pause": self._make_circle_transport_icon(
                    "pause", size=42, filled=True, ring_color=THEME["accent_magenta"], glyph_color="#FFFFFF"
                ),
                "stop": self._make_circle_transport_icon(
                    "stop", size=38, filled=False, ring_color=THEME["accent_magenta"], glyph_color=THEME["text_primary"]
                ),
                "next": self._make_circle_transport_icon(
                    "next", size=38, filled=False, ring_color=THEME["accent_cyan"], glyph_color=THEME["text_primary"]
                ),
            }
        return self._transport_icon_cache

    def _set_play_pause_icon(self, state_mode: str):
        icons = self._get_transport_icons()
        if state_mode == "playing":
            img = icons["pause"]
            lbl = "⏸"
        elif state_mode == "loading":
            img = icons["pause"]
            lbl = "⏳"
        else:
            img = icons["play"]
            lbl = "▶"
        if getattr(self, "play_pause_btn", None) is not None:
            self.play_pause_btn.configure(text="", image=img)
        self._play_pause_logical_state = lbl
        if hasattr(self, "fs_play_pause_btn"):
            self.fs_play_pause_btn.configure(text="", image=img)

    def _build_aligned_nav_button(
        self,
        parent,
        icon_char: str,
        label_text: str,
        command,
        fg_color: str,
        text_color: str,
        icon_color: str | None = None,
        height: int = 34,
        pady=(2, 2),
    ):
        row = ctk.CTkFrame(
            parent,
            fg_color=fg_color,
            bg_color=THEME["bg_panel"],
            border_width=0,
            corner_radius=6,
            height=height,
        )
        row.pack(fill="x", padx=(10, 14), pady=pady)
        row.pack_propagate(False)

        icon_lbl = ctk.CTkLabel(
            row,
            text=icon_char,
            width=26,
            anchor="center",
            font=(FONT_MONO, 13, "bold"),
            text_color=icon_color or text_color,
            fg_color="transparent",
            bg_color="transparent",
        )
        icon_lbl.pack(side="left", padx=(8, 4))

        text_btn = ctk.CTkButton(
            row,
            text=label_text,
            anchor="w",
            font=(FONT_MONO, 11, "bold"),
            height=height,
            corner_radius=4,
            border_width=0,
            fg_color=fg_color,
            bg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            text_color=text_color,
            command=command,
        )
        text_btn.pack(side="left", fill="both", expand=True, padx=(0, 8), pady=1)

        def _sync_row_fill(fill_hex: str):
            if not row.winfo_exists():
                return
            row.configure(fg_color=fill_hex)
            if text_btn.winfo_exists():
                text_btn.configure(fg_color=fill_hex)

        def _on_enter(_e):
            _sync_row_fill(THEME["bg_card_hover"])

        def _on_leave(_e):
            _sync_row_fill(getattr(row, "_nav_fg", fg_color))

        row._nav_fg = fg_color
        row._nav_icon = icon_lbl
        row._nav_btn = text_btn
        for w in (row, icon_lbl, text_btn):
            w.bind("<Enter>", _on_enter, add="+")
            w.bind("<Leave>", _on_leave, add="+")
            if w is not text_btn:
                w.bind("<ButtonPress-1>", lambda _e, cmd=command: cmd(), add="+")

        return row

    def _set_nav_button_style(self, row, fg_color: str, text_color: str, icon_color: str | None = None):
        if row is None or not row.winfo_exists():
            return
        row._nav_fg = fg_color
        row.configure(fg_color=fg_color, bg_color=THEME["bg_panel"])
        if hasattr(row, "_nav_icon") and row._nav_icon.winfo_exists():
            row._nav_icon.configure(text_color=icon_color or text_color, fg_color="transparent")
        if hasattr(row, "_nav_btn") and row._nav_btn.winfo_exists():
            row._nav_btn.configure(text_color=text_color, fg_color=fg_color)

    def _set_nav_button_text(self, row, label_text: str):
        if row is not None and row.winfo_exists() and hasattr(row, "_nav_btn") and row._nav_btn.winfo_exists():
            row._nav_btn.configure(text=label_text)

    def build_ui(self):
        # Clean Top Header Bar with Double-Size Display Title & Hamburger Menu on Right
        top_bar = ctk.CTkFrame(
            self,
            fg_color=THEME["bg_panel"],
            border_width=0,
            corner_radius=16,
            height=86,
        )
        top_bar.pack(fill="x", padx=14, pady=(12, 8))
        top_bar.pack_propagate(False)

        title_row = ctk.CTkFrame(top_bar, fg_color="transparent")
        title_row.pack(fill="both", expand=True, padx=18, pady=6)

        left_hdr = ctk.CTkFrame(title_row, fg_color="transparent")
        left_hdr.pack(side="left", fill="y")

        ctk.CTkLabel(
            left_hdr,
            text="ROCKY FOTESEN // CRATE DIGGER",
            font=(FONT_DISPLAY, 52),
            text_color=THEME["accent_amber"],
        ).pack(side="left", padx=(0, 14))

        self.hamburger_btn = ctk.CTkButton(
            title_row,
            text="≡",
            font=(FONT_MONO, 22, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_amber"],
            text_color=THEME["accent_amber"],
            height=46,
            width=52,
            corner_radius=8,
            command=self._open_hamburger_menu,
        )
        self.hamburger_btn.pack(side="right", pady=4)

        self.random_album_btn = ctk.CTkButton(
            title_row,
            text="DIG IN THE CRATES!",
            font=(FONT_MONO, 12, "bold"),
            fg_color=THEME["selected_bg"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            text_color=THEME["accent_amber"],
            height=46,
            width=192,
            corner_radius=8,
            command=self.dig_random_album,
        )
        self.random_album_btn.pack(side="right", padx=(0, 10), pady=4)

        self.hamburger_window = None

        # Real-Time Progress & Telemetry Strip anchored at the bottom underneath the player
        progress_strip = ctk.CTkFrame(
            self,
            fg_color=THEME["bg_panel"],
            border_width=0,
            corner_radius=14,
            height=44,
        )
        progress_strip.pack(side="bottom", fill="x", padx=14, pady=(0, 12))
        progress_strip.pack_propagate(False)

        top_telemetry = ctk.CTkFrame(progress_strip, fg_color="transparent")
        top_telemetry.pack(fill="both", expand=True, padx=12, pady=(4, 2))

        self._last_status_message = (
            "SYS // Right-click any song to Save · Click or drag waveform to seek · Non-destructive read-only playback."
        )
        self._last_status_color = THEME["text_secondary"]
        self._status_hover_active = False

        self.status_lbl = ctk.CTkLabel(
            top_telemetry,
            text=self._last_status_message,
            font=(FONT_MONO, 11),
            text_color=THEME["text_secondary"],
            anchor="w",
        )
        self.status_lbl.pack(side="left", fill="x", expand=True)

        for _sb_w in (progress_strip, top_telemetry, self.status_lbl):
            _sb_w.bind("<Enter>", lambda _e: self._on_status_bar_hover_enter(), add="+")
            _sb_w.bind("<Leave>", lambda _e: self._on_status_bar_hover_leave(), add="+")

        self.progress_pct_lbl = ctk.CTkLabel(
            top_telemetry,
            text="",
            font=(FONT_MONO, 11, "bold"),
            text_color=THEME["accent_amber"],
            width=64,
            anchor="e",
        )

        self.progress_bar = ctk.CTkProgressBar(
            progress_strip,
            height=10,
            corner_radius=5,
            fg_color=THEME["bg_app"],
            progress_color=THEME["accent_magenta"],
        )
        self.progress_bar.set(0.0)

        # Body Split: Sidebar spans full height on left; Main Panel + Player Dock stack on right
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(side="top", fill="both", expand=True, padx=14, pady=(0, 8))
        body.grid_columnconfigure(0, weight=0, minsize=0)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=0)

        # Left Sidebar goes all the way to the bottom of the body
        self.sidebar = ctk.CTkFrame(
            body,
            fg_color=THEME["bg_panel"],
            border_width=0,
            corner_radius=16,
            width=self._sidebar_expanded_width,
        )
        sidebar = self.sidebar
        sidebar.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, 10))
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(0, weight=1)

        self.sidebar_full_body = ctk.CTkFrame(sidebar, fg_color="transparent")
        self.sidebar_full_body.grid(row=0, column=0, sticky="nsew", padx=2, pady=2)
        self.sidebar_full_body.grid_columnconfigure(0, weight=1)
        self.sidebar_full_body.grid_rowconfigure(0, weight=0)
        self.sidebar_full_body.grid_rowconfigure(1, weight=1)
        self.sidebar_full_body.grid_rowconfigure(2, weight=0)

        _grip_icons = self._get_two_line_handle_icons("vertical")
        _h_grip_icons = self._get_two_line_handle_icons("horizontal")
        self.sidebar_toggle_btn = ctk.CTkButton(
            sidebar,
            text="",
            image=_grip_icons["idle"],
            width=10,
            height=42,
            corner_radius=0,
            border_width=0,
            fg_color="transparent",
            bg_color="transparent",
            hover_color=THEME["bg_panel"],
            hover=False,
            command=self.toggle_sidebar_minimized,
        )
        self._bind_two_line_handle_hover(self.sidebar_toggle_btn, "vertical")
        self.sidebar_toggle_btn.place(relx=1.0, rely=0.5, x=0, anchor="e")
        self.sidebar_toggle_btn.lift()

        # Section 1: Library Views
        self.library_views_section = ctk.CTkFrame(self.sidebar_full_body, fg_color="transparent")
        self.library_views_section.grid(row=0, column=0, sticky="ew", padx=0, pady=(6, 4))

        ctk.CTkLabel(
            self.library_views_section,
            text="LIBRARY VIEWS",
            font=(FONT_DISPLAY, 18),
            text_color=THEME["wave_played"],
            anchor="w",
        ).pack(fill="x", padx=12, pady=(6, 4))

        self.nav_albums_btn = self._build_aligned_nav_button(
            self.library_views_section,
            icon_char="⊞",
            label_text="ALBUMS",
            command=self.switch_to_albums_view,
            fg_color=THEME["selected_bg"],
            text_color=THEME["accent_amber"],
            icon_color=THEME["accent_amber"],
            pady=2,
        )

        self.nav_tracks_btn = self._build_aligned_nav_button(
            self.library_views_section,
            icon_char="≡",
            label_text="ALL TRACKS",
            command=self.switch_to_all_tracks_view,
            fg_color=THEME["bg_card"],
            text_color=THEME["text_primary"],
            icon_color=THEME["accent_amber"],
            pady=(2, 2),
        )

        self.nav_session_btn = self._build_aligned_nav_button(
            self.library_views_section,
            icon_char="◔",
            label_text="SESSION SET (0)",
            command=self.switch_to_session_history_view,
            fg_color=THEME["bg_card"],
            text_color=THEME["text_primary"],
            icon_color=THEME["accent_amber"],
            pady=(2, 2),
        )

        self.nav_favorites_btn = self._build_aligned_nav_button(
            self.library_views_section,
            icon_char="♥",
            label_text="FAVORITES (0)",
            command=self.switch_to_favorites_view,
            fg_color=THEME["bg_card"],
            text_color=THEME["text_primary"],
            icon_color=THEME["accent_amber"],
            pady=(2, 4),
        )

        # Section 2: Music Folders (Prioritized expandable middle space)
        self.music_folders_section = ctk.CTkFrame(self.sidebar_full_body, fg_color="transparent")
        self.music_folders_section.grid(row=1, column=0, sticky="nsew", padx=0, pady=(4, 4))

        folders_hdr = ctk.CTkFrame(self.music_folders_section, fg_color="transparent")
        folders_hdr.pack(fill="x", padx=12, pady=(4, 4))

        ctk.CTkLabel(
            folders_hdr,
            text="MUSIC FOLDERS",
            font=(FONT_DISPLAY, 18),
            text_color=THEME["wave_played"],
            anchor="w",
        ).pack(side="left")

        ctk.CTkButton(
            folders_hdr,
            text="+",
            font=(FONT_DISPLAY, 18),
            height=24,
            width=24,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_amber"],
            command=self.add_music_folder,
        ).pack(side="left", padx=(6, 0))

        self.folders_scroll = ctk.CTkScrollableFrame(
            self.music_folders_section,
            fg_color="transparent",
            scrollbar_fg_color=THEME["bg_app"],
            scrollbar_button_color=THEME["accent_amber"],
            scrollbar_button_hover_color=THEME["accent_amber"],
        )
        try:
            self.folders_scroll._scrollbar.grid_remove()
        except Exception:
            pass
        self.folders_scroll.pack(fill="both", expand=True, padx=(10, 18), pady=(2, 2))

        # Section 3: Playlists (Compact bottom section giving extra height to Music Folders)
        self.playlists_section = ctk.CTkFrame(self.sidebar_full_body, fg_color="transparent")
        self.playlists_section.grid(row=2, column=0, sticky="ew", padx=0, pady=(2, 8))

        playlists_hdr = ctk.CTkFrame(self.playlists_section, fg_color="transparent")
        playlists_hdr.pack(fill="x", padx=12, pady=(2, 2))

        ctk.CTkLabel(
            playlists_hdr,
            text="PLAYLISTS",
            font=(FONT_DISPLAY, 16),
            text_color=THEME["wave_played"],
            anchor="w",
        ).pack(side="left")

        ctk.CTkButton(
            playlists_hdr,
            text="+",
            font=(FONT_DISPLAY, 16),
            height=22,
            width=22,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_amber"],
            command=self.create_new_playlist_dialog,
        ).pack(side="left", padx=(6, 0))

        self.playlists_scroll = ctk.CTkScrollableFrame(
            self.playlists_section,
            fg_color="transparent",
            scrollbar_fg_color=THEME["bg_app"],
            scrollbar_button_color=THEME["accent_amber"],
            scrollbar_button_hover_color=THEME["accent_amber"],
            height=66,
        )
        try:
            self.playlists_scroll._scrollbar.grid_remove()
        except Exception:
            pass
        self.playlists_scroll.pack(fill="x", padx=(10, 18), pady=(0, 0))

        # Right Main Content Area (Top of right column)
        main_panel = ctk.CTkFrame(
            body,
            fg_color=THEME["bg_panel"],
            border_width=0,
            corner_radius=16,
        )
        main_panel.grid(row=0, column=1, sticky="nsew", pady=(0, 10))

        # Toolbar
        toolbar = ctk.CTkFrame(main_panel, fg_color="transparent")
        toolbar.pack(fill="x", padx=12, pady=(10, 6))

        self.back_btn = ctk.CTkButton(
            toolbar,
            text="← BACK",
            font=(FONT_MONO, 11, "bold"),
            width=124,
            height=34,
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_amber"],
            text_color=THEME["accent_amber"],
            command=self.navigate_back,
        )

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._schedule_filter())
        self.search_entry = ctk.CTkEntry(
            toolbar,
            textvariable=self.search_var,
            placeholder_text="Filter by Artist, Song, Album, Camelot Key (e.g. 8A), or BPM...",
            fg_color=THEME["bg_card"],
            border_color=THEME["border"],
            text_color=THEME["text_primary"],
            font=(FONT_UI, 12),
            height=34,
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkLabel(
            toolbar,
            text="SORT:",
            font=(FONT_MONO, 11, "bold"),
            text_color=THEME["text_secondary"],
        ).pack(side="left", padx=(0, 4))

        self.sort_menu = ctk.CTkOptionMenu(
            toolbar,
            values=[
                "Album (A → Z)",
                "Artist (A → Z)",
                "Song (A → Z)",
                "Harmonic Key (1A → 12B)",
                "Key Difference (Closest)",
                "BPM (Low → High)",
                "BPM (High → Low)",
            ],
            command=self.on_sort_dropdown_changed,
            fg_color=THEME["bg_card"],
            button_color=THEME["bg_elevated"],
            button_hover_color=THEME["bg_card_hover"],
            dropdown_fg_color=THEME["bg_panel"],
            text_color=THEME["accent_cyan"],
            font=(FONT_MONO, 11, "bold"),
            height=34,
            width=210,
        )
        self.sort_menu.pack(side="left", padx=(0, 8))

        self.count_badge = ctk.CTkLabel(
            toolbar,
            text="0 ITEMS",
            font=(FONT_MONO, 11, "bold"),
            text_color=THEME["accent_amber"],
            fg_color=THEME["bg_card"],
            corner_radius=6,
            height=34,
            padx=12,
            pady=0,
        )
        self.count_badge.pack(side="right")

        self.era_chips_bar = ctk.CTkFrame(main_panel, fg_color="transparent", height=28)
        self.era_chips_bar.pack_propagate(False)
        self._era_chip_buttons = {}
        for era_code, era_lbl in (("ALL", "ALL ERAS"), ("60S", "60S"), ("70S", "70S"), ("80S", "80S"), ("90S+", "90S+")):
            is_act = (era_code == "ALL")
            ch_btn = ctk.CTkButton(
                self.era_chips_bar,
                text=era_lbl,
                font=(FONT_MONO, 10, "bold"),
                height=24,
                width=72 if era_code != "ALL" else 84,
                corner_radius=12,
                fg_color=THEME["selected_bg"] if is_act else THEME["bg_card"],
                hover_color=THEME["bg_card_hover"],
                text_color=THEME["accent_amber"] if is_act else THEME["text_secondary"],
                command=lambda ec=era_code: self.select_era_filter(ec),
            )
            ch_btn.pack(side="left", padx=(0, 6))
            self._era_chip_buttons[era_code] = ch_btn

        self.toggle_thumbs_btn = ctk.CTkButton(
            toolbar,
            text="THUMBS: ON",
            font=(FONT_MONO, 11, "bold"),
            width=118,
            height=34,
            corner_radius=6,
            fg_color=THEME["selected_bg"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_cyan"],
            text_color=THEME["accent_cyan"],
            command=self.toggle_track_thumbnails,
        )

        self.get_missing_art_btn = ctk.CTkButton(
            toolbar,
            text="GET MISSING ART",
            font=(FONT_MONO, 11, "bold"),
            width=148,
            height=34,
            corner_radius=6,
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_magenta"],
            text_color=THEME["accent_magenta"],
            command=self.fetch_all_missing_album_art,
        )

        # Virtual Viewport Container + Native Scrollbar
        self.viewport_wrap = ctk.CTkFrame(main_panel, fg_color="transparent")
        viewport_wrap = self.viewport_wrap
        viewport_wrap.pack(fill="both", expand=True, padx=10, pady=(0, 6))

        self.v_scrollbar_slot = ctk.CTkFrame(
            viewport_wrap,
            width=28,
            fg_color="transparent",
        )
        self.v_scrollbar_slot.pack(side="right", fill="y", padx=(4, 0), pady=2)
        self.v_scrollbar_slot.pack_propagate(False)

        self.v_scrollbar = tk.Canvas(
            self.v_scrollbar_slot,
            width=20,
            bg=THEME["bg_app"],
            highlightthickness=0,
            highlightbackground=THEME["bg_app"],
            bd=0,
            cursor="hand2",
        )
        self._v_thumb_start = 0.0
        self._v_thumb_end = 1.0
        self._v_drag_active = False
        self._v_drag_offset = 0.0
        self.v_scrollbar.bind("<Configure>", lambda _e: self._redraw_synth_v_scrollbar())
        self.v_scrollbar.bind("<ButtonPress-1>", self._on_synth_v_scroll_press)
        self.v_scrollbar.bind("<B1-Motion>", self._on_synth_v_scroll_drag)
        self.v_scrollbar.bind("<ButtonRelease-1>", self._on_synth_v_scroll_release)
        self.v_scrollbar.bind("<Enter>", lambda _e: self._on_v_scrollbar_hover_enter(), add="+")
        self.v_scrollbar.bind("<Leave>", lambda _e: self._on_v_scrollbar_hover_leave(), add="+")
        self.v_scrollbar_slot.bind("<Enter>", lambda _e: self._on_v_scrollbar_hover_enter(), add="+")
        self.v_scrollbar_slot.bind("<Leave>", lambda _e: self._on_v_scrollbar_hover_leave(), add="+")

        self.viewport = ctk.CTkFrame(viewport_wrap, fg_color="transparent")
        self.viewport.pack(side="left", fill="both", expand=True)
        self.viewport.bind("<MouseWheel>", self._on_viewport_wheel)

        self.albums_grid_container = ctk.CTkFrame(self.viewport, fg_color="transparent")
        self.albums_grid_container.bind("<MouseWheel>", self._on_viewport_wheel)

        self.detail_and_tracks_container = ctk.CTkFrame(self.viewport, fg_color="transparent")
        self.detail_and_tracks_container.bind("<MouseWheel>", self._on_viewport_wheel)

        self._build_album_detail_banner()
        self._build_fast_canvas_track_table()
        self._build_virtual_album_grid_pool()

        # Bottom Paging Bar
        pager_bar = ctk.CTkFrame(
            main_panel,
            fg_color=THEME["bg_card"],
            height=32,
            corner_radius=6,
        )
        pager_bar.pack(fill="x", padx=12, pady=(0, 8))
        pager_bar.pack_propagate(False)

        self.page_info_lbl = ctk.CTkLabel(
            pager_bar,
            text="Showing 0–0 of 0",
            font=(FONT_MONO, 11),
            text_color=THEME["text_secondary"],
        )
        self.page_info_lbl.pack(side="left", padx=10)

        self.album_alpha_bar = ctk.CTkFrame(
            pager_bar,
            fg_color="transparent",
        )
        self._album_alpha_buttons = {}
        for _ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            _abtn = ctk.CTkButton(
                self.album_alpha_bar,
                text=_ch,
                width=22,
                height=24,
                corner_radius=4,
                font=(FONT_MONO, 10, "bold"),
                fg_color="transparent",
                hover_color=THEME["bg_card_hover"],
                text_color=THEME["accent_amber"],
                command=lambda letter=_ch: self.scroll_albums_to_letter(letter),
            )
            _abtn.pack(side="left", padx=0)
            self._album_alpha_buttons[_ch] = _abtn

        self.album_size_plus_btn = ctk.CTkButton(
            pager_bar,
            text="+",
            width=34,
            height=24,
            font=(FONT_MONO, 12, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_amber"],
            command=self.increase_album_size,
        )
        self.album_size_plus_btn.pack(side="right", padx=(4, 8))

        self.album_size_minus_btn = ctk.CTkButton(
            pager_bar,
            text="−",
            width=34,
            height=24,
            font=(FONT_MONO, 12, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_amber"],
            command=self.decrease_album_size,
        )
        self.album_size_minus_btn.pack(side="right", padx=4)

        self.remove_from_pl_btn = ctk.CTkButton(
            pager_bar,
            text="− REMOVE FROM PLAYLIST",
            width=180,
            height=24,
            font=(FONT_MONO, 10, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["accent_red"],
            text_color=THEME["text_secondary"],
            command=self.remove_selected_from_active_playlist,
        )

        self.save_pl_zip_btn = ctk.CTkButton(
            pager_bar,
            text="SAVE AS ZIP",
            width=145,
            height=24,
            font=(FONT_MONO, 10, "bold"),
            fg_color=THEME["selected_bg"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_cyan"],
            text_color=THEME["accent_cyan"],
            command=self.save_playlist_as_zip,
        )

        self.clear_sel_btn = ctk.CTkButton(
            pager_bar,
            text="× CLEAR SELECTION",
            width=150,
            height=24,
            font=(FONT_MONO, 10, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["text_secondary"],
            command=self.clear_all_selections,
        )
        self.clear_sel_btn.pack(side="right", padx=8)

        # Dual-Deck DJ Playback Dock aligned under the right main panel
        self._player_dock_height = 242
        self._player_mini_height = 42
        self.player_dock = ctk.CTkFrame(
            body,
            fg_color=THEME["bg_panel"],
            border_width=0,
            corner_radius=16,
            height=self._player_dock_height,
        )
        player_dock = self.player_dock
        player_dock.grid(row=1, column=1, sticky="ew")
        player_dock.pack_propagate(False)

        self.player_full_body = ctk.CTkFrame(player_dock, fg_color="transparent")
        self.player_full_body.pack(side="left", fill="both", expand=True, padx=2, pady=2)

        self.player_mini_bar = ctk.CTkFrame(player_dock, fg_color="transparent")

        self.mini_prev_btn = ctk.CTkButton(
            self.player_mini_bar,
            text="⏮",
            width=30,
            height=26,
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_cyan"],
            command=self.play_prev,
        )
        self.mini_prev_btn.pack(side="left", padx=(14, 3), pady=8)

        self.mini_play_pause_btn = ctk.CTkButton(
            self.player_mini_bar,
            text="▶",
            width=34,
            height=26,
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["accent_amber"],
            hover_color=THEME["accent_amber_hover"],
            text_color="#090A14",
            command=self.toggle_play_pause,
        )
        self.mini_play_pause_btn.pack(side="left", padx=3, pady=8)

        self.mini_next_btn = ctk.CTkButton(
            self.player_mini_bar,
            text="⏭",
            width=30,
            height=26,
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_cyan"],
            command=lambda: self.play_next(manual_skip=True),
        )
        self.mini_next_btn.pack(side="left", padx=(3, 10), pady=8)

        self.mini_track_lbl = ctk.CTkLabel(
            self.player_mini_bar,
            text="NO TRACK PLAYING",
            font=(FONT_MONO, 11, "bold"),
            text_color=THEME["text_primary"],
            anchor="w",
        )
        self.mini_track_lbl.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=8)

        self.mini_restore_btn = ctk.CTkButton(
            self.player_mini_bar,
            text="",
            image=_h_grip_icons["idle"],
            width=26,
            height=14,
            corner_radius=4,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            command=self.toggle_player_minimized,
        )
        self._bind_two_line_handle_hover(self.mini_restore_btn, "horizontal")
        self.mini_restore_btn.place(relx=0.5, rely=0.0, y=2, anchor="n")
        self.mini_restore_btn.lift()

        self.mini_time_lbl = ctk.CTkLabel(
            self.player_mini_bar,
            text="0:00 / 0:00",
            font=(FONT_MONO, 11, "bold"),
            text_color=THEME["text_secondary"],
            anchor="e",
        )
        self.mini_time_lbl.pack(side="right", padx=(0, 8), pady=8)



        init_cov_sz = self._current_np_cover_size()

        # Left: Now Playing Album Art + Clickable Artist/Album & Track Metadata (matched to wave_wrap height)
        now_card = ctk.CTkFrame(
            self.player_full_body,
            fg_color=THEME["bg_card"],
            border_width=0,
            border_color=THEME["border_subtle"],
            corner_radius=10,
            width=396,
            height=196,
        )
        now_card.pack(side="left", padx=(12, 8), pady=12)
        now_card.pack_propagate(False)

        # Center both cover box (131x131) and info column symmetrically inside the 176px card
        # so the top edge of the text aligns flush with the top edge of the cover art
        self.now_cover_box = ctk.CTkFrame(now_card, fg_color="transparent", width=init_cov_sz, height=init_cov_sz)
        self.now_cover_box.pack(side="left", anchor="center", padx=(14, 12))
        self.now_cover_box.pack_propagate(False)

        self.now_cover_lbl = ctk.CTkLabel(
            self.now_cover_box,
            text="",
            image=self.get_now_playing_cover_ctk("LP", None, size=init_cov_sz),
            width=init_cov_sz,
            height=init_cov_sz,
        )
        self.now_cover_lbl.place(x=0, y=0)

        self.now_get_art_menu = self._create_get_art_dropdown(self.now_cover_box, "", "", "")

        now_info = ctk.CTkFrame(now_card, fg_color="transparent", height=init_cov_sz)
        now_info.pack(side="left", anchor="center", fill="x", expand=True, padx=(0, 12))
        now_info.pack_propagate(False)

        # Pin bottom rating/action bar to the exact bottom edge of the cover art height
        rating_fav_row = ctk.CTkFrame(now_info, fg_color="transparent", height=22)
        rating_fav_row.pack(side="bottom", fill="x", padx=0, pady=0)
        rating_fav_row.pack_propagate(False)

        now_hdr_row = ctk.CTkFrame(now_info, fg_color="transparent", height=13)
        now_hdr_row.pack(fill="x", padx=0, pady=(0, 1))
        now_hdr_row.pack_propagate(False)

        ctk.CTkLabel(
            now_hdr_row,
            text="NOW PLAYING",
            font=(FONT_MONO, 9, "bold"),
            text_color=THEME["accent_magenta"],
            anchor="nw",
            height=13,
            padx=0,
            pady=0,
        ).pack(side="left", padx=0, pady=0)

        self.now_title_lbl = ctk.CTkLabel(
            now_info,
            text="NO TRACK PLAYING",
            font=(FONT_UI, 13, "bold"),
            text_color=THEME["text_primary"],
            anchor="nw",
            justify="left",
            wraplength=196,
            padx=0,
            pady=0,
        )
        self.now_title_lbl.pack(fill="x", padx=0, pady=(0, 1))

        # Use flush-left clickable CTkLabels (zero internal button/vertical inset) so rows sit tightly together
        self.now_artist_btn = ctk.CTkLabel(
            now_info,
            text="",
            anchor="w",
            justify="left",
            fg_color="transparent",
            text_color=THEME["accent_amber"],
            font=(FONT_UI, 11, "bold"),
            wraplength=196,
            height=16,
            padx=0,
            pady=0,
            cursor="hand2",
        )
        self.now_artist_btn.pack(fill="x", padx=0, pady=(0, 0))
        self.now_artist_btn.bind("<ButtonPress-1>", lambda _e: self._on_now_playing_artist_click())
        self.now_artist_btn.bind(
            "<Enter>",
            lambda _e: self.now_artist_btn.configure(font=(FONT_UI, 11, "bold underline")) if self.now_artist_btn.cget("text") else None,
        )
        self.now_artist_btn.bind(
            "<Leave>",
            lambda _e: self.now_artist_btn.configure(font=(FONT_UI, 11, "bold")),
        )

        self.now_album_btn = ctk.CTkLabel(
            now_info,
            text="",
            anchor="w",
            justify="left",
            fg_color="transparent",
            text_color=THEME["accent_cyan"],
            font=(FONT_UI, 11, "underline"),
            wraplength=196,
            height=16,
            padx=0,
            pady=0,
            cursor="hand2",
        )
        self.now_album_btn.pack(fill="x", padx=0, pady=(0, 1))
        self.now_album_btn.bind("<ButtonPress-1>", lambda _e: self._on_now_playing_album_click())
        self.now_album_btn.bind(
            "<Enter>",
            lambda _e: self.now_album_btn.configure(text_color=THEME["accent_amber"]) if self.now_album_btn.cget("text") else None,
        )
        self.now_album_btn.bind(
            "<Leave>",
            lambda _e: self.now_album_btn.configure(text_color=THEME["accent_cyan"]),
        )



        self._hover_star_rating = 0
        self._star_fill_levels = [0.0, 0.0, 0.0, 0.0, 0.0]
        self._star_anim_after_id = None
        self._star_canvas_img = None
        self.now_star_canvas = tk.Canvas(
            rating_fav_row,
            width=114,
            height=22,
            bg=THEME["bg_card"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.now_star_canvas.pack(side="left", padx=(0, 2))
        self.now_star_canvas.bind("<Motion>", self._on_now_playing_star_canvas_motion)
        self.now_star_canvas.bind("<Leave>", lambda _e: self._on_now_playing_star_leave())
        self.now_star_canvas.bind("<ButtonPress-1>", self._on_now_playing_star_canvas_click)

        self.now_fav_btn = ctk.CTkButton(
            rating_fav_row,
            text="",
            image=get_silhouette_ctk("heart", 15, THEME["accent_amber"], filled=False),
            width=26,
            height=22,
            corner_radius=4,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_amber"],
            command=self._on_now_playing_fav_click,
        )
        self.now_fav_btn.pack(side="right", padx=(4, 0))

        self.now_add_pl_btn = ctk.CTkButton(
            rating_fav_row,
            text="",
            image=get_silhouette_ctk("playlist_add", 15, THEME["accent_amber"], filled=True),
            width=30,
            height=22,
            corner_radius=4,
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_amber"],
            command=self._on_now_playing_add_to_playlist_click,
        )
        self.now_add_pl_btn.pack(side="right", padx=(0, 3))

        self.player_toggle_size_btn = ctk.CTkButton(
            player_dock,
            text="",
            image=_h_grip_icons["idle"],
            width=26,
            height=14,
            corner_radius=4,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            command=self.toggle_player_minimized,
        )
        self._bind_two_line_handle_hover(self.player_toggle_size_btn, "horizontal")
        self.player_toggle_size_btn.place(relx=0.5, rely=0.0, y=2, anchor="n")
        self.player_toggle_size_btn.lift()

        # Center-Left: Compact Transport + SEQ/XFADE + Volume Fader
        transport = ctk.CTkFrame(self.player_full_body, fg_color="transparent")
        transport.pack(side="left", padx=(2, 10), pady=(14, 10))

        btn_top = ctk.CTkFrame(transport, fg_color="transparent")
        btn_top.pack(anchor="center", pady=(2, 6))

        t_icons = self._get_transport_icons()
        self._play_pause_logical_state = "▶"

        ctk.CTkButton(
            btn_top,
            text="",
            image=t_icons["prev"],
            width=34,
            height=34,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            command=self.play_prev,
        ).pack(side="left", padx=1)

        self.play_pause_btn = ctk.CTkButton(
            btn_top,
            text="",
            image=t_icons["play"],
            width=36,
            height=36,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            command=self.toggle_play_pause,
        )
        self.play_pause_btn.pack(side="left", padx=2)

        ctk.CTkButton(
            btn_top,
            text="",
            image=t_icons["stop"],
            width=34,
            height=34,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            command=self.stop_playback,
        ).pack(side="left", padx=1)

        ctk.CTkButton(
            btn_top,
            text="",
            image=t_icons["next"],
            width=34,
            height=34,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            command=lambda: self.play_next(manual_skip=True),
        ).pack(side="left", padx=1)

        btn_bot = ctk.CTkFrame(transport, fg_color="transparent")
        btn_bot.pack(anchor="center", pady=(2, 6))

        self.play_mode_btn = ctk.CTkButton(
            btn_bot,
            text="→ SEQ",
            width=82,
            height=26,
            font=(FONT_MONO, 9, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["border"],
            text_color=THEME["text_primary"],
            command=self.cycle_play_mode,
        )
        self.play_mode_btn.pack(side="left", padx=(2, 3))

        self.xfade_btn = ctk.CTkButton(
            btn_bot,
            text="🎚 BLEND 4s",
            width=86,
            height=26,
            font=(FONT_MONO, 9, "bold"),
            fg_color=THEME["selected_bg"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_magenta"],
            text_color=THEME["accent_magenta"],
            command=self.cycle_crossfade_duration,
        )
        self.xfade_btn.pack(side="left", padx=2)
        self._attach_hover_tooltip(self.play_mode_btn, self._get_play_mode_tooltip_text)
        self._attach_hover_tooltip(self.xfade_btn, self._get_blend_tooltip_text)

        # Volume Fader tucked directly underneath the transport buttons
        vol_box = ctk.CTkFrame(transport, fg_color="transparent")
        vol_box.pack(anchor="center", pady=(4, 0))

        ctk.CTkLabel(
            vol_box,
            text="VOL",
            font=(FONT_MONO, 10, "bold"),
            text_color=THEME["accent_amber"],
        ).pack(side="left", padx=(0, 6))

        self.vol_slider = ctk.CTkSlider(
            vol_box,
            from_=0.0,
            to=1.0,
            width=136,
            progress_color=THEME["accent_amber"],
            button_color=THEME["accent_magenta"],
            command=self.player.set_volume,
        )
        self.vol_slider.set(0.85)
        self.vol_slider.pack(side="left")

        self.transport_key_bpm_lbl = ctk.CTkLabel(
            transport,
            text="",
            font=(FONT_MONO, 10, "bold"),
            text_color=THEME["accent_cyan"],
            anchor="center",
            justify="center",
            wraplength=184,
            height=16,
            padx=0,
            pady=0,
        )
        self.transport_key_bpm_lbl.pack(anchor="center", pady=(3, 0))

        self.transport_inline_hint_lbl = ctk.CTkLabel(
            transport,
            text="",
            font=(FONT_MONO, 9),
            text_color=THEME["text_secondary"],
            anchor="center",
            justify="center",
            wraplength=205,
            height=24,
            padx=2,
            pady=0,
        )
        self.transport_inline_hint_lbl.pack(anchor="center", pady=(2, 0))



        # Wide Mirrored Waveform Scrubber filling the entire right side of the dock
        self.wave_wrap = ctk.CTkFrame(
            self.player_full_body,
            fg_color=THEME["bg_card"],
            border_width=0,
            border_color=THEME["border"],
            corner_radius=10,
            height=196,
        )
        wave_wrap = self.wave_wrap
        wave_wrap.pack(side="left", fill="x", expand=True, padx=(6, 12), pady=12)
        wave_wrap.pack_propagate(False)

        self.next_up_strip = ctk.CTkFrame(wave_wrap, fg_color="transparent", height=22)
        self.next_up_strip.pack(fill="x", padx=12, pady=(8, 0))
        self.next_up_strip.pack_propagate(False)

        self.next_up_lbl = ctk.CTkLabel(
            self.next_up_strip,
            text="",
            font=(FONT_MONO, 9, "bold"),
            text_color=THEME["text_muted"],
            anchor="w",
        )
        self.next_up_lbl.pack(side="left", padx=(0, 4))

        self.next_up_chips_box = ctk.CTkFrame(self.next_up_strip, fg_color="transparent")
        self.next_up_chips_box.pack(side="left", padx=(0, 2))

        self.next_up_nav_row = ctk.CTkFrame(wave_wrap, fg_color="transparent", height=24)
        self.next_up_nav_row.pack(fill="x", padx=12, pady=(2, 0))
        self.next_up_nav_row.pack_propagate(False)

        self.prev_next_up_btn = ctk.CTkButton(
            self.next_up_nav_row,
            text="",
            image=get_silhouette_ctk("prev", 14, _dim_hex_color(THEME["accent_amber"], 0.65), filled=True),
            width=26,
            height=22,
            corner_radius=5,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            text_color=_dim_hex_color(THEME["accent_amber"], 0.65),
            command=self._prev_queued_next_up_track,
        )

        self.skip_next_up_btn = ctk.CTkButton(
            self.next_up_nav_row,
            text="",
            image=get_silhouette_ctk("next", 14, _dim_hex_color(THEME["accent_amber"], 0.65), filled=True),
            width=26,
            height=22,
            corner_radius=5,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            text_color=_dim_hex_color(THEME["accent_amber"], 0.65),
            command=self._skip_queued_next_up_track,
        )
        self._bind_next_up_clickable()

        self.waveform_canvas = tk.Canvas(
            wave_wrap,
            bg=THEME["bg_card"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.waveform_canvas.pack(fill="both", expand=True, padx=10, pady=(2, 2))

        wave_bottom_bar = ctk.CTkFrame(wave_wrap, fg_color="transparent", height=24)
        wave_bottom_bar.pack(fill="x", padx=12, pady=(0, 8))
        wave_bottom_bar.pack_propagate(False)

        self.elapsed_lbl = ctk.CTkLabel(
            wave_bottom_bar,
            text="0:00",
            font=(FONT_MONO, 13, "bold"),
            text_color=THEME["wave_played"],
            anchor="w",
        )
        self.elapsed_lbl.pack(side="left")

        self.total_time_lbl = ctk.CTkLabel(
            wave_bottom_bar,
            text="0:00",
            font=(FONT_MONO, 13, "bold"),
            text_color=THEME["wave_played"],
            anchor="e",
        )
        self.total_time_lbl.pack(side="right")
        self.waveform_canvas.bind("<Configure>", lambda _e: self._draw_waveform_scrubber())
        self.waveform_canvas.bind("<ButtonPress-1>", self._on_waveform_seek_event)
        self.waveform_canvas.bind("<B1-Motion>", self._on_waveform_seek_event)
        self.waveform_canvas.bind("<Motion>", self._on_waveform_hover_move)
        self.waveform_canvas.bind("<Leave>", self._on_waveform_hover_leave)

        # --- Fullscreen Now Playing Art & Visualizer Overlay ---
        self.fs_overlay = ctk.CTkFrame(
            self,
            fg_color=THEME["bg_app"],
            corner_radius=0,
        )
        self.fs_bg_canvas = tk.Canvas(
            self.fs_overlay,
            bg=THEME["bg_app"],
            highlightthickness=0,
            bd=0,
        )
        self.fs_overlay.bind("<Configure>", lambda _e: self._schedule_blurred_backdrop_update())

        # Top Bar inside Fullscreen Stage
        fs_top = ctk.CTkFrame(
            self.fs_overlay,
            fg_color=THEME["bg_panel"],
            border_width=0,
            border_color=THEME["border"],
            corner_radius=10,
            height=58,
        )
        fs_top.pack(fill="x", padx=28, pady=(22, 14))
        fs_top.pack_propagate(False)

        ctk.CTkLabel(
            fs_top,
            text="ROCKY FOTESEN // CRATE DIGGER — STAGE VIEW",
            font=(FONT_DISPLAY, 20),
            text_color=THEME["accent_amber"],
        ).pack(side="left", padx=18)

        ctk.CTkButton(
            fs_top,
            text="× EXIT FULLSCREEN (ESC)",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["accent_red"],
            border_width=0,
            border_color=THEME["accent_magenta"],
            text_color=THEME["text_primary"],
            height=36,
            width=195,
            command=self.exit_now_playing_fullscreen,
        ).pack(side="right", padx=(6, 14))

        self.fs_hamburger_btn = ctk.CTkButton(
            fs_top,
            text="≡",
            font=(FONT_MONO, 18, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_amber"],
            text_color=THEME["accent_amber"],
            height=36,
            width=42,
            corner_radius=8,
            command=self._open_fs_hamburger_menu,
        )
        self.fs_hamburger_btn.pack(side="right", padx=(0, 6))

        # Center Stage: Large Album Cover + Track Details
        fs_center = ctk.CTkFrame(
            self.fs_overlay,
            fg_color=THEME["bg_panel"],
            border_width=0,
            border_color=THEME["border"],
            corner_radius=16,
        )
        fs_center.pack(fill="both", expand=True, padx=28, pady=(0, 16))

        fs_stage_inner = ctk.CTkFrame(fs_center, fg_color="transparent")
        fs_stage_inner.place(relx=0.5, rely=0.5, anchor="center")

        fs_art_frame = ctk.CTkFrame(
            fs_stage_inner,
            fg_color=THEME["bg_card"],
            border_width=0,
            border_color=THEME["accent_magenta"],
            corner_radius=14,
            width=460,
            height=460,
        )
        fs_art_frame.pack(side="left", padx=(0, 44))
        fs_art_frame.pack_propagate(False)

        self.fs_cover_lbl = ctk.CTkLabel(
            fs_art_frame,
            text="",
            image=self.get_fullscreen_cover_ctk(None, size=440),
            width=440,
            height=440,
        )
        self.fs_cover_lbl.pack(padx=10, pady=10)

        fs_meta_col = ctk.CTkFrame(fs_stage_inner, fg_color="transparent", width=620)
        fs_meta_col.pack(side="left", fill="y", pady=16)

        ctk.CTkLabel(
            fs_meta_col,
            text="NOW SPINNING",
            font=(FONT_MONO, 13, "bold"),
            text_color=THEME["accent_magenta"],
            anchor="w",
        ).pack(fill="x", pady=(8, 8))

        self.fs_artist_lbl = ctk.CTkLabel(
            fs_meta_col,
            text="READY TO SPIN",
            font=(FONT_MONO, 18, "bold"),
            text_color=THEME["accent_amber"],
            anchor="w",
            justify="left",
            wraplength=600,
        )
        self.fs_artist_lbl.pack(fill="x", pady=(0, 8))

        self.fs_title_lbl = ctk.CTkLabel(
            fs_meta_col,
            text="NO TRACK PLAYING",
            font=(FONT_DISPLAY, 38),
            text_color=THEME["text_primary"],
            anchor="w",
            justify="left",
            wraplength=600,
        )
        self.fs_title_lbl.pack(fill="x", pady=(0, 12))

        self.fs_album_lbl = ctk.CTkLabel(
            fs_meta_col,
            text="Select a track from your crate to begin",
            font=(FONT_UI, 18),
            text_color=THEME["text_secondary"],
            anchor="w",
            justify="left",
            wraplength=600,
        )
        self.fs_album_lbl.pack(fill="x", pady=(0, 22))

        fs_badges = ctk.CTkFrame(fs_meta_col, fg_color="transparent")
        fs_badges.pack(anchor="w")

        self.fs_key_badge = ctk.CTkLabel(
            fs_badges,
            text="—",
            font=(FONT_MONO, 15, "bold"),
            text_color="#FFFFFF",
            fg_color=THEME["bg_elevated"],
            corner_radius=8,
            padx=16,
            pady=8,
        )
        self.fs_key_badge.pack(side="left", padx=(0, 12))

        self.fs_bpm_badge = ctk.CTkLabel(
            fs_badges,
            text="—",
            font=(FONT_MONO, 15, "bold"),
            text_color=THEME["accent_cyan"],
            fg_color=THEME["bg_card"],
            corner_radius=8,
            padx=16,
            pady=8,
        )
        self.fs_bpm_badge.pack(side="left")

        # Bottom Dock inside Fullscreen Stage: Wide Mirrored Waveform + Transport
        fs_dock = ctk.CTkFrame(
            self.fs_overlay,
            fg_color=THEME["bg_panel"],
            border_width=0,
            border_color=THEME["border"],
            corner_radius=12,
            height=168,
        )
        fs_dock.pack(fill="x", padx=28, pady=(0, 24))
        fs_dock.pack_propagate(False)

        fs_transport = ctk.CTkFrame(fs_dock, fg_color="transparent")
        fs_transport.pack(side="left", padx=(20, 16), pady=16)

        fs_btn_top = ctk.CTkFrame(fs_transport, fg_color="transparent")
        fs_btn_top.pack(anchor="center", pady=(4, 10))

        ctk.CTkButton(
            fs_btn_top,
            text="",
            image=t_icons["prev"],
            width=46,
            height=46,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            command=self.play_prev,
        ).pack(side="left", padx=4)

        self.fs_play_pause_btn = ctk.CTkButton(
            fs_btn_top,
            text="",
            image=t_icons["play"],
            width=50,
            height=50,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            command=self.toggle_play_pause,
        )
        self.fs_play_pause_btn.pack(side="left", padx=5)

        ctk.CTkButton(
            fs_btn_top,
            text="",
            image=t_icons["stop"],
            width=46,
            height=46,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            command=self.stop_playback,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            fs_btn_top,
            text="",
            image=t_icons["next"],
            width=46,
            height=46,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            command=lambda: self.play_next(manual_skip=True),
        ).pack(side="left", padx=4)

        fs_btn_bot = ctk.CTkFrame(fs_transport, fg_color="transparent")
        fs_btn_bot.pack(anchor="center")

        self.fs_play_mode_btn = ctk.CTkButton(
            fs_btn_bot,
            text="→ SEQ",
            width=126,
            height=34,
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["border"],
            text_color=THEME["text_primary"],
            command=self.cycle_play_mode,
        )
        self.fs_play_mode_btn.pack(side="left", padx=(4, 6))

        self.fs_xfade_btn = ctk.CTkButton(
            fs_btn_bot,
            text="🎚 BLEND 4s",
            width=114,
            height=34,
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["selected_bg"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_magenta"],
            text_color=THEME["accent_magenta"],
            command=self.cycle_crossfade_duration,
        )
        self.fs_xfade_btn.pack(side="left", padx=4)
        self._attach_hover_tooltip(self.fs_play_mode_btn, self._get_play_mode_tooltip_text)
        self._attach_hover_tooltip(self.fs_xfade_btn, self._get_blend_tooltip_text)

        fs_vol_box = ctk.CTkFrame(fs_transport, fg_color="transparent")
        fs_vol_box.pack(anchor="center", pady=(8, 0))

        ctk.CTkLabel(
            fs_vol_box,
            text="VOL",
            font=(FONT_MONO, 10, "bold"),
            text_color=THEME["accent_amber"],
        ).pack(side="left", padx=(0, 8))

        self.fs_vol_slider = ctk.CTkSlider(
            fs_vol_box,
            from_=0.0,
            to=1.0,
            width=180,
            progress_color=THEME["accent_amber"],
            button_color=THEME["accent_magenta"],
            command=self._on_fs_volume_changed,
        )
        self.fs_vol_slider.set(0.85)
        self.fs_vol_slider.pack(side="left")

        fs_wave_wrap = ctk.CTkFrame(
            fs_dock,
            fg_color=THEME["bg_card"],
            border_width=0,
            border_color=THEME["border"],
            corner_radius=10,
            height=106,
        )
        fs_wave_wrap.pack(side="left", fill="x", expand=True, padx=(10, 22), pady=22)
        fs_wave_wrap.pack_propagate(False)

        self.fs_elapsed_lbl = ctk.CTkLabel(
            fs_wave_wrap,
            text="0:00",
            font=(FONT_MONO, 15, "bold"),
            text_color="#FFFFFF",
            width=68,
        )
        self.fs_elapsed_lbl.pack(side="left", padx=(12, 6))

        self.fs_total_time_lbl = ctk.CTkLabel(
            fs_wave_wrap,
            text="0:00",
            font=(FONT_MONO, 15, "bold"),
            text_color="#FFFFFF",
            width=68,
        )
        self.fs_total_time_lbl.pack(side="right", padx=(6, 12))

        self.fs_waveform_canvas = tk.Canvas(
            fs_wave_wrap,
            bg=THEME["bg_card"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.fs_waveform_canvas.pack(side="left", fill="both", expand=True, padx=6, pady=10)
        self.fs_waveform_canvas.bind("<Configure>", lambda _e: self._draw_fs_waveform_scrubber())
        self.fs_waveform_canvas.bind("<ButtonPress-1>", self._on_fs_waveform_seek_event)
        self.fs_waveform_canvas.bind("<B1-Motion>", self._on_fs_waveform_seek_event)
        self.fs_waveform_canvas.bind("<Motion>", self._on_fs_waveform_hover_move)
        self.fs_waveform_canvas.bind("<Leave>", self._on_fs_waveform_hover_leave)

        self._apply_rounded_frame_clip(top_bar, radius=16)
        self._apply_rounded_frame_clip(progress_strip, radius=14)
        self._apply_rounded_frame_clip(self.sidebar, radius=16)
        self._apply_rounded_frame_clip(main_panel, radius=16)
        self._apply_rounded_frame_clip(self.player_dock, radius=16)

        self.bind("<Escape>", lambda _e: self.exit_now_playing_fullscreen())
        self.bind("<F11>", lambda _e: self.toggle_now_playing_fullscreen())
        self.bind("<space>", self._on_hotkey_space)
        self.bind("<Left>", lambda e: self._on_hotkey_seek_nudge(e, -5.0))
        self.bind("<Right>", lambda e: self._on_hotkey_seek_nudge(e, +5.0))
        self.bind("<r>", self._on_hotkey_random_crate)
        self.bind("<R>", self._on_hotkey_random_crate)

    def _build_album_detail_banner(self):
        self.album_banner = ctk.CTkFrame(
            self.detail_and_tracks_container,
            fg_color=THEME["bg_card"],
            border_width=0,
            border_color=THEME["border"],
            corner_radius=10,
        )
        self.album_banner_cover = ctk.CTkLabel(self.album_banner, text="")
        self.album_banner_cover.pack(side="left", padx=16, pady=12)

        meta = ctk.CTkFrame(self.album_banner, fg_color="transparent")
        meta.pack(side="left", fill="both", expand=True, padx=6, pady=12)

        ctk.CTkLabel(
            meta,
            text="ALBUM // READ-ONLY · ON-DEMAND ANALYSIS",
            font=(FONT_MONO, 10, "bold"),
            text_color=THEME["accent_magenta"],
            anchor="w",
        ).pack(fill="x")

        self.album_banner_title = ctk.CTkLabel(
            meta,
            text="",
            font=(FONT_DISPLAY, 22),
            text_color=THEME["text_primary"],
            anchor="w",
        )
        self.album_banner_title.pack(fill="x", pady=(2, 2))

        self.album_banner_sub = ctk.CTkLabel(
            meta,
            text="",
            font=(FONT_UI, 12),
            text_color=THEME["text_secondary"],
            anchor="w",
        )
        self.album_banner_sub.pack(fill="x", pady=(0, 10))

        btn_strip = ctk.CTkFrame(meta, fg_color="transparent")
        btn_strip.pack(anchor="w")

        ctk.CTkButton(
            btn_strip,
            text="▷ PLAY ALBUM",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["accent_amber"],
            hover_color=THEME["accent_amber_hover"],
            text_color="#090A14",
            height=34,
            width=135,
            command=self.play_active_album,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_strip,
            text="ANALYZE THIS ALBUM (KEY & BPM)",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_cyan"],
            text_color=THEME["accent_cyan"],
            height=34,
            width=255,
            command=self.analyze_active_album,
        ).pack(side="left")

        # Artist Discography Banner (Shows all Albums with Cover Art + All Tracks below)
        self.artist_banner = ctk.CTkFrame(
            self.detail_and_tracks_container,
            fg_color=THEME["bg_card"],
            border_width=0,
            border_color=THEME["border"],
            corner_radius=10,
        )

        artist_hdr = ctk.CTkFrame(self.artist_banner, fg_color="transparent")
        artist_hdr.pack(fill="x", padx=16, pady=(10, 6))

        artist_title_col = ctk.CTkFrame(artist_hdr, fg_color="transparent")
        artist_title_col.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            artist_title_col,
            text="ARTIST DISCOGRAPHY // CLICK ANY ALBUM COVER TO OPEN ALBUM",
            font=(FONT_MONO, 10, "bold"),
            text_color=THEME["accent_magenta"],
            anchor="w",
        ).pack(fill="x")

        self.artist_banner_title = ctk.CTkLabel(
            artist_title_col,
            text="",
            font=(FONT_DISPLAY, 22),
            text_color=THEME["text_primary"],
            anchor="w",
        )
        self.artist_banner_title.pack(fill="x", pady=(2, 0))

        self.artist_banner_sub = ctk.CTkLabel(
            artist_title_col,
            text="",
            font=(FONT_UI, 12),
            text_color=THEME["text_secondary"],
            anchor="w",
        )
        self.artist_banner_sub.pack(fill="x")

        ctk.CTkButton(
            artist_hdr,
            text="▷ PLAY ALL BY ARTIST",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["accent_amber"],
            hover_color=THEME["accent_amber_hover"],
            text_color="#090A14",
            height=34,
            width=175,
            command=self.play_active_artist,
        ).pack(side="right", padx=(10, 0))

        self.artist_albums_scroll = ctk.CTkScrollableFrame(
            self.artist_banner,
            orientation="horizontal",
            fg_color=THEME["bg_panel"],
            scrollbar_button_color=THEME["border"],
            height=212,
        )
        self.artist_albums_scroll.pack(fill="x", padx=14, pady=(2, 12))

    def _build_virtual_album_grid_pool(self):
        self.album_card_pool = []
        self.plex_canvas = tk.Canvas(
            self.albums_grid_container,
            bg=THEME["bg_panel"],
            highlightthickness=0,
            bd=0,
        )
        self.plex_canvas.pack(fill="both", expand=True)
        self._plex_hovered_idx = -1
        self.plex_canvas.bind("<Configure>", self._on_plex_canvas_configure)
        self.plex_canvas.bind("<MouseWheel>", self._on_plex_wheel)
        self.plex_canvas.bind("<Motion>", self._on_plex_canvas_motion)
        self.plex_canvas.bind("<Leave>", self._on_plex_canvas_leave)
        self.plex_canvas.bind("<ButtonPress-1>", self._on_plex_canvas_press)
        self.plex_canvas.bind("<Button-3>", self._on_plex_canvas_right_click)
        self.album_context_window = None

    def _build_fast_canvas_track_table(self):
        self.tracks_action_bar = ctk.CTkFrame(
            self.detail_and_tracks_container,
            fg_color=THEME["bg_card"],
            border_width=0,
            border_color=THEME["border_subtle"],
            corner_radius=8,
            height=40,
        )
        self.tracks_action_bar.pack(fill="x", pady=(0, 6))
        self.tracks_action_bar.pack_propagate(False)

        self.tracks_scan_btn = ctk.CTkButton(
            self.tracks_action_bar,
            text="SCAN TAGS",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_amber"],
            text_color=THEME["accent_amber"],
            height=28,
            width=124,
            command=self.start_tag_only_scan,
        )
        self.tracks_scan_btn.pack(side="left", padx=(10, 6), pady=6)

        self.tracks_stop_scan_btn = ctk.CTkButton(
            self.tracks_action_bar,
            text="STOP SCAN",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["accent_red"],
            border_width=0,
            border_color=THEME["accent_red"],
            text_color=THEME["accent_red"],
            height=28,
            width=116,
            command=self.cancel_tag_scan,
        )

        self.tracks_analyze_btn = ctk.CTkButton(
            self.tracks_action_bar,
            text="⚡ ANALYZE (0)",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_cyan"],
            text_color=THEME["accent_cyan"],
            height=28,
            width=156,
            command=self.analyze_selected_tracks,
        )
        self.tracks_analyze_btn.pack(side="left", padx=6, pady=6)

        self.tracks_cancel_analyze_btn = ctk.CTkButton(
            self.tracks_action_bar,
            text="× CANCEL",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["accent_red"],
            border_width=0,
            border_color=THEME["accent_red"],
            text_color=THEME["accent_red"],
            height=28,
            width=96,
            command=self.cancel_track_analysis,
        )

        self.unanalyzed_filter_btn = ctk.CTkButton(
            self.tracks_action_bar,
            text="UNANALYZED: 0",
            font=(FONT_MONO, 10, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            text_color=THEME["text_secondary"],
            height=28,
            width=168,
            command=self.toggle_unanalyzed_only_filter,
        )
        self.unanalyzed_filter_btn.pack(side="right", padx=(6, 10), pady=6)

        self.save_session_pl_btn = ctk.CTkButton(
            self.tracks_action_bar,
            text="SAVE SESSION PLAYLIST",
            font=(FONT_MONO, 10, "bold"),
            fg_color=THEME["selected_bg"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            text_color=THEME["accent_cyan"],
            height=28,
            width=182,
            command=self.save_session_history_as_playlist,
        )

        self.table_container = ctk.CTkFrame(self.detail_and_tracks_container, fg_color="transparent")
        self.table_container.pack(fill="both", expand=True)

        self.track_canvas = tk.Canvas(
            self.table_container,
            bg=THEME["bg_panel"],
            highlightthickness=0,
            bd=0,
        )
        self.track_canvas.pack(fill="both", expand=True)



        self.track_canvas.bind("<Configure>", lambda _e: self._schedule_canvas_redraw())
        self.track_canvas.bind("<MouseWheel>", self._on_viewport_wheel)
        self.track_canvas.bind("<Motion>", self._on_canvas_motion)
        self.track_canvas.bind("<Leave>", self._on_canvas_leave)
        self.track_canvas.bind("<ButtonPress-1>", self._on_canvas_press)
        self.track_canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.track_canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
        self.track_canvas.bind("<Double-Button-1>", self._on_canvas_double_click)
        self.track_canvas.bind("<Button-3>", self._on_canvas_right_click)

        self.song_context_window = None
        self._ctx_playlist_expanded = False

    def _close_song_context_menu(self):
        win = getattr(self, "song_context_window", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
            self.song_context_window = None
        self._ctx_playlist_expanded = False

    def _invoke_ctx_action(self, fn):
        self._close_song_context_menu()
        fn()

    def _toggle_ctx_playlist_dropdown(self):
        self._ctx_playlist_expanded = not getattr(self, "_ctx_playlist_expanded", False)
        self._rebuild_song_context_menu()

    def _get_target_track_ids_for_ctx(self) -> list:
        ids = list(self.selected_track_ids)
        if self._context_target_track:
            _ridx, trk = self._context_target_track
            if trk and trk.get("id") is not None and trk["id"] not in ids:
                ids.append(trk["id"])
        if not ids and self.current_playing_track and self.current_playing_track.get("id") is not None:
            ids.append(self.current_playing_track["id"])
        return ids

    def _ctx_add_to_specific_playlist(self, playlist_id: int, playlist_name: str):
        track_ids = self._get_target_track_ids_for_ctx()
        self._close_song_context_menu()
        if not track_ids:
            return
        with self.db.connect() as conn:
            cur_max = conn.execute(
                "SELECT COALESCE(MAX(position), 0) FROM playlist_tracks WHERE playlist_id = ?",
                (playlist_id,),
            ).fetchone()[0]
            inserts = [(playlist_id, tid, cur_max + i + 1) for i, tid in enumerate(track_ids)]
            conn.executemany(
                "INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id, position) VALUES (?, ?, ?)",
                inserts,
            )
        self.refresh_sidebar_playlists()
        if self.view_mode == "PLAYLIST" and self.active_playlist_id == playlist_id:
            self.reload_current_view(reset_offset=False)
        self._set_progress(
            1.0,
            f"PLAYLIST // Added {len(track_ids):,} song(s) to '{playlist_name}'.",
            accent=THEME["accent_cyan"],
        )

    def _ctx_create_and_add_playlist(self):
        self._close_song_context_menu()
        track_ids = self._get_target_track_ids_for_ctx()
        dialog = ctk.CTkInputDialog(
            text="Enter a name for the new playlist:",
            title="Create Playlist",
        )
        name = dialog.get_input()
        if not name or not name.strip():
            return
        clean = name.strip()
        with self.db.connect() as conn:
            conn.execute("INSERT OR IGNORE INTO playlists (name) VALUES (?)", (clean,))
            row = conn.execute("SELECT id FROM playlists WHERE name = ?", (clean,)).fetchone()
            target_pid = row["id"]
            if track_ids:
                cur_max = conn.execute(
                    "SELECT COALESCE(MAX(position), 0) FROM playlist_tracks WHERE playlist_id = ?",
                    (target_pid,),
                ).fetchone()[0]
                inserts = [(target_pid, tid, cur_max + i + 1) for i, tid in enumerate(track_ids)]
                conn.executemany(
                    "INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id, position) VALUES (?, ?, ?)",
                    inserts,
                )
        self.refresh_sidebar_playlists()
        if self.view_mode == "PLAYLIST" and self.active_playlist_id == target_pid:
            self.reload_current_view(reset_offset=False)
        self._set_progress(
            1.0,
            f"PLAYLIST // Created '{clean}' and added {len(track_ids):,} song(s).",
            accent=THEME["accent_cyan"],
        )

    def _apply_rounded_frame_clip(self, widget, radius: int = 16):
        """Clips a borderless CTkFrame's corners cleanly on Windows without adding any border."""
        if os.name != "nt" or widget is None:
            return
        def _do_clip(_e=None):
            try:
                if not widget.winfo_exists():
                    return
                w = widget.winfo_width()
                h = widget.winfo_height()
                if w > 8 and h > 8:
                    r = max(4, min(int(radius), w // 2, h // 2))
                    hrgn = ctypes.windll.gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, r * 2, r * 2)
                    if hrgn:
                        ctypes.windll.user32.SetWindowRgn(widget.winfo_id(), hrgn, True)
            except Exception:
                pass
        widget.bind("<Configure>", _do_clip, add="+")
        widget.after(30, _do_clip)

    def _apply_rounded_window_region(self, win: tk.Toplevel, w: int, h: int, radius: int = 24):
        """Applies rounded window corners via Windows HRGN where supported."""
        if os.name != "nt" or w <= 4 or h <= 4:
            return
        try:
            r = max(4, min(int(radius), w // 2, h // 2))
            hrgn = ctypes.windll.gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, r * 2, r * 2)
            if hrgn:
                ctypes.windll.user32.SetWindowRgn(win.winfo_id(), hrgn, True)
        except Exception:
            pass

    def _rebuild_song_context_menu(self):
        win = getattr(self, "song_context_window", None)
        if win is None or not win.winfo_exists():
            return
        for child in win.winfo_children():
            child.destroy()

        trk = self._context_target_track[1] if self._context_target_track else None
        trk_title = (trk.get("title") or "TRACK").upper() if trk else "TRACK"

        outer = ctk.CTkFrame(
            win,
            fg_color=THEME["bg_panel"],
            border_width=0,
            corner_radius=24,
        )
        outer.pack(fill="both", expand=True, padx=0, pady=0)

        hdr = ctk.CTkFrame(outer, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(14, 6))

        ctk.CTkLabel(
            hdr,
            text=self._clip_text(trk_title, 180, 7.2),
            font=(FONT_DISPLAY, 16),
            text_color=THEME["accent_amber"],
            anchor="w",
        ).pack(side="left")

        ctk.CTkButton(
            hdr,
            text="✕",
            width=26,
            height=26,
            corner_radius=13,
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["accent_red"],
            text_color=THEME["text_primary"],
            command=self._close_song_context_menu,
        ).pack(side="right")

        btn_pad_x = 18
        inner_btn_padx = 12
        main_btn_w = 248
        pl_btn_w = 216

        def make_uniform_btn(parent, text, fg, hover, text_color, cmd, width, height=34, corner_radius=12, font=(FONT_MONO, 11, "bold"), padx=18, pady=2):
            row = ctk.CTkFrame(parent, fg_color="transparent")
            row.pack(fill="x", padx=padx, pady=pady)
            btn = ctk.CTkButton(
                row,
                text=text,
                width=width,
                anchor="w",
                corner_radius=corner_radius,
                font=font,
                height=height,
                fg_color=fg,
                hover_color=hover,
                text_color=text_color,
                command=cmd,
            )
            btn.pack(side="left")
            return btn

        make_uniform_btn(
            outer,
            text="▷  PLAY TRACK",
            fg=THEME["bg_card"],
            hover=THEME["bg_card_hover"],
            text_color=THEME["text_primary"],
            cmd=lambda: self._invoke_ctx_action(self._ctx_play_track),
            width=main_btn_w,
            padx=btn_pad_x,
        )

        make_uniform_btn(
            outer,
            text="SAVE",
            fg=THEME["bg_card"],
            hover=THEME["bg_card_hover"],
            text_color=THEME["text_primary"],
            cmd=lambda: self._invoke_ctx_action(self._ctx_save_track),
            width=main_btn_w,
            padx=btn_pad_x,
        )

        make_uniform_btn(
            outer,
            text="✎  EDIT ID3 TAGS",
            fg=THEME["bg_card"],
            hover=THEME["bg_card_hover"],
            text_color=THEME["accent_amber"],
            cmd=lambda: self._invoke_ctx_action(self._ctx_edit_track_tags),
            width=main_btn_w,
            padx=btn_pad_x,
        )

        arrow_ch = "▾" if self._ctx_playlist_expanded else "▸"
        make_uniform_btn(
            outer,
            text=f"+  ADD TO PLAYLIST {arrow_ch}",
            fg=THEME["selected_bg"] if self._ctx_playlist_expanded else THEME["bg_card"],
            hover=THEME["bg_card_hover"],
            text_color=THEME["accent_magenta"],
            cmd=self._toggle_ctx_playlist_dropdown,
            width=main_btn_w,
            padx=btn_pad_x,
        )

        if self._ctx_playlist_expanded:
            pl_wrap = ctk.CTkFrame(outer, fg_color="transparent")
            pl_wrap.pack(fill="x", padx=btn_pad_x + 4, pady=(3, 5))

            pl_box = ctk.CTkFrame(
                pl_wrap,
                fg_color=THEME["bg_card_alt"],
                border_width=0,
                corner_radius=16,
            )
            pl_box.pack(side="left")

            playlists = self._read_conn.execute(
                "SELECT id, name FROM playlists ORDER BY name COLLATE NOCASE"
            ).fetchall()

            if playlists:
                for p in playlists:
                    pid = p["id"]
                    pname = p["name"]
                    make_uniform_btn(
                        pl_box,
                        text=f"♪  {self._clip_text(pname, 185, 6.8)}",
                        fg="transparent",
                        hover=THEME["bg_card_hover"],
                        text_color=THEME["accent_cyan"],
                        cmd=lambda p_id=pid, p_nm=pname: self._ctx_add_to_specific_playlist(p_id, p_nm),
                        width=pl_btn_w,
                        height=30,
                        corner_radius=10,
                        font=(FONT_MONO, 10, "bold"),
                        padx=inner_btn_padx,
                    )
            else:
                ctk.CTkLabel(
                    pl_box,
                    text="No playlists yet",
                    font=(FONT_MONO, 10),
                    text_color=THEME["text_muted"],
                    anchor="w",
                ).pack(side="left", padx=inner_btn_padx + 4, pady=(8, 8))

            make_uniform_btn(
                pl_box,
                text="+  NEW PLAYLIST...",
                fg=THEME["bg_elevated"],
                hover=THEME["bg_card_hover"],
                text_color=THEME["accent_amber"],
                cmd=self._ctx_create_and_add_playlist,
                width=pl_btn_w,
                height=30,
                corner_radius=10,
                font=(FONT_MONO, 10, "bold"),
                padx=inner_btn_padx,
                pady=(4, 8),
            )



        make_uniform_btn(
            outer,
            text="⚡  ANALYZE KEY & BPM",
            fg=THEME["bg_card"],
            hover=THEME["bg_card_hover"],
            text_color=THEME["accent_cyan"],
            cmd=lambda: self._invoke_ctx_action(self._ctx_analyze_track),
            width=main_btn_w,
            padx=btn_pad_x,
        )

        make_uniform_btn(
            outer,
            text="FILE INFO",
            fg=THEME["bg_card"],
            hover=THEME["bg_card_hover"],
            text_color=THEME["accent_amber"],
            cmd=lambda: self._invoke_ctx_action(self._ctx_view_file_info),
            width=main_btn_w,
            padx=btn_pad_x,
        )

        make_uniform_btn(
            outer,
            text="OPEN FOLDER",
            fg=THEME["bg_card"],
            hover=THEME["bg_card_hover"],
            text_color=THEME["text_primary"],
            cmd=lambda: self._invoke_ctx_action(self._ctx_open_folder),
            width=main_btn_w,
            padx=btn_pad_x,
            pady=(2, 14),
        )

        win.update_idletasks()
        w = max(win.winfo_reqwidth() + 28, 288)
        h = max(win.winfo_reqheight() + 16, 224)
        sx = getattr(self, "_ctx_popup_x", self.winfo_rootx() + 100)
        sy = getattr(self, "_ctx_popup_y", self.winfo_rooty() + 100)
        mon_x, mon_y, mon_w, mon_h = self._get_current_monitor_bounds()
        px = max(mon_x + 6, min(mon_x + mon_w - w - 6, int(sx)))
        py = max(mon_y + 6, min(mon_y + mon_h - h - 6, int(sy)))
        win.geometry(f"{w}x{h}+{px}+{py}")
        self._apply_rounded_window_region(win, w, h, radius=24)

    # --- Right-Click Context Menu Handlers ---
    def _on_canvas_right_click(self, event):
        if event.y < max(34, self._scale_font_size(10, 8, 15) * 2 + 14):
            return
        row_idx = self._row_index_at_canvas_y(event.y)
        if row_idx < 0:
            return
        trk = self.visible_track_rows[row_idx]
        self._context_target_track = (row_idx, trk)
        self._hovered_row_idx = row_idx
        self._draw_track_canvas()

        self._close_song_context_menu()
        self._ctx_popup_x = int(event.x_root)
        self._ctx_popup_y = int(event.y_root)

        win = ctk.CTkToplevel(self)
        self.song_context_window = win
        win.overrideredirect(True)
        win.configure(fg_color=THEME["bg_panel"])
        win.transient(self)
        win.bind("<Escape>", lambda _e: self._close_song_context_menu())
        win.bind("<FocusOut>", lambda e: self.after(10, self._check_ctx_focus_out))

        self._rebuild_song_context_menu()
        win.lift()
        win.focus_force()

    def _check_ctx_focus_out(self):
        win = getattr(self, "song_context_window", None)
        if win is None or not win.winfo_exists():
            return
        try:
            focused = str(self.focus_get() or "")
            if not focused.startswith(str(win)):
                self._close_song_context_menu()
        except Exception:
            pass

    def _ctx_play_track(self):
        if not self._context_target_track:
            return
        row_idx, _trk = self._context_target_track
        self.play_track_from_list(self.visible_track_rows, row_idx)

    def _ctx_save_track(self):
        if not self._context_target_track:
            return
        _row_idx, trk = self._context_target_track
        src = Path(trk["path"])
        if not src.exists():
            messagebox.showerror("File Not Found", f"Audio file not found:\n{src}")
            return
        dest_file = filedialog.asksaveasfilename(
            title="Save Song Copy As...",
            initialfile=src.name,
            defaultextension=src.suffix,
            filetypes=[(f"{src.suffix.upper()} Audio", f"*{src.suffix}"), ("All Files", "*.*")],
        )
        if not dest_file:
            return
        try:
            shutil.copy2(str(src), dest_file)
            self._set_progress(
                1.0,
                f"SAVED // Copied '{src.name}' -> '{dest_file}' (original untouched).",
                accent=THEME["accent_green"],
            )
        except Exception as e:
            messagebox.showerror("Save Error", f"Could not save file:\n{e}")

    def _ctx_add_to_playlist(self):
        if not self._context_target_track:
            return
        _row_idx, trk = self._context_target_track
        if trk["id"] not in self.selected_track_ids:
            self.selected_track_ids.add(trk["id"])
            self._update_selected_counter()
            self._draw_track_canvas()
        self.prompt_add_selected_to_playlist()

    def _ctx_analyze_track(self):
        if not self._context_target_track:
            return
        _row_idx, trk = self._context_target_track
        tasks = [(trk["id"], trk["path"], trk.get("duration", 0.0))]
        self._run_multicore_analysis(tasks, label=f"'{trk['title']}'")

    def _inspect_file_info_readonly(self, trk: dict) -> dict:
        raw_path = trk.get("path") or ""
        p = Path(raw_path) if raw_path else None
        exists = bool(p and p.exists())

        size_bytes = None
        size_disp = "—"
        modified_disp = "—"
        if exists:
            try:
                st = p.stat()
                size_bytes = int(st.st_size)
                if size_bytes >= 1024 * 1024 * 1024:
                    size_disp = f"{size_bytes / (1024.0 ** 3):.2f} GB ({size_bytes:,} bytes)"
                elif size_bytes >= 1024 * 1024:
                    size_disp = f"{size_bytes / (1024.0 ** 2):.2f} MB ({size_bytes:,} bytes)"
                elif size_bytes >= 1024:
                    size_disp = f"{size_bytes / 1024.0:.1f} KB ({size_bytes:,} bytes)"
                else:
                    size_disp = f"{size_bytes:,} bytes"
                modified_disp = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                pass

        sample_rate_disp = "—"
        bitrate_disp = "—"
        channels_disp = "—"
        container_fmt = (trk.get("format") or (p.suffix.lstrip(".").upper() if p else "—")) or "—"
        tag_artist = trk.get("artist") or "—"
        tag_title = trk.get("title") or "—"
        tag_album = trk.get("album") or "—"
        tag_year = "—"
        tag_track_no = "—"
        dur_sec = float(trk.get("duration") or 0.0)

        if exists:
            try:
                audio_info = MutagenFile(p)
                if audio_info and getattr(audio_info, "info", None):
                    info_obj = audio_info.info
                    sr_val = getattr(info_obj, "sample_rate", None)
                    if sr_val:
                        sample_rate_disp = f"{int(sr_val):,} Hz"
                    br_val = getattr(info_obj, "bitrate", None)
                    if br_val:
                        br_num = float(br_val)
                        bitrate_disp = f"{int(round(br_num / 1000.0)):,} kbps" if br_num >= 1000 else f"{int(round(br_num)):,} bps"
                    ch_val = getattr(info_obj, "channels", None)
                    if ch_val:
                        channels_disp = "Mono (1)" if int(ch_val) == 1 else ("Stereo (2)" if int(ch_val) == 2 else str(ch_val))
                    len_val = getattr(info_obj, "length", None)
                    if len_val and float(len_val) > 0:
                        dur_sec = float(len_val)
                    fmt_cls = type(audio_info).__name__
                    if fmt_cls:
                        container_fmt = f"{container_fmt} ({fmt_cls})"

                easy_audio = MutagenFile(p, easy=True)
                if easy_audio and getattr(easy_audio, "tags", None):
                    t_map = easy_audio.tags
                    if t_map.get("artist"):
                        tag_artist = str(t_map["artist"][0])
                    if t_map.get("title"):
                        tag_title = str(t_map["title"][0])
                    if t_map.get("album"):
                        tag_album = str(t_map["album"][0])
                    if t_map.get("tracknumber"):
                        tag_track_no = str(t_map["tracknumber"][0])
                    yr_extracted = _extract_year_from_tags(easy_audio, audio_info)
                    if yr_extracted:
                        tag_year = yr_extracted
            except Exception:
                pass

        bpm_val = float(trk.get("bpm") or 0.0)
        bpm_disp = f"{bpm_val:.1f} BPM" if bpm_val > 0 else "Not analyzed"
        cam_val = (trk.get("camelot") or "—").strip() or "—"
        mkey_val = (trk.get("musical_key") or "—").strip() or "—"
        key_disp = f"{cam_val} ({mkey_val})" if cam_val not in ("—", "ERR") and mkey_val not in ("—", "ERR") else cam_val

        return {
            "file_name": p.name if p else (trk.get("title") or "Unknown"),
            "full_path": str(p) if p else "—",
            "album_dir": trk.get("album_dir") or (str(p.parent) if p else "—"),
            "exists": exists,
            "size_disp": size_disp,
            "modified_disp": modified_disp,
            "duration_disp": format_duration(dur_sec) if dur_sec > 0 else "—",
            "format_disp": container_fmt,
            "sample_rate_disp": sample_rate_disp,
            "bitrate_disp": bitrate_disp,
            "channels_disp": channels_disp,
            "artist_disp": tag_artist,
            "title_disp": tag_title,
            "album_disp": tag_album,
            "year_disp": tag_year,
            "track_no_disp": tag_track_no,
            "bpm_disp": bpm_disp,
            "key_disp": key_disp,
        }

    def _ctx_view_file_info(self):
        if not self._context_target_track:
            return
        _row_idx, trk = self._context_target_track
        info = self._inspect_file_info_readonly(trk)

        win = ctk.CTkToplevel(self)
        win.title(f"File Info — {info['file_name']}")
        win.geometry("560x540")
        win.minsize(480, 460)
        win.configure(fg_color=THEME["bg_app"])
        win.transient(self)
        win.bind("<Escape>", lambda _e: win.destroy())

        outer = ctk.CTkFrame(
            win,
            fg_color=THEME["bg_panel"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=12,
        )
        outer.pack(fill="both", expand=True, padx=14, pady=14)

        hdr = ctk.CTkFrame(outer, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(14, 8))

        ctk.CTkLabel(
            hdr,
            text="FILE INFORMATION (READ-ONLY)",
            font=(FONT_DISPLAY, 22),
            text_color=THEME["accent_amber"],
            anchor="w",
        ).pack(side="left")

        if not info["exists"]:
            ctk.CTkLabel(
                hdr,
                text="MISSING ON DISK",
                font=(FONT_MONO, 10, "bold"),
                text_color=THEME["accent_red"],
                fg_color=THEME["bg_card"],
                corner_radius=5,
                padx=8,
                pady=4,
            ).pack(side="right")

        ctk.CTkLabel(
            outer,
            text=self._clip_text(info["file_name"], 480, 7.6),
            font=(FONT_MONO, 12, "bold"),
            text_color=THEME["text_primary"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(0, 10))

        scroll_box = ctk.CTkScrollableFrame(
            outer,
            fg_color=THEME["bg_card"],
            corner_radius=8,
        )
        scroll_box.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        fields = [
            ("FULL PATH", info["full_path"], THEME["text_secondary"]),
            ("ALBUM FOLDER", info["album_dir"], THEME["text_secondary"]),
            ("FILE SIZE", info["size_disp"], THEME["text_primary"]),
            ("MODIFIED", info["modified_disp"], THEME["text_primary"]),
            ("DURATION", info["duration_disp"], THEME["text_primary"]),
            ("FORMAT", info["format_disp"], THEME["accent_cyan"]),
            ("SAMPLE RATE", info["sample_rate_disp"], THEME["text_primary"]),
            ("BITRATE", info["bitrate_disp"], THEME["text_primary"]),
            ("CHANNELS", info["channels_disp"], THEME["text_primary"]),
            ("ARTIST", info["artist_disp"], THEME["accent_amber"]),
            ("TITLE", info["title_disp"], THEME["text_primary"]),
            ("ALBUM", info["album_disp"], THEME["text_primary"]),
            ("TRACK #", info["track_no_disp"], THEME["text_secondary"]),
            ("YEAR", info["year_disp"], THEME["text_secondary"]),
            ("HARMONIC KEY", info["key_disp"], THEME["accent_amber"]),
            ("BPM", info["bpm_disp"], THEME["accent_cyan"]),
        ]

        for label_txt, val_txt, val_color in fields:
            row_f = ctk.CTkFrame(scroll_box, fg_color=THEME["bg_card_alt"], corner_radius=6)
            row_f.pack(fill="x", padx=4, pady=3)

            ctk.CTkLabel(
                row_f,
                text=f"{label_txt}:",
                font=(FONT_MONO, 10, "bold"),
                text_color=THEME["text_muted"],
                width=124,
                anchor="w",
            ).pack(side="left", padx=(10, 6), pady=6)

            ctk.CTkLabel(
                row_f,
                text=val_txt or "—",
                font=(FONT_MONO, 10),
                text_color=val_color,
                anchor="w",
                justify="left",
                wraplength=350,
            ).pack(side="left", fill="x", expand=True, padx=(0, 10), pady=6)

        footer = ctk.CTkFrame(outer, fg_color="transparent")
        footer.pack(fill="x", padx=16, pady=(0, 14))

        def copy_path_to_clipboard():
            try:
                self.clipboard_clear()
                self.clipboard_append(info["full_path"])
                self._set_progress(1.0, f"CLIPBOARD // Copied path: {info['full_path']}", accent=THEME["accent_cyan"])
            except Exception:
                pass

        ctk.CTkButton(
            footer,
            text="COPY PATH",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_cyan"],
            height=34,
            width=116,
            command=copy_path_to_clipboard,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            footer,
            text="OPEN FOLDER",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["text_primary"],
            height=34,
            width=136,
            command=self._ctx_open_folder,
        ).pack(side="left")

        ctk.CTkButton(
            footer,
            text="CLOSE",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["accent_amber"],
            hover_color=THEME["accent_amber_hover"],
            text_color="#090A14",
            height=34,
            width=104,
            command=win.destroy,
        ).pack(side="right")

        win.update_idletasks()
        w = win.winfo_width()
        h = win.winfo_height()
        mon_x, mon_y, mon_w, mon_h = self._get_current_monitor_bounds()
        cx = mon_x + max(0, (mon_w - w) // 2)
        cy = mon_y + max(0, (mon_h - h) // 2)
        win.geometry(f"{w}x{h}+{cx}+{cy}")
        win.lift()
        win.focus_force()

    def _ctx_open_folder(self):
        if not self._context_target_track:
            return
        _row_idx, trk = self._context_target_track
        raw_path = trk.get("path") or ""
        p = Path(raw_path)
        target_dir = p.parent if raw_path else Path(trk.get("album_dir") or "")
        if not str(target_dir) or not target_dir.exists():
            messagebox.showerror("Folder Not Found", f"Folder could not be found:\n{target_dir}")
            return
        try:
            if os.name == "nt":
                if p.exists():
                    subprocess.Popen(["explorer", "/select,", str(p)])
                else:
                    os.startfile(str(target_dir))
            else:
                subprocess.Popen(["xdg-open", str(target_dir)])
        except Exception as e:
            messagebox.showerror("Open Folder Error", f"Could not open folder:\n{e}")


    def _close_album_context_menu(self):
        win = getattr(self, "album_context_window", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
            self.album_context_window = None

    def _on_plex_canvas_right_click(self, event):
        if self.view_mode != "ALBUMS" or not hasattr(self, "plex_canvas"):
            return
        cx = self.plex_canvas.canvasx(event.x)
        cy = self.plex_canvas.canvasy(event.y)
        hit_album = None
        for item in getattr(self, "_plex_card_items", None) or []:
            x1, y1, x2, y2 = item.get("bbox") or (0, 0, 0, 0)
            if x1 <= cx <= x2 and y1 <= cy <= y2:
                hit_album = item.get("album")
                break
        if not isinstance(hit_album, dict):
            return

        self._close_song_context_menu()
        self._close_album_context_menu()
        self._context_target_album = hit_album

        win = ctk.CTkToplevel(self)
        self.album_context_window = win
        win.overrideredirect(True)
        win.configure(fg_color=THEME["bg_panel"])
        win.transient(self)
        win.bind("<Escape>", lambda _e: self._close_album_context_menu())

        outer = ctk.CTkFrame(
            win,
            fg_color=THEME["bg_panel"],
            border_width=0,
            corner_radius=20,
        )
        outer.pack(fill="both", expand=True, padx=0, pady=0)

        alb_title = (hit_album.get("title") or hit_album.get("folder_name") or "ALBUM").upper()
        hdr = ctk.CTkFrame(outer, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(12, 6))

        ctk.CTkLabel(
            hdr,
            text=self._clip_text(alb_title, 185, 7.2),
            font=(FONT_DISPLAY, 15),
            text_color=THEME["accent_amber"],
            anchor="w",
        ).pack(side="left")

        ctk.CTkButton(
            hdr,
            text="✕",
            width=26,
            height=26,
            corner_radius=13,
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["accent_red"],
            text_color=THEME["text_primary"],
            command=self._close_album_context_menu,
        ).pack(side="right")

        btn_w = 240
        for b_txt, b_col, b_cmd in (
            ("✎  EDIT ID3 TAGS", THEME["accent_amber"], lambda alb=hit_album: (self._close_album_context_menu(), self.open_id3_tag_editor_for_album(alb))),
            ("▷  PLAY ALBUM", THEME["text_primary"], lambda alb=hit_album: (self._close_album_context_menu(), self.play_album_by_dir(alb.get("album_dir", "")))),
            ("⊞  OPEN ALBUM", THEME["accent_cyan"], lambda alb=hit_album: (self._close_album_context_menu(), self.open_album_detail(alb.get("album_dir", "")))),
        ):
            row = ctk.CTkFrame(outer, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=2)
            ctk.CTkButton(
                row,
                text=b_txt,
                width=btn_w,
                height=32,
                anchor="w",
                corner_radius=10,
                font=(FONT_MONO, 11, "bold"),
                fg_color=THEME["bg_card"],
                hover_color=THEME["bg_card_hover"],
                text_color=b_col,
                command=b_cmd,
            ).pack(side="left")

        pad_row = ctk.CTkFrame(outer, fg_color="transparent", height=8)
        pad_row.pack(fill="x")

        win.update_idletasks()
        w = max(win.winfo_reqwidth() + 24, 276)
        h = max(win.winfo_reqheight() + 12, 148)
        mon_x, mon_y, mon_w, mon_h = self._get_current_monitor_bounds()
        px = max(mon_x + 6, min(mon_x + mon_w - w - 6, int(event.x_root)))
        py = max(mon_y + 6, min(mon_y + mon_h - h - 6, int(event.y_root)))
        win.geometry(f"{w}x{h}+{px}+{py}")
        self._apply_rounded_window_region(win, w, h, radius=20)
        win.lift()
        win.focus_force()

    def _ctx_edit_track_tags(self):
        if not self._context_target_track:
            return
        _row_idx, trk = self._context_target_track
        if isinstance(trk, dict) and trk.get("path"):
            self.open_id3_tag_editor_for_track(trk)

    def _read_editable_tags_from_file(self, path_str: str, fallback: dict | None = None) -> dict:
        fb = fallback or {}
        vals = {
            "artist": str(fb.get("artist") or ""),
            "album_artist": str(fb.get("album_artist") or fb.get("artist") or ""),
            "title": str(fb.get("title") or ""),
            "album": str(fb.get("album") or ""),
            "year": str(fb.get("year") or ""),
            "track_no": str(fb.get("track_no") if fb.get("track_no") not in (None, "", 9999) else ""),
        }
        p = Path(path_str)
        if not p.exists():
            return vals
        try:
            easy = MutagenFile(p, easy=True)
            if easy and getattr(easy, "tags", None):
                t_map = easy.tags
                for k_src, k_dst in (
                    ("artist", "artist"),
                    ("albumartist", "album_artist"),
                    ("title", "title"),
                    ("album", "album"),
                    ("date", "year"),
                    ("tracknumber", "track_no"),
                ):
                    raw_v = t_map.get(k_src)
                    if raw_v and str(raw_v[0]).strip():
                        s_val = str(raw_v[0]).strip()
                        if k_dst == "year":
                            m_yr = re.search(r"(\d{4})", s_val)
                            vals[k_dst] = m_yr.group(1) if m_yr else s_val
                        elif k_dst == "track_no":
                            m_tr = re.match(r"^(\d+)", s_val)
                            vals[k_dst] = m_tr.group(1) if m_tr else s_val
                        else:
                            vals[k_dst] = s_val
        except Exception:
            pass
        return vals

    def _write_editable_tags_to_file(self, path_str: str, updates: dict) -> tuple[bool, str]:
        p = Path(path_str)
        if not p.exists():
            return (False, f"File does not exist:\n{p}")
        ext = p.suffix.lower()
        if ext == ".wav":
            return (False, f"WAV files do not support standard ID3/easy tag writing in this editor:\n{p.name}")
        try:
            audio = MutagenFile(p, easy=True)
            if audio is None:
                return (False, f"Unsupported or unreadable audio container:\n{p.name}")
            if audio.tags is None:
                try:
                    audio.add_tags()
                except Exception:
                    pass
            if audio.tags is None:
                return (False, f"Container does not allow tag frames:\n{p.name}")

            for field_key, val_str in updates.items():
                clean_v = str(val_str).strip()
                if field_key == "artist":
                    if clean_v:
                        audio.tags["artist"] = [clean_v]
                    elif "artist" in audio.tags:
                        del audio.tags["artist"]
                elif field_key == "album_artist":
                    if clean_v:
                        audio.tags["albumartist"] = [clean_v]
                    elif "albumartist" in audio.tags:
                        del audio.tags["albumartist"]
                elif field_key == "title":
                    if clean_v:
                        audio.tags["title"] = [clean_v]
                    elif "title" in audio.tags:
                        del audio.tags["title"]
                elif field_key == "album":
                    if clean_v:
                        audio.tags["album"] = [clean_v]
                    elif "album" in audio.tags:
                        del audio.tags["album"]
                elif field_key == "year":
                    if clean_v:
                        audio.tags["date"] = [clean_v]
                    elif "date" in audio.tags:
                        del audio.tags["date"]
                elif field_key == "track_no":
                    if clean_v:
                        audio.tags["tracknumber"] = [clean_v]
                    elif "tracknumber" in audio.tags:
                        del audio.tags["tracknumber"]

            audio.save()
            return (True, "")
        except Exception as exc:
            return (False, f"{p.name}: {exc}")

    def open_id3_tag_editor_for_track(self, trk: dict):
        if not isinstance(trk, dict) or not trk.get("path"):
            return
        path_str = str(trk["path"])
        init_vals = self._read_editable_tags_from_file(path_str, fallback=trk)

        win = ctk.CTkToplevel(self)
        win.title(f"Edit ID3 Tags — {Path(path_str).name}")
        win.geometry("1000x800")
        win.minsize(640, 470)
        win.configure(fg_color=THEME["bg_app"])
        win.transient(self)
        win.bind("<Escape>", lambda _e: win.destroy())

        outer = ctk.CTkFrame(win, fg_color=THEME["bg_panel"], corner_radius=14)
        outer.pack(fill="both", expand=True, padx=14, pady=14)

        ctk.CTkLabel(
            outer,
            text="EDIT ID3 TAGS // TRACK",
            font=(FONT_DISPLAY, 20),
            text_color=THEME["accent_amber"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 2))

        ctk.CTkLabel(
            outer,
            text=self._clip_text(Path(path_str).name, 460, 7.2),
            font=(FONT_MONO, 10),
            text_color=THEME["text_secondary"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(0, 10))

        form = ctk.CTkFrame(outer, fg_color=THEME["bg_card"], corner_radius=10)
        form.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        entries = {}
        fields_spec = [
            ("artist", "ARTIST", init_vals["artist"]),
            ("title", "SONG TITLE", init_vals["title"]),
            ("album", "ALBUM", init_vals["album"]),
            ("album_artist", "ALBUM ARTIST", init_vals["album_artist"]),
            ("year", "YEAR", init_vals["year"]),
            ("track_no", "TRACK #", init_vals["track_no"]),
        ]
        for f_key, f_lbl, f_val in fields_spec:
            r_box = ctk.CTkFrame(form, fg_color="transparent")
            r_box.pack(fill="x", padx=12, pady=5)
            ctk.CTkLabel(
                r_box,
                text=f_lbl,
                font=(FONT_MONO, 10, "bold"),
                text_color=THEME["text_secondary"],
                width=112,
                anchor="w",
            ).pack(side="left")
            ent = ctk.CTkEntry(
                r_box,
                font=(FONT_UI, 12),
                fg_color=THEME["bg_panel"],
                border_color=THEME["border"],
                text_color=THEME["text_primary"],
                height=30,
            )
            ent.insert(0, f_val)
            ent.pack(side="left", fill="x", expand=True)
            entries[f_key] = ent

        def save_track_tags():
            new_vals = {k: e.get().strip() for k, e in entries.items()}
            ok, err_msg = self._write_editable_tags_to_file(path_str, new_vals)
            if not ok:
                messagebox.showerror("Tag Write Error", err_msg, parent=win)
                return

            try:
                st = os.stat(path_str)
                fsize = int(st.st_size)
                fmtime = int(st.st_mtime)
            except Exception:
                fsize = int(trk.get("file_size") or 0)
                fmtime = int(trk.get("mtime") or 0)

            art_out = new_vals["artist"] or trk.get("artist") or "Unknown Artist"
            title_out = new_vals["title"] or trk.get("title") or Path(path_str).stem
            alb_raw = new_vals["album"] or trk.get("album") or Path(path_str).parent.name
            clean_alb, clean_yr = _clean_album_title_and_year(alb_raw, new_vals["year"])
            alb_out = clean_alb or alb_raw
            try:
                trk_no_out = int(re.match(r"^(\d+)", new_vals["track_no"]).group(1)) if new_vals["track_no"] else int(trk.get("track_no") or 9999)
            except Exception:
                trk_no_out = int(trk.get("track_no") or 9999)

            with self.db.connect() as conn:
                conn.execute(
                    """
                    UPDATE tracks
                    SET artist = ?, title = ?, album = ?, track_no = ?, file_size = ?, mtime = ?
                    WHERE path = ?
                    """,
                    (art_out, title_out, alb_out, trk_no_out, fsize, fmtime, path_str),
                )
                adir = trk.get("album_dir") or str(Path(path_str).parent)
                if clean_yr:
                    conn.execute(
                        "UPDATE albums SET year = ? WHERE album_dir = ?",
                        (clean_yr, adir),
                    )
            try:
                self._read_conn.commit()
            except Exception:
                pass

            if isinstance(self.current_playing_track, dict) and os.path.normpath(self.current_playing_track.get("path") or "").lower() == os.path.normpath(path_str).lower():
                self.current_playing_track["artist"] = art_out
                self.current_playing_track["title"] = title_out
                self.current_playing_track["album"] = alb_out
                self._sync_now_playing_labels(self.current_playing_track)

            win.destroy()
            self.reload_current_view(reset_offset=False)
            self._set_progress(1.0, f"ID3 // Saved tags for '{title_out}'.", accent=THEME["accent_green"])

        btn_bar = ctk.CTkFrame(outer, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(0, 14))

        ctk.CTkButton(
            btn_bar,
            text="CANCEL",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["text_secondary"],
            height=34,
            width=110,
            command=win.destroy,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            btn_bar,
            text="SAVE ID3 TAGS",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["accent_amber"],
            hover_color=THEME["accent_amber_hover"],
            text_color="#090A14",
            height=34,
            width=155,
            command=save_track_tags,
        ).pack(side="right")

        def _center_id3_popup():
            if not win.winfo_exists():
                return
            win.update_idletasks()
            mon_x, mon_y, mon_w, mon_h = self._get_current_monitor_bounds()
            max_w = max(400, min(1000, int(mon_w) - 24))
            max_h = max(320, min(800, int(mon_h) - 24))
            w = max(640, min(max_w, max(win.winfo_reqwidth(), 1000)))
            h = max(420, min(max_h, max(win.winfo_reqheight(), 800)))
            cx = mon_x + max(0, (mon_w - w) // 2)
            cy = mon_y + max(0, (mon_h - h) // 2)
            win.geometry(f"{int(w)}x{int(h)}+{int(cx)}+{int(cy)}")
            win.lift()
            win.focus_force()

        _center_id3_popup()
        win.after(20, _center_id3_popup)

    def open_id3_tag_editor_for_album(self, album_info: dict):
        if not isinstance(album_info, dict) or not album_info.get("album_dir"):
            return
        album_dir = str(album_info["album_dir"])
        rows = self._read_conn.execute(
            "SELECT id, path, artist, album, title, track_no, file_size, mtime FROM tracks WHERE album_dir = ? ORDER BY track_no, title",
            (album_dir,),
        ).fetchall()
        track_rows = [dict(r) for r in rows]

        sample_tags = self._read_editable_tags_from_file(
            track_rows[0]["path"] if track_rows else "",
            fallback={
                "artist": album_info.get("artist") or "",
                "album_artist": album_info.get("artist") or "",
                "album": album_info.get("title") or album_info.get("folder_name") or "",
                "year": album_info.get("year") or "",
            },
        )
        cur_alb, cur_yr = _clean_album_title_and_year(
            sample_tags["album"] or album_info.get("title") or album_info.get("folder_name") or "",
            sample_tags["year"] or album_info.get("year") or "",
        )

        win = ctk.CTkToplevel(self)
        win.title(f"Edit Album ID3 Tags — {cur_alb or Path(album_dir).name}")
        win.geometry("1000x800")
        win.minsize(640, 420)
        win.configure(fg_color=THEME["bg_app"])
        win.transient(self)
        win.bind("<Escape>", lambda _e: win.destroy())

        outer = ctk.CTkFrame(win, fg_color=THEME["bg_panel"], corner_radius=14)
        outer.pack(fill="both", expand=True, padx=14, pady=14)

        ctk.CTkLabel(
            outer,
            text="EDIT ID3 TAGS // ALBUM BATCH",
            font=(FONT_DISPLAY, 20),
            text_color=THEME["accent_amber"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 2))

        ctk.CTkLabel(
            outer,
            text=f"{len(track_rows):,} track(s) in {self._clip_text(Path(album_dir).name, 380, 7.0)}  ·  Blank fields won't overwrite existing values",
            font=(FONT_MONO, 10),
            text_color=THEME["text_secondary"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(0, 10))

        form = ctk.CTkFrame(outer, fg_color=THEME["bg_card"], corner_radius=10)
        form.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        entries = {}
        for f_key, f_lbl, f_val in (
            ("album", "ALBUM TITLE", cur_alb),
            ("artist", "ARTIST", sample_tags["artist"] or album_info.get("artist") or ""),
            ("album_artist", "ALBUM ARTIST", sample_tags["album_artist"] or album_info.get("artist") or ""),
            ("year", "YEAR", cur_yr),
        ):
            r_box = ctk.CTkFrame(form, fg_color="transparent")
            r_box.pack(fill="x", padx=12, pady=6)
            ctk.CTkLabel(
                r_box,
                text=f_lbl,
                font=(FONT_MONO, 10, "bold"),
                text_color=THEME["text_secondary"],
                width=116,
                anchor="w",
            ).pack(side="left")
            ent = ctk.CTkEntry(
                r_box,
                font=(FONT_UI, 12),
                fg_color=THEME["bg_panel"],
                border_color=THEME["border"],
                text_color=THEME["text_primary"],
                height=32,
            )
            ent.insert(0, f_val)
            ent.pack(side="left", fill="x", expand=True)
            entries[f_key] = ent

        def save_album_tags():
            alb_in = entries["album"].get().strip()
            art_in = entries["artist"].get().strip()
            alb_art_in = entries["album_artist"].get().strip()
            yr_in = entries["year"].get().strip()

            clean_alb, clean_yr = _clean_album_title_and_year(alb_in, yr_in)
            final_alb = clean_alb or alb_in
            final_yr = clean_yr or yr_in

            errors = []
            updated_track_rows = []
            for tr in track_rows:
                tp = tr.get("path") or ""
                if not tp:
                    continue
                file_updates = {}
                if alb_in:
                    file_updates["album"] = final_alb
                if art_in:
                    file_updates["artist"] = art_in
                if alb_art_in:
                    file_updates["album_artist"] = alb_art_in
                if yr_in:
                    file_updates["year"] = final_yr

                if file_updates:
                    ok, err_msg = self._write_editable_tags_to_file(tp, file_updates)
                    if not ok:
                        errors.append(err_msg)
                        continue

                try:
                    st = os.stat(tp)
                    fsize = int(st.st_size)
                    fmtime = int(st.st_mtime)
                except Exception:
                    fsize = int(tr.get("file_size") or 0)
                    fmtime = int(tr.get("mtime") or 0)

                updated_track_rows.append((
                    art_in or tr.get("artist") or "Unknown Artist",
                    final_alb or tr.get("album") or Path(album_dir).name,
                    fsize,
                    fmtime,
                    tr["id"],
                ))

            with self.db.connect() as conn:
                if updated_track_rows:
                    conn.executemany(
                        "UPDATE tracks SET artist = ?, album = ?, file_size = ?, mtime = ? WHERE id = ?",
                        updated_track_rows,
                    )
                alb_set_parts = []
                alb_set_params = []
                if final_alb:
                    alb_set_parts.append("title = ?")
                    alb_set_params.append(final_alb)
                if art_in:
                    alb_set_parts.append("artist = ?")
                    alb_set_params.append(art_in)
                if final_yr:
                    alb_set_parts.append("year = ?")
                    alb_set_params.append(final_yr)
                if alb_set_parts:
                    alb_set_params.append(album_dir)
                    conn.execute(
                        f"UPDATE albums SET {', '.join(alb_set_parts)} WHERE album_dir = ?",
                        alb_set_params,
                    )
            try:
                self._read_conn.commit()
            except Exception:
                pass

            win.destroy()
            self.refresh_sidebar_folders()
            self.reload_current_view(reset_offset=False)
            if errors:
                messagebox.showwarning("Partial Tag Update", "Some files could not be updated:\n\n" + "\n".join(errors[:6]))
            else:
                self._set_progress(
                    1.0,
                    f"ID3 // Updated tags for '{final_alb or Path(album_dir).name}' ({len(updated_track_rows):,} track(s)).",
                    accent=THEME["accent_green"],
                )

        btn_bar = ctk.CTkFrame(outer, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(0, 14))

        ctk.CTkButton(
            btn_bar,
            text="CANCEL",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["text_secondary"],
            height=34,
            width=110,
            command=win.destroy,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            btn_bar,
            text="SAVE ALBUM TAGS",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["accent_amber"],
            hover_color=THEME["accent_amber_hover"],
            text_color="#090A14",
            height=34,
            width=165,
            command=save_album_tags,
        ).pack(side="right")

        def _center_id3_popup():
            if not win.winfo_exists():
                return
            win.update_idletasks()
            mon_x, mon_y, mon_w, mon_h = self._get_current_monitor_bounds()
            max_w = max(400, min(1000, int(mon_w) - 24))
            max_h = max(320, min(800, int(mon_h) - 24))
            w = max(640, min(max_w, max(win.winfo_reqwidth(), 1000)))
            h = max(420, min(max_h, max(win.winfo_reqheight(), 800)))
            cx = mon_x + max(0, (mon_w - w) // 2)
            cy = mon_y + max(0, (mon_h - h) // 2)
            win.geometry(f"{int(w)}x{int(h)}+{int(cx)}+{int(cy)}")
            win.lift()
            win.focus_force()

        _center_id3_popup()
        win.after(20, _center_id3_popup)

    # --- Background Standby Pre-Buffering ---
    def _clear_standby_buffer(self):
        self._standby_seq += 1
        with self._standby_lock:
            self._standby_ready = None

    def _consume_standby_buffer(self):
        with self._standby_lock:
            item = self._standby_ready
            self._standby_ready = None
        return item

    def _schedule_standby_prefetch(self):
        self._standby_seq += 1
        seq = self._standby_seq
        with self._standby_lock:
            self._standby_ready = None

        cur_trk = dict(self.current_playing_track) if self.current_playing_track else None
        if not cur_trk:
            return

        mode = self.play_mode
        query = self.search_var.get().strip()
        from_sql, where_sql, params = self._build_track_query_parts(query)
        played_snapshot = set(self.played_track_ids_session)
        seq_queue = list(self.active_queue)
        seq_next_idx = self.active_queue_index + 1
        trim_silence = (mode in ("SHUFFLE", "HARMONIC")) or (self.player.crossfade_seconds > 0.5)
        bass_db = 0.0
        mid_db = 0.0
        treble_db = 0.0

        def prefetch_worker():
            try:
                next_trk = None
                next_queue = []
                next_idx = 0

                if mode in ("HARMONIC", "SHUFFLE"):
                    picked_cand = self._pick_queued_next_up_track()
                    if isinstance(picked_cand, dict) and picked_cand.get("path"):
                        next_trk = dict(picked_cand)
                        next_queue = [next_trk]
                        next_idx = 0
                elif mode == "SEQ":
                    if seq_queue and 0 <= seq_next_idx < len(seq_queue):
                        next_trk = dict(seq_queue[seq_next_idx])
                        next_queue = seq_queue
                        next_idx = seq_next_idx
                else:
                    conn = self.db.connect()
                    try:
                        next_trk = self._query_next_shuffle_candidate(
                            conn=conn,
                            from_sql=from_sql,
                            where_sql=where_sql,
                            params=params,
                            ref_trk=cur_trk,
                            played_ids=played_snapshot,
                            harmonic=(mode == "HARMONIC"),
                        )
                    finally:
                        conn.close()
                    if next_trk:
                        next_queue = [next_trk]
                        next_idx = 0

                if not next_trk or seq != self._standby_seq:
                    return

                raw_f32, pcm_i16, eff_dur, peaks = decode_audio_for_deck_readonly(
                    next_trk["path"],
                    trim_silence=trim_silence,
                    num_bins=WAVEFORM_BINS,
                    bass_db=bass_db,
                    mid_db=mid_db,
                    treble_db=treble_db,
                )

                if seq != self._standby_seq:
                    return

                with self._standby_lock:
                    self._standby_ready = {
                        "trk": next_trk,
                        "raw_pcm": raw_f32,
                        "pcm": pcm_i16,
                        "dur": eff_dur,
                        "peaks": peaks,
                        "queue": next_queue,
                        "index": next_idx,
                    }

                self.after(0, lambda t=next_trk: self._update_up_next_status(t))
            except Exception:
                pass

        threading.Thread(target=prefetch_worker, daemon=True).start()

    def _update_up_next_status(self, next_trk: dict):
        if not self.current_playing_track or self._scan_running or self._analysis_running:
            return
        cam = next_trk.get("camelot", "—")
        key_tag = f" [{cam}]" if cam and cam != "—" else ""
        self.status_lbl.configure(
            text=f"UP NEXT (READY) // {next_trk['artist']} — {next_trk['title']}{key_tag}"
        )
        if not getattr(self, "_next_up_candidates", None):
            self._next_up_candidates = [dict(next_trk)]
        self._clear_stale_next_up_chips()
        self._sync_skip_next_up_visibility()
        self._bind_next_up_clickable()

    def _query_next_shuffle_candidate(
        self,
        conn,
        from_sql: str,
        where_sql: str,
        params: list,
        ref_trk: dict,
        played_ids: set,
        harmonic: bool,
    ) -> dict | None:
        cur_id = ref_trk.get("id")
        ref_cam = ref_trk.get("camelot", "")

        if harmonic and parse_camelot(ref_cam):
            tier_0_1, tier_2 = compatible_camelot_codes(ref_cam)
            for tier_codes in (tier_0_1, tier_2):
                placeholders = ",".join("?" for _ in tier_codes)
                conj = "AND" if where_sql else "WHERE"
                rows = conn.execute(
                    f"""
                    SELECT t.id, t.path, t.format, t.artist, t.album, t.title, t.duration, t.bpm, t.musical_key, t.camelot
                    {from_sql} {where_sql} {conj} t.camelot IN ({placeholders})
                    ORDER BY RANDOM()
                    LIMIT 40
                    """,
                    [*params, *tier_codes],
                ).fetchall()
                if rows:
                    cands = [dict(r) for r in rows]
                    unplayed = [c for c in cands if c["id"] not in played_ids and c["id"] != cur_id]
                    if unplayed:
                        return random.choice(unplayed)
                    other = [c for c in cands if c["id"] != cur_id]
                    if other:
                        return random.choice(other)

        rows = conn.execute(
            f"""
            SELECT t.id, t.path, t.format, t.artist, t.album, t.title, t.duration, t.bpm, t.musical_key, t.camelot
            {from_sql} {where_sql}
            ORDER BY RANDOM()
            LIMIT 80
            """,
            params,
        ).fetchall()

        if not rows:
            return None

        cands = [dict(r) for r in rows]
        unplayed = [c for c in cands if c["id"] not in played_ids and c["id"] != cur_id]
        if unplayed:
            return random.choice(unplayed)
        other = [c for c in cands if c["id"] != cur_id]
        return random.choice(other or cands)

    # --- Shuffle & DJ Crossfade Mode Controls ---
    def _hide_transport_tooltip(self, target_widget=None):
        lbl = getattr(self, "transport_inline_hint_lbl", None)
        if lbl is not None:
            try:
                if lbl.winfo_exists():
                    lbl.configure(text="")
            except Exception:
                pass
        self._active_tooltip_owner = None

    def _get_play_mode_tooltip_text(self) -> str:
        mode = getattr(self, "play_mode", "SEQ")
        if mode == "SHUFFLE":
            return "SHUFFLE: Random unplayed tracks"
        if mode == "HARMONIC":
            return "HARMONIC: Matching key, style & BPM"
        return "SEQ: Plays tracks in queue order"

    def _get_blend_tooltip_text(self) -> str:
        sec_f = float(getattr(self.player, "crossfade_seconds", 4.0) or 0.0)
        if sec_f <= 0.5:
            return "BLEND OFF: Switches tracks immediately"
        sec = int(round(sec_f))
        return f"BLEND {sec}s: Crossfades over {sec}s"

    def _show_transport_tooltip(self, widget, text_provider):
        lbl = getattr(self, "transport_inline_hint_lbl", None)
        if lbl is None or not lbl.winfo_exists():
            return
        msg = text_provider() if callable(text_provider) else str(text_provider or "")
        self._active_tooltip_owner = widget
        lbl.configure(text=msg or "")

    def _schedule_transport_tooltip_hide(self, delay_ms: int = 0, target_widget=None):
        self._hide_transport_tooltip(target_widget)

    def _refresh_active_transport_tooltip(self, preferred_widget=None):
        lbl = getattr(self, "transport_inline_hint_lbl", None)
        if lbl is None or not lbl.winfo_exists():
            return
        candidate_btns = [
            getattr(self, "play_mode_btn", None),
            getattr(self, "fs_play_mode_btn", None),
            getattr(self, "xfade_btn", None),
            getattr(self, "fs_xfade_btn", None),
        ]
        owner = preferred_widget if preferred_widget is not None else getattr(self, "_active_tooltip_owner", None)
        if owner is None or not getattr(owner, "winfo_exists", lambda: False)():
            try:
                px = self.winfo_pointerx()
                py = self.winfo_pointery()
                for btn in candidate_btns:
                    if btn is not None and btn.winfo_exists() and btn.winfo_ismapped():
                        wx, wy = btn.winfo_rootx(), btn.winfo_rooty()
                        ww, wh = btn.winfo_width(), btn.winfo_height()
                        if wx <= px <= wx + ww and wy <= py <= wy + wh:
                            owner = btn
                            break
            except Exception:
                owner = None
        if owner is not None and hasattr(owner, "_tooltip_text_provider"):
            self._show_transport_tooltip(owner, owner._tooltip_text_provider)

    def _attach_hover_tooltip(self, widget, text_provider):
        if widget is None:
            return
        widget._tooltip_text_provider = text_provider
        widget.bind("<Enter>", lambda _e, w=widget, tp=text_provider: self._show_transport_tooltip(w, tp), add="+")
        widget.bind("<Leave>", lambda _e, w=widget: self._hide_transport_tooltip(w), add="+")
        widget.bind("<ButtonRelease-1>", lambda _e, w=widget: self.after_idle(lambda btn=w: self._refresh_active_transport_tooltip(btn)), add="+")

    def cycle_play_mode(self):
        order = ["SEQ", "SHUFFLE", "HARMONIC"]
        next_mode = order[(order.index(self.play_mode) + 1) % len(order)]
        self.play_mode = next_mode
        if next_mode == "SEQ":
            self.play_mode_btn.configure(
                text="→ SEQ",
                fg_color=THEME["bg_card"],
                border_color=THEME["border"],
                text_color=THEME["text_primary"],
            )
            self.status_lbl.configure(text="MODE // Sequential playback.")
        elif next_mode == "SHUFFLE":
            self.play_mode_btn.configure(
                text="⇄ SHUFFLE",
                fg_color=THEME["selected_bg"],
                border_color=THEME["accent_amber"],
                text_color=THEME["accent_amber"],
            )
            self.status_lbl.configure(text="MODE // Random Shuffle (pre-buffering next song in background).")
        else:
            self.play_mode_btn.configure(
                text="≋ HARMONIC",
                fg_color=THEME["selected_bg"],
                border_color=THEME["accent_green"],
                text_color=THEME["accent_green"],
            )
            self.status_lbl.configure(
                text="MODE // Harmonic Shuffle (pre-buffering compatible Camelot key in background)."
            )

        self._sync_fullscreen_controls()
        self._refresh_active_transport_tooltip(self.play_mode_btn)
        if self.current_playing_track:
            self.after_idle(lambda t=self.current_playing_track: self._refresh_next_up_matches(t))
            self.after(40, self._schedule_standby_prefetch)
        else:
            self._refresh_next_up_matches(None)

    def _apply_blend_button_visuals(self):
        sec = float(getattr(self.player, "crossfade_seconds", 0.0) or 0.0)
        is_off = sec <= 0.5
        lbl = "◐ BLEND OFF" if is_off else f"◐ BLEND {int(round(sec))}s"
        fg = THEME["bg_card"] if is_off else THEME["selected_bg"]
        bcol = THEME["border"] if is_off else THEME["accent_magenta"]
        tcol = THEME["text_muted"] if is_off else THEME["accent_magenta"]
        for btn in (getattr(self, "xfade_btn", None), getattr(self, "fs_xfade_btn", None)):
            if btn is not None and btn.winfo_exists():
                btn.configure(
                    text=lbl,
                    fg_color=fg,
                    border_color=bcol,
                    text_color=tcol,
                )

    def cycle_crossfade_duration(self):
        steps = [0.0, 1.0, 2.0, 4.0, 6.0]
        cur = float(getattr(self.player, "crossfade_seconds", 0.0) or 0.0)
        nxt = steps[0]
        for idx_s, s in enumerate(steps):
            if abs(cur - s) <= 0.25:
                nxt = steps[(idx_s + 1) % len(steps)]
                break
            if s > cur + 0.25:
                nxt = s
                break
        self.player.crossfade_seconds = nxt
        self._apply_blend_button_visuals()
        if nxt <= 0.5:
            self.status_lbl.configure(text="BLEND // Crossfade blend OFF (instant track switching).")
        else:
            self.status_lbl.configure(text=f"BLEND // Crossfade blend set to {int(round(nxt))}s across all modes.")
        self._sync_fullscreen_controls()

    # --- Mirrored Waveform Scrubber Drawing & SoundCloud-Style Hover Preview ---
    def _draw_waveform_on_canvas(
        self,
        wc: tk.Canvas,
        show_reflection: bool = True,
        hover_x: float | None = None,
    ):
        wc.delete("all")
        w = max(wc.winfo_width(), 60)
        h = max(wc.winfo_height(), 28)
        mid_y = h * (0.64 if show_reflection else 0.5)

        pos = self.player.get_position() if self.player.current_path else 0.0
        dur = self.player.duration if self.player.current_path else 0.0
        progress_frac = max(0.0, min(1.0, pos / dur)) if dur > 0 else 0.0
        usable_w = max(12.0, w - 8.0)
        playhead_x = 4.0 + progress_frac * usable_w

        has_hover = (
            hover_x is not None
            and self.player.current_path is not None
            and dur > 0
        )
        clamped_hx = max(4.0, min(float(w - 4.0), float(hover_x))) if has_hover else None

        wc.create_line(4, mid_y, w - 4, mid_y, fill=THEME["wave_axis"], width=1)

        peaks = self.current_waveform_peaks
        if not peaks:
            if self.player.current_path:
                wc.create_line(4, mid_y, playhead_x, mid_y, fill=THEME["wave_played"], width=3)
            return

        bar_pitch = 5.0
        bar_w = 2.4
        n_bars = max(12, int(usable_w // bar_pitch))
        # Slimmer vertical waveform envelope while keeping the outer wave_wrap frame unchanged
        slim_span = max(8.0, h * 0.42)
        max_up_h = max(3.0, (slim_span * 0.68) if show_reflection else (slim_span * 0.5))
        max_down_h = max(1.5, (slim_span * 0.32)) if show_reflection else max_up_h

        p_arr = np.asarray(peaks, dtype=np.float32)
        sample_idxs = np.linspace(0, len(p_arr) - 1, n_bars).astype(int)
        sampled_peaks = p_arr[sample_idxs]

        # Slightly darker purple hover preview range over deep twilight unplayed bars
        hover_fill_top = "#9333EA"
        hover_fill_refl = "#6B21A8"

        for i in range(n_bars):
            amp = float(sampled_peaks[i])
            x_center = 4.0 + (i + 0.5) * (usable_w / float(n_bars))
            x1 = x_center - bar_w * 0.5
            x2 = x_center + bar_w * 0.5

            up_h = max(2.0, amp * max_up_h)
            is_played = x_center <= playhead_x and self.player.current_path is not None

            is_hover_span = False
            if has_hover and clamped_hx is not None:
                if clamped_hx >= playhead_x:
                    is_hover_span = (playhead_x < x_center <= clamped_hx)
                else:
                    # Hovering earlier than current playhead dims/previews the seek-back target
                    is_hover_span = (clamped_hx <= x_center <= playhead_x)

            if is_hover_span:
                top_color = hover_fill_top
            elif is_played:
                top_color = THEME["wave_played"]
            else:
                top_color = THEME["wave_unplayed"]

            wc.create_rectangle(x1, mid_y - up_h, x2, mid_y, fill=top_color, outline="")

            if show_reflection:
                dn_h = max(1.0, amp * max_down_h)
                if is_hover_span:
                    refl_color = hover_fill_refl
                elif is_played:
                    refl_color = THEME["accent_cyan"]
                else:
                    refl_color = THEME["border_subtle"]
                wc.create_rectangle(x1, mid_y + 1.0, x2, mid_y + 1.0 + dn_h, fill=refl_color, outline="")

        # SoundCloud-style dark timestamp pill badge floating just above the baseline at the pointer
        if has_hover and clamped_hx is not None:
            hover_frac = max(0.0, min(1.0, (clamped_hx - 4.0) / usable_w))
            hover_sec = hover_frac * dur
            hover_txt = format_duration(hover_sec)

            badge_w = max(38, len(hover_txt) * 7 + 10)
            badge_h = 16
            bx1 = max(4.0, min(float(w - 4.0 - badge_w), clamped_hx - badge_w * 0.5))
            bx2 = bx1 + badge_w
            by2 = mid_y - 2.0
            by1 = max(2.0, by2 - badge_h)

            wc.create_rectangle(bx1, by1, bx2, by2, fill="#09080D", outline="")
            wc.create_text(
                (bx1 + bx2) * 0.5,
                (by1 + by2) * 0.5,
                text=hover_txt,
                fill="#A855F7",
                font=(FONT_MONO, 9, "bold"),
            )

    def _on_waveform_hover_move(self, event):
        self._wave_hover_x = float(event.x)
        self._draw_waveform_scrubber()

    def _on_waveform_hover_leave(self, _event=None):
        self._wave_hover_x = None
        self._draw_waveform_scrubber()

    def _on_fs_waveform_hover_move(self, event):
        self._fs_wave_hover_x = float(event.x)
        self._draw_fs_waveform_scrubber()

    def _on_fs_waveform_hover_leave(self, _event=None):
        self._fs_wave_hover_x = None
        self._draw_fs_waveform_scrubber()

    def _draw_waveform_scrubber(self):
        if hasattr(self, "waveform_canvas"):
            self._draw_waveform_on_canvas(
                self.waveform_canvas,
                show_reflection=True,
                hover_x=getattr(self, "_wave_hover_x", None),
            )

    def _on_waveform_seek_event(self, event):
        if not self.player.current_path or self.player.duration <= 0:
            return
        self._wave_hover_x = float(event.x)
        w = max(self.waveform_canvas.winfo_width(), 1)
        frac = max(0.0, min(1.0, (event.x - 4.0) / float(max(1, w - 8))))
        target_sec = frac * self.player.duration
        self.player.seek(target_sec)
        self.elapsed_lbl.configure(text=format_duration(target_sec))
        self._draw_waveform_scrubber()

    def _on_fs_volume_changed(self, val: float):
        self.vol_slider.set(val)
        self.player.set_volume(val)

    def _draw_fs_waveform_scrubber(self):
        if hasattr(self, "fs_waveform_canvas") and self.is_now_playing_fullscreen:
            self._draw_waveform_on_canvas(
                self.fs_waveform_canvas,
                show_reflection=True,
                hover_x=getattr(self, "_fs_wave_hover_x", None),
            )

    def _on_fs_waveform_seek_event(self, event):
        if not self.player.current_path or self.player.duration <= 0:
            return
        self._fs_wave_hover_x = float(event.x)
        w = max(self.fs_waveform_canvas.winfo_width(), 1)
        frac = max(0.0, min(1.0, (event.x - 4.0) / float(max(1, w - 8))))
        target_sec = frac * self.player.duration
        self.player.seek(target_sec)
        txt = format_duration(target_sec)
        rem_txt = f"-{format_duration(max(0.0, self.player.duration - target_sec))}"
        self.elapsed_lbl.configure(text=txt)
        if hasattr(self, "fs_elapsed_lbl"):
            self.fs_elapsed_lbl.configure(text=txt)
        if hasattr(self, "fs_total_time_lbl"):
            self.fs_total_time_lbl.configure(text=rem_txt)
        self._draw_waveform_scrubber()
        self._draw_fs_waveform_scrubber()

    # --- True Capsule / Stadium Pill Helper ---
    def _draw_capsule_pill(self, canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, fill_color: str):
        h = y2 - y1
        w = x2 - x1
        if w <= h:
            canvas.create_oval(x1, y1, x2, y2, fill=fill_color, outline="")
            return
        d = h
        r = d / 2.0
        canvas.create_oval(x1, y1, x1 + d, y2, fill=fill_color, outline="")
        canvas.create_oval(x2 - d, y1, x2, y2, fill=fill_color, outline="")
        canvas.create_rectangle(x1 + r, y1, x2 - r, y2 + 1, fill=fill_color, outline="")

    # --- Fast Canvas Geometry, Drawing & Interaction ---
    def _row_thumb_slot_size(self) -> int:
        if not getattr(self, "show_track_thumbnails", True):
            return 22
        return max(18, min(32, TRACK_ROW_HEIGHT - 6))

    def _row_thumb_x_start(self, ox: int) -> int:
        # Checkbox is at ox + 10 .. ox + 26; keep a clean 10px gap before thumbnail slot
        return ox + 36

    def _row_cols_x_start(self, ox: int) -> int:
        r_th_sz = self._row_thumb_slot_size()
        return self._row_thumb_x_start(ox) + r_th_sz + 10

    def _fitted_col_widths(self, view_w: int) -> dict:
        cols_x0 = self._row_cols_x_start(0)
        gaps_w = len(self.col_order) * 8
        avail_w = max(240, int(view_w) - cols_x0 - gaps_w - 6)
        base_widths = {ck: int(self.col_widths.get(ck, 80)) for ck in self.col_order}
        total_base = sum(base_widths.values()) or 1
        if total_base <= avail_w:
            extra = avail_w - total_base
            grow_order = [ck for ck in ("title", "artist", "album") if ck in base_widths]
            if not grow_order:
                grow_order = list(self.col_order)
            per_grow = extra // max(1, len(grow_order))
            rem = extra - per_grow * len(grow_order)
            out = dict(base_widths)
            for idx_g, ck in enumerate(grow_order):
                out[ck] += per_grow + (1 if idx_g < rem else 0)
            return out

        min_map = {ck: max(36, min(self.col_min_widths.get(ck, 44), 80)) for ck in self.col_order}
        total_min = sum(min_map.values())
        if avail_w <= total_min:
            scale = avail_w / float(total_min)
            return {ck: max(28, int(min_map[ck] * scale)) for ck in self.col_order}

        slack = avail_w - total_min
        weights = {ck: max(1, base_widths[ck] - min_map[ck]) for ck in self.col_order}
        total_weight = sum(weights.values()) or 1
        out = {}
        assigned = 0
        for idx_c, ck in enumerate(self.col_order):
            if idx_c == len(self.col_order) - 1:
                out[ck] = max(28, avail_w - assigned)
            else:
                add_w = int(round(slack * (weights[ck] / float(total_weight))))
                w_val = max(min_map[ck], min_map[ck] + add_w)
                out[ck] = w_val
                assigned += w_val
        return out

    def _total_table_width(self) -> int:
        view_w = max(self.track_canvas.winfo_width() if hasattr(self, "track_canvas") else 400, 400)
        r_th_sz = self._row_thumb_slot_size()
        fitted = self._fitted_col_widths(view_w)
        return (36 + r_th_sz + 14) + sum(fitted.values()) + (len(self.col_order) * 8)

    def _visible_row_capacity(self) -> int:
        h = max(self.track_canvas.winfo_height(), 240)
        usable = max(64, h - 34)
        return max(5, (usable // TRACK_ROW_HEIGHT) + 2)

    def _on_h_scrollbar(self, action, *args):
        self._scroll_x_offset = 0
        self._draw_track_canvas()

    def _update_h_scrollbar(self):
        self._scroll_x_offset = 0

    def _schedule_canvas_redraw(self):
        if not self._pending_scroll_redraw:
            self._pending_scroll_redraw = True
            self.after_idle(self._flush_canvas_redraw)

    def _flush_canvas_redraw(self):
        self._pending_scroll_redraw = False
        self._sync_visible_slice_from_ram()
        self._draw_track_canvas()

    def _clip_text(self, text: str, max_px: int, avg_char_px: float = 7.2) -> str:
        if not text:
            return ""
        max_chars = max(3, int((max_px - 10) / avg_char_px))
        if len(text) <= max_chars:
            return text
        return text[: max_chars - 1] + "…"

    def _draw_track_canvas(self):
        c = self.track_canvas
        c.delete("all")

        view_w = max(c.winfo_width(), 400)
        self._scroll_x_offset = 0
        fitted_widths = self._fitted_col_widths(view_w)
        total_w = view_w
        ox = 0

        font_sz_10 = self._scale_font_size(10, 8, 15)
        font_sz_9 = self._scale_font_size(9, 7, 13)
        char_px_ui = max(6.0, font_sz_10 * 0.71)
        char_px_mono = max(5.8, font_sz_10 * 0.68)

        hdr_h = max(32, font_sz_10 * 2 + 12)
        c.create_rectangle(0, 0, view_w, hdr_h, fill=THEME["bg_card"], outline="")
        c.create_line(0, hdr_h - 1, view_w, hdr_h - 1, fill=THEME["border"])

        f_ui_10 = (FONT_UI, font_sz_10)
        f_ui_10_b = (FONT_UI, font_sz_10, "bold")
        f_ui_10_u = (FONT_UI, font_sz_10, "underline")
        f_mono_10_b = (FONT_MONO, font_sz_10, "bold")
        f_mono_10 = (FONT_MONO, font_sz_10)
        f_mono_9 = (FONT_MONO, font_sz_9)

        all_vis_sel = bool(self.visible_track_rows) and all(
            t["id"] in self.selected_track_ids for t in self.visible_track_rows
        )
        bx1 = ox + 10
        c.create_rectangle(
            bx1, 8, bx1 + 16, 24,
            fill=THEME["accent_amber"] if all_vis_sel else THEME["bg_app"],
            outline=THEME["accent_amber"] if all_vis_sel else THEME["border"],
            width=1,
        )
        if all_vis_sel:
            c.create_text(bx1 + 8, 16, text="✓", fill="#090A14", font=f_mono_10_b)
        cols_x0 = self._row_cols_x_start(ox)
        c.create_text(cols_x0 - 18, 16, text="▶", fill=THEME["text_muted"], font=f_mono_10_b)

        col_titles = {
            "fav": "♥",
            "artist": "ARTIST",
            "title": "SONG",
            "album": "ALBUM",
            "key": "HARMONIC KEY",
            "key_diff": "KEY DIFF",
            "bpm": "BPM",
            "time": "TIME",
            "format": "FMT",
        }
        col_colors = {
            "fav": THEME["accent_magenta"],
            "artist": THEME["text_primary"],
            "title": THEME["text_primary"],
            "album": THEME["text_primary"],
            "key": THEME["accent_amber"],
            "key_diff": THEME["accent_green"],
            "bpm": THEME["accent_cyan"],
            "time": THEME["text_muted"],
            "format": THEME["text_muted"],
        }
        arrow = " ▲" if self.sort_asc else " ▼"

        cur_x = cols_x0
        self._header_hitboxes = []
        self._divider_hitboxes = []

        for col_key in self.col_order:
            w = fitted_widths[col_key]
            title_txt = col_titles[col_key] + (arrow if self.sort_col == col_key else "")
            is_left = col_key in ("artist", "title", "album")

            self._header_hitboxes.append((cur_x, cur_x + w, col_key))

            if self._dragging_col == col_key:
                c.create_rectangle(cur_x + 1, 2, cur_x + w - 1, hdr_h - 2, fill=THEME["selected_bg"], outline=THEME["accent_amber"])

            if is_left:
                c.create_text(
                    cur_x + 6, hdr_h // 2,
                    text=self._clip_text(title_txt, w, char_px_mono),
                    fill=col_colors[col_key],
                    font=f_mono_10_b,
                    anchor="w",
                )
            else:
                c.create_text(
                    cur_x + w // 2, hdr_h // 2,
                    text=self._clip_text(title_txt, w, char_px_mono),
                    fill=col_colors[col_key],
                    font=f_mono_10_b,
                    anchor="center",
                )

            div_x = cur_x + w + 4
            self._divider_hitboxes.append((div_x - 4, div_x + 4, col_key))
            c.create_line(div_x, 6, div_x, hdr_h - 6, fill=THEME["divider"], width=2)
            cur_x += w + 8

        ref_cam = (self.current_playing_track or {}).get("camelot", "")
        sub_px = self._sync_virtual_offset_from_px() if self.view_mode != "ALBUMS" else 0.0
        y = (hdr_h + 2) - sub_px
        pill_half_h = min((TRACK_ROW_HEIGHT - 6) // 2, max(8, font_sz_10 + 1))

        for idx, trk in enumerate(self.visible_track_rows):
            tid = trk["id"]
            is_sel = tid in self.selected_track_ids
            is_playing_row = (self.player.current_path == trk["path"])
            is_hover = (idx == self._hovered_row_idx)

            if is_playing_row:
                row_bg = THEME["selected_bg"]
            elif is_hover:
                row_bg = THEME["bg_card_hover"]
            else:
                row_bg = THEME["bg_card"] if (idx % 2 == 0) else THEME["bg_card_alt"]

            y2 = y + TRACK_ROW_HEIGHT - 2
            c.create_rectangle(2, y, total_w - 2, y2, fill=row_bg, outline="")

            cy_mid = (y + y2) // 2
            c.create_rectangle(
                bx1, cy_mid - 8, bx1 + 16, cy_mid + 8,
                fill=THEME["accent_cyan"] if is_sel else THEME["bg_app"],
                outline=THEME["accent_cyan"] if is_sel else THEME["border"],
                width=1,
            )
            if is_sel:
                c.create_text(bx1 + 8, cy_mid, text="✓", fill="#090A14", font=f_mono_10_b)

            px1 = self._row_thumb_x_start(ox)
            r_th_sz = self._row_thumb_slot_size()
            half_th = r_th_sz / 2.0
            th_cx = px1 + half_th
            if getattr(self, "show_track_thumbnails", True):
                row_tpath = trk.get("thumb_path")
                if not row_tpath and not trk.get("_thumb_checked") and trk.get("album_dir"):
                    trk["_thumb_checked"] = True
                    t_hash = hashlib.sha1(trk["album_dir"].encode("utf-8", errors="ignore")).hexdigest()[:16]
                    cand = os.path.join(THUMBS_DIR, f"{t_hash}.jpg")
                    if os.path.exists(cand):
                        row_tpath = cand
                        trk["thumb_path"] = row_tpath
                tk_th = self.get_row_thumb_tk(trk.get("album_dir", ""), row_tpath, size=r_th_sz)
                c.create_image(th_cx, cy_mid, image=tk_th)
                if is_playing_row:
                    c.create_rectangle(px1, cy_mid - half_th, px1 + r_th_sz, cy_mid + half_th, fill="#090A14", stipple="gray50", outline="")
                    c.create_text(
                        th_cx, cy_mid,
                        text="⏸" if self.player.is_playing else "▶",
                        fill="#FFFFFF",
                        font=(FONT_UI, 8, "bold"),
                    )
                elif self.view_mode == "ALL_TRACKS":
                    fade_lvl = self._row_thumb_fade_level if self._row_thumb_fade_idx == idx else 0
                    if fade_lvl > 0:
                        fade_tk = self._get_row_thumb_play_fade_tk(trk, fade_lvl, max_steps=6)
                        if fade_tk is not None:
                            self._row_thumb_fade_tk = fade_tk
                            c.create_image(th_cx, cy_mid, image=fade_tk)
            else:
                c.create_text(
                    th_cx, cy_mid,
                    text="⏸" if (is_playing_row and self.player.is_playing) else ("♫" if is_playing_row else "▶"),
                    fill=THEME["accent_green"] if is_playing_row else THEME["accent_amber"],
                    font=(FONT_UI, 9, "bold"),
                )

            cx = cols_x0
            is_fav_trk = self._is_track_favorited(trk)
            for col_key in self.col_order:
                w = fitted_widths[col_key]
                if col_key == "fav":
                    is_fav_hover = (self._hovered_link_cell == (idx, "fav"))
                    c.create_text(
                        cx + w // 2, cy_mid,
                        text="♥" if is_fav_trk else ("♡" if (is_hover or is_fav_hover) else "·"),
                        fill=THEME["accent_magenta"] if is_fav_trk else (THEME["accent_amber"] if (is_hover or is_fav_hover) else THEME["text_muted"]),
                        font=(FONT_MONO, font_sz_10 + 1, "bold"),
                        anchor="center",
                    )
                elif col_key == "artist":
                    is_link_hover = (self._hovered_link_cell == (idx, "artist"))
                    c.create_text(
                        cx + 6, cy_mid,
                        text=self._clip_text(trk["artist"], w, char_px_ui),
                        fill=THEME["accent_amber"] if is_link_hover else THEME["text_primary"],
                        font=f_ui_10_u if is_link_hover else f_ui_10,
                        anchor="w",
                    )
                elif col_key == "title":
                    c.create_text(
                        cx + 6, cy_mid,
                        text=self._clip_text(trk["title"], w, char_px_ui),
                        fill=THEME["accent_amber"] if is_playing_row else THEME["text_primary"],
                        font=f_ui_10_b if is_playing_row else f_ui_10,
                        anchor="w",
                    )
                elif col_key == "album":
                    is_link_hover = (self._hovered_link_cell == (idx, "album"))
                    c.create_text(
                        cx + 6, cy_mid,
                        text=self._clip_text(trk["album"], w, char_px_ui),
                        fill=THEME["accent_cyan"] if is_link_hover else THEME["text_secondary"],
                        font=f_ui_10_u if is_link_hover else f_ui_10,
                        anchor="w",
                    )
                elif col_key == "key":
                    cam = (trk["camelot"] or "").strip().upper()
                    wheel_hex = CAMELOT_COLORS.get(cam)
                    if wheel_hex:
                        dimmed_hex = _dim_hex_color(wheel_hex, factor=0.70)
                        self._draw_capsule_pill(
                            c,
                            cx + 4,
                            cy_mid - pill_half_h,
                            cx + w - 4,
                            cy_mid + pill_half_h,
                            fill_color=dimmed_hex,
                        )
                        disp_raw = trk["key_disp"] or ""
                        m_split = re.match(r"^(\d+[AB])(\s*\(.+\))$", disp_raw.strip(), flags=re.IGNORECASE)
                        if m_split:
                            cam_part = m_split.group(1)
                            chord_part = m_split.group(2)
                            cam_txt = self._clip_text(cam_part, w - 8, char_px_mono)
                            chord_txt = self._clip_text(chord_part, max(12, w - 8 - int(len(cam_txt) * char_px_mono)), char_px_mono)
                            combined_txt = cam_txt + chord_txt
                            total_est_w = len(combined_txt) * char_px_mono
                            start_x = (cx + w * 0.5) - (total_est_w * 0.5)
                            c.create_text(
                                start_x, cy_mid,
                                text=cam_txt,
                                fill="#E6DFD6",
                                font=f_mono_10_b,
                                anchor="w",
                            )
                            c.create_text(
                                start_x + len(cam_txt) * char_px_mono, cy_mid,
                                text=chord_txt,
                                fill=_dim_hex_color("#E6DFD6", factor=0.50),
                                font=f_mono_10_b,
                                anchor="w",
                            )
                        else:
                            c.create_text(
                                cx + w // 2, cy_mid,
                                text=self._clip_text(disp_raw, w - 8, char_px_mono),
                                fill="#E6DFD6",
                                font=f_mono_10_b,
                                anchor="center",
                            )
                    else:
                        is_key_link_hover = (self._hovered_link_cell == (idx, "key"))
                        self._draw_capsule_pill(
                            c,
                            cx + 4,
                            cy_mid - pill_half_h,
                            cx + w - 4,
                            cy_mid + pill_half_h,
                            fill_color=THEME["bg_card_hover"] if is_key_link_hover else THEME["bg_elevated"],
                        )
                        c.create_text(
                            cx + w // 2, cy_mid,
                            text=self._clip_text(trk["key_disp"], w - 8, char_px_mono),
                            fill=THEME["accent_cyan"] if is_key_link_hover else THEME["text_muted"],
                            font=(FONT_MONO, font_sz_10, "bold underline" if is_key_link_hover else "bold"),
                            anchor="center",
                        )
                elif col_key == "key_diff":
                    if self.view_mode == "SESSION_HISTORY" and trk.get("played_at_disp"):
                        diff_lbl = trk["played_at_disp"]
                        diff_color = THEME["text_secondary"]
                        c.create_text(
                            cx + w // 2, cy_mid,
                            text=self._clip_text(diff_lbl, w, char_px_mono),
                            fill=diff_color,
                            font=f_mono_9,
                            anchor="center",
                        )
                        div_x = cx + w + 4
                        c.create_line(div_x, y + 4, div_x, y2 - 4, fill=THEME["border_subtle"], width=1)
                        cx += w + 8
                        continue
                    dist, diff_lbl = compute_camelot_distance(ref_cam, trk["camelot"])
                    if dist == 0:
                        diff_color = THEME["accent_green"]
                    elif dist == 1:
                        diff_color = THEME["accent_cyan"]
                    elif dist <= 3:
                        diff_color = THEME["text_primary"]
                    else:
                        diff_color = THEME["text_muted"]
                    c.create_text(
                        cx + w // 2, cy_mid,
                        text=self._clip_text(diff_lbl, w, char_px_mono),
                        fill=diff_color,
                        font=(FONT_MONO, font_sz_10, "bold" if dist <= 1 else "normal"),
                        anchor="center",
                    )
                elif col_key == "bpm":
                    has_bpm = trk["bpm"] > 0
                    c.create_text(
                        cx + w // 2, cy_mid,
                        text=self._clip_text(trk["bpm_disp"], w, char_px_mono),
                        fill=THEME["accent_cyan"] if has_bpm else THEME["text_muted"],
                        font=f_mono_10_b,
                        anchor="center",
                    )
                elif col_key == "time":
                    c.create_text(
                        cx + w // 2, cy_mid,
                        text=self._clip_text(trk["time_disp"], w, char_px_mono),
                        fill=THEME["text_secondary"],
                        font=f_mono_10,
                        anchor="center",
                    )
                elif col_key == "format":
                    c.create_text(
                        cx + w // 2, cy_mid,
                        text=self._clip_text(trk["format"], w, char_px_mono),
                        fill=THEME["text_muted"],
                        font=f_mono_9,
                        anchor="center",
                    )

                div_x = cx + w + 4
                c.create_line(div_x, y + 4, div_x, y2 - 4, fill=THEME["border_subtle"], width=1)
                cx += w + 8

            y += TRACK_ROW_HEIGHT

        # Clean header mask over top sub-row glide edge
        c.create_rectangle(0, 0, view_w, hdr_h, fill=THEME["bg_card"], outline="")
        c.create_line(0, hdr_h - 1, view_w, hdr_h - 1, fill=THEME["border"])
        c.create_rectangle(bx1, 8, bx1 + 16, 24, fill=THEME["accent_amber"] if all_vis_sel else THEME["bg_app"], outline=THEME["accent_amber"] if all_vis_sel else THEME["border"], width=1)
        if all_vis_sel:
            c.create_text(bx1 + 8, 16, text="✓", fill="#090A14", font=f_mono_10_b)
        c.create_text(cols_x0 - 18, 16, text="▶", fill=THEME["text_muted"], font=f_mono_10_b)
        hx = cols_x0
        for col_key in self.col_order:
            w = fitted_widths[col_key]
            title_txt = col_titles[col_key] + (arrow if self.sort_col == col_key else "")
            is_left = col_key in ("artist", "title", "album")
            if is_left:
                c.create_text(hx + 6, hdr_h // 2, text=self._clip_text(title_txt, w, char_px_mono), fill=col_colors[col_key], font=f_mono_10_b, anchor="w")
            else:
                c.create_text(hx + w // 2, hdr_h // 2, text=self._clip_text(title_txt, w, char_px_mono), fill=col_colors[col_key], font=f_mono_10_b, anchor="center")
            div_x = hx + w + 4
            c.create_line(div_x, 6, div_x, hdr_h - 6, fill=THEME["divider"], width=2)
            hx += w + 8

        if self._dragging_col:
            drag_w = self.col_widths[self._dragging_col]
            ghost_x1 = max(cols_x0, self._drag_cursor_x - drag_w // 2)
            ghost_x2 = ghost_x1 + drag_w
            c.create_rectangle(
                ghost_x1, 2, ghost_x2, hdr_h - 2,
                fill=THEME["accent_amber"],
                outline="",
            )
            c.create_text(
                (ghost_x1 + ghost_x2) // 2, 16,
                text=col_titles[self._dragging_col],
                fill="#090A14",
                font=f_mono_10_b,
            )
            if self._drag_drop_index is not None:
                drop_x = cols_x0
                for i in range(self._drag_drop_index):
                    drop_x += self.col_widths[self.col_order[i]] + 8
                c.create_line(drop_x - 3, 0, drop_x - 3, y, fill=THEME["accent_amber"], width=3)

    def _col_at_canvas_x(self, canvas_x: int) -> str | None:
        ox = 0
        view_w = max(self.track_canvas.winfo_width() if hasattr(self, "track_canvas") else 400, 400)
        fitted = self._fitted_col_widths(view_w)
        cur_x = self._row_cols_x_start(ox)
        for col_key in self.col_order:
            w = fitted[col_key]
            if cur_x <= canvas_x <= cur_x + w:
                return col_key
            cur_x += w + 8
        return None

    def _get_row_thumb_play_fade_tk(self, trk: dict, level: int, max_steps: int = 6):
        size = 24
        row_tpath = trk.get("thumb_path")
        if row_tpath and os.path.exists(row_tpath):
            try:
                base_pil = Image.open(row_tpath).convert("RGBA").resize((size, size), Image.Resampling.BILINEAR)
            except Exception:
                base_pil = make_placeholder_pil("LP", size).convert("RGBA")
        else:
            base_pil = make_placeholder_pil("LP", size).convert("RGBA")

        frac = max(0.0, min(1.0, level / float(max(1, max_steps))))
        dark_alpha = int(round(150 * frac))
        dark_layer = Image.new("RGBA", (size, size), (9, 10, 20, dark_alpha))
        comp = Image.alpha_composite(base_pil, dark_layer)

        draw = ImageDraw.Draw(comp)
        tri_alpha = int(round(255 * frac))
        amb_hex = THEME["accent_amber"].lstrip("#")
        amb_rgb = tuple(int(amb_hex[i : i + 2], 16) for i in (0, 2, 4)) + (tri_alpha,)
        cx, cy = size / 2.0, size / 2.0
        r = size * 0.28
        tri = [
            (cx - r * 0.65, cy - r * 0.95),
            (cx - r * 0.65, cy + r * 0.95),
            (cx + r * 1.05, cy),
        ]
        draw.polygon(tri, fill=amb_rgb)
        return ImageTk.PhotoImage(comp.convert("RGB"))

    def _step_row_thumb_fade(self):
        self._row_thumb_fade_after_id = None
        max_steps = 6
        target_idx = self._hovered_row_thumb_idx if self.view_mode == "ALL_TRACKS" else -1
        active_idx = self._row_thumb_fade_idx
        cur_lvl = self._row_thumb_fade_level
        need_more = False

        if 0 <= target_idx < len(self.visible_track_rows):
            if active_idx != target_idx:
                self._row_thumb_fade_idx = target_idx
                self._row_thumb_fade_level = 1
                active_idx = target_idx
                cur_lvl = 1
            if cur_lvl < max_steps:
                self._row_thumb_fade_level = cur_lvl + 1
                need_more = True
        elif 0 <= active_idx < len(self.visible_track_rows):
            if cur_lvl > 1:
                self._row_thumb_fade_level = cur_lvl - 1
                need_more = True
            else:
                self._row_thumb_fade_level = 0
                self._row_thumb_fade_idx = -1

        self._draw_track_canvas()
        if need_more:
            self._row_thumb_fade_after_id = self.after(20, self._step_row_thumb_fade)

    def _row_index_at_canvas_y(self, canvas_y: float) -> int:
        hdr_h = max(32, self._scale_font_size(10, 8, 15) * 2 + 12)
        if canvas_y < hdr_h:
            return -1
        sub_px = float(getattr(self, "_track_scroll_px", 0.0) or 0.0) % float(max(1, TRACK_ROW_HEIGHT))
        rel_y = (float(canvas_y) - (hdr_h + 2.0)) + sub_px
        if rel_y < 0.0:
            return -1
        idx = int(rel_y // float(max(1, TRACK_ROW_HEIGHT)))
        if 0 <= idx < len(self.visible_track_rows):
            return idx
        return -1

    def _on_canvas_motion(self, event):
        if self._resizing_col or self._dragging_col:
            return
        if event.y < max(32, self._scale_font_size(10, 8, 15) * 2 + 12):
            ox = -self._scroll_x_offset
            if ox + 4 <= event.x <= ox + 32:
                self.track_canvas.configure(cursor="")
                if self._hovered_row_idx != -1 or self._hovered_link_cell is not None:
                    self._hovered_row_idx = -1
                    self._hovered_link_cell = None
                    self._draw_track_canvas()
                return
            self.track_canvas.configure(cursor="")
            if self._hovered_row_idx != -1 or self._hovered_link_cell is not None:
                self._hovered_row_idx = -1
                self._hovered_link_cell = None
                self._draw_track_canvas()
            return

        row_idx = self._row_index_at_canvas_y(event.y)

        ox = -self._scroll_x_offset
        px1 = self._row_thumb_x_start(ox)
        r_th_sz = self._row_thumb_slot_size()
        over_thumb = (
            row_idx != -1
            and self.view_mode == "ALL_TRACKS"
            and getattr(self, "show_track_thumbnails", True)
            and (px1 <= event.x <= px1 + r_th_sz)
        )
        new_thumb_hover = row_idx if over_thumb else -1

        hovered_col = self._col_at_canvas_x(event.x) if row_idx != -1 else None
        is_unanalyzed_key = False
        if row_idx != -1 and hovered_col == "key":
            h_trk = self.visible_track_rows[row_idx]
            h_cam = (h_trk.get("camelot") or "").strip().upper()
            is_unanalyzed_key = not (h_cam and h_cam in CAMELOT_COLORS)
        link_cell = (
            (row_idx, hovered_col)
            if (row_idx != -1 and (hovered_col in ("fav", "artist", "album") or is_unanalyzed_key))
            else None
        )
        self.track_canvas.configure(cursor="hand2" if (link_cell or over_thumb) else "")

        thumb_changed = new_thumb_hover != self._hovered_row_thumb_idx
        if thumb_changed:
            self._hovered_row_thumb_idx = new_thumb_hover
            if self._row_thumb_fade_after_id is None:
                self._row_thumb_fade_after_id = self.after(10, self._step_row_thumb_fade)

        if row_idx != self._hovered_row_idx or link_cell != self._hovered_link_cell or (thumb_changed and self._row_thumb_fade_after_id is None):
            self._hovered_row_idx = row_idx
            self._hovered_link_cell = link_cell
            self._draw_track_canvas()

    def _on_canvas_leave(self, _event=None):
        if not self._resizing_col and not self._dragging_col:
            self.track_canvas.configure(cursor="")
        thumb_changed = self._hovered_row_thumb_idx != -1
        if thumb_changed:
            self._hovered_row_thumb_idx = -1
            if self._row_thumb_fade_after_id is None:
                self._row_thumb_fade_after_id = self.after(10, self._step_row_thumb_fade)
        if self._hovered_row_idx != -1 or self._hovered_link_cell is not None or thumb_changed:
            self._hovered_row_idx = -1
            self._hovered_link_cell = None
            self._draw_track_canvas()

    def _on_canvas_press(self, event):
        ox = -self._scroll_x_offset
        if event.y < max(32, self._scale_font_size(10, 8, 15) * 2 + 12):
            if ox + 4 <= event.x <= ox + 32:
                self.toggle_select_all_tracks()
                return
            for x1, x2, ck in getattr(self, "_divider_hitboxes", []):
                if x1 <= event.x <= x2:
                    self._resizing_col = ck
                    self._resize_start_x = event.x_root
                    self._resize_start_w = self.col_widths[ck]
                    return
            for x1, x2, ck in getattr(self, "_header_hitboxes", []):
                if x1 <= event.x <= x2:
                    self._drag_candidate_col = ck
                    self._drag_start_x = event.x
                    self._dragging_col = None
                    self._drag_drop_index = None
                    return
            return

        row_idx = self._row_index_at_canvas_y(event.y)
        if row_idx < 0:
            return

        trk = self.visible_track_rows[row_idx]
        if ox + 6 <= event.x <= ox + 32:
            tid = trk["id"]
            if tid in self.selected_track_ids:
                self.selected_track_ids.discard(tid)
            else:
                self.selected_track_ids.add(tid)
            self._update_selected_counter()
            self._draw_track_canvas()
            return

        cols_x0 = self._row_cols_x_start(ox)
        if self._row_thumb_x_start(ox) <= event.x < cols_x0:
            if self.player.current_path == trk.get("path"):
                self.toggle_play_pause()
            else:
                self.play_track_from_list(self.visible_track_rows, row_idx)
            return

        clicked_col = self._col_at_canvas_x(event.x)
        if clicked_col == "fav":
            self.toggle_track_favorite(trk)
            return
        if clicked_col == "artist" and trk.get("artist"):
            self.open_artist_detail(trk["artist"])
            return
        if clicked_col == "album" and trk.get("album_dir"):
            self.open_album_detail(trk["album_dir"])
            return
        if clicked_col == "key":
            cam = (trk.get("camelot") or "").strip().upper()
            if not (cam and cam in CAMELOT_COLORS):
                self._run_multicore_analysis(
                    [(trk["id"], trk["path"], trk.get("duration", 0.0))],
                    label=f"'{trk['title']}'",
                )
                return

    def _on_canvas_drag(self, event):
        if self._resizing_col:
            col_key = self._resizing_col
            delta = event.x_root - self._resize_start_x
            new_w = max(self.col_min_widths[col_key], self._resize_start_w + delta)
            if new_w != self.col_widths[col_key]:
                self.col_widths[col_key] = new_w
                self._draw_track_canvas()
            return

        if self._drag_candidate_col:
            if not self._dragging_col and abs(event.x - self._drag_start_x) >= 6:
                self._dragging_col = self._drag_candidate_col
                self.track_canvas.configure(cursor="sb_h_double_arrow")

            if self._dragging_col:
                self._drag_cursor_x = event.x
                ox = -self._scroll_x_offset
                cur_x = self._row_cols_x_start(ox)
                drop_idx = len(self.col_order)
                for idx_c, ck in enumerate(self.col_order):
                    mid_x = cur_x + self.col_widths[ck] / 2.0
                    if event.x < mid_x:
                        drop_idx = idx_c
                        break
                    cur_x += self.col_widths[ck] + 8
                self._drag_drop_index = drop_idx
                self._draw_track_canvas()

    def _on_canvas_release(self, _event=None):
        if self._resizing_col:
            self._resizing_col = None
            self._save_ui_prefs()
            return

        if self._dragging_col:
            moved_col = self._dragging_col
            drop_idx = self._drag_drop_index
            self._dragging_col = None
            self._drag_candidate_col = None
            self._drag_drop_index = None
            self.track_canvas.configure(cursor="")

            if drop_idx is not None and moved_col in self.col_order:
                old_idx = self.col_order.index(moved_col)
                self.col_order.pop(old_idx)
                if drop_idx > old_idx:
                    drop_idx -= 1
                drop_idx = max(0, min(len(self.col_order), drop_idx))
                self.col_order.insert(drop_idx, moved_col)
                self._save_ui_prefs()

            self._draw_track_canvas()
            return

        if self._drag_candidate_col:
            clicked_col = self._drag_candidate_col
            self._drag_candidate_col = None
            self.on_column_header_click(clicked_col)

    def _on_canvas_double_click(self, event):
        if event.y < max(34, self._scale_font_size(10, 8, 15) * 2 + 14):
            return
        row_idx = self._row_index_at_canvas_y(event.y)
        if 0 <= row_idx < len(self.visible_track_rows):
            self.play_track_from_list(self.visible_track_rows, row_idx)

    # --- Save File ---

    def save_playlist_as_zip(self):
        if self.view_mode != "PLAYLIST" or self.active_playlist_id is None:
            return
        if self.selected_track_ids:
            ids = list(self.selected_track_ids)
            placeholders = ",".join("?" for _ in ids)
            rows = self._read_conn.execute(
                f"""
                SELECT t.path, t.artist, t.title, pt.position
                FROM tracks t
                JOIN playlist_tracks pt ON pt.track_id = t.id
                WHERE pt.playlist_id = ? AND t.id IN ({placeholders})
                ORDER BY pt.position ASC
                """,
                [self.active_playlist_id, *ids],
            ).fetchall()
        else:
            rows = self._read_conn.execute(
                """
                SELECT t.path, t.artist, t.title, pt.position
                FROM tracks t
                JOIN playlist_tracks pt ON pt.track_id = t.id
                WHERE pt.playlist_id = ?
                ORDER BY pt.position ASC
                """,
                (self.active_playlist_id,),
            ).fetchall()

        tracks_info = [dict(r) for r in rows if os.path.exists(r["path"])]
        if not tracks_info:
            messagebox.showinfo(
                "No Audio Files Found",
                "This playlist has no existing audio files on disk to package into a ZIP.",
            )
            return

        safe_pl_name = re.sub(r'[\\/:*?"<>|]+', "_", self.active_playlist_name or "Playlist").strip() or "Playlist"
        dest_zip = filedialog.asksaveasfilename(
            title="Save Playlist as ZIP...",
            initialfile=f"{safe_pl_name}.zip",
            defaultextension=".zip",
            filetypes=[("ZIP Archive", "*.zip"), ("All Files", "*.*")],
        )
        if not dest_zip:
            return

        self._write_tracks_to_zip_async(tracks_info, dest_zip, archive_label=self.active_playlist_name or "Playlist")

    def _write_tracks_to_zip_async(self, tracks_info: list, dest_zip: str, archive_label: str):
        total = len(tracks_info)
        self._set_progress(
            0.0,
            f"ZIP // Packaging {total:,} track(s) into '{Path(dest_zip).name}' (read-only)...",
            accent=THEME["accent_cyan"],
        )

        def zip_worker():
            used_names = set()
            added = 0
            try:
                with zipfile.ZipFile(dest_zip, mode="w", compression=zipfile.ZIP_STORED) as zf:
                    for idx, item in enumerate(tracks_info, start=1):
                        src_path = Path(item["path"])
                        if not src_path.exists():
                            continue

                        base_arc = f"{idx:02d} - {src_path.name}" if total >= 10 else f"{idx} - {src_path.name}"
                        base_arc = re.sub(r'[\\/:*?"<>|]+', "_", base_arc)
                        arc_name = base_arc
                        dup_n = 2
                        while arc_name.lower() in used_names:
                            stem = Path(base_arc).stem
                            ext = Path(base_arc).suffix
                            arc_name = f"{stem} ({dup_n}){ext}"
                            dup_n += 1
                        used_names.add(arc_name.lower())

                        zf.write(str(src_path), arcname=arc_name)
                        added += 1

                        if idx % 2 == 0 or idx == total:
                            frac = idx / float(total)
                            self.after(
                                0,
                                lambda f=frac, cur=idx, tot=total, fn=src_path.name: self._set_progress(
                                    f,
                                    f"ZIP [{cur:,}/{tot:,}] // Added '{fn}'",
                                    accent=THEME["accent_cyan"],
                                ),
                            )

                self.after(
                    0,
                    lambda c=added, zname=Path(dest_zip).name, lbl=archive_label: self._set_progress(
                        1.0,
                        f"SAVED ZIP // Packed {c:,} song(s) from '{lbl}' into '{zname}' (originals untouched).",
                        accent=THEME["accent_green"],
                    ),
                )
            except Exception as exc:
                self.after(
                    0,
                    lambda err=exc: (
                        self._set_progress(0.0, f"ZIP ERROR // {err}", accent=THEME["accent_red"]),
                        messagebox.showerror("ZIP Error", f"Could not create ZIP archive:\n{err}"),
                    ),
                )

        threading.Thread(target=zip_worker, daemon=True).start()

    # --- Playlists Management ---
    def create_new_playlist_dialog(self):
        dialog = ctk.CTkInputDialog(
            text="Enter a name for the new playlist:",
            title="Create Playlist",
        )
        name = dialog.get_input()
        if not name or not name.strip():
            return
        clean = name.strip()
        with self.db.connect() as conn:
            conn.execute("INSERT OR IGNORE INTO playlists (name) VALUES (?)", (clean,))
        self.refresh_sidebar_playlists()

    def delete_playlist(self, playlist_id: int, playlist_name: str):
        if not messagebox.askyesno("Delete Playlist", f"Delete playlist '{playlist_name}'?"):
            return
        with self.db.connect() as conn:
            conn.execute("DELETE FROM playlists WHERE id = ?", (playlist_id,))
        if self.view_mode == "PLAYLIST" and self.active_playlist_id == playlist_id:
            self.switch_to_albums_view()
        self.refresh_sidebar_playlists()

    def open_playlist_view(self, playlist_id: int, playlist_name: str):
        self.view_mode = "PLAYLIST"
        self.active_playlist_id = playlist_id
        self.active_playlist_name = playlist_name
        self.active_album_dir = None
        self.back_btn.pack_forget()
        self._set_nav_button_style(self.nav_albums_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        self._set_nav_button_style(self.nav_tracks_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        self.refresh_sidebar_playlists()
        self.reload_current_view(reset_offset=True)


    def refresh_sidebar_playlists(self):
        self._playlist_row_hover_entries = []
        try:
            self.playlists_scroll._scrollbar.grid_remove()
        except Exception:
            pass
        for w in self.playlists_scroll.winfo_children():
            w.destroy()

        rows = self._read_conn.execute(
            """
            SELECT p.id, p.name, COUNT(pt.track_id) AS cnt
            FROM playlists p
            LEFT JOIN playlist_tracks pt ON pt.playlist_id = p.id
            GROUP BY p.id, p.name
            ORDER BY p.name COLLATE NOCASE
            """
        ).fetchall()

        if not rows:
            ctk.CTkLabel(
                self.playlists_scroll,
                text="No playlists yet.\nClick + NEW to create one.",
                font=(FONT_UI, 11),
                text_color=THEME["text_muted"],
                justify="left",
            ).pack(anchor="w", padx=6, pady=6)
            return

        for r in rows:
            pid = r["id"]
            pname = r["name"]
            cnt = r["cnt"]
            is_sel = (self.view_mode == "PLAYLIST" and self.active_playlist_id == pid)

            row = ctk.CTkFrame(
                self.playlists_scroll,
                fg_color=THEME["selected_bg"] if is_sel else THEME["bg_card"],
                corner_radius=5,
                height=30,
            )
            row.pack(fill="x", pady=2)
            row.pack_propagate(False)

            pl_main_btn = ctk.CTkButton(
                row,
                text=f"♪ {pname} ({cnt})",
                anchor="w",
                font=(FONT_MONO, 11),
                fg_color="transparent",
                hover_color=THEME["bg_card_hover"],
                text_color=THEME["accent_cyan"] if is_sel else THEME["text_primary"],
                command=lambda p_id=pid, p_nm=pname: self.open_playlist_view(p_id, p_nm),
            )
            pl_main_btn.pack(side="left", padx=(4, 2), fill="both", expand=True)

            pl_del_btn = ctk.CTkButton(
                row,
                text="✕",
                width=22,
                height=22,
                font=(FONT_MONO, 10, "bold"),
                fg_color="transparent",
                hover_color=THEME["accent_red"],
                text_color=THEME["text_muted"],
                command=lambda p_id=pid, p_nm=pname: self.delete_playlist(p_id, p_nm),
            )

            if not hasattr(self, "_playlist_row_hover_entries"):
                self._playlist_row_hover_entries = []
                self._playlist_hover_poll_id = None

            self._playlist_row_hover_entries.append((row, pl_main_btn, pl_del_btn))

            def _ensure_playlist_hover_poller():
                if getattr(self, "_playlist_hover_poll_id", None) is not None:
                    return

                def _poll_playlist_hovers():
                    self._playlist_hover_poll_id = None
                    try:
                        px = self.winfo_pointerx()
                        py = self.winfo_pointery()
                    except Exception:
                        px = py = None

                    any_hovered = False
                    for r_w, m_btn, d_btn in list(getattr(self, "_playlist_row_hover_entries", [])):
                        try:
                            if not r_w.winfo_exists():
                                continue
                            is_over = False
                            if px is not None and py is not None:
                                for w_chk in (r_w, m_btn, d_btn):
                                    if w_chk.winfo_exists() and w_chk.winfo_ismapped():
                                        wx = w_chk.winfo_rootx()
                                        wy = w_chk.winfo_rooty()
                                        ww = w_chk.winfo_width()
                                        wh = w_chk.winfo_height()
                                        if wx <= px <= wx + ww and wy <= py <= wy + wh:
                                            is_over = True
                                            break
                            if is_over:
                                any_hovered = True
                                if not d_btn.winfo_ismapped():
                                    d_btn.pack(side="right", padx=4)
                            else:
                                if d_btn.winfo_ismapped():
                                    d_btn.pack_forget()
                        except Exception:
                            pass

                    if any_hovered:
                        self._playlist_hover_poll_id = self.after(35, _poll_playlist_hovers)

                self._playlist_hover_poll_id = self.after(20, _poll_playlist_hovers)

            for w_bind in (row, pl_main_btn, pl_del_btn):
                w_bind.bind("<Enter>", lambda _e, fn=_ensure_playlist_hover_poller: fn(), add="+")
                w_bind.bind("<Leave>", lambda _e, fn=_ensure_playlist_hover_poller: fn(), add="+")

    def prompt_add_selected_to_playlist(self):
        track_ids = list(self.selected_track_ids)
        if not track_ids and self.current_playing_track:
            track_ids = [self.current_playing_track["id"]]

        if not track_ids:
            messagebox.showinfo(
                "Select Songs First",
                "Check one or more songs (or right-click a song) first, then add to playlist.",
            )
            return

        playlists = self._read_conn.execute(
            "SELECT id, name FROM playlists ORDER BY name COLLATE NOCASE"
        ).fetchall()

        popup = ctk.CTkToplevel(self)
        popup.title("Add Song(s) to Playlist")
        popup.geometry("380x260")
        popup.configure(fg_color=THEME["bg_panel"])
        popup.transient(self)
        popup.grab_set()

        ctk.CTkLabel(
            popup,
            text=f"Add {len(track_ids):,} song(s) to playlist:",
            font=(FONT_UI, 13, "bold"),
            text_color=THEME["text_primary"],
        ).pack(padx=16, pady=(14, 8), anchor="w")

        names = [p["name"] for p in playlists]
        name_to_id = {p["name"]: p["id"] for p in playlists}

        selected_pl_var = ctk.StringVar(value=names[0] if names else "")
        if names:
            ctk.CTkLabel(
                popup,
                text="Choose existing playlist:",
                font=(FONT_MONO, 10),
                text_color=THEME["text_secondary"],
            ).pack(padx=16, anchor="w")

            ctk.CTkOptionMenu(
                popup,
                values=names,
                variable=selected_pl_var,
                fg_color=THEME["bg_card"],
                button_color=THEME["bg_elevated"],
                text_color=THEME["accent_cyan"],
            ).pack(fill="x", padx=16, pady=(2, 10))

        ctk.CTkLabel(
            popup,
            text="Or create new playlist:",
            font=(FONT_MONO, 10),
            text_color=THEME["text_secondary"],
        ).pack(padx=16, anchor="w")

        new_pl_entry = ctk.CTkEntry(
            popup,
            placeholder_text="New playlist name (optional)...",
            fg_color=THEME["bg_card"],
            border_color=THEME["border"],
        )
        new_pl_entry.pack(fill="x", padx=16, pady=(2, 14))

        def confirm_add():
            new_name = new_pl_entry.get().strip()
            with self.db.connect() as conn:
                if new_name:
                    conn.execute("INSERT OR IGNORE INTO playlists (name) VALUES (?)", (new_name,))
                    row = conn.execute("SELECT id FROM playlists WHERE name = ?", (new_name,)).fetchone()
                    target_pid = row["id"]
                    target_name = new_name
                elif selected_pl_var.get() in name_to_id:
                    target_pid = name_to_id[selected_pl_var.get()]
                    target_name = selected_pl_var.get()
                else:
                    messagebox.showwarning("Playlist Required", "Enter a playlist name or select one.", parent=popup)
                    return

                cur_max = conn.execute(
                    "SELECT COALESCE(MAX(position), 0) FROM playlist_tracks WHERE playlist_id = ?",
                    (target_pid,),
                ).fetchone()[0]

                inserts = [
                    (target_pid, tid, cur_max + i + 1)
                    for i, tid in enumerate(track_ids)
                ]
                conn.executemany(
                    "INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id, position) VALUES (?, ?, ?)",
                    inserts,
                )

            popup.destroy()
            self.refresh_sidebar_playlists()
            if self.view_mode == "PLAYLIST" and self.active_playlist_id == target_pid:
                self.reload_current_view(reset_offset=False)
            self._set_progress(
                1.0,
                f"PLAYLIST // Added {len(track_ids):,} song(s) to '{target_name}'.",
                accent=THEME["accent_cyan"],
            )

        ctk.CTkButton(
            popup,
            text="ADD TO PLAYLIST",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["accent_amber"],
            hover_color=THEME["accent_amber_hover"],
            text_color="#090A14",
            command=confirm_add,
        ).pack(fill="x", padx=16, pady=(0, 12))

    def remove_selected_from_active_playlist(self):
        if self.view_mode != "PLAYLIST" or not self.active_playlist_id or not self.selected_track_ids:
            return
        ids = list(self.selected_track_ids)
        placeholders = ",".join("?" for _ in ids)
        with self.db.connect() as conn:
            conn.execute(
                f"DELETE FROM playlist_tracks WHERE playlist_id = ? AND track_id IN ({placeholders})",
                [self.active_playlist_id, *ids],
            )
        self.selected_track_ids.clear()
        self._update_selected_counter()
        self.refresh_sidebar_playlists()
        self.reload_current_view(reset_offset=False)

    # --- Progress Bar Helper ---
    def _close_hamburger_menu(self):
        win = getattr(self, "hamburger_window", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
            self.hamburger_window = None

    def _invoke_hamburger_action(self, fn):
        self._close_hamburger_menu()
        fn()

    def cancel_tag_scan(self):
        if not self._scan_running:
            return
        self._cancel_scan = True
        if hasattr(self, "tracks_stop_scan_btn") and self.tracks_stop_scan_btn.winfo_exists():
            self.tracks_stop_scan_btn.configure(state="disabled", text="■ STOPPING...")
        self._rebuild_hamburger_menu()
        self.status_lbl.configure(text="SCAN // Stopping ID3 tag scan...")

    def _sync_track_view_action_buttons(self):
        if hasattr(self, "tracks_scan_btn") and self.tracks_scan_btn.winfo_exists():
            if self._scan_running:
                self.tracks_scan_btn.configure(state="disabled", text="↻ SCANNING...")
            else:
                self.tracks_scan_btn.configure(state="normal", text="↻ SCAN TAGS")

        if hasattr(self, "tracks_stop_scan_btn") and self.tracks_stop_scan_btn.winfo_exists():
            if self._scan_running:
                self.tracks_stop_scan_btn.configure(
                    state="disabled" if self._cancel_scan else "normal",
                    text="■ STOPPING..." if self._cancel_scan else "■ STOP SCAN",
                )
                if not self.tracks_stop_scan_btn.winfo_ismapped():
                    anchor_w = self.tracks_scan_btn if hasattr(self, "tracks_scan_btn") else None
                    if anchor_w is not None:
                        self.tracks_stop_scan_btn.pack(side="left", padx=(0, 6), pady=6, after=anchor_w)
                    else:
                        self.tracks_stop_scan_btn.pack(side="left", padx=(0, 6), pady=6)
            else:
                if self.tracks_stop_scan_btn.winfo_ismapped():
                    self.tracks_stop_scan_btn.pack_forget()

        if hasattr(self, "tracks_analyze_btn") and self.tracks_analyze_btn.winfo_exists():
            if self._analysis_running:
                self.tracks_analyze_btn.configure(state="disabled", text="⚡ ANALYZING...")
            else:
                cnt = len(self.selected_track_ids)
                self.tracks_analyze_btn.configure(state="normal", text=f"⚡ ANALYZE ({cnt:,})")

        if hasattr(self, "tracks_cancel_analyze_btn") and self.tracks_cancel_analyze_btn.winfo_exists():
            if self._analysis_running:
                self.tracks_cancel_analyze_btn.configure(state="normal", text="✕ CANCEL")
                if not self.tracks_cancel_analyze_btn.winfo_ismapped():
                    self.tracks_cancel_analyze_btn.pack(side="left", padx=6, pady=6, after=self.tracks_analyze_btn)
            else:
                if self.tracks_cancel_analyze_btn.winfo_ismapped():
                    self.tracks_cancel_analyze_btn.pack_forget()

    def _build_sidebar_style_menu_row(
        self,
        parent,
        icon_char: str,
        label_text: str,
        command,
        text_color: str,
        icon_color: str | None = None,
        fg_color: str | None = None,
        pady: tuple[int, int] | int = 2,
    ):
        row_fg = fg_color or THEME["bg_card"]
        row = ctk.CTkFrame(
            parent,
            fg_color=row_fg,
            corner_radius=6,
            height=32,
        )
        row.pack(fill="x", padx=12, pady=pady)
        row.pack_propagate(False)

        icon_lbl = ctk.CTkLabel(
            row,
            text=icon_char,
            width=24,
            anchor="center",
            font=(FONT_MONO, 12, "bold"),
            text_color=icon_color or text_color,
            fg_color="transparent",
        )
        icon_lbl.pack(side="left", padx=(8, 4))

        text_btn = ctk.CTkButton(
            row,
            text=label_text,
            anchor="w",
            font=(FONT_MONO, 11, "bold"),
            height=32,
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            text_color=text_color,
            command=command,
        )
        text_btn.pack(side="left", fill="both", expand=True, padx=(0, 8))

        def _on_enter(_e):
            if row.winfo_exists():
                row.configure(fg_color=THEME["bg_card_hover"])

        def _on_leave(_e):
            if row.winfo_exists():
                row.configure(fg_color=row_fg)

        for w in (row, icon_lbl, text_btn):
            w.bind("<Enter>", _on_enter, add="+")
            w.bind("<Leave>", _on_leave, add="+")
            if w is not text_btn:
                w.bind("<ButtonPress-1>", lambda _e, cmd=command: cmd(), add="+")

        return row

    def _rebuild_hamburger_menu(self):
        self._sync_track_view_action_buttons()
        win = getattr(self, "hamburger_window", None)
        if win is None or not win.winfo_exists():
            return
        for child in win.winfo_children():
            child.destroy()

        outer = ctk.CTkFrame(
            win,
            fg_color=THEME["bg_panel"],
            border_width=0,
            corner_radius=14,
        )
        outer.pack(fill="both", expand=True, padx=8, pady=8)

        hdr_row = ctk.CTkFrame(outer, fg_color="transparent")
        hdr_row.pack(fill="x", padx=12, pady=(10, 6))

        ctk.CTkLabel(
            hdr_row,
            text="CRATE OPTIONS",
            font=(FONT_DISPLAY, 18),
            text_color=THEME["wave_played"],
            anchor="w",
        ).pack(side="left")

        ctk.CTkButton(
            hdr_row,
            text="✕",
            width=26,
            height=26,
            corner_radius=6,
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_amber"],
            command=self._close_hamburger_menu,
        ).pack(side="right")

        scan_label = "SCANNING TAGS..." if self._scan_running else "SCAN TAGS"
        self._build_sidebar_style_menu_row(
            outer,
            icon_char="↻",
            label_text=scan_label,
            command=lambda: self._invoke_hamburger_action(self.start_tag_only_scan),
            text_color=THEME["text_primary"],
            icon_color=THEME["accent_amber"],
            pady=(2, 2),
        )

        self._build_sidebar_style_menu_row(
            outer,
            icon_char="☑",
            label_text="SELECT ALL",
            command=lambda: self._invoke_hamburger_action(self.toggle_select_all_tracks),
            text_color=THEME["text_primary"],
            icon_color=THEME["accent_amber"],
            pady=(2, 2),
        )

        self._build_sidebar_style_menu_row(
            outer,
            icon_char="+",
            label_text="ADD TO PLAYLIST",
            command=lambda: self._invoke_hamburger_action(self.prompt_add_selected_to_playlist),
            text_color=THEME["text_primary"],
            icon_color=THEME["accent_amber"],
            pady=(2, 2),
        )

        sel_count = len(self.selected_track_ids)
        analyze_label = "ANALYZING..." if self._analysis_running else f"ANALYZE ({sel_count:,})"
        self._build_sidebar_style_menu_row(
            outer,
            icon_char="⚡",
            label_text=analyze_label,
            command=lambda: self._invoke_hamburger_action(self.analyze_selected_tracks),
            text_color=THEME["text_primary"],
            icon_color=THEME["accent_cyan"],
            pady=(2, 2),
        )

        if self._analysis_running:
            self._build_sidebar_style_menu_row(
                outer,
                icon_char="✕",
                label_text="CANCEL ANALYSIS",
                command=lambda: self._invoke_hamburger_action(self.cancel_track_analysis),
                text_color=THEME["accent_red"],
                icon_color=THEME["accent_red"],
                pady=(2, 2),
            )

        ctk.CTkLabel(
            outer,
            text="STORAGE & CACHE",
            font=(FONT_DISPLAY, 16),
            text_color=THEME["wave_played"],
            anchor="w",
        ).pack(fill="x", padx=12, pady=(10, 4))

        self._build_sidebar_style_menu_row(
            outer,
            icon_char="✓",
            label_text="INTEGRITY & MISSING CHECK",
            command=lambda: self._invoke_hamburger_action(self.run_readonly_integrity_check),
            text_color=THEME["text_primary"],
            icon_color=THEME["accent_green"],
            pady=(2, 2),
        )

        cache_folder_name = os.path.basename(APP_DATA_DIR) or APP_DATA_DIR
        self._build_sidebar_style_menu_row(
            outer,
            icon_char="▸",
            label_text=f"CACHE DIR ({cache_folder_name})",
            command=lambda: self._invoke_hamburger_action(self.choose_cache_directory),
            text_color=THEME["accent_amber"],
            icon_color=THEME["accent_amber"],
            fg_color=THEME["selected_bg"],
            pady=(2, 12),
        )

    def _open_fs_hamburger_menu(self):
        self._open_center_options_window()

    def choose_cache_directory(self):
        chosen = filedialog.askdirectory(
            title="Select Cache Directory for Library DB, Thumbnails & Analysis Cache",
            initialdir=APP_DATA_DIR if os.path.isdir(APP_DATA_DIR) else os.path.expanduser("~"),
        )
        if not chosen:
            return
        new_dir = os.path.normpath(chosen)
        if new_dir.lower() == os.path.normpath(APP_DATA_DIR).lower():
            return

        move_existing = messagebox.askyesno(
            "Migrate Existing Cache Data",
            f"Switch cache folder to:\n{new_dir}\n\n"
            "Copy existing library database, thumbnails, and analysis cache into the new folder?",
        )

        old_db_path = DB_FILE
        old_thumbs_dir = THUMBS_DIR
        old_analysis_cache = ANALYSIS_CACHE_FILE
        old_ui_prefs = UI_PREFS_FILE

        try:
            self._read_conn.close()
        except Exception:
            pass

        if move_existing:
            os.makedirs(new_dir, exist_ok=True)
            if os.path.exists(old_db_path):
                for ext in ("", "-wal", "-shm"):
                    sf_p = old_db_path + ext
                    if os.path.exists(sf_p):
                        shutil.copy2(sf_p, os.path.join(new_dir, os.path.basename(sf_p)))
            if os.path.exists(old_analysis_cache):
                shutil.copy2(old_analysis_cache, os.path.join(new_dir, "analysis_cache.json"))
            if os.path.exists(old_ui_prefs):
                shutil.copy2(old_ui_prefs, os.path.join(new_dir, "ui_layout.json"))
            if os.path.isdir(old_thumbs_dir):
                dst_t = os.path.join(new_dir, "thumbs")
                os.makedirs(dst_t, exist_ok=True)
                for tf in Path(old_thumbs_dir).iterdir():
                    if tf.is_file():
                        shutil.copy2(str(tf), os.path.join(dst_t, tf.name))

        _save_configured_cache_dir(new_dir)
        _apply_cache_paths(new_dir)
    
        self.db = LibraryDatabase(DB_FILE)
        self._read_conn = self.db.connect()
        self._analysis_cache_mem = self._load_analysis_cache_map()
        self._ctk_thumb_lru.clear()
        self._tk_grid_thumb_lru.clear()
        if hasattr(self, "_tk_row_thumb_lru"):
            self._tk_row_thumb_lru.clear()
        if hasattr(self, "_plex_pil_lru"):
            self._plex_pil_lru.clear()
        self._plex_play_photo_frames = []

        self.refresh_sidebar_folders()
        self.refresh_sidebar_playlists()
        self.sync_cache_thumbnails_on_startup()
        self.sync_cache_analysis_on_startup()
        self.reload_current_view(reset_offset=True)
        self._rebuild_hamburger_menu()
        self._set_progress(1.0, f"CACHE // Active cache folder set to '{APP_DATA_DIR}'.", accent=THEME["accent_green"])

    def _open_center_options_window(self):
        existing = getattr(self, "hamburger_window", None)
        if existing is not None and existing.winfo_exists():
            self._close_hamburger_menu()
            return

        win = ctk.CTkToplevel(self)
        self.hamburger_window = win
        win.title("Crate Options")
        win.configure(fg_color=THEME["bg_app"])
        win.resizable(False, False)
        win.transient(self)
        win.protocol("WM_DELETE_WINDOW", self._close_hamburger_menu)
        win.bind("<Escape>", lambda _e: self._close_hamburger_menu())

        self._rebuild_hamburger_menu()
        win.update_idletasks()

        w = max(win.winfo_reqwidth(), 380)
        h = max(win.winfo_reqheight(), 320)

        # Center on the active monitor/screen
        mon_x, mon_y, mon_w, mon_h = self._get_current_monitor_bounds()
        cx = mon_x + max(0, (mon_w - w) // 2)
        cy = mon_y + max(0, (mon_h - h) // 2)

        win.geometry(f"{w}x{h}+{cx}+{cy}")
        win.lift()
        win.focus_force()
        try:
            win.grab_set()
        except Exception:
            pass


    def _open_hamburger_menu(self):
        self._open_center_options_window()

    def _is_any_progress_task_running(self) -> bool:
        return bool(
            getattr(self, "_scan_running", False)
            or getattr(self, "_analysis_running", False)
            or getattr(self, "_art_fetch_running", False)
        )

    def _sync_progress_bar_visibility(self):
        active = self._is_any_progress_task_running()
        pct_lbl = getattr(self, "progress_pct_lbl", None)
        if pct_lbl is not None and pct_lbl.winfo_exists():
            if active:
                if not pct_lbl.winfo_ismapped():
                    pct_lbl.pack(side="right", padx=(8, 0))
            else:
                pct_lbl.configure(text="")
                if pct_lbl.winfo_ismapped():
                    pct_lbl.pack_forget()

        pb = getattr(self, "progress_bar", None)
        if pb is None or not pb.winfo_exists():
            return
        if active:
            if not pb.winfo_ismapped():
                pb.pack(fill="x", padx=12, pady=(0, 5))
        else:
            if pb.winfo_ismapped():
                pb.pack_forget()

    def _cancel_status_fade_timer(self):
        fade_id = getattr(self, "_status_fade_after_id", None)
        if fade_id is not None:
            try:
                self.after_cancel(fade_id)
            except Exception:
                pass
            self._status_fade_after_id = None
        self._status_fade_steps_left = 0

    def _on_status_bar_hover_enter(self):
        self._status_hover_active = True
        self._cancel_status_fade_timer()
        lbl = getattr(self, "status_lbl", None)
        if lbl is None or not lbl.winfo_exists():
            return
        msg = getattr(self, "_last_status_message", "") or lbl.cget("text") or ""
        if msg:
            col = getattr(self, "_last_status_color", None) or THEME["text_secondary"]
            lbl.configure(text=msg, text_color=col)

    def _on_status_bar_hover_leave(self):
        self._status_hover_active = False
        if self._is_any_progress_task_running():
            return
        lbl = getattr(self, "status_lbl", None)
        if lbl is None or not lbl.winfo_exists():
            return
        if (getattr(self, "_last_status_message", "") or "").strip():
            self._schedule_status_message_fadeout(400)

    def _schedule_status_message_fadeout(self, delay_ms: int = 10000):
        self._cancel_status_fade_timer()
        if self._is_any_progress_task_running() or bool(getattr(self, "_status_hover_active", False)):
            return
        self._status_fade_after_id = self.after(max(100, int(delay_ms)), self._begin_status_message_fadeout)

    def _begin_status_message_fadeout(self):
        self._status_fade_after_id = None
        if self._is_any_progress_task_running() or bool(getattr(self, "_status_hover_active", False)):
            return
        self._status_fade_steps_left = 10
        self._step_status_message_fadeout()

    def _step_status_message_fadeout(self):
        self._status_fade_after_id = None
        if self._is_any_progress_task_running() or bool(getattr(self, "_status_hover_active", False)):
            return
        lbl = getattr(self, "status_lbl", None)
        if lbl is None or not lbl.winfo_exists():
            return
        steps_left = int(getattr(self, "_status_fade_steps_left", 0) or 0)
        if steps_left <= 0:
            lbl.configure(text="", text_color=THEME["text_secondary"])
            return
        factor = steps_left / 10.0
        base_hex = getattr(self, "_last_status_color", None) or THEME.get("text_secondary") or "#C2ACA0"
        bg_hex = THEME.get("bg_panel") or "#120F16"
        faded_hex = self._lerp_hex(bg_hex, base_hex, factor)
        lbl.configure(text_color=faded_hex)
        self._status_fade_steps_left = steps_left - 1
        self._status_fade_after_id = self.after(60, self._step_status_message_fadeout)

    def _set_progress(self, fraction: float, status_text: str, accent: str | None = None):
        clamped = max(0.0, min(1.0, float(fraction)))
        active = self._is_any_progress_task_running()
        if status_text:
            self._last_status_message = status_text
            self._last_status_color = THEME["text_secondary"]
        if accent:
            self.progress_bar.configure(progress_color=accent)
            self.progress_pct_lbl.configure(text_color=accent)
        self.progress_bar.set(clamped)
        if active:
            self.progress_pct_lbl.configure(text=f"{clamped * 100.0:.1f}%")
            self._cancel_status_fade_timer()
        else:
            self.progress_pct_lbl.configure(text="")
            if status_text and not bool(getattr(self, "_status_hover_active", False)):
                self._schedule_status_message_fadeout(10000)
            elif not status_text:
                self._cancel_status_fade_timer()
        self.status_lbl.configure(text=status_text, text_color=THEME["text_secondary"])
        self._sync_progress_bar_visibility()

    # --- Column Header Sorting ---
    def on_column_header_click(self, col_key: str):
        if self.sort_col == col_key:
            self.sort_asc = not self.sort_asc
        else:
            self.sort_col = col_key
            self.sort_asc = True
        self.reload_current_view(reset_offset=True)

    def on_sort_dropdown_changed(self, value: str):
        mapping = {
            "Album (A → Z)": ("album", True),
            "Artist (A → Z)": ("artist", True),
            "Song (A → Z)": ("title", True),
            "Harmonic Key (1A → 12B)": ("key", True),
            "Key Difference (Closest)": ("key_diff", True),
            "BPM (Low → High)": ("bpm", True),
            "BPM (High → Low)": ("bpm", False),
        }
        if value in mapping:
            self.sort_col, self.sort_asc = mapping[value]
            self.reload_current_view(reset_offset=True)

    # --- Sidebar Folders & Genre/Root Filtering ---
    def _rearrange_music_folders_alphabetically(self):
        with self.db.connect() as conn:
            rows = conn.execute("SELECT path, label FROM root_folders").fetchall()
            if not rows:
                return
            sorted_entries = sorted(
                [(os.path.normpath(r["path"]), (r["label"] or Path(os.path.normpath(r["path"])).name or r["path"]).strip()) for r in rows],
                key=lambda item: (item[1].lower(), item[0].lower()),
            )
            conn.execute("DELETE FROM root_folders")
            conn.executemany(
                "INSERT INTO root_folders (path, label) VALUES (?, ?)",
                sorted_entries,
            )
        try:
            self._read_conn.commit()
        except Exception:
            pass

    def add_music_folder(self):
        chosen = filedialog.askdirectory(title="Select Music Library Folder (e.g. Rock or Funk/Soul)")
        if not chosen:
            return
        norm = os.path.normpath(chosen)
        label = Path(norm).name or norm
        with self.db.connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO root_folders (path, label) VALUES (?, ?)",
                (norm, label),
            )
        self._rearrange_music_folders_alphabetically()
        self.refresh_sidebar_folders()
        self.start_tag_only_scan(target_roots=[norm])
        self._restart_os_folder_watchers()

    def _delete_cached_info_for_folder(self, norm_folder: str, album_dirs: list[str], thumb_paths: list[str]):
        prefix = norm_folder.rstrip(os.sep) + os.sep
        prefix_lower = prefix.lower()
        target_lower = norm_folder.lower()

        for tp in thumb_paths:
            if tp and os.path.exists(tp):
                try:
                    os.remove(tp)
                except Exception:
                    pass
        for adir in album_dirs:
            norm_a = os.path.normpath(adir)
            for key_str in (norm_a, adir):
                h = hashlib.sha1(key_str.encode("utf-8", errors="ignore")).hexdigest()[:16]
                cand = os.path.join(THUMBS_DIR, f"{h}.jpg")
                if os.path.exists(cand):
                    try:
                        os.remove(cand)
                    except Exception:
                        pass
            self._ctk_thumb_lru.pop(adir, None)
            if hasattr(self, "_tk_row_thumb_lru"):
                self._tk_row_thumb_lru.pop(adir, None)
            self._tk_grid_thumb_lru.pop(adir, None)

        cache_map = self._load_analysis_cache_map()
        if cache_map:
            keys_to_del = [
                k for k, v in cache_map.items()
                if k.startswith(prefix_lower)
                or k == target_lower
                or (isinstance(v, dict) and (
                    os.path.normpath(v.get("path") or "").lower().startswith(prefix_lower)
                    or os.path.normpath(v.get("path") or "").lower() == target_lower
                ))
            ]
            if keys_to_del:
                for k in keys_to_del:
                    cache_map.pop(k, None)
                self._save_analysis_cache_map(cache_map)

    def remove_music_folder(self, folder_path: str):
        display_name = Path(os.path.normpath(folder_path)).name or folder_path
        msg = (
            f"Remove '{display_name}' from your Music Folders list?\n"
            f"Path: {folder_path}\n"
            "(Your actual music files on disk will NOT be touched.)"
        )
        if not messagebox.askyesno("Remove Music Folder", msg):
            return

        raw_target = (folder_path or "").strip()
        norm_target = os.path.normpath(raw_target)
        lower_target = norm_target.lower()
        alt_target = norm_target.replace("\\", "/").lower()
        prefix_lower = (norm_target.rstrip(os.sep) + os.sep).lower()
        prefix_alt = (alt_target.rstrip("/") + "/")

        alb_rows = self._read_conn.execute(
            """
            SELECT album_dir, thumb_path FROM albums
            WHERE root_folder IN (?, ?)
               OR LOWER(root_folder) IN (?, ?)
               OR LOWER(REPLACE(album_dir, '/', '\\')) = ?
               OR LOWER(REPLACE(album_dir, '/', '\\')) LIKE ?
               OR LOWER(REPLACE(album_dir, '\\', '/')) LIKE ?
            """,
            (
                raw_target,
                norm_target,
                lower_target,
                alt_target,
                lower_target,
                f"{prefix_lower}%",
                f"{prefix_alt}%",
            ),
        ).fetchall()
        matched_album_dirs = [r["album_dir"] for r in alb_rows]
        matched_thumb_paths = [r["thumb_path"] for r in alb_rows if r["thumb_path"]]

        delete_cache = messagebox.askyesno(
            "Cached Information",
            f"Delete cached cover thumbnails and BPM/key analysis info for '{display_name}'?\n\n"
            "Choose 'Yes' to delete cached info for this folder, or 'No' to keep cached info intact in the cache folder.",
        )

        with self.db.connect() as conn:
            conn.execute(
                """
                DELETE FROM root_folders
                WHERE path IN (?, ?)
                   OR LOWER(path) IN (?, ?)
                   OR LOWER(TRIM(REPLACE(path, '/', '\\'), '\\')) = LOWER(TRIM(?, '\\'))
                """,
                (raw_target, norm_target, lower_target, alt_target, norm_target),
            )

            conn.execute(
                """
                DELETE FROM tracks
                WHERE root_folder IN (?, ?)
                   OR LOWER(root_folder) IN (?, ?)
                   OR LOWER(REPLACE(path, '/', '\\')) = ?
                   OR LOWER(REPLACE(path, '/', '\\')) LIKE ?
                   OR LOWER(REPLACE(path, '\\', '/')) LIKE ?
                """,
                (
                    raw_target,
                    norm_target,
                    lower_target,
                    alt_target,
                    lower_target,
                    f"{prefix_lower}%",
                    f"{prefix_alt}%",
                ),
            )
            conn.execute(
                """
                DELETE FROM albums
                WHERE root_folder IN (?, ?)
                   OR LOWER(root_folder) IN (?, ?)
                   OR LOWER(REPLACE(album_dir, '/', '\\')) = ?
                   OR LOWER(REPLACE(album_dir, '/', '\\')) LIKE ?
                   OR LOWER(REPLACE(album_dir, '\\', '/')) LIKE ?
                """,
                (
                    raw_target,
                    norm_target,
                    lower_target,
                    alt_target,
                    lower_target,
                    f"{prefix_lower}%",
                    f"{prefix_alt}%",
                ),
            )
            conn.execute(
                "DELETE FROM tracks WHERE root_folder NOT IN (SELECT path FROM root_folders)"
            )
            conn.execute(
                "DELETE FROM albums WHERE root_folder NOT IN (SELECT path FROM root_folders)"
            )

        try:
            self._read_conn.commit()
        except Exception:
            pass

        if delete_cache:
            self._delete_cached_info_for_folder(norm_target, matched_album_dirs, matched_thumb_paths)

        sel_norm = os.path.normpath((self.selected_root_filter or "")).lower()
        if self.selected_root_filter in ("", raw_target, norm_target) or sel_norm in ("", lower_target, alt_target):
            self.selected_root_filter = "ALL"
        if self.active_album_dir and os.path.normpath(self.active_album_dir).lower().startswith(lower_target):
            self.active_album_dir = None
            if self.view_mode == "ALBUM_DETAIL":
                self.view_mode = "ALBUMS"
                self.back_btn.pack_forget()

        self.refresh_sidebar_folders()
        self.refresh_sidebar_playlists()
        self.reload_current_view(reset_offset=True)

    def _update_sidebar_folder_selection_only(self) -> bool:
        rows_map = getattr(self, "_sidebar_folder_rows_by_key", None)
        if not isinstance(rows_map, dict) or not rows_map:
            return False
        sel_clean = (self.selected_root_filter or "").strip()
        is_all = (not sel_clean or sel_clean == "ALL")
        sel_norm = "" if is_all else os.path.normpath(sel_clean).lower()
        try:
            for key_norm, entry in rows_map.items():
                row_w = entry.get("row")
                main_btn = entry.get("main_btn")
                rem_btn = entry.get("rem_btn")
                ren_btn = entry.get("ren_btn")
                if row_w is None or not row_w.winfo_exists():
                    return False
                is_sel = (key_norm == "__ALL__") if is_all else (key_norm == sel_norm)
                row_w.configure(fg_color=THEME["selected_bg"] if is_sel else THEME["bg_card"])
                if main_btn is not None and main_btn.winfo_exists():
                    main_btn.configure(text_color=THEME["accent_amber"] if is_sel else THEME["text_primary"])
                if rem_btn is not None and rem_btn.winfo_exists():
                    rem_btn.configure(text_color=THEME["accent_amber"] if is_sel else THEME["text_secondary"])
                if ren_btn is not None and ren_btn.winfo_exists():
                    ren_btn.configure(text_color=THEME["accent_cyan"] if is_sel else THEME["text_secondary"])
            return True
        except Exception:
            return False

    def select_root_filter(self, root_filter: str):
        self.selected_root_filter = root_filter
        if self.view_mode == "PLAYLIST":
            self.switch_to_all_tracks_view()
        if not self._update_sidebar_folder_selection_only():
            self.refresh_sidebar_folders()
        self.reload_current_view(reset_offset=True)

    def refresh_sidebar_folders(self):
        try:
            self.folders_scroll._scrollbar.grid_remove()
        except Exception:
            pass

        roots = sorted(
            self._read_conn.execute("SELECT path, label FROM root_folders").fetchall(),
            key=lambda r: ((r["label"] or Path(os.path.normpath(r["path"])).name or r["path"]).lower(), os.path.normpath(r["path"]).lower()),
        )
        total_albums = int(self._read_conn.execute("SELECT COUNT(*) FROM albums").fetchone()[0] or 0)

        root_sig = tuple(
            (os.path.normpath(r["path"]).lower(), (r["label"] or "").strip() or Path(os.path.normpath(r["path"])).name or r["path"])
            for r in roots
        )
        existing_map = getattr(self, "_sidebar_folder_rows_by_key", None)
        can_update_in_place = (
            isinstance(existing_map, dict)
            and getattr(self, "_sidebar_folder_root_sig", None) == root_sig
            and "__ALL__" in existing_map
            and existing_map["__ALL__"].get("main_btn") is not None
            and existing_map["__ALL__"]["main_btn"].winfo_exists()
            and all(
                existing_map.get(k, {}).get("row") is not None
                and existing_map[k]["row"].winfo_exists()
                for k, _lbl in root_sig
            )
        )

        if can_update_in_place:
            all_entry = existing_map["__ALL__"]
            all_entry["main_btn"].configure(text=f"■ ALL LIBRARIES ({total_albums})")
            self._update_sidebar_folder_selection_only()
            return

        self._folder_row_hover_entries = []
        for w in self.folders_scroll.winfo_children():
            w.destroy()

        all_row = ctk.CTkFrame(
            self.folders_scroll,
            fg_color=THEME["selected_bg"] if self.selected_root_filter == "ALL" else THEME["bg_card"],
            corner_radius=5,
            height=28,
        )
        all_row.pack(fill="x", padx=(0, 2), pady=(1, 2))
        all_row.pack_propagate(False)

        self._sidebar_folder_rows_by_key = {}
        self._sidebar_folder_root_sig = root_sig
        all_main_btn = ctk.CTkButton(
            all_row,
            text=f"■ ALL LIBRARIES ({total_albums})",
            anchor="w",
            font=(FONT_MONO, 11, "bold"),
            fg_color="transparent",
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_amber"] if self.selected_root_filter == "ALL" else THEME["text_primary"],
            command=lambda: self.select_root_filter("ALL"),
        )
        all_main_btn.pack(fill="both", expand=True, padx=4)
        self._sidebar_folder_rows_by_key["__ALL__"] = {
            "row": all_row,
            "main_btn": all_main_btn,
            "rem_btn": None,
            "ren_btn": None,
        }

        if not roots:
            ctk.CTkLabel(
                self.folders_scroll,
                text="No folders added yet.\nClick + above.",
                font=(FONT_UI, 11),
                text_color=THEME["text_muted"],
                justify="left",
            ).pack(anchor="w", padx=6, pady=6)
            return

        for r in roots:
            raw_p = r["path"]
            fp = os.path.normpath(raw_p)
            lbl = (r["label"] or "").strip() or Path(fp).name or raw_p
            sel_clean = (self.selected_root_filter or "").strip()
            is_sel = bool(sel_clean and sel_clean != "ALL" and os.path.normpath(sel_clean).lower() == fp.lower())

            row = ctk.CTkFrame(
                self.folders_scroll,
                fg_color=THEME["selected_bg"] if is_sel else THEME["bg_card"],
                corner_radius=5,
                height=28,
            )
            row.pack(fill="x", padx=(0, 2), pady=1)
            row.pack_propagate(False)

            rem_btn = ctk.CTkButton(
                row,
                text="✕",
                width=22,
                height=22,
                font=(FONT_MONO, 10, "bold"),
                fg_color="transparent",
                hover_color=THEME["accent_red"],
                text_color=THEME["accent_amber"] if is_sel else THEME["text_secondary"],
                command=lambda p=raw_p: self.remove_music_folder(p),
            )

            ren_btn = ctk.CTkButton(
                row,
                text="✎",
                width=22,
                height=22,
                font=(FONT_MONO, 11, "bold"),
                fg_color="transparent",
                hover_color=THEME["bg_card_hover"],
                text_color=THEME["accent_cyan"] if is_sel else THEME["text_secondary"],
                command=lambda p=raw_p, cur_lbl=lbl: self.rename_music_folder_display(p, cur_lbl),
            )

            main_folder_btn = ctk.CTkButton(
                row,
                text=f"▸ {lbl}",
                anchor="w",
                font=(FONT_MONO, 11, "bold"),
                fg_color="transparent",
                hover_color=THEME["bg_card_hover"],
                text_color=THEME["accent_amber"] if is_sel else THEME["text_primary"],
                command=lambda p=fp: self.select_root_filter(p),
            )
            main_folder_btn.pack(side="left", padx=(6, 4), fill="both", expand=True)

            if not hasattr(self, "_folder_row_hover_entries"):
                self._folder_row_hover_entries = []
                self._folder_hover_poll_id = None

            self._folder_row_hover_entries.append((row, main_folder_btn, rem_btn, ren_btn))
            self._sidebar_folder_rows_by_key[fp.lower()] = {
                "row": row,
                "main_btn": main_folder_btn,
                "rem_btn": rem_btn,
                "ren_btn": ren_btn,
            }

            def _ensure_folder_hover_poller():
                if getattr(self, "_folder_hover_poll_id", None) is not None:
                    return

                def _poll_folder_hovers():
                    self._folder_hover_poll_id = None
                    try:
                        px = self.winfo_pointerx()
                        py = self.winfo_pointery()
                    except Exception:
                        px = py = None

                    any_hovered = False
                    for r_w, m_btn, r_b, e_b in list(getattr(self, "_folder_row_hover_entries", [])):
                        try:
                            if not r_w.winfo_exists():
                                continue
                            is_over = False
                            if px is not None and py is not None:
                                for w_chk in (r_w, m_btn, r_b, e_b):
                                    if w_chk.winfo_exists() and w_chk.winfo_ismapped():
                                        wx = w_chk.winfo_rootx()
                                        wy = w_chk.winfo_rooty()
                                        ww = w_chk.winfo_width()
                                        wh = w_chk.winfo_height()
                                        if wx <= px <= wx + ww and wy <= py <= wy + wh:
                                            is_over = True
                                            break
                            if is_over:
                                any_hovered = True
                                if not r_b.winfo_ismapped():
                                    r_b.pack(side="right", padx=(1, 4))
                                if not e_b.winfo_ismapped():
                                    e_b.pack(side="right", padx=(1, 1))
                            else:
                                if r_b.winfo_ismapped():
                                    r_b.pack_forget()
                                if e_b.winfo_ismapped():
                                    e_b.pack_forget()
                        except Exception:
                            pass

                    if any_hovered:
                        self._folder_hover_poll_id = self.after(35, _poll_folder_hovers)

                self._folder_hover_poll_id = self.after(20, _poll_folder_hovers)

            for w_bind in (row, main_folder_btn, rem_btn, ren_btn):
                w_bind.bind("<Enter>", lambda _e, fn=_ensure_folder_hover_poller: fn(), add="+")
                w_bind.bind("<Leave>", lambda _e, fn=_ensure_folder_hover_poller: fn(), add="+")

    def rename_music_folder_display(self, folder_path: str, current_label: str):
        norm_p = os.path.normpath(folder_path)
        dialog = ctk.CTkInputDialog(
            text=f"Rename display label in app (disk folder untouched):\n{norm_p}",
            title="Rename Music Folder",
        )
        raw_input = dialog.get_input()
        if raw_input is None:
            return
        new_label = raw_input.strip()
        if not new_label:
            new_label = Path(norm_p).name or norm_p

        with self.db.connect() as conn:
            conn.execute(
                """
                UPDATE root_folders
                SET label = ?
                WHERE path IN (?, ?)
                   OR LOWER(TRIM(REPLACE(path, '/', '\\'), '\\')) = LOWER(TRIM(?, '\\'))
                """,
                (new_label, folder_path, norm_p, norm_p),
            )
        try:
            self._read_conn.commit()
        except Exception:
            pass
        self._rearrange_music_folders_alphabetically()
        self.refresh_sidebar_folders()
        self._set_progress(
            1.0,
            f"FOLDER // Renamed display label to '{new_label}' in app (disk folder untouched).",
            accent=THEME["accent_cyan"],
        )

    # --- Two-Phase Real-Time Tag Scanner ---
    def start_tag_only_scan(self, target_roots: list | None = None):
        if self._scan_running:
            messagebox.showinfo("Scan Running", "A folder scan is already in progress.")
            return
        self._scan_running = True
        self._cancel_scan = False
        self._rebuild_hamburger_menu()
        self._set_progress(
            0.0,
            "DISCOVERY // Counting audio files in folder(s)...",
            accent=THEME["accent_amber"],
        )
        threading.Thread(
            target=self._tag_scan_worker,
            args=(target_roots,),
            daemon=True,
        ).start()

    def _tag_scan_worker(self, target_roots: list | None):
        with self.db.connect() as conn:
            all_roots = [r["path"] for r in conn.execute("SELECT path FROM root_folders").fetchall()]
            roots_to_scan = target_roots if target_roots is not None else all_roots

            existing_sigs = {}
            for row in conn.execute("SELECT path, file_size, mtime FROM tracks"):
                existing_sigs[row["path"]] = (row["file_size"], row["mtime"])

        album_groups = []
        total_files = 0
        last_ui_tick = 0.0

        for root_str in roots_to_scan:
            if self._cancel_scan:
                break
            root_path = Path(root_str)
            if not root_path.is_dir():
                continue

            for dirpath, _dirnames, filenames in os.walk(root_path):
                if self._cancel_scan:
                    break
                audio_files = [
                    Path(dirpath) / fn
                    for fn in filenames
                    if Path(fn).suffix.lower() in SUPPORTED_EXTS
                ]
                if not audio_files:
                    continue
                audio_files.sort()
                album_groups.append((root_str, Path(dirpath), audio_files))
                total_files += len(audio_files)

                now = time.monotonic()
                if now - last_ui_tick >= 0.08:
                    last_ui_tick = now
                    folder_short = Path(dirpath).name
                    self.after(
                        0,
                        lambda tot=total_files, fld=folder_short: self.status_lbl.configure(
                            text=f"DISCOVERY // Found {tot:,} audio files so far ({fld})..."
                        ),
                    )

        if total_files == 0:
            self.after(0, lambda: self._on_tag_scan_finished(0, 0))
            return

        processed_files = 0
        new_or_updated = 0
        seen_paths = set()
        albums_to_upsert = []
        tracks_to_upsert = []
        last_ui_tick = 0.0

        for root_str, album_dir, audio_files in album_groups:
            if self._cancel_scan:
                break

            album_dir_str = str(album_dir)
            album_title_sample = album_dir.name
            album_artist_sample = "Unknown Artist"
            album_year_sample = ""
            album_changed = False

            for fp in audio_files:
                if self._cancel_scan:
                    break
                fp_str = str(fp)
                seen_paths.add(fp_str)
                processed_files += 1

                try:
                    st = fp.stat()
                    fsize = int(st.st_size)
                    fmtime = int(st.st_mtime)
                except Exception:
                    continue

                is_cached = existing_sigs.get(fp_str) == (fsize, fmtime)
                if not is_cached:
                    album_changed = True
                    new_or_updated += 1
                    tags = read_tags_readonly(fp)
                    album_title_sample = tags["album"]
                    album_artist_sample = tags.get("album_artist") or tags["artist"]
                    if tags.get("year") and not album_year_sample:
                        album_year_sample = tags["year"]

                    tracks_to_upsert.append(
                        (
                            fp_str,
                            root_str,
                            album_dir_str,
                            fsize,
                            fmtime,
                            fp.suffix.lower().lstrip(".").upper(),
                            tags["artist"],
                            tags["album"],
                            tags["title"],
                            tags["track_no"],
                            tags["duration"],
                        )
                    )

                now = time.monotonic()
                if now - last_ui_tick >= 0.05 or processed_files == total_files:
                    last_ui_tick = now
                    frac = processed_files / total_files
                    rel_display = f"{album_dir.name} / {fp.name}"
                    action_tag = "CACHED" if is_cached else "READING"
                    self.after(
                        0,
                        lambda f=frac, c=processed_files, tot=total_files, lbl=rel_display, act=action_tag: self._set_progress(
                            f,
                            f"{act} [{c:,}/{tot:,}] // {lbl}",
                            accent=THEME["accent_amber"],
                        ),
                    )

            thumb_hash = hashlib.sha1(album_dir_str.encode("utf-8", errors="ignore")).hexdigest()[:16]
            thumb_file = Path(THUMBS_DIR) / f"{thumb_hash}.jpg"
            has_thumb = extract_cover_to_disk_cache(album_dir, audio_files, thumb_file)
            thumb_str = str(thumb_file) if has_thumb else None

            if album_changed or not thumb_file.exists():
                if not album_changed:
                    with self.db.connect() as conn:
                        sample = conn.execute(
                            "SELECT artist, album, path FROM tracks WHERE album_dir = ? LIMIT 1",
                            (album_dir_str,),
                        ).fetchone()
                        if sample:
                            album_artist_sample = sample["artist"]
                            album_title_sample = sample["album"]
                            if sample["path"] and not album_year_sample:
                                s_tags = read_tags_readonly(Path(sample["path"]))
                                album_year_sample = s_tags.get("year", "")

                clean_scan_title, clean_scan_year = _clean_album_title_and_year(
                    album_title_sample, album_year_sample
                )
                albums_to_upsert.append(
                    (
                        album_dir_str,
                        root_str,
                        album_dir.name,
                        clean_scan_title or album_title_sample,
                        album_artist_sample,
                        clean_scan_year,
                        len(audio_files),
                        thumb_str,
                    )
                )

            if len(tracks_to_upsert) >= 250:
                self._flush_scan_batches(tracks_to_upsert, albums_to_upsert)
                tracks_to_upsert.clear()
                albums_to_upsert.clear()

        if tracks_to_upsert or albums_to_upsert:
            self._flush_scan_batches(tracks_to_upsert, albums_to_upsert)

        if target_roots is None and roots_to_scan and not self._cancel_scan:
            with self.db.connect() as conn:
                db_paths = [r["path"] for r in conn.execute("SELECT path FROM tracks").fetchall()]
                missing = [(p,) for p in db_paths if p not in seen_paths]
                if missing:
                    conn.executemany("DELETE FROM tracks WHERE path = ?", missing)
                conn.execute(
                    "DELETE FROM albums WHERE album_dir NOT IN (SELECT DISTINCT album_dir FROM tracks)"
                )

        self.after(0, lambda: self._on_tag_scan_finished(total_files, new_or_updated))

    def _flush_scan_batches(self, tracks_batch: list, albums_batch: list):
        with self.db.connect() as conn:
            if tracks_batch:
                conn.executemany(
                    """
                    INSERT INTO tracks (
                        path, root_folder, album_dir, file_size, mtime, format,
                        artist, album, title, track_no, duration
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(path) DO UPDATE SET
                        root_folder=excluded.root_folder,
                        album_dir=excluded.album_dir,
                        file_size=excluded.file_size,
                        mtime=excluded.mtime,
                        format=excluded.format,
                        artist=excluded.artist,
                        album=excluded.album,
                        title=excluded.title,
                        track_no=excluded.track_no,
                        duration=excluded.duration
                    """,
                    tracks_batch,
                )
            if albums_batch:
                conn.executemany(
                    """
                    INSERT INTO albums (
                        album_dir, root_folder, folder_name, title, artist, year, track_count, thumb_path
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(album_dir) DO UPDATE SET
                        root_folder=excluded.root_folder,
                        folder_name=excluded.folder_name,
                        title=excluded.title,
                        artist=excluded.artist,
                        year=CASE WHEN excluded.year != '' THEN excluded.year ELSE albums.year END,
                        track_count=excluded.track_count,
                        thumb_path=COALESCE(excluded.thumb_path, albums.thumb_path)
                    """,
                    albums_batch,
                )

    def _on_tag_scan_finished(self, scanned_total: int, new_or_updated: int):
        was_canceled = self._cancel_scan
        self._scan_running = False
        self._cancel_scan = False
        self._rebuild_hamburger_menu()
        alb_cnt = self._read_conn.execute("SELECT COUNT(*) FROM albums").fetchone()[0]
        trk_cnt = self._read_conn.execute("SELECT COUNT(*) FROM tracks").fetchone()[0]
        if was_canceled:
            self._set_progress(
                0.0,
                f"STOPPED // ID3 scan stopped ({new_or_updated:,} new/updated saved · {alb_cnt:,} albums · {trk_cnt:,} tracks indexed).",
                accent=THEME["accent_amber"],
            )
        else:
            self._set_progress(
                1.0,
                f"READY // {alb_cnt:,} albums · {trk_cnt:,} tracks indexed ({new_or_updated:,} new/updated out of {scanned_total:,} checked).",
                accent=THEME["accent_green"],
            )
        self.refresh_sidebar_folders()
        self.reload_current_view(reset_offset=True)

    # --- Instant Event-Driven Folder Change Watcher ---
        self._sync_progress_bar_visibility()
    def _stop_os_folder_watchers(self):
        if getattr(self, "_fs_debounce_after_id", None) is not None:
            try:
                self.after_cancel(self._fs_debounce_after_id)
            except Exception:
                pass
            self._fs_debounce_after_id = None

        handles = list(getattr(self, "_fs_watcher_handles", []) or [])
        self._fs_watcher_handles = []
        if os.name == "nt" and handles:
            try:
                kernel32 = ctypes.windll.kernel32
                for h in handles:
                    try:
                        if h and h != -1 and h != ctypes.c_void_p(-1).value:
                            kernel32.CancelIoEx(ctypes.c_void_p(h), None)
                    except Exception:
                        pass
                    try:
                        if h and h != -1 and h != ctypes.c_void_p(-1).value:
                            kernel32.CloseHandle(ctypes.c_void_p(h))
                    except Exception:
                        pass
            except Exception:
                pass

    def _start_os_folder_watchers(self):
        self._stop_os_folder_watchers()
        if os.name != "nt" or not getattr(self, "_auto_watch_enabled", True):
            return

        try:
            raw_roots = [r["path"] for r in self._read_conn.execute("SELECT path FROM root_folders").fetchall()]
        except Exception:
            return

        roots = self._prioritize_roots_for_watch(raw_roots)
        for root_str in roots:
            if not os.path.isdir(root_str):
                continue
            threading.Thread(
                target=self._win32_watch_root_loop,
                args=(root_str,),
                daemon=True,
            ).start()

    def _restart_os_folder_watchers(self):
        if getattr(self, "_auto_watch_enabled", True):
            self._start_os_folder_watchers()

    def _win32_watch_root_loop(self, root_str: str):
        try:
            kernel32 = ctypes.windll.kernel32
            FILE_LIST_DIRECTORY = 0x0001
            FILE_SHARE_READ = 0x00000001
            FILE_SHARE_WRITE = 0x00000002
            FILE_SHARE_DELETE = 0x00000004
            OPEN_EXISTING = 3
            FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
            INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

            # FILE_NOTIFY_CHANGE_FILE_NAME | FILE_NOTIFY_CHANGE_DIR_NAME | FILE_NOTIFY_CHANGE_LAST_WRITE | FILE_NOTIFY_CHANGE_SIZE
            notify_filter = 0x00000001 | 0x00000002 | 0x00000010 | 0x00000008

            handle_val = kernel32.CreateFileW(
                str(root_str),
                FILE_LIST_DIRECTORY,
                FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                None,
                OPEN_EXISTING,
                FILE_FLAG_BACKUP_SEMANTICS,
                None,
            )
            if not handle_val or handle_val == INVALID_HANDLE_VALUE:
                return

            with self._fs_event_lock:
                self._fs_watcher_handles.append(handle_val)

            buf_size = 65536
            buf = ctypes.create_string_buffer(buf_size)
            bytes_returned = ctypes.c_ulong(0)

            while getattr(self, "_auto_watch_enabled", True):
                bytes_returned.value = 0
                ok = kernel32.ReadDirectoryChangesW(
                    ctypes.c_void_p(handle_val),
                    buf,
                    buf_size,
                    True,  # watch_subtree
                    notify_filter,
                    ctypes.byref(bytes_returned),
                    None,
                    None,
                )
                if not ok or bytes_returned.value == 0:
                    break

                raw_bytes = buf.raw[: bytes_returned.value]
                offset = 0
                changed_dirs = set()
                while offset + 12 <= len(raw_bytes):
                    next_entry_offset, _action, name_len = int.from_bytes(raw_bytes[offset : offset + 4], "little"), int.from_bytes(raw_bytes[offset + 4 : offset + 8], "little"), int.from_bytes(raw_bytes[offset + 8 : offset + 12], "little")
                    name_bytes = raw_bytes[offset + 12 : offset + 12 + name_len]
                    try:
                        rel_name = name_bytes.decode("utf-16-le", errors="ignore").strip("\/")
                    except Exception:
                        rel_name = ""
                    if rel_name:
                        full_p = os.path.normpath(os.path.join(root_str, rel_name))
                        if os.path.isdir(full_p):
                            changed_dirs.add(full_p.lower())
                        else:
                            changed_dirs.add(os.path.normpath(os.path.dirname(full_p)).lower())
                    else:
                        changed_dirs.add(os.path.normpath(root_str).lower())

                    if next_entry_offset == 0:
                        break
                    offset += next_entry_offset

                if changed_dirs:
                    self.after(0, lambda dirs=changed_dirs: self._queue_debounced_fs_dirs(dirs))
        except Exception:
            pass
        finally:
            try:
                if "handle_val" in locals() and handle_val and handle_val != -1:
                    ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(handle_val))
            except Exception:
                pass

    def _queue_debounced_fs_dirs(self, dirs: set):
        if not getattr(self, "_auto_watch_enabled", True):
            return
        with self._fs_event_lock:
            self._fs_dirty_dirs.update(dirs)
        if getattr(self, "_fs_debounce_after_id", None) is not None:
            try:
                self.after_cancel(self._fs_debounce_after_id)
            except Exception:
                pass
        # 550ms debounce lets multi-file album pastes in Explorer settle before indexing once
        self._fs_debounce_after_id = self.after(550, self._flush_debounced_fs_dirs)

    def _flush_debounced_fs_dirs(self):
        self._fs_debounce_after_id = None
        if not getattr(self, "_auto_watch_enabled", True):
            return
        with self._fs_event_lock:
            dirty = set(self._fs_dirty_dirs)
            self._fs_dirty_dirs.clear()
        if not dirty:
            return
        if self._scan_running or self._auto_watch_running or getattr(self, "_art_fetch_running", False):
            with self._fs_event_lock:
                self._fs_dirty_dirs.update(dirty)
            self._fs_debounce_after_id = self.after(600, self._flush_debounced_fs_dirs)
            return

        self._auto_watch_running = True
        threading.Thread(
            target=self._auto_folder_watch_worker,
            kwargs={"dirty_dirs": dirty},
            daemon=True,
        ).start()

    def _prioritize_roots_for_watch(self, roots: list) -> list:
        norm_roots = []
        seen_r = set()
        for r in roots:
            nr = os.path.normpath(r)
            key = nr.lower()
            if key not in seen_r:
                seen_r.add(key)
                norm_roots.append(nr)

        sel_rf = (getattr(self, "selected_root_filter", "") or "").strip()
        if not sel_rf or sel_rf == "ALL":
            return norm_roots

        sel_norm = os.path.normpath(sel_rf).lower()
        prioritized = [nr for nr in norm_roots if nr.lower() == sel_norm]
        others = [nr for nr in norm_roots if nr.lower() != sel_norm]
        return prioritized + others

    def _find_root_for_dir(self, dir_path: str, roots: list) -> str | None:
        norm_d = os.path.normpath(dir_path).lower()
        best_root = None
        best_len = -1
        for r in roots:
            nr = os.path.normpath(r)
            nl = nr.lower()
            prefix = nl.rstrip(os.sep) + os.sep
            if norm_d == nl or norm_d.startswith(prefix):
                if len(nl) > best_len:
                    best_len = len(nl)
                    best_root = nr
        return best_root

    def _auto_folder_watch_worker(self, dirty_dirs: set | None = None):
        changed_files = 0
        removed_files = 0
        temp_exts = {".tmp", ".part", ".crdownload", ".download", ".partial"}
        dir_mtimes = getattr(self, "_auto_watch_dir_mtimes", None)
        if not isinstance(dir_mtimes, dict):
            dir_mtimes = {}
            self._auto_watch_dir_mtimes = dir_mtimes

        try:
            with self.db.connect() as conn:
                raw_roots = [r["path"] for r in conn.execute("SELECT path FROM root_folders").fetchall()]
                if not raw_roots:
                    return

                existing_sigs = {
                    row["path"]: (row["file_size"], row["mtime"])
                    for row in conn.execute("SELECT path, file_size, mtime FROM tracks")
                }

            roots = self._prioritize_roots_for_watch(raw_roots)
            seen_paths = set()
            seen_dirs = set()
            album_groups = []
            now_wall = time.time()

            targeted_mode = bool(dirty_dirs)
            candidate_dirs = []
            if targeted_mode:
                expanded_dirty = set()
                for dd in dirty_dirs:
                    nd = os.path.normpath(dd)
                    expanded_dirty.add(nd.lower())
                    if os.path.isdir(nd):
                        for sub_root, sub_dirs, _sub_files in os.walk(nd):
                            expanded_dirty.add(os.path.normpath(sub_root).lower())
                            for sd in sub_dirs:
                                expanded_dirty.add(os.path.normpath(os.path.join(sub_root, sd)).lower())
                for d_low in sorted(expanded_dirty):
                    if os.path.isdir(d_low):
                        r_match = self._find_root_for_dir(d_low, roots)
                        if r_match:
                            try:
                                fnames = os.listdir(d_low)
                            except Exception:
                                fnames = []
                            candidate_dirs.append((r_match, d_low, fnames))
            else:
                for root_str in roots:
                    if not getattr(self, "_auto_watch_enabled", True) or self._cancel_scan:
                        return
                    root_path = Path(root_str)
                    if not root_path.is_dir():
                        continue

                    for dirpath, _dirnames, filenames in os.walk(root_path):
                        if not getattr(self, "_auto_watch_enabled", True) or self._cancel_scan:
                            return
                        candidate_dirs.append((root_str, dirpath, filenames))

            for root_str, dirpath, filenames in candidate_dirs:
                if not getattr(self, "_auto_watch_enabled", True) or self._cancel_scan:
                    return
                norm_dp = os.path.normpath(dirpath)
                seen_dirs.add(norm_dp.lower())
                try:
                    cur_dir_mtime = int(os.stat(norm_dp).st_mtime)
                except Exception:
                    cur_dir_mtime = 0

                prev_dir_mtime = dir_mtimes.get(norm_dp.lower())
                dir_mtimes[norm_dp.lower()] = cur_dir_mtime
                dir_was_touched = targeted_mode or (prev_dir_mtime is None) or (prev_dir_mtime != cur_dir_mtime)

                audio_files = []
                for fn in filenames:
                    p_fn = Path(fn)
                    if p_fn.suffix.lower() in temp_exts:
                        continue
                    if p_fn.suffix.lower() in SUPPORTED_EXTS:
                        fp_full = Path(dirpath) / fn
                        fp_str = str(fp_full)
                        seen_paths.add(fp_str)
                        try:
                            st = fp_full.stat()
                            fsize = int(st.st_size)
                            fmtime = int(st.st_mtime)
                        except Exception:
                            continue
                        if fsize <= 0:
                            continue

                        cur_sig = (fsize, fmtime)
                        if existing_sigs.get(fp_str) == cur_sig:
                            self._auto_watch_pending_sigs.pop(fp_str, None)
                            continue

                        # Index immediately if file signature was already seen once or if its mtime has settled (> 1.5s old)
                        prev_pending = self._auto_watch_pending_sigs.get(fp_str)
                        file_settled = (now_wall - float(st.st_mtime)) >= 1.5
                        if prev_pending != cur_sig and not file_settled and not dir_was_touched:
                            self._auto_watch_pending_sigs[fp_str] = cur_sig
                            continue

                        self._auto_watch_pending_sigs.pop(fp_str, None)
                        audio_files.append((fp_full, fsize, fmtime))

                if audio_files:
                    audio_files.sort(key=lambda item: str(item[0]).lower())
                    album_groups.append((root_str, Path(dirpath), audio_files))

            if not targeted_mode:
                for stale_d in [k for k in list(dir_mtimes.keys()) if k not in seen_dirs]:
                    dir_mtimes.pop(stale_d, None)

            tracks_to_upsert = []
            albums_to_upsert = []

            for root_str, album_dir, audio_items in album_groups:
                if not getattr(self, "_auto_watch_enabled", True) or self._cancel_scan:
                    return
                album_dir_str = str(album_dir)
                album_title_sample = album_dir.name
                album_artist_sample = "Unknown Artist"
                album_year_sample = ""

                for fp, fsize, fmtime in audio_items:
                    if self._cancel_scan:
                        return
                    fp_str = str(fp)
                    tags = read_tags_readonly(fp)
                    album_title_sample = tags["album"]
                    album_artist_sample = tags.get("album_artist") or tags["artist"]
                    if tags.get("year") and not album_year_sample:
                        album_year_sample = tags["year"]

                    tracks_to_upsert.append(
                        (
                            fp_str,
                            root_str,
                            album_dir_str,
                            fsize,
                            fmtime,
                            fp.suffix.lower().lstrip(".").upper(),
                            tags["artist"],
                            tags["album"],
                            tags["title"],
                            tags["track_no"],
                            tags["duration"],
                        )
                    )
                    changed_files += 1

                all_dir_audio = sorted(
                    [
                        Path(album_dir_str) / fn
                        for fn in os.listdir(album_dir_str)
                        if Path(fn).suffix.lower() in SUPPORTED_EXTS
                    ]
                ) if os.path.isdir(album_dir_str) else [it[0] for it in audio_items]

                thumb_hash = hashlib.sha1(album_dir_str.encode("utf-8", errors="ignore")).hexdigest()[:16]
                thumb_file = Path(THUMBS_DIR) / f"{thumb_hash}.jpg"
                has_thumb = extract_cover_to_disk_cache(album_dir, all_dir_audio, thumb_file)
                thumb_str = str(thumb_file) if has_thumb else None

                clean_scan_title, clean_scan_year = _clean_album_title_and_year(
                    album_title_sample, album_year_sample
                )
                albums_to_upsert.append(
                    (
                        album_dir_str,
                        root_str,
                        album_dir.name,
                        clean_scan_title or album_title_sample,
                        album_artist_sample,
                        clean_scan_year,
                        len(all_dir_audio),
                        thumb_str,
                    )
                )

            if targeted_mode:
                dirty_prefixes = tuple(os.path.normpath(d).rstrip(os.sep).lower() + os.sep for d in dirty_dirs)
                missing_paths = [
                    p for p in existing_sigs.keys()
                    if p not in seen_paths and (
                        os.path.normpath(os.path.dirname(p)).lower() in dirty_dirs
                        or os.path.normpath(p).lower().startswith(dirty_prefixes)
                    )
                ]
            else:
                missing_paths = [p for p in existing_sigs.keys() if p not in seen_paths]
            removed_files = len(missing_paths)

            if tracks_to_upsert or albums_to_upsert:
                self._flush_scan_batches(tracks_to_upsert, albums_to_upsert)

            if missing_paths:
                with self.db.connect() as conn:
                    conn.executemany("DELETE FROM tracks WHERE path = ?", [(p,) for p in missing_paths])
                    conn.execute(
                        "DELETE FROM albums WHERE album_dir NOT IN (SELECT DISTINCT album_dir FROM tracks)"
                    )

            if changed_files > 0 or removed_files > 0:
                self.after(
                    0,
                    lambda add_n=changed_files, rem_n=removed_files: self._on_auto_watch_changes(add_n, rem_n),
                )
        except Exception:
            pass
        finally:
            self._auto_watch_running = False

    def _on_auto_watch_changes(self, added_or_updated: int, removed: int):
        try:
            self._read_conn.commit()
        except Exception:
            pass
        parts = []
        if added_or_updated > 0:
            parts.append(f"+{added_or_updated:,} new/updated")
        if removed > 0:
            parts.append(f"-{removed:,} removed")
        summary = ", ".join(parts) if parts else "updated"
        if not self._scan_running and not self._analysis_running:
            self._set_progress(
                1.0,
                f"AUTO-WATCH // Detected folder changes ({summary}) and updated library.",
                accent=THEME["accent_green"],
            )
        self.refresh_sidebar_folders()
        self.reload_current_view(reset_offset=False)
        if self.view_mode == "ALBUMS" and hasattr(self, "plex_canvas") and self.plex_canvas.winfo_exists():
            self._render_plex_visible_thumbnails()
        self.after(300, self.start_missing_years_lookup)

    # --- On-Demand Multi-Core DSP Analysis ---
    def analyze_active_album(self):
        if not self.active_album_dir:
            return
        rows = self._read_conn.execute(
            "SELECT id, path, title, duration FROM tracks WHERE album_dir = ? ORDER BY track_no, title",
            (self.active_album_dir,),
        ).fetchall()
        tasks = [(r["id"], r["path"], r["duration"]) for r in rows]
        self._run_multicore_analysis(tasks, label="selected album")

    def analyze_selected_tracks(self):
        if not self.selected_track_ids:
            messagebox.showinfo(
                "Select Tracks First",
                "Check one or more tracks (or right-click a song) to run Key & BPM analysis on demand.",
            )
            return
        ids = list(self.selected_track_ids)
        rows = []
        chunk_size = 900
        for i in range(0, len(ids), chunk_size):
            batch = ids[i : i + chunk_size]
            placeholders = ",".join("?" for _ in batch)
            rows.extend(
                self._read_conn.execute(
                    f"SELECT id, path, title, duration, bpm, camelot FROM tracks WHERE id IN ({placeholders})",
                    batch,
                ).fetchall()
            )
        all_tasks = [(r["id"], r["path"], r["duration"]) for r in rows]
        unanalyzed_tasks = [
            (r["id"], r["path"], r["duration"])
            for r in rows
            if (r["bpm"] is None or float(r["bpm"]) <= 0.0)
            or (not r["camelot"] or str(r["camelot"]).strip().upper() in ("", "—", "ERR"))
        ]

        if not all_tasks:
            return

        if len(unanalyzed_tasks) == 0:
            if messagebox.askyesno(
                "All Selected Tracks Analyzed",
                f"All {len(all_tasks):,} selected track(s) already have Key & BPM data.\n\nRe-analyze all {len(all_tasks):,} selected track(s) anyway?",
            ):
                self._run_multicore_analysis(all_tasks, label=f"all {len(all_tasks):,} selected track(s)")
            return

        if len(unanalyzed_tasks) == len(all_tasks):
            self._run_multicore_analysis(all_tasks, label=f"{len(all_tasks):,} un-analyzed track(s)")
            return

        popup = ctk.CTkToplevel(self)
        popup.title("Choose Tracks to Analyze")
        popup.geometry("430x235")
        popup.configure(fg_color=THEME["bg_panel"])
        popup.transient(self)
        popup.grab_set()

        ctk.CTkLabel(
            popup,
            text="ANALYZE KEY & BPM",
            font=(FONT_DISPLAY, 18),
            text_color=THEME["accent_amber"],
            anchor="w",
        ).pack(fill="x", padx=18, pady=(14, 4))

        ctk.CTkLabel(
            popup,
            text=(
                f"Selected: {len(all_tasks):,} track(s)  ·  "
                f"Un-analyzed: {len(unanalyzed_tasks):,}  ·  "
                f"Already analyzed: {len(all_tasks) - len(unanalyzed_tasks):,}"
            ),
            font=(FONT_MONO, 10),
            text_color=THEME["text_secondary"],
            anchor="w",
        ).pack(fill="x", padx=18, pady=(0, 14))

        def start_unanalyzed():
            popup.destroy()
            self._run_multicore_analysis(
                unanalyzed_tasks,
                label=f"{len(unanalyzed_tasks):,} un-analyzed track(s)",
            )

        def start_all():
            popup.destroy()
            self._run_multicore_analysis(
                all_tasks,
                label=f"all {len(all_tasks):,} selected track(s)",
            )

        ctk.CTkButton(
            popup,
            text=f"⚡ ONLY UN-ANALYZED TRACKS ({len(unanalyzed_tasks):,})",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["accent_amber"],
            hover_color=THEME["accent_amber_hover"],
            text_color="#090A14",
            height=38,
            command=start_unanalyzed,
        ).pack(fill="x", padx=18, pady=(0, 8))

        ctk.CTkButton(
            popup,
            text=f"↻ ANALYZE ALL SELECTED ({len(all_tasks):,})",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            border_width=0,
            border_color=THEME["accent_cyan"],
            text_color=THEME["accent_cyan"],
            height=36,
            command=start_all,
        ).pack(fill="x", padx=18, pady=(0, 8))

        ctk.CTkButton(
            popup,
            text="CANCEL",
            font=(FONT_MONO, 10, "bold"),
            fg_color="transparent",
            hover_color=THEME["bg_card"],
            text_color=THEME["text_muted"],
            height=28,
            command=popup.destroy,
        ).pack(fill="x", padx=18)

    def cancel_track_analysis(self):
        if not self._analysis_running:
            return
        self._cancel_analysis = True
        self._rebuild_hamburger_menu()
        self.status_lbl.configure(text="DSP // Canceling analysis...")

    def _run_multicore_analysis(self, tasks: list, label: str):
        if self._analysis_running:
            self.cancel_track_analysis()
            return
        if not tasks:
            return

        self._analysis_running = True
        self._cancel_analysis = False
        self._rebuild_hamburger_menu()
        workers = max(1, min((os.cpu_count() or 4) - 1, 8))
        self._set_progress(
            0.0,
            f"DSP // Starting on-demand Key & BPM analysis for {label} across {workers} CPU cores...",
            accent=THEME["accent_cyan"],
        )
        threading.Thread(
            target=self._multicore_analysis_coordinator,
            args=(tasks, workers),
            daemon=True,
        ).start()

    def _multicore_analysis_coordinator(self, tasks: list, workers: int):
        total = len(tasks)
        completed = 0
        pending_db_updates = []
        id_to_name = {t[0]: Path(t[1]).name for t in tasks}
        max_in_flight = max(workers * 4, 8)
        task_iter = iter(tasks)
        in_flight = set()

        pool = None
        try:
            pool = ProcessPoolExecutor(max_workers=workers)
            # Trigger pool spawn so worker PIDs are registered before waiting
            _ = list(getattr(pool, "_processes", {}).keys())
            with self._analysis_pool_lock:
                self._active_analysis_pool = pool
                for pr in getattr(pool, "_processes", {}).values():
                    if getattr(pr, "pid", None):
                        self._active_analysis_pids.add(int(pr.pid))

            def _submit_next():
                if self._cancel_analysis:
                    return False
                try:
                    nxt_task = next(task_iter)
                except StopIteration:
                    return False
                fut = pool.submit(_dsp_worker_analyze_single, nxt_task)
                in_flight.add(fut)
                return True

            for _ in range(max_in_flight):
                if not _submit_next():
                    break

            while in_flight and not self._cancel_analysis:
                done_batch = []
                for fut in as_completed(list(in_flight)):
                    done_batch.append(fut)
                    if len(done_batch) >= 8:
                        break

                for fut in done_batch:
                    in_flight.discard(fut)
                    if self._cancel_analysis:
                        break
                    tid, bpm, key_lbl, camelot, rank = fut.result()
                    pending_db_updates.append((bpm, key_lbl, camelot, rank, tid))
                    completed += 1
                    fname = id_to_name.get(tid, "")
                    frac = completed / total

                    _submit_next()

                    if len(pending_db_updates) >= 32 or completed == total:
                        batch_tids = [row[4] for row in pending_db_updates]
                        with self.db.connect() as conn:
                            conn.executemany(
                                """
                                UPDATE tracks
                                SET bpm = ?, musical_key = ?, camelot = ?, camelot_rank = ?
                                WHERE id = ?
                                """,
                                pending_db_updates,
                            )
                        pending_db_updates.clear()
                        self.after(
                            0,
                            lambda f=frac, c=completed, tot=total, fn=fname, bt=batch_tids: (
                                self._set_progress(
                                    f,
                                    f"DSP [{c:,}/{tot:,}] // Analyzing Key & BPM: {fn}",
                                    accent=THEME["accent_cyan"],
                                ),
                                self._persist_analyzed_tracks_to_cache(bt),
                                self._refresh_playing_track_from_db(),
                                self.reload_current_view(reset_offset=False),
                            ),
                        )
                    elif completed % 4 == 0 or completed == 1:
                        self.after(
                            0,
                            lambda f=frac, c=completed, tot=total, fn=fname: self._set_progress(
                                f,
                                f"DSP [{c:,}/{tot:,}] // Analyzing Key & BPM: {fn}",
                                accent=THEME["accent_cyan"],
                            ),
                        )

            if pending_db_updates and not self._cancel_analysis:
                batch_tids = [row[4] for row in pending_db_updates]
                with self.db.connect() as conn:
                    conn.executemany(
                        """
                        UPDATE tracks
                        SET bpm = ?, musical_key = ?, camelot = ?, camelot_rank = ?
                        WHERE id = ?
                        """,
                        pending_db_updates,
                    )
                pending_db_updates.clear()
                self.after(0, lambda bt=batch_tids: self._persist_analyzed_tracks_to_cache(bt))
        except Exception as e:
            self.after(0, lambda err=e: self._set_progress(0.0, f"DSP ERROR // {err}", accent=THEME["accent_red"]))
        finally:
            if self._cancel_analysis:
                self._terminate_analysis_workers(graceful_wait_sec=0.2)
            elif pool is not None:
                with self._analysis_pool_lock:
                    if self._active_analysis_pool is pool:
                        self._active_analysis_pool = None
                    self._active_analysis_pids.clear()
                try:
                    pool.shutdown(wait=False, cancel_futures=True)
                except Exception:
                    pass

        try:
            if self.winfo_exists():
                self.after(0, self._on_analysis_finished)
        except Exception:
            pass
    def _refresh_playing_track_from_db(self):
        if not self.current_playing_track:
            return
        row = self._read_conn.execute(
            "SELECT id, path, format, artist, album, title, duration, bpm, musical_key, camelot FROM tracks WHERE id = ?",
            (self.current_playing_track["id"],),
        ).fetchone()
        if row:
            self.current_playing_track = dict(row)
            trk = self.current_playing_track
            self._sync_transport_key_bpm_label(trk)
            self._refresh_next_up_matches(trk)

    def _on_analysis_finished(self):
        was_canceled = self._cancel_analysis
        self._analysis_running = False
        self._cancel_analysis = False
        self._persist_analyzed_tracks_to_cache([], flush_disk=True)
        self._rebuild_hamburger_menu()
        self._update_selected_counter()
        self._sync_progress_bar_visibility()
        self._refresh_playing_track_from_db()
        if was_canceled:
            self._set_progress(
                0.0,
                "CANCELED // Key & BPM analysis stopped (completed tracks were saved).",
                accent=THEME["accent_amber"],
            )
        else:
            self._set_progress(
                1.0,
                "DONE // On-demand Key & BPM analysis complete and saved to local SQLite database.",
                accent=THEME["accent_green"],
            )
        self.reload_current_view(reset_offset=False)

    # --- High-Speed RAM Windowing + Virtual Viewport Rendering ---
    def _push_nav_snapshot(self):
        snap = {
            "view_mode": self.view_mode,
            "active_album_dir": self.active_album_dir,
            "active_artist_name": self.active_artist_name,
            "active_playlist_id": self.active_playlist_id,
            "active_playlist_name": self.active_playlist_name,
            "search": self.search_var.get(),
        }
        if not self._nav_history or self._nav_history[-1] != snap:
            self._nav_history.append(snap)
            if len(self._nav_history) > 30:
                self._nav_history.pop(0)

    def navigate_back(self):
        if not self._nav_history:
            self.switch_to_albums_view()
            return
        prev = self._nav_history.pop()
        self.view_mode = prev["view_mode"]
        self.active_album_dir = prev["active_album_dir"]
        self.active_artist_name = prev["active_artist_name"]
        self.active_playlist_id = prev["active_playlist_id"]
        self.active_playlist_name = prev["active_playlist_name"]
        if self.search_var.get() != prev["search"]:
            self.search_var.set(prev["search"])

        if self.view_mode in ("ALBUM_DETAIL", "ARTIST_DETAIL"):
            self.back_btn.pack(side="left", padx=(0, 8), before=self.search_entry)
        else:
            self.back_btn.pack_forget()

        self._set_nav_button_style(
            self.nav_albums_btn,
            THEME["selected_bg"] if self.view_mode == "ALBUMS" else THEME["bg_card"],
            THEME["accent_amber"] if self.view_mode == "ALBUMS" else THEME["text_primary"],
            THEME["accent_amber"],
        )
        self._set_nav_button_style(
            self.nav_tracks_btn,
            THEME["selected_bg"] if self.view_mode == "ALL_TRACKS" else THEME["bg_card"],
            THEME["accent_amber"] if self.view_mode == "ALL_TRACKS" else THEME["text_primary"],
            THEME["accent_amber"] if self.view_mode == "ALL_TRACKS" else THEME["text_secondary"],
        )
        self.refresh_sidebar_playlists()
        self.reload_current_view(reset_offset=True)

    def switch_to_albums_view(self):
        self._nav_history.clear()
        self.view_mode = "ALBUMS"
        self.active_album_dir = None
        self.active_artist_name = ""
        self.active_playlist_id = None
        self.back_btn.pack_forget()
        self._set_nav_button_style(self.nav_albums_btn, THEME["selected_bg"], THEME["accent_amber"], THEME["accent_amber"])
        self._set_nav_button_style(self.nav_tracks_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        if hasattr(self, "nav_session_btn"): self._set_nav_button_style(self.nav_session_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        if hasattr(self, "nav_favorites_btn"): self._set_nav_button_style(self.nav_favorites_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        self.refresh_sidebar_playlists()
        self.reload_current_view(reset_offset=True)

    def switch_to_all_tracks_view(self):
        self._nav_history.clear()
        self.view_mode = "ALL_TRACKS"
        self.active_album_dir = None
        self.active_artist_name = ""
        self.active_playlist_id = None
        self.back_btn.pack_forget()
        self._set_nav_button_style(self.nav_tracks_btn, THEME["selected_bg"], THEME["accent_amber"], THEME["accent_amber"])
        self._set_nav_button_style(self.nav_albums_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        if hasattr(self, "nav_session_btn"): self._set_nav_button_style(self.nav_session_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        if hasattr(self, "nav_favorites_btn"): self._set_nav_button_style(self.nav_favorites_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        self.refresh_sidebar_playlists()
        self.reload_current_view(reset_offset=True)

    def open_album_detail(self, album_dir: str):
        if self.view_mode != "ALBUM_DETAIL" or self.active_album_dir != album_dir:
            self._push_nav_snapshot()
        self.view_mode = "ALBUM_DETAIL"
        self.active_album_dir = album_dir
        self.active_playlist_id = None
        if self.search_var.get():
            self.search_var.set("")
        self.back_btn.configure(text="← BACK")
        self.back_btn.pack(side="left", padx=(0, 8), before=self.search_entry)
        self.refresh_sidebar_playlists()
        self.reload_current_view(reset_offset=True)

    def open_artist_detail(self, artist_name: str):
        clean_artist = (artist_name or "").strip()
        if not clean_artist:
            return
        if self.view_mode != "ARTIST_DETAIL" or self.active_artist_name.lower() != clean_artist.lower():
            self._push_nav_snapshot()
        self.view_mode = "ARTIST_DETAIL"
        self.active_artist_name = clean_artist
        self.active_album_dir = None
        self.active_playlist_id = None
        if self.search_var.get():
            self.search_var.set("")
        self.back_btn.configure(text="← BACK")
        self.back_btn.pack(side="left", padx=(0, 8), before=self.search_entry)
        self.refresh_sidebar_playlists()
        self.reload_current_view(reset_offset=True)

    def _schedule_filter(self):
        if self._search_after_id is not None:
            self.after_cancel(self._search_after_id)
        self._search_after_id = self.after(180, lambda: self.reload_current_view(reset_offset=True))

    def _page_size(self) -> int:
        if self.view_mode == "ALBUMS":
            width = max(self.viewport.winfo_width(), 740)
            cols = max(2, width // (COVER_SIZE + 28))
            return cols * 3
        return self._visible_row_capacity()

    def page_next(self):
        step = self._page_size()
        if self.virtual_offset + step < self.virtual_total_items:
            self.virtual_offset += step
            self._fast_scroll_update()

    def page_prev(self):
        step = self._page_size()
        if self.virtual_offset > 0:
            self.virtual_offset = max(0, self.virtual_offset - step)
            self._fast_scroll_update()

    def _scale_font_size(self, base_size: int, min_sz: int = 7, max_sz: int = 24) -> int:
        delta = getattr(self, "_font_size_delta", 0)
        return max(min_sz, min(max_sz, int(base_size) + delta))

    def _apply_font_delta_to_widgets(self, widget, delta: int):
        if delta == 0:
            return
        try:
            cur_font = widget.cget("font")
        except Exception:
            cur_font = None
        if isinstance(cur_font, (tuple, list)) and len(cur_font) >= 2:
            fam = cur_font[0]
            sz = cur_font[1]
            rest = tuple(cur_font[2:])
            if isinstance(sz, (int, float)) and abs(sz) >= 8:
                base_sz = getattr(widget, "_base_font_size", None)
                if base_sz is None:
                    base_sz = int(sz)
                    setattr(widget, "_base_font_size", base_sz)
                new_sz = max(8, min(64, base_sz + delta))
                try:
                    widget.configure(font=(fam, new_sz, *rest))
                except Exception:
                    pass
        try:
            children = widget.winfo_children()
        except Exception:
            children = []
        for ch in children:
            self._apply_font_delta_to_widgets(ch, delta)

    def _bump_thumb_decode_generation(self):
        with self._thumb_decode_lock:
            self._thumb_decode_gen += 1
            self._thumb_inflight.clear()
            return self._thumb_decode_gen

    def _schedule_album_cover_resize(self, delta: int):
        cur_target = self._pending_album_size if self._pending_album_size is not None else COVER_SIZE
        clamped = max(96, min(320, int(cur_target + delta)))
        self._pending_album_size = clamped
        if self._album_resize_after_id is not None:
            try:
                self.after_cancel(self._album_resize_after_id)
            except Exception:
                pass
            self._album_resize_after_id = None
        self._album_resize_after_id = self.after(45, self._flush_debounced_album_resize)

    def _flush_debounced_album_resize(self):
        self._album_resize_after_id = None
        target = self._pending_album_size
        self._pending_album_size = None
        if target is not None:
            self._set_album_cover_size(target, fast_pass=True)
            if self._album_settle_after_id is not None:
                try:
                    self.after_cancel(self._album_settle_after_id)
                except Exception:
                    pass
                self._album_settle_after_id = None
            self._album_settle_after_id = self.after(130, self._settle_album_cover_thumbnails)

    def _settle_album_cover_thumbnails(self):
        self._album_settle_after_id = None
        if self.view_mode == "ALBUMS" and hasattr(self, "plex_canvas"):
            self._render_plex_visible_thumbnails()

    def increase_album_size(self):
        if self.view_mode == "ALBUMS":
            self._schedule_album_cover_resize(+28)
        else:
            self._font_size_delta = max(-2, min(3, getattr(self, "_font_size_delta", 0) + 1))
            self._set_track_row_size(min(40, TRACK_ROW_HEIGHT + 3), force_redraw=True)

    def decrease_album_size(self):
        if self.view_mode == "ALBUMS":
            self._schedule_album_cover_resize(-28)
        else:
            self._font_size_delta = max(-2, min(3, getattr(self, "_font_size_delta", 0) - 1))
            self._set_track_row_size(max(26, TRACK_ROW_HEIGHT - 3), force_redraw=True)

    def _set_album_cover_size(self, new_size: int, force_layout: bool = False, fast_pass: bool = False):
        global COVER_SIZE
        clamped = max(96, min(320, int(new_size)))
        if clamped == COVER_SIZE and not force_layout:
            return
        COVER_SIZE = clamped
        self._bump_thumb_decode_generation()
        self._ctk_thumb_lru.clear()
        self._tk_grid_thumb_lru.clear()
        self._tk_grid_placeholder_thumb = None
        if hasattr(self, "_plex_pil_lru"):
            self._plex_pil_lru.clear()
        if hasattr(self, "_text_wrap_cache"):
            self._text_wrap_cache.clear()
        self._plex_last_cols = 0
        if self.view_mode == "ALBUMS":
            cols = self._grid_cols()
            self._layout_plex_canvas_cards(cols, defer_thumbs=fast_pass)
            if not fast_pass:
                self._render_plex_visible_thumbnails()

    def _set_track_row_size(self, new_height: int, force_redraw: bool = False):
        global TRACK_ROW_HEIGHT
        clamped = max(26, min(40, int(new_height)))
        if clamped == TRACK_ROW_HEIGHT and not force_redraw:
            return
        TRACK_ROW_HEIGHT = clamped
        if hasattr(self, "_tk_row_thumb_lru"):
            self._tk_row_thumb_lru.clear()
        self._tk_row_placeholder_thumb = None
        self._sync_visible_slice_from_ram()
        self._draw_track_canvas()

    def _bind_wheel_to_scrollable(self, scroll_frame):
        def _on_wheel(event):
            try:
                sb = getattr(scroll_frame, "_scrollbar", None)
                if sb is not None and sb.winfo_exists():
                    steps = -1 * int(event.delta / 120) if event.delta else (1 if getattr(event, "num", 0) == 5 else -1)
                    if steps == 0:
                        steps = -1 if event.delta > 0 else 1
                    cur_first, cur_last = sb.get()
                    new_first = max(0.0, min(1.0 - (cur_last - cur_first), cur_first + steps * 0.08))
                    scroll_frame._parent_canvas.yview_moveto(new_first)
            except Exception:
                pass
            return "break"

        def _bind_recursive(w):
            try:
                w.bind("<MouseWheel>", _on_wheel, add="+")
                w.bind("<Button-4>", _on_wheel, add="+")
                w.bind("<Button-5>", _on_wheel, add="+")
            except Exception:
                pass
            try:
                for ch in w.winfo_children():
                    _bind_recursive(ch)
            except Exception:
                pass

        _bind_recursive(scroll_frame)
        try:
            scroll_frame._parent_canvas.bind("<MouseWheel>", _on_wheel, add="+")
        except Exception:
            pass

    def _on_v_scrollbar(self, action, *args):
        if self.view_mode == "ALBUMS" and hasattr(self, "plex_canvas"):
            if action == "moveto":
                self.plex_canvas.yview_moveto(float(args[0]))
            elif action == "scroll":
                self.plex_canvas.yview_scroll(int(args[0]), args[1])
            self._schedule_plex_viewport_update()
            return

        max_px = self._max_track_scroll_px()
        if max_px <= 0.0:
            self._track_scroll_px = 0.0
            self._track_target_scroll_px = 0.0
            self.virtual_offset = 0
            self._fast_scroll_update()
            return

        if action == "moveto":
            frac = max(0.0, min(1.0, float(args[0])))
            target_px = frac * max_px
            self._track_target_scroll_px = target_px
            self._track_scroll_px = target_px
        elif action == "scroll":
            units = int(args[0])
            step_px = max(float(TRACK_ROW_HEIGHT) * 4.0, (self._page_size() * 0.5) * TRACK_ROW_HEIGHT) if args[1] == "pages" else float(TRACK_ROW_HEIGHT) * 0.9
            base_tgt = (
                float(getattr(self, "_track_target_scroll_px", 0.0) or 0.0)
                if getattr(self, "_track_scroll_anim_after_id", None) is not None
                else float(getattr(self, "_track_scroll_px", 0.0) or 0.0)
            )
            self._track_target_scroll_px = max(0.0, min(max_px, base_tgt + units * step_px))
            if self._track_scroll_anim_after_id is None:
                self._track_scroll_anim_after_id = self.after(1, self._step_smooth_track_scroll)
            return

        self._fast_scroll_update()

    def _grid_cols(self) -> int:
        width = max(self.plex_canvas.winfo_width() if hasattr(self, "plex_canvas") else self.viewport.winfo_width(), 740)
        return max(2, width // (COVER_SIZE + 24))

    def _plex_total_height_px(self) -> float:
        c = getattr(self, "plex_canvas", None)
        if c is None or not c.winfo_exists():
            return 0.0
        sr = c.cget("scrollregion")
        if sr:
            try:
                parts = [float(p) for p in str(sr).split()]
                if len(parts) >= 4:
                    return max(0.0, parts[3] - parts[1])
            except Exception:
                pass
        meta = getattr(self, "_plex_layout_meta", None) or {}
        cols = max(1, int(meta.get("cols") or getattr(self, "_plex_last_cols", 4) or 4))
        card_h = meta.get("card_h") or (COVER_SIZE + 74)
        pad_y = meta.get("pad_y") or 12
        step_y = meta.get("step_y") or (card_h + pad_y)
        total = len(getattr(self, "_plex_all_albums", None) or [])
        rows_count = max(1, (total + cols - 1) // cols)
        return float(pad_y + rows_count * step_y + 16)


    def _sync_album_grid_scrollbar_to_fraction(self, frac: float, total_h: float, vis_h: float, show_thumb: bool = True):
        tot_px = max(1.0, float(total_h or 1.0))
        view_px = max(1.0, float(vis_h or 300.0))
        if tot_px <= view_px + 2.0:
            self._v_thumb_start = 0.0
            self._v_thumb_end = 1.0
            self._sync_v_scrollbar_visibility()
            return

        span = max(0.045, min(0.95, view_px / tot_px))
        max_start = max(0.0, 1.0 - span)
        thumb_s = max(0.0, min(max_start, float(frac or 0.0)))
        thumb_e = min(1.0, thumb_s + span)
        self._v_thumb_start = thumb_s
        self._v_thumb_end = thumb_e

        if show_thumb:
            self._v_scrollbar_hovered = True
        self._sync_v_scrollbar_visibility()
        if self._is_v_scrollbar_scrollable() and bool(getattr(self, "_v_scrollbar_hovered", False) or getattr(self, "_v_drag_active", False)):
            self._redraw_synth_v_scrollbar()

    def scroll_albums_to_letter(self, letter: str):
        if self.view_mode != "ALBUMS" or not hasattr(self, "plex_canvas") or not self.plex_canvas.winfo_exists():
            return
        target_letter = (letter or "").strip().upper()[:1]
        if not target_letter:
            return
        albums = getattr(self, "_plex_all_albums", None) or []
        if not albums:
            return

        match_idx = None
        for idx, alb in enumerate(albums):
            raw_title = str(alb.get("title") or alb.get("folder_name") or "").strip()
            clean_title, _yr = _clean_album_title_and_year(raw_title, str(alb.get("year") or ""))
            chk_str = (clean_title or raw_title).lstrip("'\"[(").strip().upper()
            if not chk_str:
                continue
            first_ch = chk_str[0]
            if first_ch >= target_letter:
                match_idx = idx
                break

        if match_idx is None:
            match_idx = len(albums) - 1

        self.update_idletasks()
        meta = getattr(self, "_plex_layout_meta", None) or {}
        cols = max(1, int(meta.get("cols") or getattr(self, "_plex_last_cols", 0) or self._grid_cols() or 4))
        card_h = float(meta.get("card_h") or (COVER_SIZE + 74))
        pad_y = float(meta.get("pad_y") or 12.0)
        step_y = float(meta.get("step_y") or (card_h + pad_y))
        rows_count = max(1, (len(albums) + cols - 1) // cols)
        total_h = max(1.0, float(pad_y + rows_count * step_y + 16.0))
        c_w = max(1.0, float(self.plex_canvas.winfo_width() or 740.0))
        try:
            self.plex_canvas.configure(scrollregion=(0.0, 0.0, c_w, total_h))
        except Exception:
            pass

        target_row = max(0, int(match_idx) // cols)
        target_y = max(0.0, pad_y + target_row * step_y)
        vis_h = max(1.0, float(self.plex_canvas.winfo_height() or 300.0))
        max_top_y = max(0.0, total_h - vis_h)
        clamped_y = min(max_top_y, target_y)
        frac = max(0.0, min(1.0, clamped_y / total_h))

        if getattr(self, "_plex_scroll_anim_after_id", None) is not None:
            try:
                self.after_cancel(self._plex_scroll_anim_after_id)
            except Exception:
                pass
            self._plex_scroll_anim_after_id = None
        self._plex_target_frac = None

        self.plex_canvas.yview_moveto(frac)
        self._render_plex_visible_thumbnails()

        actual_first, _actual_last = self.plex_canvas.yview()
        actual_top_y = max(0.0, float(actual_first or 0.0) * total_h)
        grid_pos_frac = (actual_top_y / max_top_y) if max_top_y > 1.0 else 0.0
        self._sync_album_grid_scrollbar_to_fraction(grid_pos_frac, total_h=total_h, vis_h=vis_h, show_thumb=True)

    def _step_smooth_plex_scroll(self):
        self._plex_scroll_anim_after_id = None
        if self.view_mode != "ALBUMS" or not hasattr(self, "plex_canvas") or not self.plex_canvas.winfo_exists():
            self._plex_target_frac = None
            return
        tgt = getattr(self, "_plex_target_frac", None)
        if tgt is None:
            return
        cur_first, cur_last = self.plex_canvas.yview()
        vis_span = max(0.0, float(cur_last - cur_first))
        max_first = max(0.0, 1.0 - vis_span)
        tgt_clamped = max(0.0, min(max_first, float(tgt)))
        self._plex_target_frac = tgt_clamped
        diff = tgt_clamped - float(cur_first)
        if abs(diff) <= 0.00035:
            self.plex_canvas.yview_moveto(tgt_clamped)
            self._plex_target_frac = None
            self._sync_v_scrollbar_from_current_view()
            self._render_plex_visible_thumbnails()
            return
        next_first = float(cur_first) + diff * 0.36
        self.plex_canvas.yview_moveto(next_first)
        self._sync_v_scrollbar_from_current_view()
        self._render_plex_visible_thumbnails()
        self._plex_scroll_anim_after_id = self.after(14, self._step_smooth_plex_scroll)

    def _on_plex_wheel(self, event):
        if self.view_mode != "ALBUMS" or not hasattr(self, "plex_canvas"):
            return
        total_h = self._plex_total_height_px()
        vis_h = max(1.0, float(self.plex_canvas.winfo_height() or 300))
        if total_h <= vis_h:
            return
        raw_delta = getattr(event, "delta", 0)
        if raw_delta:
            notches = float(raw_delta) / 120.0
        else:
            notches = -1.0 if getattr(event, "num", 0) == 4 else 1.0
        cur_first, cur_last = self.plex_canvas.yview()
        vis_span = max(0.0, float(cur_last - cur_first))
        max_first = max(0.0, 1.0 - vis_span)
        base_tgt = (
            float(self._plex_target_frac)
            if getattr(self, "_plex_target_frac", None) is not None
            else float(cur_first)
        )
        # Smooth ~92px glide per wheel notch across album rows
        delta_px = -notches * 92.0
        delta_frac = delta_px / max(1.0, total_h)
        self._plex_target_frac = max(0.0, min(max_first, base_tgt + delta_frac))
        if self._plex_scroll_anim_after_id is None:
            self._plex_scroll_anim_after_id = self.after(1, self._step_smooth_plex_scroll)
        return "break"

    def _on_plex_canvas_configure(self, _event=None):
        if self.view_mode != "ALBUMS" or not self._plex_all_albums:
            return
        cols = self._grid_cols()
        if cols != self._plex_last_cols:
            self._layout_plex_canvas_cards(cols)
        self._schedule_plex_viewport_update()

    def _get_plex_play_glyph_rgba(self, size: int = 56) -> Image.Image:
        cache_key = f"_plex_glyph_rgba_{size}"
        cached = getattr(self, cache_key, None)
        if cached is not None:
            return cached

        scale = 4
        s = size * scale
        base = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        draw = ImageDraw.Draw(base)

        pad = 2.0 * scale
        ring_color = tuple(int(THEME["accent_amber"].lstrip("#")[i:i+2], 16) for i in (0, 2, 4)) + (255,)
        glyph_color = (9, 10, 20, 255)

        draw.ellipse([pad, pad, s - pad, s - pad], fill=ring_color, outline=ring_color)
        cx, cy = s / 2.0, s / 2.0
        r = s * 0.24
        pts = [
            (cx - r * 0.65, cy - r * 0.95),
            (cx - r * 0.65, cy + r * 0.95),
            (cx + r * 1.05, cy),
        ]
        draw.polygon(pts, fill=glyph_color)

        aa = base.resize((size, size), Image.Resampling.LANCZOS)
        setattr(self, cache_key, aa)
        return aa

    def _get_plex_cover_pil(self, album_dir: str, thumb_path: str | None) -> Image.Image:
        if not hasattr(self, "_plex_pil_lru"):
            self._plex_pil_lru = OrderedDict()
        if album_dir and album_dir in self._plex_pil_lru:
            self._plex_pil_lru.move_to_end(album_dir)
            return self._plex_pil_lru[album_dir]

        if thumb_path and os.path.exists(thumb_path):
            try:
                pil_img = Image.open(thumb_path).convert("RGB").resize((COVER_SIZE, COVER_SIZE), Image.Resampling.BILINEAR)
                if album_dir:
                    self._plex_pil_lru[album_dir] = pil_img
                    if len(self._plex_pil_lru) > 300:
                        self._plex_pil_lru.popitem(last=False)
                return pil_img
            except Exception:
                pass

        ph = make_placeholder_pil("LP", COVER_SIZE)
        if album_dir:
            self._plex_pil_lru[album_dir] = ph
            if len(self._plex_pil_lru) > 300:
                self._plex_pil_lru.popitem(last=False)
        return ph

    def _make_plex_play_overlay_tk(self, item: dict, alpha_level: int, max_steps: int = 8) -> tk.PhotoImage:
        size = 56
        alb = item["album"]
        cover_pil = self._get_plex_cover_pil(alb.get("album_dir", ""), alb.get("thumb_path"))

        ax1, ay1, _ax2, _ay2 = item["art_bbox"]
        acx, acy = item["art_center"]
        left = max(0, min(COVER_SIZE - size, int(round(acx - ax1 - size / 2.0))))
        top = max(0, min(COVER_SIZE - size, int(round(acy - ay1 - size / 2.0))))
        bg_crop = cover_pil.crop((left, top, left + size, top + size)).convert("RGBA")

        glyph = self._get_plex_play_glyph_rgba(size=size)
        frac = max(0.0, min(1.0, alpha_level / float(max(1, max_steps))))
        r_ch, g_ch, b_ch, a_ch = glyph.split()
        a_scaled = a_ch.point(lambda px, f=frac: int(px * f))
        faded_glyph = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_scaled))

        composited = Image.alpha_composite(bg_crop, faded_glyph).convert("RGB")
        tk_frame = ImageTk.PhotoImage(composited)
        item["last_play_tk"] = tk_frame
        return tk_frame

    def _stop_plex_fade_timer(self):
        tid = getattr(self, "_plex_fade_after_id", None)
        if tid is not None:
            try:
                self.after_cancel(tid)
            except Exception:
                pass
            self._plex_fade_after_id = None

    def _step_plex_hover_fade(self):
        self._plex_fade_after_id = None
        if self.view_mode != "ALBUMS" or not hasattr(self, "plex_canvas"):
            return
        c = self.plex_canvas
        for item in self._plex_card_items:
            try:
                c.itemconfigure(item["play_img_id"], state="hidden")
            except Exception:
                pass

    def play_album_by_dir(self, album_dir: str):
        if not album_dir:
            return
        self.active_album_dir = album_dir
        self.play_active_album()

    def _resolve_album_thumb_path(self, album_dir: str, thumb_path: str | None) -> str | None:
        if thumb_path and os.path.exists(thumb_path):
            return thumb_path
        if album_dir:
            for cand_dir in (album_dir, os.path.normpath(album_dir)):
                t_hash = hashlib.sha1(cand_dir.encode("utf-8", errors="ignore")).hexdigest()[:16]
                cached_p = os.path.join(THUMBS_DIR, f"{t_hash}.jpg")
                if os.path.exists(cached_p):
                    return cached_p
        return None

    def _apply_album_saturation_pil(self, pil_img: Image.Image, full_sat: bool = False) -> Image.Image:
        if pil_img is None:
            return pil_img
        if full_sat:
            try:
                return ImageEnhance.Brightness(ImageEnhance.Color(pil_img).enhance(1.0)).enhance(1.04)
            except Exception:
                return pil_img
        try:
            # Distinct 85% saturation + slightly softer brightness at rest so hover pops clearly
            sat_img = ImageEnhance.Color(pil_img).enhance(0.85)
            return ImageEnhance.Brightness(sat_img).enhance(0.88)
        except Exception:
            return pil_img

    def _get_plex_cover_tk_for_state(self, album_dir: str, thumb_path: str | None, full_sat: bool = False, hq: bool = False) -> tk.PhotoImage:
        resolved_tp = self._resolve_album_thumb_path(album_dir or "", thumb_path)
        sat_key = "full" if full_sat else "dim85"
        cache_key = (os.path.normpath(album_dir).lower() if album_dir else "", int(COVER_SIZE), sat_key)
        if cache_key[0] and cache_key in self._tk_grid_thumb_lru:
            self._tk_grid_thumb_lru.move_to_end(cache_key)
            return self._tk_grid_thumb_lru[cache_key]

        if resolved_tp:
            try:
                resample_mode = Image.Resampling.LANCZOS if hq else Image.Resampling.BILINEAR
                pil_img = Image.open(resolved_tp).convert("RGB").resize((COVER_SIZE, COVER_SIZE), resample_mode)
                pil_img = self._apply_album_saturation_pil(pil_img, full_sat=full_sat)
                pil_img = _apply_rounded_corners_to_pil(pil_img, radius=14, bg_hex=THEME["bg_card"])
                tk_img = ImageTk.PhotoImage(pil_img)
                if cache_key[0]:
                    self._tk_grid_thumb_lru[cache_key] = tk_img
                    if len(self._tk_grid_thumb_lru) > 650:
                        self._tk_grid_thumb_lru.popitem(last=False)
                return tk_img
            except Exception:
                pass

        ph_key = ("__PLACEHOLDER__", int(COVER_SIZE), sat_key)
        if ph_key in self._tk_grid_thumb_lru:
            self._tk_grid_thumb_lru.move_to_end(ph_key)
            return self._tk_grid_thumb_lru[ph_key]
        ph = make_placeholder_pil("LP", COVER_SIZE)
        ph = self._apply_album_saturation_pil(ph, full_sat=full_sat)
        tk_ph = ImageTk.PhotoImage(ph)
        self._tk_grid_thumb_lru[ph_key] = tk_ph
        if len(self._tk_grid_thumb_lru) > 650:
            self._tk_grid_thumb_lru.popitem(last=False)
        return tk_ph

    def _set_plex_hovered_card(self, new_idx: int):
        old_idx = getattr(self, "_plex_hovered_idx", -1)
        if old_idx == new_idx:
            return
        c = self.plex_canvas
        if 0 <= old_idx < len(self._plex_card_items):
            prev_item = self._plex_card_items[old_idx]
            c.itemconfigure(prev_item["rect_id"], fill=THEME["bg_card"], outline=THEME["border"], width=1)
            prev_alb = prev_item.get("album") or {}
            prev_tk = self._get_plex_cover_tk_for_state(
                prev_alb.get("album_dir") or "",
                prev_alb.get("thumb_path"),
                full_sat=False,
                hq=True,
            )
            prev_item["hover_tk"] = prev_tk
            c.itemconfigure(prev_item["img_id"], image=prev_tk)
            prev_item["has_img"] = True
            c.itemconfigure(prev_item["play_img_id"], state="hidden")

        self._plex_hovered_idx = new_idx
        self._plex_fading_idx = -1
        self._plex_fade_level = 0
        self._stop_plex_fade_timer()

        if 0 <= new_idx < len(self._plex_card_items):
            cur_item = self._plex_card_items[new_idx]
            c.itemconfigure(cur_item["rect_id"], fill=THEME["bg_card"], outline=THEME["border"], width=1)
            cur_alb = cur_item.get("album") or {}
            cur_tk = self._get_plex_cover_tk_for_state(
                cur_alb.get("album_dir") or "",
                cur_alb.get("thumb_path"),
                full_sat=True,
                hq=True,
            )
            cur_item["hover_tk"] = cur_tk
            c.itemconfigure(cur_item["img_id"], image=cur_tk)
            cur_item["has_img"] = True
            c.itemconfigure(cur_item["play_img_id"], state="hidden")
            c.configure(cursor="hand2")
        else:
            c.configure(cursor="")

    def _on_plex_canvas_motion(self, event):
        if self.view_mode != "ALBUMS" or not hasattr(self, "plex_canvas"):
            return
        cx = self.plex_canvas.canvasx(event.x)
        cy = self.plex_canvas.canvasy(event.y)
        hit_idx = -1
        over_text_link = False
        for idx, item in enumerate(self._plex_card_items):
            ax1, ay1, ax2, ay2 = item["art_bbox"]
            if ax1 <= cx <= ax2 and ay1 <= cy <= ay2:
                hit_idx = idx
                break
            x1, y1, x2, y2 = item["bbox"]
            if x1 <= cx <= x2 and ay2 < cy <= y2:
                over_text_link = True
                break
        self._set_plex_hovered_card(hit_idx)
        if hit_idx == -1:
            self.plex_canvas.configure(cursor="hand2" if over_text_link else "")

    def _on_plex_canvas_leave(self, _event=None):
        self._set_plex_hovered_card(-1)

    def _on_plex_canvas_press(self, event):
        cx = self.plex_canvas.canvasx(event.x)
        cy = self.plex_canvas.canvasy(event.y)
        for item in self._plex_card_items:
            ax1, ay1, ax2, ay2 = item["art_bbox"]
            if ax1 <= cx <= ax2 and ay1 <= cy <= ay2:
                self.play_album_by_dir(item["album"]["album_dir"])
                return
            x1, y1, x2, y2 = item["bbox"]
            if x1 <= cx <= x2 and ay2 < cy <= y2:
                self.open_album_detail(item["album"]["album_dir"])
                return

    def _schedule_plex_viewport_update(self):
        if self._plex_scroll_after_id is None:
            self._plex_scroll_after_id = self.after(16, self._render_plex_visible_thumbnails)

    def _create_rounded_canvas_rect(self, canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, radius: float = 14, **kwargs):
        r = min(radius, (x2 - x1) / 2.0, (y2 - y1) / 2.0)
        pts = [
            x1 + r, y1,
            x2 - r, y1,
            x2, y1,
            x2, y1 + r,
            x2, y2 - r,
            x2, y2,
            x2 - r, y2,
            x1 + r, y2,
            x1, y2,
            x1, y2 - r,
            x1, y1 + r,
            x1, y1,
        ]
        return canvas.create_polygon(pts, smooth=True, splinesteps=16, **kwargs)

    def _wrap_canvas_text_to_width(self, canvas: tk.Canvas, text: str, font_spec: tuple, max_width: int, max_lines: int = 2) -> str:
        raw = " ".join((text or "").split())
        if not raw:
            return ""
        cache = getattr(self, "_text_wrap_cache", None)
        cache_key = (raw, font_spec, int(max_width), int(max_lines))
        if isinstance(cache, OrderedDict) and cache_key in cache:
            cache.move_to_end(cache_key)
            return cache[cache_key]
        probe_id = canvas.create_text(0, 0, text="", font=font_spec, anchor="nw")
        try:
            def fits(candidate: str) -> bool:
                canvas.itemconfigure(probe_id, text=candidate)
                bb = canvas.bbox(probe_id)
                return (bb[2] - bb[0]) <= max_width if bb else True

            words = raw.split(" ")
            lines = []
            cur = ""
            for w in words:
                trial = f"{cur} {w}".strip() if cur else w
                if fits(trial):
                    cur = trial
                else:
                    if cur:
                        lines.append(cur)
                        cur = ""
                    if fits(w):
                        cur = w
                    else:
                        chunk = ""
                        for ch in w:
                            t_ch = chunk + ch
                            if fits(t_ch):
                                chunk = t_ch
                            else:
                                if chunk:
                                    lines.append(chunk)
                                chunk = ch
                                if len(lines) >= max_lines:
                                    break
                        cur = chunk
                if len(lines) >= max_lines:
                    break
            if cur and len(lines) < max_lines:
                lines.append(cur)

            if len(lines) > max_lines:
                lines = lines[:max_lines]

            # If there was remaining text beyond max_lines, ellipsize the last line cleanly inside max_width
            consumed_words = sum(len(ln.split(" ")) for ln in lines)
            has_overflow = len(lines) == max_lines and (
                consumed_words < len(words) or len(" ".join(lines)) < len(raw)
            )
            if has_overflow and lines:
                last = lines[-1]
                while last and not fits(last + "…"):
                    last = last[:-1]
                lines[-1] = (last + "…") if last else "…"

            wrapped_res = "\n".join(lines)
            if isinstance(cache, OrderedDict):
                cache[cache_key] = wrapped_res
                if len(cache) > 4096:
                    cache.popitem(last=False)
            return wrapped_res
        finally:
            canvas.delete(probe_id)

    def _rebind_plex_cards_to_albums(self):
        c = getattr(self, "plex_canvas", None)
        if c is None or not c.winfo_exists():
            return
        meta = getattr(self, "_plex_layout_meta", None) or {}
        cols = meta.get("cols") or self._plex_last_cols or self._grid_cols()
        card_w = meta.get("card_w") or (COVER_SIZE + 14)
        card_h = meta.get("card_h") or (COVER_SIZE + 74)
        pad_x = meta.get("pad_x") or 12
        pad_y = meta.get("pad_y") or 12
        step_x = meta.get("step_x") or (card_w + pad_x)
        step_y = meta.get("step_y") or (card_h + pad_y)
        total = len(self._plex_all_albums)
        rows_count = max(1, (total + cols - 1) // cols)
        total_h = pad_y + rows_count * step_y + 16
        canvas_w = max(c.winfo_width(), cols * step_x + pad_x)
        c.configure(scrollregion=(0, 0, canvas_w, total_h))
        for it in list(getattr(self, "_plex_card_items", [])):
            try:
                self._destroy_plex_card(it)
            except Exception:
                pass
        self._plex_card_items = []
        self._plex_hovered_idx = -1
        self._plex_fading_idx = -1
        self._plex_fade_level = 0
        self._stop_plex_fade_timer()
        self._render_plex_visible_thumbnails()

    def _layout_plex_canvas_cards(self, cols: int, defer_thumbs: bool = False):
        c = self.plex_canvas
        c.delete("all")
        self._plex_card_items = []
        self._plex_last_cols = max(1, int(cols))
        self._plex_hovered_idx = -1
        self._plex_fading_idx = -1
        self._plex_fade_level = 0
        self._stop_plex_fade_timer()

        card_w = COVER_SIZE + 14
        card_h = COVER_SIZE + 74
        pad_x = 12
        pad_y = 12
        step_x = card_w + pad_x
        step_y = card_h + pad_y

        total = len(self._plex_all_albums)
        rows_count = max(1, (total + self._plex_last_cols - 1) // self._plex_last_cols)
        total_h = pad_y + rows_count * step_y + 16
        canvas_w = max(c.winfo_width(), self._plex_last_cols * step_x + pad_x)
        c.configure(scrollregion=(0, 0, canvas_w, total_h))

        # Measure fixed single-line height once per layout pass instead of calling c.bbox() per album
        probe_id = c.create_text(0, 0, text="Ag", font=(FONT_UI, 11, "bold"), anchor="nw")
        try:
            p_bb = c.bbox(probe_id)
            line_h = max(15, (p_bb[3] - p_bb[1]) if p_bb else 17)
        finally:
            c.delete(probe_id)

        self._plex_layout_meta = {
            "cols": self._plex_last_cols,
            "card_w": card_w,
            "card_h": card_h,
            "pad_x": pad_x,
            "pad_y": pad_y,
            "step_x": step_x,
            "step_y": step_y,
            "line_h": line_h,
            "album_font": (FONT_UI, 11, "bold"),
            "artist_font": (FONT_UI, 11, "bold"),
            "year_font": (FONT_UI, 10),
        }

        if not defer_thumbs:
            self._render_plex_visible_thumbnails()

    def _create_single_plex_card(self, idx: int, alb: dict) -> dict:
        c = self.plex_canvas
        meta = getattr(self, "_plex_layout_meta", None) or {}
        cols = meta.get("cols") or self._plex_last_cols or 4
        card_w = meta.get("card_w") or (COVER_SIZE + 14)
        card_h = meta.get("card_h") or (COVER_SIZE + 74)
        pad_x = meta.get("pad_x") or 12
        pad_y = meta.get("pad_y") or 12
        step_x = meta.get("step_x") or (card_w + pad_x)
        step_y = meta.get("step_y") or (card_h + pad_y)
        line_h = meta.get("line_h") or 17
        album_font = meta.get("album_font") or (FONT_UI, 11, "bold")
        artist_font = meta.get("artist_font") or (FONT_UI, 11, "bold")
        year_font = meta.get("year_font") or (FONT_UI, 10)

        text_pad_x = 8
        text_max_w = max(40, card_w - text_pad_x * 2)

        r, col = divmod(idx, cols)
        x1 = pad_x + col * step_x
        y1 = pad_y + r * step_y
        x2 = x1 + card_w
        y2 = y1 + card_h

        rect_id = self._create_rounded_canvas_rect(
            c, x1, y1, x2, y2,
            radius=14,
            fill=THEME["bg_card"],
            outline=THEME["border"],
            width=1,
        )
        img_id = c.create_image(
            x1 + 7 + COVER_SIZE // 2,
            y1 + 7 + COVER_SIZE // 2,
            image=None,
        )
        clean_alb_title, _rescued_yr = _clean_album_title_and_year(
            alb.get("title") or "", alb.get("year") or ""
        )
        album_txt = self._wrap_canvas_text_to_width(
            c, clean_alb_title or (alb.get("title") or ""), album_font, text_max_w, max_lines=1
        )
        year_raw = (alb.get("year") or "").strip()
        year_txt = self._wrap_canvas_text_to_width(
            c, year_raw if year_raw else "—", year_font, text_max_w, max_lines=1
        )
        artist_txt = self._wrap_canvas_text_to_width(
            c, alb.get("artist") or "", artist_font, text_max_w, max_lines=1
        )

        album_y = y1 + 11 + COVER_SIZE
        title_id = c.create_text(
            x1 + text_pad_x, album_y,
            text=album_txt,
            fill=THEME["text_primary"],
            font=album_font,
            width=text_max_w,
            anchor="nw",
            justify="left",
        )
        artist_y = album_y + line_h + 2
        sub_id = c.create_text(
            x1 + text_pad_x, artist_y,
            text=artist_txt,
            fill=THEME["accent_amber"],
            font=artist_font,
            width=text_max_w,
            anchor="nw",
            justify="left",
        )
        year_y = artist_y + line_h + 2
        year_id = c.create_text(
            x1 + text_pad_x, year_y,
            text=year_txt,
            fill=THEME["text_secondary"],
            font=year_font,
            width=text_max_w,
            anchor="nw",
            justify="left",
        )

        art_x1 = x1 + 7
        art_y1 = y1 + 7
        art_x2 = art_x1 + COVER_SIZE
        art_y2 = art_y1 + COVER_SIZE
        acx = (art_x1 + art_x2) / 2.0
        acy = (art_y1 + art_y2) / 2.0

        play_img_id = c.create_image(
            acx, acy,
            image=None,
            state="hidden",
        )

        return {
            "index": idx,
            "album": alb,
            "bbox": (x1, y1, x2, y2),
            "art_bbox": (art_x1, art_y1, art_x2, art_y2),
            "art_center": (acx, acy),
            "rect_id": rect_id,
            "img_id": img_id,
            "title_id": title_id,
            "sub_id": sub_id,
            "year_id": year_id,
            "play_img_id": play_img_id,
            "play_ids": (play_img_id,),
            "last_play_tk": None,
            "has_img": False,
        }

    def _destroy_plex_card(self, item: dict):
        c = self.plex_canvas
        for k in ("rect_id", "img_id", "title_id", "sub_id", "year_id", "play_img_id"):
            cid = item.get(k)
            if cid:
                try:
                    c.delete(cid)
                except Exception:
                    pass

    def _queue_bg_thumb_decode(self, album_dir: str, thumb_path: str | None, target_size: int):
        if not album_dir or not thumb_path or not os.path.exists(thumb_path):
            return
        with self._thumb_decode_lock:
            gen = self._thumb_decode_gen
            inflight_key = (gen, album_dir, target_size)
            if inflight_key in self._thumb_inflight:
                return
            self._thumb_inflight.add(inflight_key)

        resolved_tp = self._resolve_album_thumb_path(album_dir, thumb_path)
        if not resolved_tp:
            return
        norm_dir_key = os.path.normpath(album_dir).lower()

        def _bg_worker():
            try:
                base_pil = Image.open(resolved_tp).convert("RGB").resize((target_size, target_size), Image.Resampling.BILINEAR)
                dim_pil = self._apply_album_saturation_pil(base_pil, full_sat=False)
                dim_pil = _apply_rounded_corners_to_pil(dim_pil, radius=14, bg_hex=THEME["bg_card"])
            except Exception:
                dim_pil = None

            def _deliver():
                with self._thumb_decode_lock:
                    self._thumb_inflight.discard(inflight_key)
                    if gen != self._thumb_decode_gen or target_size != COVER_SIZE:
                        return
                if dim_pil is None or self.view_mode != "ALBUMS" or not hasattr(self, "plex_canvas"):
                    return
                try:
                    tk_img = ImageTk.PhotoImage(dim_pil)
                except Exception:
                    return
                cache_key = (norm_dir_key, int(target_size), "dim85")
                self._tk_grid_thumb_lru[cache_key] = tk_img
                if len(self._tk_grid_thumb_lru) > 650:
                    self._tk_grid_thumb_lru.popitem(last=False)
                for it in self._plex_card_items:
                    it_dir = os.path.normpath(it.get("album", {}).get("album_dir") or "").lower()
                    if it_dir == norm_dir_key:
                        if it.get("index") == getattr(self, "_plex_hovered_idx", -1):
                            continue
                        try:
                            it["dim_tk"] = tk_img
                            self.plex_canvas.itemconfigure(it["img_id"], image=tk_img)
                            it["has_img"] = True
                        except Exception:
                            pass

            try:
                self.after(0, _deliver)
            except Exception:
                pass

        threading.Thread(target=_bg_worker, daemon=True).start()

    def _render_plex_visible_thumbnails(self):
        self._plex_scroll_after_id = None
        if self.view_mode != "ALBUMS" or not hasattr(self, "plex_canvas"):
            return
        c = self.plex_canvas
        meta = getattr(self, "_plex_layout_meta", None) or {}
        cols = meta.get("cols") or self._plex_last_cols or self._grid_cols()
        card_h = meta.get("card_h") or (COVER_SIZE + 74)
        pad_y = meta.get("pad_y") or 12
        step_y = meta.get("step_y") or (card_h + pad_y)

        top_y = c.canvasy(0)
        vis_h = max(c.winfo_height(), 300)
        bot_y = top_y + vis_h
        margin = step_y * 2

        total = len(self._plex_all_albums)
        start_row = max(0, int((top_y - margin - pad_y) // max(1, step_y)))
        end_row = min(max(0, (total - 1) // max(1, cols)), int((bot_y + margin - pad_y) // max(1, step_y)))
        start_idx = start_row * cols
        end_idx = min(total, (end_row + 1) * cols)

        prev_by_idx = {it["index"]: it for it in self._plex_card_items if "index" in it}
        kept_items = []
        hovered_idx = getattr(self, "_plex_hovered_idx", -1)
        fading_idx = getattr(self, "_plex_fading_idx", -1)

        for idx, old_it in prev_by_idx.items():
            if idx < start_idx or idx >= end_idx:
                if idx == hovered_idx:
                    self._plex_hovered_idx = -1
                if idx == fading_idx:
                    self._plex_fading_idx = -1
                    self._plex_fade_level = 0
                self._destroy_plex_card(old_it)

        visible_cnt = 0
        for idx in range(start_idx, end_idx):
            alb = self._plex_all_albums[idx]
            item = prev_by_idx.get(idx)
            if item is None:
                item = self._create_single_plex_card(idx, alb)
            kept_items.append(item)

            _x1, y1, _x2, y2 = item["bbox"]
            if (y2 >= top_y - step_y) and (y1 <= bot_y + step_y):
                visible_cnt += 1

            adir = alb.get("album_dir") or ""
            tpath = alb.get("thumb_path")
            is_hov = (idx == hovered_idx)
            sat_tag = "full" if is_hov else "dim85"
            norm_adir = os.path.normpath(adir).lower() if adir else ""
            cache_key = (norm_adir, int(COVER_SIZE), sat_tag)
            if norm_adir and cache_key in self._tk_grid_thumb_lru:
                self._tk_grid_thumb_lru.move_to_end(cache_key)
                tk_img = self._tk_grid_thumb_lru[cache_key]
                item["hover_tk"] = tk_img
                c.itemconfigure(item["img_id"], image=tk_img)
                item["has_img"] = True
            elif is_hov:
                tk_hov = self._get_plex_cover_tk_for_state(adir, tpath, full_sat=True, hq=False)
                item["hover_tk"] = tk_hov
                c.itemconfigure(item["img_id"], image=tk_hov)
                item["has_img"] = True
            else:
                tk_dim_ph = self._get_plex_cover_tk_for_state("", None, full_sat=False, hq=False)
                if not item["has_img"]:
                    item["dim_tk"] = tk_dim_ph
                    c.itemconfigure(item["img_id"], image=tk_dim_ph)
                self._queue_bg_thumb_decode(adir, tpath, COVER_SIZE)
            c.itemconfigure(item["play_img_id"], state="hidden")

        self._plex_card_items = kept_items

        if self._plex_scroll_settle_after_id is not None:
            try:
                self.after_cancel(self._plex_scroll_settle_after_id)
            except Exception:
                pass
            self._plex_scroll_settle_after_id = None
        self._plex_scroll_settle_after_id = self.after(150, self._settle_plex_visible_lanczos)

        sr = c.cget("scrollregion")
        if sr:
            parts = [float(p) for p in str(sr).split()]
            if len(parts) == 4 and parts[3] > 0:
                total_h = parts[3]
                start_f = max(0.0, min(1.0, top_y / total_h))
                end_f = max(start_f, min(1.0, bot_y / total_h))
                self._set_v_scrollbar_fraction(start_f, end_f)

        tot = len(self._plex_all_albums)
        if tot == 0:
            self.page_info_lbl.configure(text="Showing 0–0 of 0")
        else:
            approx_start = max(1, start_idx + 1)
            approx_end = min(tot, max(approx_start, end_idx))
            self.page_info_lbl.configure(text=f"Showing {approx_start:,}–{approx_end:,} of {tot:,}")

    def _max_track_scroll_px(self) -> float:
        total = max(0, int(getattr(self, "virtual_total_items", 0) or 0))
        if total <= 0:
            return 0.0
        h = max(self.track_canvas.winfo_height() if hasattr(self, "track_canvas") else 240, 240)
        hdr_h = max(32, self._scale_font_size(10, 8, 15) * 2 + 12)
        usable = max(float(TRACK_ROW_HEIGHT), float(h - hdr_h - 4))
        total_content_px = total * float(TRACK_ROW_HEIGHT)
        return max(0.0, total_content_px - usable)

    def _sync_virtual_offset_from_px(self):
        px = max(0.0, min(self._max_track_scroll_px(), float(getattr(self, "_track_scroll_px", 0.0) or 0.0)))
        self._track_scroll_px = px
        total = max(0, int(getattr(self, "virtual_total_items", 0) or 0))
        if total <= 0:
            self.virtual_offset = 0
            return 0.0
        row_h = float(max(1, TRACK_ROW_HEIGHT))
        raw_row_f = px / row_h
        max_off = max(0, total - 1)
        off = int(math.floor(raw_row_f))
        if off > max_off:
            off = max_off
            rem_px = 0.0
        else:
            rem_px = (raw_row_f - off) * row_h
        self.virtual_offset = max(0, off)
        return rem_px

    def _step_smooth_track_scroll(self):
        self._track_scroll_anim_after_id = None
        if self.view_mode == "ALBUMS":
            self._track_scroll_px = self._track_target_scroll_px
            return
        cur = float(getattr(self, "_track_scroll_px", 0.0) or 0.0)
        tgt = max(0.0, min(self._max_track_scroll_px(), float(getattr(self, "_track_target_scroll_px", 0.0) or 0.0)))
        self._track_target_scroll_px = tgt
        diff = tgt - cur
        if abs(diff) <= 1.25:
            if self._track_scroll_px != tgt:
                self._track_scroll_px = tgt
                self._sync_visible_slice_from_ram()
                self._draw_track_canvas()
                self._sync_v_scrollbar_from_current_view()
            return
        self._track_scroll_px = cur + diff * 0.62
        self._sync_visible_slice_from_ram()
        self._draw_track_canvas()
        self._sync_v_scrollbar_from_current_view()
        self._track_scroll_anim_after_id = self.after(16, self._step_smooth_track_scroll)

    def _on_viewport_wheel(self, event):
        if self.view_mode == "ALBUMS":
            return self._on_plex_wheel(event)
        max_px = self._max_track_scroll_px()
        if max_px <= 0.0:
            return
        raw_delta = getattr(event, "delta", 0)
        if raw_delta:
            notches = float(raw_delta) / 120.0
        else:
            notches = -1.0 if getattr(event, "num", 0) == 4 else 1.0
        delta_px = -notches * max(32.0, float(TRACK_ROW_HEIGHT) * 1.15)
        base_tgt = (
            float(getattr(self, "_track_target_scroll_px", 0.0) or 0.0)
            if getattr(self, "_track_scroll_anim_after_id", None) is not None
            else float(getattr(self, "_track_scroll_px", 0.0) or 0.0)
        )
        self._track_target_scroll_px = max(0.0, min(max_px, base_tgt + delta_px))
        if self._track_scroll_anim_after_id is None:
            self._track_scroll_anim_after_id = self._step_smooth_track_scroll() or None
        return "break"

    def _fast_scroll_update(self):
        if self.view_mode == "ALBUMS":
            query = self.search_var.get().strip()
            self._render_virtual_albums_page(query)
        else:
            self._schedule_canvas_redraw()

    def _is_main_list_view_mode(self) -> bool:
        return getattr(self, "view_mode", "") in ("ALBUMS", "ALL_TRACKS", "SESSION_HISTORY", "FAVORITES")

    def _is_v_scrollbar_scrollable(self) -> bool:
        if not self._is_main_list_view_mode():
            return False
        if int(getattr(self, "virtual_total_items", 0) or 0) <= 0:
            return False
        if self.view_mode == "ALBUMS":
            c = getattr(self, "plex_canvas", None)
            if c is not None and c.winfo_exists():
                tot_h = self._plex_total_height_px()
                vis_h = max(1.0, float(c.winfo_height()))
                if tot_h <= vis_h + 2.0:
                    return False
        span = float(getattr(self, "_v_thumb_end", 1.0)) - float(getattr(self, "_v_thumb_start", 0.0))
        return span < 0.998

    def _compute_current_view_thumb_fraction(self) -> tuple[float, float]:
        total = max(0, int(getattr(self, "virtual_total_items", 0) or 0))
        if total <= 0:
            return (0.0, 1.0)
        if self.view_mode == "ALBUMS":
            c = getattr(self, "plex_canvas", None)
            if c is not None and c.winfo_exists():
                tot_h = self._plex_total_height_px()
                vis_h = max(1.0, float(c.winfo_height() or 1.0))
                if tot_h <= vis_h + 2.0:
                    return (0.0, 1.0)
                cur_first, cur_last = c.yview()
                s = max(0.0, min(1.0, float(cur_first)))
                e = max(s, min(1.0, float(cur_last)))
                if e - s >= 0.999:
                    span = max(0.05, min(0.95, vis_h / tot_h))
                    e = min(1.0, s + span)
                return (s, e)
            vis_cnt = max(1, int(getattr(self, "_plex_cols", 4) or 4) * 3)
            s = min(1.0, max(0.0, float(self.virtual_offset) / float(total)))
            e = min(1.0, max(s, float(self.virtual_offset + vis_cnt) / float(total)))
            return (s, e)

        row_h = float(max(1, TRACK_ROW_HEIGHT))
        total_px = max(row_h, float(total) * row_h)
        h = max(self.track_canvas.winfo_height() if hasattr(self, "track_canvas") else 240, 240)
        hdr_h = max(32, self._scale_font_size(10, 8, 15) * 2 + 12)
        vis_px = max(row_h, float(max(24, h - hdr_h - 4)))
        if total_px <= vis_px + 2.0:
            return (0.0, 1.0)
        px = max(0.0, min(self._max_track_scroll_px(), float(getattr(self, "_track_scroll_px", 0.0) or 0.0)))
        s = max(0.0, min(1.0, px / total_px))
        e = max(s, min(1.0, (px + vis_px) / total_px))
        return (s, e)

    def _sync_v_scrollbar_from_current_view(self):
        s, e = self._compute_current_view_thumb_fraction()
        self._v_thumb_start = s
        self._v_thumb_end = e
        self._sync_v_scrollbar_visibility()
        if self._is_v_scrollbar_scrollable() and bool(getattr(self, "_v_scrollbar_hovered", False) or getattr(self, "_v_drag_active", False)):
            self._redraw_synth_v_scrollbar()

    def _on_v_scrollbar_hover_enter(self):
        hide_id = getattr(self, "_v_scrollbar_hide_after_id", None)
        if hide_id is not None:
            try:
                self.after_cancel(hide_id)
            except Exception:
                pass
            self._v_scrollbar_hide_after_id = None
        self._v_scrollbar_hovered = True
        s, e = self._compute_current_view_thumb_fraction()
        self._v_thumb_start = s
        self._v_thumb_end = e
        self._sync_v_scrollbar_visibility()
        if self._is_v_scrollbar_scrollable():
            self._redraw_synth_v_scrollbar()

    def _on_v_scrollbar_hover_leave(self):
        hide_id = getattr(self, "_v_scrollbar_hide_after_id", None)
        if hide_id is not None:
            try:
                self.after_cancel(hide_id)
            except Exception:
                pass
        self._v_scrollbar_hide_after_id = self.after(50, self._check_v_scrollbar_pointer_outside)

    def _check_v_scrollbar_pointer_outside(self):
        self._v_scrollbar_hide_after_id = None
        if getattr(self, "_v_drag_active", False):
            return
        try:
            px = self.winfo_pointerx()
            py = self.winfo_pointery()
            for w_chk in (getattr(self, "v_scrollbar_slot", None), getattr(self, "v_scrollbar", None)):
                if w_chk is not None and w_chk.winfo_exists() and w_chk.winfo_ismapped():
                    wx = w_chk.winfo_rootx()
                    wy = w_chk.winfo_rooty()
                    ww = w_chk.winfo_width()
                    wh = w_chk.winfo_height()
                    if wx <= px <= wx + ww and wy <= py <= wy + wh:
                        self._v_scrollbar_hovered = True
                        self._sync_v_scrollbar_visibility()
                        return
        except Exception:
            pass
        self._v_scrollbar_hovered = False
        self._sync_v_scrollbar_visibility()

    def _sync_v_scrollbar_visibility(self):
        sb = getattr(self, "v_scrollbar", None)
        if sb is None or not sb.winfo_exists():
            return
        scrollable = self._is_v_scrollbar_scrollable()
        self._v_scrollbar_scrollable = scrollable
        hovered = bool(getattr(self, "_v_scrollbar_hovered", False) or getattr(self, "_v_drag_active", False))
        if scrollable and hovered:
            if not sb.winfo_ismapped():
                sb.pack(side="right", fill="y", padx=(3, 3), pady=0)
        else:
            sb.delete("all")
            if sb.winfo_ismapped():
                sb.pack_forget()

    def _set_v_scrollbar_fraction(self, start: float, end: float):
        s = max(0.0, min(1.0, float(start)))
        e = max(s, min(1.0, float(end)))
        self._v_thumb_start = s
        self._v_thumb_end = e
        self._sync_v_scrollbar_visibility()
        if self._is_v_scrollbar_scrollable() and bool(getattr(self, "_v_scrollbar_hovered", False) or getattr(self, "_v_drag_active", False)):
            self._redraw_synth_v_scrollbar()

    def _get_smooth_scrollbar_thumb_tk(self, w: int, h: int, y1: int, y2: int, color_hex: str) -> ImageTk.PhotoImage:
        cache = getattr(self, "_smooth_sb_thumb_cache", None)
        if not isinstance(cache, OrderedDict):
            cache = OrderedDict()
            self._smooth_sb_thumb_cache = cache

        bg_hex = (THEME.get("bg_app") or "#0A090E").lstrip("#")
        bg_rgb = tuple(int(bg_hex[i : i + 2], 16) for i in (0, 2, 4)) if len(bg_hex) == 6 else (10, 9, 14)
        fg_hex = (color_hex or THEME.get("accent_amber") or "#F59E0B").lstrip("#")
        fg_rgb = tuple(int(fg_hex[i : i + 2], 16) for i in (0, 2, 4)) if len(fg_hex) == 6 else (245, 158, 11)

        pad_x = 4
        thumb_w = max(4, int(w) - pad_x * 2)
        thumb_h = max(8, int(y2) - int(y1))
        key = (int(w), int(h), int(y1), int(y2), fg_rgb, bg_rgb)
        if key in cache:
            cache.move_to_end(key)
            return cache[key]

        scale = 4
        img_hi = Image.new("RGB", (int(w) * scale, int(h) * scale), bg_rgb)
        draw = ImageDraw.Draw(img_hi)

        rx0 = pad_x * scale
        rx1 = (pad_x + thumb_w) * scale
        ry0 = int(y1) * scale
        ry1 = (int(y1) + thumb_h) * scale
        rad = min((rx1 - rx0) * 0.5, (ry1 - ry0) * 0.5)
        draw.rounded_rectangle([rx0, ry0, rx1, ry1], radius=rad, fill=fg_rgb)

        smooth_img = img_hi.resize((int(w), int(h)), Image.Resampling.LANCZOS)
        tk_img = ImageTk.PhotoImage(smooth_img)
        cache[key] = tk_img
        if len(cache) > 64:
            cache.popitem(last=False)
        return tk_img

    def _redraw_synth_v_scrollbar(self):
        if not hasattr(self, "v_scrollbar") or not self.v_scrollbar.winfo_exists():
            return
        sb = self.v_scrollbar
        if not (self._is_v_scrollbar_scrollable() and bool(getattr(self, "_v_scrollbar_hovered", False) or getattr(self, "_v_drag_active", False))):
            sb.delete("all")
            if sb.winfo_ismapped():
                sb.pack_forget()
            return
        if not sb.winfo_ismapped():
            sb.pack(side="right", fill="y", padx=(4, 4), pady=0)
        sb.delete("all")
        w = max(sb.winfo_width(), 20)
        h = max(sb.winfo_height(), 24)
        sb.create_rectangle(0, 0, w, h, fill=THEME["bg_app"], outline="")

        min_thumb_h = 26
        y1 = int(round(self._v_thumb_start * h))
        y2 = int(round(self._v_thumb_end * h))
        if y2 - y1 < min_thumb_h:
            center = (y1 + y2) // 2
            y1 = max(2, center - min_thumb_h // 2)
            y2 = min(h - 2, y1 + min_thumb_h)
        y1 = max(2, min(h - min_thumb_h - 2, y1))
        y2 = max(y1 + min_thumb_h, min(h - 2, y2))

        tk_sb = self._get_smooth_scrollbar_thumb_tk(w, h, y1, y2, THEME["accent_amber"])
        self._v_scrollbar_current_tk = tk_sb
        sb.create_image(0, 0, image=tk_sb, anchor="nw")

    def _on_synth_v_scroll_press(self, event):
        h = max(self.v_scrollbar.winfo_height(), 24)
        min_thumb_h = 28
        y1 = max(2, min(h - min_thumb_h - 2, int(round(self._v_thumb_start * h))))
        y2 = max(y1 + min_thumb_h, min(h - 2, int(round(self._v_thumb_end * h))))
        if y1 <= event.y <= y2:
            self._v_drag_active = True
            self._v_drag_offset = event.y - y1
            self._redraw_synth_v_scrollbar()
        else:
            frac = max(0.0, min(1.0, event.y / float(h)))
            self._on_v_scrollbar("moveto", frac)

    def _on_synth_v_scroll_drag(self, event):
        if not getattr(self, "_v_drag_active", False):
            return
        h = max(self.v_scrollbar.winfo_height(), 24)
        min_thumb_h = 28
        usable_h = max(1, h - min_thumb_h - 4)
        new_y1 = max(2, min(h - min_thumb_h - 2, event.y - self._v_drag_offset))
        frac = max(0.0, min(1.0, (new_y1 - 2) / float(usable_h)))
        self._on_v_scrollbar("moveto", frac)

    def _on_synth_v_scroll_release(self, _event=None):
        if getattr(self, "_v_drag_active", False):
            self._v_drag_active = False
            self._redraw_synth_v_scrollbar()

    def _update_scrollbar_thumb(self, visible_count: int):
        total = max(1, self.virtual_total_items)
        if self.view_mode != "ALBUMS" and total > 0:
            row_h = float(max(1, TRACK_ROW_HEIGHT))
            total_px = max(row_h, total * row_h)
            px = max(0.0, min(self._max_track_scroll_px(), float(getattr(self, "_track_scroll_px", 0.0) or 0.0)))
            h = max(self.track_canvas.winfo_height() if hasattr(self, "track_canvas") else 240, 240)
            hdr_h = max(32, self._scale_font_size(10, 8, 15) * 2 + 12)
            vis_px = max(row_h, float(h - hdr_h - 4))
            start = min(1.0, px / total_px)
            end = min(1.0, (px + vis_px) / total_px)
        else:
            start = min(1.0, self.virtual_offset / total)
            end = min(1.0, (self.virtual_offset + visible_count) / total)
        self._set_v_scrollbar_fraction(start, end)
        if self.virtual_total_items == 0:
            self.page_info_lbl.configure(text="Showing 0–0 of 0")
        else:
            shown_end = min(self.virtual_total_items, self.virtual_offset + max(1, visible_count))
            self.page_info_lbl.configure(
                text=f"Showing {self.virtual_offset + 1:,}–{shown_end:,} of {self.virtual_total_items:,}"
            )

    def _folder_filter_sql(self, col_expr: str) -> tuple[str, list]:
        rf = (self.selected_root_filter or "").strip()
        if not rf or rf == "ALL":
            return ("", [])
        cache = getattr(self, "_folder_sql_cache", None)
        if not isinstance(cache, dict):
            cache = {}
            self._folder_sql_cache = cache
        cached_item = cache.get(rf)
        if cached_item is not None:
            sql_tpl, base_vals = cached_item
            return (f"({sql_tpl.format(col=col_expr)})", list(base_vals))

        norm_rf = os.path.normpath(rf)
        win_rf = norm_rf.replace("/", "\\")
        posix_rf = norm_rf.replace("\\", "/")
        win_prefix = win_rf.rstrip("\\") + "\\"
        posix_prefix = posix_rf.rstrip("/") + "/"

        exact_set = sorted({norm_rf, win_rf, posix_rf, norm_rf.lower(), win_rf.lower(), posix_rf.lower()})
        ph = ",".join("?" for _ in exact_set)
        sql_tpl = (
            f"{{col}} IN ({ph}) OR LOWER({{col}}) IN ({ph}) "
            f"OR {{col}} LIKE ? OR {{col}} LIKE ? OR LOWER({{col}}) LIKE ? OR LOWER({{col}}) LIKE ?"
        )
        vals = [
            *exact_set,
            *exact_set,
            f"{win_prefix}%",
            f"{posix_prefix}%",
            f"{win_prefix.lower()}%",
            f"{posix_prefix.lower()}%",
        ]
        cache[rf] = (sql_tpl, vals)
        return (f"({sql_tpl.format(col=col_expr)})", list(vals))

    def _build_track_query_parts(self, query: str) -> tuple[str, str, list]:
        where_clauses = []
        params = []

        if self.view_mode == "FAVORITES":
            from_sql = "FROM tracks t"
            fav_paths = sorted(getattr(self, "_favorite_paths_set", set()))
            if not fav_paths:
                where_clauses.append("1 = 0")
            else:
                ph = ",".join("?" for _ in fav_paths)
                where_clauses.append(f"LOWER(REPLACE(t.path, '/', '\\')) IN ({ph})")
                params.extend(fav_paths)
        elif self.view_mode == "PLAYLIST" and self.active_playlist_id is not None:
            from_sql = "FROM tracks t JOIN playlist_tracks pt ON pt.track_id = t.id"
            where_clauses.append("pt.playlist_id = ?")
            params.append(self.active_playlist_id)
        else:
            from_sql = "FROM tracks t"
            if self.view_mode == "ALBUM_DETAIL" and self.active_album_dir:
                norm_adir = os.path.normpath(self.active_album_dir)
                where_clauses.append("(t.album_dir = ? OR LOWER(REPLACE(t.album_dir, '/', '\\')) = LOWER(REPLACE(?, '/', '\\')))")
                params.extend([self.active_album_dir, norm_adir])
            elif self.view_mode == "ARTIST_DETAIL" and self.active_artist_name:
                where_clauses.append("LOWER(t.artist) = LOWER(?)")
                params.append(self.active_artist_name)
                f_sql, f_params = self._folder_filter_sql("t.path")
                if f_sql:
                    where_clauses.append(f_sql)
                    params.extend(f_params)
            else:
                f_sql, f_params = self._folder_filter_sql("t.path")
                if f_sql:
                    where_clauses.append(f_sql)
                    params.extend(f_params)

        if query:
            where_clauses.append(
                "(t.title LIKE ? OR t.artist LIKE ? OR t.album LIKE ? OR t.camelot LIKE ? OR t.musical_key LIKE ? OR CAST(t.bpm AS TEXT) LIKE ?)"
            )
            like_q = f"%{query}%"
            params.extend([like_q, like_q, like_q, like_q, like_q, like_q])

        if getattr(self, "unanalyzed_only_filter", False) and self.view_mode != "SESSION_HISTORY":
            where_clauses.append(
                "(t.bpm <= 0 OR t.camelot IS NULL OR TRIM(t.camelot) = '' OR UPPER(TRIM(t.camelot)) IN ('—', 'ERR'))"
            )

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
        return from_sql, where_sql, params


    def dig_random_album(self):
        pool = getattr(self, "_plex_all_albums", None) or []
        if not pool:
            where_clauses = []
            params = []
            f_sql, f_params = self._folder_filter_sql("album_dir")
            if f_sql:
                where_clauses.append(f_sql)
                params.extend(f_params)
            query = self.search_var.get().strip()
            if query:
                where_clauses.append("(title LIKE ? OR artist LIKE ? OR folder_name LIKE ?)")
                like_q = f"%{query}%"
                params.extend([like_q, like_q, like_q])
            where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
            rows = self._read_conn.execute(
                f"SELECT album_dir, title, artist FROM albums {where_sql}",
                params,
            ).fetchall()
            pool = [dict(r) for r in rows]

        if not pool:
            messagebox.showinfo("No Albums", "No albums found in the active folder/filter.")
            return

        chosen = random.choice(pool)
        adir = chosen.get("album_dir") or ""
        if not adir:
            return

        norm_adir = os.path.normpath(adir)
        trk_rows = self._read_conn.execute(
            """
            SELECT id, path, album_dir, format, artist, album, title, duration, bpm, musical_key, camelot
            FROM tracks
            WHERE album_dir = ? OR LOWER(REPLACE(album_dir, '/', '\')) = LOWER(REPLACE(?, '/', '\'))
            ORDER BY track_no ASC, title COLLATE NOCASE ASC
            """,
            (adir, norm_adir),
        ).fetchall()
        queue = [dict(r) for r in trk_rows]
        if not queue:
            messagebox.showinfo("Empty Album", "No playable tracks found in the selected random album.")
            return

        clean_t, _yr = _clean_album_title_and_year(chosen.get("title") or Path(adir).name, "")
        self._set_progress(
            1.0,
            f"RANDOM CRATE // Playing '{clean_t}' by {chosen.get('artist') or 'Unknown Artist'}.",
            accent=THEME["accent_amber"],
        )
        self.play_track_from_list(queue, 0)

    def run_readonly_integrity_check(self):
        if getattr(self, "_health_check_running", False):
            messagebox.showinfo("Health Check Running", "Read-only library health check is already running.")
            return
        self._health_check_running = True

        where_clauses = []
        params = []
        f_sql, f_params = self._folder_filter_sql("path")
        if f_sql:
            where_clauses.append(f_sql)
            params.extend(f_params)
        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        rows = self._read_conn.execute(
            f"SELECT id, path, title, artist, album, album_dir FROM tracks {where_sql}",
            params,
        ).fetchall()
        tracks_list = [dict(r) for r in rows]
        total = len(tracks_list)

        self._set_progress(
            0.0,
            f"HEALTH // Checking {total:,} indexed track(s) (read-only)...",
            accent=THEME["accent_green"],
        )

        def _health_worker():
            missing_tracks = []
            readonly_count = 0
            for idx, trk in enumerate(tracks_list, start=1):
                p_str = trk.get("path") or ""
                p = Path(p_str)
                try:
                    if not p.exists():
                        missing_tracks.append(trk)
                    else:
                        if not os.access(p_str, os.W_OK):
                            readonly_count += 1
                except Exception:
                    missing_tracks.append(trk)

                if idx % 250 == 0 or idx == total:
                    frac = idx / float(max(1, total))
                    self.after(
                        0,
                        lambda f=frac, c=idx, tot=total: self._set_progress(
                            f,
                            f"HEALTH [{c:,}/{tot:,}] // Verifying files & read-only status...",
                            accent=THEME["accent_green"],
                        ),
                    )

            self.after(
                0,
                lambda tot=total, miss=missing_tracks, ro=readonly_count: self._on_health_check_done(tot, miss, ro),
            )

        threading.Thread(target=_health_worker, daemon=True).start()

    def _on_health_check_done(self, total: int, missing_tracks: list, readonly_count: int):
        self._health_check_running = False
        miss_cnt = len(missing_tracks)
        ok_cnt = max(0, total - miss_cnt)
        self._set_progress(
            1.0 if miss_cnt == 0 else 0.0,
            f"HEALTH // Checked {total:,}: {ok_cnt:,} OK · {miss_cnt:,} missing/offline · {readonly_count:,} read-only (source files untouched).",
            accent=THEME["accent_green"] if miss_cnt == 0 else THEME["accent_amber"],
        )

        win = ctk.CTkToplevel(self)
        win.title("Read-Only Integrity & Missing-File Health Check")
        win.geometry("620x460")
        win.minsize(500, 360)
        win.configure(fg_color=THEME["bg_app"])
        win.transient(self)
        win.bind("<Escape>", lambda _e: win.destroy())

        outer = ctk.CTkFrame(
            win,
            fg_color=THEME["bg_panel"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=12,
        )
        outer.pack(fill="both", expand=True, padx=14, pady=14)

        ctk.CTkLabel(
            outer,
            text="LIBRARY HEALTH CHECK (READ-ONLY)",
            font=(FONT_DISPLAY, 22),
            text_color=THEME["accent_amber"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 6))

        summary_card = ctk.CTkFrame(outer, fg_color=THEME["bg_card"], corner_radius=8)
        summary_card.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkLabel(
            summary_card,
            text=(
                f"Total Checked: {total:,}   ·   "
                f"Present on Disk: {ok_cnt:,}   ·   "
                f"Missing/Offline: {miss_cnt:,}   ·   "
                f"Read-Only: {readonly_count:,}"
            ),
            font=(FONT_MONO, 10, "bold"),
            text_color=THEME["accent_cyan"],
            anchor="w",
        ).pack(fill="x", padx=12, pady=10)

        list_box = ctk.CTkScrollableFrame(outer, fg_color=THEME["bg_card"], corner_radius=8)
        list_box.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        if not missing_tracks:
            ctk.CTkLabel(
                list_box,
                text="All checked audio files are present on disk. No missing or moved files detected.",
                font=(FONT_MONO, 11),
                text_color=THEME["accent_green"],
                anchor="w",
            ).pack(fill="x", padx=12, pady=14)
        else:
            for trk in missing_tracks[:250]:
                r_card = ctk.CTkFrame(list_box, fg_color=THEME["bg_card_alt"], corner_radius=6)
                r_card.pack(fill="x", padx=4, pady=2)
                ctk.CTkLabel(
                    r_card,
                    text=f"MISSING // {trk.get('artist') or 'Unknown'} — {trk.get('title') or Path(trk.get('path') or '').name}",
                    font=(FONT_MONO, 10, "bold"),
                    text_color=THEME["accent_red"],
                    anchor="w",
                ).pack(fill="x", padx=10, pady=(4, 0))
                ctk.CTkLabel(
                    r_card,
                    text=trk.get("path") or "—",
                    font=(FONT_MONO, 9),
                    text_color=THEME["text_muted"],
                    anchor="w",
                ).pack(fill="x", padx=10, pady=(0, 4))
            if miss_cnt > 250:
                ctk.CTkLabel(
                    list_box,
                    text=f"...and {miss_cnt - 250:,} more missing track(s).",
                    font=(FONT_MONO, 10),
                    text_color=THEME["text_secondary"],
                    anchor="w",
                ).pack(fill="x", padx=10, pady=6)

        footer = ctk.CTkFrame(outer, fg_color="transparent")
        footer.pack(fill="x", padx=16, pady=(0, 14))

        def prune_missing_from_db():
            if not missing_tracks:
                win.destroy()
                return
            m_ids = [t["id"] for t in missing_tracks if t.get("id") is not None]
            if m_ids:
                ph = ",".join("?" for _ in m_ids)
                with self.db.connect() as conn:
                    conn.execute(f"DELETE FROM tracks WHERE id IN ({ph})", m_ids)
                    conn.execute("DELETE FROM albums WHERE album_dir NOT IN (SELECT DISTINCT album_dir FROM tracks)")
                try:
                    self._read_conn.commit()
                except Exception:
                    pass
                self.refresh_sidebar_folders()
                self.reload_current_view(reset_offset=False)
            win.destroy()

        if miss_cnt > 0:
            ctk.CTkButton(
                footer,
                text=f"PRUNE {miss_cnt:,} MISSING FROM DB",
                font=(FONT_MONO, 10, "bold"),
                fg_color=THEME["bg_elevated"],
                hover_color=THEME["accent_red"],
                text_color=THEME["accent_red"],
                height=34,
                width=210,
                command=prune_missing_from_db,
            ).pack(side="left")

        ctk.CTkButton(
            footer,
            text="CLOSE",
            font=(FONT_MONO, 11, "bold"),
            fg_color=THEME["accent_amber"],
            hover_color=THEME["accent_amber_hover"],
            text_color="#090A14",
            height=34,
            width=104,
            command=win.destroy,
        ).pack(side="right")

        win.update_idletasks()
        w = win.winfo_width()
        h = win.winfo_height()
        mon_x, mon_y, mon_w, mon_h = self._get_current_monitor_bounds()
        cx = mon_x + max(0, (mon_w - w) // 2)
        cy = mon_y + max(0, (mon_h - h) // 2)
        win.geometry(f"{w}x{h}+{cx}+{cy}")
        win.lift()
        win.focus_force()


    def select_era_filter(self, era_code: str):
        self.selected_era_filter = era_code or "ALL"
        for code, btn in getattr(self, "_era_chip_buttons", {}).items():
            if not btn or not btn.winfo_exists():
                continue
            active = (code == self.selected_era_filter)
            btn.configure(
                fg_color=THEME["selected_bg"] if active else THEME["bg_card"],
                text_color=THEME["accent_amber"] if active else THEME["text_secondary"],
            )
        if self.view_mode == "ALBUMS":
            self._render_virtual_albums_page(self.search_var.get().strip())

    def _extract_path_style_tokens(self, raw_path: str) -> set:
        tokens = set()
        noise = {
            "", "music", "musikk", "library", "tracks", "albums", "flac", "mp3",
            "wav", "aiff", "aif", "16bit", "24bit", "44khz", "48khz", "96khz",
            "vinyl", "cd", "web", "various", "artists", "various artists", "va",
            "unknown artist", "unknown album", "disc", "cd1", "cd2", "lp",
        }
        p = Path(raw_path)
        ancestors = []
        cur = p.parent
        for _ in range(3):
            if cur and cur.name and cur.parent != cur:
                ancestors.append(cur.name)
                cur = cur.parent
            else:
                break
        for seg in ancestors[1:] or ancestors:
            cleaned_seg = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", seg.lower())
            for part in re.split(r"[/\\|_,;&\-]+", cleaned_seg):
                tok = " ".join(part.split()).strip()
                if len(tok) >= 2 and tok not in noise and not tok.isdigit():
                    tokens.add(tok)
        return tokens

    def _bg_enrich_genre_tags(self, pending_paths: list):
        if not pending_paths:
            return
        noise = {
            "", "music", "musikk", "library", "tracks", "albums", "flac", "mp3",
            "wav", "aiff", "aif", "various", "artists", "various artists", "va",
            "unknown artist", "unknown album",
        }
        enriched = {}
        for raw_p in pending_paths[:160]:
            norm_p = os.path.normpath(raw_p).lower()
            base_set = set(self._style_meta_cache.get(norm_p) or ())
            if os.path.exists(raw_p):
                try:
                    easy = MutagenFile(Path(raw_p), easy=True)
                    if easy and getattr(easy, "tags", None):
                        for gv in (easy.tags.get("genre") or []):
                            for sub_g in re.split(r"[;,/|]+", str(gv).lower()):
                                tok = " ".join(sub_g.split()).strip()
                                if len(tok) >= 2 and tok not in noise:
                                    base_set.add(tok)
                except Exception:
                    pass
            enriched[norm_p] = frozenset(base_set)

        def _apply_bg():
            if not hasattr(self, "_style_meta_cache"):
                self._style_meta_cache = {}
            self._style_meta_cache.update(enriched)
            self._style_genre_inflight = getattr(self, "_style_genre_inflight", set()) - set(enriched.keys())

        try:
            if self.winfo_exists():
                self.after(0, _apply_bg)
        except Exception:
            pass

    def _get_style_tokens_for_track(self, trk: dict | None, allow_bg_genre: bool = True) -> set:
        if not trk:
            return set()
        raw_path = (trk.get("path") or "").strip()
        if not raw_path:
            return set()
        if not hasattr(self, "_style_meta_cache"):
            self._style_meta_cache = {}
        if not hasattr(self, "_style_genre_checked"):
            self._style_genre_checked = set()
        if not hasattr(self, "_style_genre_inflight"):
            self._style_genre_inflight = set()

        norm_p = os.path.normpath(raw_path).lower()
        if norm_p in self._style_meta_cache:
            return set(self._style_meta_cache[norm_p])

        tokens = self._extract_path_style_tokens(raw_path)
        if len(self._style_meta_cache) > 6000:
            self._style_meta_cache.clear()
        self._style_meta_cache[norm_p] = frozenset(tokens)

        if allow_bg_genre and norm_p not in self._style_genre_checked and norm_p not in self._style_genre_inflight:
            self._style_genre_checked.add(norm_p)
            self._style_genre_inflight.add(norm_p)
            queue = getattr(self, "_bg_genre_queue", None)
            if not isinstance(queue, list):
                queue = []
                self._bg_genre_queue = queue
            queue.append(raw_path)
            if not getattr(self, "_bg_genre_timer_id", None):
                def _flush_genre_bg():
                    self._bg_genre_timer_id = None
                    batch = list(self._bg_genre_queue)
                    self._bg_genre_queue.clear()
                    threading.Thread(target=self._bg_enrich_genre_tags, args=(batch,), daemon=True).start()
                self._bg_genre_timer_id = self.after(120, _flush_genre_bg)

        return tokens

    def _compute_style_penalty(self, ref_trk: dict | None, cand_trk: dict | None) -> int:
        ref_tokens = self._get_style_tokens_for_track(ref_trk, allow_bg_genre=False)
        cand_tokens = self._get_style_tokens_for_track(cand_trk, allow_bg_genre=False)
        if not ref_tokens or not cand_tokens:
            return 1
        if ref_tokens & cand_tokens:
            return 0
        # Check substring overlap for multi-word genres/crates (e.g., "hip hop" vs "hardcore hiphop" or "jazz" vs "acid jazz")
        for rt in ref_tokens:
            for ct in cand_tokens:
                if (len(rt) >= 3 and rt in ct) or (len(ct) >= 3 and ct in rt):
                    return 0
        return 2

    def _refresh_next_up_matches(self, ref_trk: dict | None):
        if not hasattr(self, "next_up_chips_box") or not self.next_up_chips_box.winfo_exists():
            return
        for ch in self.next_up_chips_box.winfo_children():
            ch.destroy()

        if hasattr(self, "next_up_strip") and self.next_up_strip.winfo_exists():
            if not self.next_up_strip.winfo_ismapped():
                if hasattr(self, "waveform_canvas") and self.waveform_canvas.winfo_exists():
                    self.next_up_strip.pack(fill="x", padx=12, pady=(12, 0), before=self.waveform_canvas)
                else:
                    self.next_up_strip.pack(fill="x", padx=12, pady=(12, 0))
            self.next_up_strip.lift()

        mode = getattr(self, "play_mode", "SEQ")
        if mode not in ("HARMONIC", "SHUFFLE") or not ref_trk or not ref_trk.get("path"):
            self._next_up_candidates = []
            self._next_up_for_track_id = None
            if hasattr(self, "next_up_lbl"):
                self.next_up_lbl.configure(text="")
            return

        cur_id = ref_trk.get("id")
        top_matches = []

        if mode == "HARMONIC":
            ref_cam = (ref_trk.get("camelot") or "").strip().upper()
            ref_bpm = float(ref_trk.get("bpm") or 0.0)
            tier_0_1, tier_2 = compatible_camelot_codes(ref_cam)
            compat_set = set(tier_0_1 + tier_2)

            f_sql, f_params = self._folder_filter_sql("t.path")
            where_parts = ["t.id != ?"]
            params = [cur_id if cur_id is not None else -1]
            if f_sql:
                where_parts.append(f_sql)
                params.extend(f_params)

            rows = self._read_conn.execute(
                f"""
                SELECT t.id, t.path, t.album_dir, t.format, t.artist, t.album, t.title, t.duration, t.bpm, t.musical_key, t.camelot
                FROM tracks t
                WHERE {" AND ".join(where_parts)}
                  AND (t.camelot != '—' OR t.bpm > 0)
                ORDER BY RANDOM()
                LIMIT 400
                """,
                params,
            ).fetchall()

            scored = []
            for r in rows:
                d = dict(r)
                t_cam = (d.get("camelot") or "").strip().upper()
                t_bpm = float(d.get("bpm") or 0.0)
                dist, _lbl = compute_camelot_distance(ref_cam, t_cam) if parse_camelot(ref_cam) and parse_camelot(t_cam) else (99, "—")
                in_compat = 1 if (t_cam in compat_set or dist <= 2) else 0
                style_pen = self._compute_style_penalty(ref_trk, d)
                bpm_diff = abs(t_bpm - ref_bpm) if (ref_bpm > 0.0 and t_bpm > 0.0) else 999.0
                # Prioritize compatible key & matching style/genre before wide tempo jumps
                score = (0 if in_compat else 1, style_pen, dist, bpm_diff)
                scored.append((score, d))

            scored.sort(key=lambda item: item[0])
            top_matches = [item[1] for item in scored[:1]]
        else:
            # SHUFFLE mode: pick an upcoming candidate from current query / folder filter
            query = self.search_var.get().strip() if hasattr(self, "search_var") else ""
            from_sql, where_sql, params = self._build_track_query_parts(query)
            played_snapshot = set(getattr(self, "played_track_ids_session", set()))
            cand_trk = self._query_next_shuffle_candidate(
                conn=self._read_conn,
                from_sql=from_sql,
                where_sql=where_sql,
                params=params,
                ref_trk=ref_trk,
                played_ids=played_snapshot,
                harmonic=False,
            )
            if cand_trk:
                top_matches = [cand_trk]

        self._next_up_candidates = top_matches
        self._next_up_for_track_id = cur_id
        if top_matches:
            self._schedule_standby_prefetch()

        first_match = top_matches[0] if top_matches else None
        self._render_next_up_candidate_label(first_match)
    def _load_session_notes(self):
        try:
            if os.path.exists(getattr(self, "_session_notes_file", "")):
                with open(self._session_notes_file, "r", encoding="utf-8") as nf:
                    data = json.load(nf)
                if isinstance(data, dict):
                    self.session_notes_map = data
        except Exception:
            self.session_notes_map = {}

    def _save_session_notes(self):
        try:
            nf_path = getattr(self, "_session_notes_file", os.path.join(APP_DATA_DIR, "session_notes.json"))
            os.makedirs(os.path.dirname(nf_path), exist_ok=True)
            with open(nf_path, "w", encoding="utf-8") as nf:
                json.dump(self.session_notes_map, nf, indent=2)
        except Exception:
            pass

    def _get_session_note_for_track(self, trk: dict | None) -> str:
        if not trk:
            return ""
        p_key = os.path.normpath(trk.get("path") or "").lower()
        if not p_key:
            return ""
        return str(self.session_notes_map.get(p_key) or "")

    def edit_session_note_for_track(self, trk: dict | None):
        if not trk or not trk.get("path"):
            return
        p_key = os.path.normpath(trk["path"]).lower()
        cur_note = self._get_session_note_for_track(trk)
        dlg = ctk.CTkInputDialog(
            text=f"Session note for '{trk.get('title') or Path(trk['path']).stem}' (stored in cache only):",
            title="Session Note",
        )
        raw_val = dlg.get_input()
        if raw_val is None:
            return
        cleaned = raw_val.strip()
        if cleaned:
            self.session_notes_map[p_key] = cleaned
        else:
            self.session_notes_map.pop(p_key, None)
        self._save_session_notes()
        self._set_progress(
            1.0,
            f"SESSION NOTE // {'Saved note' if cleaned else 'Cleared note'} for '{trk.get('title') or Path(trk['path']).stem}'.",
            accent=THEME["accent_cyan"],
        )

    def _is_typing_in_entry(self) -> bool:
        try:
            fw = self.focus_get()
            if fw is None:
                return False
            cls_name = fw.winfo_class()
            return cls_name in ("Entry", "Text", "TEntry") or "Entry" in cls_name
        except Exception:
            return False

    def _on_hotkey_space(self, _event=None):
        if self._is_typing_in_entry():
            return
        self.toggle_play_pause()
        return "break"

    def _on_hotkey_seek_nudge(self, _event=None, delta_sec: float = 0.0):
        if self._is_typing_in_entry():
            return
        if not self.player.current_path or self.player.duration <= 0:
            return
        cur_pos = self.player.get_position()
        target = max(0.0, min(self.player.duration - 0.2, cur_pos + float(delta_sec)))
        self.player.seek(target)
        self.elapsed_lbl.configure(text=format_duration(target))
        self._draw_waveform_scrubber()
        return "break"

    def _on_hotkey_random_crate(self, _event=None):
        if self._is_typing_in_entry():
            return
        self.dig_random_album()
        return "break"

    def reload_current_view(self, reset_offset: bool = False):
        if reset_offset:
            self.virtual_offset = 0

        self._bump_thumb_decode_generation()
        self._ram_window_rows = []
        self._ram_window_start = 0

        query = self.search_var.get().strip()

        if self.view_mode == "ALBUMS":
            if hasattr(self, "album_alpha_bar") and not self.album_alpha_bar.winfo_ismapped():
                if hasattr(self, "album_size_minus_btn") and self.album_size_minus_btn.winfo_ismapped():
                    self.album_alpha_bar.pack(side="right", fill="y", padx=(0, 6), pady=2, before=self.album_size_minus_btn)
                else:
                    self.album_alpha_bar.pack(side="right", fill="y", padx=(0, 6), pady=2)
            if hasattr(self, "era_chips_bar") and not self.era_chips_bar.winfo_ismapped():
                self.era_chips_bar.pack(fill="x", padx=12, pady=(0, 6), before=self.viewport_wrap)
            self.detail_and_tracks_container.pack_forget()
            self.albums_grid_container.pack(fill="both", expand=True)
            self.clear_sel_btn.pack_forget()
            self.remove_from_pl_btn.pack_forget()
            self.save_pl_zip_btn.pack_forget()
            if hasattr(self, "toggle_thumbs_btn"):
                self.toggle_thumbs_btn.pack_forget()
            if not self.get_missing_art_btn.winfo_ismapped():
                self.get_missing_art_btn.pack(side="right", padx=(0, 8))
            self._render_virtual_albums_page(query)
        else:
            if hasattr(self, "album_alpha_bar") and self.album_alpha_bar.winfo_ismapped():
                self.album_alpha_bar.pack_forget()
            if hasattr(self, "era_chips_bar") and self.era_chips_bar.winfo_ismapped():
                self.era_chips_bar.pack_forget()
            self.get_missing_art_btn.pack_forget()
            if hasattr(self, "toggle_thumbs_btn"):
                if self.view_mode == "ALL_TRACKS":
                    if not self.toggle_thumbs_btn.winfo_ismapped():
                        self.toggle_thumbs_btn.pack(side="right", padx=(0, 8), before=self.count_badge)
                else:
                    self.toggle_thumbs_btn.pack_forget()
            self._sync_track_view_action_buttons()
            self.albums_grid_container.pack_forget()
            self.detail_and_tracks_container.pack(fill="both", expand=True)
            if not self.clear_sel_btn.winfo_ismapped():
                self.clear_sel_btn.pack(side="right", padx=8)
            if self.view_mode == "PLAYLIST":
                if not self.remove_from_pl_btn.winfo_ismapped():
                    self.remove_from_pl_btn.pack(side="right", padx=4)
                if not self.save_pl_zip_btn.winfo_ismapped():
                    self.save_pl_zip_btn.pack(side="right", padx=4)
            else:
                self.remove_from_pl_btn.pack_forget()
                self.save_pl_zip_btn.pack_forget()

            if self.view_mode == "ALBUM_DETAIL" and self.active_album_dir:
                self.artist_banner.pack_forget()
                self.album_banner.pack(
                    fill="x",
                    pady=(0, 8),
                    before=self.table_container,
                )
                self._populate_album_banner(self.active_album_dir)
                self._schedule_blurred_backdrop_update()
            elif self.view_mode == "ARTIST_DETAIL" and self.active_artist_name:
                self.album_banner.pack_forget()
                self.artist_banner.pack(
                    fill="x",
                    pady=(0, 8),
                    before=self.table_container,
                )
                self._populate_artist_banner(self.active_artist_name)
            else:
                self.album_banner.pack_forget()
                self.artist_banner.pack_forget()

            try:
                self._read_conn.commit()
            except Exception:
                pass
            self.update_idletasks()
            self._refresh_track_total_and_ram_window(query)
            self._draw_track_canvas()
            self.after(45, self._flush_canvas_redraw)

    def _render_virtual_albums_page(self, query: str):
        where_clauses = []
        params = []

        f_sql, f_params = self._folder_filter_sql("album_dir")
        if f_sql:
            where_clauses.append(f_sql)
            params.extend(f_params)
        if query:
            where_clauses.append("(title LIKE ? OR artist LIKE ? OR folder_name LIKE ?)")
            like_q = f"%{query}%"
            params.extend([like_q, like_q, like_q])

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        alb_order = (
            f"title COLLATE NOCASE {'ASC' if self.sort_asc else 'DESC'}, artist COLLATE NOCASE ASC"
            if self.sort_col == "album"
            else f"artist COLLATE NOCASE {'ASC' if self.sort_asc else 'DESC'}, title COLLATE NOCASE ASC"
        )

        rows = self._read_conn.execute(
            f"""
            SELECT album_dir, title, artist, year, track_count, thumb_path
            FROM albums {where_sql}
            ORDER BY {alb_order}
            """,
            params,
        ).fetchall()

        self._plex_all_albums = [dict(r) for r in rows]
        self.virtual_total_items = len(self._plex_all_albums)
        self.count_badge.configure(text=f"{self.virtual_total_items:,} ALBUMS")

        cols = self._grid_cols()
        if cols != getattr(self, "_plex_last_cols", 0) or not getattr(self, "_plex_card_items", None):
            self._layout_plex_canvas_cards(cols)
        else:
            self._rebind_plex_cards_to_albums()
        self._plex_target_frac = None
        if getattr(self, '_plex_scroll_anim_after_id', None) is not None:
            try:
                self.after_cancel(self._plex_scroll_anim_after_id)
            except Exception:
                pass
            self._plex_scroll_anim_after_id = None
        self.plex_canvas.yview_moveto(0.0)
        self._render_plex_visible_thumbnails()

    def _populate_album_banner(self, album_dir: str):
        alb = self._read_conn.execute(
            "SELECT album_dir, title, artist, track_count, thumb_path FROM albums WHERE album_dir = ?",
            (album_dir,),
        ).fetchone()
        if not alb:
            return
        has_art = self._has_album_cover_art(alb["album_dir"], alb["thumb_path"])
        img = self.get_album_detail_ctk(alb["title"], alb["thumb_path"])
        self.album_banner_cover.configure(image=img)
        if hasattr(self, "_album_banner_art_menu") and self._album_banner_art_menu:
            self._album_banner_art_menu.destroy()
            self._album_banner_art_menu = None
        if not has_art:
            self._album_banner_art_menu = self._create_get_art_dropdown(
                self.album_banner_cover,
                alb["album_dir"],
                alb["artist"],
                alb["title"],
            )
            self._album_banner_art_menu.place(relx=0.5, rely=1.0, y=-8, anchor="s")
        self.album_banner_title.configure(text=alb["title"])
        self.album_banner_sub.configure(
            text=f"{alb['artist']}  ·  {alb['track_count']} tracks  ·  {alb['album_dir']}"
        )

    def _populate_artist_banner(self, artist_name: str):
        where_root = "AND a.root_folder = ?" if self.selected_root_filter != "ALL" else ""
        params = [artist_name] + ([self.selected_root_filter] if self.selected_root_filter != "ALL" else [])

        # Find all albums that either have album.artist matching or contain tracks by this artist
        albums = self._read_conn.execute(
            f"""
            SELECT DISTINCT a.album_dir, a.title, a.artist, a.track_count, a.thumb_path
            FROM albums a
            LEFT JOIN tracks t ON t.album_dir = a.album_dir
            WHERE (LOWER(a.artist) = LOWER(?) OR LOWER(t.artist) = LOWER(?))
            {where_root}
            ORDER BY a.title COLLATE NOCASE ASC
            """,
            [artist_name, *params],
        ).fetchall()

        trk_cnt_row = self._read_conn.execute(
            f"SELECT COUNT(*) FROM tracks a WHERE LOWER(a.artist) = LOWER(?) {where_root}",
            params,
        ).fetchone()
        total_trks = trk_cnt_row[0] if trk_cnt_row else 0

        self.artist_banner_title.configure(text=artist_name.upper())
        self.artist_banner_sub.configure(
            text=f"{len(albums):,} album(s)  ·  {total_trks:,} track(s) in library"
        )

        for child in self.artist_albums_scroll.winfo_children():
            child.destroy()

        if not albums:
            ctk.CTkLabel(
                self.artist_albums_scroll,
                text="No album folders found for this artist.",
                font=(FONT_UI, 11),
                text_color=THEME["text_muted"],
            ).pack(padx=12, pady=12)
            return

        card_art_sz = 136
        for alb in albums:
            adir = alb["album_dir"]
            atitle = alb["title"]
            tcount = alb["track_count"]
            tpath = alb["thumb_path"]

            card = ctk.CTkFrame(
                self.artist_albums_scroll,
                fg_color=THEME["bg_card"],
                border_width=0,
                border_color=THEME["border"],
                corner_radius=8,
                width=card_art_sz + 14,
                height=card_art_sz + 52,
            )
            card.pack(side="left", padx=6, pady=4)
            card.pack_propagate(False)

            has_art = self._has_album_cover_art(adir, tpath)
            img = self.get_album_thumb_ctk(adir, tpath)
            btn = ctk.CTkButton(
                card,
                text="",
                image=img,
                width=card_art_sz,
                height=card_art_sz,
                fg_color="transparent",
                hover_color=THEME["bg_card_hover"],
                corner_radius=6,
                command=lambda d=adir: self.open_album_detail(d),
            )
            btn.pack(padx=6, pady=(6, 2))
            if not has_art:
                art_dd = self._create_get_art_dropdown(btn, adir, artist_name, atitle)
                art_dd.place(relx=0.5, rely=1.0, y=-6, anchor="s")

            ctk.CTkLabel(
                card,
                text=atitle,
                font=(FONT_UI, 11, "bold"),
                text_color=THEME["text_primary"],
                anchor="w",
                width=card_art_sz,
            ).pack(padx=7, fill="x")

            ctk.CTkLabel(
                card,
                text=f"{tcount} tracks",
                font=(FONT_UI, 10),
                text_color=THEME["text_secondary"],
                anchor="w",
                width=card_art_sz,
            ).pack(padx=7, fill="x")

    def play_active_artist(self):
        if not self.active_artist_name:
            return
        where_root = "AND t.root_folder = ?" if self.selected_root_filter != "ALL" else ""
        params = [self.active_artist_name] + ([self.selected_root_filter] if self.selected_root_filter != "ALL" else [])
        rows = self._read_conn.execute(
            f"""
            SELECT t.id, t.path, t.album_dir, t.format, t.artist, t.album, t.title, t.duration, t.bpm, t.musical_key, t.camelot
            FROM tracks t WHERE LOWER(t.artist) = LOWER(?) {where_root}
            ORDER BY t.album COLLATE NOCASE ASC, t.track_no ASC, t.title COLLATE NOCASE ASC
            """,
            params,
        ).fetchall()
        q = [dict(r) for r in rows]
        if q:
            self.play_track_from_list(q, 0)

    def _order_by_sql(self) -> str:
        direction = "ASC" if self.sort_asc else "DESC"
        col = self.sort_col
        if col == "artist":
            return f"t.artist COLLATE NOCASE {direction}, t.album COLLATE NOCASE ASC, t.track_no ASC, t.title COLLATE NOCASE ASC"
        if col == "title":
            return f"t.title COLLATE NOCASE {direction}, t.artist COLLATE NOCASE ASC"
        if col == "album":
            return f"t.album COLLATE NOCASE {direction}, t.track_no ASC, t.title COLLATE NOCASE ASC"
        if col == "key":
            return f"CASE WHEN t.camelot_rank >= 998 THEN 1 ELSE 0 END ASC, t.camelot_rank {direction}, t.bpm ASC, t.title COLLATE NOCASE ASC"
        if col == "key_diff":
            ref = parse_camelot((self.current_playing_track or {}).get("camelot", ""))
            if ref:
                ref_num, ref_ring = ref
                circ_expr = f"MIN(ABS(((t.camelot_rank / 2) - {ref_num})), 12 - ABS(((t.camelot_rank / 2) - {ref_num})))"
                ring_expr = f"CASE WHEN (t.camelot_rank % 2) = {0 if ref_ring == 'A' else 1} THEN 0 ELSE 1 END"
                return (
                    f"CASE WHEN t.camelot_rank >= 998 THEN 1 ELSE 0 END ASC, "
                    f"({circ_expr} + {ring_expr}) {direction}, "
                    f"t.camelot_rank ASC, t.bpm ASC, t.title COLLATE NOCASE ASC"
                )
            return f"CASE WHEN t.camelot_rank >= 998 THEN 1 ELSE 0 END ASC, t.camelot_rank {direction}, t.title COLLATE NOCASE ASC"
        if col == "bpm":
            return f"CASE WHEN t.bpm <= 0 THEN 1 ELSE 0 END ASC, t.bpm {direction}, t.title COLLATE NOCASE ASC"
        if col == "time":
            return f"t.duration {direction}, t.title COLLATE NOCASE ASC"
        if col == "format":
            return f"t.format COLLATE NOCASE {direction}, t.artist COLLATE NOCASE ASC, t.title COLLATE NOCASE ASC"
        if self.view_mode == "PLAYLIST":
            return "pt.position ASC"
        return "t.album COLLATE NOCASE ASC, t.track_no ASC, t.title COLLATE NOCASE ASC"

    def _norm_track_path_key(self, trk: dict | None) -> str:
        p = (trk or {}).get("path") or ""
        return os.path.normpath(p).lower() if p else ""

    def _load_ratings_and_favorites(self):
        self._track_ratings_map = {}
        self._favorite_paths_set = set()
        if os.path.exists(RATINGS_CACHE_FILE):
            try:
                with open(RATINGS_CACHE_FILE, "r", encoding="utf-8") as rf:
                    r_data = json.load(rf)
                if isinstance(r_data, dict):
                    for k, v in r_data.items():
                        try:
                            iv = int(v)
                            if 1 <= iv <= 5:
                                self._track_ratings_map[os.path.normpath(str(k)).lower()] = iv
                        except Exception:
                            pass
            except Exception:
                pass
        if os.path.exists(FAVORITES_CACHE_FILE):
            try:
                with open(FAVORITES_CACHE_FILE, "r", encoding="utf-8") as ff:
                    f_data = json.load(ff)
                if isinstance(f_data, list):
                    for item in f_data:
                        if item:
                            self._favorite_paths_set.add(os.path.normpath(str(item)).lower())
            except Exception:
                pass

    def _save_ratings_cache(self):
        try:
            os.makedirs(APP_DATA_DIR, exist_ok=True)
            with open(RATINGS_CACHE_FILE, "w", encoding="utf-8") as rf:
                json.dump(getattr(self, "_track_ratings_map", {}), rf, indent=2)
        except Exception:
            pass

    def _save_favorites_cache(self):
        try:
            os.makedirs(APP_DATA_DIR, exist_ok=True)
            with open(FAVORITES_CACHE_FILE, "w", encoding="utf-8") as ff:
                json.dump(sorted(getattr(self, "_favorite_paths_set", set())), ff, indent=2)
        except Exception:
            pass

    def _get_track_rating(self, trk: dict | None) -> int:
        key = self._norm_track_path_key(trk)
        if not key:
            return 0
        return int(getattr(self, "_track_ratings_map", {}).get(key, 0) or 0)

    def _set_track_rating(self, trk: dict | None, rating: int):
        key = self._norm_track_path_key(trk)
        if not key:
            return
        if not hasattr(self, "_track_ratings_map"):
            self._track_ratings_map = {}
        cur = self._get_track_rating(trk)
        target = 0 if int(rating) == cur else max(0, min(5, int(rating)))
        if target <= 0:
            self._track_ratings_map.pop(key, None)
        else:
            self._track_ratings_map[key] = target
        self._save_ratings_cache()
        self._sync_now_playing_rating_and_fav(self.current_playing_track)

    def _is_track_favorited(self, trk: dict | None) -> bool:
        key = self._norm_track_path_key(trk)
        if not key:
            return False
        return key in getattr(self, "_favorite_paths_set", set())

    def toggle_track_favorite(self, trk: dict | None):
        key = self._norm_track_path_key(trk)
        if not key:
            return
        if not hasattr(self, "_favorite_paths_set"):
            self._favorite_paths_set = set()
        if key in self._favorite_paths_set:
            self._favorite_paths_set.remove(key)
        else:
            self._favorite_paths_set.add(key)
        self._save_favorites_cache()
        self._refresh_favorites_nav_label()
        self._sync_now_playing_rating_and_fav(self.current_playing_track)
        if self.view_mode == "FAVORITES":
            self.reload_current_view(reset_offset=False)
        elif self.view_mode != "ALBUMS":
            self._draw_track_canvas()

    def _refresh_favorites_nav_label(self):
        if hasattr(self, "nav_favorites_btn") and self.nav_favorites_btn.winfo_exists():
            fav_cnt = len(getattr(self, "_favorite_paths_set", set()))
            self._set_nav_button_text(self.nav_favorites_btn, f"FAVORITES ({fav_cnt:,})")

    def _star_index_at_x(self, x_px: float) -> int:
        slot_w = 114.0 / 5.0
        idx = int(x_px // slot_w) + 1
        return max(1, min(5, idx))

    def _on_now_playing_star_canvas_motion(self, event):
        if not self.current_playing_track:
            return
        s_val = self._star_index_at_x(float(event.x))
        if int(getattr(self, "_hover_star_rating", 0) or 0) != s_val:
            self._hover_star_rating = s_val
            self._schedule_star_fill_animation()

    def _on_now_playing_star_canvas_click(self, event):
        if not self.current_playing_track:
            return
        s_val = self._star_index_at_x(float(event.x))
        self._on_now_playing_star_click(s_val)

    def _on_now_playing_star_hover(self, star_val: int):
        if not self.current_playing_track:
            return
        self._hover_star_rating = int(star_val)
        self._schedule_star_fill_animation()

    def _on_now_playing_star_leave(self):
        if getattr(self, "_hover_star_rating", 0) != 0:
            self._hover_star_rating = 0
            self._schedule_star_fill_animation()

    def _schedule_star_fill_animation(self):
        if getattr(self, "_star_anim_after_id", None) is None:
            self._star_anim_after_id = self.after(14, self._step_star_fill_animation)

    def _step_star_fill_animation(self):
        self._star_anim_after_id = None
        if not hasattr(self, "now_star_canvas") or not self.now_star_canvas.winfo_exists():
            return
        trk = self.current_playing_track
        saved_r = self._get_track_rating(trk) if trk else 0
        hover_r = int(getattr(self, "_hover_star_rating", 0) or 0) if trk else 0
        active_r = hover_r if hover_r > 0 else saved_r

        levels = list(getattr(self, "_star_fill_levels", [0.0] * 5))
        while len(levels) < 5:
            levels.append(0.0)

        any_moving = False
        speed = 0.28
        for i in range(5):
            target = 1.0 if (trk and (i + 1) <= active_r) else 0.0
            cur = float(levels[i])
            if abs(target - cur) <= speed:
                levels[i] = target
            else:
                levels[i] = cur + (speed if target > cur else -speed)
                any_moving = True

        self._star_fill_levels = levels
        self._render_smooth_star_canvas(levels, enabled=bool(trk))
        if any_moving:
            self._star_anim_after_id = self.after(14, self._step_star_fill_animation)

    def _render_smooth_star_canvas(self, fill_levels: list[float], enabled: bool = True):
        if not hasattr(self, "now_star_canvas") or not self.now_star_canvas.winfo_exists():
            return
        w_box, h_box = 114, 22
        scale = 3
        sw, sh = w_box * scale, h_box * scale
        bg_hex = (THEME.get("bg_card") or "#1A151F").lstrip("#")
        bg_rgb = tuple(int(bg_hex[i : i + 2], 16) for i in (0, 2, 4)) if len(bg_hex) == 6 else (26, 21, 31)
        amb_hex = (THEME.get("accent_amber") or "#F59E0B").lstrip("#")
        amb_rgb = tuple(int(amb_hex[i : i + 2], 16) for i in (0, 2, 4)) if len(amb_hex) == 6 else (245, 158, 11)
        dark_sil_hex = _dim_hex_color(THEME.get("bg_card_hover") or "#261E2E", factor=0.85).lstrip("#")
        empty_rgb = tuple(int(dark_sil_hex[i : i + 2], 16) for i in (0, 2, 4)) if len(dark_sil_hex) == 6 else (32, 25, 39)

        img = Image.new("RGB", (sw, sh), bg_rgb)
        draw = ImageDraw.Draw(img)

        def _star_points(cx: float, cy: float, r_out: float, r_in: float) -> list[tuple[float, float]]:
            pts = []
            for k in range(10):
                ang = -math.pi * 0.5 + k * (math.pi / 5.0)
                rad = r_out if (k % 2 == 0) else r_in
                pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
            return pts

        slot_w = (sw - 4.0 * scale) / 5.0
        r_out = 7.4 * scale
        r_in = 3.2 * scale
        stroke_w = max(1, int(1.3 * scale))

        for i in range(5):
            lvl = max(0.0, min(1.0, float(fill_levels[i]) if i < len(fill_levels) else 0.0))
            cx = 2.0 * scale + (i + 0.5) * slot_w
            cy = sh * 0.5 + 0.4 * scale
            pts = _star_points(cx, cy, r_out, r_in)

            # Dark silhouette at rest; transitions smoothly to yellow/amber silhouette on hover or rating
            sil_col = tuple(int(round(empty_rgb[c] + (amb_rgb[c] - empty_rgb[c]) * lvl)) for c in range(3)) if enabled else empty_rgb
            draw.polygon(pts, fill=sil_col)
            draw.line(pts + [pts[0]], fill=sil_col, width=stroke_w, joint="curve")

        aa = img.resize((w_box, h_box), Image.Resampling.LANCZOS)
        tk_img = ImageTk.PhotoImage(aa)
        self._star_canvas_img = tk_img
        self.now_star_canvas.delete("all")
        self.now_star_canvas.create_image(0, 0, anchor="nw", image=tk_img)

    def _sync_now_playing_rating_and_fav(self, trk: dict | None):
        if hasattr(self, "now_star_canvas"):
            saved_r = self._get_track_rating(trk) if trk else 0
            hover_r = int(getattr(self, "_hover_star_rating", 0) or 0) if trk else 0
            active_r = hover_r if hover_r > 0 else saved_r
            target_levels = [1.0 if (trk and (i + 1) <= active_r) else 0.0 for i in range(5)]
            self._star_fill_levels = target_levels
            self._render_smooth_star_canvas(target_levels, enabled=bool(trk))
        if hasattr(self, "now_fav_btn") and self.now_fav_btn.winfo_exists():
            is_f = self._is_track_favorited(trk) if trk else False
            fav_col = THEME["accent_amber"]
            self.now_fav_btn.configure(
                text="",
                image=get_silhouette_ctk("heart", 15, fav_col, filled=is_f),
                text_color=fav_col,
                state="normal" if trk else "disabled",
            )
        if hasattr(self, "now_add_pl_btn") and self.now_add_pl_btn.winfo_exists():
            can_add = bool(trk and trk.get("id") is not None)
            add_col = THEME["accent_amber"]
            self.now_add_pl_btn.configure(
                text="",
                image=get_silhouette_ctk("playlist_add", 15, add_col, filled=True),
                state="normal" if can_add else "disabled",
                text_color=add_col,
            )

    def _on_now_playing_star_click(self, star_val: int):
        if not self.current_playing_track:
            return
        self._set_track_rating(self.current_playing_track, star_val)

    def _close_np_playlist_dropup(self):
        win = getattr(self, "_np_playlist_dropup_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
            self._np_playlist_dropup_win = None

    def _add_single_track_to_playlist_by_id(self, track_id: int, playlist_id: int, playlist_name: str):
        self._close_np_playlist_dropup()
        if track_id is None or playlist_id is None:
            return
        with self.db.connect() as conn:
            cur_max = conn.execute(
                "SELECT COALESCE(MAX(position), 0) FROM playlist_tracks WHERE playlist_id = ?",
                (playlist_id,),
            ).fetchone()[0]
            conn.execute(
                "INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id, position) VALUES (?, ?, ?)",
                (playlist_id, track_id, cur_max + 1),
            )
        self.refresh_sidebar_playlists()
        if self.view_mode == "PLAYLIST" and self.active_playlist_id == playlist_id:
            self.reload_current_view(reset_offset=False)
        self._set_progress(
            1.0,
            f"PLAYLIST // Added song to '{playlist_name}'.",
            accent=THEME["accent_cyan"],
        )

    def _create_playlist_and_add_single_track(self, track_id: int):
        self._close_np_playlist_dropup()
        if track_id is None:
            return
        dialog = ctk.CTkInputDialog(
            text="Enter a name for the new playlist:",
            title="Create Playlist",
        )
        name = dialog.get_input()
        if not name or not name.strip():
            return
        clean = name.strip()
        with self.db.connect() as conn:
            conn.execute("INSERT OR IGNORE INTO playlists (name) VALUES (?)", (clean,))
            row = conn.execute("SELECT id FROM playlists WHERE name = ?", (clean,)).fetchone()
            target_pid = row["id"]
            cur_max = conn.execute(
                "SELECT COALESCE(MAX(position), 0) FROM playlist_tracks WHERE playlist_id = ?",
                (target_pid,),
            ).fetchone()[0]
            conn.execute(
                "INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id, position) VALUES (?, ?, ?)",
                (target_pid, track_id, cur_max + 1),
            )
        self.refresh_sidebar_playlists()
        if self.view_mode == "PLAYLIST" and self.active_playlist_id == target_pid:
            self.reload_current_view(reset_offset=False)
        self._set_progress(
            1.0,
            f"PLAYLIST // Created '{clean}' and added song.",
            accent=THEME["accent_cyan"],
        )

    def _on_now_playing_add_to_playlist_click(self):
        existing = getattr(self, "_np_playlist_dropup_win", None)
        if existing is not None and existing.winfo_exists():
            self._close_np_playlist_dropup()
            return

        trk = self.current_playing_track
        if not trk or trk.get("id") is None:
            return
        track_id = trk["id"]

        playlists = self._read_conn.execute(
            "SELECT id, name FROM playlists ORDER BY name COLLATE NOCASE"
        ).fetchall()

        win = ctk.CTkToplevel(self)
        self._np_playlist_dropup_win = win
        win.overrideredirect(True)
        win.configure(fg_color=THEME["bg_panel"])
        win.transient(self)
        win.bind("<Escape>", lambda _e: self._close_np_playlist_dropup())

        def _check_dropup_focus_out():
            w_ref = getattr(self, "_np_playlist_dropup_win", None)
            if w_ref is None or not w_ref.winfo_exists():
                return
            try:
                focused = str(self.focus_get() or "")
                if not focused.startswith(str(w_ref)):
                    self._close_np_playlist_dropup()
            except Exception:
                pass

        win.bind("<FocusOut>", lambda _e: self.after(15, _check_dropup_focus_out))

        outer = ctk.CTkFrame(
            win,
            fg_color=THEME["bg_panel"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=14,
        )
        outer.pack(fill="both", expand=True, padx=0, pady=0)

        hdr = ctk.CTkFrame(outer, fg_color="transparent")
        hdr.pack(fill="x", padx=12, pady=(10, 4))

        ctk.CTkLabel(
            hdr,
            text="ADD TO PLAYLIST",
            font=(FONT_DISPLAY, 14),
            text_color=THEME["accent_amber"],
            anchor="w",
        ).pack(side="left")

        ctk.CTkButton(
            hdr,
            text="✕",
            width=22,
            height=22,
            corner_radius=11,
            font=(FONT_MONO, 10, "bold"),
            fg_color=THEME["bg_card"],
            hover_color=THEME["accent_red"],
            text_color=THEME["text_primary"],
            command=self._close_np_playlist_dropup,
        ).pack(side="right")

        # Measure actual rendered text widths using tk.font so each playlist button hugs its text
        # and the fluid outer container wraps snugly around all buttons without DPI clipping.
        import tkinter.font as tkfont
        item_font = tkfont.Font(family=FONT_MONO, size=10, weight="bold")
        hdr_font = tkfont.Font(family=FONT_DISPLAY, size=14)

        item_pad_x = 24  # internal horizontal padding inside each pill button
        max_pill_w = item_font.measure("+  NEW PLAYLIST...") + item_pad_x
        if playlists:
            for p in playlists:
                lbl_txt = f"♪  {p['name']}"
                max_pill_w = max(max_pill_w, item_font.measure(lbl_txt) + item_pad_x)
        else:
            max_pill_w = max(max_pill_w, item_font.measure("No playlists yet") + item_pad_x)

        hdr_min_w = hdr_font.measure("ADD TO PLAYLIST") + 44
        content_w = max(max_pill_w, hdr_min_w, 180)

        if len(playlists) > 7:
            list_parent = ctk.CTkScrollableFrame(
                outer,
                fg_color="transparent",
                width=content_w + 14,
                height=224,
            )
            list_parent.pack(padx=12, pady=(2, 4))
        else:
            list_parent = ctk.CTkFrame(outer, fg_color="transparent")
            list_parent.pack(padx=12, pady=(2, 4), anchor="w")

        if playlists:
            for p in playlists:
                pid = p["id"]
                pname = p["name"]
                lbl_txt = f"♪  {pname}"
                pill_w = item_font.measure(lbl_txt) + item_pad_x
                ctk.CTkButton(
                    list_parent,
                    text=lbl_txt,
                    anchor="w",
                    width=pill_w,
                    height=30,
                    corner_radius=8,
                    font=(FONT_MONO, 10, "bold"),
                    fg_color=THEME["bg_card"],
                    hover_color=THEME["bg_card_hover"],
                    text_color=THEME["accent_cyan"],
                    command=lambda p_id=pid, p_nm=pname, t_id=track_id: self._add_single_track_to_playlist_by_id(t_id, p_id, p_nm),
                ).pack(anchor="w", padx=2, pady=2)
        else:
            ctk.CTkLabel(
                list_parent,
                text="No playlists yet",
                font=(FONT_MONO, 10),
                text_color=THEME["text_muted"],
                anchor="w",
            ).pack(anchor="w", padx=6, pady=6)

        new_pl_lbl = "+  NEW PLAYLIST..."
        new_pl_w = item_font.measure(new_pl_lbl) + item_pad_x
        ctk.CTkButton(
            outer,
            text=new_pl_lbl,
            anchor="w",
            width=new_pl_w,
            height=30,
            corner_radius=8,
            font=(FONT_MONO, 10, "bold"),
            fg_color=THEME["bg_elevated"],
            hover_color=THEME["bg_card_hover"],
            text_color=THEME["accent_amber"],
            command=lambda t_id=track_id: self._create_playlist_and_add_single_track(t_id),
        ).pack(anchor="w", padx=14, pady=(2, 12))

        win.update_idletasks()
        # Use physical pixel dimensions (winfo_width / winfo_reqwidth) after layout so Windows HRGN never clips DPI-scaled widgets
        w = max(outer.winfo_reqwidth(), win.winfo_reqwidth()) + 4
        h = max(outer.winfo_reqheight(), win.winfo_reqheight()) + 4

        btn = self.now_add_pl_btn
        bx = btn.winfo_rootx()
        by = btn.winfo_rooty()
        bw = btn.winfo_width()

        mon_x, mon_y, mon_w, mon_h = self._get_current_monitor_bounds()
        px = max(mon_x + 6, min(mon_x + mon_w - w - 6, int(bx + bw - w)))
        py = max(mon_y + 6, min(mon_y + mon_h - h - 6, int(by - h - 6)))

        win.geometry(f"{w}x{h}+{px}+{py}")
        self._apply_rounded_window_region(win, w, h, radius=14)
        win.lift()
        win.focus_force()

    def _on_now_playing_fav_click(self):
        if not self.current_playing_track:
            return
        self.toggle_track_favorite(self.current_playing_track)

    def switch_to_favorites_view(self):
        self._nav_history.clear()
        self.view_mode = "FAVORITES"
        self.active_album_dir = None
        self.active_artist_name = ""
        self.active_playlist_id = None
        self.unanalyzed_only_filter = False
        self.back_btn.pack_forget()
        self._set_nav_button_style(self.nav_albums_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        self._set_nav_button_style(self.nav_tracks_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        if hasattr(self, "nav_session_btn"):
            self._set_nav_button_style(self.nav_session_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        if hasattr(self, "nav_favorites_btn"):
            self._set_nav_button_style(self.nav_favorites_btn, THEME["selected_bg"], THEME["accent_amber"], THEME["accent_amber"])
        self.refresh_sidebar_playlists()
        self.reload_current_view(reset_offset=True)

    def _settle_plex_visible_lanczos(self):
        self._plex_scroll_settle_after_id = None
        if self.view_mode != "ALBUMS" or not hasattr(self, "plex_canvas"):
            return
        c = self.plex_canvas
        top_y = c.canvasy(0)
        vis_h = max(c.winfo_height(), 300)
        bot_y = top_y + vis_h
        for item in list(self._plex_card_items):
            _x1, y1, _x2, y2 = item.get("bbox", (0, 0, 0, 0))
            if (y2 >= top_y) and (y1 <= bot_y):
                alb = item.get("album") or {}
                adir = alb.get("album_dir") or ""
                tpath = alb.get("thumb_path")
                if adir and tpath and os.path.exists(tpath):
                    try:
                        is_hov = (item.get("index") == getattr(self, "_plex_hovered_idx", -1))
                        tk_hq = self._get_plex_cover_tk_for_state(adir, tpath, full_sat=is_hov, hq=True)
                        c.itemconfigure(item["img_id"], image=tk_hq)
                        item["has_img"] = True
                    except Exception:
                        pass

    def _record_session_history_entry(self, trk: dict):
        if not trk:
            return
        entry = dict(trk)
        entry["played_at_disp"] = datetime.now().strftime("%H:%M:%S")
        self.session_history_entries.append(entry)
        if len(self.session_history_entries) > 500:
            self.session_history_entries.pop(0)
        if hasattr(self, "nav_session_btn") and self.nav_session_btn.winfo_exists():
            self._set_nav_button_text(self.nav_session_btn, f"SESSION SET ({len(self.session_history_entries):,})")
        if self.view_mode == "SESSION_HISTORY":
            self.reload_current_view(reset_offset=False)

    def switch_to_session_history_view(self):
        self._nav_history.clear()
        self.view_mode = "SESSION_HISTORY"
        self.active_album_dir = None
        self.active_artist_name = ""
        self.active_playlist_id = None
        self.unanalyzed_only_filter = False
        self.back_btn.pack_forget()
        self._set_nav_button_style(self.nav_albums_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        self._set_nav_button_style(self.nav_tracks_btn, THEME["bg_card"], THEME["text_primary"], THEME["accent_amber"])
        self._set_nav_button_style(self.nav_session_btn, THEME["selected_bg"], THEME["accent_amber"], THEME["accent_amber"])
        self.refresh_sidebar_playlists()
        self.reload_current_view(reset_offset=True)

    def toggle_unanalyzed_only_filter(self):
        if self.view_mode == "SESSION_HISTORY":
            return
        self.unanalyzed_only_filter = not getattr(self, "unanalyzed_only_filter", False)
        self.reload_current_view(reset_offset=True)

    def save_session_history_as_playlist(self):
        if not self.session_history_entries:
            messagebox.showinfo("Empty Session Set", "No tracks have been played in this session yet.")
            return
        default_name = f"Session Set {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        dialog = ctk.CTkInputDialog(
            text="Save current session set as a playlist:",
            title="Save Session Playlist",
        )
        raw_name = dialog.get_input()
        if raw_name is None:
            return
        clean_name = (raw_name or "").strip() or default_name
        seen_tids = []
        for item in self.session_history_entries:
            tid = item.get("id")
            if tid is not None and tid not in seen_tids:
                seen_tids.append(tid)
        with self.db.connect() as conn:
            conn.execute("INSERT OR IGNORE INTO playlists (name) VALUES (?)", (clean_name,))
            row = conn.execute("SELECT id FROM playlists WHERE name = ?", (clean_name,)).fetchone()
            pid = row["id"]
            cur_max = conn.execute(
                "SELECT COALESCE(MAX(position), 0) FROM playlist_tracks WHERE playlist_id = ?",
                (pid,),
            ).fetchone()[0]
            inserts = [(pid, tid, cur_max + i + 1) for i, tid in enumerate(seen_tids)]
            if inserts:
                conn.executemany(
                    "INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id, position) VALUES (?, ?, ?)",
                    inserts,
                )
        self.refresh_sidebar_playlists()
        self._set_progress(
            1.0,
            f"SESSION // Saved {len(seen_tids):,} track(s) from session set into playlist '{clean_name}'.",
            accent=THEME["accent_green"],
        )

    def _update_unanalyzed_ui_for_view(self, query: str):
        if not hasattr(self, "unanalyzed_filter_btn") or not self.unanalyzed_filter_btn.winfo_exists():
            return
        if hasattr(self, "save_session_pl_btn") and self.save_session_pl_btn.winfo_exists():
            if self.view_mode == "SESSION_HISTORY":
                if not self.save_session_pl_btn.winfo_ismapped():
                    self.save_session_pl_btn.pack(side="left", padx=(6, 0), pady=6)
                self.unanalyzed_filter_btn.pack_forget()
                return
            else:
                if self.save_session_pl_btn.winfo_ismapped():
                    self.save_session_pl_btn.pack_forget()
                if not self.unanalyzed_filter_btn.winfo_ismapped():
                    self.unanalyzed_filter_btn.pack(side="right", padx=(6, 10), pady=6)

        saved_flag = getattr(self, "unanalyzed_only_filter", False)
        self.unanalyzed_only_filter = False
        from_sql, where_sql, params = self._build_track_query_parts(query)
        self.unanalyzed_only_filter = saved_flag
        un_cond = "(t.bpm <= 0 OR t.camelot IS NULL OR TRIM(t.camelot) = '' OR UPPER(TRIM(t.camelot)) IN ('—', 'ERR'))"
        conj = "AND" if where_sql else "WHERE"
        un_cnt = self._read_conn.execute(
            f"SELECT COUNT(*) {from_sql} {where_sql} {conj} {un_cond}", params
        ).fetchone()[0]

        if saved_flag:
            self.unanalyzed_filter_btn.configure(
                text=f"⚡ UNANALYZED ONLY ({un_cnt:,})",
                fg_color=THEME["selected_bg"],
                text_color=THEME["accent_amber"],
            )
        else:
            self.unanalyzed_filter_btn.configure(
                text=f"UNANALYZED: {un_cnt:,}",
                fg_color=THEME["bg_card"],
                text_color=THEME["accent_cyan"] if un_cnt > 0 else THEME["text_secondary"],
            )

    def _refresh_track_total_and_ram_window(self, query: str):
        if self.view_mode == "SESSION_HISTORY":
            q_low = (query or "").lower()
            items = list(reversed(self.session_history_entries))
            if q_low:
                items = [
                    it for it in items
                    if q_low in (it.get("title") or "").lower()
                    or q_low in (it.get("artist") or "").lower()
                    or q_low in (it.get("album") or "").lower()
                    or q_low in (it.get("camelot") or "").lower()
                    or q_low in str(it.get("bpm") or "").lower()
                ]
            self.virtual_total_items = len(items)
            self.count_badge.configure(text=f"{self.virtual_total_items:,} PLAYED")
            if hasattr(self, "nav_session_btn") and self.nav_session_btn.winfo_exists():
                self._set_nav_button_text(self.nav_session_btn, f"SESSION SET ({len(self.session_history_entries):,})")
            formatted = []
            for it in items:
                bpm = float(it.get("bpm") or 0.0)
                cam = it.get("camelot") or "—"
                formatted.append({
                    "id": it.get("id"),
                    "path": it.get("path"),
                    "album_dir": it.get("album_dir"),
                    "format": it.get("format") or "",
                    "artist": it.get("artist") or "",
                    "album": it.get("album") or "",
                    "title": it.get("title") or "",
                    "duration": float(it.get("duration") or 0.0),
                    "bpm": bpm,
                    "musical_key": it.get("musical_key") or "—",
                    "camelot": cam,
                    "bpm_disp": f"{bpm:.1f}" if bpm > 0 else "—",
                    "key_disp": f"{cam} ({it.get('musical_key')})" if cam and cam != "—" else "Analyze track",
                    "time_disp": format_duration(it.get("duration") or 0.0),
                    "played_at_disp": it.get("played_at_disp") or "",
                })
            self._ram_window_start = 0
            self._ram_window_rows = formatted
            self._update_unanalyzed_ui_for_view(query)
            self._sync_visible_slice_from_ram()
            self._draw_track_canvas()
            return

        from_sql, where_sql, params = self._build_track_query_parts(query)
        self.virtual_total_items = self._read_conn.execute(
            f"SELECT COUNT(*) {from_sql} {where_sql}", params
        ).fetchone()[0]
        badge_suffix = f" ({self.active_playlist_name})" if self.view_mode == "PLAYLIST" else ""
        self.count_badge.configure(text=f"{self.virtual_total_items:,} TRACKS{badge_suffix}")
        self._update_unanalyzed_ui_for_view(query)
        self._load_ram_window(center_offset=self.virtual_offset)
        self._sync_visible_slice_from_ram()
        self._draw_track_canvas()

    def _load_ram_window(self, center_offset: int):
        query = self.search_var.get().strip()
        from_sql, where_sql, params = self._build_track_query_parts(query)
        order_sql = self._order_by_sql()

        win_start = max(0, center_offset - (RAM_CACHE_MAX_TRACKS // 3))
        rows = self._read_conn.execute(
            f"""
            SELECT t.id, t.path, t.album_dir, t.format, t.artist, t.album, t.title, t.duration, t.bpm, t.musical_key, t.camelot
            {from_sql} {where_sql}
            ORDER BY {order_sql}
            LIMIT ? OFFSET ?
            """,
            [*params, RAM_CACHE_MAX_TRACKS, win_start],
        ).fetchall()

        formatted = []
        for r in rows:
            bpm = r["bpm"]
            cam = r["camelot"]
            formatted.append(
                {
                    "id": r["id"],
                    "path": r["path"],
                    "album_dir": r["album_dir"],
                    "format": r["format"],
                    "artist": r["artist"],
                    "album": r["album"],
                    "title": r["title"],
                    "duration": r["duration"],
                    "bpm": bpm,
                    "musical_key": r["musical_key"],
                    "camelot": cam,
                    "bpm_disp": f"{bpm:.1f}" if bpm > 0 else "—",
                    "key_disp": f"{cam} ({r['musical_key']})" if cam and cam != "—" else "Analyze track",
                    "time_disp": format_duration(r["duration"]),
                }
            )
        if self.sort_col == "fav":
            formatted.sort(
                key=lambda item: (0 if self._is_track_favorited(item) else 1, (item.get("artist") or "").lower(), (item.get("title") or "").lower()),
                reverse=not self.sort_asc,
            )
        self._ram_window_start = win_start
        self._ram_window_rows = formatted

    def _sync_visible_slice_from_ram(self):
        cap = self._visible_row_capacity()
        if self.virtual_total_items == 0:
            self.visible_track_rows = []
            self._update_scrollbar_thumb(0)
            return

        win_end = self._ram_window_start + len(self._ram_window_rows)
        if (
            not self._ram_window_rows
            or self.virtual_offset < self._ram_window_start
            or (self.virtual_offset + cap > win_end and win_end < self.virtual_total_items)
        ):
            self._load_ram_window(center_offset=self.virtual_offset)

        rel_idx = max(0, self.virtual_offset - self._ram_window_start)
        self.visible_track_rows = self._ram_window_rows[rel_idx : rel_idx + cap]
        self._update_scrollbar_thumb(len(self.visible_track_rows))

    # --- Selection & Card Click Handlers ---

    def toggle_select_all_tracks(self):
        if self.view_mode == "ALBUMS":
            return
        if self.virtual_total_items > 0 and len(self.selected_track_ids) >= self.virtual_total_items:
            self.clear_all_selections()
        else:
            self.select_all_matching_tracks()

    def select_all_matching_tracks(self):
        query = self.search_var.get().strip()
        from_sql, where_sql, params = self._build_track_query_parts(query)
        rows = self._read_conn.execute(f"SELECT t.id {from_sql} {where_sql}", params).fetchall()
        for r in rows:
            self.selected_track_ids.add(r["id"])
        self._update_selected_counter()
        self._draw_track_canvas()

    def clear_all_selections(self):
        self.selected_track_ids.clear()
        self._update_selected_counter()
        self._draw_track_canvas()

    def _update_selected_counter(self):
        if not self._analysis_running:
            self._rebuild_hamburger_menu()

    # --- Dual-Deck DJ Audio Playback Controls ---
    def play_active_album(self):
        if not self.active_album_dir:
            return
        if not self.player.ready and HAS_PYGAME:
            try:
                pygame.mixer.init(frequency=MIXER_SR, size=-16, channels=2, buffer=2048)
                pygame.mixer.set_num_channels(4)
                self.player.decks[0]["channel"] = pygame.mixer.Channel(0)
                self.player.decks[1]["channel"] = pygame.mixer.Channel(1)
                self.player.ready = True
            except Exception as exc:
                self._set_progress(0.0, f"AUDIO ERROR // Mixer init failed: {exc}", accent=THEME["accent_red"])
                messagebox.showerror("Audio Mixer Error", f"Could not initialize audio playback:\n{exc}")
                return
        if not self.player.ready:
            self._set_progress(0.0, "AUDIO ERROR // pygame mixer unavailable.", accent=THEME["accent_red"])
            messagebox.showwarning("Audio Unavailable", "Pygame audio mixer is not available in this environment.")
            return

        norm_adir = os.path.normpath(self.active_album_dir)
        rows = self._read_conn.execute(
            f"""
            SELECT t.id, t.path, t.format, t.artist, t.album, t.title, t.duration, t.bpm, t.musical_key, t.camelot
            FROM tracks t
            WHERE (t.album_dir = ? OR LOWER(REPLACE(t.album_dir, '/', '\\')) = LOWER(REPLACE(?, '/', '\\')))
            ORDER BY {self._order_by_sql()}
            """,
            (self.active_album_dir, norm_adir),
        ).fetchall()
        q = [dict(r) for r in rows]
        if not q and self.visible_track_rows:
            q = [dict(r) for r in self.visible_track_rows]
        if q:
            self._set_progress(0.0, f"DECK // Loading album: {q[0].get('album') or Path(norm_adir).name}...", accent=THEME["accent_amber"])
            self.play_track_from_list(q, 0)
        else:
            self._set_progress(0.0, "ALBUM // No tracks found for this album.", accent=THEME["accent_amber"])
            messagebox.showinfo("No Tracks", "No indexed tracks were found for this album.")

    def play_track_from_list(
        self,
        queue_list: list,
        index: int,
        crossfade: bool = False,
        record_history: bool = True,
    ):
        if not queue_list or index < 0 or index >= len(queue_list):
            return

        if record_history and self.current_playing_track is not None:
            self.play_history.append(dict(self.current_playing_track))
            if len(self.play_history) > 200:
                self.play_history.pop(0)

        self.active_queue = list(queue_list)
        self.active_queue_index = index
        trk = dict(self.active_queue[index])
        self._load_single_track_onto_deck(trk, crossfade=crossfade)

    def _activate_decoded_track(
        self,
        trk: dict,
        raw_pcm: np.ndarray,
        pcm: np.ndarray,
        eff_dur: float,
        peaks: list[float],
        crossfade: bool,
    ):
        self._auto_xfade_triggered_for = None
        self.current_playing_track = trk
        self.played_track_ids_session.add(trk["id"])
        self._record_session_history_entry(trk)

        self.player.master_volume = self.vol_slider.get()
        self.player.load_and_play_pcm(
            trk["path"],
            raw_pcm_f32=raw_pcm,
            pcm_int16=pcm,
            duration_sec=eff_dur,
            crossfade=crossfade,
            start_sec=0.0,
        )
        self.current_waveform_peaks = peaks
        self._set_play_pause_icon("playing")
        self._sync_fullscreen_controls()
        self.now_title_lbl.configure(text=(trk.get('title') or 'UNTITLED').upper())
        cam = trk.get("camelot", "—")
        bpm = f"{trk['bpm']:.1f} BPM" if trk.get("bpm", 0) > 0 else "BPM —"
        blend_tag = " · Blending..." if self.player.is_crossfading else ""
        self._sync_now_playing_labels(trk)
        self.elapsed_lbl.configure(text="0:00")
        self.total_time_lbl.configure(text=format_duration(eff_dur))
        self._update_now_playing_cover(trk)
        self._draw_waveform_scrubber()

        if self.sort_col == "key_diff" and self.view_mode != "ALBUMS":
            self.reload_current_view(reset_offset=True)
        elif self.view_mode != "ALBUMS":
            self._draw_track_canvas()

        self._schedule_standby_prefetch()

    def _load_single_track_onto_deck(self, trk: dict, crossfade: bool = False):
        self._deck_load_seq += 1
        seq_id = self._deck_load_seq
        self._clear_standby_buffer()
        self._auto_xfade_triggered_for = None

        self.current_playing_track = trk
        self.played_track_ids_session.add(trk["id"])
        self._set_play_pause_icon("loading")
        self._sync_fullscreen_controls()
        self.now_title_lbl.configure(text=(trk.get('title') or 'UNTITLED').upper())
        if hasattr(self, 'transport_key_bpm_lbl') and self.transport_key_bpm_lbl.winfo_exists():
            self.transport_key_bpm_lbl.configure(text=self._format_now_playing_key_bpm(trk, suffix="Loading deck...")
        )
        self.current_waveform_peaks = []
        self._update_now_playing_cover(trk)
        self._draw_waveform_scrubber()

        if self.sort_col == "key_diff" and self.view_mode != "ALBUMS":
            self.reload_current_view(reset_offset=True)
        elif self.view_mode != "ALBUMS":
            self._draw_track_canvas()

        trim_silence = (self.play_mode in ("SHUFFLE", "HARMONIC")) or crossfade
        bass_db = 0.0
        mid_db = 0.0
        treble_db = 0.0

        def decode_worker():
            try:
                raw_pcm, pcm_i16, eff_dur, peaks = decode_audio_for_deck_readonly(
                    trk["path"],
                    trim_silence=trim_silence,
                    num_bins=WAVEFORM_BINS,
                    bass_db=bass_db,
                    mid_db=mid_db,
                    treble_db=treble_db,
                )
                self.after(
                    0,
                    lambda: self._on_deck_decoded(seq_id, trk, raw_pcm, pcm_i16, eff_dur, peaks, crossfade),
                )
            except Exception as exc:
                self.after(0, lambda err=exc: self._on_deck_decode_error(seq_id, err))

        threading.Thread(target=decode_worker, daemon=True).start()

    def _on_deck_decoded(
        self,
        seq_id: int,
        trk: dict,
        raw_pcm: np.ndarray,
        pcm_i16: np.ndarray,
        eff_dur: float,
        peaks: list[float],
        crossfade: bool,
    ):
        if seq_id != self._deck_load_seq:
            return
        self._activate_decoded_track(trk, raw_pcm, pcm_i16, eff_dur, peaks, crossfade)

    def _on_deck_decode_error(self, seq_id: int, err: Exception):
        if seq_id != self._deck_load_seq:
            return
        self._set_play_pause_icon("stopped")
        self._sync_fullscreen_controls()
        messagebox.showerror("Playback Error", f"Could not decode/play file:\n{err}")

    def toggle_play_pause(self):
        if not self.player.current_path and self.visible_track_rows:
            if self.play_mode in ("SHUFFLE", "HARMONIC"):
                conn = self.db.connect()
                try:
                    query = self.search_var.get().strip()
                    from_sql, where_sql, params = self._build_track_query_parts(query)
                    nxt = self._query_next_shuffle_candidate(
                        conn, from_sql, where_sql, params, {}, set(), harmonic=(self.play_mode == "HARMONIC")
                    )
                finally:
                    conn.close()
                if nxt:
                    self.play_track_from_list([nxt], 0, crossfade=False)
                    return
            self.play_track_from_list(self.visible_track_rows, 0)
            return
        self.player.toggle_pause()
        self._set_play_pause_icon("playing" if self.player.is_playing else "stopped")
        self._sync_fullscreen_controls()

    def stop_playback(self):
        self._deck_load_seq += 1
        self._clear_standby_buffer()
        self.player.stop()
        self.current_playing_track = None
        self.current_waveform_peaks = []
        self._auto_xfade_triggered_for = None
        self._set_play_pause_icon("stopped")
        self._sync_fullscreen_controls()
        self.now_title_lbl.configure(text="NO TRACK PLAYING")
        self.transport_key_bpm_lbl.configure(text="Load a track to see Key Diff & waveform")
        self._update_now_playing_cover(None)
        self.elapsed_lbl.configure(text="0:00")
        self.total_time_lbl.configure(text="0:00")
        self._draw_waveform_scrubber()
        if self.view_mode != "ALBUMS":
            self._draw_track_canvas()

    def play_next(self, manual_skip: bool = False, crossfade: bool | None = None):

        if getattr(self, "play_mode", "SEQ") == "SHUFFLE":
            cands = [item for item in (getattr(self, "_next_up_candidates", None) or []) if isinstance(item, dict)]
            if not cands:
                cands = self._build_random_shuffle_next_up_candidates(ref_trk=self.current_playing_track, limit=24)
            chosen_trk = cands.pop(0) if cands else None
            if chosen_trk:
                if self.current_playing_track:
                    self.play_history.append(self.current_playing_track)
                    if len(self.play_history) > 100:
                        self.play_history.pop(0)
                if chosen_trk.get("id") is not None:
                    self.played_track_ids_session.add(chosen_trk["id"])
                self.active_queue = [chosen_trk]
                self.active_queue_index = 0
                self._next_up_candidates = cands
                self._next_up_history = []
                should_blend = (getattr(self.player, 'crossfade_seconds', 0.0) > 0.5) and bool(True if crossfade is None else crossfade)
                self._load_single_track_onto_deck(chosen_trk, crossfade=should_blend)
                refreshed = self._build_random_shuffle_next_up_candidates(ref_trk=chosen_trk, limit=24)
                self._next_up_candidates = refreshed
                self._next_up_for_track_id = chosen_trk.get("id")
                self._render_next_up_candidate_label(refreshed[0] if refreshed else None)
                self._schedule_standby_prefetch()
                return
        blend_active = float(getattr(self.player, 'crossfade_seconds', 0.0) or 0.0) > 0.5
        should_crossfade = blend_active if crossfade is None else (bool(crossfade) and blend_active)
        if self.play_mode == "HARMONIC":
            if self._pick_queued_next_up_track() is None:
                self._ensure_harmonic_next_up_candidate()
            selected_cand = self._pick_queued_next_up_track()
            if isinstance(selected_cand, dict) and selected_cand.get("path"):
                trk_to_play = dict(selected_cand)
                self._next_up_candidates = [
                    c for c in (getattr(self, "_next_up_candidates", None) or [])
                    if not (isinstance(c, dict) and c.get("id") == trk_to_play.get("id"))
                ]
                self._next_up_history = []
                self.current_playing_track = trk_to_play
                self.active_queue = [trk_to_play]
                self.active_queue_index = 0
                self._auto_xfade_triggered_for = None
                if trk_to_play.get("id") is not None:
                    self.played_track_ids_session.add(trk_to_play["id"])

                standby = self._consume_standby_buffer()
                st_trk = standby.get("trk") if isinstance(standby, dict) else None
                matches_standby = (
                    isinstance(st_trk, dict)
                    and st_trk.get("path") == trk_to_play.get("path")
                    and (
                        st_trk.get("id") is None
                        or trk_to_play.get("id") is None
                        or st_trk.get("id") == trk_to_play.get("id")
                    )
                )
                if matches_standby and standby.get("raw_pcm") is not None and standby.get("pcm") is not None:
                    raw_f32 = standby["raw_pcm"]
                    pcm_i16 = standby["pcm"]
                    eff_dur = float(standby.get("dur") or 0.0)
                    peaks = standby.get("peaks") or []
                else:
                    raw_f32, pcm_i16, eff_dur, peaks = decode_audio_for_deck_readonly(
                        trk_to_play["path"],
                        trim_silence=True,
                        num_bins=WAVEFORM_BINS,
                    )

                self.current_waveform_peaks = peaks
                self.player.load_and_play_pcm(
                    trk_to_play["path"],
                    raw_f32,
                    pcm_i16,
                    eff_dur,
                    crossfade=should_crossfade,
                )
                self._set_play_pause_icon("playing")
                self._update_now_playing_cover(trk_to_play)
                self._refresh_next_up_matches(trk_to_play)
                self._draw_waveform_scrubber()
                self._schedule_standby_prefetch()
                return

        if self.active_queue and 0 <= self.active_queue_index + 1 < len(self.active_queue):
            seq_blend = (float(getattr(self.player, 'crossfade_seconds', 0.0) or 0.0) > 0.5) if crossfade is None else bool(crossfade)
            self.play_track_from_list(self.active_queue, self.active_queue_index + 1, crossfade=seq_blend)

    def play_prev(self):
        if self.play_history:
            prev_trk = self.play_history.pop()
            self.play_track_from_list([prev_trk], 0, crossfade=False, record_history=False)
            return
        if self.active_queue and self.active_queue_index - 1 >= 0:
            self.play_track_from_list(self.active_queue, self.active_queue_index - 1, crossfade=False, record_history=False)

    def toggle_sidebar_minimized(self):
        self._sidebar_minimized = not getattr(self, "_sidebar_minimized", False)
        if not hasattr(self, "sidebar") or not self.sidebar.winfo_exists():
            return
        grip_icons = self._get_two_line_handle_icons("vertical")
        if self._sidebar_minimized:
            if hasattr(self, "sidebar_full_body") and self.sidebar_full_body.winfo_ismapped():
                self.sidebar_full_body.grid_remove()
            self.sidebar.configure(width=self._sidebar_mini_width)
            self.sidebar.grid_configure(padx=(0, 4))
            if hasattr(self, "sidebar_toggle_btn"):
                self.sidebar_toggle_btn.configure(
                    text="",
                    image=grip_icons["idle"],
                    width=16,
                    fg_color="transparent",
                    hover=False,
                )
                self.sidebar_toggle_btn.place(relx=1.0, rely=0.5, x=-2, anchor="e")
                self.sidebar_toggle_btn.lift()
        else:
            self.sidebar.configure(width=self._sidebar_expanded_width)
            self.sidebar.grid_configure(padx=(0, 10))
            if hasattr(self, "sidebar_full_body") and not self.sidebar_full_body.winfo_ismapped():
                self.sidebar_full_body.grid()
            if hasattr(self, "sidebar_toggle_btn"):
                self.sidebar_toggle_btn.configure(
                    text="",
                    image=grip_icons["idle"],
                    width=16,
                    fg_color="transparent",
                    hover=False,
                )
                self.sidebar_toggle_btn.place(relx=1.0, rely=0.5, x=-2, anchor="e")
                self.sidebar_toggle_btn.lift()
        self.update_idletasks()
        if self.view_mode == "ALBUMS" and hasattr(self, "plex_canvas"):
            cols = self._grid_cols()
            self._layout_plex_canvas_cards(cols)
            self._render_plex_visible_thumbnails()
        elif self.view_mode != "ALBUMS" and hasattr(self, "track_canvas"):
            self._schedule_canvas_redraw()

    def toggle_player_minimized(self):
        self._player_minimized = not getattr(self, "_player_minimized", False)
        h_grip_icons = self._get_two_line_handle_icons("horizontal")
        if self._player_minimized:
            self.player_full_body.pack_forget()
            self.player_dock.configure(height=self._player_mini_height)
            self.player_toggle_size_btn.configure(
                text="",
                image=h_grip_icons["idle"],
                fg_color="transparent",
                hover_color=THEME["bg_card_hover"],
            )
            self.player_toggle_size_btn.place(relx=0.5, rely=0.0, y=2, anchor="n")
            self.player_toggle_size_btn.lift()
            if hasattr(self, "mini_restore_btn"):
                self.mini_restore_btn.configure(
                    text="",
                    image=h_grip_icons["idle"],
                    fg_color="transparent",
                    hover_color=THEME["bg_card_hover"],
                )
                self.mini_restore_btn.place(relx=0.5, rely=0.0, y=2, anchor="n")
                self.mini_restore_btn.lift()
            self.player_mini_bar.pack(side="left", fill="both", expand=True)
            self._sync_mini_player_bar()
        else:
            self.player_mini_bar.pack_forget()
            self.player_dock.configure(height=self._player_dock_height)
            self.player_toggle_size_btn.configure(
                text="",
                image=h_grip_icons["idle"],
                fg_color="transparent",
                hover_color=THEME["bg_card_hover"],
            )
            self.player_toggle_size_btn.place(relx=0.5, rely=0.0, y=2, anchor="n")
            self.player_toggle_size_btn.lift()
            self.player_full_body.pack(side="left", fill="both", expand=True)
            self.update_idletasks()
            self.after(20, self._draw_waveform_scrubber)

    def _sync_mini_player_bar(self):
        if not hasattr(self, "mini_track_lbl"):
            return
        trk = self.current_playing_track
        if trk:
            art = (trk.get("artist") or "").strip()
            tit = (trk.get("title") or "UNTITLED").strip()
            label = f"{art} — {tit}" if art else tit
        else:
            label = "NO TRACK PLAYING"
        self.mini_track_lbl.configure(text=label)

        is_playing_now = bool(self.player.current_path and self.player.is_playing and not self.player.is_paused)
        self.mini_play_pause_btn.configure(text="⏸" if is_playing_now else "▶")

        if self.player.current_path:
            pos_str = format_duration(self.player.get_position())
            dur_str = format_duration(self.player.duration)
            self.mini_time_lbl.configure(text=f"{pos_str} / {dur_str}")
        else:
            self.mini_time_lbl.configure(text="0:00 / 0:00")

    def _has_next_track_for_mode(self) -> bool:
        mode = getattr(self, "play_mode", "SEQ")
        if mode == "SEQ":
            q = getattr(self, "active_queue", None) or []
            idx = int(getattr(self, "active_queue_index", -1))
            return bool(q and 0 <= idx + 1 < len(q))
        if mode in ("SHUFFLE", "HARMONIC"):
            if self._pick_queued_next_up_track() is not None:
                return True
            try:
                cnt = self._read_conn.execute("SELECT COUNT(*) FROM tracks").fetchone()[0]
                return int(cnt or 0) > 1
            except Exception:
                return True
        return False

    def _ensure_harmonic_next_up_candidate(self):
        if getattr(self, "play_mode", "SEQ") != "HARMONIC":
            return
        if self._pick_queued_next_up_track() is not None:
            return
        ref_trk = self.current_playing_track or {}
        query = self.search_var.get().strip() if hasattr(self, "search_var") else ""
        from_sql, where_sql, params = self._build_track_query_parts(query)
        conn = self.db.connect()
        try:
            cand = self._query_next_shuffle_candidate(
                conn=conn,
                from_sql=from_sql,
                where_sql=where_sql,
                params=params,
                ref_trk=ref_trk,
                played_ids=set(self.played_track_ids_session),
                harmonic=True,
            )
            if cand is None:
                cand = self._query_next_shuffle_candidate(
                    conn=conn,
                    from_sql="FROM tracks t",
                    where_sql="",
                    params=[],
                    ref_trk=ref_trk,
                    played_ids=set(self.played_track_ids_session),
                    harmonic=False,
                )
        finally:
            conn.close()
        if isinstance(cand, dict) and cand.get("path"):
            self._next_up_candidates = [dict(cand)]
            self._next_up_for_track_id = (ref_trk or {}).get("id")
            self._render_next_up_candidate_label(cand)

    def _check_natural_track_end_auto_advance(self):
        player = getattr(self, "player", None)
        if player is None or not getattr(player, "ready", False):
            return
        cur_path = getattr(player, "current_path", None)
        if not cur_path:
            return
        if getattr(player, "is_paused", False):
            return
        if getattr(self, "_scan_running", False) or getattr(self, "_analysis_running", False):
            return

        load_key = (int(getattr(self, "_deck_load_seq", 0)), str(cur_path))
        if getattr(self, "_auto_advance_triggered_for", None) == load_key:
            return

        dur = float(getattr(player, "duration", 0.0) or 0.0)
        if dur <= 0.0:
            return
        pos = float(player.get_position() or 0.0)

        if getattr(self, "play_mode", "SEQ") == "HARMONIC" and self._pick_queued_next_up_track() is None:
            self._ensure_harmonic_next_up_candidate()

        has_next = self._has_next_track_for_mode()
        if not has_next:
            return

        xfade_sec = float(getattr(player, "crossfade_seconds", 0.0) or 0.0)
        blend_active = (xfade_sec > 0.5) and not getattr(player, "is_crossfading", False)
        lead_in = min(xfade_sec, max(0.25, dur * 0.45)) if blend_active else 0.05

        channel_stopped = False
        try:
            active_deck = player.decks[player.active_deck_idx]
            ch = active_deck.get("channel")
            if ch is not None and pos >= max(0.5, dur - max(1.0, xfade_sec + 0.5)) and not ch.get_busy():
                channel_stopped = True
        except Exception:
            channel_stopped = False

        reached_trigger = (pos >= max(0.0, dur - lead_in)) or channel_stopped or (not getattr(player, "is_playing", False) and pos >= max(0.2, dur - 0.5))
        if reached_trigger:
            self._auto_advance_triggered_for = load_key
            self.play_next(manual_skip=False, crossfade=blend_active)

    def _poll_playback_ui(self):
        try:
            if getattr(self, "player", None) is not None and getattr(self.player, "ready", False):
                self.player.update_crossfade()
                self._check_natural_track_end_auto_advance()

                cur_path = getattr(self.player, "current_path", None)
                dur = float(getattr(self.player, "duration", 0.0) or 0.0)
                pos = float(self.player.get_position() or 0.0) if cur_path else 0.0

                if cur_path and dur > 0.0:
                    pos = min(pos, dur)
                    el_txt = format_duration(pos)
                    tot_txt = format_duration(dur)
                    rem_txt = f"-{format_duration(max(0.0, dur - pos))}"
                    mini_txt = f"{el_txt} / {tot_txt}"

                    last_times = getattr(self, "_last_poll_time_texts", None)
                    if last_times != (el_txt, tot_txt, rem_txt, mini_txt):
                        self._last_poll_time_texts = (el_txt, tot_txt, rem_txt, mini_txt)
                        if hasattr(self, "elapsed_lbl") and self.elapsed_lbl.winfo_exists():
                            self.elapsed_lbl.configure(text=el_txt)
                        if hasattr(self, "total_time_lbl") and self.total_time_lbl.winfo_exists():
                            self.total_time_lbl.configure(text=tot_txt)
                        if hasattr(self, "mini_time_lbl") and self.mini_time_lbl.winfo_exists():
                            self.mini_time_lbl.configure(text=mini_txt)
                        if hasattr(self, "fs_elapsed_lbl") and self.fs_elapsed_lbl.winfo_exists():
                            self.fs_elapsed_lbl.configure(text=el_txt)
                        if hasattr(self, "fs_total_time_lbl") and self.fs_total_time_lbl.winfo_exists():
                            self.fs_total_time_lbl.configure(text=rem_txt)

                    desired_pp = "playing" if (
                        getattr(self.player, "is_playing", False)
                        and not getattr(self.player, "is_paused", False)
                    ) else "stopped"
                    if getattr(self, "_last_poll_pp_state", None) != desired_pp:
                        self._last_poll_pp_state = desired_pp
                        self._set_play_pause_icon(desired_pp)

                    self._draw_waveform_scrubber()
                    if getattr(self, "is_now_playing_fullscreen", False):
                        self._draw_fs_waveform_scrubber()
        except Exception:
            pass
        finally:
            try:
                if self.winfo_exists():
                    self.after(80, self._poll_playback_ui)
            except Exception:
                pass

class FirstRunSetupDialog(ctk.CTkToplevel):
    """Built-in first-run modal prompt offering Recommended Settings vs. Manual Cache Folder selection."""

    def __init__(self, master=None):
        super().__init__(master)
        self.title("Rocky Fotesen // Crate Digger — First-Time Setup")
        self.geometry("620x250")
        self.minsize(540, 230)
        self.resizable(False, False)

        self.selected_dir: str | None = None
        self.recommended_dir: str = os.path.normpath(os.path.join(DEFAULT_CACHE_DIR, "Cache"))

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkLabel(
            self,
            text="First-Run Cache & Database Setup",
            font=ctk.CTkFont(size=19, weight="bold"),
            anchor="w",
        )
        header.grid(row=0, column=0, padx=22, pady=(18, 6), sticky="ew")

        body = ctk.CTkFrame(self)
        body.grid(row=1, column=0, padx=22, pady=6, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)

        desc = ctk.CTkLabel(
            body,
            text=(
                "Crate Digger stores your SQLite library index, cover thumbnails, and waveform caches locally. "
                "Choose Recommended Settings to launch right away, or pick a custom folder."
            ),
            justify="left",
            anchor="w",
            wraplength=540,
        )
        desc.grid(row=0, column=0, padx=14, pady=(12, 6), sticky="w")

        rec_lbl = ctk.CTkLabel(
            body,
            text=f"Recommended folder: {self.recommended_dir}",
            font=ctk.CTkFont(size=12),
            text_color="#9BA7CC",
            justify="left",
            anchor="w",
            wraplength=540,
        )
        rec_lbl.grid(row=1, column=0, padx=14, pady=(0, 6), sticky="w")

        self.error_label = ctk.CTkLabel(
            body,
            text="",
            text_color="#E5534B",
            anchor="w",
            wraplength=540,
        )
        self.error_label.grid(row=2, column=0, padx=14, pady=(0, 8), sticky="w")

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=2, column=0, padx=22, pady=(8, 18), sticky="ew")

        manual_btn = ctk.CTkButton(
            footer,
            text="Manually Select Cache Folder...",
            fg_color="transparent",
            border_width=1,
            height=36,
            command=self._on_manual_select,
        )
        manual_btn.pack(side="left")

        recommended_btn = ctk.CTkButton(
            footer,
            text="Use Recommended Settings",
            height=36,
            command=self._on_use_recommended,
        )
        recommended_btn.pack(side="right")

        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        w = self.winfo_width()
        h = self.winfo_height()
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.grab_set()
        self.focus_force()

    def _on_use_recommended(self) -> None:
        ok, resolved, err = _validate_and_prepare_cache_dir(self.recommended_dir)
        if not ok or not resolved:
            self.error_label.configure(text=err)
            return
        self.selected_dir = resolved
        self.grab_release()
        self.destroy()

    def _on_manual_select(self) -> None:
        initial = DEFAULT_CACHE_DIR if os.path.isdir(DEFAULT_CACHE_DIR) else os.path.expanduser("~")
        chosen = filedialog.askdirectory(
            parent=self,
            title="Select Cache Folder for Crate Digger",
            initialdir=initial,
        )
        if not chosen:
            return
        ok, resolved, err = _validate_and_prepare_cache_dir(chosen)
        if not ok or not resolved:
            self.error_label.configure(text=err)
            return
        self.selected_dir = resolved
        self.grab_release()
        self.destroy()

    def _on_close(self) -> None:
        if messagebox.askyesno(
            "Exit Crate Digger?",
            "No cache folder has been selected yet. Exit the application?",
            parent=self,
        ):
            self.selected_dir = None
            self.grab_release()
            self.destroy()


def _ensure_first_run_cache_dir() -> str | None:
    existing = _get_saved_cache_dir_or_none()
    if existing is not None:
        return existing

    root = ctk.CTk()
    root.withdraw()
    dlg = FirstRunSetupDialog(master=root)
    root.wait_window(dlg)
    chosen = dlg.selected_dir
    root.destroy()

    if chosen is not None:
        _save_configured_cache_dir(chosen)
    return chosen


if __name__ == "__main__":
    selected_cache_dir = _ensure_first_run_cache_dir()
    if not selected_cache_dir:
        raise SystemExit(0)
    _apply_cache_paths(selected_cache_dir)
    app = CrateDiggerApp()
    app.mainloop()
