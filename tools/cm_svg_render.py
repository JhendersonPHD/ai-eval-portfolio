#!/usr/bin/env python3
"""Accessible static SVG confusion-matrix heatmap from JSON counts.

Pure Python, stdlib only. Input JSON: ``{"labels": [...],
"matrix": [[count, ...], ...]}`` (``counts`` accepted as an alias for
``matrix``), square, non-negative integers, unique non-empty labels.
Each cell shows the count and the row-normalized percentage; the
diagonal is outlined. Fill uses a single-hue blue scale keyed to the
maximum count, with text colour chosen by luminance. The SVG carries
``role="img"`` with ``<title>``/``<desc>`` (aria-labelledby) and axis
labels (actual rows, predicted columns). Exit 0 ok, 2 bad input.
"""
import argparse
import html
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/cm-svg/v1"
CELL = 72
LABEL_GUTTER = 130
AXIS_GUTTER = 24
LEGEND_HEIGHT = 56


def load_spec(path):
    try:
        spec = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON: {exc}") from exc
    if not isinstance(spec, dict):
        raise ValueError("spec must be a JSON object")
    labels = spec.get("labels")
    matrix = spec.get("matrix", spec.get("counts"))
    if not isinstance(labels, list) or not labels or not all(
            isinstance(label, str) and label.strip() for label in labels):
        raise ValueError("labels must be a non-empty list of non-empty strings")
    if len(set(labels)) != len(labels):
        raise ValueError("labels must be unique")
    if not isinstance(matrix, list) or len(matrix) != len(labels) or any(
            not isinstance(row, list) or len(row) != len(labels) for row in matrix):
        raise ValueError("matrix must be square with one row per label")
    if any(not isinstance(value, int) or isinstance(value, bool) or value < 0
           for row in matrix for value in row):
        raise ValueError("matrix counts must be non-negative integers")
    return {"labels": labels, "matrix": matrix, "title": spec.get("title")}


def _shade(fraction):
    """Interpolate #f0f4f8 -> #1d4ed8 by fraction in [0, 1]."""
    start, end = (240, 244, 248), (29, 78, 216)
    return "#%02x%02x%02x" % tuple(round(s + (e - s) * fraction) for s, e in zip(start, end))


def _text_color(fraction):
    return "#ffffff" if fraction > 0.55 else "#111827"


def render_svg(spec, title_override=None):
    labels, matrix = spec["labels"], spec["matrix"]
    n = len(labels)
    maximum = max((value for row in matrix for value in row), default=0)
    title = title_override or spec.get("title") or "Confusion matrix"
    total = sum(sum(row) for row in matrix)
    desc = (f"Confusion matrix for {n} classes, {total} predictions. "
            f"Rows are actual labels, columns are predicted labels. "
            f"Cells show count and row-normalized percentage.")
    width = LABEL_GUTTER + n * CELL + AXIS_GUTTER + 16
    height = LABEL_GUTTER + n * CELL + LEGEND_HEIGHT + 16
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="cm-t cm-d">',
        f'<title id="cm-t">{html.escape(str(title))}</title>',
        f'<desc id="cm-d">{html.escape(desc)}</desc>',
        f'<text x="16" y="28" font-family="sans-serif" font-size="16" font-weight="bold" '
        f'fill="#111827">{html.escape(str(title))}</text>',
        f'<text x="{LABEL_GUTTER + n * CELL // 2}" y="{LABEL_GUTTER - 12}" text-anchor="middle" '
        f'font-family="sans-serif" font-size="12" fill="#111827">Predicted</text>',
        f'<text x="16" y="{LABEL_GUTTER + n * CELL // 2}" text-anchor="middle" '
        f'transform="rotate(-90 16 {LABEL_GUTTER + n * CELL // 2})" font-family="sans-serif" '
        f'font-size="12" fill="#111827">Actual</text>',
    ]
    for index, label in enumerate(labels):
        x = LABEL_GUTTER + index * CELL + CELL // 2
        lines.append(f'<text x="{x}" y="{LABEL_GUTTER - 4}" text-anchor="middle" '
                     f'font-family="sans-serif" font-size="12" fill="#111827">{html.escape(label)}</text>')
        y = LABEL_GUTTER + index * CELL + CELL // 2 + 4
        lines.append(f'<text x="{LABEL_GUTTER - 8}" y="{y}" text-anchor="end" '
                     f'font-family="sans-serif" font-size="12" fill="#111827">{html.escape(label)}</text>')
    for row_index, row in enumerate(matrix):
        row_total = sum(row)
        for column_index, value in enumerate(row):
            x = LABEL_GUTTER + column_index * CELL
            y = LABEL_GUTTER + row_index * CELL
            fraction = value / maximum if maximum else 0.0
            stroke = ' stroke="#111827" stroke-width="2"' if row_index == column_index else ""
            lines.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" '
                         f'fill="{_shade(fraction)}"{stroke}/>')
            percent = f"{100.0 * value / row_total:.1f}%" if row_total else "—"
            lines.append(f'<text x="{x + CELL // 2}" y="{y + CELL // 2 - 4}" text-anchor="middle" '
                         f'font-family="sans-serif" font-size="14" font-weight="bold" '
                         f'fill="{_text_color(fraction)}">{value}</text>')
            lines.append(f'<text x="{x + CELL // 2}" y="{y + CELL // 2 + 14}" text-anchor="middle" '
                         f'font-family="sans-serif" font-size="11" '
                         f'fill="{_text_color(fraction)}">{percent}</text>')
    legend_y = LABEL_GUTTER + n * CELL + 16
    lines.append(f'<text x="16" y="{legend_y + 12}" font-family="sans-serif" font-size="12" '
                 f'fill="#111827">Count scale (0 to {maximum}):</text>')
    for step in range(6):
        x = 260 + step * 28
        lines.append(f'<rect x="{x}" y="{legend_y}" width="28" height="14" fill="{_shade(step / 5)}"/>')
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON spec with labels and matrix/counts")
    ap.add_argument("--out", default=None, help="write SVG to this path (stdout default)")
    ap.add_argument("--title", default=None, help="override the SVG title")
    args = ap.parse_args(argv)
    try:
        svg = render_svg(load_spec(args.input), args.title)
    except ValueError as exc:
        print(f"cm_svg_render: {exc}", file=sys.stderr)
        return 2
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(svg, encoding="utf-8")
    else:
        print(svg, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
