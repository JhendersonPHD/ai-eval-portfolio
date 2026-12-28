#!/usr/bin/env python3
"""ROC-AUC and PR-AUC threshold-sweep evaluator over binary JSONL scores.

Input: one record per item, ``{"label": 0|1, "score": <number>}``
(aliases ``y``/``target`` for label, ``prob``/``probability`` for score).
``--input -`` reads stdin. Both classes must be present.

ROC-AUC: Mann-Whitney U on ranks (ties count 0.5) — equals the
trapezoidal area under the ROC curve. PR-AUC: threshold sweep over
distinct scores (predict positive iff ``score >= threshold``), precision-
recall points integrated trapezoidally from a (recall=0, precision=1)
anchor. The full sweep is emitted in the payload.
``--min-roc-auc`` sets a floor: exit 2 iff below it.
Stdlib only, offline, clockless. Schema ``continuous/auc-roc-pr/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "continuous/auc-roc-pr/v1"


def _pick(obj: dict, keys: tuple[str, ...], lineno: int) -> object:
    for key in keys:
        if key in obj:
            return obj[key]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def load_jsonl(path: str) -> list[tuple[int, float]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    records: list[tuple[int, float]] = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected JSON object")
            label = _pick(obj, ("label", "y", "target"), lineno)
            score = _pick(obj, ("score", "prob", "probability"), lineno)
            if isinstance(label, bool) or label not in (0, 1):
                raise ValueError(f"line {lineno}: label must be 0 or 1")
            if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
                raise ValueError(f"line {lineno}: score must be a finite number")
            records.append((int(label), float(score)))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not records:
        raise ValueError("no records found")
    return records


def _roc_auc(records: list[tuple[int, float]]) -> float:
    pos = [s for y, s in records if y == 1]
    neg = [s for y, s in records if y == 0]
    wins = sum(1.0 if p > n else 0.5 if p == n else 0.0 for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def _sweep(records: list[tuple[int, float]]) -> list[dict]:
    n_pos = sum(y for y, _ in records)
    n_neg = len(records) - n_pos
    rows: list[dict] = []
    for threshold in sorted({s for _, s in records}, reverse=True):
        tp = sum(1 for y, s in records if y == 1 and s >= threshold)
        fp = sum(1 for y, s in records if y == 0 and s >= threshold)
        rows.append({"threshold": threshold, "tp": tp, "fp": fp,
                     "fn": n_pos - tp, "tn": n_neg - fp,
                     "precision": tp / (tp + fp) if tp + fp else 0.0,
                     "recall": tp / n_pos if n_pos else 0.0,
                     "fpr": fp / n_neg if n_neg else 0.0})
    return rows


def analyze(records: list[tuple[int, float]]) -> dict:
    if not records:
        raise ValueError("no records found")
    if len({y for y, _ in records}) < 2:
        raise ValueError("both classes (0 and 1) must be present")
    sweep = _sweep(records)
    pr_points = [(0.0, 1.0)] + [(r["recall"], r["precision"]) for r in sweep]
    pr_auc = sum((pr_points[i + 1][0] - pr_points[i][0])
                 * (pr_points[i + 1][1] + pr_points[i][1]) / 2
                 for i in range(len(pr_points) - 1))
    return {"schema": SCHEMA, "n": len(records),
            "n_positive": sum(y for y, _ in records),
            "n_negative": sum(1 - y for y, _ in records),
            "roc_auc": _roc_auc(records), "pr_auc": pr_auc, "sweep": sweep}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="ROC-AUC + PR-AUC threshold sweep over binary JSONL scores")
    p.add_argument("--input", required=True, help="JSONL {label, score} (or - for stdin)")
    p.add_argument("--min-roc-auc", type=float, default=None, help="exit 2 iff ROC-AUC < floor")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input))
    except (ValueError, OSError) as exc:
        print(f"auc_roc_pr: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={result['n']} roc_auc={result['roc_auc']:.4f} pr_auc={result['pr_auc']:.4f}")
    if args.min_roc_auc is not None and result["roc_auc"] < args.min_roc_auc:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
