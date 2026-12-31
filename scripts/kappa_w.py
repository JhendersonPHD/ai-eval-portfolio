#!/usr/bin/env python3
"""Weighted Cohen / Fleiss kappa multi-rater scorer over JSONL ratings.

Input: one item per line, ``{"id": ..., "ratings": [label, ...]}`` or
``{"id": ..., "ratings": {"rater1": label, ...}}`` (``labels`` alias).
Exactly 2 raters per item -> (weighted) Cohen's kappa; >= 3 raters ->
Fleiss' kappa (unweighted). All items must have the same rater count.
``--weights {linear,quadratic}`` applies to Cohen only, over the sorted
label order (or ``--label-order a,b,c``). ``pe == 1`` yields kappa 1.0.
``--min-kappa`` exits 2 iff kappa < floor. Schema ``continuous/kappa-w/v1``.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

SCHEMA = "continuous/kappa-w/v1"


def _label_key(value: object) -> tuple:
    # Numeric labels sort numerically before string labels.
    return (0, value, "") if isinstance(value, (int, float)) and not isinstance(value, bool) else (1, 0, str(value))


def _label(value: object, lineno: int) -> object:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError(f"line {lineno}: label must be a string or number")
    if isinstance(value, str) and not value.strip():
        raise ValueError(f"line {lineno}: blank label")
    return value


def load_jsonl(path: str) -> list[tuple[str, list]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    records = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected JSON object")
            raw = next((obj[k] for k in ("ratings", "labels") if k in obj), None)
            if isinstance(raw, dict):
                values = [raw[k] for k in sorted(raw)]
            elif isinstance(raw, list):
                values = raw
            else:
                raise ValueError(f"line {lineno}: missing 'ratings' list or dict")
            if len(values) < 2:
                raise ValueError(f"line {lineno}: need at least 2 raters")
            records.append((str(obj.get("id", f"record-{lineno}")), [_label(v, lineno) for v in values]))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not records:
        raise ValueError("no records found")
    return records


def _weight(i: int, j: int, k: int, weights: str | None) -> float:
    if weights is None:
        return 1.0 if i == j else 0.0
    if k <= 1:
        return 1.0
    d = abs(i - j) / (k - 1)
    return 1.0 - d if weights == "linear" else 1.0 - d * d


def _cohen(pairs: list[tuple], weights: str | None, labels: list) -> dict:
    index = {label: i for i, label in enumerate(labels)}
    k = len(labels)
    if k <= 1:
        return {"mode": "cohen", "po": 1.0, "pe": 1.0, "kappa": 1.0}
    row, col = Counter(), Counter()
    observed = Counter()
    for a, b in pairs:
        row[a] += 1
        col[b] += 1
        observed[(index[a], index[b])] += 1
    n = len(pairs)
    po = sum(_weight(i, j, k, weights) * c for (i, j), c in observed.items()) / n
    pe = sum(_weight(i, j, k, weights) * (row[label_i] * col[label_j] / n)
             for i, label_i in enumerate(labels) for j, label_j in enumerate(labels)) / n
    return {"mode": "cohen", "po": po, "pe": pe, "kappa": (po - pe) / (1 - pe) if pe < 1 else 1.0}


def _fleiss(items: list[list], labels: list) -> dict:
    n = len(items[0])  # constant rater count, enforced by analyze
    per_item = []
    totals = Counter()
    for item in items:
        counts = Counter(item)
        totals.update(counts)
        per_item.append((sum(c * c for c in counts.values()) - n) / (n * (n - 1)))
    po = sum(per_item) / len(per_item)
    total = len(items) * n
    pe = sum((totals[label] / total) ** 2 for label in labels)
    return {"mode": "fleiss", "po": po, "pe": pe, "kappa": (po - pe) / (1 - pe) if pe < 1 else 1.0}


def analyze(records: list[tuple[str, list]], weights: str | None = None,
            label_order: list | None = None) -> dict:
    if not records:
        raise ValueError("no records found")
    counts = {len(values) for _rid, values in records}
    if len(counts) != 1:
        raise ValueError(f"all items must have the same rater count, got {sorted(counts)}")
    n_raters = counts.pop()
    seen = {v for _rid, values in records for v in values}
    if label_order is not None:
        if any(label not in seen for label in label_order) or any(v not in label_order for v in seen):
            raise ValueError("--label-order must list exactly the observed labels")
        labels = list(label_order)
    else:
        labels = sorted(seen, key=_label_key)
    if n_raters == 2:
        result = _cohen([(values[0], values[1]) for _rid, values in records], weights, labels)
    else:
        result = _fleiss([values for _rid, values in records], labels)
    return {"schema": SCHEMA, "n_items": len(records), "n_raters": n_raters,
            "labels": labels, "weights": weights, **result}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Weighted Cohen / Fleiss kappa over JSONL ratings")
    p.add_argument("--input", required=True, help="JSONL path, or '-' for stdin")
    p.add_argument("--json", action="store_true")
    p.add_argument("--weights", choices=("linear", "quadratic"), default=None)
    p.add_argument("--label-order", default=None, help="comma-separated label order for weights")
    p.add_argument("--min-kappa", type=float, default=None, help="exit 2 iff kappa < floor")
    args = p.parse_args(argv)
    order = args.label_order.split(",") if args.label_order else None
    try:
        result = analyze(load_jsonl(args.input), weights=args.weights, label_order=order)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True, default=str))
    else:
        print(f"mode={result['mode']} items={result['n_items']} raters={result['n_raters']} "
              f"kappa={result['kappa']:.4f} po={result['po']:.4f} pe={result['pe']:.4f}")
    if args.min_kappa is not None and result["kappa"] < args.min_kappa:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
