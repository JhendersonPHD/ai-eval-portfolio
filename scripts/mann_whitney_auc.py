#!/usr/bin/env python3
"""Mann-Whitney U ROC-AUC and PR-AUC scorer over binary prediction JSONL.

Input: one record per prediction, ``{"score": 0.9, "label": 1}``
(score aliases confidence|prob|probability|p; label aliases
label|correct|ok|passed, bool or 0/1). Scores must be finite numbers
in [0, 1]; both classes must be present.

ROC-AUC is computed by explicit pairwise comparison of every
positive against every negative: concordant (pos > neg) counts 1,
tied counts 0.5, discordant counts 0, so
``roc_auc = (concordant + 0.5 * tied) / (n_pos * n_neg)``. The same
value is cross-checked via mid-rank Mann-Whitney U:
``U = rank_sum_pos - n_pos*(n_pos+1)/2`` and ``roc_auc = U/(n_pos*n_neg)``;
``rank_auc`` is emitted alongside ``roc_auc`` (they agree to float
precision). PR-AUC is reported two ways: ``average_precision`` (step
integral ``sum((R_k - R_{k-1}) * P_k)`` over the descending-score
sweep) and ``pr_auc_trapezoid`` (trapezoidal area after deduping equal
recall at highest precision, anchored at recall=0, precision=1).
``prevalence`` is the PR baseline. ``--bootstrap B`` adds a stratified
percentile CI for ROC-AUC (resample within each class). ``--min-roc-auc``
/ ``--min-pr-auc`` (against average_precision) exit 2 iff below.
Deterministic ``--generate good|random|bad`` (label-conditional
Gaussian, clipped to [0, 1]). Stdlib only, offline.
Schema ``continuous/mann-whitney-auc/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/mann-whitney-auc/v1"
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


def _pairwise(pos, neg):
    concordant = discordant = tied = 0
    for p in pos:
        for n in neg:
            if p > n:
                concordant += 1
            elif p == n:
                tied += 1
            else:
                discordant += 1
    return concordant, discordant, tied


def _rank_auc(rows, n_pos, n_neg):
    ordered = sorted(rows, key=lambda r: r[0])
    rank_sum_pos, i = 0.0, 0
    while i < len(ordered):
        j = i
        while j + 1 < len(ordered) and ordered[j + 1][0] == ordered[i][0]:
            j += 1
        mid_rank = (i + j) / 2.0 + 1.0  # 1-based average rank for the tie group
        rank_sum_pos += mid_rank * sum(1 for k in range(i, j + 1) if ordered[k][1] == 1)
        i = j + 1
    u = rank_sum_pos - n_pos * (n_pos + 1) / 2.0
    return u / (n_pos * n_neg), u


def _pr_metrics(rows, n_pos):
    # Descending-score sweep, grouping equal scores so a threshold moves
    # all tied rows together (standard AP convention).
    ordered = sorted(rows, key=lambda r: -r[0])
    tp = fp = 0
    prev_recall = 0.0
    ap = 0.0
    points = [(0.0, 1.0)]  # recall=0, precision=1 anchor
    i = 0
    while i < len(ordered):
        j = i
        while j + 1 < len(ordered) and ordered[j + 1][0] == ordered[i][0]:
            j += 1
        for k in range(i, j + 1):
            if ordered[k][1] == 1:
                tp += 1
            else:
                fp += 1
        precision = tp / (tp + fp)
        recall = tp / n_pos
        ap += (recall - prev_recall) * precision
        prev_recall = recall
        points.append((recall, precision))
        i = j + 1
    # Trapezoid over deduped recall (keep highest precision per recall).
    best = {}
    for recall, precision in points:
        if recall not in best or precision > best[recall]:
            best[recall] = precision
    curve = sorted(best.items())
    trap = sum((curve[k][0] - curve[k - 1][0]) * (curve[k][1] + curve[k - 1][1]) / 2.0
               for k in range(1, len(curve)))
    return ap, trap


def _bootstrap_ci(rows, n_pos, n_neg, resamples, seed, confidence):
    rng = random.Random(seed)
    pos = [r for r in rows if r[1] == 1]
    neg = [r for r in rows if r[1] == 0]
    aucs = []
    for _ in range(resamples):
        sample_pos = [rng.choice(pos)[0] for _ in range(n_pos)]
        sample_neg = [rng.choice(neg)[0] for _ in range(n_neg)]
        c, _d, t = _pairwise(sample_pos, sample_neg)
        aucs.append((c + 0.5 * t) / (n_pos * n_neg))
    aucs.sort()
    alpha = 1.0 - confidence
    lo = aucs[max(0, int(alpha / 2 * len(aucs)))]
    hi = aucs[min(len(aucs) - 1, int((1 - alpha / 2) * len(aucs)))]
    return [lo, hi]


def analyze(rows, bootstrap=0, seed=42, confidence=0.95):
    if bootstrap < 0:
        raise ValueError("bootstrap must be >= 0")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be in (0, 1)")
    if not rows:
        raise ValueError("no rows")
    pos = [s for s, y in rows if y == 1]
    neg = [s for s, y in rows if y == 0]
    if not pos or not neg:
        raise ValueError("both classes must be present")
    concordant, discordant, tied = _pairwise(pos, neg)
    roc_auc = (concordant + 0.5 * tied) / (len(pos) * len(neg))
    rank_auc, u_stat = _rank_auc(rows, len(pos), len(neg))
    ap, pr_trap = _pr_metrics(rows, len(pos))
    result = {
        "schema": SCHEMA, "n": len(rows), "n_pos": len(pos), "n_neg": len(neg),
        "prevalence": len(pos) / len(rows),
        "roc_auc": roc_auc, "rank_auc": rank_auc, "mann_whitney_u": u_stat,
        "concordant": concordant, "discordant": discordant, "tied": tied,
        "average_precision": ap, "pr_auc_trapezoid": pr_trap,
        "accuracy_at_0_5": sum(1 for s, y in rows if (s >= 0.5) == bool(y)) / len(rows),
        "mean_score": sum(s for s, _ in rows) / len(rows),
        "bootstrap_ci": None,
    }
    if bootstrap:
        result["bootstrap_ci"] = _bootstrap_ci(rows, len(pos), len(neg),
                                               bootstrap, seed, confidence)
    return result


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Mann-Whitney ROC-AUC / PR-AUC, score JSONL")
    p.add_argument("--input", default="-")
    p.add_argument("--generate", type=int, metavar="N")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", choices=_MODES, default="good")
    p.add_argument("--min-roc-auc", type=float, default=None)
    p.add_argument("--min-pr-auc", type=float, default=None)
    p.add_argument("--bootstrap", type=int, default=0)
    p.add_argument("--confidence", type=float, default=0.95)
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
        result = analyze(rows, bootstrap=args.bootstrap, seed=args.seed,
                         confidence=args.confidence)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        ci = result["bootstrap_ci"]
        print(f"roc_auc={result['roc_auc']:.4f} rank_auc={result['rank_auc']:.4f} "
              f"mann_whitney_u={result['mann_whitney_u']:.1f} "
              f"concordant={result['concordant']} discordant={result['discordant']} "
              f"tied={result['tied']} average_precision={result['average_precision']:.4f} "
              f"pr_auc_trapezoid={result['pr_auc_trapezoid']:.4f} "
              f"prevalence={result['prevalence']:.4f} n={result['n']} "
              f"n_pos={result['n_pos']} n_neg={result['n_neg']} "
              f"bootstrap_ci={ci}")
    if (args.min_roc_auc is not None and result["roc_auc"] < args.min_roc_auc) or \
       (args.min_pr_auc is not None and result["average_precision"] < args.min_pr_auc):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
