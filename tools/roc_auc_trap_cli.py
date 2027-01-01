#!/usr/bin/env python3
"""ROC-AUC via Mann-Whitney, stratified bootstrap CI, SVG curve.

Pure Python, stdlib only. Input is JSONL (or a JSON list / ``{"records":
...}`` wrapper), one scored example per line::

    {"score": 0.9, "label": 1}
    {"probability": 0.2, "true": false, "group": "hard"}

Score aliases: ``score`` / ``pred`` / ``probability``; label aliases:
``label`` / ``true`` / ``y`` (0/1 or bool). Optional ``group`` /
``stratum`` / ``difficulty`` / ``slice`` gives per-group AUCs.

AUC is the exact Mann-Whitney statistic: over all positive-negative
pairs, 1 when the positive scores higher, 0.5 on ties, divided by
``n_pos * n_neg`` (identical to the trapezoidal ROC area). The CI is a
stratified bootstrap: positives and negatives are resampled separately
with replacement (``--resamples`` default 2000, ``--seed`` 42,
``--level`` 95); resamples missing a class are skipped/counted. No
DeLong approximation. ``--svg`` writes an accessible ROC curve SVG
(``role="img"``, diagonal reference, AUC in the title).

Schema ``l3-portfolio/roc-auc/v1``. ``--out`` writes the JSON report
(stdout default). Exit 0 ok, 2 bad input.
"""
import argparse
import json
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/roc-auc/v1"
_SCORE_KEYS = ("score", "pred", "probability")
_LABEL_KEYS = ("label", "true", "y")
_GROUP_KEYS = ("group", "stratum", "difficulty", "slice")


def parse_records(data):
    """Normalize JSONL text or parsed JSON into [(score, label, group)]."""
    if isinstance(data, str):
        items = []
        for lineno, line in enumerate(data.splitlines(), 1):
            if not line.strip():
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: bad JSON: {exc}") from exc
    elif isinstance(data, list):
        items = data
    elif isinstance(data, dict) and isinstance(data.get("records"), list):
        items = data["records"]
    else:
        raise ValueError("expected JSONL, a list, or {\"records\": [...]}")
    records = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"record {index}: expected an object")
        score = next((item[k] for k in _SCORE_KEYS
                      if isinstance(item.get(k), (int, float))
                      and not isinstance(item.get(k), bool)), None)
        label = next((item[k] for k in _LABEL_KEYS if item.get(k) is not None), None)
        if score is None:
            raise ValueError(f"record {index}: need a numeric score")
        if isinstance(label, bool):
            outcome = int(label)
        elif label in (0, 1):
            outcome = int(label)
        else:
            raise ValueError(f"record {index}: label must be 0/1 or true/false")
        group = next((item[k] for k in _GROUP_KEYS
                      if isinstance(item.get(k), str) and item[k].strip()), None)
        records.append((float(score), outcome, group))
    if not records:
        raise ValueError("need at least 1 record")
    return records


def mann_whitney_auc(records):
    """Exact AUC; None when either class is absent."""
    positives = [score for score, label, _ in records if label == 1]
    negatives = [score for score, label, _ in records if label == 0]
    if not positives or not negatives:
        return None
    wins = sum(1.0 if p > n else 0.5 if p == n else 0.0
               for p in positives for n in negatives)
    return wins / (len(positives) * len(negatives))


def roc_points(records):
    """(fpr, tpr) curve, thresholds descending; starts at (0, 0)."""
    positives = sum(1 for _, label, _ in records if label == 1)
    negatives = sum(1 for _, label, _ in records if label == 0)
    if not positives or not negatives:
        return []
    points, tp, fp = [(0.0, 0.0)], 0, 0
    for score in sorted({score for score, _, _ in records}, reverse=True):
        for record_score, label, _ in records:
            if record_score == score:
                if label == 1:
                    tp += 1
                else:
                    fp += 1
        points.append((fp / negatives, tp / positives))
    return points


