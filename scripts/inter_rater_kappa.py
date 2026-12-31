#!/usr/bin/env python3
"""Inter-rater agreement: Cohen kappa (2 raters) / Fleiss kappa (>=2 raters).

Input: CSV with header ``item_id,<rater>,...`` -- one row per item, one
column per rater. Ratings are opaque strings (``A``/``B``, ``good``/``bad``,
...). Use ``-`` for stdin. ``--labels`` fixes category order (default:
sorted union of observed ratings).

Cohen (1960): kappa = (Po - Pe) / (1 - Pe), Pe from the two raters'
marginals. Fleiss (1971): per-item agreement P_i averaged to Pbar,
Pe = sum_j p_j^2 over category proportions. When Pe == 1 (single
category observed) kappa is defined as 1.0 (perfect, trivially).

Stdlib only, offline, clockless. Schema ``continuous/inter-rater-kappa/v1``.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter

SCHEMA = "continuous/inter-rater-kappa/v1"


def _kappa(po: float, pe: float) -> float:
    if pe == 1.0:
        return 1.0
    return (po - pe) / (1.0 - pe)


def _interpret(kappa: float) -> str:
    # Landis & Koch (1977) bands.
    if kappa < 0:
        return "poor"
    if kappa < 0.20:
        return "slight"
    if kappa < 0.40:
        return "fair"
    if kappa < 0.60:
        return "moderate"
    if kappa < 0.80:
        return "substantial"
    return "almost_perfect"


def confusion_matrix(pairs: list[tuple[str, str]], labels: list[str]) -> list[list[int]]:
    idx = {label: i for i, label in enumerate(labels)}
    matrix = [[0] * len(labels) for _ in labels]
    for first, second in pairs:
        matrix[idx[first]][idx[second]] += 1
    return matrix


def cohen_kappa(pairs: list[tuple[str, str]], labels: list[str] | None = None) -> dict:
    if not pairs:
        raise ValueError("no rating pairs")
    labels = labels or sorted({v for pair in pairs for v in pair})
    n = len(pairs)
    po = sum(1 for a, b in pairs if a == b) / n
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum((first.get(label, 0) / n) * (second.get(label, 0) / n) for label in labels)
    kappa = _kappa(po, pe)
    return {
        "method": "cohen",
        "n_items": n,
        "n_raters": 2,
        "categories": labels,
        "observed_agreement": po,
        "expected_agreement": pe,
        "kappa": kappa,
        "interpretation": _interpret(kappa),
        "confusion_matrix": confusion_matrix(pairs, labels),
    }


def fleiss_kappa(ratings_by_item: list[list[str]], labels: list[str] | None = None) -> dict:
    if not ratings_by_item:
        raise ValueError("no items")
    n_raters = len(ratings_by_item[0])
    if n_raters < 2:
        raise ValueError("Fleiss kappa needs at least 2 raters per item")
    if any(len(r) != n_raters for r in ratings_by_item):
        raise ValueError("every item must have the same number of ratings")
    labels = labels or sorted({v for r in ratings_by_item for v in r})
    n_items = len(ratings_by_item)
    p_bar = 0.0
    totals: Counter = Counter()
    for ratings in ratings_by_item:
        counts = Counter(ratings)
        totals.update(counts)
        p_bar += (sum(c * c for c in counts.values()) - n_raters) / (n_raters * (n_raters - 1))
    p_bar /= n_items
    total_ratings = n_items * n_raters
    pe = sum((totals.get(label, 0) / total_ratings) ** 2 for label in labels)
    kappa = _kappa(p_bar, pe)
    return {
        "method": "fleiss",
        "n_items": n_items,
        "n_raters": n_raters,
        "categories": labels,
        "observed_agreement": p_bar,
        "expected_agreement": pe,
        "kappa": kappa,
        "interpretation": _interpret(kappa),
        "confusion_matrix": None,
    }


def analyze(ratings_by_item: list[list[str]], labels: list[str] | None = None) -> dict:
    if not ratings_by_item:
        raise ValueError("no items")
    if len(ratings_by_item[0]) == 2:
        return cohen_kappa([(r[0], r[1]) for r in ratings_by_item], labels)
    return fleiss_kappa(ratings_by_item, labels)


def load_csv(path: str) -> list[list[str]]:
    handle = sys.stdin if path == "-" else open(path, newline="", encoding="utf-8")
    try:
        rows = list(csv.reader(handle))
    finally:
        if path != "-":
            handle.close()
    if not rows or len(rows[0]) < 3:
        raise ValueError("CSV header needs item_id plus at least 2 rater columns")
    ratings: list[list[str]] = []
    for lineno, row in enumerate(rows[1:], start=2):
        if not row or all(not cell.strip() for cell in row):
            continue
        if len(row) != len(rows[0]):
            raise ValueError(f"line {lineno}: expected {len(rows[0])} fields, got {len(row)}")
        values = [cell.strip() for cell in row[1:]]
        if any(not v for v in values):
            raise ValueError(f"line {lineno}: empty rating")
        ratings.append(values)
    if not ratings:
        raise ValueError("no data rows")
    return ratings


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Cohen/Fleiss inter-rater kappa from CSV")
    p.add_argument("--input", required=True, help="CSV: item_id,<rater>,... (or - for stdin)")
    p.add_argument("--labels", help="comma-separated category order (default: sorted union)")
    p.add_argument("--json", action="store_true", help="emit JSON payload")
    args = p.parse_args(argv)
    try:
        ratings = load_csv(args.input)
        labels = [s.strip() for s in args.labels.split(",") if s.strip()] if args.labels else None
        if labels:
            unknown = {v for r in ratings for v in r} - set(labels)
            if unknown:
                raise ValueError(f"ratings not in --labels: {sorted(unknown)}")
        result = analyze(ratings, labels)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"schema": SCHEMA, **result}, indent=2, sort_keys=True))
    else:
        print(f"method: {result['method']}")
        print(f"n_items: {result['n_items']}  n_raters: {result['n_raters']}")
        print(f"kappa: {result['kappa']:.4f} ({result['interpretation']})")
        print(f"observed_agreement: {result['observed_agreement']:.4f}")
        print(f"expected_agreement: {result['expected_agreement']:.4f}")
        if result["confusion_matrix"] is not None:
            print(f"categories: {result['categories']}")
            print(f"confusion_matrix: {result['confusion_matrix']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
