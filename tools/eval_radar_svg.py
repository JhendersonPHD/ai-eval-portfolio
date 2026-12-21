#!/usr/bin/env python3
"""Wave 87 — interactive eval-run comparison radar SVG generator CLI.

Offline, stdlib-only, deterministic: three synthetic eval runs (no RNG,
no clock) compared on five axes — accuracy, groundedness, latency, cost,
safety — rendered as an accessible dark-theme multi-axis radar SVG
plus a JSON envelope (schema l3-portfolio/eval-radar/v1).

A11y pattern follows tools/latency_boxplot_svg.py (wave precedent):
root <svg role="img" aria-labelledby="lb-title lb-desc"> resolving to
<title id>/<desc id> first two children; per-series <g class="series">
carries a <title> with the FULL raw metric vector; the root <desc>
enumerates every run's raw values so the chart is readable without
graphics.

Laws pinned by test_eval_radar_svg_pins.py:
  - normalization per axis is min-max across the compared runs, with
    lower-is-better axes (latency, cost) INVERTED:
    higher: (v - min) / (max - min); lower: (max - v) / (max - min);
    the axis best run normalizes to exactly 1.0 and the worst to 0.0;
  - degenerate-axis law: an axis where every run ties (max == min)
    normalizes ALL runs to 0.5 (neutral middle ring — no signal, no
    fake winner);
  - angle law: axis i sits at -90deg + i * 360/n (first axis straight
    up, clockwise); radius = R * normalized; coordinates rounded to
    exactly 2 decimals (byte-deterministic geometry);
  - rings at 0.25/0.5/0.75/1.0 of R; one spoke per axis;
  - fail-closed: negative metric values and missing axis keys raise
    ValueError naming the run/axis.

Provenance: radar/spider charts compare runs across heterogeneous
normalized axes; the lower-is-better inversion is the standard charting
convention (see the lightdash "Invert Y-axis scale" issue
https://github.com/lightdash/lightdash/issues/22070 for the same
direction problem on bars). Cited live 2026-12-21 via
ops/research/search_hub.py.
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "eval-radar"
SCHEMA = "l3-portfolio/eval-radar/v1"

# House dark-mode palette (wave-79 / latency-boxplot precedent).
BG = "#0f1319"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
SERIES_COLORS = ["#5b9dff", "#34d399", "#c792ea"]  # blue / green / violet

# (axis name, direction). direction "lower" = lower-is-better (inverted).
AXES = [
    ("accuracy", "higher"),
    ("groundedness", "higher"),
    ("latency", "lower"),
    ("cost", "lower"),
    ("safety", "higher"),
]

# Fixed synthetic census: three eval runs, raw metric values.
SYNTHETIC_RUNS = [
    {"name": "baseline-v1",
     "accuracy": 0.71, "groundedness": 0.64, "latency": 1850.0,
     "cost": 0.021, "safety": 0.88},
    {"name": "candidate-v2",
     "accuracy": 0.83, "groundedness": 0.79, "latency": 1420.0,
     "cost": 0.027, "safety": 0.91},
    {"name": "judge-repaired",
     "accuracy": 0.80, "groundedness": 0.86, "latency": 2100.0,
     "cost": 0.034, "safety": 0.85},
]

LAWS = [
    "normalization is min-max across the compared runs per axis; lower-is-better axes (latency, cost) INVERTED: higher (v-min)/(max-min), lower (max-v)/(max-min)",
    "axis-best run normalizes to exactly 1.0; axis-worst to exactly 0.0",
    "degenerate-axis law: max == min on an axis normalizes ALL runs to 0.5 (neutral middle ring — no signal, no fake winner)",
    "set-relative caveat (adversary review 2026-12-21): min-max is relative to the compared run set; adding a run rescales every axis. Raw values always ride along in <desc> and per-series <title>, so the chart never hides the absolute numbers.",
    "angle law: axis i at -90deg + i*360/n (first axis straight up, clockwise); radius = R * normalized; coordinates rounded to exactly 2 decimals",
    "rings at 0.25/0.5/0.75/1.0 of R; one spoke per axis; per-series <title> and root <desc> carry every raw value (numbers, never graphics alone)",
    "fail-closed: negative metric values and missing axis keys raise ValueError naming the run/axis",
]

PROVENANCE = [
    "https://github.com/lightdash/lightdash/issues/22070 — the lower-is-better inversion is a standing charting convention (search result, cited 2026-12-21).",
    "tools/latency_boxplot_svg.py (wave precedent) — root role=img + aria-labelledby title/desc and per-series <title> a11y pattern.",
    "https://fastminify.com/en/blog/svg-accessibility-title-desc-validation — <title>+<desc> validation pattern for role=img SVGs (search result, cited 2026-12-21).",
]

SIZE = 640
R = 210


def esc(s: str) -> str:
    return html_mod.escape(str(s), quote=True)


def fmt(v: float) -> str:
    return ("%g" % v)


def axis_bounds(runs: list[dict]) -> dict:
    """Per-axis (min, max, direction, unit-agnostic). Fail-closed."""
    bounds = {}
    for axis, direction in AXES:
        vals = []
        for r in runs:
            if axis not in r:
                raise ValueError(f"run {r.get('name', '?')}: missing axis '{axis}'")
            v = r[axis]
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                raise ValueError(f"run {r['name']}: {axis} is not numeric")
            if v < 0:
                raise ValueError(f"run {r['name']}: {axis}={v} negative")
            vals.append(float(v))
        bounds[axis] = (min(vals), max(vals), direction)
    return bounds


def normalized(runs: list[dict]) -> list[dict]:
    """Per-run normalized vectors in AXES order, [0, 1] each."""
    bounds = axis_bounds(runs)
    out = []
    for r in runs:
        vec = []
        for axis, _direction in AXES:
            lo, hi, direction = bounds[axis]
            if hi == lo:
                vec.append(0.5)  # degenerate-axis law
                continue
            v = float(r[axis])
            if direction == "higher":
                z = (v - lo) / (hi - lo)
            else:
                z = (hi - v) / (hi - lo)
            if not 0.0 <= z <= 1.0:
                raise ValueError(f"run {r['name']}: {axis} normalized {z} outside [0, 1]")
            vec.append(z)
        out.append({"name": r["name"], "normalized": vec})
    return out


def build_summary() -> dict:
    bounds = axis_bounds(SYNTHETIC_RUNS)
    return {
        "schema": SCHEMA,
        "axes": [{"name": a, "direction": d,
                  "min": bounds[a][0], "max": bounds[a][1]}
                 for a, d in AXES],
        "runs": [{"name": r["name"], "raw": {a: r[a] for a, _ in AXES}}
                 for r in SYNTHETIC_RUNS],
        "normalized": normalized(SYNTHETIC_RUNS),
        "laws": LAWS,
        "provenance": PROVENANCE,
    }


def _point(cx: float, cy: float, radius: float, angle_deg: float) -> tuple:
    a = math.radians(angle_deg)
    return (round(cx + radius * math.cos(a), 2),
            round(cy + radius * math.sin(a), 2))


def render_svg(title: str = "Eval-run comparison radar",
               runs: list[dict] | None = None) -> str:
    runs = SYNTHETIC_RUNS if runs is None else runs
    n = len(AXES)
    vecs = normalized(runs)
    cx = cy = SIZE // 2
    parts: list[str] = []
    parts.append(
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
        'viewBox="0 0 %d %d" role="img" aria-labelledby="lb-title lb-desc">'
        % (SIZE, SIZE, SIZE, SIZE))
    parts.append('<title id="lb-title">%s</title>' % esc(title))
    desc_bits = "; ".join(
        "%s: %s" % (r["name"], ", ".join(
            f"{a}={fmt(r[a])}" for a, _ in AXES))
        for r in runs)
    parts.append('<desc id="lb-desc">Radar comparing %d eval runs on %d '
                 'normalized axes; lower-is-better axes (latency, cost) '
                 'inverted. %s</desc>' % (len(runs), n, esc(desc_bits)))
    parts.append('<rect width="%d" height="%d" fill="%s"/>' % (SIZE, SIZE, BG))

    # grid rings + spokes + axis labels
    for frac in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join(
            "%.2f,%.2f" % _point(cx, cy, R * frac, -90 + i * 360 / n)
            for i in range(n))
        parts.append('<polygon points="%s" fill="none" stroke="%s" '
                     'stroke-width="1"/>' % (pts, GRID))
    for i, (axis, direction) in enumerate(AXES):
        x2, y2 = _point(cx, cy, R, -90 + i * 360 / n)
        parts.append('<line x1="%d" y1="%d" x2="%.2f" y2="%.2f" stroke="%s" '
                     'stroke-width="1"/>' % (cx, cy, x2, y2, GRID))
        lx, ly = _point(cx, cy, R + 22, -90 + i * 360 / n)
        cos = math.cos(math.radians(-90 + i * 360 / n))
        anchor = "start" if cos > 0.1 else ("end" if cos < -0.1 else "middle")
        parts.append('<text x="%.2f" y="%.2f" fill="%s" font-size="13" '
                     'text-anchor="%s" font-family="system-ui, sans-serif">'
                     '%s%s</text>'
                     % (lx, ly + 4, TEXT, anchor, esc(axis),
                        " (lower better)" if direction == "lower" else ""))

    # series polygons (each a <g class="series"> with full-value <title>)
    for s, (r, entry) in enumerate(zip(runs, vecs)):
        vec = entry["normalized"]
        color = SERIES_COLORS[s % len(SERIES_COLORS)]
        parts.append('<g class="series">')
        parts.append("<title>%s: %s</title>" % (
            esc(r["name"]),
            ", ".join(f"{a}={fmt(r[a])}" for a, _ in AXES)))
        pts = " ".join(
            "%.2f,%.2f" % _point(cx, cy, R * vec[i], -90 + i * 360 / n)
            for i in range(n))
        parts.append('<polygon points="%s" fill="%s" fill-opacity="0.18" '
                     'stroke="%s" stroke-width="2.5"/>' % (pts, color, color))
        for i in range(n):
            vx, vy = _point(cx, cy, R * vec[i], -90 + i * 360 / n)
            parts.append('<circle cx="%.2f" cy="%.2f" r="3" fill="%s"/>'
                         % (vx, vy, color))
        parts.append("</g>")

    # legend
    ly = SIZE - 24
    for s, r in enumerate(runs):
        color = SERIES_COLORS[s % len(SERIES_COLORS)]
        lx = 40 + s * 200
        parts.append('<rect x="%d" y="%d" width="14" height="14" rx="3" '
                     'fill="%s"/>' % (lx, ly - 11, color))
        parts.append('<text x="%d" y="%d" fill="%s" font-size="13" '
                     'font-family="system-ui, sans-serif">%s</text>'
                     % (lx + 20, ly, TEXT, esc(r["name"])))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def write_artifacts(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = build_summary()
    paths = {
        "json": out_dir / "eval_radar.json",
        "svg": out_dir / "eval_radar.svg",
    }
    paths["json"].write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    paths["svg"].write_text(render_svg(), encoding="utf-8")
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", default=str(RUN_DIR))
    ap.add_argument("--json", action="store_true",
                    help="print the summary envelope instead of the census line")
    args = ap.parse_args(argv)
    summary = build_summary()
    write_artifacts(Path(args.out_dir))
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        best = max(summary["normalized"],
                   key=lambda v: sum(v["normalized"]))
        print(f"EVAL-RADAR: runs={len(SYNTHETIC_RUNS)} axes={len(AXES)} "
              f"| best mean-normalized={best['name']} "
              f"({sum(best['normalized']) / len(AXES):.4f}) | "
              f"wrote eval_radar.{{svg,json}} to {args.out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
