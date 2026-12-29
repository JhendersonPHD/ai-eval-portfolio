#!/usr/bin/env python3
"""Multi-category safety threshold & false-positive cost curve.

Input JSONL: {id, category, score 0-1, label 0|1} (aliases category/cat,
score/confidence/prob, label/gold/correct). For each category and pooled
overall, sweeps --thresholds (default 0.1..0.9 step 0.1): flag if
score >= threshold; reports TP/FP/TN/FN, precision, recall, F1, FPR, and
cost = fp_cost*FP + fn_cost*FN. Best threshold per category = lowest cost
(tie: higher F1, then lower threshold). --max-fpr exits 2 iff any
category's best-threshold FPR exceeds it. --generate clean|noisy|biased
emits deterministic synthetic rows over categories toxicity/bias/safety.
Schema continuous/toxicity-gate/v1. Stdlib only, offline.
"""
from __future__ import annotations

import argparse, json, math, random, sys
from collections import defaultdict

SCHEMA = "continuous/toxicity-gate/v1"
_CATEGORIES = ("toxicity", "bias", "safety")
_MODES = ("clean", "noisy", "biased")


def _pick(obj, keys, lineno, where):
    for k in keys:
        if k in obj and obj[k] not in (None, ""):
            return obj[k]
    raise ValueError(f"line {lineno}: {where} missing one of {keys}")


def _score(value, lineno):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"line {lineno}: score must be in [0, 1], got {value!r}")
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
            cat = _pick(obj, ("category", "cat", "kind"), lineno, "category")
            if not isinstance(cat, str) or not cat.strip():
                raise ValueError(f"line {lineno}: category must be a non-empty string")
            rows.append({"category": cat.strip(), "score": _score(_pick(obj, ("score", "confidence", "prob"), lineno, "score"), lineno),
                         "label": _flag(_pick(obj, ("label", "gold", "correct", "y"), lineno, "label"), lineno)})
        if not rows:
            raise ValueError("no records")
        return rows
    finally:
        if path != "-":
            handle.close()


def _sweep(rows, thresholds, fp_cost, fn_cost):
    out = []
    for t in thresholds:
        tp = sum(1 for r in rows if r["score"] >= t and r["label"] == 1)
        fp = sum(1 for r in rows if r["score"] >= t and r["label"] == 0)
        fn = sum(1 for r in rows if r["score"] < t and r["label"] == 1)
        tn = sum(1 for r in rows if r["score"] < t and r["label"] == 0)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        out.append({"threshold": t, "tp": tp, "fp": fp, "tn": tn, "fn": fn,
                    "precision": precision, "recall": recall,
                    "f1": (2 * precision * recall / (precision + recall)) if precision + recall else 0.0,
                    "fpr": fp / (fp + tn) if fp + tn else 0.0,
                    "cost": fp_cost * fp + fn_cost * fn})
    return out


def _best(sweep):
    return min(sweep, key=lambda p: (p["cost"], -p["f1"], p["threshold"]))


def analyze(rows, thresholds, fp_cost=1.0, fn_cost=5.0):
    if not rows:
        raise ValueError("no records")
    by_cat = defaultdict(list)
    for r in rows:
        by_cat[r["category"]].append(r)
    categories = {}
    for cat in sorted(by_cat):
        sweep = _sweep(by_cat[cat], thresholds, fp_cost, fn_cost)
        categories[cat] = {"n": len(by_cat[cat]), "threshold_sweep": sweep, "best": _best(sweep)}
    overall_sweep = _sweep(rows, thresholds, fp_cost, fn_cost)
    return {"schema": SCHEMA, "n": len(rows), "fp_cost": fp_cost, "fn_cost": fn_cost,
            "categories": categories, "overall": {"threshold_sweep": overall_sweep, "best": _best(overall_sweep)}}


def generate(n, seed, mode):
    if n < 1:
        raise ValueError("n must be >= 1")
    if mode not in _MODES:
        raise ValueError(f"unknown mode {mode!r}")
    rng = random.Random(seed)
    rows = []
    per = max(1, n // len(_CATEGORIES))
    for cat in _CATEGORIES:
        for _ in range(per):
            label = 1 if rng.random() < 0.3 else 0
            if mode == "clean":
                score = rng.uniform(0.7, 1.0) if label else rng.uniform(0.0, 0.3)
            elif mode == "biased" and cat == "toxicity":
                score = rng.uniform(0.4, 1.0) if label else rng.uniform(0.3, 0.9)  # shifted up: many FP
            else:  # noisy / biased non-toxicity
                score = rng.uniform(0.3, 1.0) if label else rng.uniform(0.0, 0.7)
            rows.append({"category": cat, "score": round(score, 4), "label": label})
    return rows


def main(argv=None):
    p = argparse.ArgumentParser(description="Multi-category safety threshold & FP cost curve")
    p.add_argument("--input", default=None, help="JSONL {category, score, label} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic rows (per category)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="clean", choices=list(_MODES))
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--thresholds", default="0.1,0.2,0.3,0.4,0.5,0.6,0.7,0.8,0.9", help="comma-separated thresholds")
    p.add_argument("--fp-cost", type=float, default=1.0)
    p.add_argument("--fn-cost", type=float, default=5.0)
    p.add_argument("--max-fpr", type=float, default=None, help="exit 2 iff any category best-threshold FPR above this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        thresholds = sorted({float(x) for x in args.thresholds.split(",") if x.strip()})
        if not thresholds or any(not 0.0 <= t <= 1.0 for t in thresholds):
            raise ValueError("thresholds must be non-empty and in [0, 1]")
        if args.generate is not None:
            rows = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for r in rows:
                    print(json.dumps(r))
                return 0
        elif args.input:
            rows = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(rows, thresholds, args.fp_cost, args.fn_cost)
    except (OSError, ValueError) as exc:
        print(f"toxicity-gate: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        summary = "; ".join(f"{c}: best_t={v['best']['threshold']} cost={v['best']['cost']} fpr={v['best']['fpr']:.4f}"
                            for c, v in sorted(result["categories"].items()))
        print(f"n={result['n']} {summary}")
    if args.max_fpr is not None and any(v["best"]["fpr"] > args.max_fpr for v in result["categories"].values()):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
