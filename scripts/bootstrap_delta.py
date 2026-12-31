#!/usr/bin/env python3
"""Paired bootstrap delta CI over single-file paired score JSONL.

Input: one record per item, ``{"a_score": 0.9, "b_score": 0.7}`` (aliases:
a/b, score_a/score_b, model_a_score/model_b_score; scores are any finite
numbers). Delta = mean(b) - mean(a). Resamples draw item indices with
replacement (same indices for both models) and record the resampled
delta. Reports observed delta, bootstrap SE, percentile CI, BCa CI
(jackknife bias/acceleration), and the fraction of resamples > 0.
``--confidence`` (default 0.95) sets both intervals; exit 2 iff the
selected ``--interval percentile|bca`` CI includes 0. ``--generate N
--seed S --mode b_better|equal|a_better`` builds deterministic paired
scores from a shared latent difficulty. Schema
``continuous/bootstrap-delta/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/bootstrap-delta/v1"
_A_KEYS = ("a_score", "a", "score_a", "model_a_score")
_B_KEYS = ("b_score", "b", "score_b", "model_b_score")
_MODES = ("b_better", "equal", "a_better")
# (delta mean, delta sd) per mode; shared latent difficulty in [0, 1].
_GEN = {"b_better": (0.15, 0.10), "equal": (0.0, 0.10), "a_better": (-0.15, 0.10)}


def _score(rec: dict, keys: tuple[str, ...], lineno: int, field: str) -> float:
    for key in keys:
        if key in rec:
            value = rec[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"line {lineno}: {field} must be a finite number, got {value!r}")
            return float(value)
    raise ValueError(f"line {lineno}: missing {field} ({'/'.join(keys)})")


def load_jsonl(path: str) -> list[tuple[float, float]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        rows = []
        for lineno, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(rec, dict):
                raise ValueError(f"line {lineno}: expected object, got {type(rec).__name__}")
            rows.append((_score(rec, _A_KEYS, lineno, "a_score"),
                         _score(rec, _B_KEYS, lineno, "b_score")))
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


def generate(n: int, seed: int, mode: str) -> list[tuple[float, float]]:
    if n < 1:
        raise ValueError("n must be >= 1")
    if mode not in _GEN:
        raise ValueError(f"mode must be one of {_MODES}, got {mode!r}")
    rng = random.Random(seed)
    delta_mean, delta_sd = _GEN[mode]
    rows = []
    for _ in range(n):
        base = min(0.95, max(0.05, rng.gauss(0.5, 0.2)))
        rows.append((base, min(1.0, max(0.0, base + rng.gauss(delta_mean, delta_sd)))))
    return rows


def _percentile(sorted_values: list[float], q: float) -> float:
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = q * (len(sorted_values) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_values[lo] if lo == hi else sorted_values[lo] + (pos - lo) * (sorted_values[hi] - sorted_values[lo])


def _norm_ppf(q: float) -> float:
    # Acklam's rational approximation, |error| < 1.15e-9.
    if not 0.0 < q < 1.0:
        raise ValueError("q must be in (0, 1)")
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow, phigh = 0.02425, 1 - 0.02425
    if q < plow:
        r = math.sqrt(-2 * math.log(q))
        return (((((c[0] * r + c[1]) * r + c[2]) * r + c[3]) * r + c[4]) * r + c[5]) / \
               ((((d[0] * r + d[1]) * r + d[2]) * r + d[3]) * r + 1)
    if q > phigh:
        r = math.sqrt(-2 * math.log(1 - q))
        return -(((((c[0] * r + c[1]) * r + c[2]) * r + c[3]) * r + c[4]) * r + c[5]) / \
                ((((d[0] * r + d[1]) * r + d[2]) * r + d[3]) * r + 1)
    r = q - 0.5
    s = r * r
    return (((((a[0] * s + a[1]) * s + a[2]) * s + a[3]) * s + a[4]) * s + a[5]) * r / \
           (((((b[0] * s + b[1]) * s + b[2]) * s + b[3]) * s + b[4]) * s + 1)


def _bca(sorted_boot: list[float], observed: float, pairs: list[tuple[float, float]],
         alpha: float) -> tuple[float, float]:
    n = len(pairs)
    below = sum(1 for v in sorted_boot if v < observed)
    z0 = _norm_ppf(min(1 - 1e-12, max(1e-12, below / len(sorted_boot))))
    jack = []
    for i in range(n):
        rest = [d for j, d in enumerate(pairs) if j != i]
        jack.append(sum(b - a for a, b in rest) / len(rest))
    jack_mean = sum(jack) / n
    num = sum((jack_mean - j) ** 3 for j in jack)
    den = 6 * (sum((jack_mean - j) ** 2 for j in jack) ** 1.5)
    accel = num / den if den else 0.0

    def adjusted(q: float) -> float:
        zq = _norm_ppf(q)
        denom = 1 - accel * (z0 + zq)
        return _norm_ppf(z0 + (z0 + zq) / denom) if denom else z0

    def _level(q: float) -> float:
        return min(1 - 1e-12, max(1e-12, _norm_ppf_adjusted(z0, accel, q, below, len(sorted_boot))))
    return (_percentile(sorted_boot, _level(alpha / 2)),
            _percentile(sorted_boot, _level(1 - alpha / 2)))


def _norm_cdf(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def _norm_ppf_adjusted(z0: float, accel: float, q: float, below: int, total: int) -> float:
    # BCa adjusted quantile level: Phi(z0 + (z0 + z_q) / (1 - a*(z0 + z_q))).
    zq = _norm_ppf(q)
    denom = 1 - accel * (z0 + zq)
    return _norm_cdf(z0 + (z0 + zq) / denom) if denom else _norm_cdf(z0)


def analyze(pairs: list[tuple[float, float]], resamples: int = 2000, seed: int = 42,
            confidence: float = 0.95) -> dict:
    if resamples < 100:
        raise ValueError("resamples must be >= 100")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be in (0, 1)")
    if len(pairs) < 2:
        raise ValueError("need at least 2 paired records")
    deltas = [b - a for a, b in pairs]
    observed = sum(deltas) / len(deltas)
    rng = random.Random(seed)
    boot = []
    for _ in range(resamples):
        boot.append(sum(deltas[rng.randrange(len(deltas))] for _ in range(len(deltas))) / len(deltas))
    boot.sort()
    alpha = 1 - confidence
    pct = (_percentile(boot, alpha / 2), _percentile(boot, 1 - alpha / 2))
    bca = _bca(boot, observed, pairs, alpha)
    mean_boot = sum(boot) / len(boot)
    se = math.sqrt(sum((v - mean_boot) ** 2 for v in boot) / (len(boot) - 1))
    return {"schema": SCHEMA, "n": len(pairs), "resamples": resamples,
            "confidence": confidence, "observed_delta_b_minus_a": observed,
            "bootstrap_se": se, "fraction_resamples_positive": sum(1 for v in boot if v > 0) / len(boot),
            "percentile_ci": {"low": pct[0], "high": pct[1]},
            "bca_ci": {"low": bca[0], "high": bca[1]}}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Paired bootstrap delta CI over paired score JSONL")
    p.add_argument("--input", default=None, help="JSONL {a_score, b_score} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N paired synthetic scores")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="b_better", choices=_MODES)
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--resamples", type=int, default=2000)
    p.add_argument("--confidence", type=float, default=0.95)
    p.add_argument("--interval", default="percentile", choices=["percentile", "bca"])
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            pairs = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for a, b in pairs:
                    print(json.dumps({"a_score": a, "b_score": b}))
                return 0
        elif args.input:
            pairs = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(pairs, args.resamples, args.seed, args.confidence)
    except (OSError, ValueError) as exc:
        print(f"bootstrap-delta: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        ci = result[f"{args.interval}_ci"]
        print(f"n={result['n']} delta_b_minus_a={result['observed_delta_b_minus_a']:+.4f} "
              f"se={result['bootstrap_se']:.4f} {args.interval}_ci=[{ci['low']:+.4f}, {ci['high']:+.4f}] "
              f"frac_positive={result['fraction_resamples_positive']:.4f}")
    ci = result[f"{args.interval}_ci"]
    return 2 if ci["low"] <= 0 <= ci["high"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
