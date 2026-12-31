#!/usr/bin/env python3
"""Multiclass confusion-matrix table with macro-F1 over prediction JSONL.

Input: one record per item, ``{"pred": "cat", "gold": "cat"}``
(pred aliases: prediction/predicted; gold aliases: label/true/actual).
Labels may be strings or ints (not bools). Rows are gold, columns are
pred. Emits the count matrix plus a ``--normalize row|column|none``
view (row: each gold row sums to 1.0; column: each pred column sums
to 1.0; zero rows/columns stay 0.0), a per-class report (support,
predicted count, TP/FP/FN, precision, recall, F1; zero-division =>
0.0), macro/micro F1, accuracy, and the top-``--top-k`` off-diagonal
confusions ranked by count (ties: gold, then pred, in label order).
``--labels a,b,c`` fixes class order and includes absent classes;
otherwise classes are the sorted union of observed labels.
``--min-macro-f1`` exits 2 iff below. Deterministic
``--generate good|random|biased`` over ``--labels`` (default
``a,b,c``): good is 80% correct, random is uniform, biased predicts
the next class cyclically 60% of the time (structured confusions).
Distinct from confusion_matrix.py (counts only, no normalized views
or ranked confusions). Stdlib only, offline.
Schema ``continuous/confusion-table/v1``.
"""
from __future__ import annotations

import argparse
import json
import random
import sys

SCHEMA = "continuous/confusion-table/v1"
_PRED_KEYS = ("pred", "prediction", "predicted")
_GOLD_KEYS = ("gold", "label", "true", "actual")
_MODES = ("good", "random", "biased")
_NORMALIZE = ("row", "column", "none")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj:
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _label(value, lineno, field):
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError(f"line {lineno}: {field} must be str or int, got {value!r}")
    return value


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
            rows.append((_label(_pick(obj, _PRED_KEYS, lineno), lineno, "pred"),
                         _label(_pick(obj, _GOLD_KEYS, lineno), lineno, "gold")))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not rows:
        raise ValueError("no rows")
    return rows


def _sort_key(v):
    return (0, v) if isinstance(v, int) else (1, str(v))


def generate(n, seed, mode, labels):
    if n < 1:
        raise ValueError("n must be >= 1")
    if len(labels) < 2:
        raise ValueError("--labels needs at least 2 classes")
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        gold = rng.choice(labels)
        if mode == "good":
            pred = gold if rng.random() < 0.8 else rng.choice([c for c in labels if c != gold])
        elif mode == "biased":
            nxt = labels[(labels.index(gold) + 1) % len(labels)]
            pred = nxt if rng.random() < 0.6 else gold
        else:
            pred = rng.choice(labels)
        rows.append((pred, gold))
    return rows


def _f1(precision, recall):
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def analyze(rows, labels=None, normalize="row", top_k=5):
    if normalize not in _NORMALIZE:
        raise ValueError(f"normalize must be one of {_NORMALIZE}")
    if top_k < 0:
        raise ValueError("top_k must be >= 0")
    if not rows:
        raise ValueError("no rows")
    if labels is None:
        labels = sorted({p for p, _ in rows} | {g for _, g in rows}, key=_sort_key)
    else:
        labels = list(labels)
    index = {label: i for i, label in enumerate(labels)}
    matrix = [[0] * len(labels) for _ in labels]
    for pred, gold in rows:
        if pred not in index or gold not in index:
            raise ValueError(f"label {pred!r}/{gold!r} not in --labels")
        matrix[index[gold]][index[pred]] += 1
    if normalize == "row":
        view = [[(cell / sum(row)) if sum(row) else 0.0 for cell in row] for row in matrix]
    elif normalize == "column":
        view = [[(matrix[r][c] / sum(matrix[rr][c] for rr in range(len(labels))))
                 if sum(matrix[rr][c] for rr in range(len(labels))) else 0.0
                 for c in range(len(labels))] for r in range(len(labels))]
    else:
        view = [row[:] for row in matrix]
    report = []
    for i, label in enumerate(labels):
        tp = matrix[i][i]
        support = sum(matrix[i])
        predicted = sum(matrix[r][i] for r in range(len(labels)))
        fp, fn = predicted - tp, support - tp
        precision = tp / predicted if predicted else 0.0
        recall = tp / support if support else 0.0
        report.append({"label": label, "support": support, "predicted": predicted,
                       "tp": tp, "fp": fp, "fn": fn, "precision": precision,
                       "recall": recall, "f1": _f1(precision, recall)})
    macro_f1 = sum(r["f1"] for r in report) / len(report) if report else 0.0
    total_tp = sum(r["tp"] for r in report)
    micro_f1 = total_tp / len(rows)  # single-label: micro P == micro R == accuracy
    confusions = sorted(
        ({"gold": labels[i], "pred": labels[j], "count": matrix[i][j]}
         for i in range(len(labels)) for j in range(len(labels)) if i != j and matrix[i][j]),
        key=lambda e: (-e["count"], _sort_key(e["gold"]), _sort_key(e["pred"])))[:top_k]
    return {
        "schema": SCHEMA, "n": len(rows), "labels": labels,
        "matrix": matrix, "normalized": view, "normalize": normalize,
        "report": report, "macro_f1": macro_f1, "micro_f1": micro_f1,
        "accuracy": total_tp / len(rows), "top_confusions": confusions,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Confusion-matrix table + macro-F1, prediction JSONL")
    p.add_argument("--input", default="-")
    p.add_argument("--generate", type=int, metavar="N")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", choices=_MODES, default="good")
    p.add_argument("--labels", default=None, help="comma-separated class order (default: sorted union)")
    p.add_argument("--normalize", choices=_NORMALIZE, default="row")
    p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--min-macro-f1", type=float, default=None)
    p.add_argument("--emit-jsonl", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    labels = args.labels.split(",") if args.labels else None
    try:
        if args.generate is not None:
            rows = generate(args.generate, args.seed, args.mode, labels or ["a", "b", "c"])
            if args.emit_jsonl:
                for pred, gold in rows:
                    print(json.dumps({"pred": pred, "gold": gold}))
                return 0
        else:
            rows = load_jsonl(args.input)
        result = analyze(rows, labels=labels, normalize=args.normalize, top_k=args.top_k)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True, default=str))
    else:
        print(f"macro_f1={result['macro_f1']:.4f} micro_f1={result['micro_f1']:.4f} "
              f"accuracy={result['accuracy']:.4f} n={result['n']} "
              f"labels={result['labels']} normalize={result['normalize']} "
              f"top_confusions={result['top_confusions']}")
    if args.min_macro_f1 is not None and result["macro_f1"] < args.min_macro_f1:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
