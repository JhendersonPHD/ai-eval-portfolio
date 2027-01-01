#!/usr/bin/env python3
"""Confusion-matrix gate (MIT-licensed, L3 Portfolio).

Gate a binary classifier run on counts only (zero-leak: no ids, no text,
no labels):

    accuracy    = (TP + TN) / total
    precision   = TP / (TP + FP)          (0.0 when denominator is 0)
    recall      = TP / (TP + FN)          (0.0 when denominator is 0)
    specificity = TN / (TN + FP)          (0.0 when denominator is 0)
    f1          = 2*P*R / (P + R)         (0.0 when P + R == 0)
    balanced_accuracy = (recall + specificity) / 2

A list of aggregates is summed first, then scored once — never averaged
per-row, so a tiny row cannot outweigh a large one. Exit 0 = passes,
1 = below floor, 2 = bad input. Stdlib only. --demo runs a synthetic
fixture (no external data).
"""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

DEFAULT_MIN_BALANCED_ACCURACY = 0.8
FIELDS = ("tp", "fp", "tn", "fn")


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _ratio(num, den) -> float:
    return round(num / den, 4) if den else 0.0


def metrics_from_counts(tp, fp, tn, fn) -> dict:
    for name, v in (("tp", tp), ("fp", fp), ("tn", tn), ("fn", fn)):
        if not _is_int(v) or v < 0:
            raise ValueError(f"{name} must be a non-negative integer")
    precision = _ratio(tp, tp + fp)
    recall = _ratio(tp, tp + fn)
    specificity = _ratio(tn, tn + fp)
    f1 = round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0
    return {
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "total": tp + fp + tn + fn,
        "accuracy": _ratio(tp + tn, tp + fp + tn + fn),
        "precision": precision, "recall": recall,
        "specificity": specificity, "f1": f1,
        "balanced_accuracy": round((recall + specificity) / 2, 4),
    }


def score_confusion_matrix(data, min_balanced_accuracy=DEFAULT_MIN_BALANCED_ACCURACY) -> dict:
    if isinstance(min_balanced_accuracy, bool) or not isinstance(min_balanced_accuracy, (int, float)) \
            or not 0 <= min_balanced_accuracy <= 1:
        raise ValueError("min_balanced_accuracy must be between 0 and 1")
    records = data if isinstance(data, list) else [data]
    if not records:
        raise ValueError("input must be a record or a non-empty list")
    totals = dict.fromkeys(FIELDS, 0)
    for rec in records:
        if not isinstance(rec, dict) or set(rec) - set(FIELDS):
            raise ValueError("each record needs only tp/fp/tn/fn counts")
        for key in FIELDS:
            if key not in rec:
                raise ValueError(f"missing {key}")
            if not _is_int(rec[key]) or rec[key] < 0:
                raise ValueError(f"{key} must be a non-negative integer")
        for key in FIELDS:
            totals[key] += rec[key]
    result = metrics_from_counts(**totals)
    result["min_balanced_accuracy"] = min_balanced_accuracy
    result["passes"] = result["balanced_accuracy"] >= min_balanced_accuracy
    return result


def demo_data() -> dict:
    """Synthetic fixture: counts only, no ids/text/labels."""
    return {"tp": 38, "fp": 6, "tn": 42, "fn": 14}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--min-balanced-accuracy", type=float,
                    default=DEFAULT_MIN_BALANCED_ACCURACY)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.demo:
            data = demo_data()
        elif args.input:
            data = json.loads(Path(args.input).read_text(encoding="utf-8"))
        else:
            raise ValueError("pass --input or --demo")
        report = score_confusion_matrix(data, min_balanced_accuracy=args.min_balanced_accuracy)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"balanced_accuracy={report['balanced_accuracy']} "
              f"f1={report['f1']} total={report['total']} passes={report['passes']}")
    return 0 if report["passes"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
