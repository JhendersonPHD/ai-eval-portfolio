#!/usr/bin/env python3
"""palette_luma_cli.py — dual-theme chart surface/token LUMA auditor.

Schema ``l3-portfolio/palette-luma/v1``. Pure stdlib, offline, NO CLOCK, NO
NETWORK, byte-deterministic. Read-only except ``--out``.

WHAT A SHIPPED CHART ACTUALLY HAS TO SURVIVE
--------------------------------------------
An eval chart is rendered twice from one palette: once on the light site
surface, once on the dark one. A series colour that clears WCAG 1.4.11 (3:1
for graphical objects) on white can be invisible on near-black, and vice
versa. Grading one palette against one background answers the wrong question.

This tool answers the two questions the incumbents do not:

  1. Is there ANY luma that survives both surfaces, and which tokens sit
     outside it? For canvases of luminance Lh (bright) and Ld (dim) and a bar
     k, a colour is dual-safe exactly when

         k*(Ld + 0.05) - 0.05  <=  L  <=  (Lh + 0.05)/k - 0.05

     the intersection of "dark enough for the bright canvas" and "bright
     enough for the dim canvas". The interval is computed per palette and
     reported; every series token is placed inside it or named with the side
     it missed and the distance to the window. If the interval is empty, the
     requirement is mathematically unachievable, and saying so beats shipping
     a palette that fails one theme by construction.
  2. Is the CHROME subordinate to the DATA on each theme? A gridline that
     reaches more contrast against its canvas than a series mark does competes
     with the reading — a common dark-theme defect. Grids must sit in a band:
     visible (>= --grid-min) and strictly below the weakest series (the series
     floor is the hard bound, --grid-max the advisory ceiling). Text tokens
     are held to SC 1.4.3 on both canvases.

WHY THIS IS NOT ANOTHER COPY (census read before writing)
---------------------------------------------------------
  tools/theme_contrast_matrix_svg.py      NxN ratio grid, one theme, no roles.
  tools/palette_contrast_repair_svg.py    owns REPAIR (suggest a hex); this
      tool never proposes a replacement colour, it derives the feasible window
      and names offenders.
  tools/state_token_contrast_cli.py       component STATE sets (default/hover/
      focus/disabled), not chart surfaces.
  tools/svg_wcag_palette_cli.py           fills parsed out of an SVG against
      ONE declared background.
  tools/chart_contrast_audit.py           fg-vs-bg PAIRS as one render does,
      single surface.
  tools/cvd_palette_chk.py, tools/colorblind_pair_cli.py   colour-blindness.
Nothing in-repo computes a dual-surface luma window, enforces grid
subordination against the data floor, or checks legend rank stability.

Two accepted shapes
-------------------
Shared series (one colour must survive on every theme)::

    {"title": "...",
     "themes": {"light": {"canvas": "#ffffff", "grid": "#d0d7de",
                          "text": "#1c2228"},
                 "dark":  {"canvas": "#0d1117", "grid": "#30363d",
                           "text": "#f0f3f6"}},
     "series": [{"name": "leader", "hex": "#1f6feb"}, "#bf3989"]}

Per-theme series (a library that swaps hexes per theme; names must match)::

    {"themes": {"light": {"canvas": ..., "series": [...]},
                 "dark":  {"canvas": ..., "series": [...]}}}

``#rgb``, ``#rrggbb`` and opaque ``rgb(r,g,b)`` are accepted. Alpha
(``#rrggbbaa``, ``rgba()``), ``hsl()``, CSS colour names and duplicate tokens
are VIOLATIONS: an unjudgeable colour must never be reported as passing,
because a translucent mark's effective background depends on what it paints over.

Laws (code -> severity)
-----------------------
  theme_not_bipolar     error  the canvases do not straddle the luma bands
                               (bright >= --polar-light, dim <= --polar-dark).
  canvases_too_similar  error  canvas-vs-canvas contrast < --text-min.
  window_empty          error  no luma survives both surfaces at --min-ratio.
  window_below_gamut    error  the band needs L < 0: even black misses bright.
  window_above_gamut    error  the band needs L > 1: even white misses dim.
  series_outside_window error  token outside the dual-safe window (names the
                               side and the luma distance to the window).
  series_fails_canvas   error  a token under --min-ratio on a theme canvas.
  text_below_sc143      error  text token under --text-min on a canvas.
  grid_outranks_series  error  grid contrast >= the weakest series contrast.
  grid_invisible        warn   grid contrast < --grid-min.
  grid_over_data        warn   grid contrast > --grid-max.
  token_single_theme    warn   shared mode: survives one surface only.
  legend_rank_unstable  warn   series contrast order shifts by > --max-rank-shift
                               between themes.
  missing_in_theme      error  per-theme mode: a name in one theme only.

Exit codes
----------
  0 audit clean | 1 audit found defects (warnings too, under --strict)
  2 input law, or protected/unverifiable --out
  3 nothing auditable (no series, no text/grid)

WCAG maths, https://www.w3.org/TR/WCAG22/#dfn-relative-luminance : each sRGB
channel linearises at the 0.04045 breakpoint, L = 0.2126R + 0.7152G + 0.0722B,
ratio = (Lhi + 0.05)/(Llo + 0.05). Comparison uses the UNROUNDED ratio; labels
print 2 dp.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SCHEMA_ID = "l3-portfolio/palette-luma/v1"
TOOL_NAME = "palette_luma_cli"

PROTECTED = (
    "/home/jonathon/ZWork",
    "/home/jonathon/Probate",
    "koopa:/mnt/backup",
)

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
RGB_RE = re.compile(r"^rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$")

BAND_DARK = 0.25
BAND_LIGHT = 0.70

DEFAULTS = {
    "min_ratio": 3.0,        # SC 1.4.11 graphical objects
    "text_min": 4.5,         # SC 1.4.3 normal text
    "grid_min": 1.15,        # a gridline nobody sees is not a gridline
    "grid_max": 2.5,         # a gridline seen first is a defect
    "polar_light": BAND_LIGHT,
    "polar_dark": BAND_DARK,
    "max_rank_shift": 2,
}


class InputError(Exception):
    """Malformed or unjudgeable input; exit 2."""


class NotAuditable(InputError):
    """Well-formed input that contains nothing to grade; exit 3."""


# ------------------------------------------------------------------ colour ---
def lin(v: float) -> float:
    """sRGB transfer function -> linear light, v in 0..1."""
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def parse_hex(tok, where: str) -> tuple[int, int, int]:
    """Token -> (r,g,b). Fail-closed on alpha, names, out-of-range."""
    if not isinstance(tok, str):
        raise InputError(f"{where}: colour must be a string, got "
                         f"{type(tok).__name__}")
    s = tok.strip()
    if HEX_RE.match(s):
        h = s[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    m = RGB_RE.match(s)
    if m:
        vals = [int(g) for g in m.groups()]
        if any(v > 255 for v in vals):
            raise InputError(f"{where}: rgb() channel out of 0..255 in {tok!r}")
        return (vals[0], vals[1], vals[2])
    if re.match(r"^#[0-9a-fA-F]{8}$", s) or s.lower().startswith("rgba("):
        raise InputError(
            f"{where}: {tok!r} carries alpha; a translucent mark's effective "
            "background depends on what it is painted over, so it cannot be "
            "judged — declare the composited opaque colour instead")
    raise InputError(
        f"{where}: {tok!r} is not #rgb, #rrggbb or rgb(r,g,b); colour names "
        "and hsl()/lab()/oklch() are refused because the palette must state "
        "the exact sRGB it ships")


def luma(rgb: tuple[int, int, int]) -> float:
    r, g, b = (lin(c / 255.0) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(l1: float, l2: float) -> float:
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def band_of(l: float) -> str:
    if l <= BAND_DARK:
        return "dark"
    if l >= BAND_LIGHT:
        return "light"
    return "mid"


# ------------------------------------------------------------------ window ---
def dual_window(light_l: float, dark_l: float, k: float) -> dict:
    """The luma interval surviving k:1 against BOTH canvases.

    ``lo`` comes from the dim canvas (must be bright enough to clear it),
    ``hi`` from the bright canvas (must be dark enough to clear it).
    status: ok | empty | below_gamut (needs L<0) | above_gamut (needs L>1).
    """
    lo = k * (dark_l + 0.05) - 0.05
    hi = (light_l + 0.05) / k - 0.05
    if hi < 0.0:
        # no luma in [0,1] clears the bright canvas: even black is too light
        status = "below_gamut"
    elif lo > 1.0:
        # no luma in [0,1] clears the dim canvas: even white is too dark
        status = "above_gamut"
    elif lo > hi:
        # both constraints individually satisfiable, but the bands cross
        status = "empty"
    else:
        status = "ok"
    return {
        "k": round(k, 4),
        "lo": round(lo, 6), "hi": round(hi, 6),
        "clipped_lo": round(max(0.0, lo), 6),
        "clipped_hi": round(min(1.0, hi), 6),
        "width": round(hi - lo, 6),
        "status": status,
    }


def window_distance(l: float, win: dict) -> float:
    """How far a luma sits outside the window; 0.0 when inside."""
    if l < win["lo"]:
        return round(win["lo"] - l, 6)
    if l > win["hi"]:
        return round(l - win["hi"], 6)
    return 0.0


# ------------------------------------------------------------------- input ---
def load_raw(path: str) -> str:
    if path == "-":
        data = sys.stdin.buffer.read()
    else:
        p = Path(path)
        if not p.is_file():
            raise InputError(f"input not found: {path}")
        data = p.read_bytes()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError(f"input is not utf-8 text: {path}")


def _as_series(obj, where: str) -> list[tuple[str, str]]:
    """[hex | {name,hex}, ...] -> [(name, hex)], deterministic fallback names."""
    if not isinstance(obj, list):
        raise InputError(f"{where}: expected an array of colours, got "
                         f"{type(obj).__name__}")
    out: list[tuple[str, str]] = []
    for idx, item in enumerate(obj):
        if isinstance(item, str):
            parse_hex(item, f"{where}[{idx}]")
            out.append((f"series{idx + 1}", item))
        elif isinstance(item, dict):
            if "hex" not in item and "color" not in item and "colour" not in item:
                raise InputError(f"{where}[{idx}]: needs 'hex' (or 'color'); "
                                 "keys present: "
                                 + ", ".join(sorted(str(k) for k in item)))
            raw = item.get("hex", item.get("color", item.get("colour")))
            name = item.get("name") or item.get("label") or f"series{idx + 1}"
            if not isinstance(name, str) or not name.strip():
                raise InputError(f"{where}[{idx}]: 'name' must be a non-empty "
                                 "string")
            parse_hex(raw, f"{where}[{idx}] ({name.strip()})")
            out.append((name.strip(), raw))
        else:
            raise InputError(f"{where}[{idx}]: colour must be a string or "
                             f"{{name,hex}}, got {type(item).__name__}")
    return out


def _as_token(obj, key: str, where: str):
    """Optional single colour, given as a hex or as {'hex': ...}."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        obj = obj.get("hex", obj.get("color", obj.get("colour")))
        if obj is None:
            raise InputError(f"{where}.{key}: object has no 'hex'")
    parse_hex(obj, f"{where}.{key}")
    return obj


