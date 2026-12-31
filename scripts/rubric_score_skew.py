#!/usr/bin/env python3
"""Rubric score-distribution skewness and ceiling/floor saturation.

Input JSONL, one record per scored response:
  {"id": str, "score": number, "rubric": str (optional)}

Score fallbacks: "rubric_score", "value". Non-numeric (incl. bool) or
missing scores are skipped (counted). Bounds default to [0, 1];
override with --min/--max for other rubric scales.

Aggregate + per-rubric stats (stdlib only):
  mean, median, population std, moment skewness m3/m2^1.5
  (None when n < 3 or std == 0), ceiling_rate (score == max),
  floor_rate (score == min), saturation_flag (either rate >=
  --saturation-threshold, default 0.20). Exit 1 on missing file;
  exit 2 when --fail-on-saturation and saturation_flag; else 0.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

SCHEMA = "continuous/rubric-score-skew/v1"


def _score(record: dict) -> float | None:
    for key in ("score", "rubric_score", "value"):
        value = record.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    return None


def _stats(scores: list[float], lo: float, hi: float,
           saturation_threshold: float) -> dict:
    n = len(scores)
    if n == 0:
        return {"n": 0, "mean": None, "median": None, "std": None,
                "skewness": None, "ceiling_rate": 0.0, "floor_rate": 0.0,
                "saturation_flag": False}
    ordered = sorted(scores)
    mean = sum(scores) / n
    median = (ordered[n // 2] if n % 2 else
              (ordered[n // 2 - 1] + ordered[n // 2]) / 2.0)
    var = sum((x - mean) ** 2 for x in scores) / n
    std = math.sqrt(var)
    skewness = None
    if n >= 3 and std > 0:
        skewness = (sum((x - mean) ** 3 for x in scores) / n) / std ** 3
    ceiling_rate = sum(1 for x in scores if x == hi) / n
    floor_rate = sum(1 for x in scores if x == lo) / n
    return {
        "n": n, "mean": mean, "median": median, "std": std,
        "skewness": skewness, "ceiling_rate": ceiling_rate,
        "floor_rate": floor_rate,
        "saturation_flag": bool(ceiling_rate >= saturation_threshold
                                or floor_rate >= saturation_threshold),
    }


def score(records: list[dict], lo: float = 0.0, hi: float = 1.0,
          saturation_threshold: float = 0.20) -> dict:
    usable: list[tuple[float, str | None]] = []
    for record in records:
        value = _score(record)
        if value is not None:
            rubric = record.get("rubric") or record.get("criterion")
            usable.append((value, str(rubric) if rubric else None))
    by_rubric: dict[str, list[float]] = {}
    for value, rubric in usable:
        if rubric:
            by_rubric.setdefault(rubric, []).append(value)
    return {
        "schema": SCHEMA,
        "total": len(records),
        "usable": len(usable),
        "skipped": len(records) - len(usable),
        "min": lo, "max": hi,
        "saturation_threshold": saturation_threshold,
        **_stats([v for v, _ in usable], lo, hi, saturation_threshold),
        "per_rubric": {
            name: _stats(vals, lo, hi, saturation_threshold)
            for name, vals in sorted(by_rubric.items())
        },
    }


def load_records(path: Path) -> list[dict]:
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict):
            records.append(record)
    return records


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Rubric score skewness and saturation")
    p.add_argument("--input", required=True, help="scored benchmark JSONL")
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.add_argument("--min", type=float, default=0.0, help="rubric floor (default 0)")
    p.add_argument("--max", type=float, default=1.0, help="rubric ceiling (default 1)")
    p.add_argument("--saturation-threshold", type=float, default=0.20)
    p.add_argument("--fail-on-saturation", action="store_true")
    args = p.parse_args(argv)
    path = Path(args.input)
    if not path.is_file():
        print(f"missing file: {path}", file=sys.stderr)
        return 1
    result = score(load_records(path), lo=args.min, hi=args.max,
                   saturation_threshold=args.saturation_threshold)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"total: {result['total']}  usable: {result['usable']}  skipped: {result['skipped']}")
        for key in ("mean", "median", "std", "skewness"):
            v = result[key]
            print(f"{key}: {v:.4f}" if v is not None else f"{key}: None")
        print(f"ceiling_rate: {result['ceiling_rate']:.4f}  floor_rate: {result['floor_rate']:.4f}")
        print(f"saturation_flag: {str(result['saturation_flag']).lower()}")
        for name, stats in result["per_rubric"].items():
            print(f"  rubric {name}: n={stats['n']} mean={stats['mean']:.4f} "
                  f"skewness={stats['skewness']:.4f}" if stats["skewness"] is not None
                  else f"  rubric {name}: n={stats['n']} mean={stats['mean']:.4f} skewness=None")
    if args.fail_on_saturation and result["saturation_flag"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
