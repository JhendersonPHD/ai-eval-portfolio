#!/usr/bin/env python3
"""Eval confusion matrix: label JSON -> accessible SVG heatmap + metrics.

Input: {"labels": [...], "matrix": [[counts...]]} (rows=true, cols=predicted)
or {"predictions": [{"true": ..., "pred": ...}, ...]} (counts built here).
Emits an SVG heatmap (intensity-scaled cells, diagonal highlighted, counts
labelled, axis labels, <title>/aria-label) and, with --json, the normalized
matrix plus accuracy and per-class precision/recall/F1. Exit 0/2. Stdlib only.
"""
import argparse, json, sys
from html import escape
from pathlib import Path

SCHEMA = "l3-portfolio/eval-confusion/v1"


class InputError(ValueError):
    pass


def _label(v, what):
    if not isinstance(v, str) or not v.strip():
        raise InputError(f"{what} label must be a non-empty string, got {v!r}")
    return v.strip()


def load_matrix(data):
    if isinstance(data, dict) and isinstance(data.get("predictions"), list):
        labels, counts = [], {}
        for n, r in enumerate(data["predictions"], 1):
            if not isinstance(r, dict):
                raise InputError(f"prediction {n}: object required")
            t, p = _label(r.get("true"), f"prediction {n} true"), _label(r.get("pred"), f"prediction {n} pred")
            for lab in (t, p):
                if lab not in labels:
                    labels.append(lab)
            counts[(t, p)] = counts.get((t, p), 0) + 1
        if not labels:
            raise InputError("no predictions")
        return labels, [[counts.get((t, p), 0) for p in labels] for t in labels]
    if isinstance(data, dict) and isinstance(data.get("labels"), list) and isinstance(data.get("matrix"), list):
        labels = [_label(l, f"label {i}") for i, l in enumerate(data["labels"], 1)]
        if not labels or len(set(labels)) != len(labels):
            raise InputError("labels must be non-empty and unique")
        if len(data["matrix"]) != len(labels):
            raise InputError("matrix row count must match labels")
        matrix = []
        for i, row in enumerate(data["matrix"]):
            if not isinstance(row, list) or len(row) != len(labels):
                raise InputError(f"matrix row {i}: must have {len(labels)} entries")
            if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in row):
                raise InputError(f"matrix row {i}: non-negative integers required")
            matrix.append(list(row))
        if sum(sum(r) for r in matrix) == 0:
            raise InputError("matrix must contain at least one count")
        return labels, matrix
    raise InputError("input must be {labels, matrix} or {predictions: [{true, pred}]}")


def metrics(labels, matrix):
    total = sum(sum(r) for r in matrix)
    correct = sum(matrix[i][i] for i in range(len(labels)))
    per_class = []
    for i, lab in enumerate(labels):
        tp = matrix[i][i]
        fp = sum(matrix[r][i] for r in range(len(labels))) - tp
        fn = sum(matrix[i]) - tp
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        per_class.append({"label": lab, "precision": prec, "recall": rec,
                          "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0,
                          "support": sum(matrix[i])})
    return {"schema": SCHEMA, "labels": labels, "matrix": matrix, "total": total,
            "accuracy": correct / total, "per_class": per_class}


def _shade(frac, diagonal):
    # intensity 0..1 -> dark blue scale; diagonal gets a distinct green tint
    base = (13, 17, 23)
    if diagonal:
        return f"rgb({int(base[0] + frac * 46)}, {int(base[1] + frac * 140)}, {int(base[2] + frac * 60)})"
    return f"rgb({int(base[0] + frac * 40)}, {int(base[1] + frac * 90)}, {int(base[2] + frac * 180)})"


def render_svg(result, title="Eval confusion matrix"):
    labels, matrix = result["labels"], result["matrix"]
    cell, margin = 64, 170
    width = margin + cell * len(labels) + 20
    height = margin + cell * len(labels) + 60
    max_v = max(max(r) for r in matrix) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" role="img" '
             f'aria-label="{escape(title)}: accuracy {result["accuracy"]:.3f} over {result["total"]} predictions">',
             f'<title id="cm-title">{escape(title)}</title>',
             f'<desc id="cm-desc">Rows are true labels, columns are predicted labels. '
             f'Accuracy {result["accuracy"]:.3f} over {result["total"]} predictions.</desc>',
             '<rect width="100%" height="100%" fill="#0d1117"/>']
    for i, lab in enumerate(labels):
        parts.append(f'<text x="{margin + cell * i + cell // 2}" y="{margin - 8}" text-anchor="middle" '
                     f'font-family="monospace" font-size="12" fill="#c9d1d9">{escape(lab)}</text>')
        parts.append(f'<text x="{margin - 8}" y="{margin + cell * i + cell // 2 + 4}" text-anchor="end" '
                     f'font-family="monospace" font-size="12" fill="#c9d1d9">{escape(lab)}</text>')
    for i, row in enumerate(matrix):
        for j, v in enumerate(row):
            x, y = margin + cell * j, margin + cell * i
            parts.append(f'<rect x="{x}" y="{y}" width="{cell - 2}" height="{cell - 2}" '
                         f'fill="{_shade(v / max_v, i == j)}"/>')
            parts.append(f'<text x="{x + cell // 2}" y="{y + cell // 2 + 5}" text-anchor="middle" '
                         f'font-family="monospace" font-size="14" fill="#ffffff">{v}</text>')
    parts.append(f'<text x="{margin + cell * len(labels) // 2}" y="{height - 20}" text-anchor="middle" '
                 f'font-family="monospace" font-size="12" fill="#8b949e">Predicted</text>')
    parts.append(f'<text x="16" y="{margin + cell * len(labels) // 2}" text-anchor="middle" '
                 f'font-family="monospace" font-size="12" fill="#8b949e" '
                 f'transform="rotate(-90 16 {margin + cell * len(labels) // 2})">True</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON eval file, or - for stdin")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write SVG to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text()
        labels, matrix = load_matrix(json.loads(text))
        result = metrics(labels, matrix)
    except (InputError, OSError, json.JSONDecodeError) as e:
        print(f"eval_confusion: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        svg = render_svg(result)
        if args.out:
            Path(args.out).write_text(svg)
        else:
            print(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
