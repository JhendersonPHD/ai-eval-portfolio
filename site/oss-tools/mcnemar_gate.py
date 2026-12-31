#!/usr/bin/env python3
"""McNemar paired-comparison gate (MIT-licensed, et1 Wave 1569, L3 Portfolio).

Standalone, stdlib-only, offline. Companion to auroc_gate / f1_gate /
mcc_gate: compares two classifiers on the SAME items via the
discordant counts only — b = A right, B wrong; c = A wrong, B right.
Items both get right or both get wrong carry no signal and are
ignored. Exit 0 = significant at alpha, 1 = not significant,
2 = bad input.

Chi-square statistic with Yates continuity correction:
    chi2 = (|b - c| - 1)^2 / (b + c)   (0 when b + c == 0)
p-value for df=1: p = erfc(sqrt(chi2 / 2)). Default alpha 0.05.
A significant result means the two classifiers differ on the paired
items; it does not say which is better (read b vs c for that).

Input JSON: {"b": int >= 0, "c": int >= 0} (extra keys ignored,
never echoed) or a bare list [b, c]. Output is zero-leak: only b, c,
chi2, p, alpha, verdict. Deterministic: no clock, no randomness.
--json uses allow_nan=False.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_ALPHA = 0.05


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _finite_float(v: object, name: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{name} must be a finite number; got {v}")
    return float(v)


def compute_mcnemar(b: int, c: int) -> tuple[float, float]:
    if not _is_int(b) or b < 0:
        raise ValueError(f"b must be an integer >= 0; got {b}")
    if not _is_int(c) or c < 0:
        raise ValueError(f"c must be an integer >= 0; got {c}")
    if b + c == 0:
        return 0.0, 1.0
    chi2 = (abs(b - c) - 1) ** 2 / (b + c)
    return chi2, math.erfc(math.sqrt(chi2 / 2))


def score_mcnemar(data: object, alpha: float = DEFAULT_ALPHA) -> dict:
    alpha = _finite_float(alpha, "alpha")
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be within (0, 1); got {alpha}")
    if isinstance(data, dict):
        b, c = data.get("b"), data.get("c")
    elif isinstance(data, list) and len(data) == 2:
        b, c = data
    else:
        raise ValueError("input: {'b': int, 'c': int} or a [b, c] pair required")
    chi2, p = compute_mcnemar(b, c)
    return {
        "b": b, "c": c, "discordant": b + c,
        "chi2": round(chi2, 4), "p": round(p, 4),
        "alpha": alpha, "significant": p <= alpha,
    }


def demo_data() -> dict:
    # b=12, c=3: chi2 = 64/15 = 4.2667, p ~= 0.0389 — significant at 0.05.
    return {"b": 12, "c": 3}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="McNemar paired-comparison gate")
    ap.add_argument("--input", type=Path, help="discordant-counts JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo counts")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--alpha", type=float, default=DEFAULT_ALPHA)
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
        result = score_mcnemar(data, args.alpha)
        payload = (json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
                   if args.json else None)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if payload is not None:
        print(payload)
    else:
        print(f"McNemar b={result['b']} c={result['c']} chi2={result['chi2']} "
              f"p={result['p']} alpha={result['alpha']}")
        print("SIGNIFICANT" if result["significant"] else "NOT SIGNIFICANT")
    return 0 if result["significant"] else 1


if __name__ == "__main__":
    sys.exit(main())
