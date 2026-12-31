#!/usr/bin/env python3
"""svg_radar_chart.py — accessible multi-axis radar/spider chart builder CLI.

Caller data in, ONE self-contained dark-theme SVG out (plus a JSON payload):
arbitrary axes, arbitrary series, per-axis direction, selectable normalisation,
a legend whose marks carry shape + dash as well as hue, and a text data table
so nothing depends on the geometry being seen.

Stdlib-only, offline, deterministic, clockless. No network, no subprocess; the
only RNG is the seeded ``--generate`` fixture.

Schema: ``l3-portfolio/svg-radar-chart/v1``.

LAWS (each pinned by ``tools/test_svg_radar_chart.py``)

  L1 CONTRACT. Input is JSON: ``{"axes":[{"name","direction","min","max"}],
      "series":[{"name","values":{"axis": number}}]}``; a bare list of series
      objects works (declare axes with ``--axis``) and so does a
      ``{series_name: {axis: value}}`` mapping. Values are finite non-bool
      numbers. A missing axis key on a series is an INPUT ERROR naming both the
      series and the axis — never a silent zero, because a zero vertex reads as
      a measured worst-case capability. ``--allow-incomplete`` opts into a gap.
  L2 DIRECTION. Every axis is ``higher`` (default) or ``lower``-is-better.
      ``lower`` inverts (good = 1 - (v-lo)/(hi-lo)) so the fastest model points
      outward like every other axis. Mixing the two without inverting is the
      classic radar lie.
  L3 SCALE. ``--scale fixed`` (default, ``--vmin``/``--vmax``) plots ABSOLUTE
      capability; ``--scale minmax`` normalises per axis across the plotted
      series. Deliberate default: min-max collapses the weakest series onto the
      centre point (polygon area 0), an "everything is bad" silhouette that
      looks like a measured zero. The active scale is printed in the legend.
  L4 DEGENERATE AXIS. Under ``minmax`` an axis where every series ties maps ALL
      series to 0.5 (neutral middle ring) and is reported in
      ``payload["degenerate_axes"]``. No axis may invent a winner. Under
      ``fixed`` an out-of-range value is an input error unless ``--clamp``.
  L5 GEOMETRY. Axis i sits at ``-90 + i*360/n`` degrees (first axis straight up,
      clockwise), radius = ``R * normalised``. ``n >= 3`` axes are REQUIRED (a
      2-axis radar is a line segment). Coordinates round to 2 decimals so
      rendering is byte-deterministic.
  L6 NO HUE-ONLY IDENTITY. Each series carries THREE redundant channels,
      assigned in order of first appearance: hue, dash pattern, vertex marker
      shape. Legend marks show all three; every axis label carries a direction
      arrow glyph plus the words "better". The series cap is 5 — the all-pairs
      worst-case-CVD-safe clique of Okabe-Ito on the dark panel
      (docs/chart-palette-a11y.md section 4). ``--max-series`` may raise it to 8
      with an advisory; beyond 8 is refused because hue slots would repeat.
  L7 TEXT ALTERNATIVE. ``<desc>`` carries the complete reading: scale mode, each
      axis' direction + range, and every series' every raw value. The SVG also
      draws a real data table as ``<text>`` rows (never fake ``<table>``
      semantics — the alternative is text inside the graphic, per W3C ARIA
      graphics roles). Table cells show RAW values, not normalised ones.
  L8 A11Y WIRING. Root is ``<svg xmlns viewBox role="img" aria-label
      aria-describedby preserveAspectRatio>`` with NO width/height (host-sized =
      responsive). ``<title id>``/``<desc id>`` are the first two children, both
      non-empty, ``desc != title``. ids match ``[A-Za-z][A-Za-z0-9_-]*``. Every
      user string is XML-escaped exactly once. ``aria-label`` is used instead of
      ``aria-labelledby`` so a standalone ``.svg`` keeps its name in every host.
  L9 MEASURED CONTRAST. Non-text marks are judged against the panel they sit on
      (never white) with WCAG relative luminance: >= 3:1 (SC 1.4.11) for hues
      and >= 4.5:1 (SC 1.4.3) for text. ``payload["contrast"]`` carries the
      measured numbers, ``--check`` re-measures them.
  L10 AUDIT. ``--check`` parses the emitted SVG with ElementTree and verifies:
      role/name/viewBox/title-first/desc-second wiring resolves; one ``.area``
      polygon per series with exactly (axes minus gaps) vertices, each inside
      the rim and at the radius its normalised value implies; area is monotone
      under DOMINANCE (A >= B on every axis, > on one => A encloses B — area is
      NOT monotone in mean radius, see the AREA LAW comment); ``<desc>``
      contains every raw value; one table row per series; both redundant
      channels present per series; no script/handler injection.
      Audit failure exits 1.

EXIT CODES: 0 clean | 1 gate or audit failure | 2 usage / contract violation |
3 empty input (no axes or no series to plot).

PROVENANCE (live-verified 2026-12-31; search_hub --fetch-url failed on
kimi 429 + tavily/exa daily quota + searlo 422, so page-level URLs come from
web_search result listings and are quoted exactly as returned):
<https://www.w3.org/wiki/SVG_Accessibility/ARIA_roles_for_graphics> and
<https://www.w3.org/TR/graphics-aria-1.0/> (graphics roles; shapes' fallback
role is img, children presentational);
<https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/img_role>
(role="img" bundles a composite as one image); Okabe & Ito colour-blind-safe
palette, hexes #E69F00 #56B4E9 #009E73 #F0E442 #0072B2 #D55E00 #CC79A7
(as listed at <https://siegal.bio.nyu.edu/color-palette/> and
<https://vizcept.com/blog/okabe-ito-palette-guide>) — we use the five that
clear >= 3:1 on the dark panel; Cleveland & McGill graphical-perception
ordering (position before angle) as the reason the data table is not optional.

USAGE
    tools/svg_radar_chart.py --input runs.json --out radar.svg --check
    tools/svg_radar_chart.py --generate 3 --axes 6 --seed 7 | \\
        tools/svg_radar_chart.py - --scale minmax --markdown
    tools/svg_radar_chart.py - --axis accuracy --axis "latency_ms:lower"
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/svg-radar-chart/v1"
XMLNS = "http://www.w3.org/2000/svg"

PROTECTED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

# --- panel (docs/chart-palette-a11y.md) ------------------------------------
PAGE = "#0d1117"
CARD = "#161b22"
GRID = "#30363d"          # decorative rings/spokes: exempt from SC 1.4.11
TEXT = "#e6edf3"          # 16.02:1 vs PAGE
TICK = "#9fb0c6"          # ring ticks + axis direction notes
AXIS_LABEL = "#e6edf3"

# Okabe-Ito, lightened members only (thin-stroke rule, palette note section 4).
# Fixed assignment order: series k takes slot k, never a per-chart "prettiest".
SERIES_PALETTE = ("#56B4E9", "#F0E442", "#E69F00", "#009E73", "#D55E00")
SAFE_SERIES_MAX = 5       # all-pairs worst-case delta-E >= 11
HARD_SERIES_MAX = 8       # past this the hue slots repeat

DASH_PATTERNS = (None, "7 3", "2 3", "12 3 2 3", "4 2 1 2",
                 "9 3 3 3", "1 3", "5 2 2 2")
MARKER_SHAPES = ("circle", "square", "diamond", "triangle", "plus",
                 "tri-down", "cross", "hex")

ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")

AXIS_ALIASES = {"higher": "higher", "up": "higher", "max": "higher",
                "high": "higher", "bigger": "higher", "larger": "higher",
                "lower": "lower", "down": "lower", "min": "lower",
                "low": "lower", "smaller": "lower"}

# series keys that are metadata, not axis values, in the flat form
META_KEYS = ("name", "label", "model", "run", "notes", "id", "color")
DOC_KEYS = ("axes", "metrics", "series", "runs", "models", "rows")


# ---------------------------------------------------------------------------
# contract errors
# ---------------------------------------------------------------------------
class ContractError(Exception):
    """Input contract violation -> exit 2."""


class EmptyData(Exception):
    """Valid shape, nothing plottable -> exit 3."""


# ---------------------------------------------------------------------------
# colour / contrast math (L9)
# ---------------------------------------------------------------------------
def hex_rgb(hexc: str) -> tuple[int, int, int]:
    h = str(hexc).strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6 or any(c not in "0123456789abcdefABCDEF" for c in h):
        raise ContractError(f"not a hex colour: {hexc!r}")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def lin(channel: float) -> float:
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rel_luminance(hexc: str) -> float:
    r, g, b = (lin(float(v)) for v in hex_rgb(hexc))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = rel_luminance(a), rel_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def palette_audit(panel: str = PAGE) -> list[dict]:
    """Measured non-text contrast of every series hue against the panel."""
    return [{"hex": c, "vs_panel": round(contrast(c, panel), 3),
             "pass_3_to_1": contrast(c, panel) >= 3.0}
            for c in SERIES_PALETTE]


def text_contrast_audit() -> list[dict]:
    pairs = [(TEXT, PAGE), (TEXT, CARD), (TICK, CARD), (AXIS_LABEL, CARD)]
    return [{"fg": fg, "bg": bg, "ratio": round(contrast(fg, bg), 3),
             "pass_4_5": contrast(fg, bg) >= 4.5} for fg, bg in pairs]


# ---------------------------------------------------------------------------
# input contract (L1/L2)
# ---------------------------------------------------------------------------
def _num(value, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ContractError(f"{where}: value {value!r} is not a number")
    v = float(value)
    if math.isnan(v) or math.isinf(v):
        raise ContractError(f"{where}: value {v} is not finite")
    return v


def _axis_spec(raw) -> dict:
    """Normalise one axis declaration to {name, direction, [lo], [hi]}."""
    if isinstance(raw, str):
        name, _, direction = raw.partition(":")
        name, direction = name.strip(), direction.strip().lower()
    elif isinstance(raw, dict):
        name = str(raw.get("name") or raw.get("axis") or raw.get("label") or "")
        direction = str(raw.get("direction") or raw.get("sense") or
                        raw.get("better") or "").strip().lower()
    else:
        raise ContractError(f"axis spec {raw!r} is not a string or an object")
    if not name:
        raise ContractError("axis spec has an empty name")
    if not direction:
        direction = "higher"
    if direction not in AXIS_ALIASES:
        raise ContractError(
            f"axis {name!r}: direction {direction!r} is not one of "
            "higher|lower (aliases up/down/max/min/better/worse-sense words)")
    out: dict = {"name": name, "direction": AXIS_ALIASES[direction]}
    if isinstance(raw, dict):
        for src, dst in (("min", "lo"), ("lo", "lo"), ("max", "hi"), ("hi", "hi")):
            if raw.get(src) is not None:
                out[dst] = _num(raw[src], f"axis {name!r} {src}")
        if "lo" in out and "hi" in out and not out["lo"] < out["hi"]:
            raise ContractError(f"axis {name!r}: min {out['lo']} must be < "
                                f"max {out['hi']}")
    return out


def load_document(text: str, *, origin: str = "input") -> dict:
    """Accept the three input shapes and return {axes:[...], series:[...]}."""
    if not text.strip():
        raise EmptyData(f"{origin}: empty input")
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ContractError(f"{origin}: invalid JSON ({exc.msg} "
                            f"line {exc.lineno} column {exc.colno})")
    axes_raw: list = []
    series_raw: list = []
    if isinstance(doc, dict):
        axes_raw = list(doc.get("axes") or doc.get("metrics") or [])
        for key in ("series", "runs", "models", "rows"):
            if doc.get(key):
                series_raw = list(doc[key])
                break
        if not series_raw:
            # {series_name: {axis: value}} mapping form
            series_raw = [{"name": k, "values": v} for k, v in doc.items()
                          if isinstance(v, dict) and k not in DOC_KEYS]
    elif isinstance(doc, list):
        series_raw = doc
    else:
        raise ContractError(f"{origin}: expected a JSON object or array, got "
                            f"{type(doc).__name__}")
    return {"axes": axes_raw, "series": series_raw}


def build_model(source: str, *, axes_decl: list[str] | None = None,
                directions: dict[str, str] | None = None,
                scale: str = "fixed", vmin: float = 0.0, vmax: float = 1.0,
                max_series: int = SAFE_SERIES_MAX, clamp: bool = False,
                allow_incomplete: bool = False) -> dict:
    """Validate + normalise caller data into a plottable model, or raise."""
    doc = load_document(source)
    axes = [_axis_spec(a) for a in doc["axes"]]
    names = [a["name"] for a in axes]
    for decl in axes_decl or []:
        spec = _axis_spec(decl)
        if spec["name"] in names:
            idx = names.index(spec["name"])
            axes[idx]["direction"] = spec["direction"]
            for k in ("lo", "hi"):
                if k in spec:
                    axes[idx][k] = spec[k]
        else:
            axes.append(spec)
            names.append(spec["name"])
    directions = directions or {}
    for key, sense in directions.items():
        low = str(sense).strip().lower()
        if low not in AXIS_ALIASES:
            raise ContractError(f"--direction {key}: unknown sense {sense!r}")
        if key in names:
            axes[names.index(key)]["direction"] = AXIS_ALIASES[low]
        else:
            raise ContractError(f"--direction {key}: no such axis "
                                f"(known: {names})")
    names = [a["name"] for a in axes]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise ContractError(f"duplicate axis name(s): {dup}")
    if not axes:
        raise EmptyData("no axes declared (pass --axis NAME[:lower] or an "
                        "'axes' array in the input)")
    if len(axes) < 3:
        raise ContractError(f"need >= 3 axes for a radar, got {len(axes)} "
                            f"({names}): a 2-axis radar is a line segment")
    if scale not in ("fixed", "minmax"):
        raise ContractError(f"unknown scale {scale!r}")
    if scale == "fixed" and not vmin < vmax:
        raise ContractError(f"--vmin {vmin} must be < --vmax {vmax}")
    if scale == "fixed":
        for a in axes:
            a.setdefault("lo", vmin)
            a.setdefault("hi", vmax)
        for a in axes:
            if "lo" in a and "hi" in a and not a["lo"] < a["hi"]:
                raise ContractError(f"axis {a['name']!r}: min {a['lo']} must "
                                    f"be < max {a['hi']}")

    raw_series = doc["series"]
    if not isinstance(raw_series, list) or not raw_series:
        raise EmptyData("no series to plot")
    if len(raw_series) > HARD_SERIES_MAX:
        raise ContractError(
            f"{len(raw_series)} series exceeds the hard cap "
            f"{HARD_SERIES_MAX}: hue slots would repeat and two polygons "
            "would share one identity")
    if len(raw_series) > max_series:
        raise ContractError(
            f"{len(raw_series)} series exceeds --max-series {max_series}")

    rows: list[dict] = []
    for i, s in enumerate(raw_series):
        if not isinstance(s, dict):
            raise ContractError(f"series {i}: expected an object, got "
                                f"{type(s).__name__}")
        name = str(s.get("name") or s.get("label") or s.get("model") or
                   s.get("run") or f"series-{i}")
        values = s.get("values")
        if values is None:
            values = {k: v for k, v in s.items() if k not in META_KEYS}
        if not isinstance(values, dict):
            raise ContractError(f"series {name!r}: values must be an object")
        unknown = sorted(str(k) for k in values if k not in names)
        if unknown:
            raise ContractError(f"series {name!r}: value keys not declared as "
                                f"axes: {unknown}")
        row_vals: dict[str, float | None] = {}
        for a in axes:
            if a["name"] not in values:
                if not allow_incomplete:
                    raise ContractError(
                        f"series {name!r}: missing axis {a['name']!r} "
                        "(a gap is drawn as a centre vertex and reads as a "
                        "measured worst case; pass --allow-incomplete)")
                row_vals[a["name"]] = None
                continue
            row_vals[a["name"]] = _num(values[a["name"]],
                                       f"series {name!r} axis {a['name']!r}")
        rows.append({"name": name, "values": row_vals})
    seen = [r["name"] for r in rows]
    dup_s = sorted({n for n in seen if seen.count(n) > 1})
    if dup_s:
        raise ContractError(f"duplicate series name(s): {dup_s}")

    observed: dict[str, dict] = {}
    for a in axes:
        vals = [r["values"][a["name"]] for r in rows
                if r["values"][a["name"]] is not None]
        observed[a["name"]] = {"min": min(vals) if vals else None,
                               "max": max(vals) if vals else None}

    degenerate: list[str] = []
    out_of_range: list[dict] = []
    for idx, r in enumerate(rows):
        norm: dict[str, float | None] = {}
        for a in axes:
            v = r["values"][a["name"]]
            if v is None:
                norm[a["name"]] = None
                continue
            if scale == "fixed":
                lo, hi = a["lo"], a["hi"]
                z = (v - lo) / (hi - lo)
                if a["direction"] == "lower":
                    z = 1.0 - z
                if not 0.0 <= z <= 1.0:
                    if not clamp:
                        raise ContractError(
                            f"series {r['name']!r} axis {a['name']!r}: value "
                            f"{v} falls outside the declared range "
                            f"[{lo}, {hi}] (pass --clamp to saturate)")
                    out_of_range.append({"series": r["name"], "axis": a["name"],
                                         "value": v})
                    z = min(1.0, max(0.0, z))
            else:
                lo_b = observed[a["name"]]["min"]
                hi_b = observed[a["name"]]["max"]
                if lo_b is None:
                    norm[a["name"]] = None
                    continue
                if hi_b == lo_b:
                    if a["name"] not in degenerate:
                        degenerate.append(a["name"])
                    z = 0.5
                else:
                    z = (v - lo_b) / (hi_b - lo_b)
                    if a["direction"] == "lower":
                        z = 1.0 - z
            norm[a["name"]] = round(z, 6)
        r["normalized"] = norm
        present = [z for z in norm.values() if z is not None]
        r["mean_normalized"] = round(sum(present) / len(present), 6) if present else None
        r["color"] = SERIES_PALETTE[idx % len(SERIES_PALETTE)]
        r["dash"] = DASH_PATTERNS[idx % len(DASH_PATTERNS)]
        r["marker"] = MARKER_SHAPES[idx % len(MARKER_SHAPES)]

    return {
        "axes": [{"name": a["name"], "direction": a["direction"],
                  "lo": a.get("lo"), "hi": a.get("hi"),
                  "observed_min": observed[a["name"]]["min"],
                  "observed_max": observed[a["name"]]["max"]} for a in axes],
        "series": rows,
        "scale": scale,
        "degenerate_axes": degenerate,
        "out_of_range": out_of_range,
        "n_axes": len(axes),
        "n_series": len(rows),
        "over_safe_max": len(rows) > SAFE_SERIES_MAX,
        "model_axes": axes,
    }


# ---------------------------------------------------------------------------
# geometry (L5)
# ---------------------------------------------------------------------------
PANEL_W = 760
PANEL_H = 660
CX, CY, R = 250.0, 258.0, 168.0
RINGS = (0.25, 0.5, 0.75, 1.0)


def axis_angle(i: int, n: int) -> float:
    """Axis i's bearing: first axis straight up, then clockwise (L5)."""
    return -90.0 + i * 360.0 / n


