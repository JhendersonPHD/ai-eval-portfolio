#!/usr/bin/env python3
"""Balanced-accuracy gate (MIT-licensed, L3 Portfolio).

Gate a binary classifier on balanced accuracy, computed from confusion
counts only (zero-leak: no ids, no text, no labels):

    TPR = TP / (TP + FN)          (0.0 when TP + FN == 0)
    TNR = TN / (TN + FP)          (0.0 when TN + FP == 0)
    balanced accuracy = (TPR + TNR) / 2

A list of aggregates is summed first, then scored once. Exit 0 = passes,
1 = below floor, 2 = bad input. Stdlib only. --demo runs a synthetic
fixture (no external data).
"""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

DEFAULT_MIN_BA = 0.8


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def balanced_accuracy_from_counts(tp, fp, fn, tn) -> dict:
    for name, v in (("tp", tp), ("fp", fp), ("fn", fn), ("tn", tn)):
        if not _is_int(v) or v < 0:
            raise ValueError(f"{name} must be a non-negative integer")
    if tp + fp + fn + tn == 0:
        raise ValueError("total count must be > 0")
    tpr = tp / (tp + fn) if tp + fn else 0.0
    tnr = tn / (tn + fp) if tn + fp else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "tpr": round(tpr, 4), "tnr": round(tnr, 4),
            "balanced_accuracy": round((tpr + tnr) / 2, 4)}


def score_balanced_accuracy(data, min_ba=DEFAULT_MIN_BA) -> dict:
    if isinstance(min_ba, bool) or not isinstance(min_ba, (int, float)) or not 0 <= min_ba <= 1:
        raise ValueError("min_ba must be between 0 and 1")
    records = data if isinstance(data, list) else [data]
    if not records:
        raise ValueError("input must be a record or a non-empty list")
    totals = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for rec in records:
        if not isinstance(rec, dict) or set(rec) - {"tp", "fp", "fn", "tn"}:
            raise ValueError("each record needs only tp/fp/fn/tn counts")
        for key in totals:
            if key not in rec:
                raise ValueError(f"missing {key}")
            if not _is_int(rec[key]) or rec[key] < 0:
                raise ValueError(f"{key} must be a non-negative integer")
            totals[key] += rec[key]
    result = balanced_accuracy_from_counts(**totals)
    result["min_ba"] = min_ba
    result["passes"] = result["balanced_accuracy"] >= min_ba
    return result


def demo_data() -> dict:
    """Synthetic fixture: counts only, no ids/text/labels."""
    return {"tp": 38, "fp": 12, "fn": 10, "tn": 40}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--min-ba", type=float, default=DEFAULT_MIN_BA)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.demo:
            data = demo_data()
        elif args.input:
            data = json.loads(Path(args.input).read_text(encoding="utf-8"))
        else:
            raise ValueError("pass --input or --demo")
        report = score_balanced_accuracy(data, min_ba=args.min_ba)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"balanced_accuracy={report['balanced_accuracy']} "
              f"tpr={report['tpr']} tnr={report['tnr']} passes={report['passes']}")
    return 0 if report["passes"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
