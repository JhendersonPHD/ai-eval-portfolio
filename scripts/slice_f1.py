#!/usr/bin/env python3
"""Precision/recall/F1 by subgroup slice over JSONL predictions.

Input: one record per item, ``{"prediction": 0|1, "label": 0|1, "slice": ...}``
(aliases ``pred``/``y_pred``, ``gold``/``y``; bools accepted). ``slice`` may
be a string or an object, which is keyed as sorted ``k=v`` pairs joined by
``;``. Missing slice => ``"__all__"`` only when --slice-field is not set;
rows without a slice are still counted in the overall row.
Metrics use zero-division => 0.0. ``--min-f1`` exits 2 iff any slice (or
overall, when no slices present) F1 is below the floor.
Schema ``continuous/slice-f1/v1``.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

SCHEMA = "continuous/slice-f1/v1"


def _binary(value: object, lineno: int, field: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    raise ValueError(f"line {lineno}: {field} must be 0, 1, true, or false, got {value!r}")


def _slice_key(value: object, lineno: int) -> str:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, dict) and value:
        return ";".join(f"{k}={value[k]}" for k in sorted(value, key=str))
    raise ValueError(f"line {lineno}: slice must be a non-empty string or object, got {value!r}")


def load_jsonl(path: str) -> list[tuple[int, int, str | None]]:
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
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            pred = next((obj[k] for k in ("prediction", "pred", "y_pred") if k in obj), None)
            label = next((obj[k] for k in ("label", "gold", "y") if k in obj), None)
            if pred is None or label is None:
                raise ValueError(f"line {lineno}: missing prediction and/or label")
            key = _slice_key(obj["slice"], lineno) if "slice" in obj else None
            records.append((_binary(pred, lineno, "prediction"),
                            _binary(label, lineno, "label"), key))
        if not records:
            raise ValueError("no records")
        return records
    finally:
        if path != "-":
            handle.close()


def _metrics(counts: Counter) -> dict:
    tp, fp, fn, tn = counts["tp"], counts["fp"], counts["fn"], counts["tn"]
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"n": tp + fp + fn + tn, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": precision, "recall": recall, "f1": f1,
            "accuracy": (tp + tn) / (tp + fp + fn + tn) if tp + fp + fn + tn else 0.0}


def analyze(records: list[tuple[int, int, str | None]]) -> dict:
    if not records:
        raise ValueError("no records")
    overall: Counter = Counter()
    by_slice: dict[str, Counter] = {}
    for pred, label, key in records:
        bucket = "tp" if pred == 1 and label == 1 else "fp" if pred == 1 else "fn" if label == 1 else "tn"
        overall[bucket] += 1
        if key is not None:
            by_slice.setdefault(key, Counter())[bucket] += 1
    return {"schema": SCHEMA, "overall": _metrics(overall),
            "slices": {k: _metrics(by_slice[k]) for k in sorted(by_slice)}}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Precision/recall/F1 by subgroup slice over JSONL predictions")
    p.add_argument("--input", required=True, help="JSONL {prediction, label, slice} (or - for stdin)")
    p.add_argument("--min-f1", type=float, default=None, help="exit 2 iff any slice F1 below this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input))
    except (OSError, ValueError) as exc:
        print(f"slice-f1: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        o = result["overall"]
        print(f"overall: n={o['n']} precision={o['precision']:.4f} recall={o['recall']:.4f} f1={o['f1']:.4f}")
        for name, m in result["slices"].items():
            print(f"  {name}: n={m['n']} precision={m['precision']:.4f} recall={m['recall']:.4f} f1={m['f1']:.4f}")
    if args.min_f1 is not None:
        values = [m["f1"] for m in result["slices"].values()] or [result["overall"]["f1"]]
        if min(values) < args.min_f1:
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
