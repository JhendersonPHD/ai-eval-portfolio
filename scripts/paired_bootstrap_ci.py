#!/usr/bin/env python3
"""Paired-bootstrap confidence intervals over single-file paired metric JSONL.

Input: one record per item, ``{"a_score": 0.9, "b_score": 0.7}``
(aliases a/b, score_a/score_b, model_a_score/model_b_score; finite
numbers, any range). Resamples draw item indices with replacement and
apply the same indices to both models (paired). Reports mean_a,
mean_b, observed delta = mean(b) - mean(a), bootstrap SE of the
delta, Cohen's dz on the paired differences, fraction of resamples
with delta > 0, and three delta CIs at ``--confidence``: percentile,
BCa (jackknife bias/acceleration), and normal (delta +/- z*SE).
``--interval percentile|bca|normal`` selects the CI used for the
exit code: exit 2 iff it includes 0. ``--generate N --seed S
--mode b_better|equal|a_better`` builds deterministic paired scores
from a shared latent difficulty. Distinct from bootstrap_delta.py
(delta only, no dz/normal CI) and paired_bootstrap.py (two-file
{id, score} inputs). Stdlib only, offline.
Schema ``continuous/paired-bootstrap-ci/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys

SCHEMA = "continuous/paired-bootstrap-ci/v1"
_A_KEYS = ("a_score", "a", "score_a", "model_a_score")
_B_KEYS = ("b_score", "b", "score_b", "model_b_score")
_MODES = ("b_better", "equal", "a_better")
_INTERVALS = ("percentile", "bca", "normal")
_NORM = statistics.NormalDist()


def _pick(obj, keys, lineno):
    _ = obj
    for k in keys:
        if k in obj:
            return obj[k]
    raise KeyError


def _score(value, keys, lineno):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError(f"line {lineno}: {keys[0]} must be a finite number, got {value!r}")
    return float(value)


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
            try:
                a = _score(_pick(obj, _A_KEYS, lineno), _A_KEYS, lineno)
                b = _score(_pick(obj, _B_KEYS, lineno), _B_KEYS, lineno)
            except KeyError:
                raise ValueError(f"line {lineno}: missing one of {_A_KEYS} and {_B_KEYS}") from None
            rows.append((a, b))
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
        latent = rng.random()  # shared item difficulty in [0, 1]
        if mode == "b_better":
            shift = 0.15
        elif mode == "a_better":
            shift = -0.15
        else:
            shift = 0.0
        a = min(1.0, max(0.0, latent + rng.gauss(0, 0.05)))
        b = min(1.0, max(0.0, latent + shift + rng.gauss(0, 0.05)))
        rows.append((a, b))
    return rows


def _mean(xs):
    return sum(xs) / len(xs)


def _percentile(sorted_vals, q):
    # Linear interpolation, numpy-style 'linear' method.
    if not sorted_vals:
        raise ValueError("empty")
    pos = q * (len(sorted_vals) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return sorted_vals[int(pos)]
    return sorted_vals[lo] + (pos - lo) * (sorted_vals[hi] - sorted_vals[lo])


def _bca_ci(boot, observed, jackknife_deltas, confidence):
    alpha = 1.0 - confidence
    z_lo, z_hi = _NORM.inv_cdf(alpha / 2), _NORM.inv_cdf(1 - alpha / 2)
    frac_below = sum(1 for v in boot if v < observed) / len(boot)
    frac_below = min(max(frac_below, 1e-9), 1 - 1e-9)
    z0 = _NORM.inv_cdf(frac_below)
    jack_mean = _mean(jackknife_deltas)
    diffs = [jack_mean - d for d in jackknife_deltas]
    denom = sum(d * d for d in diffs) ** 1.5
    accel = sum(d ** 3 for d in diffs) / (6 * denom) if denom else 0.0

    def adjusted(z):
        return _NORM.cdf(z0 + (z0 + z) / (1 - accel * (z0 + z)))

    return [_percentile(sorted(boot), adjusted(z_lo)),
            _percentile(sorted(boot), adjusted(z_hi))]


def analyze(rows, resamples=2000, seed=42, confidence=0.95, interval="percentile"):
    if resamples < 100:
        raise ValueError("resamples must be >= 100")
    if not 0.5 < confidence < 1.0:
        raise ValueError("confidence must be in (0.5, 1)")
    if interval not in _INTERVALS:
        raise ValueError(f"interval must be one of {_INTERVALS}")
    if len(rows) < 2:
        raise ValueError("need at least 2 rows")
    diffs = [b - a for a, b in rows]
    observed = _mean(diffs)
    sd = statistics.stdev(diffs) if len(diffs) > 1 else 0.0
    rng = random.Random(seed)
    n = len(rows)
    boot = []
    for _ in range(resamples):
        idx = [rng.randrange(n) for _ in range(n)]
        boot.append(_mean([diffs[i] for i in idx]))
    sorted_boot = sorted(boot)
    alpha = 1.0 - confidence
    percentile_ci = [_percentile(sorted_boot, alpha / 2),
                     _percentile(sorted_boot, 1 - alpha / 2)]
    se = statistics.stdev(boot) if len(boot) > 1 else 0.0
    z = _NORM.inv_cdf(1 - alpha / 2)
    normal_ci = [observed - z * se, observed + z * se]
    jack = []
    for i in range(n):
        jack.append(_mean([d for j, d in enumerate(diffs) if j != i]))
    bca_ci = _bca_ci(boot, observed, jack, confidence)
    cis = {"percentile": percentile_ci, "bca": bca_ci, "normal": normal_ci}
    return {
        "schema": SCHEMA, "n_items": n,
        "mean_a": _mean([a for a, _ in rows]),
        "mean_b": _mean([b for _, b in rows]),
        "delta": observed, "cohen_dz": observed / sd if sd else 0.0,
        "bootstrap_se": se, "resamples": resamples, "seed": seed,
        "confidence": confidence, "interval": interval,
        "frac_positive": sum(1 for v in boot if v > 0) / len(boot),
        "percentile_ci": percentile_ci, "bca_ci": bca_ci, "normal_ci": normal_ci,
        "selected_ci": cis[interval],
        "significant": not (cis[interval][0] <= 0 <= cis[interval][1]),
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Paired-bootstrap CI, paired metric JSONL")
    p.add_argument("--input", default="-")
    p.add_argument("--generate", type=int, metavar="N")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", choices=_MODES, default="b_better")
    p.add_argument("--resamples", type=int, default=2000)
    p.add_argument("--confidence", type=float, default=0.95)
    p.add_argument("--interval", choices=_INTERVALS, default="percentile")
    p.add_argument("--emit-jsonl", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            rows = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for a, b in rows:
                    print(json.dumps({"a_score": a, "b_score": b}))
                return 0
        else:
            rows = load_jsonl(args.input)
        result = analyze(rows, resamples=args.resamples, seed=args.seed,
                         confidence=args.confidence, interval=args.interval)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        ci = result["selected_ci"]
        print(f"delta={result['delta']:+.4f} mean_a={result['mean_a']:.4f} "
              f"mean_b={result['mean_b']:.4f} cohen_dz={result['cohen_dz']:+.4f} "
              f"bootstrap_se={result['bootstrap_se']:.4f} "
              f"{args.interval}_ci=[{ci[0]:+.4f}, {ci[1]:+.4f}] "
              f"significant={result['significant']} n={result['n_items']} "
              f"resamples={result['resamples']}")
    return 0 if result["significant"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
