#!/usr/bin/env python3
"""Selective-prediction abstention curve: risk-coverage + abstention AUC.

Distinct from risk_coverage.py (AURC + single threshold): this reports the
abstention AUC -- Mann-Whitney P(conf(correct) > conf(incorrect)) + 0.5*ties,
i.e. how well confidence ranks correct above incorrect -- plus normalized
AURC (aurc / full-coverage risk; 1.0 = confidence-independent ordering),
coverage at fixed risk ceilings, risk at fixed coverages, and a threshold
sweep. Input JSONL {confidence, label} (aliases conf/prob, correct/y/gold;
bools accepted). --generate good|random|inverted builds deterministic
synthetic rows. Schema continuous/abstain-curve/v1. Stdlib only, offline.
"""
from __future__ import annotations

import argparse, json, math, random, sys

SCHEMA = "continuous/abstain-curve/v1"
_CONF_KEYS = ("confidence", "conf", "prob")
_LABEL_KEYS = ("label", "correct", "y", "gold")
_MODES = ("good", "random", "inverted")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj and obj[k] not in (None, ""):
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _number(value, lineno):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"line {lineno}: confidence must be a number in [0, 1], got {value!r}")
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"line {lineno}: confidence must be in [0, 1], got {value!r}")
    return float(value)


def _flag(value, lineno):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    raise ValueError(f"line {lineno}: label must be 0, 1, true, or false, got {value!r}")


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    rows = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            rows.append((_number(_pick(obj, _CONF_KEYS, lineno), lineno),
                         _flag(_pick(obj, _LABEL_KEYS, lineno), lineno)))
        if not rows:
            raise ValueError("no records")
        return rows
    finally:
        if path != "-":
            handle.close()


def generate(n, seed, mode):
    if n < 1:
        raise ValueError("n must be >= 1")
    if mode not in _MODES:
        raise ValueError(f"unknown mode {mode!r}")
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        # Latent correctness probability; confidence tracks it (good),
        # is independent (random), or anti-tracks it (inverted).
        p = rng.random()
        if mode == "good":
            conf = min(1.0, p + rng.uniform(-0.05, 0.05))
        elif mode == "inverted":
            conf = min(1.0, (1.0 - p) + rng.uniform(-0.05, 0.05))
        else:
            conf = rng.random()
        rows.append((conf, 1 if rng.random() < p else 0))
    return rows


def abstention_auc(records):
    pos = [c for c, l in records if l == 1]
    neg = [c for c, l in records if l == 0]
    if not pos or not neg:
        return None
    score = 0.0
    for p in pos:
        for q in neg:
            score += 1.0 if p > q else 0.5 if p == q else 0.0
    return score / (len(pos) * len(neg))


def analyze(records, thresholds=None):
    if not records:
        raise ValueError("no records")
    ranked = sorted(enumerate(records), key=lambda t: (-t[1][0], t[0]))
    n = len(records)
    curve, errors = [], 0
    for k, (_, (_, label)) in enumerate(ranked, 1):
        errors += 1 - label
        curve.append({"coverage": k / n, "risk": errors / k, "n_answered": k, "errors": errors})
    full_risk = curve[-1]["risk"]
    aurc = sum(p["risk"] for p in curve) / n
    result = {
        "schema": SCHEMA, "n": n, "aurc": aurc,
        "normalized_aurc": (aurc / full_risk) if full_risk > 0 else 0.0,
        "full_coverage_risk": full_risk,
        "abstention_auc": abstention_auc(records),
        "accuracy": sum(l for _, l in records) / n,
        "risk_at_coverage": {f"{int(t * 100)}": next((p["risk"] for p in curve if p["coverage"] >= t), None)
                             for t in (0.5, 0.8, 0.9, 1.0)},
        "coverage_at_risk": {str(t): max((p["coverage"] for p in curve if p["risk"] <= t), default=0.0)
                             for t in (0.0, 0.05, 0.1, 0.2)},
        "risk_coverage_curve": curve,
    }
    if thresholds:
        sweep = []
        for t in thresholds:
            answered = [l for c, l in records if c >= t]
            sweep.append({"threshold": t, "coverage": len(answered) / n,
                          "abstention_rate": 1 - len(answered) / n,
                          "risk": (sum(1 - l for l in answered) / len(answered)) if answered else 0.0,
                          "n_answered": len(answered)})
        result["threshold_sweep"] = sweep
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description="Selective prediction: risk-coverage curve and abstention AUC")
    p.add_argument("--input", default=None, help="JSONL {confidence, label} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic rows")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="good", choices=list(_MODES))
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--thresholds", default="0.5,0.8,0.9", help="comma-separated confidence thresholds for sweep")
    p.add_argument("--max-aurc", type=float, default=None, help="exit 2 iff AURC above this")
    p.add_argument("--min-abstention-auc", type=float, default=None, help="exit 2 iff abstention AUC below this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        thresholds = [float(x) for x in args.thresholds.split(",") if x.strip()] if args.thresholds else []
        if any(not 0.0 <= t <= 1.0 for t in thresholds):
            raise ValueError("thresholds must be in [0, 1]")
        if args.generate is not None:
            records = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for conf, label in records:
                    print(json.dumps({"confidence": conf, "label": label}))
                return 0
        elif args.input:
            records = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(records, thresholds or None)
    except (OSError, ValueError) as exc:
        print(f"abstain-curve: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        auc = result["abstention_auc"]
        print(f"n={result['n']} abstention_auc={auc if auc is None else round(auc, 4)} "
              f"aurc={result['aurc']:.4f} normalized_aurc={result['normalized_aurc']:.4f} "
              f"full_coverage_risk={result['full_coverage_risk']:.4f} accuracy={result['accuracy']:.4f}")
    if args.max_aurc is not None and result["aurc"] > args.max_aurc:
        return 2
    if args.min_abstention_auc is not None and (result["abstention_auc"] is None or result["abstention_auc"] < args.min_abstention_auc):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