def vertex(cx: float, cy: float, radius: float, angle_deg: float) -> tuple[float, float]:
    a = math.radians(angle_deg)
    return (round(cx + radius * math.cos(a), 2),
            round(cy + radius * math.sin(a), 2))


def polygon_area(points: list[tuple[float, float]]) -> float:
    """Shoelace |area| in user units (the monotonicity property of L10)."""
    total = 0.0
    k = len(points)
    for i in range(k):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % k]
        total += x1 * y2 - x2 * y1
    return abs(total) / 2.0


def series_points(model: dict) -> list[list[tuple[float, float]]]:
    n = model["n_axes"]
    out: list[list[tuple[float, float]]] = []
    for s in model["series"]:
        pts: list[tuple[float, float]] = []
        for i, a in enumerate(model["axes"]):
            z = s["normalized"][a["name"]]
            if z is None:
                continue          # gap: vertex skipped, polygon closes over it
            pts.append(vertex(CX, CY, R * z, axis_angle(i, n)))
        out.append(pts)
    return out


# ---------------------------------------------------------------------------
# markup helpers
# ---------------------------------------------------------------------------
def esc(value) -> str:
    """Escape exactly once: ampersand first so it never double-encodes."""
    s = str(value)
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return s.replace('"', "&quot;")


def fmt(value) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, float):
        if value.is_integer() and abs(value) < 1e15:
            return str(int(value))
        return f"{value:.6g}"
    return str(value)