def parse_document(text: str, src: str) -> dict:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(f"{src}: invalid JSON at line {e.lineno} col "
                         f"{e.colno} (expected a palette document, schema "
                         f"{SCHEMA_ID})")
    if doc is None:
        raise InputError(f"{src}: empty input")
    if isinstance(doc, list):
        return {"series": doc}
    if not isinstance(doc, dict):
        raise InputError(f"{src}: document must be an object or an array of "
                         "colours")
    return doc


# ------------------------------------------------------------------- model ---
def build_model(doc: dict, light_hex: str | None, dark_hex: str | None,
                grid_hex: str | None, text_hex: str | None,
                title: str) -> dict:
    """Validated document -> normalised model, bright theme first.

    model = {title, mode, themes: [theme, theme], bright, dim, names}
    theme = {name, canvas_hex, canvas_rgb, canvas_l, grid_hex, grid_rgb,
             text_hex, text_rgb, series: [(name, hex)]}
    """
    themes_raw = doc.get("themes")
    if themes_raw is None:
        if not (light_hex and dark_hex):
            raise InputError(
                "document needs a 'themes' object with two surfaces, or pass "
                "--light and --dark canvas hexes (got neither)")
        themes_raw = {"light": {"canvas": light_hex}, "dark": {"canvas": dark_hex}}
    if not isinstance(themes_raw, dict) or not themes_raw:
        raise InputError("'themes' must be a non-empty object of named surfaces")
    if len(themes_raw) != 2:
        raise InputError(f"exactly 2 themes are auditable at once (bright + "
                         f"dim); got {len(themes_raw)}: "
                         + ", ".join(sorted(str(k) for k in themes_raw)))

    declared: dict[str, dict] = {}
    for raw_name, body in themes_raw.items():
        name = str(raw_name).strip()
        where = f"themes[{name}]"
        if not name:
            raise InputError("theme names must be non-empty strings")
        if name in declared:
            raise InputError(f"duplicate theme name {name!r}")
        if not isinstance(body, dict):
            raise InputError(f"{where}: theme body must be an object carrying a "
                             "'canvas'")
        canvas = _as_token(body.get("canvas", body.get("background")),
                           "canvas", where)
        if canvas is None:
            raise InputError(f"{where}: 'canvas' is required — grading needs a "
                             "surface to compare against")
        grid = body.get("grid", body.get("axis"))
        text = body.get("text", body.get("fg"))
        if grid is None and grid_hex is not None:
            grid = grid_hex
        if text is None and text_hex is not None:
            text = text_hex
        declared[name] = {
            "canvas": canvas,
            "grid": _as_token(grid, "grid", where),
            "text": _as_token(text, "text", where),
            "series": (_as_series(body["series"], f"{where}.series")
                       if "series" in body else None),
        }

    def clum(name: str) -> float:
        return luma(parse_hex(declared[name]["canvas"], f"themes[{name}].canvas"))

    order = sorted(declared, key=clum, reverse=True)
    bright, dim = order[0], order[1]

    per_theme = {n: declared[n]["series"] is not None for n in declared}
    if any(per_theme.values()) and not all(per_theme.values()):
        raise InputError(
            "series declared per-theme must be declared for EVERY theme; mixed "
            "shared/per-theme is ambiguous ("
            + ", ".join(f"{n}={'yes' if per_theme[n] else 'no'}"
                        for n in order) + ")")
    if any(per_theme.values()):
        mode = "per_theme"
    else:
        mode = "shared"
        top = doc.get("series")
        if top is None:
            raise InputError("document needs a top-level 'series' array of "
                             "colours shared across themes")
        shared = _as_series(top, "series")
        for n in declared:
            declared[n]["series"] = shared

    names: set[str] = set()
    for n in declared:
        seen: dict[str, str] = {}
        for sname, hexv in declared[n]["series"]:
            if sname in seen:
                raise InputError(
                    f"themes[{n}].series: duplicate name {sname!r} (first "
                    f"{seen[sname]!r}, then {hexv!r}) — a legend cannot carry "
                    "two entries for one series")
            seen[sname] = hexv
        names |= set(seen)
    if not names:
        raise NotAuditable("no series colours to audit (every theme's 'series' "
                           "array is empty)")

    themes = []
    for n in order:
        body = declared[n]
        rgb = parse_hex(body["canvas"], f"themes[{n}].canvas")
        themes.append({
            "name": n,
            "canvas_hex": body["canvas"],
            "canvas_rgb": rgb,
            "canvas_l": luma(rgb),
            "grid_hex": body["grid"],
            "grid_rgb": (parse_hex(body["grid"], f"themes[{n}].grid")
                         if body["grid"] else None),
            "text_hex": body["text"],
            "text_rgb": (parse_hex(body["text"], f"themes[{n}].text")
                         if body["text"] else None),
            "series": body["series"],
        })
    return {
        "title": title or doc.get("title") or "Chart palette dual-theme luma audit",
        "mode": mode,
        "themes": themes,
        "bright": bright,
        "dim": dim,
        "names": sorted(names),
    }


