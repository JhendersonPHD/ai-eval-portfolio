#!/usr/bin/env python3
"""Population Stability Index (PSI) for score shift, single-file JSONL.

Input: one record per scored item, ``{"split": "baseline"|"current",
"score": <number>}`` (split aliases set|period|source; values
baseline|base|reference|ref and current|prod|production; score aliases
value|prediction|prob). Scores must lie in [--score-min, --score-max]
(default 0..1). Bins are equal-width over that range (default) or
baseline quantiles (--binning quantile, unique edges only). Zero
proportions are floored at --epsilon then renormalized; per bin
contribution = (actual - expected) * ln(actual / expected), PSI is the
sum. Verdict bands: <0.1 stable, <0.25 moderate, else significant.
--max-psi exits 2 iff psi > threshold. Deterministic --generate
stable|shifted|reversed (N rows per split). Stdlib only, offline.
Schema ``continuous/score-psi/v1``.
"""
from __future__ import annotations

import argparse
import bisect
import json
import math
import random
import sys

SCHEMA = "continuous/score-psi/v1"
_SPLIT_KEYS = ("split", "set", "period", "source")
_SCORE_KEYS = ("score", "value", "prediction", "prob")
_BASE = {"baseline", "base", "reference", "ref"}
_CURR = {"current", "prod", "production"}
_MODES = ("stable", "shifted", "reversed")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj:
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    baseline, current = [], []
    try:
        for lineno, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"line {lineno}: invalid JSON: {e}") from e
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected JSON object")
            split = str(_pick(obj, _SPLIT_KEYS, lineno)).strip().lower()
            score = _pick(obj, _SCORE_KEYS, lineno)
            if not isinstance(score, (int, float)) or isinstance(score, bool) or not math.isfinite(score):
                raise ValueError(f"line {lineno}: score must be a finite number, got {score!r}")
            if split in _BASE:
                baseline.append(float(score))
            elif split in _CURR:
                current.append(float(score))
            else:
                raise ValueError(f"line {lineno}: split must be baseline/current, got {split!r}")
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not baseline or not current:
        raise ValueError("need at least one baseline and one current row")
    return baseline, current


def _quantile(sorted_vals, q):
    if not sorted_vals:
        raise ValueError("no values")
    pos = q * (len(sorted_vals) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_vals[lo] if lo == hi else sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def _edges(baseline, bins, binning, lo, hi):
    if binning == "quantile":
        edges = sorted({_quantile(sorted(baseline), i / bins) for i in range(1, bins)})
        return [lo] + edges + [hi] if edges else [lo, hi]
    return [lo + (hi - lo) * i / bins for i in range(bins + 1)]


def _proportions(values, edges):
    counts = [0] * (len(edges) - 1)
    for v in values:
        counts[min(bisect.bisect_right(edges, v) - 1, len(counts) - 1)] += 1
    return [c / len(values) for c in counts]


def _floor(props, epsilon):
    floored = [max(p, epsilon) for p in props]
    total = sum(floored)
    return [p / total for p in floored]


def analyze(baseline, current, bins=10, epsilon=1e-4, binning="equal-width",
            score_min=0.0, score_max=1.0):
    if bins < 2:
        raise ValueError("bins must be >= 2")
    if not (0.0 < epsilon < 1.0):
        raise ValueError("epsilon must be in (0, 1)")
    if binning not in ("equal-width", "quantile"):
        raise ValueError("binning must be equal-width or quantile")
    if not score_min < score_max:
        raise ValueError("score_min must be < score_max")
    if not baseline or not current:
        raise ValueError("need baseline and current values")
    for v in list(baseline) + list(current):
        if not score_min <= v <= score_max:
            raise ValueError(f"score {v} outside [{score_min}, {score_max}]")
    edges = _edges(baseline, bins, binning, score_min, score_max)
    if len(edges) < 2:
        raise ValueError("degenerate bin edges")
    expected = _floor(_proportions(baseline, edges), epsilon)
    actual = _floor(_proportions(current, edges), epsilon)
    detail, psi = [], 0.0
    for i in range(len(edges) - 1):
        contrib = (actual[i] - expected[i]) * math.log(actual[i] / expected[i])
        psi += contrib
        detail.append({"bin": i, "lo": edges[i], "hi": edges[i + 1],
                       "expected": expected[i], "actual": actual[i], "contribution": contrib})
    verdict = "stable" if psi < 0.1 else "moderate" if psi < 0.25 else "significant"
    return {"schema": SCHEMA, "n_baseline": len(baseline), "n_current": len(current),
            "psi": psi, "verdict": verdict, "binning": binning, "bins_requested": bins,
            "bins": len(detail), "epsilon": epsilon, "score_range": [score_min, score_max],
            "bin_detail": detail}


def generate(n, seed, mode):
    if n < 1:
        raise ValueError("n must be >= 1")
    rng = random.Random(seed)
    if mode == "stable":
        base_params, curr_params = (7, 3), (7, 3)
    elif mode == "shifted":
        base_params, curr_params = (7, 3), (3, 7)
    else:  # reversed
        base_params, curr_params = (3, 7), (7, 3)
    baseline = [rng.betavariate(*base_params) for _ in range(n)]
    current = [rng.betavariate(*curr_params) for _ in range(n)]
    return baseline, current


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="PSI score-shift scorer over {split, score} JSONL")
    p.add_argument("--input", default="-")
    p.add_argument("--generate", type=int, metavar="N", help="N rows per split")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", choices=_MODES, default="stable")
    p.add_argument("--bins", type=int, default=10)
    p.add_argument("--epsilon", type=float, default=1e-4)
    p.add_argument("--binning", choices=("equal-width", "quantile"), default="equal-width")
    p.add_argument("--score-min", type=float, default=0.0)
    p.add_argument("--score-max", type=float, default=1.0)
    p.add_argument("--max-psi", type=float, default=None)
    p.add_argument("--emit-jsonl", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            baseline, current = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for v in baseline:
                    print(json.dumps({"split": "baseline", "score": v}))
                for v in current:
                    print(json.dumps({"split": "current", "score": v}))
                return 0
        else:
            baseline, current = load_jsonl(args.input)
        result = analyze(baseline, current, bins=args.bins, epsilon=args.epsilon,
                         binning=args.binning, score_min=args.score_min, score_max=args.score_max)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"psi={result['psi']:.4f} verdict={result['verdict']} binning={result['binning']} "
              f"bins={result['bins']} n_baseline={result['n_baseline']} n_current={result['n_current']}")
    if args.max_psi is not None and result["psi"] > args.max_psi:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