def marker_svg(shape: str, x: float, y: float, r: float, color: str) -> str:
    """Marker geometry: the second redundant identity channel (L6).

    Every marker declares its own paint. SVG's initial fill is BLACK, so a
    shape relying on inheritance would vanish against a dark panel.
    """
    if shape == "circle":
        return (f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" '
                f'stroke="none" class="marker"/>')
    if shape == "square":
        return (f'<rect x="{x - r}" y="{y - r}" width="{2 * r}" '
                f'height="{2 * r}" fill="{color}" stroke="none" '
                f'class="marker"/>')
    if shape == "diamond":
        k = round(r * 1.25, 2)
        pts = (f"{x},{round(y - k, 2)} {round(x + k, 2)},{y} "
               f"{x},{round(y + k, 2)} {round(x - k, 2)},{y}")
        return f'<polygon points="{pts}" fill="{color}" stroke="none" class="marker"/>'
    if shape == "triangle":
        h = round(r * 1.2, 2)
        pts = (f"{x},{round(y - h, 2)} {round(x + h, 2)},{round(y + h * 0.7, 2)} "
               f"{round(x - h, 2)},{round(y + h * 0.7, 2)}")
        return f'<polygon points="{pts}" fill="{color}" stroke="none" class="marker"/>'
    if shape == "tri-down":
        h = round(r * 1.2, 2)
        pts = (f"{x},{round(y + h, 2)} {round(x + h, 2)},{round(y - h * 0.7, 2)} "
               f"{round(x - h, 2)},{round(y - h * 0.7, 2)}")
        return f'<polygon points="{pts}" fill="{color}" stroke="none" class="marker"/>'
    if shape == "plus":
        # Two <line> elements, never a <path>: tools/check_sparkline_contrast.py
        # pairs every <path>/<polyline> stroke in a file and grades same-hue
        # marker strokes as an indistinguishable series (S2, false positive).
        return (f'<line x1="{round(x - r, 2)}" y1="{y}" x2="{round(x + r, 2)}" '
                f'y2="{y}" stroke="{color}" stroke-width="1.8" '
                f'class="marker-line"/>'
                f'<line x1="{x}" y1="{round(y - r, 2)}" x2="{x}" '
                f'y2="{round(y + r, 2)}" stroke="{color}" stroke-width="1.8" '
                f'class="marker-line"/>')
    if shape == "cross":
        q = round(r * 0.72, 2)
        return (f'<line x1="{round(x - q, 2)}" y1="{round(y - q, 2)}" '
                f'x2="{round(x + q, 2)}" y2="{round(y + q, 2)}" '
                f'stroke="{color}" stroke-width="1.8" class="marker-line"/>'
                f'<line x1="{round(x - q, 2)}" y1="{round(y + q, 2)}" '
                f'x2="{round(x + q, 2)}" y2="{round(y - q, 2)}" '
                f'stroke="{color}" stroke-width="1.8" class="marker-line"/>')
    if shape == "hex":
        pts = " ".join("%.2f,%.2f" % vertex(x, y, r, -90 + k * 60)
                       for k in range(6))
        return f'<polygon points="{pts}" fill="{color}" stroke="none" class="marker"/>'
    raise ContractError(f"unknown marker shape {shape!r}")


