#!/usr/bin/env python3
"""Subgroup accuracy disparity + confidence intervals over benchmark JSONL.

Input: {"slice": "group", "correct": true|false|0|1} (slice aliases
group/subgroup/category; correct aliases label/outcome, or pred+gold
equality). Per slice: n, accuracy, Wilson score CI at --confidence
(default 95). Overall accuracy + Wilson CI. Disparity: max-min
accuracy gap, best/worst ratio, and a two-proportion z-test (pooled
SE) between best and worst slices. --max-gap exits 2 iff gap >
threshold. Deterministic --generate fair|biased|noisy.
Schema: continuous/slice-bias/v1.
"""
from __future__ import annotations

import argparse, json, math, random, sys
from collections import defaultdict

SCHEMA = "continuous/slice-bias/v1"
_SLICE_KEYS = ("slice", "group", "subgroup", "category")
_CORRECT_KEYS = ("correct", "label", "outcome")
_MODES = ("fair", "biased", "noisy")


def _norm_ppf(p):
    """Acklam's rational approximation to the standard normal quantile."""
    if not 0.0 < p < 1.0:
        raise ValueError("p must be in (0, 1)")
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow, phigh = 0.02425, 1 - 0.02425
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p <= phigh:
        q = p - 0.5; r = q * q
        return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
               (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    q = math.sqrt(-2 * math.log(1 - p))
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)


def wilson(k, n, confidence=95.0):
    if n < 1:
        raise ValueError("n must be >=1")
    z = _norm_ppf(1 - (1 - confidence / 100.0) / 2)
    phat = k / n
    denom = 1 + z * z / n
    centre = (phat + z * z / (2 * n)) / denom
    half = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def _flag(v, lineno):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)) and v in (0, 1):
        return int(v)
    raise ValueError(f"line {lineno}: correct must be bool/0/1")


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        rows = []
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected JSON object")
            slice_ = next((obj[k] for k in _SLICE_KEYS if k in obj), None)
            if not isinstance(slice_, str) or not slice_.strip():
                raise ValueError(f"line {lineno}: missing slice/group string")
            if any(k in obj for k in _CORRECT_KEYS):
                correct = _flag(next(obj[k] for k in _CORRECT_KEYS if k in obj), lineno)
            elif "pred" in obj and "gold" in obj:
                correct = int(obj["pred"] == obj["gold"])
            else:
                raise ValueError(f"line {lineno}: missing correct/label or pred+gold")
            rows.append((slice_, correct))
        if not rows:
            raise ValueError("need >=1 row")
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


def analyze(rows, confidence=95.0):
    if not confidence or not 0 < confidence < 100:
        raise ValueError("--confidence must be in (0, 100)")
    by = defaultdict(list)
    for s, c in rows:
        by[s].append(c)
    slices = []
    for name in sorted(by):
        vals = by[name]; k, n = sum(vals), len(vals)
        lo, hi = wilson(k, n, confidence)
        slices.append({"slice": name, "n": n, "correct": k, "accuracy": k / n,
                       "ci_low": lo, "ci_high": hi})
    overall_k, overall_n = sum(c for _, c in rows), len(rows)
    lo, hi = wilson(overall_k, overall_n, confidence)
    result = {"schema": SCHEMA, "n": overall_n, "confidence": confidence,
              "overall": {"n": overall_n, "correct": overall_k,
                          "accuracy": overall_k / overall_n, "ci_low": lo, "ci_high": hi},
              "slices": slices}
    if len(slices) >= 2:
        best = max(slices, key=lambda s: (s["accuracy"], -s["n"]))
        worst = min(slices, key=lambda s: (s["accuracy"], -s["n"]))
        p_pool = (best["correct"] + worst["correct"]) / (best["n"] + worst["n"])
        se = math.sqrt(p_pool * (1 - p_pool) * (1 / best["n"] + 1 / worst["n"]))
        z = (best["accuracy"] - worst["accuracy"]) / se if se > 0 else 0.0
        result["disparity"] = {"best": best["slice"], "worst": worst["slice"],
                               "gap": best["accuracy"] - worst["accuracy"],
                               "ratio": best["accuracy"] / worst["accuracy"] if worst["accuracy"] else float("inf"),
                               "z": z, "p_value": math.erfc(abs(z) / math.sqrt(2))}
    else:
        result["disparity"] = None
    return result


def generate(num, seed, mode):
    if num < 1:
        raise ValueError("--generate needs >=1")
    rng = random.Random(seed)
    rates = {"fair": {"A": 0.85, "B": 0.85, "C": 0.85},
             "biased": {"A": 0.90, "B": 0.70, "C": 0.50},
             "noisy": {"A": 0.80, "B": 0.75, "C": 0.70}}[mode]
    rows = []
    for name, rate in rates.items():
        for _ in range(num):
            rows.append((name, int(rng.random() < rate)))
    return rows


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Subgroup accuracy disparity + Wilson CIs")
    p.add_argument("input", nargs="?", help="JSONL path, '-' for stdin")
    p.add_argument("--json", action="store_true")
    p.add_argument("--confidence", type=float, default=95.0)
    p.add_argument("--max-gap", type=float, default=None, help="exit 2 if best-worst gap above this")
    p.add_argument("--generate", type=int, default=None, metavar="N")
    p.add_argument("--mode", choices=_MODES, default="fair")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--emit", action="store_true", help="with --generate, print generated JSONL")
    args = p.parse_args(argv)
    try:
        if args.generate:
            rows = generate(args.generate, args.seed, args.mode)
            if args.emit:
                for s, c in rows:
                    print(json.dumps({"slice": s, "correct": bool(c)}))
                return 0
        else:
            rows = load_jsonl(args.input or "-")
        result = analyze(rows, confidence=args.confidence)
    except (ValueError, OSError) as exc:
        print(f"slice_bias: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for s in result["slices"]:
            print(f"{s['slice']}: accuracy={s['accuracy']:.4f} CI=[{s['ci_low']:.4f},{s['ci_high']:.4f}] n={s['n']}")
        d = result["disparity"]
        print(f"overall={result['overall']['accuracy']:.4f} "
              + (f"gap={d['gap']:.4f} ratio={d['ratio']:.4f} z={d['z']:.3f} p={d['p_value']:.4g}" if d else "disparity=single-slice"))
    return 2 if args.max_gap is not None and result["disparity"] and result["disparity"]["gap"] > args.max_gap else 0


if __name__ == "__main__":
    raise SystemExit(main())
