#!/usr/bin/env python3
"""Expected Calibration Error (ECE) over equal-width bins, score JSONL.

Input: one record per prediction, ``{"score": 0.9, "label": 1}``
(score aliases confidence|prob|probability|p; label aliases
label|correct|ok|passed, bool or 0/1). Scores must be in [0, 1].
Bins are equal-width over [0, 1] (bin i covers [i/bins, (i+1)/bins);
the last bin also includes 1.0). Per bin: n, mean_score, accuracy,
signed bias (accuracy - mean_score), gap, ECE contribution
(n/N * gap). ECE = sum of contributions; MCE = max gap over non-empty
bins. Also reports the worst bin, empty-bin count, and sparse bins
(n < --min-bin-count). --max-ece / --max-mce exit 2 iff exceeded.
Deterministic --generate calibrated|overconfident|underconfident
(latent truth drawn first, then score tempered). Stdlib only, offline.
Schema ``continuous/ece-equal-width/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/ece-equal-width/v1"
_SCORE_KEYS = ("score", "confidence", "prob", "probability", "p")
_LABEL_KEYS = ("label", "correct", "ok", "passed")
_MODES = ("calibrated", "overconfident", "underconfident")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj:
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _label(value, lineno):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)) and value in (0, 1):
        return int(value)
    if isinstance(value, str) and value.lower() in ("true", "1", "yes", "pass"):
        return 1
    if isinstance(value, str) and value.lower() in ("false", "0", "no", "fail"):
        return 0
    raise ValueError(f"line {lineno}: label must be bool/0/1, got {value!r}")


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    rows = []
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
            score = _pick(obj, _SCORE_KEYS, lineno)
            if not isinstance(score, (int, float)) or isinstance(score, bool) \
                    or not math.isfinite(score) or not 0.0 <= score <= 1.0:
                raise ValueError(f"line {lineno}: score must be a finite number in [0, 1], got {score!r}")
            rows.append((float(score), _label(_pick(obj, _LABEL_KEYS, lineno), lineno)))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not rows:
        raise ValueError("no rows")
    return rows


def generate(n, seed, mode):
    if n < 1:
        raise ValueError("n must be >= 1")
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        u = rng.random()  # latent true probability
        label = 1 if rng.random() < u else 0
        if mode == "overconfident":
            score = 1.0 - (1.0 - u) ** 2
        elif mode == "underconfident":
            score = u ** 2
        else:
            score = u
        rows.append((score, label))
    return rows


def analyze(rows, bins=10, min_bin_count=1):
    if bins < 2:
        raise ValueError("bins must be >= 2")
    if min_bin_count < 1:
        raise ValueError("min_bin_count must be >= 1")
    if not rows:
        raise ValueError("no rows")
    detail, ece, mce, worst = [], 0.0, 0.0, None
    for i in range(bins):
        lo, hi = i / bins, (i + 1) / bins
        members = [(s, y) for s, y in rows
                   if (lo <= s < hi) or (i == bins - 1 and s == 1.0)]
        if not members:
            detail.append({"bin": i, "lo": lo, "hi": hi, "n": 0, "mean_score": None,
                           "accuracy": None, "bias": None, "gap": None,
                           "contribution": 0.0, "sparse": False})
            continue
        mean_score = sum(s for s, _ in members) / len(members)
        acc = sum(y for _, y in members) / len(members)
        gap = abs(acc - mean_score)
        contrib = len(members) / len(rows) * gap
        ece += contrib
        mce = max(mce, gap)
        entry = {"bin": i, "lo": lo, "hi": hi, "n": len(members),
                 "mean_score": mean_score, "accuracy": acc, "bias": acc - mean_score,
                 "gap": gap, "contribution": contrib, "sparse": len(members) < min_bin_count}
        detail.append(entry)
        if worst is None or gap > worst["gap"]:
            worst = entry
    return {"schema": SCHEMA, "n": len(rows), "bins_requested": bins, "bins": len(detail),
            "ece": ece, "mce": mce, "worst_bin": worst,
            "empty_bins": sum(1 for d in detail if d["n"] == 0),
            "sparse_bins": [d["bin"] for d in detail if d["sparse"]],
            "accuracy": sum(y for _, y in rows) / len(rows),
            "mean_score": sum(s for s, _ in rows) / len(rows),
            "bin_detail": detail}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="ECE over equal-width bins, score JSONL")
    p.add_argument("--input", default="-")
    p.add_argument("--generate", type=int, metavar="N")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", choices=_MODES, default="calibrated")
    p.add_argument("--bins", type=int, default=10)
    p.add_argument("--min-bin-count", type=int, default=1)
    p.add_argument("--max-ece", type=float, default=None)
    p.add_argument("--max-mce", type=float, default=None)
    p.add_argument("--emit-jsonl", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            rows = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for score, label in rows:
                    print(json.dumps({"score": score, "label": label}))
                return 0
        else:
            rows = load_jsonl(args.input)
        result = analyze(rows, bins=args.bins, min_bin_count=args.min_bin_count)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"ece={result['ece']:.4f} mce={result['mce']:.4f} accuracy={result['accuracy']:.4f} "
              f"mean_score={result['mean_score']:.4f} n={result['n']} bins={result['bins']} "
              f"empty_bins={result['empty_bins']} worst_bin={result['worst_bin']['bin'] if result['worst_bin'] else None}")
    if (args.max_ece is not None and result["ece"] > args.max_ece) or \
       (args.max_mce is not None and result["mce"] > args.max_mce):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
