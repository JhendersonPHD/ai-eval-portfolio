#!/usr/bin/env python3
"""Accessible SVG confusion-matrix heatmap (zero dependencies).

Reads ``{"labels": [...], "matrix": [[...], ...]}`` — rows are gold,
columns are predicted, matching ``scripts/confusion_matrix.py`` —
and renders a dark-theme SVG heatmap: ``role="img"`` root with
``<title>``/``<desc>`` as the first two children, a per-cell
``<title>`` (``gold X predicted as Y: N``), the count printed inline
in every cell, and row/column labels. Cell fill interpolates from
``#161b22`` to ``#58a6ff`` by count/max; diagonal cells get a white
stroke so correctness is not colour alone. No ``<script>``, no
external resources.

Usage: python3 tools/svg_confusion_matrix.py --input matrix.json
        [--title TEXT] [--output PATH]
Exit 0 ok, 2 bad input.
"""
import argparse
import html
import json
import sys
from pathlib import Path

_CELL = 64  # px per cell
_LABEL = 110  # px reserved for row labels / column header


def load_matrix(path):
    """Return (labels, matrix) after validation (square, non-negative)."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    labels, matrix = doc.get("labels"), doc.get("matrix")
    if not isinstance(labels, list) or not labels \
            or not all(isinstance(x, str) and x for x in labels):
        raise ValueError("labels must be a non-empty list of strings")
    if len(set(labels)) != len(labels):
        raise ValueError("labels must be unique")
    if not isinstance(matrix, list) or len(matrix) != len(labels) \
            or any(not isinstance(row, list) or len(row) != len(labels)
                   for row in matrix):
        raise ValueError("matrix must be square with one row per label")
    for row in matrix:
        for value in row:
            if isinstance(value, bool) or not isinstance(value, int) \
                    or value < 0:
                raise ValueError(f"matrix entries must be non-negative "
                                 f"ints, got {value!r}")
    return labels, matrix


def _shade(fraction):
    """Interpolate #161b22 -> #58a6ff by fraction in [0, 1]."""
    lo, hi = (0x16, 0x1B, 0x22), (0x58, 0xA6, 0xFF)
    return "#" + "".join(
        f"{round(a + (b - a) * fraction):02x}" for a, b in zip(lo, hi))


def render_svg(labels, matrix, title="Confusion matrix"):
    """Return the SVG string for a validated confusion matrix."""
    n = len(labels)
    width = _LABEL + n * _CELL + 20
    height = _LABEL + n * _CELL + 60
    peak = max((v for row in matrix for v in row), default=0)
    total = sum(v for row in matrix for v in row)
    correct = sum(matrix[i][i] for i in range(n))
    accuracy = f"{correct / total:.1%}" if total else "n/a"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-labelledby="cm-title cm-desc">',
        f'<title id="cm-title">{html.escape(title)}</title>',
        f'<desc id="cm-desc">Confusion matrix over {n} classes '
        f'({", ".join(labels)}). Rows are gold labels, columns are '
        f'predicted labels. {correct} of {total} predictions correct '
        f'({accuracy}).</desc>',
        f'<rect x="0" y="0" width="{width}" height="{height}" '
        f'fill="#0d1117"/>',
        f'<text x="{_LABEL}" y="28" fill="#c9d1d9" font-size="14" '
        f'font-weight="bold">{html.escape(title)}</text>',
        f'<text x="{_LABEL}" y="48" fill="#8b949e" font-size="12">'
        f'rows: gold, columns: predicted; {correct}/{total} correct '
        f'({accuracy})</text>',
    ]
    for i, gold in enumerate(labels):
        y = _LABEL + i * _CELL
        parts.append(
            f'<text x="{_LABEL - 8}" y="{y + _CELL / 2 + 4}" '
            f'fill="#c9d1d9" font-size="12" text-anchor="end">'
            f'{html.escape(gold)}</text>')
        for j, pred in enumerate(labels):
            x = _LABEL + j * _CELL
            value = matrix[i][j]
            fraction = value / peak if peak else 0.0
            stroke = ' stroke="#ffffff" stroke-width="2"' if i == j else ""
            parts.append(
                f'<rect x="{x + 1}" y="{y + 1}" width="{_CELL - 2}" '
                f'height="{_CELL - 2}" fill="{_shade(fraction)}"{stroke}>'
                f'<title>gold {html.escape(gold)} predicted as '
                f'{html.escape(pred)}: {value}</title></rect>')
            text_fill = "#0d1117" if fraction >= 0.55 else "#c9d1d9"
            parts.append(
                f'<text x="{x + _CELL / 2}" y="{y + _CELL / 2 + 5}" '
                f'fill="{text_fill}" font-size="14" text-anchor="middle">'
                f'{value}</text>')
    for j, pred in enumerate(labels):
        x = _LABEL + j * _CELL + _CELL / 2
        parts.append(
            f'<text x="{x}" y="{_LABEL - 8}" fill="#c9d1d9" font-size="12" '
            f'text-anchor="middle">{html.escape(pred)}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--title", default="Confusion matrix")
    ap.add_argument("--output", type=Path, default=None,
                    help="write here instead of stdout")
    args = ap.parse_args(argv)
    if not args.input.is_file():
        print(f"error: not a file: {args.input}", file=sys.stderr)
        return 2
    try:
        labels, matrix = load_matrix(args.input)
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    text = render_svg(labels, matrix, args.title)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
