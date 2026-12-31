#!/usr/bin/env python3
"""Accessible min/median/max range-band SVG sparkline (stdlib only).

Reads a numeric series from JSONL (``--field``, default ``value``) or a
JSON list / ``{"values": [...]}`` document, and renders a compact SVG:
a shaded band spanning min..max, a median line, the series polyline,
and labelled min/median/max markers. Root carries ``role="img"`` with
``<title>``/``<desc>`` as first children (stats in the desc and in
``data-min``/``data-median``/``data-max``/``data-n``), so the chart is
usable without colour or sight. No ``<script>``, no external resources.

Usage:
    python3 tools/svg_range_spark.py --input series.jsonl [--field value]
        [--title TEXT] [--unit TEXT] [--output PATH]
        [--width 320] [--height 120]
Exit 0 ok, 2 bad input.
"""
import argparse
import html
import json
import math
import statistics
import sys
from pathlib import Path

_PLOT = (24, 12, 296, 84)  # x, y, w, h inside a 320x120 canvas


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def load_values(path, field="value"):
    """Return the numeric series from a JSONL or JSON file."""
    text = Path(path).read_text(encoding="utf-8")
    if str(path).endswith(".jsonl"):
        values = []
        for lineno, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{lineno}: bad JSON: {exc}") from exc
            if not isinstance(row, dict) or field not in row:
                raise ValueError(f"{path}:{lineno}: missing field {field!r}")
            if not _is_number(row[field]):
                raise ValueError(f"{path}:{lineno}: {field} not finite number: {row[field]!r}")
            values.append(float(row[field]))
        return values
    doc = json.loads(text)
    if isinstance(doc, dict):
        doc = doc.get("values")
    if not isinstance(doc, list) or not doc:
        raise ValueError(f"{path}: expected non-empty JSON list or {{'values': [...]}}")
    if not all(_is_number(v) for v in doc):
        raise ValueError(f"{path}: all values must be finite numbers")
    return [float(v) for v in doc]


def compute_stats(values):
    """Return {n, min, median, max} for a non-empty numeric series."""
    if not values:
        raise ValueError("series must be non-empty")
    if not all(_is_number(v) for v in values):
        raise ValueError("all values must be finite numbers")
    return {"n": len(values), "min": min(values),
            "median": statistics.median(values), "max": max(values)}


def _fmt(v):
    return f"{v:.4g}"


def render_svg(values, title="Range sparkline", unit=""):
    """Return an accessible SVG string for a validated numeric series."""
    stats = compute_stats(values)
    lo, hi = stats["min"], stats["max"]
    if lo == hi:  # constant series: expand domain so the band is drawable
        lo, hi = lo - 1.0, hi + 1.0
    x0, y0, w, h = _PLOT

    def y(v):
        return y0 + (hi - v) / (hi - lo) * h

    def x(i):
        return x0 if len(values) == 1 else x0 + i / (len(values) - 1) * w

    band_top, band_bottom = y(stats["max"]), y(stats["min"])
    points = " ".join(f"{_fmt(x(i))},{_fmt(y(v))}" for i, v in enumerate(values))
    suffix = f" {unit}" if unit else ""
    desc = (f"Range sparkline: n={stats['n']}, min {_fmt(stats['min'])}{suffix}, "
            f"median {_fmt(stats['median'])}{suffix}, max {_fmt(stats['max'])}{suffix}.")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="120" '
        f'viewBox="0 0 320 120" role="img" aria-label="{html.escape(title)}" '
        f'data-min="{_fmt(stats["min"])}" data-median="{_fmt(stats["median"])}" '
        f'data-max="{_fmt(stats["max"])}" data-n="{stats["n"]}">',
        f"<title>{html.escape(title)}</title>",
        f"<desc>{html.escape(desc)}</desc>",
        f'<rect x="{x0}" y="{_fmt(band_top)}" width="{w}" height="{_fmt(max(band_bottom - band_top, 0.5))}" '
        'fill="#58a6ff" fill-opacity="0.25" data-band="min-max"/>',
        f'<line x1="{x0}" y1="{_fmt(y(stats["median"]))}" x2="{x0 + w}" '
        f'y2="{_fmt(y(stats["median"]))}" stroke="#d29922" stroke-width="2" data-line="median"/>',
        f'<polyline points="{points}" fill="none" stroke="#58a6ff" stroke-width="1.5" data-line="series"/>',
    ]
    for label, value in (("min", stats["min"]), ("median", stats["median"]), ("max", stats["max"])):
        # Even-n median is an average, not a sample: centre its marker.
        mx = _fmt(x(values.index(value))) if value in values else _fmt(x0 + w / 2)
        parts.append(
            f'<circle cx="{mx}" cy="{_fmt(y(value))}" r="3" '
            f'fill="#ffffff" stroke="#1f6feb" data-marker="{label}" data-value="{_fmt(value)}">'
            f"<title>{label}: {_fmt(value)}{suffix}</title></circle>")
    parts.append(f'<text x="{x0}" y="116" font-size="9" fill="#8b949e">{html.escape(title)} '
                 f'— min {_fmt(stats["min"])}{suffix} · median {_fmt(stats["median"])}{suffix} '
                 f'· max {_fmt(stats["max"])}{suffix} (n={stats["n"]})</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", required=True, help="JSONL (field) or JSON list/values file")
    ap.add_argument("--field", default="value", help="JSONL field to read (default: value)")
    ap.add_argument("--title", default="Range sparkline")
    ap.add_argument("--unit", default="", help="unit suffix for labels, e.g. 'ms'")
    ap.add_argument("--output", default=None, help="write SVG here (default: stdout)")
    args = ap.parse_args(argv)
    try:
        values = load_values(args.input, field=args.field)
    except (OSError, ValueError) as exc:
        print(f"svg_range_spark: {exc}", file=sys.stderr)
        return 2
    svg = render_svg(values, title=args.title, unit=args.unit)
    if args.output:
        Path(args.output).write_text(svg, encoding="utf-8")
    else:
        sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
