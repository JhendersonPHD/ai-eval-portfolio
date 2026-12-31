#!/usr/bin/env python3
"""Eval rubric balance audit: difficulty skew + negative-control coverage.

Input JSONL, one record per eval task:
  {"id": str, "difficulty": "easy"|"medium"|"hard" (alias: "level"),
   "control": "negative"|"positive"|"neutral" (aliases: "control_type",
   or boolean "is_negative": true => negative, false => positive)}

Records missing a valid difficulty or control kind are skipped (counted).
Metrics (stdlib only): total/usable/skipped, difficulty_counts (all three
levels always present), control_counts, negative_share (negatives/usable),
difficulty_imbalance = max level share - min level share (missing level
counts as 0), missing_negative (n_negative < --min-negative, default 1),
skewed (imbalance >= --skew-threshold, default 0.50), balanced (neither
flag). Exit 1 on missing file; exit 2 when --fail-on-issue and not
balanced; else 0.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "continuous/rubric-balance/v1"
_LEVELS = ("easy", "medium", "hard")
_KINDS = ("negative", "positive", "neutral")


def _difficulty(record: dict) -> str | None:
    for key in ("difficulty", "level"):
        value = record.get(key)
        if isinstance(value, str) and value.lower() in _LEVELS:
            return value.lower()
    return None


def _control(record: dict) -> str | None:
    for key in ("control", "control_type", "kind"):
        value = record.get(key)
        if isinstance(value, str) and value.lower() in _KINDS:
            return value.lower()
    if isinstance(record.get("is_negative"), bool):
        return "negative" if record["is_negative"] else "positive"
    return None


def score(records: list[dict], min_negative: int = 1,
          skew_threshold: float = 0.50) -> dict:
    difficulty_counts = {level: 0 for level in _LEVELS}
    control_counts = {kind: 0 for kind in _KINDS}
    usable = 0
    for record in records:
        difficulty, control = _difficulty(record), _control(record)
        if difficulty is None or control is None:
            continue
        usable += 1
        difficulty_counts[difficulty] += 1
        control_counts[control] += 1
    shares = [(difficulty_counts[level] / usable) if usable else 0.0
              for level in _LEVELS]
    imbalance = (max(shares) - min(shares)) if usable else 0.0
    missing_negative = control_counts["negative"] < min_negative
    skewed = imbalance >= skew_threshold
    return {
        "schema": SCHEMA,
        "total": len(records),
        "usable": usable,
        "skipped": len(records) - usable,
        "difficulty_counts": difficulty_counts,
        "control_counts": control_counts,
        "negative_share": (control_counts["negative"] / usable) if usable else 0.0,
        "difficulty_imbalance": imbalance,
        "missing_negative": missing_negative,
        "skewed": skewed,
        "balanced": not missing_negative and not skewed,
        "min_negative": min_negative,
        "skew_threshold": skew_threshold,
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
    p = argparse.ArgumentParser(description="Audit eval suite difficulty skew and negative controls")
    p.add_argument("--input", required=True, help="eval task suite JSONL")
    p.add_argument("--json", action="store_true")
    p.add_argument("--min-negative", type=int, default=1)
    p.add_argument("--skew-threshold", type=float, default=0.50)
    p.add_argument("--fail-on-issue", action="store_true")
    args = p.parse_args(argv)
    path = Path(args.input)
    if not path.is_file():
        print(f"missing file: {path}", file=sys.stderr)
        return 1
    result = score(load_records(path), min_negative=args.min_negative,
                   skew_threshold=args.skew_threshold)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"total: {result['total']}  usable: {result['usable']}  skipped: {result['skipped']}")
        print(f"difficulty_counts: {result['difficulty_counts']}")
        print(f"control_counts: {result['control_counts']}")
        print(f"negative_share: {result['negative_share']:.4f}  "
              f"difficulty_imbalance: {result['difficulty_imbalance']:.4f}")
        print(f"missing_negative: {str(result['missing_negative']).lower()}  "
              f"skewed: {str(result['skewed']).lower()}  "
              f"balanced: {str(result['balanced']).lower()}")
    if args.fail_on_issue and not result["balanced"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
