#!/usr/bin/env python3
"""Category pass-rate delta table: baseline vs candidate eval JSONL.

Each input JSONL, one record per evaluated item:
  {"category": str (aliases: "task", "type"),
   "passed": bool/0/1 (aliases: "correct", "ok", or "status": pass/fail)}

Per category (union of both runs): baseline_n, candidate_n,
baseline_pass_rate, candidate_pass_rate, delta (candidate - baseline,
in percentage points), flag: regression (delta <= -threshold),
improvement (delta >= +threshold), stable, or only-baseline /
only-candidate when one side is absent. Flags require both n >=
--min-n (defaults threshold 0.05, min_n 1). Overall row aggregates all
categories. Default output is a Markdown table; --json emits structured
data. Exit 1 on missing file; exit 2 when --fail-on-regression and any
category is a regression; else 0.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "continuous/category-pass-delta/v1"


def _category(record: dict) -> str:
    for key in ("category", "task", "type"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return "uncategorized"


def _passed(record: dict) -> bool | None:
    for key in ("passed", "correct", "ok"):
        value = record.get(key)
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)) and value in (0, 1):
            return bool(value)
    status = record.get("status")
    if isinstance(status, str):
        if status.lower() in ("pass", "passed", "true", "1"):
            return True
        if status.lower() in ("fail", "failed", "false", "0"):
            return False
    return None


def _rates(records: list[dict]) -> tuple[int, float | None]:
    outcomes = [p for p in (_passed(r) for r in records) if p is not None]
    return len(outcomes), (sum(outcomes) / len(outcomes) if outcomes else None)


def compare(baseline: list[dict], candidate: list[dict],
            threshold: float = 0.05, min_n: int = 1) -> dict:
    def by_category(records: list[dict]) -> dict[str, list[dict]]:
        grouped: dict[str, list[dict]] = {}
        for record in records:
            if _passed(record) is not None:
                grouped.setdefault(_category(record), []).append(record)
        return grouped

    base, cand = by_category(baseline), by_category(candidate)
    rows = []
    for name in sorted(set(base) | set(cand)):
        b_n, b_rate = _rates(base.get(name, []))
        c_n, c_rate = _rates(cand.get(name, []))
        if b_rate is None or c_rate is None:
            delta, flag = None, ("only-candidate" if b_rate is None else "only-baseline")
        else:
            delta = c_rate - b_rate
            if b_n >= min_n and c_n >= min_n and delta <= -threshold:
                flag = "regression"
            elif b_n >= min_n and c_n >= min_n and delta >= threshold:
                flag = "improvement"
            else:
                flag = "stable"
        rows.append({"category": name, "baseline_n": b_n, "candidate_n": c_n,
                     "baseline_pass_rate": b_rate, "candidate_pass_rate": c_rate,
                     "delta": delta, "flag": flag})
    b_n, b_rate = _rates([r for r in baseline if _passed(r) is not None])
    c_n, c_rate = _rates([r for r in candidate if _passed(r) is not None])
    rows.append({"category": "OVERALL", "baseline_n": b_n, "candidate_n": c_n,
                 "baseline_pass_rate": b_rate, "candidate_pass_rate": c_rate,
                 "delta": (c_rate - b_rate) if b_rate is not None and c_rate is not None else None,
                 "flag": "overall"})
    return {"schema": SCHEMA, "threshold": threshold, "min_n": min_n,
            "baseline_total": len(baseline), "candidate_total": len(candidate),
            "rows": rows}


def render_markdown(result: dict) -> str:
    def fmt(value: float | None, pct: bool = False) -> str:
        if value is None:
            return "—"
        return f"{value * 100:+.1f}%" if pct else f"{value:.4f}"

    lines = [
        "| Category | Baseline n | Candidate n | Baseline pass rate | Candidate pass rate | Delta | Flag |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in result["rows"]:
        lines.append(
            f"| {row['category']} | {row['baseline_n']} | {row['candidate_n']} | "
            f"{fmt(row['baseline_pass_rate'])} | {fmt(row['candidate_pass_rate'])} | "
            f"{fmt(row['delta'], pct=True)} | {row['flag']} |")
    return "\n".join(lines) + "\n"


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
    p = argparse.ArgumentParser(description="Category pass-rate delta table (baseline vs candidate)")
    p.add_argument("--baseline", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--json", action="store_true")
    p.add_argument("--threshold", type=float, default=0.05)
    p.add_argument("--min-n", type=int, default=1)
    p.add_argument("--fail-on-regression", action="store_true")
    args = p.parse_args(argv)
    for path in (args.baseline, args.candidate):
        if not Path(path).is_file():
            print(f"missing file: {path}", file=sys.stderr)
            return 1
    result = compare(load_records(Path(args.baseline)),
                     load_records(Path(args.candidate)),
                     threshold=args.threshold, min_n=args.min_n)
    print(json.dumps(result, indent=2) if args.json else render_markdown(result), end="")
    if args.json:
        print()
    if args.fail_on_regression and any(r["flag"] == "regression" for r in result["rows"]):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
