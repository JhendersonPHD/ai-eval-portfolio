#!/usr/bin/env python3
"""F1 gate (MIT-licensed, ft7 Wave 414, L3 Portfolio).

Gate a binary classifier / retrieval run on its F1 score, computed from
confusion-matrix counts only (zero-leak: no ids, no text, no labels).

    precision = TP / (TP + FP)          (0.0 when TP + FP == 0)
    recall    = TP / (TP + FN)          (0.0 when TP + FN == 0)
    F1        = 2 * precision * recall / (precision + recall)
              = 2*TP / (2*TP + FP + FN)  (0.0 when TP == 0)

A list of aggregates is summed first, then scored once — never averaged
per-row, so a tiny row cannot outweigh a large one. Exit 0 = passes,
1 = below floor, 2 = bad input. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_MIN_F1 = 0.8


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _finite_float(v: object, name: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{name} must be a finite number; got {v}")
    return float(v)


def f1_from_counts(tp: int, fp: int, fn: int, tn: int = 0) -> dict:
    for name, v in (("tp", tp), ("fp", fp), ("fn", fn), ("tn", tn)):
        if not _is_int(v) or v < 0:
            raise ValueError(f"{name} must be a non-negative integer; got {v}")
    if tp + fp + fn + tn < 1:
        raise ValueError("at least one count must be > 0")
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * tp / (2 * tp + fp + fn) if tp else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": round(precision, 4), "recall": round(recall, 4),
            "f1": round(f1, 4)}


def score_f1(data: object, min_f1: float = DEFAULT_MIN_F1) -> dict:
    min_f1 = _finite_float(min_f1, "min_f1")
    if not 0.0 <= min_f1 <= 1.0:
        raise ValueError(f"min_f1 must be within [0, 1]; got {min_f1}")
    aggregates = data if isinstance(data, list) else [data]
    if not aggregates:
        raise ValueError("input: non-empty list or single aggregate required")
    tp = fp = fn = tn = 0
    for i, a in enumerate(aggregates):
        if not isinstance(a, dict):
            raise ValueError(f"aggregate[{i}]: dict required")
        vals = {}
        for key in ("tp", "fp", "fn", "tn"):
            v = a.get(key, 0 if key == "tn" else None)
            if not _is_int(v) or v < 0:
                raise ValueError(f"aggregate[{i}]: {key} must be a non-negative integer; got {v}")
            vals[key] = v
        if sum(vals.values()) < 1:
            raise ValueError(f"aggregate[{i}]: at least one count must be > 0")
        tp += vals["tp"]; fp += vals["fp"]; fn += vals["fn"]; tn += vals["tn"]
    result = f1_from_counts(tp, fp, fn, tn)
    result["min_f1"] = min_f1
    result["passes"] = result["f1"] >= min_f1
    return result


def demo_data() -> dict:
    # precision 38/50=0.76, recall 38/48=0.7917, F1=76/98=0.7755:
    # below the 0.8 default floor despite respectable P and R.
    return {"tp": 38, "fp": 12, "fn": 10, "tn": 40}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="F1 gate")
    ap.add_argument("--input", type=Path, help="aggregate JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo aggregate")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--min-f1", type=float, default=DEFAULT_MIN_F1)
    args = ap.parse_args(argv)
    if args.demo and args.input:
        print("--demo and --input are mutually exclusive", file=sys.stderr)
        return 2
    try:
        if args.demo:
            data = demo_data()
        elif args.input:
            data = json.loads(args.input.read_text(encoding="utf-8"))
        else:
            ap.print_help(sys.stderr)
            return 2
        result = score_f1(data, args.min_f1)
        payload = (json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
                   if args.json else None)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if payload is not None:
        print(payload)
    else:
        print(f"F1={result['f1']} precision={result['precision']} "
              f"recall={result['recall']} (tp={result['tp']} fp={result['fp']} "
              f"fn={result['fn']} tn={result['tn']}) min_f1={result['min_f1']}")
        print("PASS" if result["passes"] else "BELOW FLOOR")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
