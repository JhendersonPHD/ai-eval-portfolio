#!/usr/bin/env python3
"""Sweep precision/recall/F1/MCC across decision thresholds.

Pure Python, stdlib only. Input JSONL (or a JSON array) of
``{"score": 0..1, "label": 0|1}`` records (aliases ``probability``/``true``).
For each distinct score ``t`` (descending), predict positive iff
``score >= t`` and report TP/FP/FN/TN, precision, recall, F1 and
Matthews correlation coefficient. Zero denominators yield 0.0
(precision/recall/F1) or 0.0 (MCC, whose denominator vanishes when a
row or column of the confusion matrix is empty).

``--optimize`` (default ``f1``) picks the best row; ties break on higher
MCC, then higher threshold. ``--out`` writes the JSON report (stdout
default); ``--svg`` writes an accessible precision-recall curve SVG
(recall on x, precision on y, best point marked). Schema
``l3-portfolio/f1-threshold-sweep/v1``. Exit 0 ok, 2 bad input/params.
"""
import argparse
import html
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/f1-threshold-sweep/v1"
OPTIMIZABLE = ("f1", "mcc", "precision", "recall")


def parse_records(data):
    """Normalize JSON/JSONL text to [(score, label)] or raise ValueError."""
    text = data.strip()
    if not text:
        raise ValueError("empty input")
    if text.startswith("["):
        raw = json.loads(text)
        if not isinstance(raw, list):
            raise ValueError("JSON input must be an array")
    else:
        raw = [json.loads(line) for line in text.splitlines() if line.strip()]
    records = []
    for rec in raw:
        if not isinstance(rec, dict):
            raise ValueError("each record must be an object")
        score = rec.get("score", rec.get("probability"))
        label = rec.get("label", rec.get("true"))
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise ValueError("score must be a number in [0, 1]")
        if isinstance(label, bool) or label not in (0, 1):
            raise ValueError("label must be 0 or 1")
        if not math.isfinite(score) or not 0.0 <= score <= 1.0:
            raise ValueError("score must be in [0, 1]")
        records.append((float(score), int(label)))
    if not records:
        raise ValueError("no records")
    if len({label for _, label in records}) < 2:
        raise ValueError("need both classes present")
    return records


def metrics_at(records, threshold):
    tp = sum(1 for s, y in records if s >= threshold and y == 1)
    fp = sum(1 for s, y in records if s >= threshold and y == 0)
    fn = sum(1 for s, y in records if s < threshold and y == 1)
    tn = sum(1 for s, y in records if s < threshold and y == 0)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    denom = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = (tp * tn - fp * fn) / denom if denom else 0.0
    return {"threshold": threshold, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": precision, "recall": recall, "f1": f1, "mcc": mcc}


def sweep(records):
    """One metrics row per distinct score, thresholds descending."""
    return [metrics_at(records, t) for t in sorted({s for s, _ in records}, reverse=True)]


def build_report(records, optimize="f1"):
    if optimize not in OPTIMIZABLE:
        raise ValueError(f"--optimize must be one of {OPTIMIZABLE}")
    rows = sweep(records)
    best = max(rows, key=lambda r: (r[optimize], r["mcc"], r["threshold"]))
    return {"schema": SCHEMA, "n": len(records),
            "n_positive": sum(1 for _, y in records if y == 1),
            "n_negative": sum(1 for _, y in records if y == 0),
            "optimize": optimize, "best": best, "sweep": rows}


def render_svg(report):
    """Accessible PR curve: recall (x) vs precision (y), best point marked."""
    width, height, margin = 640, 480, 60
    plot_w, plot_h = width - 2 * margin, height - 2 * margin - 20
    def xy(recall, precision):
        return margin + recall * plot_w, height - margin - precision * plot_h
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in
                      (xy(r["recall"], r["precision"]) for r in reversed(report["sweep"])))
    bx, by = xy(report["best"]["recall"], report["best"]["precision"])
    title = (f"Precision-recall curve; best {report['optimize']} "
             f"{report['best'][report['optimize']]:.4f} at threshold {report['best']['threshold']}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" role="img" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}"><title>{html.escape(title)}</title>'
            f'<rect x="{margin}" y="20" width="{plot_w}" height="{plot_h}" fill="none" stroke="#333"/>'
            f'<polyline points="{points}" fill="none" stroke="#2563eb" stroke-width="2"/>'
            f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="6" fill="#dc2626"/>'
            f'<text x="{margin}" y="{height - 10}" font-size="12">Recall</text>'
            f'<text x="10" y="{margin}" font-size="12">Precision</text></svg>\n')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL/JSON file of {score, label} records")
    ap.add_argument("--optimize", choices=OPTIMIZABLE, default="f1")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    ap.add_argument("--svg", default=None, help="write precision-recall SVG to this path")
    args = ap.parse_args(argv)
    try:
        records = parse_records(Path(args.input).read_text(encoding="utf-8"))
        report = build_report(records, optimize=args.optimize)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"f1_threshold_sweep: {exc}", file=sys.stderr)
        return 2
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    if args.svg:
        svg = Path(args.svg)
        svg.parent.mkdir(parents=True, exist_ok=True)
        svg.write_text(render_svg(report), encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