def describe(model: dict, title: str) -> str:
    """The complete text alternative (L7)."""
    bits = [f"{title}: {model['n_series']} series plotted on "
            f"{model['n_axes']} axes"]
    bits.append("scale: " + ("absolute (fixed axis range)"
                             if model["scale"] == "fixed"
                             else "per-axis min-max across the plotted series"))
    bits.append("axes: " + "; ".join(
        f"{a['name']} ({a['direction']}-is-better"
        + (f", range {fmt(a['lo'])} to {fmt(a['hi'])}"
           if a.get("lo") is not None and a.get("hi") is not None else "")
        + ")" for a in model["axes"]))
    if model["degenerate_axes"]:
        bits.append("axes where every series ties, plotted at the neutral "
                    "middle ring: " + ", ".join(model["degenerate_axes"]))
    for s in model["series"]:
        cells = ", ".join(f"{a['name']}={fmt(s['values'][a['name']])}"
                          for a in model["axes"])
        bits.append(f"{s['name']}: {cells}; mean normalised "
                    f"{fmt(s['mean_normalized'])}")
    bits.append("Series are distinguished by colour, dash pattern and vertex "
                "marker shape; the table inside the graphic repeats every raw "
                "value as text.")
    return ". ".join(bits) + "."


# ---------------------------------------------------------------------------
# render (L6/L7/L8)
# ---------------------------------------------------------------------------
def render(model: dict, *, title: str = "Capability radar",
           ident: str = "radar", name: str | None = None,
           width: int = PANEL_W, height: int = PANEL_H,
           opaque: bool = True) -> tuple[str, list[dict]]:
    """Return ``(svg, violations)``; a violation means nothing was emitted."""
    if not ID_RE.match(ident):
        return "", [{"code": "bad_id",
                     "detail": f"--id {ident!r} must match [A-Za-z][A-Za-z0-9_-]*"}]
    if model["n_axes"] < 3:
        return "", [{"code": "too_few_axes", "detail": str(model["n_axes"])}]
    if not title.strip():
        return "", [{"code": "empty_title", "detail": ""}]
    label = name if name is not None else title
    if not label.strip():
        return "", [{"code": "empty_name", "detail": ""}]
    n = model["n_axes"]
    pts_by_series = series_points(model)
    tid, did = f"{ident}-t", f"{ident}-d"

    P: list[str] = [
        f'<svg xmlns="{XMLNS}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{esc(label)}" aria-describedby="{did}" '
        f'preserveAspectRatio="xMidYMid meet">',
        f'<title id="{tid}">{esc(title)}</title>',
        f'<desc id="{did}">{esc(describe(model, title))}</desc>',
    ]
    if opaque:
        P.append(f'<rect x="0" y="0" width="{width}" height="{height}" '
                 f'fill="{PAGE}"/>')

    P.append('<g class="plot">')
    # The plot disc carries no fill of its own: CARD (#161b22) against the PAGE
    # backdrop is 1.09:1, which would fail a --all-fills audit. The panel reads
    # as a region through its rim polygon and spokes instead.
    P.append(f'<circle cx="{CX}" cy="{CY}" r="{R}" fill="none" class="plot-disc"/>')
    for frac in RINGS:
        ring = " ".join("%.2f,%.2f" % vertex(CX, CY, R * frac, axis_angle(i, n))
                        for i in range(n))
        P.append(f'<polygon points="{ring}" fill="none" stroke="{GRID}" '
                 f'stroke-width="1" class="ring"/>')
    for i in range(n):
        x2, y2 = vertex(CX, CY, R, axis_angle(i, n))
        P.append(f'<line x1="{CX}" y1="{CY}" x2="{x2}" y2="{y2}" '
                 f'stroke="{GRID}" stroke-width="1" class="spoke"/>')
    for frac in RINGS:
        x, y = vertex(CX, CY, R * frac, -90)
        P.append(f'<text x="{round(x + 6, 2)}" y="{round(y - 4, 2)}" '
                 f'fill="{TICK}" font-size="10" class="tick">{frac:g}</text>')

    # Biggest silhouette first: paint order is by actual polygon area, so a
    # smaller series never hides behind a larger one. (Area is NOT monotone in
    # mean radius - it is superlinear per axis - hence geometry, not the mean.)
    order = sorted(range(len(model["series"])),
                   key=lambda k: -polygon_area(pts_by_series[k]))
    for k in order:
        s = model["series"][k]
        pts = pts_by_series[k]
        if not pts:
            continue
        joined = " ".join(f"{x},{y}" for x, y in pts)
        dash = f' stroke-dasharray="{s["dash"]}"' if s["dash"] else ""
        raw = ", ".join(f"{a['name']}={fmt(s['values'][a['name']])}"
                        for a in model["axes"])
        P.append(f'<g class="series" data-series="{esc(s["name"])}" '
                 f'data-marker="{s["marker"]}" '
                 f'data-dash="{s["dash"] or "solid"}">')
        P.append(f'<title>{esc(s["name"])}: {esc(raw)}</title>')
        P.append(f'<polygon points="{joined}" fill="{s["color"]}" '
                 f'fill-opacity="0.14" stroke="{s["color"]}" '
                 f'stroke-width="2.5"{dash} class="area"/>')
        for (mx, my) in pts:
            P.append(marker_svg(s["marker"], mx, my, 4.0, s["color"]))
        P.append('</g>')

    for i, a in enumerate(model["axes"]):
        ang = axis_angle(i, n)
        lx, ly = vertex(CX, CY, R + 24, ang)
        cos = math.cos(math.radians(ang))
        anchor = "start" if cos > 0.25 else ("end" if cos < -0.25 else "middle")
        dy = 12 if math.sin(math.radians(ang)) > 0.6 else 4
        arrow = "\u2193 lower is better" if a["direction"] == "lower" \
            else "\u2191 higher is better"
        P.append(f'<text x="{lx}" y="{round(ly + dy, 2)}" '
                 f'text-anchor="{anchor}" fill="{AXIS_LABEL}" font-size="12" '
                 f'font-weight="600" class="axis-label">{esc(a["name"])}</text>')
        P.append(f'<text x="{lx}" y="{round(ly + dy + 14, 2)}" '
                 f'text-anchor="{anchor}" fill="{TICK}" font-size="9" '
                 f'class="axis-direction">{esc(arrow)}</text>')
    P.append('</g>')

    lx0, ly0 = width - 262, 34
    first = model["axes"][0]
    scale_note = (f"absolute scale {fmt(first['lo'])}..{fmt(first['hi'])}"
                  if model["scale"] == "fixed" and first.get("lo") is not None
                  else "per-axis min-max scale" if model["scale"] == "minmax"
                  else "axis-declared scale")
    P.append(f'<text x="{lx0}" y="{ly0}" fill="{TEXT}" font-size="11" '
             f'font-weight="700" class="legend-title">{esc(scale_note)}</text>')
    for k, s in enumerate(model["series"]):
        y = ly0 + 22 + k * 22
        dash = f' stroke-dasharray="{s["dash"]}"' if s["dash"] else ""
        P.append(f'<g class="legend-item" data-series="{esc(s["name"])}">')
        P.append(f'<line x1="{lx0}" y1="{y}" x2="{lx0 + 34}" y2="{y}" '
                 f'stroke="{s["color"]}" stroke-width="2.5"{dash} '
                 f'class="legend-swatch"/>')
        P.append(marker_svg(s["marker"], round(lx0 + 17, 2), float(y), 4.0, s["color"]))
        P.append(f'<text x="{lx0 + 44}" y="{y + 4}" fill="{TEXT}" '
                 f'font-size="12" class="legend-label">'
                 f'{esc(s["name"])} (mean {esc(fmt(s["mean_normalized"]))})'
                 f'</text>')
        P.append('</g>')

    table_y = 470
    col_x0 = 26
    name_w = 150
    axes = model["axes"]
    col_w = (width - 2 * col_x0 - name_w) / max(1, len(axes) + 1)
    P.append(f'<text x="{col_x0}" y="{table_y - 18}" fill="{TEXT}" '
             f'font-size="12" font-weight="700" class="table-caption">'
             f'Raw values (text alternative to the polygons)</text>')
    P.append('<g class="data-table">')
    P.append(f'<text x="{col_x0}" y="{table_y}" fill="{TEXT}" font-size="11" '
             f'font-weight="700" class="th">series</text>')
    for j, a in enumerate(axes):
        x = round(col_x0 + name_w + j * col_w, 2)
        P.append(f'<text x="{x}" y="{table_y}" fill="{TEXT}" font-size="11" '
                 f'font-weight="700" class="th">{esc(a["name"])}</text>')
    x_mean = round(col_x0 + name_w + len(axes) * col_w, 2)
    P.append(f'<text x="{x_mean}" y="{table_y}" fill="{TEXT}" font-size="11" '
             f'font-weight="700" class="th">mean nrm</text>')
    for s in model["series"]:
        y = table_y + 20 + (list(model["series"]).index(s)) * 19
        P.append(f'<g class="row" data-series="{esc(s["name"])}">')
        P.append(f'<text x="{col_x0}" y="{y}" fill="{s["color"]}" '
                 f'font-size="11" font-weight="600" class="td">'
                 f'{esc(s["name"])}</text>')
        for j, a in enumerate(axes):
            x = round(col_x0 + name_w + j * col_w, 2)
            P.append(f'<text x="{x}" y="{y}" fill="{TEXT}" font-size="11" '
                     f'class="td">{esc(fmt(s["values"][a["name"]]))}</text>')
        P.append(f'<text x="{x_mean}" y="{y}" fill="{TEXT}" font-size="11" '
                 f'class="td">{esc(fmt(s["mean_normalized"]))}</text>')
        P.append('</g>')
    P.append('</g>')
    P.append('</svg>')
    return "".join(P), []


