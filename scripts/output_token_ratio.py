#!/usr/bin/env python3
"""Completion-to-prompt token ratio by category over eval-run JSONL logs.

Input JSONL, one record per run:
  {"id": str, "category": str (fallbacks: "task", "type"),
   "prompt_tokens": int (fallbacks: "input_tokens", "prompt_len"),
   "completion_tokens": int (fallbacks: "output_tokens", "completion_len")}

When token fields are absent, word counts of "prompt"/"completion" text
are used as estimates. Records missing both sides are skipped (counted);
prompt == 0 gives ratio None (counted as zero_prompt, excluded from
mean/median ratio but included in token totals).

Per category + aggregate (stdlib only):
  n, usable, mean_ratio (mean of per-record ratios), median_ratio,
  aggregate_ratio (pooled total_completion / total_prompt),
  mean_prompt_tokens, mean_completion_tokens, flagged (n >= --min-n
  and mean_ratio >= --flag-threshold; defaults 3 / 2.0).
Exit 1 on missing file; exit 2 when --fail-on-flag and any category
flagged; else 0.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "continuous/output-token-ratio/v1"


def _int_field(record: dict, keys: tuple[str, ...]) -> int | None:
    for key in keys:
        value = record.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
    return None


def _word_count(record: dict, key: str) -> int | None:
    value = record.get(key)
    return len(value.split()) if isinstance(value, str) else None


def _tokens(record: dict, side: str) -> int | None:
    if side == "prompt":
        value = _int_field(record, ("prompt_tokens", "input_tokens", "prompt_len"))
        return value if value is not None else _word_count(record, "prompt")
    value = _int_field(record, ("completion_tokens", "output_tokens", "completion_len"))
    return value if value is not None else _word_count(record, "completion")


def _category(record: dict) -> str:
    for key in ("category", "task", "type"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return "uncategorized"


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    n = len(ordered)
    return ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2.0


def _stats(rows: list[tuple[int, int]], min_n: int, flag_threshold: float) -> dict:
    ratios = [c / p for p, c in rows if p > 0]
    total_p = sum(p for p, _ in rows)
    total_c = sum(c for _, c in rows)
    mean_ratio = sum(ratios) / len(ratios) if ratios else None
    return {
        "n": len(rows),
        "n_ratios": len(ratios),
        "zero_prompt": len(rows) - len(ratios),
        "mean_ratio": mean_ratio,
        "median_ratio": _median(ratios),
        "aggregate_ratio": (total_c / total_p) if total_p else None,
        "mean_prompt_tokens": (total_p / len(rows)) if rows else None,
        "mean_completion_tokens": (total_c / len(rows)) if rows else None,
        "flagged": bool(len(rows) >= min_n and mean_ratio is not None
                        and mean_ratio >= flag_threshold),
    }


def score(records: list[dict], min_n: int = 3, flag_threshold: float = 2.0) -> dict:
    by_category: dict[str, list[tuple[int, int]]] = {}
    usable = 0
    for record in records:
        prompt = _tokens(record, "prompt")
        completion = _tokens(record, "completion")
        if prompt is None or completion is None:
            continue
        usable += 1
        by_category.setdefault(_category(record), []).append((prompt, completion))
    all_rows = [row for rows in by_category.values() for row in rows]
    return {
        "schema": SCHEMA,
        "total": len(records),
        "usable": usable,
        "skipped": len(records) - usable,
        "min_n": min_n,
        "flag_threshold": flag_threshold,
        **_stats(all_rows, min_n, flag_threshold),
        "per_category": {
            name: _stats(rows, min_n, flag_threshold)
            for name, rows in sorted(by_category.items())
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
            pass
        if isinstance(record, dict):
            records.append(record)
    return records


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Completion-to-prompt token ratio by category")
    p.add_argument("--input", required=True, help="eval run JSONL logs")
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.add_argument("--min-n", type=int, default=3)
    p.add_argument("--flag-threshold", type=float, default=2.0)
    p.add_argument("--fail-on-flag", action="store_true")
    args = p.parse_args(argv)
    path = Path(args.input)
    if not path.is_file():
        print(f"missing file: {path}", file=sys.stderr)
        return 1
    result = score(load_records(path), min_n=args.min_n,
                   flag_threshold=args.flag_threshold)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"total: {result['total']}  usable: {result['usable']}  skipped: {result['skipped']}")
        for key in ("mean_ratio", "median_ratio", "aggregate_ratio",
                    "mean_prompt_tokens", "mean_completion_tokens"):
            v = result[key]
            print(f"{key}: {v:.4f}" if v is not None else f"{key}: None")
        print(f"flagged: {str(result['flagged']).lower()}")
        for name, stats in result["per_category"].items():
            print(f"  category {name}: n={stats['n']} mean_ratio="
                  f"{stats['mean_ratio']:.4f}" if stats["mean_ratio"] is not None
                  else f"  category {name}: n={stats['n']} mean_ratio=None")
    if args.fail_on_flag and any(s["flagged"] for s in result["per_category"].values()):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
