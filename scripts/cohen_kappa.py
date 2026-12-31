#!/usr/bin/env python3
"""Cohen's kappa + inter-annotator confusion matrix over JSONL label pairs.

Input: one record per item, ``{"a": <label>, "b": <label>}`` (aliases
``rater_a``/``rater_b``, ``first``/``second``, ``gold``/``pred``).
``--input -`` reads stdin. Labels are strings (ints coerced to str).
Empty input, non-object lines, missing keys, and blank labels are errors.

Unweighted kappa: ``(po - pe) / (1 - pe)`` where ``po`` is observed
agreement and ``pe`` is chance agreement from the two marginals.
``--weights {linear,quadratic}`` applies ordinal weights over the
sorted label order (quadratic: ``1 - (i-j)^2/(K-1)^2``).
``pe == 1`` (single label on both sides) yields kappa 1.0.
``--min-kappa`` sets a floor: exit 2 iff kappa < floor.
Stdlib only, offline, clockless. Schema ``continuous/cohen-kappa/v1``.
"""
from __future__ import annotations

import argparse
import json
import sys

SCHEMA = "continuous/cohen-kappa/v1"


def _pick(obj: dict, keys: tuple[str, ...], lineno: int) -> object:
    for key in keys:
        if key in obj:
            return obj[key]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _label(value: object, lineno: int, field: str) -> str:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError(f"line {lineno}: {field} must be str or int")
    label = str(value).strip()
    if not label:
        raise ValueError(f"line {lineno}: {field} must not be blank")
    return label


def load_jsonl(path: str) -> list[tuple[str, str]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    pairs: list[tuple[str, str]] = []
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
            pairs.append((_label(_pick(obj, ("a", "rater_a", "first", "gold"), lineno), lineno, "a"),
                          _label(_pick(obj, ("b", "rater_b", "second", "pred"), lineno), lineno, "b")))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not pairs:
        raise ValueError("no label pairs found")
    return pairs


def confusion_matrix(pairs: list[tuple[str, str]], labels: list[str]) -> list[list[int]]:
    index = {label: i for i, label in enumerate(labels)}
    matrix = [[0] * len(labels) for _ in labels]
    for a, b in pairs:
        matrix[index[a]][index[b]] += 1
    return matrix


def analyze(pairs: list[tuple[str, str]], weights: str | None = None,
            labels: list[str] | None = None) -> dict:
    if not pairs:
        raise ValueError("no label pairs found")
    if labels is None:
        labels = sorted({a for a, _ in pairs} | {b for _, b in pairs})
    elif not labels or len(set(labels)) != len(labels):
        raise ValueError("labels must be non-empty and unique")
    else:
        missing = ({a for a, _ in pairs} | {b for _, b in pairs}) - set(labels)
        if missing:
            raise ValueError(f"labels missing categories present in data: {sorted(missing)}")
    n = len(pairs)
    matrix = confusion_matrix(pairs, labels)
    k = len(labels)
    if weights is None:
        po = sum(matrix[i][i] for i in range(k)) / n
        pe = sum(sum(row) * sum(matrix[r][i] for r in range(k))
                 for i, row in enumerate(matrix)) / n**2
    else:
        if k < 2:
            raise ValueError(f"--weights requires at least 2 labels, got {k}")
        def w(i: int, j: int) -> float:
            if weights == "linear":
                return 1.0 - abs(i - j) / (k - 1)
            return 1.0 - (i - j) ** 2 / (k - 1) ** 2
        po = sum(w(i, j) * matrix[i][j] for i in range(k) for j in range(k)) / n
        pe = sum(w(i, j) * sum(matrix[i]) * sum(matrix[r][j] for r in range(k))
                 for i in range(k) for j in range(k)) / n**2
    kappa = 1.0 if pe == 1.0 else (po - pe) / (1.0 - pe)
    return {"schema": SCHEMA, "n": n, "labels": labels, "weights": weights,
            "confusion_matrix": matrix, "observed_agreement": po,
            "expected_agreement": pe, "kappa": kappa,
            "per_label": [{"label": label,
                           "count_a": sum(matrix[i]),
                           "count_b": sum(matrix[r][i] for r in range(k)),
                           "agreement": matrix[i][i]} for i, label in enumerate(labels)]}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Cohen's kappa + confusion matrix over JSONL label pairs")
    p.add_argument("--input", required=True, help="JSONL {a,b} pairs (or - for stdin)")
    p.add_argument("--weights", choices=["linear", "quadratic"], default=None,
                   help="ordinal weighting (default: unweighted)")
    p.add_argument("--labels", help="comma-separated category order (default: sorted union)")
    p.add_argument("--min-kappa", type=float, default=None, help="exit 2 iff kappa < floor")
    p.add_argument("--json", action="store_true", help="emit JSON payload")
    args = p.parse_args(argv)
    try:
        labels = [x.strip() for x in args.labels.split(",")] if args.labels else None
        result = analyze(load_jsonl(args.input), weights=args.weights, labels=labels)
    except (ValueError, OSError) as exc:
        print(f"cohen_kappa: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={result['n']} kappa={result['kappa']:.4f} "
              f"po={result['observed_agreement']:.4f} pe={result['expected_agreement']:.4f} "
              f"weights={result['weights'] or 'none'}")
        for i, row in enumerate(result["confusion_matrix"]):
            print(f"  {result['labels'][i]}: {row}")
    if args.min_kappa is not None and result["kappa"] < args.min_kappa:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