# ---------------------------------------------------------------------------
# payload
# ---------------------------------------------------------------------------
def summary(model: dict) -> dict:
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "scale": model["scale"],
        "n_axes": model["n_axes"],
        "n_series": model["n_series"],
        "degenerate_axes": model["degenerate_axes"],
        "out_of_range": model["out_of_range"],
        "series_over_safe_max": model["over_safe_max"],
        "safe_series_max": SAFE_SERIES_MAX,
        "axes": model["axes"],
        "series": [{"name": s["name"], "values": s["values"],
                    "normalized": s["normalized"],
                    "mean_normalized": s["mean_normalized"],
                    "color": s["color"], "dash": s["dash"] or "solid",
                    "marker": s["marker"]} for s in model["series"]],
        "contrast": {"series_vs_page": palette_audit(),
                     "text": text_contrast_audit()},
        "laws": "L1..L10 in the module docstring",
    }


def envelope(svg: str, model: dict, *, rc: int,
             problems: list[dict], failures: list[str]) -> str:
    payload = summary(model)
    payload["rc"] = rc
    payload["audit_problems"] = problems
    payload["gate_failures"] = failures
    payload["svg_bytes"] = len(svg.encode("utf-8"))
    return json.dumps(payload, ensure_ascii=False, allow_nan=False,
                      sort_keys=True)


