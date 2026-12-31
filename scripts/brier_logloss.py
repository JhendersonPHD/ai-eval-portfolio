#!/usr/bin/env python3
"""Multi-class Brier score + log-loss evaluator over probability JSONL.

Input: one record per item, ``{"probabilities": [...], "label": int}``
(aliases ``probs`` / ``y``). ``--input -`` reads stdin.
Probabilities must be non-empty, finite, in [0, 1], sum to 1 within 1e-6.

Per record: Brier = ``sum_k (p_k - onehot(label)_k)^2``; log-loss =
``-ln(p_label)`` with ``p_label`` clipped to ``--eps`` (default 1e-15).
Aggregates are means; per-class Brier is the mean over all records of
``(p_k - 1[label == k])^2`` for each class k. Also reports top-1
accuracy. ``--max-brier`` / ``--max-log-loss`` set ceilings: exit 2 iff
either mean exceeds its ceiling. Stdlib only, offline, clockless.
Schema ``continuous/brier-logloss/v1``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "continuous/brier-logloss/v1"


def _pick(obj: dict, keys: tuple[str, ...], lineno: int) -> object:
    for key in keys:
        if key in obj:
            return obj[key]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _parse_record(obj: object, lineno: int) -> tuple[list[float], int]:
    if not isinstance(obj, dict):
        raise ValueError(f"line {lineno}: expected object")
    probs = _pick(obj, ("probabilities", "probs"), lineno)
    label = _pick(obj, ("label", "y"), lineno)
    if not isinstance(probs, list) or not probs or any(
            isinstance(x, bool) or not isinstance(x, (int, float))
            or not math.isfinite(x) or not 0.0 <= x <= 1.0 for x in probs):
        raise ValueError(f"line {lineno}: probabilities must be non-empty numbers in [0, 1]")
    if abs(sum(probs) - 1.0) > 1e-6:
        raise ValueError(f"line {lineno}: probabilities must sum to 1, got {sum(probs)}")
    if isinstance(label, bool) or not isinstance(label, int) or not 0 <= label < len(probs):
        raise ValueError(f"line {lineno}: label must be int in [0, {len(probs)})")
    return [float(x) for x in probs], label


def load_jsonl(path: str) -> list[tuple[list[float], int]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        records = []
        for lineno, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            records.append(_parse_record(obj, lineno))
        if not records:
            raise ValueError("no records")
        return records
    finally:
        if path != "-":
            handle.close()


def score_record(probs: list[float], label: int, eps: float = 1e-15) -> dict:
    brier = sum((p - (1.0 if i == label else 0.0)) ** 2 for i, p in enumerate(probs))
    log_loss = -math.log(min(max(probs[label], eps), 1.0))
    predicted = max(range(len(probs)), key=lambda i: probs[i])
    return {"brier": brier, "log_loss": log_loss, "predicted": predicted,
            "correct": int(predicted == label)}


def analyze(records: list[tuple[list[float], int]], eps: float = 1e-15) -> dict:
    if not records:
        raise ValueError("no records")
    if not 0.0 < eps < 1.0:
        raise ValueError("eps must be in (0, 1)")
    n_classes = len(records[0][0])
    if any(len(probs) != n_classes for probs, _ in records):
        raise ValueError("all records must have the same number of classes")
    rows = []
    for idx, (probs, label) in enumerate(records):
        row = score_record(probs, label, eps)
        row["id"] = idx
        rows.append(row)
    n = len(rows)
    per_class = [sum((probs[k] - (1.0 if label == k else 0.0)) ** 2
                     for probs, label in records) / n for k in range(n_classes)]
    return {"schema": SCHEMA, "n": n, "n_classes": n_classes, "eps": eps,
            "mean_brier": sum(r["brier"] for r in rows) / n,
            "mean_log_loss": sum(r["log_loss"] for r in rows) / n,
            "accuracy": sum(r["correct"] for r in rows) / n,
            "per_class_brier": per_class, "records": rows}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Multi-class Brier score + log-loss over probability JSONL")
    p.add_argument("--input", required=True, help="JSONL: {probabilities, label} (or - for stdin)")
    p.add_argument("--eps", type=float, default=1e-15, help="log-loss clip floor (default 1e-15)")
    p.add_argument("--max-brier", type=float, default=None, help="exit 2 iff mean Brier above this")
    p.add_argument("--max-log-loss", type=float, default=None, help="exit 2 iff mean log-loss above this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input), args.eps)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n: {result['n']}  n_classes: {result['n_classes']}")
        print(f"mean_brier: {result['mean_brier']:.6f}")
        print(f"mean_log_loss: {result['mean_log_loss']:.6f}")
        print(f"accuracy: {result['accuracy']:.4f}")
        print("per_class_brier: " + " ".join(f"{v:.6f}" for v in result["per_class_brier"]))
    if ((args.max_brier is not None and result["mean_brier"] > args.max_brier)
            or (args.max_log_loss is not None and result["mean_log_loss"] > args.max_log_loss)):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