def bootstrap_ci(records, resamples, seed, level):
    """Stratified percentile CI; returns (lo, hi, used, skipped)."""
    positives = [r for r in records if r[1] == 1]
    negatives = [r for r in records if r[1] == 0]
    rng = random.Random(seed)
    replicates = []
    skipped = 0
    for _ in range(resamples):
        sample = ([positives[rng.randrange(len(positives))] for _ in positives]
                  + [negatives[rng.randrange(len(negatives))] for _ in negatives])
        value = mann_whitney_auc(sample)
        if value is None:
            skipped += 1
        else:
            replicates.append(value)
    replicates.sort()
    if not replicates:
        return None, None, 0, skipped
    tail = (1 - level / 100) / 2
    pick = lambda q: replicates[min(len(replicates) - 1, max(0, int(q * len(replicates))))]
    return pick(tail), pick(1 - tail), len(replicates), skipped


def _summary(records, resamples, seed, level):
    auc = mann_whitney_auc(records)
    summary = {"n": len(records),
               "n_positive": sum(1 for _, label, _ in records if label == 1),
               "n_negative": sum(1 for _, label, _ in records if label == 0),
               "auc": auc}
    if auc is None:
        summary["ci"] = None
    else:
        lo, hi, used, skipped = bootstrap_ci(records, resamples, seed, level)
        summary["ci"] = {"lo": lo, "hi": hi, "used": used, "skipped": skipped}
    return summary


def build_report(records, resamples=2000, seed=42, level=95):
    report = {"schema": SCHEMA, "overall": _summary(records, resamples, seed, level),
              "bootstrap": {"resamples": resamples, "seed": seed, "level": level}}
    groups = sorted({group for _, _, group in records if group is not None})
    if groups:
        report["groups"] = {group: _summary([r for r in records if r[2] == group],
                                            resamples, seed, level) for group in groups}
    return report


def render_svg(records, auc):
    """Accessible 640x480 ROC curve SVG with diagonal reference."""
    points = roc_points(records)
    width, height, margin = 640, 480, 60
    plot_w, plot_h = width - 2 * margin, height - 2 * margin - 30
    def xy(fpr, tpr):
        return margin + fpr * plot_w, margin + plot_h - tpr * plot_h
    polyline = " ".join(f"{x:.1f},{y:.1f}" for x, y in (xy(f, t) for f, t in points))
    x0, y0 = xy(0.0, 0.0)
    x1, y1 = xy(1.0, 1.0)
    auc_text = f"{auc:.4f}" if auc is not None else "undefined"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">\n'
        f'<title>ROC curve, AUC {auc_text}</title>\n'
        f'<desc>False positive rate (x) versus true positive rate (y); diagonal is chance.</desc>\n'
        f'<rect x="{margin}" y="{margin}" width="{plot_w}" height="{plot_h}" fill="none" stroke="#888"/>\n'
        f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="#bbb" stroke-dasharray="4 4"/>\n'
        f'<polyline points="{polyline}" fill="none" stroke="#2563eb" stroke-width="2"/>\n'
        f'<text x="{margin + plot_w / 2}" y="{height - 10}" text-anchor="middle">False positive rate</text>\n'
        f'<text x="16" y="{margin + plot_h / 2}" text-anchor="middle" transform="rotate(-90 16 {margin + plot_h / 2})">True positive rate</text>\n'
        f'</svg>\n'
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL or JSON file of {score, label} records")
    ap.add_argument("--resamples", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--level", type=float, default=95.0)
    ap.add_argument("--json", action="store_true",
                    help="print JSON report (default output)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    ap.add_argument("--svg", default=None, help="write ROC curve SVG to this path")
    args = ap.parse_args(argv)
    if args.resamples < 1 or not 0 < args.level < 100:
        print("roc_auc_trap_cli: need --resamples >= 1 and 0 < --level < 100", file=sys.stderr)
        return 2
    try:
        text = Path(args.input).read_text(encoding="utf-8")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = text  # JSONL
        records = parse_records(data)
    except (OSError, ValueError) as exc:
        print(f"roc_auc_trap_cli: {exc}", file=sys.stderr)
        return 2
    report = build_report(records, args.resamples, args.seed, args.level)
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    if args.svg:
        svg = Path(args.svg)
        svg.parent.mkdir(parents=True, exist_ok=True)
        svg.write_text(render_svg(records, report["overall"]["auc"]), encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
