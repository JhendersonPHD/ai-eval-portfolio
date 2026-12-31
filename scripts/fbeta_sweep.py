#!/usr/bin/env python3
"""Precision/recall/F-beta threshold-sweep optimizer over binary score JSONL.

Input: one record per prediction, ``{"score": 0.9, "label": 1}``
(score aliases confidence|prob|probability|p; label aliases
label|correct|ok|passed, bool or 0/1). Scores must be finite numbers
in [0, 1]. Predict positive iff ``score >= threshold``; sweep every
distinct observed score in descending order plus ``threshold=inf``
(predict none). Per threshold: TP/FP/FN/TN, precision, recall, F1,
F-beta for ``--beta`` (default 1.0, i.e. F1), and cost
``fp * --fp-cost + fn * --fn-cost`` (defaults 1.0 each).

Reports ``best_fbeta`` (max F-beta; ties: higher precision, then
higher threshold), ``best_cost`` (min cost; ties: higher F-beta, then
higher threshold), ``best_constrained`` (max F-beta among thresholds
with precision >= --min-precision and recall >= --min-recall, null if
none), ``at_0_5`` (nearest swept threshold at or below 0.5), and
``regret_vs_0_5`` = best F-beta minus at_0_5 F-beta. ``--min-fbeta``
exits 2 iff the (constrained, if constraints given) best F-beta is
below it. Deterministic ``--generate good|random|bad``
(label-conditional Gaussian clipped to [0, 1]). Distinct from
f1_sweep.py (fixed F1 only, no F-beta/cost objectives).
Stdlib only, offline. Schema ``continuous/fbeta-sweep/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/fbeta-sweep/v1"
_SCORE_KEYS = ("score", "confidence", "prob", "probability", "p")
_LABEL_KEYS = ("label", "correct", "ok", "passed")
_MODES = ("good", "random", "bad")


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
        label = 1 if rng.random() < 0.5 else 0
        if mode == "good":
            mu = 0.8 if label else 0.2
        elif mode == "bad":
            mu = 0.2 if label else 0.8
        else:
            mu = 0.5
        rows.append((min(1.0, max(0.0, rng.gauss(mu, 0.12))), label))
    return rows


def _fbeta(precision, recall, beta):
    if precision == 0.0 and recall == 0.0:
        return 0.0
    b2 = beta * beta
    return (1 + b2) * precision * recall / (b2 * precision + recall)


def _entry(threshold, tp, fp, fn, tn, beta, fp_cost, fn_cost):
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "threshold": threshold, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": precision, "recall": recall,
        "f1": _fbeta(precision, recall, 1.0),
        "fbeta": _fbeta(precision, recall, beta),
        "cost": fp * fp_cost + fn * fn_cost,
        "accuracy": (tp + tn) / (tp + fp + fn + tn) if tp + fp + fn + tn else 0.0,
    }


def analyze(rows, beta=1.0, fp_cost=1.0, fn_cost=1.0, min_precision=None, min_recall=None):
    if beta <= 0:
        raise ValueError("beta must be > 0")
    if fp_cost < 0 or fn_cost < 0:
        raise ValueError("costs must be >= 0")
    if not rows:
        raise ValueError("no rows")
    n_pos = sum(y for _, y in rows)
    n_neg = len(rows) - n_pos
    if not n_pos or not n_neg:
        raise ValueError("both classes must be present")
    thresholds = [math.inf] + sorted({s for s, _ in rows}, reverse=True)
    curve = []
    for thr in thresholds:
        tp = sum(1 for s, y in rows if s >= thr and y == 1)
        fp = sum(1 for s, y in rows if s >= thr and y == 0)
        fn = n_pos - tp
        tn = n_neg - fp
        curve.append(_entry(thr, tp, fp, fn, tn, beta, fp_cost, fn_cost))
    best_fbeta = max(curve, key=lambda e: (e["fbeta"], e["precision"], e["threshold"] if math.isfinite(e["threshold"]) else -1.0))
    best_cost = min(curve, key=lambda e: (e["cost"], -e["fbeta"], -e["threshold"] if math.isfinite(e["threshold"]) else 1.0))
    constrained = [e for e in curve
                   if (min_precision is None or e["precision"] >= min_precision)
                   and (min_recall is None or e["recall"] >= min_recall)]
    best_constrained = max(constrained, key=lambda e: (e["fbeta"], e["precision"], e["threshold"] if math.isfinite(e["threshold"]) else -1.0)) if constrained else None
    at_0_5 = next((e for e in curve if math.isfinite(e["threshold"]) and e["threshold"] <= 0.5), None)
    if at_0_5 is None:  # all scores > 0.5: nearest swept threshold is the lowest finite one
        at_0_5 = min((e for e in curve if math.isfinite(e["threshold"])), key=lambda e: e["threshold"])
    return {
        "schema": SCHEMA, "n": len(rows), "n_pos": n_pos, "n_neg": n_neg,
        "beta": beta, "fp_cost": fp_cost, "fn_cost": fn_cost,
        "curve": curve, "best_fbeta": best_fbeta, "best_cost": best_cost,
        "best_constrained": best_constrained, "at_0_5": at_0_5,
        "regret_vs_0_5": best_fbeta["fbeta"] - at_0_5["fbeta"],
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="F-beta / cost threshold sweep, score JSONL")
    p.add_argument("--input", default="-")
    p.add_argument("--generate", type=int, metavar="N")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", choices=_MODES, default="good")
    p.add_argument("--beta", type=float, default=1.0)
    p.add_argument("--fp-cost", type=float, default=1.0)
    p.add_argument("--fn-cost", type=float, default=1.0)
    p.add_argument("--min-precision", type=float, default=None)
    p.add_argument("--min-recall", type=float, default=None)
    p.add_argument("--min-fbeta", type=float, default=None)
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
        result = analyze(rows, beta=args.beta, fp_cost=args.fp_cost, fn_cost=args.fn_cost,
                         min_precision=args.min_precision, min_recall=args.min_recall)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True, default=str))
    else:
        b, c, a = result["best_fbeta"], result["best_cost"], result["at_0_5"]
        print(f"best_fbeta thr={b['threshold']} fbeta={b['fbeta']:.4f} precision={b['precision']:.4f} "
              f"recall={b['recall']:.4f} | best_cost thr={c['threshold']} cost={c['cost']:.2f} "
              f"| at_0_5 thr={a['threshold']} fbeta={a['fbeta']:.4f} "
              f"| regret_vs_0_5={result['regret_vs_0_5']:.4f} n={result['n']}")
    if args.min_fbeta is not None:
        chosen = result["best_constrained"] if (args.min_precision is not None or args.min_recall is not None) else result["best_fbeta"]
        if chosen is None or chosen["fbeta"] < args.min_fbeta:
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
