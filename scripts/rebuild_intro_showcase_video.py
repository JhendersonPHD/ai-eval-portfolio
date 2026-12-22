#!/usr/bin/env python3
"""Deterministic rebuild of the 90-second portfolio intro showcase video (Directive A).

Target asset: ``site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4`` (1920x1080,
H.264 yuv420p, 24 fps, +faststart, stereo AAC narration).

Rebuild contract (PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md, Directive A):

  * The UNTOUCHED original is archived at ``media/archive/PORTFOLIO-INTRO-VIDEO-2026-12-10.orig.mp4``
    (never deleted, never overwritten; md5-pinned to the 2026-12-10 master).
  * Jonathon stays on-camera ONLY in the opening ``0.0s - 6.5s`` presenter frames,
    which are re-used VERBATIM from the archived original (same h264 source, so the
    decoded frames are bit-comparable).
  * The FULL synced AAC narration track is muxed (``-c:a copy``) across the whole
    ~96.7s runtime, so audio continuity is byte-identical to the original.
  * A ~0.5s crossfade (xfade) hands off into five animated visual chapters
    (6.5s - 96.7s): ecosystem/compliance, kinetic real-chart walkthrough,
    hero production metrics, eval-monitor-studio tour, closing CTA.
  * Posters ``PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp`` / ``.jpg`` are refreshed
    from a frame inside Chapter 3 (hero metrics).

Everything is deterministic: fixed geometry, fixed frame indices, no clock reads in
frame math, no randomness. Re-running the builder reproduces the same video bytes
for a given ffmpeg/libx264 build.

Timing law (24 fps, crossfade L = 0.5s = 12 frames):

    intro   156f (6.5s)      ch1 384f (16.0s)     ch2 492f (20.5s)
    ch3     540f (22.5s)     ch4 492f (20.5s)     ch5 317f (13.208333s)
    sum     2381f - 5*12f overlap = 2321f = 96.708333s  (== source duration)

    xfade offsets (s): 6.0, 21.5, 41.5, 63.5, 83.5
    => each chapter is FULLY visible from the spec boundary: 6.5 / 22.0 / 42.0 / 64.0 / 84.0s

Usage:
    python3 scripts/rebuild_intro_showcase_video.py            # archive + build + poster + verify
    python3 scripts/rebuild_intro_showcase_video.py --verify-only
    python3 scripts/rebuild_intro_showcase_video.py --json     # machine-readable summary
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- constants

FPS = 24
W, H = 1920, 1080
XFADE_S = 0.5
XFADE_F = int(XFADE_S * FPS)          # 12
INTRO_S = 6.5
INTRO_F = int(INTRO_S * FPS)          # 156
N_CHAPTERS = 5
TOTAL_OUT_F = 2321                    # == 96.708333s, pinned by the source audio
TARGET_DURATION_S = TOTAL_OUT_F / FPS

# Spec chapter windows are the FULL-VISIBILITY starts of each chapter.
CHAPTER_FRAMES = [384, 492, 540, 492]  # ch1..ch4; ch5 derived so the total is exact
FULL_VIS_STARTS_S = [6.5, 22.0, 42.0, 64.0, 84.0]

ARCHIVE_REL = Path("media/archive/PORTFOLIO-INTRO-VIDEO-2026-12-10.orig.mp4")
MASTER_REL = Path("site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4")
POSTER_WEBP_REL = Path("site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp")
POSTER_JPG_REL = Path("site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg")
INDEX_REL = Path("site/index.html")
STUDIO_REL = Path("site/eval-monitor-studio.html")
POSTER_FRAME_S = 52.0                 # mid Chapter 3 (hero metrics)

ORIG_MD5 = "af274ea20839e2a9f970051291822ea9"   # untouched 2026-12-10 master

CHARTS_REL = Path("site/media/charts")
CHART_PLAN: List[Dict[str, str]] = [
    {
        "path": str(CHARTS_REL / "jepa-world-model-eval/chart_jepa_vs_recon.png"),
        "kicker": "01 · JEPA WORLD-MODEL EVAL",
        "caption": "Latent-prediction eval: JEPA world model vs reconstruction baseline",
        "chip": "JEPA vs reconstruction",
    },
    {
        "path": str(CHARTS_REL / "guardrail-injection-precision-recall/roc_pr_chart.png"),
        "kicker": "02 · ADVERSARIAL GUARDRAIL EVAL",
        "caption": "Prompt-injection guardrail: precision / recall ROC-PR tradeoff",
        "chip": "100% injection recall",
    },
    {
        "path": str(CHARTS_REL / "moe-kv-slo-eval/charts/chart_concurrency_curve.png"),
        "kicker": "03 · MoE / KV-CACHE SLO",
        "caption": "MoE + KV-cache serving: latency SLO vs concurrency tradeoff",
        "chip": "SLO tradeoff curve",
    },
    {
        "path": str(CHARTS_REL / "coding-rl-eval/charts/reward_hacking_vs_verifier_tier.png"),
        "kicker": "04 · CODING RL EVAL",
        "caption": "Coding RL: verifiable rewards vs reward hacking by verifier tier",
        "chip": "Verifiable rewards",
    },
]

METRIC_BLOCKS: List[Dict[str, object]] = [
    {
        "kicker": "CS 16 · COMPUTER-USE GROUNDING",
        "title": "Set-of-Marks grounding accuracy",
        "value_fmt": "{:.1f}%",
        "value_to": 98.3,
        "bars": [("before", 44.2, "muted"), ("after", 98.3, "emerald")],
        "tag": "+54.1 pts on the published harness",
        "accent": "#3ddc97",
    },
    {
        "kicker": "CS 24 · VOICE TTFA",
        "title": "Time-to-first-audio, streaming voice",
        "value_fmt": "{:.1f}×",
        "value_to": 19.5,
        "bars": [("baseline", 2700, "muted", "2.7 s"), ("streaming", 144, "cyan", "144 ms")],
        "tag": "Up to 19.5× faster (site headline)",
        "accent": "#4cc9f0",
    },
    {
        "kicker": "ADVERSARIAL PROMPT INJECTION",
        "title": "Injection-guardrail recall",
        "value_fmt": "{:.0f}%",
        "value_to": 100.0,
        "gauge": True,
        "tag": "100% recall on the adversarial set",
        "accent": "#3ddc97",
    },
    {
        "kicker": "WCAG A11Y",
        "title": "Accessibility defects, desktop + mobile",
        "value_fmt": "{:.0f}",
        "value_to": 0.0,
        "value_from": 184.0,
        "bars": [("defects before", 184, "amber"), ("defects after", 0, "emerald")],
        "tag": "184 → 0 defects (a11y audit receipts)",
        "accent": "#f7b955",
    },
]

RECEIPT_LINES = [
    "$ pytest tools/ -q                 → 4408 passed, 0 failed",
    "$ python3 validate_eval_runs.py    → 14/14 byte-exact offline harnesses",
    "0 client API keys · every number traces to a committed artifact",
    "otel-genai trace audit: spans replayed from committed JSON, offline",
]

# palette (matches scripts/generate_project_overview_videos.py house style)
BG_TOP = (7, 9, 14)          # #07090e obsidian
BG_BOTTOM = (13, 20, 32)
GRID = (150, 176, 215, 15)   # rgba(150,176,215,.06) @ 64px
TEXT = (238, 242, 248)       # #eef2f8
MUTED = (139, 152, 173)
DIM = (90, 102, 122)
AMBER = (247, 185, 85)       # #f7b955
EMERALD = (61, 220, 151)     # #3ddc97
CYAN = (76, 201, 240)        # #4cc9f0
PANEL = (19, 27, 42)
LINE = (35, 48, 71)

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
_FONTS: Dict[Tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    key = (kind, size)
    if key not in _FONTS:
        name = {
            "sans": "DejaVuSans.ttf",
            "bold": "DejaVuSans-Bold.ttf",
            "mono": "DejaVuSansMono.ttf",
            "monob": "DejaVuSansMono-Bold.ttf",
        }[kind]
        _FONTS[key] = ImageFont.truetype(str(FONT_DIR / name), size)
    return _FONTS[key]


def ease(x: float) -> float:
    """Cubic ease-in-out on [0,1]."""
    x = min(1.0, max(0.0, x))
    return 4 * x * x * x if x < 0.5 else 1 - ((-2 * x + 2) ** 3) / 2


def clamp01(x: float) -> float:
    return min(1.0, max(0.0, x))


def md5_of(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- timing law

def chapter_frames() -> List[int]:
    frames = list(CHAPTER_FRAMES)
    ch5 = TOTAL_OUT_F + N_CHAPTERS * XFADE_F - INTRO_F - sum(frames)
    assert ch5 > 0, "chapter plan does not close"
    frames.append(ch5)
    return frames


def xfade_offsets_s() -> List[float]:
    offs: List[float] = []
    acc = INTRO_F / FPS
    for f in chapter_frames():
        offs.append(round(acc - XFADE_S, 6))
        acc = acc + f / FPS - XFADE_S
    return offs


def full_visibility_starts_s() -> List[float]:
    """Each chapter becomes fully visible exactly at its spec boundary."""
    out = []
    for i, o in enumerate(xfade_offsets_s()):
        out.append(round(o + XFADE_S, 6))
    return out


# ---------------------------------------------------------------- background

_BG_CACHE: Dict[str, Image.Image] = {}


def make_background(accent: Tuple[int, int, int]) -> Image.Image:
    key = str(accent)
    if key in _BG_CACHE:
        return _BG_CACHE[key]
    base = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(base)
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    # 64px grid (house style)
    for x in range(0, W + 1, 64):
        d.line([(x, 0), (x, H)], fill=GRID, width=1)
    for y in range(0, H + 1, 64):
        d.line([(0, y), (W, y)], fill=GRID, width=1)
    # accent corner glow
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W - 900, -420, W + 420, 540], fill=accent + (34,))
    gd.ellipse([-380, H - 560, 520, H + 340], fill=accent + (20,))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    base = Image.alpha_composite(base.convert("RGBA"), glow).convert("RGB")
    # vignette
    vig = Image.new("L", (W, H), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-500, -350, W + 500, H + 350], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(220))
    dark = Image.new("RGB", (W, H), (4, 6, 10))
    base = Image.composite(base, dark, vig.point(lambda p: int(255 - (255 - p) * 0.55)))
    _BG_CACHE[key] = base
    return base


def parse_hex(h: str) -> Tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# ---------------------------------------------------------------- chrome

def draw_chrome(
    img: Image.Image,
    chapter_idx: int,
    chapter_progress: float,
    overall_progress: float,
) -> None:
    d = ImageDraw.Draw(img)
    d.text((56, 40), "JH · AI EVALUATION PORTFOLIO", font=font("monob", 22), fill=MUTED)
    tag = f"CH {chapter_idx + 1}/5"
    tw = d.textlength(tag, font=font("monob", 22))
    d.text((W - 56 - tw, 40), tag, font=font("monob", 22), fill=MUTED)
    d.line([(56, 84), (W - 56, 84)], fill=LINE, width=1)
    # bottom progress: per-chapter amber fill + overall rail
    y = H - 44
    d.line([(56, y), (W - 56, y)], fill=LINE, width=3)
    xw = W - 112
    d.line([(56, y), (56 + int(xw * chapter_progress), y)], fill=AMBER, width=3)
    d.line([(56, y + 8), (56 + int(xw * overall_progress), y + 8)], fill=CYAN, width=2)


def reveal_text(
    d: ImageDraw.Draw,
    xy: Tuple[int, int],
    text: str,
    f: ImageFont.FreeTypeFont,
    fill,
    progress: float,
    center_x: Optional[int] = None,
) -> None:
    """Staggered word reveal: words appear as progress crosses their slot."""
    words = text.split(" ")
    n = len(words)
    shown: List[str] = []
    for i, w in enumerate(words):
        slot = (i + 1) / n
        if progress >= slot * 0.85:
            shown.append(w)
        else:
            break
    s = " ".join(shown)
    if not s:
        return
    if center_x is not None:
        tw = d.textlength(s, font=f)
        x = center_x - int(tw / 2)
        d.text((x, xy[1]), s, font=f, fill=fill)
    else:
        d.text(xy, s, font=f, fill=fill)


def animated_bar(
    d: ImageDraw.Draw,
    x: int,
    y: int,
    w: int,
    h: int,
    frac: float,
    color,
    track=LINE,
) -> None:
    d.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=track)
    fw = int(w * clamp01(frac))
    if fw > h:
        d.rounded_rectangle([x, y, x + fw, y + h], radius=h // 2, fill=color)


def count_text(value: float, fmt: str) -> str:
    return fmt.format(value)


# ---------------------------------------------------------------- chapter 1

def render_ch1(fi: int, nf: int) -> Image.Image:
    t = fi / nf
    img = make_background(AMBER).copy()
    d = ImageDraw.Draw(img)

    # Phase A (0..0.25): title cards
    a = clamp01(t / 0.25)
    a *= 1.0 - clamp01((t - 0.25) / 0.06)  # title cards crossfade out as the grid phase enters
    kicker_a = ease(clamp01(a / 0.4))
    reveal_text(d, (0, 200), "CHAPTER 01 · PHD RIGOR & COMPLIANCE", font("monob", 30),
                AMBER, kicker_a, center_x=W // 2)
    head_a = ease(clamp01((a - 0.15) / 0.5))
    if head_a > 0:
        f = font("bold", 76)
        tw = d.textlength("Measured like a PhD.", font=f)
        d.text(((W - tw) // 2, 280), "Measured like a PhD.", font=f,
               fill=TEXT if head_a > 0.5 else tuple(int(TEXT[i] * head_a) for i in range(3)))
        tw2 = d.textlength("Delivered like production.", font=f)
        d.text(((W - tw2) // 2, 380), "Delivered like production.", font=f,
               fill=AMBER if head_a > 0.6 else tuple(int(AMBER[i] * head_a) for i in range(3)))
    sub_a = ease(clamp01((a - 0.45) / 0.5))
    if sub_a > 0:
        f = font("sans", 34)
        s = "8 years Associate Director of Research — federal/state grant compliance reporting"
        tw = d.textlength(s, font=f)
        c = tuple(int(MUTED[i] + (TEXT[i] - MUTED[i]) * sub_a) for i in range(3))
        d.text(((W - tw) // 2, 500), s, font=f, fill=c)

    # Phase B (0.25..0.75): 36-tile ecosystem grid + counters
    b = clamp01((t - 0.25) / 0.5)
    lit = int(36 * ease(b))
    gx, gy, ts, gap = 240, 290, 88, 12
    for i in range(36):
        col, row = i % 6, i // 6
        x = gx + col * (ts + gap)
        y = gy + row * (ts + gap)
        if i < lit:
            age = clamp01((b - (i / 36) * 0.85) / 0.12)
            acc = EMERALD if i % 5 else AMBER
            c = tuple(int(PANEL[k] + (acc[k] - PANEL[k]) * (0.16 + 0.5 * age)) for k in range(3))
            d.rounded_rectangle([x, y, x + ts, y + ts], radius=14, fill=c,
                                outline=acc if age > 0.5 else LINE, width=2)
            lbl = f"CS{i + 1:02d}"
            lw = d.textlength(lbl, font=font("mono", 18))
            d.text((x + (ts - lw) // 2, y + ts // 2 - 10), lbl, font=font("mono", 18),
                   fill=TEXT if age > 0.5 else DIM)
        else:
            d.rounded_rectangle([x, y, x + ts, y + ts], radius=14, outline=LINE, width=1)

    # counters (right column)
    cx = 980
    stats = [
        (lit, "{:.0f}", "/ 36", "documented case studies", EMERALD),
        (int(round(14 * ease(clamp01((b - 0.2) / 0.6)))), "/ 14", "", "reproducible harnesses", CYAN),
        (0, "{:.0f}", "", "client API keys — offline", AMBER),
        (int(round(498 * ease(clamp01((b - 0.35) / 0.6)))), "", "", "offline checks in-repo", MUTED),
    ]
    for i, (val, fmt, suf, label, color) in enumerate(stats):
        y = 320 + i * 150
        d.rounded_rectangle([cx - 30, y - 20, W - 80, y + 105], radius=16, fill=PANEL, outline=LINE)
        d.text((cx, y), count_text(val, fmt) + suf, font=font("monob", 56), fill=color)
        d.text((cx, y + 70), label, font=font("sans", 24), fill=MUTED)

    # Phase C (0.75..1): hold + pulse
    cph = clamp01((t - 0.75) / 0.25)
    pulse = 0.5 + 0.5 * (fi % 24) / 24.0
    if cph > 0:
        d.rounded_rectangle([56, H - 160, W - 56, H - 90], radius=14,
                            outline=tuple(int(AMBER[k] * (0.4 + 0.6 * pulse)) for k in range(3)),
                            width=2)
        s = "Zero client API keys · 14/14 byte-exact harnesses · every number committed"
        f = font("monob", 28)
        tw = d.textlength(s, font=f)
        d.text(((W - tw) // 2, H - 140), s, font=f, fill=TEXT)

    draw_chrome(img, 0, t, 0.0672 + 0.1603 * t)
    return img


# ---------------------------------------------------------------- chapter 2

_chart_cache: Dict[str, Image.Image] = {}
_PANEL_W, _PANEL_H = 1240, 700


def load_chart(rel: str) -> Image.Image:
    if rel not in _chart_cache:
        im = Image.open(REPO / rel).convert("RGB")
        im.thumbnail((_PANEL_W, _PANEL_H), Image.LANCZOS)
        _chart_cache[rel] = im
    return _chart_cache[rel]


def render_ch2(fi: int, nf: int) -> Image.Image:
    t = fi / nf
    img = make_background(CYAN).copy()
    d = ImageDraw.Draw(img)
    n = len(CHART_PLAN)
    seg = 1.0 / n
    ci = min(n - 1, int(t / seg))
    st = (t - ci * seg) / seg           # 0..1 within chart
    plan = CHART_PLAN[ci]

    enter = ease(clamp01(st / 0.12))
    zoom = 1.0 + 0.045 * ease(clamp01((st - 0.1) / 0.9))

    chart = load_chart(plan["path"])
    cw, chh = chart.size
    # Ken Burns: crop a shrinking center window, rescale PRESERVING the chart aspect
    scale = min(_PANEL_W / cw, _PANEL_H / chh)
    dw, dh = max(2, int(cw * scale)), max(2, int(chh * scale))
    crop_w, crop_h = cw / zoom, chh / zoom
    x0 = (cw - crop_w) / 2
    y0 = (chh - crop_h) / 2
    vis = chart.crop((round(x0), round(y0),
                      round(x0 + crop_w), round(y0 + crop_h))).resize((dw, dh), Image.BILINEAR)

    px = (W - _PANEL_W) // 2
    py = 170 + int((1 - enter) * 60)
    # panel frame
    d.rounded_rectangle([px - 24, py - 24, px + _PANEL_W + 24, py + _PANEL_H + 24],
                        radius=20, fill=PANEL, outline=LINE, width=2)
    if enter > 0.02:
        img.paste(vis, (px + (_PANEL_W - dw) // 2, py + (_PANEL_H - dh) // 2))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([px - 24, py - 24, px + _PANEL_W + 24, py + _PANEL_H + 24],
                            radius=20, outline=CYAN if enter > 0.6 else LINE, width=2)

    # caption plate
    cap_a = ease(clamp01((st - 0.08) / 0.15))
    if cap_a > 0:
        d.rounded_rectangle([56, H - 180, W - 56, H - 64], radius=16, fill=PANEL,
                            outline=LINE)
        d.text((96, H - 166), plan["kicker"], font=font("monob", 26), fill=CYAN)
        f = font("sans", 32)
        d.text((96, H - 128), plan["caption"], font=f, fill=TEXT)
        chip = plan["chip"]
        chw = d.textlength(chip, font=font("monob", 26))
        d.rounded_rectangle([W - 96 - chw - 40, H - 172, W - 96, H - 128], radius=12,
                            outline=EMERALD, width=2)
        d.text((W - 96 - chw - 20, H - 166), chip, font=font("monob", 26), fill=EMERALD)
    # header
    d.text((56, 100), "CHAPTER 02 · KINETIC CHART WALKTHROUGH — REAL RENDERED ARTIFACTS",
           font=font("monob", 28), fill=MUTED)

    draw_chrome(img, 1, t, 0.2275 + 0.2068 * t)
    return img


# ---------------------------------------------------------------- chapter 3

def render_ch3(fi: int, nf: int) -> Image.Image:
    t = fi / nf
    img = make_background(EMERALD).copy()
    d = ImageDraw.Draw(img)
    n = len(METRIC_BLOCKS)
    seg = 1.0 / n
    bi = min(n - 1, int(t / seg))
    st = (t - bi * seg) / seg
    blk = METRIC_BLOCKS[bi]
    accent = parse_hex(str(blk["accent"]))

    enter = ease(clamp01(st / 0.15))
    grow = ease(clamp01((st - 0.1) / 0.55))

    d.text((56, 110), "CHAPTER 03 · HERO PRODUCTION METRICS", font=font("monob", 28), fill=MUTED)
    d.text((56, 170), str(blk["kicker"]), font=font("monob", 34), fill=accent)
    d.text((56, 230), str(blk["title"]), font=font("bold", 56), fill=TEXT)

    # big number
    vfrom = float(blk.get("value_from", 0.0))
    vto = float(blk["value_to"])
    val = vfrom + (vto - vfrom) * grow
    fmt = str(blk["value_fmt"])
    big = count_text(val, fmt)
    d.text((56, 360), big, font=font("monob", 150), fill=accent)

    if blk.get("gauge"):
        # ring gauge to 100%
        cxr, cyr, r = W - 460, 560, 210
        d.ellipse([cxr - r, cyr - r, cxr + r, cyr + r], outline=LINE, width=26)
        bbox = [cxr - r, cyr - r, cxr + r, cyr + r]
        d.arc(bbox, start=-90, end=-90 + 360 * grow, fill=EMERALD, width=26)
        lw = d.textlength(f"{int(round(100 * grow))}%", font=font("monob", 84))
        d.text((cxr - lw // 2, cyr - 42), f"{int(round(100 * grow))}%", font=font("monob", 84),
               fill=EMERALD)
    else:
        # animated comparison bars
        bx, bw, bh = 700, 760, 64
        for i, bar in enumerate(blk["bars"]):  # type: ignore[arg-type]
            label, raw, color = bar[0], float(bar[1]), bar[2]
            disp = bar[3] if len(bar) > 3 else None
            y = 400 + i * 150
            col = {"muted": DIM, "amber": AMBER, "emerald": EMERALD, "cyan": CYAN}[color]
            frac = (raw / 98.3) if bi == 0 else (raw / max(float(b[1]) for b in blk["bars"]))  # type: ignore[union-attr]
            d.text((bx, y - 40), label.upper(), font=font("monob", 26), fill=MUTED)
            animated_bar(d, bx, y, bw, bh, frac * grow, col)
            vtxt = disp if disp else (f"{raw:.1f}%" if bi == 0 else f"{raw:.0f}")
            d.text((bx + bw + 30, y + 6), vtxt, font=font("monob", 44), fill=col)

    tag_a = ease(clamp01((st - 0.5) / 0.2))
    if tag_a > 0:
        d.rounded_rectangle([56, H - 220, 56 + int(1100 * tag_a), H - 130], radius=14,
                            outline=accent, width=2)
        if tag_a > 0.6:
            d.text((96, H - 196), str(blk["tag"]), font=font("monob", 30), fill=TEXT)

    draw_chrome(img, 2, t, 0.4343 + 0.2275 * t)
    return img


# ---------------------------------------------------------------- chapter 4

def studio_screenshots(tmpdir: Path) -> Tuple[Optional[Path], Optional[Path]]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None, None
    url = (REPO / STUDIO_REL).as_uri()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": W, "height": H})
            pg.goto(url)
            pg.wait_for_timeout(1500)
            dark = tmpdir / "studio-dark.png"
            pg.screenshot(path=str(dark))
            light: Optional[Path] = None
            btn = pg.query_selector("#tab-theme-tavern")
            if btn is not None:
                btn.click()
                pg.wait_for_timeout(900)
                light = tmpdir / "studio-light.png"
                pg.screenshot(path=str(light))
            b.close()
            return dark, light
    except Exception:
        return None, None


SHOT_W, SHOT_H = 1180, 664
_STUDIO_CACHE: Dict[Path, Image.Image] = {}


def _studio_cached(p: Path) -> Image.Image:
    """Resize each studio screenshot ONCE and reuse it across ch4 frames."""
    if p not in _STUDIO_CACHE:
        _STUDIO_CACHE[p] = Image.open(p).convert("RGB").resize((SHOT_W, SHOT_H), Image.LANCZOS)
    return _STUDIO_CACHE[p]


def render_ch4(fi: int, nf: int, shots: Tuple[Optional[Path], Optional[Path]]) -> Image.Image:
    t = fi / nf
    img = make_background(CYAN).copy()
    d = ImageDraw.Draw(img)
    dark_p, light_p = shots

    d.text((56, 110), "CHAPTER 04 · EVAL MONITOR STUDIO — LIVE PAGE, OFFLINE",
           font=font("monob", 28), fill=MUTED)

    shot = None
    label = ""
    if t < 0.42 and dark_p is not None:
        shot, label = dark_p, "eval-monitor-studio.html · Executive NOC theme"
        st = clamp01(t / 0.42)
    elif t < 0.66 and light_p is not None:
        shot, label = light_p, "theme switch verified offline · RPG Tavern Quest"
        st = clamp01((t - 0.42) / 0.24)
    elif t < 0.66:
        st = clamp01((t - 0.42) / 0.24)
        label = "theme switch verified offline"
    else:
        st = 1.0

    if shot is not None and st > 0.01:
        enter = ease(clamp01(st / 0.35))
        sw, sh = SHOT_W, SHOT_H
        sx = (W - sw) // 2
        sy = 180 + int((1 - enter) * 70)
        scrim = _studio_cached(shot)
        img.paste(scrim, (sx, sy))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([sx - 16, sy - 16, sx + sw + 16, sy + sh + 16], radius=18,
                            outline=CYAN if enter > 0.7 else LINE, width=3)
        d.text((sx, sy + sh + 30), label, font=font("monob", 26), fill=CYAN)
    else:
        # receipts panel (phase C, or fallback when playwright is unavailable)
        st = clamp01((t - 0.6) / 0.2) if dark_p is not None else clamp01(t / 0.3)
        n_show = int(len(RECEIPT_LINES) * ease(st))
        px, py = 260, 220
        d.rounded_rectangle([px, py, W - px, py + 620], radius=20, fill=(9, 13, 20),
                            outline=LINE, width=2)
        d.rounded_rectangle([px, py, W - px, py + 64], radius=20, fill=PANEL)
        d.text((px + 36, py + 16), "offline harness receipts — committed artifacts, zero CDN",
               font=font("monob", 26), fill=EMERALD)
        for i in range(min(n_show, len(RECEIPT_LINES))):
            y = py + 110 + i * 110
            d.text((px + 44, y), RECEIPT_LINES[i], font=font("mono", 30), fill=TEXT)
            d.line([(px + 44, y + 58), (W - px - 44, y + 58)], fill=LINE, width=1)
        if n_show >= len(RECEIPT_LINES):
            d.text((px + 44, py + 110 + len(RECEIPT_LINES) * 110),
                   "reproducible trace audit preview ↑", font=font("monob", 24), fill=MUTED)

    draw_chrome(img, 3, t, 0.6618 + 0.2032 * t)
    return img


# ---------------------------------------------------------------- chapter 5

def render_ch5(fi: int, nf: int) -> Image.Image:
    t = fi / nf
    img = make_background(AMBER).copy()
    d = ImageDraw.Draw(img)

    a = ease(clamp01(t / 0.25))
    # accent rule draws across
    rw = int(900 * a)
    d.line([(W // 2 - 450, 300), (W // 2 - 450 + rw, 300)], fill=AMBER, width=6)

    name_a = ease(clamp01((t - 0.08) / 0.2))
    if name_a > 0:
        f = font("bold", 96)
        s = "Jonathon Henderson, Ph.D."
        tw = d.textlength(s, font=f)
        c = tuple(int(TEXT[i] * name_a + BG_TOP[i] * (1 - name_a)) for i in range(3))
        d.text(((W - tw) // 2, 350), s, font=f, fill=c)
        f2 = font("sans", 38)
        s2 = "AI Evaluation & Agentic Systems Engineer"
        tw2 = d.textlength(s2, font=f2)
        d.text(((W - tw2) // 2, 480), s2, font=f2, fill=MUTED)

    url_a = ease(clamp01((t - 0.3) / 0.2))
    if url_a > 0:
        f = font("monob", 56)
        s = "jonathonhendersonphd.com"
        tw = d.textlength(s, font=f)
        d.text(((W - tw) // 2, 600), s, font=f, fill=CYAN)

    cta_a = ease(clamp01((t - 0.45) / 0.25))
    if cta_a > 0:
        f = font("sans", 36)
        s = "Open any project below for a 30s visual explainer & full deep dive."
        tw = d.textlength(s, font=f)
        d.text(((W - tw) // 2, 710), s, font=f,
               fill=TEXT if cta_a > 0.6 else tuple(int(TEXT[i] * cta_a) for i in range(3)))

    # pulsing accent dots (deterministic: function of frame index only)
    pulse = 0.5 + 0.5 * ((fi % 48) / 48.0)
    for i, col in enumerate((AMBER, EMERALD, CYAN)):
        x = W // 2 - 60 + i * 60
        r = 10 + int(4 * pulse)
        d.ellipse([x - r, 830 - r, x + r, 830 + r], fill=col)

    d.text((W // 2 - d.textlength("36 case studies · 14/14 harnesses · 0 client API keys",
                                  font=font("mono", 26)) // 2, 900),
           "36 case studies · 14/14 harnesses · 0 client API keys",
           font=font("mono", 26), fill=MUTED)

    draw_chrome(img, 4, t, 0.865 + 0.135 * t)
    return img


# ---------------------------------------------------------------- ffmpeg plumbing

def run(cmd: List[str], stdin_bytes: Optional[bytes] = None,
        frames: Optional[List[bytes]] = None) -> None:
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE if (stdin_bytes is not None or frames) else None,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        if frames:
            for b in frames:
                proc.stdin.write(b)  # type: ignore[union-attr]
            proc.stdin.close()  # type: ignore[union-attr]
        elif stdin_bytes is not None:
            proc.stdin.write(stdin_bytes)  # type: ignore[union-attr]
            proc.stdin.close()  # type: ignore[union-attr]
        err = proc.stderr.read().decode("utf-8", "replace")  # type: ignore[union-attr]
        rc = proc.wait()
    finally:
        if proc.poll() is None:
            proc.kill()
    if rc != 0:
        tail = "\n".join(err.strip().splitlines()[-12:])
        raise RuntimeError(f"ffmpeg failed rc={rc}:\n{tail}")


def _feed_fifo(render: Callable[[int, int], Image.Image], nf: int, fifo: Path,
               stop: threading.Event) -> None:
    """Render nf frames into a FIFO that the shared ffmpeg assembly consumes."""
    with open(fifo, "wb", buffering=0) as fh:  # blocks until ffmpeg opens the read end
        for fi in range(nf):
            if stop.is_set():
                break
            try:
                fh.write(render(fi, nf).tobytes())
            except BrokenPipeError:
                break


def assemble_live(
    archive: Path,
    renderers: List[Callable[[int, int], Image.Image]],
    out: Path,
    tmpdir: Path,
    crf: int = 23,
    preset: str = "veryfast",
) -> None:
    """Single-pass assembly: verbatim intro + 5 rendered chapters + full AAC VO.

    Chapter frames stream through FIFOs into ONE ffmpeg process (one encode pass,
    no intermediates). Writer threads feed the FIFOs; ffmpeg opens every input at
    startup and consumes chapters in xfade order, so the pipes never deadlock.
    """
    offs = xfade_offsets_s()
    fc = ["[0:v]trim=start=0:end={},setpts=PTS-STARTPTS,fps={},"
          "format=yuv420p,settb=AVTB[s0]".format(INTRO_S, FPS)]
    for i in range(N_CHAPTERS):
        fc.append(f"[{i + 1}:v]fps={FPS},format=yuv420p,settb=AVTB[s{i + 1}]")
    prev = "s0"
    for i in range(N_CHAPTERS):
        nxt = f"x{i + 1}"
        fc.append(f"[{prev}][s{i + 1}]xfade=transition=fade:duration={XFADE_S}:"
                  f"offset={offs[i]}[{nxt}]")
        prev = nxt
    fc.append(f"[{prev}]format=yuv420p[vout]")

    fifos = [tmpdir / f"ch{i + 1}.fifo" for i in range(N_CHAPTERS)]
    for f in fifos:
        os.mkfifo(f)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(archive)]
    for f in fifos:
        cmd += ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                "-r", str(FPS), "-i", str(f)]
    cmd += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "0:a",
            "-c:v", "libx264", "-crf", str(crf), "-preset", preset,
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-c:a", "copy", str(out)]
    log = tmpdir / "assemble.log"
    stop = threading.Event()
    with open(log, "wb") as logfh:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=logfh)
        threads = [threading.Thread(
                       target=_feed_fifo,
                       args=(r, nf, f, stop),
                       name=f"ch{i + 1}-feed",
                       daemon=True)
                   for i, (r, f, nf) in enumerate(
                       zip(renderers, fifos, chapter_frames()))]
        for th in threads:
            th.start()
        rc = proc.wait()
        if rc != 0:
            stop.set()
        deadline = time.monotonic() + 90
        for th in threads:
            th.join(timeout=max(1.0, deadline - time.monotonic()))
    if rc != 0:
        raise RuntimeError(f"assembly failed rc={rc}:\n{log.read_text()[-1200:]}")


# ---------------------------------------------------------------- verification

def ffprobe_streams(path: Path) -> Dict[str, object]:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=index,codec_type,codec_name,width,height,pix_fmt,r_frame_rate,duration",
         "-show_entries", "format=duration,size", "-of", "json", str(path)],
        capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)


def moov_before_mdat(path: Path) -> bool:
    """+faststart <=> top-level `moov` box precedes `mdat` (and `ftyp` leads)."""
    order: List[str] = []
    with open(path, "rb") as fh:
        while True:
            head = fh.read(8)
            if len(head) < 8:
                break
            size = int.from_bytes(head[:4], "big")
            box = head[4:8].decode("latin-1")
            order.append(box)
            if size == 1:
                ext = fh.read(8)
                size = int.from_bytes(ext[:8], "big")
                if size == 1:
                    break
            elif size == 0:
                break
            fh.seek(size - 8, 1)
    return order.index("moov") < order.index("mdat") if "moov" in order and "mdat" in order else False


def verify(out: Path, archive: Path) -> Dict[str, object]:
    probe = ffprobe_streams(out)
    streams = probe["streams"]  # type: ignore[union-attr]
    v = next(s for s in streams if s["codec_type"] == "video")  # type: ignore[index,union-attr]
    a = next((s for s in streams if s["codec_type"] == "audio"), None)  # type: ignore[union-attr]
    size = int(probe["format"]["size"])  # type: ignore[index,union-attr]
    dur = float(probe["format"]["duration"])  # type: ignore[index,union-attr]
    aprobe = ffprobe_streams(archive)
    astream = next(s for s in aprobe["streams"] if s["codec_type"] == "audio")  # type: ignore[index,union-attr]
    adur = float(astream["duration"])  # type: ignore[index]
    checks = {
        "resolution_1920x1080": v["width"] == 1920 and v["height"] == 1080,
        "pix_fmt_yuv420p": v["pix_fmt"] == "yuv420p",
        "codec_h264": v["codec_name"] == "h264",
        "fps_24": v["r_frame_rate"] == "24/1",
        "faststart_moov_before_mdat": moov_before_mdat(out),
        "audio_aac_present": a is not None and a["codec_name"] == "aac",
        "duration_ge_85s": dur >= 85.0,
        "duration_within_2s_of_source_audio": abs(dur - adur) <= 2.0,
        "size_le_12MB": size <= 12 * 1024 * 1024,
        "archive_intact_md5": md5_of(archive) == ORIG_MD5,
    }
    return {
        "checks": checks,
        "all_pass": all(checks.values()),
        "duration_s": round(dur, 3),
        "source_audio_duration_s": round(adur, 3),
        "size_bytes": size,
        "size_mib": round(size / (1024 * 1024), 2),
    }


def refresh_posters(out: Path, tmpdir: Path) -> None:
    png = tmpdir / "poster-frame.png"
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(POSTER_FRAME_S),
         "-i", str(out), "-frames:v", "1", str(png)])
    im = Image.open(png).convert("RGB")
    im.save(POSTER_WEBP_REL.parent / POSTER_WEBP_REL.name, "WEBP", quality=88, method=6)
    im.save(POSTER_JPG_REL.parent / POSTER_JPG_REL.name, "JPEG", quality=88, optimize=True)


# ---------------------------------------------------------------- main

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--no-playwright", action="store_true",
                    help="skip studio screenshots (Pillow receipts panel fallback)")
    ap.add_argument("--crf", type=int, default=23, help="final x264 CRF (default 23)")
    ap.add_argument("--preset", default="veryfast",
                    help="final x264 preset (default veryfast)")
    args = ap.parse_args(argv)

    out = args.out or (REPO / MASTER_REL)
    archive = REPO / ARCHIVE_REL

    # 1. archive the untouched original (never overwritten)
    if archive.exists():
        if md5_of(archive) != ORIG_MD5:
            print(f"ERROR: archive md5 != {ORIG_MD5}", file=sys.stderr)
            return 2
    else:
        archive.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / MASTER_REL, archive)
        if md5_of(archive) != ORIG_MD5:
            print("ERROR: archived master md5 mismatch", file=sys.stderr)
            return 2

    if not args.verify_only:
        (REPO / ".pytest-tmp").mkdir(parents=True, exist_ok=True)
        tmpdir = Path(tempfile.mkdtemp(prefix="intro-rebuild-", dir=str(REPO / ".pytest-tmp")))
        try:
            # 2. studio screenshots (Playwright: Executive NOC + RPG Tavern themes)
            shots: Tuple[Optional[Path], Optional[Path]] = (None, None)
            if not args.no_playwright:
                shots = studio_screenshots(tmpdir)
            # 3. single-pass live assembly: intro verbatim + 5 chapters via FIFOs + full AAC VO
            renderers: List[Callable[[int, int], Image.Image]] = [
                render_ch1, render_ch2, render_ch3,
                lambda fi, nf: render_ch4(fi, nf, shots),
                render_ch5,
            ]
            assemble_live(archive, renderers, out, tmpdir, args.crf, args.preset)
            # 4. refresh posters from a Chapter-3 frame
            refresh_posters(out, tmpdir)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    result = verify(out, archive)
    posters = {
        "poster_webp": POSTER_WEBP_REL.exists(),
        "poster_jpg": POSTER_JPG_REL.exists(),
    }
    result["posters"] = posters
    result["all_pass"] = result["all_pass"] and all(posters.values())
    result["out"] = str(out.relative_to(REPO))
    result["archive"] = str(archive.relative_to(REPO))
    if args.as_json:
        print(json.dumps(result, indent=1))
    else:
        print(json.dumps(result, indent=1))
    return 0 if result["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
