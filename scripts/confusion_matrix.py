#!/usr/bin/env python3
"""Multi-class confusion matrix with macro/micro/weighted F1 and balanced
accuracy over label JSONL.

Input: one record per item, ``{"pred": "cat", "gold": "cat"}``
(pred aliases: prediction/predicted; gold aliases: label/true/actual).
Labels may be strings or ints (not bools). Rows are gold, columns are
pred. Per class: support, predicted count, TP/FP/FN, precision,
recall, F1 (zero-division => 0.0). Macro averages are unweighted over
the classes in the matrix; micro pools TP/FP/FN globally (for
single-label data micro F1 == accuracy); weighted averages by gold
support. Balanced accuracy is the unweighted mean recall over classes
with support > 0 only (absent classes excluded, unlike macro_recall),
so a majority-class classifier cannot score high on imbalanced data.
``--labels a,b,c`` fixes class order and includes absent
classes (support 0); otherwise classes are the sorted union of
observed gold/pred labels. ``--min-macro-f1`` / ``--min-balanced-accuracy``
exit 2 iff below.
``--generate N --seed S --mode good|random|bad`` builds deterministic
synthetic rows over ``--labels`` (default ``a,b,c``): good is 80%
correct, random is uniform, bad is always the next class cyclically.
Schema ``continuous/confusion-matrix/v1``.
"""
from __future__ import annotations

import argparse
import json
import random
import sys

SCHEMA = "continuous/confusion-matrix/v1"
_PRED_KEYS = ("pred", "prediction", "predicted")
_GOLD_KEYS = ("gold", "label", "true", "actual")
_MODES = ("good", "random", "bad")


def _label(value: object, lineno: int, field: str):
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError(f"line {lineno}: {field} must be str/int, got {value!r}")
    return value


def load_jsonl(path: str) -> list[tuple[object, object]]:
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
            pkey = next((k for k in _PRED_KEYS if k in rec), None)
            if pkey is None:
                raise ValueError(f"line {lineno}: missing pred/prediction/predicted")
            gkey = next((k for k in _GOLD_KEYS if k in rec), None)
            if gkey is None:
                raise ValueError(f"line {lineno}: missing gold/label/true/actual")
            rows.append((_label(rec[pkey], lineno, "pred"), _label(rec[gkey], lineno, "gold")))
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


def _sort_key(v):
    return (0, v) if isinstance(v, int) else (1, v)


def generate(n: int, seed: int, mode: str, labels: list) -> list[tuple[object, object]]:
    if n < 1:
        raise ValueError("n must be >= 1")
    if mode not in _MODES:
        raise ValueError(f"mode must be one of {_MODES}, got {mode!r}")
    if len(labels) < 2:
        raise ValueError("need at least 2 labels")
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        gold = rng.choice(labels)
        if mode == "good":
            pred = gold if rng.random() < 0.8 else rng.choice([c for c in labels if c != gold])
        elif mode == "random":
            pred = rng.choice(labels)
        else:  # bad: always next class cyclically
            pred = labels[(labels.index(gold) + 1) % len(labels)]
        rows.append((pred, gold))
    return rows


def analyze(rows: list[tuple[object, object]], labels: list | None = None) -> dict:
    if not rows:
        raise ValueError("no records")
    if labels is None:
        labels = sorted({v for pair in rows for v in pair}, key=_sort_key)
    elif len(set(labels)) != len(labels):
        raise ValueError(f"duplicate --labels: {labels!r}")
    idx = {c: i for i, c in enumerate(labels)}
    matrix = [[0] * len(labels) for _ in labels]
    for pred, gold in rows:
        if pred not in idx or gold not in idx:
            raise ValueError(f"label not in --labels: pred={pred!r} gold={gold!r}")
        matrix[idx[gold]][idx[pred]] += 1
    per_class, tp_tot = [], 0
    for i, c in enumerate(labels):
        tp = matrix[i][i]
        support = sum(matrix[i])
        predicted = sum(matrix[r][i] for r in range(len(labels)))
        fp, fn = predicted - tp, support - tp
        precision = tp / predicted if predicted else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        tp_tot += tp
        per_class.append({"label": c, "support": support, "predicted": predicted,
                          "tp": tp, "fp": fp, "fn": fn,
                          "precision": precision, "recall": recall, "f1": f1})
    def _mean(key, weights=None):
        if weights is None:
            return sum(c[key] for c in per_class) / len(per_class)
        total = sum(weights)
        return sum(c[key] * w for c, w in zip(per_class, weights)) / total if total else 0.0
    micro_p = micro_r = tp_tot / len(rows)  # single-label: FP total == FN total == n - TP
    micro_f1 = micro_p  # precision == recall == accuracy
    supported = [c for c in per_class if c["support"] > 0]
    balanced_accuracy = (sum(c["recall"] for c in supported) / len(supported)
                         if supported else 0.0)
    return {"schema": SCHEMA, "n": len(rows), "labels": labels, "matrix": matrix,
            "accuracy": tp_tot / len(rows), "per_class": per_class,
            "macro_precision": _mean("precision"), "macro_recall": _mean("recall"),
            "macro_f1": _mean("f1"), "micro_precision": micro_p, "micro_recall": micro_r,
            "micro_f1": micro_f1, "weighted_precision": _mean("precision", [c["support"] for c in per_class]),
            "weighted_recall": _mean("recall", [c["support"] for c in per_class]),
            "weighted_f1": _mean("f1", [c["support"] for c in per_class]),
            "balanced_accuracy": balanced_accuracy}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Multi-class confusion matrix + macro/micro F1 + balanced accuracy over label JSONL")
    p.add_argument("--input", default=None, help="JSONL {pred, gold} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic predictions")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="good", choices=_MODES)
    p.add_argument("--labels", default=None, help="comma-separated class order (default: sorted union)")
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--min-macro-f1", type=float, default=None, help="exit 2 iff macro F1 below this")
    p.add_argument("--min-balanced-accuracy", type=float, default=None, help="exit 2 iff balanced accuracy below this")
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
        elif args.input:
            rows = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(rows, labels)
    except (OSError, ValueError) as exc:
        print(f"confusion-matrix: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={result['n']} accuracy={result['accuracy']:.4f} "
              f"macro_f1={result['macro_f1']:.4f} micro_f1={result['micro_f1']:.4f} "
              f"weighted_f1={result['weighted_f1']:.4f} "
              f"balanced_accuracy={result['balanced_accuracy']:.4f}")
        for c in result["per_class"]:
            print(f"  {c['label']!r} support={c['support']} predicted={c['predicted']} "
                  f"P={c['precision']:.4f} R={c['recall']:.4f} F1={c['f1']:.4f}")
    if args.min_macro_f1 is not None and result["macro_f1"] < args.min_macro_f1:
        return 2
    if args.min_balanced_accuracy is not None and result["balanced_accuracy"] < args.min_balanced_accuracy:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