# ---------------------------------------------------------------------------
# self-audit (L10)
# ---------------------------------------------------------------------------
def audit(svg: str, model: dict) -> list[dict]:
    """Re-read the emitted markup and check it against the model."""
    problems: list[dict] = []
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        return [{"law": "unparsable", "detail": str(exc)}]
    ns = "{" + XMLNS + "}"
    if root.tag not in ("svg", ns + "svg"):
        problems.append({"law": "root_not_svg", "detail": root.tag})
    if root.get("role") != "img":
        problems.append({"law": "role_missing", "detail": str(root.get("role"))})
    if not (root.get("aria-label") or "").strip():
        problems.append({"law": "aria_label_empty", "detail": ""})
    if root.get("width") or root.get("height"):
        problems.append({"law": "not_responsive",
                         "detail": f"width={root.get('width')} "
                                   f"height={root.get('height')}"})
    vb = (root.get("viewBox") or "").split()
    if len(vb) != 4:
        problems.append({"law": "viewbox_missing", "detail": root.get("viewBox")})
    else:
        try:
            _, _, vw, vh = (float(t) for t in vb)
            if vw <= 0 or vh <= 0:
                problems.append({"law": "viewbox_nonpositive",
                                 "detail": root.get("viewBox")})
        except ValueError:
            problems.append({"law": "viewbox_unparseable",
                             "detail": root.get("viewBox")})
    kids = list(root)
    if not kids or kids[0].tag not in ("title", ns + "title"):
        problems.append({"law": "title_not_first",
                         "detail": kids[0].tag if kids else "none"})
    if len(kids) < 2 or kids[1].tag not in ("desc", ns + "desc"):
        problems.append({"law": "desc_not_second",
                         "detail": kids[1].tag if len(kids) > 1 else "none"})
    ids = {el.get("id") for el in root.iter() if el.get("id")}
    for ref in (root.get("aria-describedby") or "").split():
        if ref not in ids:
            problems.append({"law": "dangling_describedby", "detail": ref})
    title_el = next((k for k in kids if k.tag in ("title", ns + "title")), None)
    desc_el = next((k for k in kids if k.tag in ("desc", ns + "desc")), None)
    title_text = "".join(title_el.itertext()) if title_el is not None else ""
    desc_text = "".join(desc_el.itertext()) if desc_el is not None else ""
    if not title_text.strip():
        problems.append({"law": "title_empty", "detail": ""})
    if not desc_text.strip():
        problems.append({"law": "desc_empty", "detail": ""})
    if desc_text.strip() and desc_text.strip() == title_text.strip():
        problems.append({"law": "desc_equals_title", "detail": title_text[:40]})

    areas: dict[str, float] = {}
    series_groups = [g for g in root.iter() if g.get("class") == "series"]
    plotted = [s for s in model["series"] if series_points(model)[
        list(model["series"]).index(s)]]
    if len(series_groups) != len(plotted):
        problems.append({"law": "series_group_count",
                         "detail": f"{len(series_groups)} != {len(plotted)}"})
    for g in series_groups:
        sname = g.get("data-series") or "?"
        polys = [c for c in g if c.tag in ("polygon", ns + "polygon")
                 and c.get("class") == "area"]
        if len(polys) != 1:
            problems.append({"law": "series_polygon_count",
                             "detail": f"{sname}: {len(polys)}"})
            continue
        pts = [p for p in (polys[0].get("points") or "").split() if p]
        row = next((s for s in model["series"] if s["name"] == sname), None)
        expected = len(pts) if row is None else sum(
            1 for a in model["axes"] if row["normalized"][a["name"]] is not None)
        if len(pts) != expected:
            problems.append({"law": "vertex_count",
                             "detail": f"{sname}: {len(pts)} != {expected}"})
        coords = []
        for p in pts:
            try:
                x, y = (float(t) for t in p.split(","))
            except ValueError:
                problems.append({"law": "vertex_unparseable",
                                 "detail": f"{sname}: {p}"})
                continue
            coords.append((x, y))
            if math.hypot(x - CX, y - CY) > R + 0.01:
                problems.append({"law": "vertex_outside_rim",
                                 "detail": f"{sname}: ({x},{y})"})
        radii = [round(math.hypot(x - CX, y - CY), 4) for (x, y) in coords]
        areas[sname] = polygon_area(coords)
        # radial fidelity: every vertex distance / R must equal its normalised
        # value (vertices are emitted in axis order, gaps skipped)
        if row is not None:
            expect = [row["normalized"][a["name"]] for a in model["axes"]]
            expect = [z for z in expect if z is not None]
            if len(expect) == len(radii):
                for z, rr in zip(expect, radii):
                    if abs(rr / R - z) > 0.005:
                        problems.append({"law": "vertex_radius",
                                         "detail": f"{sname}: r={rr} "
                                                   f"expected {z * R}"})
        if not g.get("data-marker") or not g.get("data-dash"):
            problems.append({"law": "missing_redundant_channel",
                             "detail": sname})
        if not [c for c in g if c.get("class") == "marker"
                or c.get("class") == "marker-line"]:
            problems.append({"law": "marker_channel_absent", "detail": sname})
    # AREA LAW. With n >= 3 axes at equal angular spacing, every triangle in the
    # shoelace sum shares the factor sin(2*pi/n) > 0, so area is
    # 1/2*sin(2*pi/n)*sum(r_i*r_i+1) and is therefore MONOTONE UNDER DOMINANCE:
    # if A is at least as good as B on every axis and strictly better on one,
    # A's polygon encloses B's. Area is NOT monotone in the MEAN radius (it is
    # superlinear in each r_i, so a spiky series can outrank a flat one with a
    # higher mean) - asserting the mean ordering here would be a false law.
    tol = 2.0
    names_drawn = [g.get("data-series") for g in series_groups]
    drawn = {s["name"]: s for s in model["series"] if s["name"] in names_drawn}
    gapped = any(v is None for s in model["series"]
                 for v in s["normalized"].values())
    if not gapped:
        for a_key in drawn:
            for b_key in drawn:
                if a_key == b_key:
                    continue
                va = drawn[a_key]["normalized"]
                vb = drawn[b_key]["normalized"]
                dominates = all(va[ax["name"]] >= vb[ax["name"]] - 1e-9
                                for ax in model["axes"]) and \
                    any(va[ax["name"]] > vb[ax["name"]] + 1e-9
                        for ax in model["axes"])
                if dominates and areas.get(a_key, 0.0) < areas.get(b_key, 0.0) - tol:
                    problems.append({"law": "area_order",
                                     "detail": f"{a_key} dominates {b_key} "
                                               f"but area {areas.get(a_key)} "
                                               f"< {areas.get(b_key)}"})
    for s in model["series"]:
        for a in model["axes"]:
            v = s["values"][a["name"]]
            if v is None:
                continue
            if fmt(v) not in desc_text:
                problems.append({"law": "value_missing_from_desc",
                                 "detail": f"{s['name']}/{a['name']}={fmt(v)}"})
    rows = [el for el in root.iter() if el.get("class") == "row"]
    if len(rows) != model["n_series"]:
        problems.append({"law": "table_rows",
                         "detail": f"{len(rows)} != {model['n_series']}"})
    labels = [el for el in root.iter() if el.get("class") == "axis-label"]
    if len(labels) != model["n_axes"]:
        problems.append({"law": "axis_label_count",
                         "detail": f"{len(labels)} != {model['n_axes']}"})
    directions = [el for el in root.iter()
                  if el.get("class") == "axis-direction"]
    if len(directions) != model["n_axes"]:
        problems.append({"law": "axis_direction_count",
                         "detail": f"{len(directions)} != {model['n_axes']}"})
    if "<script" in svg or "onerror=" in svg or "javascript:" in svg:
        problems.append({"law": "markup_injection", "detail": ""})
    for pair in palette_audit():
        if not pair["pass_3_to_1"]:
            problems.append({"law": "series_contrast",
                             "detail": f"{pair['hex']} {pair['vs_panel']}"})
    for pair in text_contrast_audit():
        if not pair["pass_4_5"]:
            problems.append({"law": "text_contrast",
                             "detail": f"{pair['fg']}/{pair['bg']} "
                                       f"{pair['ratio']}"})
    return problems


