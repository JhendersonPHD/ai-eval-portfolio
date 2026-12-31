#!/usr/bin/env python3
"""Brier score gate (MIT-licensed, et1 Wave 1564, L3 Portfolio).

Standalone, stdlib-only, offline. Companion to ece_gate (bin
aggregates), auroc_gate, wilson_ci_gate and f1_gate: reports the
Brier score for per-sample probabilities and gates it against a
ceiling (default 0.25, the constant 0.5 forecast). A model can rank
well (AUROC) yet be miscalibrated; Brier penalises both. Exit 0 =
Brier <= ceiling, 1 = above ceiling, 2 = bad input.

Brier score: mean over samples of (p - y)^2, p in [0, 1], y in {0, 1}.
Lower is better; 0 = perfect, 0.25 = coin-flip constant forecast.

Input JSON: {"samples": [{"label": 0|1, "prob": finite number in [0,1]},
...]} or a bare list of such samples. Extra keys ignored (never
echoed). Output is zero-leak: only counts, Brier, and the verdict.
Deterministic: no clock, no randomness. --json uses allow_nan=False.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_MAX_BRIER = 0.25


def _finite_float(v: object, name: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{name} must be a finite number; got {v}")
    return float(v)


def compute_brier(samples: list[dict]) -> float:
    if not samples:
        raise ValueError("samples: non-empty list required")
    total = 0.0
    for i, s in enumerate(samples):
        if not isinstance(s, dict):
            raise ValueError(f"samples[{i}]: {{'label': 0|1, 'prob': number}} required")
        label = s.get("label")
        if isinstance(label, bool) or label not in (0, 1):
            raise ValueError(f"samples[{i}]: label must be 0 or 1; got {label}")
        prob = _finite_float(s.get("prob"), f"samples[{i}].prob")
        if not 0.0 <= prob <= 1.0:
            raise ValueError(f"samples[{i}]: prob must be within [0, 1]; got {prob}")
        total += (prob - int(label)) ** 2
    return total / len(samples)


def score_brier(data: object, max_brier: float = DEFAULT_MAX_BRIER) -> dict:
    max_brier = _finite_float(max_brier, "max_brier")
    if not 0.0 <= max_brier <= 1.0:
        raise ValueError(f"max_brier must be within [0, 1]; got {max_brier}")
    samples = data.get("samples") if isinstance(data, dict) else data
    if not isinstance(samples, list) or not samples:
        raise ValueError("input: {'samples': [...]} or a non-empty list of samples required")
    brier = compute_brier(samples)
    return {
        "n": len(samples),
        "n_positives": sum(1 for s in samples if s["label"] == 1),
        "n_negatives": sum(1 for s in samples if s["label"] == 0),
        "brier": round(brier, 4),
        "max_brier": max_brier,
        "passes": brier <= max_brier,
    }


def demo_data() -> dict:
    # (0.1^2 + 0.2^2 + 0.2^2 + 0.1^2) / 4 = 0.025 — well under 0.25.
    return {"samples": [
        {"label": 1, "prob": 0.9}, {"label": 1, "prob": 0.8},
        {"label": 0, "prob": 0.2}, {"label": 0, "prob": 0.1},
    ]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Brier score gate")
    ap.add_argument("--input", type=Path, help="samples JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo samples")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--max-brier", type=float, default=DEFAULT_MAX_BRIER)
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
        result = score_brier(data, args.max_brier)
        payload = (json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
                   if args.json else None)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if payload is not None:
        print(payload)
    else:
        print(f"Brier {result['brier']} "
              f"({result['n_positives']} pos / {result['n_negatives']} neg, n={result['n']}) "
              f"max_brier={result['max_brier']}")
        print("PASS" if result["passes"] else "ABOVE CEILING")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
