#!/usr/bin/env python3
"""Cohen's kappa with bootstrap CI: unweighted and quadratic-weighted.

Pure Python, stdlib only. Input is JSONL (or a JSON list / ``{"pairs": ...}``
wrapper), one paired rating per line::

    {"a": "pass", "b": "pass"}
    {"rater_a": "fail", "rater_b": "pass"}

First-rater aliases: ``a`` / ``first`` / ``rater_a`` / ``judge_a`` /
``pred`` / ``predicted``; second-rater aliases: ``b`` / ``second`` /
``rater_b`` / ``judge_b`` / ``gold`` / ``true``. Labels may be strings or
numbers; categories are sorted numerically when all labels are numeric,
else lexicographically.

Unweighted kappa: ``(po - pe) / (1 - pe)`` from the exact confusion
matrix (rows = first rater, columns = second). Quadratic-weighted kappa
uses weights ``w_ij = 1 - (i-j)^2 / (K-1)^2`` over category indices:
``(sum w*O - sum w*E) / (1 - sum w*E)`` with O/E the observed/expected
proportion matrices. ``pe == 1`` (one category ever used) -> kappa None.

Bootstrap: ``--resamples`` (default 2000) resamples of the pairs with
replacement from ``random.Random(--seed)`` (default 42); degenerate
resamples (pe == 1) are skipped and counted. Percentile CI at
``--level`` (default 95): lo/hi at the ``(1-level/100)/2`` and
``(1+level/100)/2`` quantiles of the sorted replicate kappas.

Emits schema ``l3-portfolio/kappa-ci/v1`` with exact confusion totals,
po/pe, both kappas and their CIs. ``--out`` writes the JSON report
(stdout default). Exit 0 ok, 2 bad input.
"""
import argparse
import json
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/kappa-ci/v1"
_FIRST_KEYS = ("a", "first", "rater_a", "judge_a", "pred", "predicted")
_SECOND_KEYS = ("b", "second", "rater_b", "judge_b", "gold", "true")


def _pick(obj, keys):
    for key in keys:
        if key in obj and obj[key] is not None:
            return obj[key]
    return None


def parse_pairs(data):
    """Normalize JSONL text or parsed JSON into [(first, second)] pairs."""
    if isinstance(data, str):
        items = []
        for lineno, line in enumerate(data.splitlines(), 1):
            if not line.strip():
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: bad JSON: {exc}") from exc
    elif isinstance(data, list):
        items = data
    elif isinstance(data, dict) and isinstance(data.get("pairs"), list):
        items = data["pairs"]
    else:
        raise ValueError("expected JSONL, a list, or {\"pairs\": [...]}")
    pairs = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"item {index}: expected an object")
        first, second = _pick(item, _FIRST_KEYS), _pick(item, _SECOND_KEYS)
        if first is None or second is None:
            raise ValueError(f"item {index}: need first and second ratings")
        if isinstance(first, bool) or isinstance(second, bool) \
                or not isinstance(first, (str, int, float)) \
                or not isinstance(second, (str, int, float)):
            raise ValueError(f"item {index}: labels must be strings or numbers")
        pairs.append((first, second))
    if len(pairs) < 2:
        raise ValueError("need at least 2 pairs")
    return pairs


def _category_order(pairs):
    labels = {label for pair in pairs for label in pair}
    if all(isinstance(label, (int, float)) for label in labels):
        return sorted(labels)
    return sorted(labels, key=lambda label: (str(type(label)), str(label)))


def confusion_matrix(pairs, categories):
    index = {label: i for i, label in enumerate(categories)}
    matrix = [[0] * len(categories) for _ in categories]
    for first, second in pairs:
        matrix[index[first]][index[second]] += 1
    return matrix


def _kappa_from_matrix(matrix, weighted):
    n = sum(sum(row) for row in matrix)
    size = len(matrix)
    if n == 0 or size < 2:
        return None, None, None
    if weighted and size < 2:
        return None, None, None
    observed = [[cell / n for cell in row] for row in matrix]
    row_totals = [sum(row) / n for row in matrix]
    col_totals = [sum(matrix[i][j] for i in range(size)) / n for j in range(size)]
    expected = [[row_totals[i] * col_totals[j] for j in range(size)] for i in range(size)]
    if weighted:
        weights = [[1 - (i - j) ** 2 / (size - 1) ** 2 for j in range(size)]
                   for i in range(size)]
        po = sum(weights[i][j] * observed[i][j] for i in range(size) for j in range(size))
        pe = sum(weights[i][j] * expected[i][j] for i in range(size) for j in range(size))
    else:
        po = sum(observed[i][i] for i in range(size))
        pe = sum(expected[i][i] for i in range(size))
    if pe == 1:
        return po, pe, None
    return po, pe, (po - pe) / (1 - pe)


def kappa(pairs, weighted=False):
    """Return (po, pe, kappa) for pairs; kappa None when pe == 1."""
    categories = _category_order(pairs)
    return _kappa_from_matrix(confusion_matrix(pairs, categories), weighted)


def _percentile(sorted_values, q):
    if not sorted_values:
        return None
    index = min(len(sorted_values) - 1, max(0, int(q * len(sorted_values))))
    return sorted_values[index]


def bootstrap_ci(pairs, weighted, resamples, seed, level):
    """Percentile bootstrap CI; returns (lo, hi, used, skipped)."""
    rng = random.Random(seed)
    replicates = []
    skipped = 0
    for _ in range(resamples):
        sample = [pairs[rng.randrange(len(pairs))] for _ in pairs]
        _, _, value = kappa(sample, weighted=weighted)
        if value is None:
            skipped += 1
        else:
            replicates.append(value)
    replicates.sort()
    tail = (1 - level / 100) / 2
    return (_percentile(replicates, tail), _percentile(replicates, 1 - tail),
            len(replicates), skipped)


def build_report(pairs, resamples=2000, seed=42, level=95):
    categories = _category_order(pairs)
    matrix = confusion_matrix(pairs, categories)
    po, pe, unweighted = _kappa_from_matrix(matrix, weighted=False)
    _, _, weighted = _kappa_from_matrix(matrix, weighted=True)
    report = {
        "schema": SCHEMA, "n": len(pairs), "categories": categories,
        "confusion_matrix": matrix,
        "observed_agreement": po, "expected_agreement": pe,
        "kappa": unweighted, "kappa_weighted": weighted,
        "bootstrap": {"resamples": resamples, "seed": seed, "level": level},
    }
    for key, value, weighted_flag in (("kappa_ci", unweighted, False),
                                      ("kappa_weighted_ci", weighted, True)):
        if value is None:
            report[key] = None
        else:
            lo, hi, used, skipped = bootstrap_ci(pairs, weighted_flag, resamples, seed, level)
            report[key] = {"lo": lo, "hi": hi, "used": used, "skipped": skipped}
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL or JSON file of paired ratings")
    ap.add_argument("--resamples", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--level", type=float, default=95.0)
    ap.add_argument("--json", action="store_true",
                    help="print JSON report (default output)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    if args.resamples < 1 or not 0 < args.level < 100:
        print("kappa_ci_cli: need --resamples >= 1 and 0 < --level < 100", file=sys.stderr)
        return 2
    try:
        text = Path(args.input).read_text(encoding="utf-8")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = text  # JSONL
        pairs = parse_pairs(data)
    except (OSError, ValueError) as exc:
        print(f"kappa_ci_cli: {exc}", file=sys.stderr)
        return 2
    report = build_report(pairs, args.resamples, args.seed, args.level)
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