# ---------------------------------------------------------------------------
# gates
# ---------------------------------------------------------------------------
def run_gates(model: dict, *, min_mean: float | None, max_axes: int | None,
              require_no_degenerate: bool,
              problems: list[dict]) -> list[str]:
    failures: list[str] = []
    if min_mean is not None:
        for s in model["series"]:
            m = s["mean_normalized"]
            if m is not None and m < min_mean:
                failures.append(f"GATE FAIL {s['name']}: mean normalised "
                                f"{m:.4f} < --min-mean {min_mean:.4f}")
    if max_axes is not None and model["n_axes"] > max_axes:
        failures.append(f"GATE FAIL axes: {model['n_axes']} > --max-axes "
                        f"{max_axes} (axis labels collide past ~10)")
    if require_no_degenerate and model["degenerate_axes"]:
        failures.append("GATE FAIL degenerate axes present: "
                        + ", ".join(model["degenerate_axes"]))
    for p in problems:
        failures.append(f"AUDIT FAIL {p['law']}: {p['detail']}")
    return failures


# ---------------------------------------------------------------------------
# deterministic fixture
# ---------------------------------------------------------------------------
DEFAULT_AXES = ["accuracy", "groundedness", "latency_ms", "cost_usd",
                "safety", "refusals", "format_validity", "latency_p95"]
LOWER_AXES = ("latency", "cost", "refusals", "p95", "error", "toxicity")


def is_lower_better(name: str) -> bool:
    low = name.lower()
    return any(t in low for t in LOWER_AXES)


