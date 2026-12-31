#!/usr/bin/env python3
"""Accessible SVG legend block for benchmark charts (stdlib only).

Reads a JSON list of entry labels (or ``{"entries": [...]}``), where an
entry is a string or ``{"label": ..., "color": "#RRGGBB"}``, and emits
an SVG ``<g role="list">`` legend. Entries without a colour get the
Okabe-Ito colourblind-safe palette (cycled), and every entry also gets
a distinct dash pattern (solid, dashed, dotted, ...) so series are
distinguishable without colour alone. Each item carries a ``<title>``
and ``role="listitem"``; the root is ``role="img"`` with an
``aria-label``. No ``<script>``, no external resources.

Usage:
    python3 tools/benchmark_legend.py --input entries.json [--output PATH]
        [--title TEXT] [--json]
Exit 0 ok, 2 bad input.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

# Okabe-Ito colourblind-safe palette (https://doi.org/10.1167/iovs.08-2137).
PALETTE = ("#E69F00", "#56B4E9", "#009E73", "#F0E442",
           "#0072B2", "#D55E00", "#CC79A7", "#000000")
# Distinct stroke patterns, cycled with the palette.
PATTERNS = ("solid", "dashed", "dotted", "dashdot", "longdash", "dashdotdot",
            "sparse-dash", "longdashdot")
_DASHARRAY = {"solid": None, "dashed": "6 3", "dotted": "1.5 3",
              "dashdot": "6 3 1.5 3", "longdash": "10 3",
              "dashdotdot": "6 3 1.5 3 1.5 3", "sparse-dash": "4 6",
              "longdashdot": "10 3 1.5 3"}
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def assign_entries(entries):
    """Validate raw entries; return [{label, color, pattern}] in order."""
    if not isinstance(entries, list) or not entries:
        raise ValueError("entries must be a non-empty list")
    seen, assigned = set(), []
    for i, entry in enumerate(entries):
        if isinstance(entry, str):
            label, color = entry, None
        elif isinstance(entry, dict) and isinstance(entry.get("label"), str):
            label, color = entry["label"], entry.get("color")
        else:
            raise ValueError(f"entry {i} must be a label string or {{label, color}}")
        if not label.strip():
            raise ValueError(f"entry {i} label must be non-empty")
        if label in seen:
            raise ValueError(f"duplicate label: {label!r}")
        seen.add(label)
        if color is not None and not (isinstance(color, str) and _HEX_RE.match(color)):
            raise ValueError(f"label {label!r}: color must be #RRGGBB, got {color!r}")
        assigned.append({"label": label, "color": color or PALETTE[i % len(PALETTE)],
                         "pattern": PATTERNS[i % len(PATTERNS)]})
    return assigned


def load_entries(path):
    """Return the raw entries list from a JSON file."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return doc.get("entries") if isinstance(doc, dict) else doc


def render_legend_svg(assigned, title="Legend"):
    """Return an accessible SVG legend string for assigned entries."""
    height = 24 + 22 * len(assigned)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="{height}" '
        f'viewBox="0 0 320 {height}" role="img" aria-label="{html.escape(title)}">',
        f"<title>{html.escape(title)}</title>",
        f'<g role="list" aria-label="{html.escape(title)}">',
    ]
    for i, entry in enumerate(assigned):
        y = 24 + 22 * i
        dash = _DASHARRAY[entry["pattern"]]
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<g role="listitem" data-label="{html.escape(entry["label"])}" '
            f'data-color="{entry["color"]}" data-pattern="{entry["pattern"]}">'
            f"<title>{html.escape(entry['label'])} ({entry['color']}, {entry['pattern']})</title>"
            f'<rect x="12" y="{y - 8}" width="16" height="10" fill="{entry["color"]}" '
            f'data-swatch="fill"/>'
            f'<line x1="12" y1="{y - 3}" x2="28" y2="{y - 3}" stroke="{entry["color"]}" '
            f'stroke-width="2.5"{dash_attr} data-swatch="line"/>'
            f'<text x="36" y="{y}" font-size="12" fill="#24292f">'
            f"{html.escape(entry['label'])}</text></g>")
    parts.append("</g></svg>")
    return "\n".join(parts) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", required=True, help="JSON list or {entries: [...]} file")
    ap.add_argument("--output", default=None, help="write SVG here (default: stdout)")
    ap.add_argument("--title", default="Legend")
    ap.add_argument("--json", action="store_true", help="print assigned entries as JSON")
    args = ap.parse_args(argv)
    try:
        assigned = assign_entries(load_entries(args.input))
    except ValueError as exc:
        print(f"benchmark_legend: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(assigned, indent=2))
    elif args.output:
        Path(args.output).write_text(render_legend_svg(assigned, args.title), encoding="utf-8")
    else:
        sys.stdout.write(render_legend_svg(assigned, args.title))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
