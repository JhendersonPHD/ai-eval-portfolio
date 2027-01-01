#!/usr/bin/env python3
"""Average precision and trapezoidal PR-AUC with bootstrap CIs.

Pure Python, stdlib only. Reads JSONL records with ``score`` (number)
and ``label`` (0/1, or truthy/falsy). Average precision is the
sklearn-style sum over distinct thresholds (descending) of
``(recall_k - recall_{k-1}) * precision_k``. PR-AUC is the trapezoidal
integral over the precision-recall curve sorted by recall ascending,
prepending the baseline point (recall 0, precision 1.0). Confidence
intervals come from a stratified bootstrap (positives and negatives
resampled separately, so every resample keeps both classes).
Schema ``l3-portfolio/pr-auc/v1``; exit 0 ok, 2 bad input.
"""
import argparse
import json
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/pr-auc/v1"


def load_records(path):
    records = []
    with Path(path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {line_no}: invalid JSON: {exc}") from exc
            try:
                score = float(record["score"])
                label = 1 if record["label"] in (1, True, "1", "true", "True") else 0
                if record["label"] not in (0, 1, True, False, "0", "1", "true", "True", "false", "False"):
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                raise ValueError(f"line {line_no}: need numeric 'score' and 0/1 'label'") from None
            records.append({"score": score, "label": label})
    if len(records) < 2:
        raise ValueError("need at least 2 records")
    if len({r["label"] for r in records}) != 2:
        raise ValueError("need both classes (label 0 and 1)")
    return records


def pr_curve(records):
    """(recall, precision) points per distinct threshold, descending score."""
    positives = sum(r["label"] for r in records)
    points = []
    for threshold in sorted({r["score"] for r in records}, reverse=True):
        predicted = [r for r in records if r["score"] >= threshold]
        tp = sum(r["label"] for r in predicted)
        points.append({"threshold": threshold, "recall": tp / positives,
                       "precision": tp / len(predicted) if predicted else 0.0})
    return points


def average_precision(points):
    ap, prev_recall = 0.0, 0.0
    for point in points:  # thresholds descending => recall non-decreasing
        ap += (point["recall"] - prev_recall) * point["precision"]
        prev_recall = point["recall"]
    return ap


def pr_auc(points):
    curve = sorted([(p["recall"], p["precision"]) for p in points],
                   key=lambda rp: (rp[0], -rp[1]))
    curve = [(0.0, 1.0)] + curve  # baseline point
    area = 0.0
    for (r0, p0), (r1, p1) in zip(curve, curve[1:]):
        area += (r1 - r0) * (p0 + p1) / 2.0
    return area


def _percentile(sorted_values, q):
    if not sorted_values:
        return None
    index = min(len(sorted_values) - 1, max(0, int(round(q * (len(sorted_values) - 1)))))
    return sorted_values[index]


def bootstrap_cis(records, resamples, seed, level):
    rng = random.Random(seed)
    positives = [r for r in records if r["label"] == 1]
    negatives = [r for r in records if r["label"] == 0]
    aps, aucs = [], []
    for _ in range(resamples):
        sample = ([rng.choice(positives) for _ in positives]
                  + [rng.choice(negatives) for _ in negatives])
        points = pr_curve(sample)
        aps.append(average_precision(points))
        aucs.append(pr_auc(points))
    tail = (1.0 - level / 100.0) / 2.0
    def interval(values):
        ordered = sorted(values)
        return {"low": _percentile(ordered, tail), "high": _percentile(ordered, 1.0 - tail)}
    return {"average_precision": interval(aps), "pr_auc": interval(aucs)}


def build_report(records, resamples=2000, seed=42, level=95):
    points = pr_curve(records)
    report = {"schema": SCHEMA, "n_records": len(records),
              "n_positive": sum(r["label"] for r in records),
              "average_precision": average_precision(points),
              "pr_auc": pr_auc(points), "curve": points}
    if resamples > 0:
        report["bootstrap"] = {"resamples": resamples, "seed": seed, "level": level,
                               "ci": bootstrap_cis(records, resamples, seed, level)}
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL file with score/label records")
    ap.add_argument("--resamples", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--level", type=float, default=95.0)
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    try:
        report = build_report(load_records(args.input), args.resamples, args.seed, args.level)
    except (OSError, ValueError) as exc:
        print(f"pr_auc_cli: {exc}", file=sys.stderr)
        return 2
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