def generate(n_series: int, *, n_axes: int = 6, seed: int = 0) -> str:
    """Deterministic demo payload that round-trips through the CLI."""
    import random
    if n_series < 1:
        raise ContractError("--generate needs N >= 1")
    if n_axes < 3:
        raise ContractError("--generate needs --axes >= 3")
    if n_series > HARD_SERIES_MAX:
        raise ContractError(f"--generate N exceeds the hard cap "
                            f"{HARD_SERIES_MAX}")
    rng = random.Random(seed)
    names = (DEFAULT_AXES * ((n_axes // len(DEFAULT_AXES)) + 1))[:n_axes]
    if len(names) < n_axes:                     # pragma: no cover - defensive
        names += [f"axis-{i}" for i in range(len(names), n_axes)]
    axes = []
    for nm in names:
        lower = is_lower_better(nm)
        axes.append({"name": nm, "direction": "lower" if lower else "higher",
                     "min": 0.0, "max": 1000.0 if lower else 1.0})
    series = []
    for k in range(n_series):
        values = {}
        for a in axes:
            hi = a["max"]
            values[a["name"]] = round(rng.uniform(0.05 * hi, hi), 4)
        series.append({"name": f"model-{k + 1:02d}", "values": values})
    return json.dumps({"axes": axes, "series": series})


# ---------------------------------------------------------------------------
# Markdown alternative
# ---------------------------------------------------------------------------
def to_markdown(model: dict) -> str:
    axes = model["axes"]
    head = "| series | " + " | ".join(
        esc(a["name"]).replace("|", "\\|") for a in axes) + " | mean nrm |"
    sep = "|" + "---|" * (len(axes) + 2)
    lines = [head, sep]
    for s in model["series"]:
        cells = [esc(s["name"]).replace("|", "\\|")]
        cells += [esc(fmt(s["values"][a["name"]]).replace("|", "\\|"))
                  for a in axes]
        cells.append(esc(fmt(s["mean_normalized"])))
        lines.append("| " + " | ".join(cells) + " |")
    scale = ("absolute fixed scale" if model["scale"] == "fixed"
             else "per-axis min-max scale")
    out = "\n".join(lines) + "\n\nScale: " + scale + ". Directions: " + ", ".join(
        f"{a['name']} {a['direction']}-is-better" for a in axes)
    if model["degenerate_axes"]:
        out += "\n\nDegenerate axes (every series ties; plotted neutral): " + \
            ", ".join(model["degenerate_axes"])
    if model["over_safe_max"]:
        out += (f"\n\nADVISORY: {model['n_series']} series exceeds the "
                f"all-pairs CVD-safe clique of {SAFE_SERIES_MAX}; facet the "
                "chart or drop a series.")
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def refuse_protected(path: str) -> None:
    s = str(Path(path).expanduser())
    for root in PROTECTED_ROOTS:
        if s == root or s.startswith(root + "/") or \
                str(Path(s).resolve()).startswith(root + "/"):
            raise ContractError("input path is inside a protected archive")


def parse_directions(items: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for it in items:
        name, sep, sense = it.partition("=")
        if not sep or not name.strip() or not sense.strip():
            raise ContractError(f"--direction wants NAME=SENSE, got {it!r}")
        out[name.strip()] = sense.strip()
    return out


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="svg_radar_chart.py",
        description="Accessible multi-axis SVG radar chart builder "
                    "(stdlib-only, offline, deterministic).")
    ap.add_argument("input", nargs="?", default="-",
                    help="JSON path, or '-' for stdin (default)")
    ap.add_argument("--axis", action="append", dest="axes",
                    metavar="NAME[:sense]",
                    help="declare an axis and/or force its direction")
    ap.add_argument("--direction", action="append", dest="directions",
                    metavar="NAME=SENSE", help="override an axis direction")
    ap.add_argument("--scale", choices=("fixed", "minmax"), default="fixed")
    ap.add_argument("--vmin", type=float, default=0.0)
    ap.add_argument("--vmax", type=float, default=1.0)
    ap.add_argument("--clamp", action="store_true",
                    help="saturate out-of-range values instead of failing")
    ap.add_argument("--allow-incomplete", action="store_true",
                    help="draw a missing axis value as a skipped vertex")
    ap.add_argument("--max-series", type=int, default=SAFE_SERIES_MAX,
                    help=f"series cap (default {SAFE_SERIES_MAX}, hard max "
                         f"{HARD_SERIES_MAX})")
    ap.add_argument("--title", default="Capability radar")
    ap.add_argument("--name", help="short aria-label override")
    ap.add_argument("--id", dest="ident", default="radar")
    ap.add_argument("--width", type=int, default=PANEL_W)
    ap.add_argument("--height", type=int, default=PANEL_H)
    ap.add_argument("--transparent", action="store_true",
                    help="omit the opaque page backdrop rect")
    ap.add_argument("--out", help="write the SVG to this path")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="emit the JSON envelope instead of raw SVG")
    ap.add_argument("--markdown", action="store_true",
                    help="emit the text table as Markdown instead of SVG")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--check", action="store_true",
                    help="run the L10 self-audit on the emitted SVG")
    ap.add_argument("--min-mean", type=float,
                    help="gate: every series mean normalised >= F")
    ap.add_argument("--max-axes", type=int, help="gate: axis count <= N")
    ap.add_argument("--require-no-degenerate", action="store_true",
                    help="gate: fail when an axis has no spread")
    ap.add_argument("--generate", type=int, metavar="N",
                    help="print a deterministic N-series fixture and exit")
    ap.add_argument("--axes", type=int, default=6, metavar="N",
                    help="axis count for --generate (default 6)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--version", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.version:
        print(VERSION)
        return 0
    if not 1 <= args.max_series <= HARD_SERIES_MAX:
        print(f"ERROR: --max-series must be 1..{HARD_SERIES_MAX}",
              file=sys.stderr)
        return 2
    if args.generate is not None:
        try:
            sys.stdout.write(generate(args.generate, n_axes=args.axes,
                                      seed=args.seed) + "\n")
        except ContractError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        return 0

    try:
        src = args.input
        if src == "-":
            text = sys.stdin.read()
        else:
            refuse_protected(src)
            text = Path(src).expanduser().read_text(encoding="utf-8")
        model = build_model(text, axes_decl=args.axes,
                            directions=parse_directions(args.directions or []),
                            scale=args.scale, vmin=args.vmin, vmax=args.vmax,
                            max_series=args.max_series, clamp=args.clamp,
                            allow_incomplete=args.allow_incomplete)
    except ContractError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except EmptyData as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"ERROR: cannot read {args.input}: {exc.strerror or exc}",
              file=sys.stderr)
        return 2

    svg, violations = render(model, title=args.title, ident=args.ident,
                             name=args.name, width=args.width,
                             height=args.height,
                             opaque=not args.transparent)
    if violations:
        for v in violations:
            print(f"ERROR: {v['code']}: {v['detail']}", file=sys.stderr)
        return 2

    problems = audit(svg, model) if args.check else []
    failures = run_gates(model, min_mean=args.min_mean, max_axes=args.max_axes,
                         require_no_degenerate=args.require_no_degenerate,
                         problems=problems)
    rc = 1 if failures else 0

    if args.out:
        try:
            out_path = Path(args.out).expanduser()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(svg, encoding="utf-8")
        except OSError as exc:
            print(f"ERROR: cannot write {args.out}: {exc.strerror or exc}",
                  file=sys.stderr)
            return 2

    if args.as_json:
        sys.stdout.write(envelope(svg, model, rc=rc, problems=problems,
                                  failures=failures) + "\n")
    elif args.markdown:
        sys.stdout.write(to_markdown(model) + "\n")
    elif not args.out:
        sys.stdout.write(svg + "\n")

    if not args.quiet:
        if model["over_safe_max"]:
            print(f"ADVISORY: {model['n_series']} series exceeds the "
                  f"all-pairs CVD-safe clique ({SAFE_SERIES_MAX}); hue/dash/"
                  "shape channels still differ but hue pairs are risky",
                  file=sys.stderr)
        if model["degenerate_axes"]:
            print("NOTE: degenerate axes plotted neutral: "
                  + ", ".join(model["degenerate_axes"]), file=sys.stderr)
        if args.out and not args.as_json and not args.markdown:
            print(f"WROTE {args.out} ({len(svg.encode('utf-8'))} B)",
                  file=sys.stderr)
        for line in failures:
            print(line, file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
