#!/usr/bin/env python3
"""Threshold-sweep optimal-F1 selector over binary score JSONL.

Input: one record per scored item, ``{"score": 0.8, "label": 1}``
(score aliases: prob/probability/p/prediction; label aliases:
correct/ok/passed; label may be bool or 0/1). Predict positive iff
``score >= threshold``. Sweep every distinct observed score in
descending order (plus ``threshold=inf``, predict none) and report
TP/FP/FN/TN, precision, recall, F1 and accuracy per threshold.
``best`` is the max-F1 threshold (ties: higher precision, then
higher threshold); ``best_constrained`` additionally requires
``precision >= --min-precision`` and ``recall >= --min-recall``
when given (null if none qualifies). ``at_0_5`` reports the metrics
at the conventional 0.5 threshold (nearest swept threshold at or
below 0.5 if 0.5 itself is not observed). ``--min-f1`` exits 2 iff
the (constrained) best F1 is below it. ``--generate N --seed S
--mode good|random|bad`` builds deterministic synthetic rows
(label first, then score from a label-conditional Gaussian clipped
to [0, 1]). Schema ``continuous/f1-sweep/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/f1-sweep/v1"
_SCORE_KEYS = ("score", "prob", "probability", "p", "prediction")
_LABEL_KEYS = ("label", "correct", "ok", "passed")
_MODES = ("good", "random", "bad")


def _label(value: object, lineno: int) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)) and value in (0, 1):
        return int(value)
    raise ValueError(f"line {lineno}: label must be bool/0/1, got {value!r}")


def load_jsonl(path: str) -> list[tuple[float, int]]:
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
            key = next((k for k in _SCORE_KEYS if k in rec), None)
            if key is None:
                raise ValueError(f"line {lineno}: missing score/prob/probability/p/prediction")
            score = rec[key]
            if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
                raise ValueError(f"line {lineno}: score must be a finite number, got {score!r}")
            lkey = next((k for k in _LABEL_KEYS if k in rec), None)
            if lkey is None:
                raise ValueError(f"line {lineno}: missing label/correct/ok/passed")
            rows.append((float(score), _label(rec[lkey], lineno)))
        if not rows:
            raise ValueError("no records")
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


def generate(n: int, seed: int, mode: str) -> list[tuple[float, int]]:
    if n < 1:
        raise ValueError("n must be >= 1")
    if mode not in _MODES:
        raise ValueError(f"mode must be one of {_MODES}, got {mode!r}")
    rng = random.Random(seed)
    means = {"good": (0.75, 0.25), "random": (0.5, 0.5), "bad": (0.25, 0.75)}
    pos_mean, neg_mean = means[mode]
    rows = []
    for _ in range(n):
        label = int(rng.random() < 0.5)
        score = rng.gauss(pos_mean if label else neg_mean, 0.15)
        rows.append((min(1.0, max(0.0, score)), label))
    return rows


def _metrics(tp: int, fp: int, fn: int, tn: int) -> dict:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision,
            "recall": recall, "f1": f1, "accuracy": (tp + tn) / (tp + fp + fn + tn)}


def analyze(rows: list[tuple[float, int]], min_precision: float | None = None,
            min_recall: float | None = None) -> dict:
    if not rows:
        raise ValueError("no records")
    n_pos = sum(y for _, y in rows)
    n_neg = len(rows) - n_pos
    if n_pos == 0 or n_neg == 0:
        raise ValueError(f"need both classes present, got {n_pos} positives / {n_neg} negatives")
    sweep = [{"threshold": None, **_metrics(0, 0, n_pos, n_neg)}]
    for thr in sorted({s for s, _ in rows}, reverse=True):
        tp = sum(1 for s, y in rows if s >= thr and y == 1)
        fp = sum(1 for s, y in rows if s >= thr and y == 0)
        sweep.append({"threshold": thr, **_metrics(tp, fp, n_pos - tp, n_neg - fp)})
    def _pick(candidates):
        return max(candidates, key=lambda m: (m["f1"], m["precision"], m["threshold"] if m["threshold"] is not None else -math.inf)) if candidates else None
    best = _pick([m for m in sweep if m["threshold"] is not None])
    constrained = [m for m in sweep if m["threshold"] is not None
                   and (min_precision is None or m["precision"] >= min_precision)
                   and (min_recall is None or m["recall"] >= min_recall)]
    best_constrained = _pick(constrained)
    at_05 = next((m for m in sweep if m["threshold"] is not None and m["threshold"] <= 0.5), None)
    return {"schema": SCHEMA, "n": len(rows), "n_pos": n_pos, "n_neg": n_neg,
            "best": best, "best_constrained": best_constrained,
            "at_0_5": at_05, "sweep": sweep}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Threshold-sweep optimal-F1 selector over score JSONL")
    p.add_argument("--input", default=None, help="JSONL {score, label} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic predictions")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="good", choices=_MODES)
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--min-precision", type=float, default=None, help="constrain best threshold to precision >= this")
    p.add_argument("--min-recall", type=float, default=None, help="constrain best threshold to recall >= this")
    p.add_argument("--min-f1", type=float, default=None, help="exit 2 iff (constrained) best F1 below this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            rows = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for score, label in rows:
                    print(json.dumps({"score": score, "label": label}))
                return 0
        elif args.input:
            rows = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(rows, args.min_precision, args.min_recall)
    except (OSError, ValueError) as exc:
        print(f"f1-sweep: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        b = result["best"]
        print(f"n={result['n']} best_thr={b['threshold']} f1={b['f1']:.4f} "
              f"precision={b['precision']:.4f} recall={b['recall']:.4f} accuracy={b['accuracy']:.4f}")
        if result["at_0_5"] is not None:
            a = result["at_0_5"]
            print(f"at_0_5_thr={a['threshold']} f1={a['f1']:.4f} precision={a['precision']:.4f} recall={a['recall']:.4f}")
        if result["best_constrained"] is not None and result["best_constrained"] is not result["best"]:
            c = result["best_constrained"]
            print(f"constrained_thr={c['threshold']} f1={c['f1']:.4f} precision={c['precision']:.4f} recall={c['recall']:.4f}")
    if args.min_f1 is not None:
        chosen = result["best_constrained"] if (args.min_precision is not None or args.min_recall is not None) else result["best"]
        if chosen is None or chosen["f1"] < args.min_f1:
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
