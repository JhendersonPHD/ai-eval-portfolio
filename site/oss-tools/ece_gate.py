#!/usr/bin/env python3
"""ECE gate (MIT-licensed, ft7 Wave 417, L3 Portfolio).

Gate a model's calibration on Expected Calibration Error (ECE), computed
from confidence-bin aggregates only (zero-leak: no ids, no text, no labels).

    ECE = sum_b (n_b / N) * |accuracy_b - mean_confidence_b|

Bins are weighted by their share of the total, so a tiny bin cannot
outweigh a large one. Exit 0 = passes, 1 = above ceiling, 2 = bad input.
Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_MAX_ECE = 0.05


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _finite_float(v: object, name: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{name} must be a finite number; got {v}")
    return float(v)


def score_ece(data: object, max_ece: float = DEFAULT_MAX_ECE) -> dict:
    max_ece = _finite_float(max_ece, "max_ece")
    if not 0.0 <= max_ece <= 1.0:
        raise ValueError(f"max_ece must be within [0, 1]; got {max_ece}")
    bins = data if isinstance(data, list) else [data]
    if not bins:
        raise ValueError("input: non-empty list of bins required")
    total = 0
    for i, b in enumerate(bins):
        if not isinstance(b, dict):
            raise ValueError(f"bin[{i}]: dict required")
        count, correct = b.get("count"), b.get("correct")
        if not _is_int(count) or count < 1:
            raise ValueError(f"bin[{i}]: count must be an integer >= 1; got {count}")
        if not _is_int(correct) or not 0 <= correct <= count:
            raise ValueError(f"bin[{i}]: need 0<=correct<=count; got correct={correct} count={count}")
        conf = _finite_float(b.get("confidence"), f"bin[{i}].confidence")
        if not 0.0 <= conf <= 1.0:
            raise ValueError(f"bin[{i}]: confidence must be within [0, 1]; got {conf}")
        total += count
    # Second pass with the true total so weights are exact.
    ece = 0.0
    for b in bins:
        ece += (b["count"] / total) * abs(b["correct"] / b["count"] - float(b["confidence"]))
    return {"bins": len(bins), "total": total, "ece": round(ece, 4),
            "max_ece": max_ece, "passes": ece <= max_ece}


def demo_data() -> list:
    # 100 predictions: 40 @ conf 0.95 with 36 correct (gap .05),
    # 30 @ conf 0.80 with 24 correct (gap 0), 30 @ conf 0.60 with
    # 12 correct (gap .20) -> ECE = .4*.05 + .3*.0 + .3*.20 = 0.08,
    # above the 0.05 default ceiling.
    return [
        {"count": 40, "correct": 36, "confidence": 0.95},
        {"count": 30, "correct": 24, "confidence": 0.80},
        {"count": 30, "correct": 12, "confidence": 0.60},
    ]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="ECE gate")
    ap.add_argument("--input", type=Path, help="bins JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo bins")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--max-ece", type=float, default=DEFAULT_MAX_ECE)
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
        result = score_ece(data, args.max_ece)
        payload = (json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
                   if args.json else None)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if payload is not None:
        print(payload)
    else:
        print(f"ECE={result['ece']} max_ece={result['max_ece']} "
              f"bins={result['bins']} total={result['total']}")
        print("PASS" if result["passes"] else "ABOVE CEILING")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