# ------------------------------------------------------------------- audit ---
def audit(model: dict, opt: dict):
    """model -> (findings, rows, info), every law from the module docstring."""
    findings: list[dict] = []
    rows: list[dict] = []
    bright, dim = model["themes"][0], model["themes"][1]
    lb, ld = bright["canvas_l"], dim["canvas_l"]
    k = opt["min_ratio"]

    def add(code, severity, theme, token, detail):
        findings.append({"code": code, "severity": severity, "theme": theme,
                         "token": token, "detail": detail})

    if lb < opt["polar_light"]:
        add("theme_not_bipolar", "error", bright["name"], bright["canvas_hex"],
            f"declared-bright canvas luma {lb:.3f} < {opt['polar_light']:.2f}; "
            "the two surfaces do not straddle the luma bands, so this is not a "
            "light/dark pair")
    if ld > opt["polar_dark"]:
        add("theme_not_bipolar", "error", dim["name"], dim["canvas_hex"],
            f"declared-dark canvas luma {ld:.3f} > {opt['polar_dark']:.2f}; the "
            "two surfaces do not straddle the luma bands")
    canvas_pair = contrast(lb, ld)
    if canvas_pair < opt["text_min"]:
        add("canvases_too_similar", "error", None,
            f"{bright['canvas_hex']} vs {dim['canvas_hex']}",
            f"the surfaces differ by only {canvas_pair:.2f}:1 (< "
            f"{opt['text_min']:.2f}); a reader cannot tell the themes apart, so "
            "'readable on both' has no content")

    win = dual_window(lb, ld, k)
    if model["mode"] == "shared":
        if win["status"] == "empty":
            add("window_empty", "error", None, f"{k:g}:1",
                f"nothing reaches {k:g}:1 against both {bright['canvas_hex']} "
                f"(L={lb:.3f}) and {dim['canvas_hex']} (L={ld:.3f}): the bright "
                f"canvas wants L <= {win['hi']:.3f} while the dark canvas wants "
                f"L >= {win['lo']:.3f}")
        elif win["status"] == "below_gamut":
            add("window_below_gamut", "error", None, f"{k:g}:1",
                f"even pure black (L=0) misses the bright canvas at {k:g}:1; the "
                f"light surface itself is too dark (L={lb:.3f})")
        elif win["status"] == "above_gamut":
            add("window_above_gamut", "error", None, f"{k:g}:1",
                f"even pure white (L=1) misses the dark canvas at {k:g}:1; the "
                f"dark surface itself is too light (L={ld:.3f})")

    rank_by_theme: dict[str, list[str]] = {}
    for th in model["themes"]:
        lc = th["canvas_l"]
        scored = []
        for name, hexv in th["series"]:
            l = luma(parse_hex(hexv, f"themes[{th['name']}].series.{name}"))
            cr = contrast(l, lc)
            row = {"theme": th["name"], "token": name, "hex": hexv,
                   "role": "series", "luma": round(l, 4), "band": band_of(l),
                   "contrast": round(cr, 2), "contrast_exact": cr,
                   "passes": cr >= k}
            rows.append(row)
            scored.append(row)
            if model["mode"] == "shared" and win["status"] == "ok":
                # window law is palette-wide: report it once, on the bright pass
                if th is bright:
                    d = window_distance(l, win)
                    if d > 0.0:
                        side = ("too dark for the dark canvas" if l < win["lo"]
                                else "too bright for the light canvas")
                        add("series_outside_window", "error", None, hexv,
                            f"{name} {hexv} (L={l:.3f}) sits outside the "
                            f"dual-safe window [{win['lo']:.3f}, "
                            f"{win['hi']:.3f}] by {d:.3f} luma — {side}")
            elif cr < k:
                add("series_fails_canvas", "error", th["name"], hexv,
                    f"{name} {hexv} reaches {cr:.2f}:1 against "
                    f"{th['canvas_hex']} (L={lc:.3f}), under the {k:g}:1 "
                    "graphical-object bar")
        rank_by_theme[th["name"]] = [r["token"] for r in sorted(
            scored, key=lambda r: (-r["contrast_exact"], r["token"]))]

    if model["mode"] == "shared":
        byname: dict[str, dict[str, dict]] = {}
        for r in rows:
            byname.setdefault(r["token"], {})[r["theme"]] = r
        for name in sorted(byname):
            per = byname[name]
            hits = sorted(t for t, e in per.items() if e["passes"])
            misses = sorted(t for t, e in per.items() if not e["passes"])
            if hits and misses:
                m = per[misses[0]]
                add("token_single_theme", "warn", misses[0], m["hex"],
                    f"{name} survives on {' + '.join(hits)} only "
                    f"({m['contrast']:.2f}:1 on {misses[0]}); a shared palette "
                    "needs every mark on every surface")

    for th in model["themes"]:
        lc = th["canvas_l"]
        if th["text_rgb"] is not None:
            lt = luma(th["text_rgb"])
            cr = contrast(lt, lc)
            rows.append({"theme": th["name"], "token": "text",
                         "hex": th["text_hex"], "role": "text",
                         "luma": round(lt, 4), "band": band_of(lt),
                         "contrast": round(cr, 2), "contrast_exact": cr,
                         "passes": cr >= opt["text_min"]})
            if cr < opt["text_min"]:
                add("text_below_sc143", "error", th["name"], th["text_hex"],
                    f"text reaches {cr:.2f}:1 on {th['canvas_hex']}, under the "
                    f"SC 1.4.3 bar of {opt['text_min']:g}:1")
        if th["grid_rgb"] is not None:
            lg = luma(th["grid_rgb"])
            cr = contrast(lg, lc)
            weakest = min((r["contrast_exact"] for r in rows
                           if r["theme"] == th["name"] and r["role"] == "series"),
                          default=None)
            rows.append({"theme": th["name"], "token": "grid",
                         "hex": th["grid_hex"], "role": "grid",
                         "luma": round(lg, 4), "band": band_of(lg),
                         "contrast": round(cr, 2), "contrast_exact": cr,
                         "passes": (cr >= opt["grid_min"]
                                    and (weakest is None or cr < weakest)
                                    and cr <= opt["grid_max"])})
            if weakest is not None and cr >= weakest:
                add("grid_outranks_series", "error", th["name"], th["grid_hex"],
                    f"grid sits at {cr:.2f}:1 while the weakest series reaches "
                    f"{weakest:.2f}:1 on {th['canvas_hex']} — the chrome is "
                    "louder than the data it should sit behind")
            if cr < opt["grid_min"]:
                add("grid_invisible", "warn", th["name"], th["grid_hex"],
                    f"grid is {cr:.2f}:1 against the canvas (< "
                    f"{opt['grid_min']:g}); the scale it encodes cannot be read")
            elif cr > opt["grid_max"]:
                add("grid_over_data", "warn", th["name"], th["grid_hex"],
                    f"grid is {cr:.2f}:1, over the {opt['grid_max']:g} "
                    "subordination ceiling")

    shift = 0
    if len(rank_by_theme) == 2:
        a = rank_by_theme[bright["name"]]
        b = rank_by_theme[dim["name"]]
        common = [t for t in a if t in set(b)]
        for t in common:
            shift = max(shift, abs(a.index(t) - b.index(t)))
        if shift > opt["max_rank_shift"]:
            add("legend_rank_unstable", "warn", None, ", ".join(common[:4]),
                f"series contrast ordering moves by {shift} positions between "
                f"{bright['name']} and {dim['name']} (ceiling "
                f"{opt['max_rank_shift']}); a legend order learned on one theme "
                "misleads on the other")

    if model["mode"] == "per_theme":
        na = {n for n, _ in bright["series"]}
        nb = {n for n, _ in dim["series"]}
        for miss in sorted(na - nb):
            add("missing_in_theme", "error", dim["name"], miss,
                f"{miss!r} renders on {bright['name']} but is absent on "
                f"{dim['name']}")
        for miss in sorted(nb - na):
            add("missing_in_theme", "error", bright["name"], miss,
                f"{miss!r} renders on {dim['name']} but is absent on "
                f"{bright['name']}")

    info = {"window": win, "canvas_pair": round(canvas_pair, 2),
            "bright": bright["name"], "dim": dim["name"],
            "bright_luma": round(lb, 4), "dim_luma": round(ld, 4),
            "rank_shift": shift}
    return findings, rows, info


