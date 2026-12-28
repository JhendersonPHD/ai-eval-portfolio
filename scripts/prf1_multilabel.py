#!/usr/bin/env python3
"""Macro/micro precision-recall-F1 scorer over multi-label JSONL predictions.

Input: one record per item, ``{"id": <str|int>, "gold": [...], "pred": [...]}``
(aliases ``y_true``/``y_pred``, ``labels``/``predictions``). Label lists are
treated as sets (duplicates collapse); empty lists are valid. Labels must be
str or int (ints coerced to str). ``--input -`` reads stdin.

Per-label TP/FP/FN over the union of labels seen in gold or pred.
Micro: pool TP/FP/FN across labels first. Macro: unweighted mean of
per-label scores. Zero denominator -> 0.0. ``--min-f1`` sets a floor on
micro F1: exit 2 iff below it. Stdlib only, offline, clockless.
Schema ``continuous/prf1-multilabel/v1``.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

SCHEMA = "continuous/prf1-multilabel/v1"


def _pick(obj: dict, keys: tuple[str, ...], lineno: int) -> object:
    for key in keys:
        if key in obj:
            return obj[key]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _label_set(value: object, lineno: int, field: str) -> set[str]:
    if not isinstance(value, list):
        raise ValueError(f"line {lineno}: {field} must be a list")
    labels: set[str] = set()
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (str, int)):
            raise ValueError(f"line {lineno}: {field} labels must be str or int")
        label = str(item).strip()
        if not label:
            raise ValueError(f"line {lineno}: {field} labels must not be blank")
        labels.add(label)
    return labels


def load_jsonl(path: str) -> list[tuple[set[str], set[str]]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    records: list[tuple[set[str], set[str]]] = []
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
            records.append((_label_set(_pick(obj, ("gold", "y_true", "labels"), lineno), lineno, "gold"),
                            _label_set(_pick(obj, ("pred", "y_pred", "predictions"), lineno), lineno, "pred")))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not records:
        raise ValueError("no records found")
    return records


def _scores(tp: int, fp: int, fn: int) -> dict:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def analyze(records: list[tuple[set[str], set[str]]]) -> dict:
    if not records:
        raise ValueError("no records found")
    tp, fp, fn = Counter(), Counter(), Counter()
    for gold, pred in records:
        for label in gold & pred:
            tp[label] += 1
        for label in pred - gold:
            fp[label] += 1
        for label in gold - pred:
            fn[label] += 1
    labels = sorted(set(tp) | set(fp) | set(fn))
    per_label = {label: {"tp": tp[label], "fp": fp[label], "fn": fn[label],
                         **_scores(tp[label], fp[label], fn[label])} for label in labels}
    micro = {"tp": sum(tp.values()), "fp": sum(fp.values()), "fn": sum(fn.values()),
             **_scores(sum(tp.values()), sum(fp.values()), sum(fn.values()))}
    macro = {key: (sum(v[key] for v in per_label.values()) / len(per_label) if per_label else 0.0)
             for key in ("precision", "recall", "f1")}
    return {"schema": SCHEMA, "n": len(records), "labels": labels,
            "per_label": per_label, "micro": micro, "macro": macro}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Macro/micro precision-recall-F1 over multi-label JSONL")
    p.add_argument("--input", required=True, help="JSONL {gold, pred} label lists (or - for stdin)")
    p.add_argument("--min-f1", type=float, default=None, help="exit 2 iff micro F1 < floor")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input))
    except (ValueError, OSError) as exc:
        print(f"prf1_multilabel: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={result['n']} micro_f1={result['micro']['f1']:.4f} "
              f"macro_f1={result['macro']['f1']:.4f} "
              f"micro_p={result['micro']['precision']:.4f} micro_r={result['micro']['recall']:.4f}")
    if args.min_f1 is not None and result["micro"]["f1"] < args.min_f1:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
