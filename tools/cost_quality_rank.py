#!/usr/bin/env python3
"""Composite cost-quality ranking over accuracy/cost/latency CSV (stdlib).

Scores each row as ``w_acc * accuracy + w_cost * (1 - cost_norm) +
w_latency * (1 - latency_norm)`` where cost/latency are min-max
normalized across the input (lower is better; a constant column
normalizes to 0, i.e. no spread penalty). Accuracy above 1 is treated
as a percent and divided by 100. Also reports the raw
``accuracy / cost`` ratio. Latency is optional: when the column is
absent its weight is redistributed. Rows missing accuracy or cost are
skipped with a warning. Ranking is deterministic: utility desc, then
name asc.

Usage:
    python3 tools/cost_quality_rank.py INPUT.csv [--json]
        [--name model] [--accuracy accuracy_pct] [--cost cost_usd_per_1k]
        [--latency latency_s] [--w-accuracy 0.5] [--w-cost 0.3] [--w-latency 0.2]
Exit 0 ok, 2 bad input.
"""
import argparse
import csv
import json
import sys
from pathlib import Path


class RankError(ValueError):
    """Bad input: missing column, non-numeric value, no usable rows."""


def _pick(fieldnames, candidates, required=True):
    for candidate in candidates:
        if candidate in fieldnames:
            return candidate
    if required:
        raise RankError(f"missing column: one of {candidates}")
    return None


def _number(row, column, name):
    try:
        return float(row[column])
    except (KeyError, TypeError, ValueError):
        raise RankError(f"{name}: non-numeric {column}={row.get(column)!r}") from None


def _minmax(values):
    lo, hi = min(values), max(values)
    if hi == lo:
        return [0.0] * len(values)
    return [(v - lo) / (hi - lo) for v in values]


def rank_rows(rows, name_col, accuracy_col, cost_col, latency_col,
              w_accuracy=0.5, w_cost=0.3, w_latency=0.2):
    """Score and rank parsed CSV rows. Returns ranked dicts (best first)."""
    total_weight = w_accuracy + w_cost + w_latency
    if total_weight <= 0:
        raise RankError("weights must sum to > 0")
    if latency_col is None:
        w_latency, total_weight = 0.0, w_accuracy + w_cost
    scored = []
    for row in rows:
        if not (row.get(accuracy_col) or "").strip() or not (row.get(cost_col) or "").strip():
            continue
        name = (row.get(name_col) or "").strip() or "<unnamed>"
        accuracy = _number(row, accuracy_col, name)
        if accuracy > 1:
            accuracy /= 100.0
        cost = _number(row, cost_col, name)
        latency = _number(row, latency_col, name) if latency_col else None
        scored.append({"name": name, "accuracy": accuracy, "cost": cost,
                       "latency": latency})
    if not scored:
        raise RankError("no rows with both accuracy and cost")
    cost_norm = _minmax([r["cost"] for r in scored])
    latency_norm = (_minmax([r["latency"] for r in scored])
                    if latency_col and all(r["latency"] is not None for r in scored)
                    else [0.0] * len(scored))
    for row, cn, ln in zip(scored, cost_norm, latency_norm):
        row["utility"] = (w_accuracy * row["accuracy"]
                          + w_cost * (1 - cn)
                          + w_latency * (1 - ln)) / total_weight
        row["cost_quality_ratio"] = row["accuracy"] / row["cost"] if row["cost"] else None
    return sorted(scored, key=lambda r: (-r["utility"], r["name"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="CSV with accuracy/cost (and optional latency)")
    ap.add_argument("--name", default=None, help="name column (auto-detect)")
    ap.add_argument("--accuracy", default=None)
    ap.add_argument("--cost", default=None)
    ap.add_argument("--latency", default=None, help="latency column (auto-detect)")
    ap.add_argument("--w-accuracy", type=float, default=0.5)
    ap.add_argument("--w-cost", type=float, default=0.3)
    ap.add_argument("--w-latency", type=float, default=0.2)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        with Path(args.file).open(newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise RankError("empty CSV")
            name_col = args.name or _pick(reader.fieldnames,
                                          ["model", "name", "id", "prompt"], required=False) or "name"
            accuracy_col = args.accuracy or _pick(
                reader.fieldnames, ["accuracy_pct", "accuracy", "score"])
            cost_col = args.cost or _pick(
                reader.fieldnames, ["cost_usd_per_1k", "cost", "cost_usd_per_1k_tokens"])
            latency_col = args.latency or _pick(
                reader.fieldnames, ["latency_s", "latency_ms", "latency"], required=False)
            rows = list(reader)
        ranked = rank_rows(rows, name_col, accuracy_col, cost_col, latency_col,
                           args.w_accuracy, args.w_cost, args.w_latency)
    except (OSError, RankError) as exc:
        print(f"cost_quality_rank: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(ranked, indent=2))
    else:
        for rank, row in enumerate(ranked, start=1):
            print(f"{rank}. {row['name']}: utility={row['utility']:.4f} "
                  f"accuracy={row['accuracy']:.4f} cost={row['cost']} "
                  f"latency={row['latency']} ratio={row['cost_quality_ratio']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