# ------------------------------------------------------------------ report ---
def census_sha(model: dict, opt: dict, findings: list[dict]) -> str:
    """Digest of everything the verdict depends on; NOT an encoding prefix."""
    payload = json.dumps({
        "schema": SCHEMA_ID, "mode": model["mode"], "opt": opt,
        "themes": [{"name": t["name"], "canvas": t["canvas_hex"],
                    "grid": t["grid_hex"], "text": t["text_hex"],
                    "series": t["series"]} for t in model["themes"]],
        "findings": [[f["code"], f["severity"], f["theme"], f["token"]]
                     for f in findings],
    }, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def render_markdown(model: dict, findings: list[dict], rows: list[dict],
                    info: dict, opt: dict) -> str:
    errs = [f for f in findings if f["severity"] == "error"]
    warns = [f for f in findings if f["severity"] == "warn"]
    out = [f"# {model['title']}", ""]
    out.append(f"Schema `{SCHEMA_ID}` · mode **{model['mode']}** · graphical bar "
               f"**{opt['min_ratio']:g}:1** · text bar **{opt['text_min']:g}:1**"
               + (" · **strict** (warnings fail)" if opt["strict"] else ""))
    out.append("")
    out.append("| theme | canvas | luma | band | grid | text |")
    out.append("|---|---|---|---|---|---|")
    for th in model["themes"]:
        out.append(f"| {th['name']} | `{th['canvas_hex']}` | {th['canvas_l']:.3f} "
                   f"| {band_of(th['canvas_l'])} | "
                   f"{'`' + str(th['grid_hex']) + '`' if th['grid_hex'] else '—'} | "
                   f"{'`' + str(th['text_hex']) + '`' if th['text_hex'] else '—'} |")
    out.append("")
    w = info["window"]
    out.append(f"**Dual-safe luma window** at {w['k']:g}:1 → "
               f"`L ∈ [{w['lo']:.3f}, {w['hi']:.3f}]` (width "
               f"{w['width']:.3f}, usable "
               f"[{w['clipped_lo']:.3f}, {w['clipped_hi']:.3f}], status "
               f"**{w['status']}**). Surfaces differ by {info['canvas_pair']:.2f}:1.")
    if model["mode"] == "per_theme":
        out.append("")
        out.append("_Per-theme mode: each colour is graded against its own "
                   "canvas; the window above is informational only._")
    out.append("")
    out.append(f"**Verdict: {'PASS' if not errs else 'FAIL'}** — {len(errs)} "
               f"error(s), {len(warns)} warning(s).")
    out.append("")
    out.append("| theme | token | role | hex | luma | band | contrast | verdict |")
    out.append("|---|---|---|---|---|---|---|---|")
    for r in rows:
        out.append(f"| {r['theme']} | {r['token']} | {r['role']} | `{r['hex']}` | "
                   f"{r['luma']:.3f} | {r['band']} | {r['contrast']:.2f}:1 | "
                   f"{'ok' if r['passes'] else 'FAIL'} |")
    out.append("")
    if findings:
        out.append("## Findings")
        out.append("")
        for f in sorted(findings, key=lambda f: (f["severity"] != "error",
                                                 f["code"], str(f["theme"]),
                                                 str(f["token"]))):
            out.append(f"- **{f['severity']}** `{f['code']}` "
                       f"({f['theme'] or 'palette'}, `{f['token']}`) — {f['detail']}")
    else:
        out.append("No findings: every mark clears its bar on both surfaces, and "
                   "the chrome stays behind the data.")
    out.append("")
    out.append(f"census `{census_sha(model, opt, findings)}` · re-verify: "
               f"`python3 {TOOL_NAME}.py <palette.json> --json`")
    return "\n".join(out) + "\n"


def build_envelope(model: dict, findings: list[dict], rows: list[dict],
                   info: dict, opt: dict, src: str) -> dict:
    errs = [f for f in findings if f["severity"] == "error"]
    warns = [f for f in findings if f["severity"] == "warn"]
    blocked = bool(errs) or (opt["strict"] and bool(warns))
    return {
        "tool": TOOL_NAME, "schema": SCHEMA_ID, "input": src,
        "title": model["title"], "mode": model["mode"],
        "themes": [{"name": t["name"], "canvas": t["canvas_hex"],
                    "canvas_luma": round(t["canvas_l"], 4),
                    "band": band_of(t["canvas_l"]), "grid": t["grid_hex"],
                    "text": t["text_hex"]} for t in model["themes"]],
        "bright": info["bright"], "dim": info["dim"],
        "canvas_pair": info["canvas_pair"], "rank_shift": info["rank_shift"],
        "window": info["window"],
        "thresholds": {kk: opt[kk] for kk in
                       ("min_ratio", "text_min", "grid_min", "grid_max",
                        "polar_light", "polar_dark", "max_rank_shift")},
        "tokens": [{kk: r[kk] for kk in ("theme", "token", "role", "hex", "luma",
                                         "band", "contrast", "passes")}
                   for r in rows],
        "findings": findings,
        "totals": {"tokens": len(rows), "series": sum(
            1 for r in rows if r["role"] == "series"),
            "errors": len(errs), "warnings": len(warns),
            "codes": sorted({f["code"] for f in findings})},
        "verdict": "fail" if blocked else "pass",
        "census_sha": census_sha(model, opt, findings),
    }


def demo_doc() -> dict:
    return {
        "title": "Eval-suite chart palette (dual-theme)",
        "themes": {
            "light": {"canvas": "#ffffff", "grid": "#d0d7de", "text": "#1c2228"},
            "dark": {"canvas": "#0d1117", "grid": "#30363d", "text": "#f0f3f6"},
        },
        "series": [
            {"name": "leader", "hex": "#1f6feb"},
            {"name": "challenger", "hex": "#bf3989"},
            {"name": "baseline", "hex": "#1a7f37"},
            {"name": "chance", "hex": "#57606a"},
        ],
    }


# ------------------------------------------------------------- protection ---
def is_protected(target: str) -> bool:
    s = str(target)
    if any(s.startswith(p + "/") or s == p for p in PROTECTED if ":" in p):
        return True
    lex = os.path.normpath(str(Path(s).expanduser()))
    for root in PROTECTED:
        if ":" in root:
            continue
        r = os.path.normpath(root)
        if lex == r or lex.startswith(r + os.sep):
            return True
    try:
        resolved = os.path.normpath(str(Path(s).expanduser().absolute()))
    except OSError:
        resolved = lex
    for root in PROTECTED:
        if ":" in root:
            continue
        r = os.path.normpath(root)
        if resolved == r or resolved.startswith(r + os.sep):
            return True
    return False


def _err(msg: str) -> None:
    print(f"{TOOL_NAME}: error: {msg}", file=sys.stderr)


# -------------------------------------------------------------------- main ---
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Audit chart palette hex tokens (canvas/grid/text/series) "
                    "for readable contrast on BOTH light and dark surfaces: "
                    "dual-safe luma window, grid subordination to the data "
                    "floor, text SC 1.4.3, legend rank stability.")
    ap.add_argument("input", nargs="?",
                    help="palette JSON path or - for stdin (see --demo)")
    ap.add_argument("--light", help="bright canvas hex when the document "
                    "carries no themes object")
    ap.add_argument("--dark", help="dim canvas hex when the document carries "
                    "no themes object")
    ap.add_argument("--grid", help="grid colour applied to themes that omit one")
    ap.add_argument("--text", help="text colour applied to themes that omit one")
    ap.add_argument("--title", help="report title override")
    ap.add_argument("--min-ratio", type=float,
                    default=DEFAULTS["min_ratio"],
                    help="graphical-object contrast bar (default 3.0)")
    ap.add_argument("--text-min", type=float, default=DEFAULTS["text_min"],
                    help="text contrast bar (default 4.5)")
    ap.add_argument("--grid-min", type=float, default=DEFAULTS["grid_min"],
                    help="minimum grid visibility (default 1.15)")
    ap.add_argument("--grid-max", type=float, default=DEFAULTS["grid_max"],
                    help="grid subordination ceiling (default 2.5)")
    ap.add_argument("--polar-light", type=float,
                    default=DEFAULTS["polar_light"],
                    help="minimum luma for the bright canvas (default 0.70)")
    ap.add_argument("--polar-dark", type=float, default=DEFAULTS["polar_dark"],
                    help="maximum luma for the dim canvas (default 0.25)")
    ap.add_argument("--max-rank-shift", type=int,
                    default=DEFAULTS["max_rank_shift"],
                    help="allowed legend rank movement between themes "
                    "(default 2)")
    ap.add_argument("--strict", action="store_true",
                    help="warnings also fail the audit")
    ap.add_argument("--json", action="store_true",
                    help="emit the machine envelope instead of the report")
    ap.add_argument("--markdown", action="store_true",
                    help="emit the markdown report (the default body)")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout (verdict lives in the exit code)")
    ap.add_argument("--demo", action="store_true",
                    help="audit the built-in dual-theme palette")
    ap.add_argument("--repro", action="store_true",
                    help="print the repro command before the report")
    ap.add_argument("--out", help="write the report to this path")
    args = ap.parse_args(argv)

    if args.min_ratio <= 1.0:
        _err(f"--min-ratio must be > 1 (got {args.min_ratio}); at 1:1 nothing "
             "contrasts with anything")
        return 2
    if args.text_min <= 1.0:
        _err(f"--text-min must be > 1 (got {args.text_min})")
        return 2
    if args.grid_min < 1.0:
        _err(f"--grid-min must be >= 1 (got {args.grid_min})")
        return 2
    if args.grid_max < args.grid_min:
        _err(f"--grid-max ({args.grid_max}) must be >= --grid-min "
             f"({args.grid_min})")
        return 2
    if not (0.0 <= args.polar_dark < args.polar_light <= 1.0):
        _err(f"need 0 <= --polar-dark ({args.polar_dark}) < --polar-light "
             f"({args.polar_light}) <= 1")
        return 2
    if args.max_rank_shift < 0:
        _err(f"--max-rank-shift must be >= 0 (got {args.max_rank_shift})")
        return 2
    if args.out and is_protected(args.out):
        _err(f"--out {args.out!r} points into a protected archive")
        return 2

    try:
        if args.demo:
            doc, src = demo_doc(), "<demo>"
        else:
            if not args.input:
                _err("no input: give a palette path, '-' for stdin, or --demo")
                return 2
            src = args.input
            doc = parse_document(load_raw(src), src)
        grid_default = args.grid
        text_default = args.text
        if isinstance(doc, dict):
            grid_default = doc.get("grid") or grid_default
            text_default = doc.get("text") or text_default
        model = build_model(doc, args.light, args.dark, grid_default,
                            text_default, args.title or "")
    except NotAuditable as e:
        _err(str(e))
        return 3
    except InputError as e:
        _err(str(e))
        return 2

    opt = {"min_ratio": args.min_ratio, "text_min": args.text_min,
           "grid_min": args.grid_min, "grid_max": args.grid_max,
           "polar_light": args.polar_light, "polar_dark": args.polar_dark,
           "max_rank_shift": args.max_rank_shift, "strict": args.strict}
    findings, rows, info = audit(model, opt)
    errs = [f for f in findings if f["severity"] == "error"]
    warns = [f for f in findings if f["severity"] == "warn"]
    blocked = bool(errs) or (args.strict and bool(warns))

    if args.json:
        body = json.dumps(build_envelope(model, findings, rows, info, opt, src),
                          indent=2, ensure_ascii=False) + "\n"
    else:
        body = render_markdown(model, findings, rows, info, opt)

    if args.out:
        try:
            Path(args.out).write_text(body, encoding="utf-8")
        except OSError as e:
            _err(f"--out not writable: {e}")
            return 2

    if not args.quiet:
        if args.repro:
            argv0 = [sys.executable, str(Path(__file__).resolve())]
            if args.demo:
                argv0.append("--demo")
            else:
                argv0.append(src)
            print("$ " + " ".join(argv0))
        sys.stdout.write(body)
    if not args.quiet and not args.json:
        print(f"{TOOL_NAME}: {len(errs)} error(s), {len(warns)} warning(s) "
              f"-> {'FAIL' if blocked else 'PASS'}"
              + (f" (wrote {args.out})" if args.out else ""))
    return 1 if blocked else 0


if __name__ == "__main__":
    sys.exit(main())
