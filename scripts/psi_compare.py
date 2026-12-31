#!/usr/bin/env python3
"""Population Stability Index (PSI) between two score files.

Baseline and candidate are separate JSONL files (positional, or
--baseline/--candidate): {"score": <number>} (aliases value/prediction/
prob). Bins are equal-width over [--score-min, --score-max] (default
0..1) or baseline quantiles (--binning quantile). Proportions are
floored at --epsilon (no renormalization); per-bin contribution =
(actual - expected) * ln(actual / expected). Also reports KS statistic,
mean/median shift, and worst bin. Verdict: <0.1 stable, <0.25 moderate,
else significant. --max-psi exits 2 iff psi > threshold.
Schema: continuous/psi-compare/v1. Distinct from score_psi.py /
psi_drift.py (single-file split input, no KS/shift stats).
"""
from __future__ import annotations

import argparse, bisect, json, math, random, sys

SCHEMA = "continuous/psi-compare/v1"
_SCORE_KEYS = ("score", "value", "prediction", "prob")
_MODES = ("stable", "shifted", "reversed")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj:
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def load_scores(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        out = []
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected JSON object")
            v = _pick(obj, _SCORE_KEYS, lineno)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError(f"line {lineno}: score must be a finite number")
            out.append(float(v))
        if not out:
            raise ValueError(f"{path}: no rows")
        return out
    finally:
        if handle is not sys.stdin:
            handle.close()


def _quantile(sorted_vals, q):
    if not sorted_vals:
        raise ValueError("quantile of empty data")
    pos = q * (len(sorted_vals) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_vals[lo] if lo == hi else sorted_vals[lo] + (pos - lo) * (sorted_vals[hi] - sorted_vals[lo])


def _edges(baseline, bins, binning, lo, hi):
    if binning == "equal-width":
        if hi <= lo:
            raise ValueError("--score-max must exceed --score-min")
        return [lo + (hi - lo) * i / bins for i in range(bins + 1)]
    edges = sorted({_quantile(sorted(baseline), i / bins) for i in range(1, bins)})
    if not edges:
        raise ValueError("baseline has too few distinct values for quantile bins")
    return [float("-inf")] + edges + [float("inf")]


def _counts(scores, edges):
    c = [0] * (len(edges) - 1)
    for s in scores:
        i = bisect.bisect_right(edges, s) - 1
        c[min(max(i, 0), len(c) - 1)] += 1
    return c


def _median(vals):
    s = sorted(vals)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def analyze(baseline, candidate, bins=10, binning="quantile", epsilon=1e-4,
            score_min=0.0, score_max=1.0):
    if bins < 2:
        raise ValueError("--bins needs >=2")
    if epsilon <= 0:
        raise ValueError("--epsilon must be >0")
    for name, vals in (("baseline", baseline), ("candidate", candidate)):
        if not vals:
            raise ValueError(f"{name}: need >=1 score")
        if binning == "equal-width" and any(not (score_min <= v <= score_max) for v in vals):
            raise ValueError(f"{name}: score outside [{score_min}, {score_max}]")
    edges = _edges(baseline, bins, binning, score_min, score_max)
    bc, cc = _counts(baseline, edges), _counts(candidate, edges)
    detail, psi = [], 0.0
    for i in range(len(bc)):
        e = max(bc[i] / len(baseline), epsilon)
        a = max(cc[i] / len(candidate), epsilon)
        contrib = (a - e) * math.log(a / e)
        psi += contrib
        detail.append({"bin": i, "lower": edges[i], "upper": edges[i + 1],
                       "expected_count": bc[i], "actual_count": cc[i],
                       "expected_proportion": e, "actual_proportion": a,
                       "contribution": contrib})
    worst = max(detail, key=lambda d: d["contribution"])
    # KS statistic over pooled sorted values
    sb, sc = sorted(baseline), sorted(candidate)
    ks = 0.0
    for v in sorted(set(sb) | set(sc)):
        ks = max(ks, abs(bisect.bisect_right(sb, v) / len(sb) - bisect.bisect_right(sc, v) / len(sc)))
    return {"schema": SCHEMA, "n_baseline": len(baseline), "n_candidate": len(candidate),
            "bins": len(detail), "binning": binning, "epsilon": epsilon,
            "psi": psi, "ks_statistic": ks,
            "mean_shift": sum(candidate) / len(candidate) - sum(baseline) / len(baseline),
            "median_shift": _median(candidate) - _median(baseline),
            "verdict": "stable" if psi < 0.1 else "moderate" if psi < 0.25 else "significant",
            "worst_bin": worst["bin"], "bin_detail": detail}


def generate(num, seed, mode):
    if num < 1:
        raise ValueError("--generate needs >=1")
    rng = random.Random(seed)
    baseline = [min(1.0, max(0.0, rng.gauss(0.5, 0.15))) for _ in range(num)]
    if mode == "stable":
        candidate = [min(1.0, max(0.0, rng.gauss(0.5, 0.15))) for _ in range(num)]
    elif mode == "shifted":
        candidate = [min(1.0, max(0.0, rng.gauss(0.75, 0.12))) for _ in range(num)]
    else:  # reversed: mirror baseline distribution
        candidate = [min(1.0, max(0.0, rng.gauss(0.25, 0.12))) for _ in range(num)]
    return baseline, candidate


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="PSI between baseline and candidate score JSONL files")
    p.add_argument("baseline", nargs="?", help="baseline JSONL path, '-' for stdin")
    p.add_argument("candidate", nargs="?", help="candidate JSONL path")
    p.add_argument("--baseline", dest="baseline_opt", default=None)
    p.add_argument("--candidate", dest="candidate_opt", default=None)
    p.add_argument("--json", action="store_true")
    p.add_argument("--bins", type=int, default=10)
    p.add_argument("--binning", choices=("quantile", "equal-width"), default="quantile")
    p.add_argument("--epsilon", type=float, default=1e-4)
    p.add_argument("--score-min", type=float, default=0.0)
    p.add_argument("--score-max", type=float, default=1.0)
    p.add_argument("--max-psi", type=float, default=None, help="exit 2 if psi above this")
    p.add_argument("--generate", type=int, default=None, metavar="N")
    p.add_argument("--mode", choices=_MODES, default="stable")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--emit", action="store_true", help="with --generate, print baseline then candidate JSONL separated by ---")
    args = p.parse_args(argv)
    try:
        if args.generate:
            baseline, candidate = generate(args.generate, args.seed, args.mode)
            if args.emit:
                for v in baseline:
                    print(json.dumps({"score": v}))
                print("---")
                for v in candidate:
                    print(json.dumps({"score": v}))
                return 0
        else:
            bp, cp = args.baseline_opt or args.baseline, args.candidate_opt or args.candidate
            if not bp or not cp:
                raise ValueError("need baseline and candidate paths (or --generate N)")
            baseline, candidate = load_scores(bp), load_scores(cp)
        result = analyze(baseline, candidate, bins=args.bins, binning=args.binning,
                         epsilon=args.epsilon, score_min=args.score_min, score_max=args.score_max)
    except (ValueError, OSError) as exc:
        print(f"psi_compare: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"psi={result['psi']:.4f} verdict={result['verdict']} ks={result['ks_statistic']:.4f} "
              f"mean_shift={result['mean_shift']:+.4f} median_shift={result['median_shift']:+.4f} "
              f"worst_bin={result['worst_bin']} binning={result['binning']} "
              f"n_baseline={result['n_baseline']} n_candidate={result['n_candidate']}")
    return 2 if args.max_psi is not None and result["psi"] > args.max_psi else 0


if __name__ == "__main__":
    raise SystemExit(main())
