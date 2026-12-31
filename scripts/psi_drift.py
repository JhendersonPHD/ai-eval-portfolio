#!/usr/bin/env python3
"""Population Stability Index (PSI) distribution-shift CLI over score JSONL.

Input: --expected PATH and --actual PATH, or one JSONL with a split field
(expected|baseline vs actual|current|production; aliases split/source/set,
score|value|pred). Bins are expected-distribution quantiles (linear
interpolation); proportions floored at --epsilon (default 1e-4, no renormalize).
PSI = sum (actual_pct - expected_pct) * ln(actual_pct / expected_pct).
Bands: <0.1 stable, <0.25 moderate, else significant. Schema: continuous/psi-drift/v1.
"""
from __future__ import annotations

import argparse, bisect, json, math, random, sys

SCHEMA = "continuous/psi-drift/v1"
_SCORE_KEYS = ("score", "value", "pred", "prediction")
_SPLIT_KEYS = ("split", "source", "set")
_EXPECTED = {"expected", "baseline", "reference", "train"}
_ACTUAL = {"actual", "current", "production", "live", "test"}
_MODES = ("stable", "shifted", "scaled")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj and obj[k] not in (None, ""):
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _number(value, lineno):
    if isinstance(value, bool):
        raise ValueError(f"line {lineno}: score must be a number")
    try:
        out = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"line {lineno}: score must be a number") from None
    if not math.isfinite(out):
        raise ValueError(f"line {lineno}: score must be finite")
    return out


def _read_scores(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    values = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path} line {lineno}: bad JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"{path} line {lineno}: expected object")
            values.append(_number(_pick(obj, _SCORE_KEYS, lineno), lineno))
    finally:
        if handle is not sys.stdin:
            handle.close()
    return values


def load_split(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    expected, actual = [], []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: bad JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            split = str(_pick(obj, _SPLIT_KEYS, lineno)).strip().lower()
            value = _number(_pick(obj, _SCORE_KEYS, lineno), lineno)
            if split in _EXPECTED:
                expected.append(value)
            elif split in _ACTUAL:
                actual.append(value)
            else:
                raise ValueError(f"line {lineno}: unknown split {split!r}")
    finally:
        if handle is not sys.stdin:
            handle.close()
    return expected, actual


def _quantile(sorted_values, q):
    if not sorted_values:
        raise ValueError("no values")
    pos = q * (len(sorted_values) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return sorted_values[int(pos)]
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def _bin_counts(values, edges):
    counts = [0] * (len(edges) + 1)
    for v in values:
        counts[bisect.bisect_right(edges, v)] += 1
    return counts


def analyze(expected, actual, bins=10, epsilon=1e-4):
    if bins < 2:
        raise ValueError("--bins needs >=2")
    if not (0 < epsilon < 1):
        raise ValueError("--epsilon must be in (0, 1)")
    if len(expected) < bins:
        raise ValueError(f"need >= {bins} expected values for {bins} bins, got {len(expected)}")
    if not actual:
        raise ValueError("no actual values")
    ordered = sorted(expected)
    if ordered[0] == ordered[-1]:
        raise ValueError("expected distribution has no spread (all values equal)")
    edges = []
    for i in range(1, bins):
        edge = _quantile(ordered, i / bins)
        if not edges or edge > edges[-1]:
            edges.append(edge)
    if not edges:
        raise ValueError("expected distribution has no spread (all values equal)")
    e_counts = _bin_counts(expected, edges)
    a_counts = _bin_counts(actual, edges)
    detail, psi = [], 0.0
    for idx, (ec, ac) in enumerate(zip(e_counts, a_counts)):
        e_pct = max(ec / len(expected), epsilon)
        a_pct = max(ac / len(actual), epsilon)
        contrib = (a_pct - e_pct) * math.log(a_pct / e_pct)
        psi += contrib
        detail.append({"bin": idx, "lower": edges[idx - 1] if idx else None,
                       "upper": edges[idx] if idx < len(edges) else None,
                       "expected_count": ec, "actual_count": ac,
                       "expected_pct": e_pct, "actual_pct": a_pct, "contribution": contrib})
    band = "stable" if psi < 0.1 else "moderate" if psi < 0.25 else "significant"
    return {"schema": SCHEMA, "psi": psi, "band": band, "n_bins": len(detail),
            "n_expected": len(expected), "n_actual": len(actual), "epsilon": epsilon,
            "edges": edges, "bins": detail}


def generate(num, seed, mode):
    if num < 1:
        raise ValueError("--generate needs >=1")
    rng = random.Random(seed)
    expected = [rng.gauss(0.0, 1.0) for _ in range(num)]
    if mode == "stable":
        actual = [rng.gauss(0.0, 1.0) for _ in range(num)]
    elif mode == "shifted":
        actual = [rng.gauss(1.0, 1.0) for _ in range(num)]
    else:
        actual = [rng.gauss(0.0, 2.0) for _ in range(num)]
    return expected, actual


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="PSI distribution shift over score JSONL")
    p.add_argument("input", nargs="?", help="single split JSONL, '-' for stdin")
    p.add_argument("--expected", help="expected/baseline score JSONL")
    p.add_argument("--actual", help="actual/current score JSONL")
    p.add_argument("--json", action="store_true")
    p.add_argument("--bins", type=int, default=10)
    p.add_argument("--epsilon", type=float, default=1e-4)
    p.add_argument("--max-psi", type=float, default=None, help="exit 2 if PSI above this")
    p.add_argument("--generate", type=int, default=None, metavar="N")
    p.add_argument("--mode", choices=_MODES, default="stable")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print split rows")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            expected, actual = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for v in expected:
                    print(json.dumps({"split": "expected", "score": v}))
                for v in actual:
                    print(json.dumps({"split": "actual", "score": v}))
                return 0
        elif args.expected and args.actual:
            expected, actual = _read_scores(args.expected), _read_scores(args.actual)
        elif args.input:
            expected, actual = load_split(args.input)
        else:
            p.error("input, --expected/--actual, or --generate required")
        result = analyze(expected, actual, bins=args.bins, epsilon=args.epsilon)
    except (ValueError, OSError) as exc:
        print(f"psi_drift: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"psi={result['psi']:.4f} band={result['band']} n_bins={result['n_bins']} "
              f"n_expected={result['n_expected']} n_actual={result['n_actual']}")
        for b in result["bins"]:
            print(f"bin {b['bin']}: expected_pct={b['expected_pct']:.4f} actual_pct={b['actual_pct']:.4f} contribution={b['contribution']:.4f}")
    return 2 if args.max_psi is not None and result["psi"] > args.max_psi else 0


if __name__ == "__main__":
    raise SystemExit(main())
