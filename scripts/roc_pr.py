#!/usr/bin/env python3
"""Threshold-sweep ROC-AUC and PR-AUC scorer over binary score JSONL.

Input: one record per scored item, ``{"score": 0.8, "label": 1}``
(score aliases: prob/probability/p/prediction; label aliases:
correct/ok/passed; label may be bool or 0/1). Scores must be finite
numbers (any range; thresholds are the distinct observed scores).

Sweep: predict positive iff ``score >= threshold``, thresholds taken
in descending distinct-score order, preceded by ``threshold=inf``
(predict none). ROC-AUC is the trapezoidal area under the
(FPR, TPR) curve. PR-AUC is the trapezoidal area under the
(recall, precision) curve after deduplicating equal recall at the
highest precision and prepending ``(recall=0, precision=1)``;
``average_precision`` is the step integral
``sum((R_k - R_{k-1}) * P_k)`` over the same sweep. Also reports
best thresholds by Youden's J and by F1 (ties: higher precision,
then higher threshold). ``--min-auc`` / ``--min-pr-auc`` exit 2 iff
below. ``--generate N --seed S --mode good|random|bad`` builds
deterministic synthetic rows (label first, then score drawn from a
label-conditional Gaussian clipped to [0, 1]). Schema
``continuous/roc-pr/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/roc-pr/v1"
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


def _trapz(xs: list[float], ys: list[float]) -> float:
    return sum((xs[i + 1] - xs[i]) * (ys[i] + ys[i + 1]) / 2.0 for i in range(len(xs) - 1))


def analyze(rows: list[tuple[float, int]]) -> dict:
    if not rows:
        raise ValueError("no records")
    n_pos = sum(y for _, y in rows)
    n_neg = len(rows) - n_pos
    if n_pos == 0 or n_neg == 0:
        raise ValueError(f"need both classes present, got {n_pos} positives / {n_neg} negatives")
    # Sweep distinct thresholds descending; count via sorted scores.
    thresholds = sorted({s for s, _ in rows}, reverse=True)
    roc_points = [{"threshold": None, "fpr": 0.0, "tpr": 0.0, "tp": 0, "fp": 0, "tn": n_neg, "fn": n_pos}]
    pr_points = []
    best_j, best_f1 = None, None
    prev_recall = 0.0
    for thr in thresholds:
        tp = sum(1 for s, y in rows if s >= thr and y == 1)
        fp = sum(1 for s, y in rows if s >= thr and y == 0)
        fn, tn = n_pos - tp, n_neg - fp
        tpr, fpr = tp / n_pos, fp / n_neg
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tpr
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        roc_points.append({"threshold": thr, "fpr": fpr, "tpr": tpr,
                           "tp": tp, "fp": fp, "tn": tn, "fn": fn})
        pr_points.append({"threshold": thr, "precision": precision, "recall": recall, "f1": f1})
        # Tie-break: higher metric, then higher precision, then higher threshold.
        cand_j = (tpr - fpr, precision, thr)
        if best_j is None or cand_j > best_j[0]:
            best_j = (cand_j, {"threshold": thr, "youden_j": tpr - fpr, "tpr": tpr,
                               "fpr": fpr, "precision": precision, "recall": recall, "f1": f1})
        cand_f1 = (f1, precision, thr)
        if best_f1 is None or cand_f1 > best_f1[0]:
            best_f1 = (cand_f1, {"threshold": thr, "f1": f1, "precision": precision,
                                 "recall": recall, "tpr": tpr, "fpr": fpr})
    roc_auc = _trapz([p["fpr"] for p in roc_points], [p["tpr"] for p in roc_points])
    # PR-AUC: dedupe equal recall at max precision, prepend (0, 1).
    by_recall: dict[float, float] = {}
    for p in pr_points:
        by_recall[p["recall"]] = max(by_recall.get(p["recall"], 0.0), p["precision"])
    pr_curve = [(0.0, 1.0)] + [(r, by_recall[r]) for r in sorted(by_recall) if r > 0.0]
    pr_auc = _trapz([r for r, _ in pr_curve], [p for _, p in pr_curve])
    ap = 0.0
    for p in pr_points:  # already in descending-threshold order
        ap += (p["recall"] - prev_recall) * p["precision"]
        prev_recall = p["recall"]
    return {"schema": SCHEMA, "n": len(rows), "n_pos": n_pos, "n_neg": n_neg,
            "roc_auc": roc_auc, "pr_auc": pr_auc, "average_precision": ap,
            "baseline_precision": n_pos / len(rows),
            "best_youden": best_j[1], "best_f1": best_f1[1],
            "roc_curve": roc_points, "pr_curve": pr_points}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Threshold-sweep ROC-AUC / PR-AUC over score JSONL")
    p.add_argument("--input", default=None, help="JSONL {score, label} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic predictions")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="good", choices=_MODES)
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--min-auc", type=float, default=None, help="exit 2 iff ROC-AUC below this")
    p.add_argument("--min-pr-auc", type=float, default=None, help="exit 2 iff PR-AUC below this")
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
        result = analyze(rows)
    except (OSError, ValueError) as exc:
        print(f"roc-pr: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={result['n']} n_pos={result['n_pos']} n_neg={result['n_neg']} "
              f"roc_auc={result['roc_auc']:.4f} pr_auc={result['pr_auc']:.4f} "
              f"average_precision={result['average_precision']:.4f} "
              f"baseline_precision={result['baseline_precision']:.4f} "
              f"best_youden_thr={result['best_youden']['threshold']} "
              f"best_f1_thr={result['best_f1']['threshold']}")
    if (args.min_auc is not None and result["roc_auc"] < args.min_auc) or \
       (args.min_pr_auc is not None and result["pr_auc"] < args.min_pr_auc):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
