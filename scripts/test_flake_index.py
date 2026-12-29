#!/usr/bin/env python3
"""Per-test retry/flake scores over junit-style JSONL run histories.

Input JSONL, one record per attempt:
  {"testcase": str (fallbacks: "name", "test", "id"),
   "status": "passed"|"failed"|"error"|"skipped" (fallbacks: "result";
   aliases: pass/fail, failure, error)}

Per test case (file order preserved for flip counting):
  runs, passes, fails (failed+error), skips,
  pass_rate = passes / (passes + fails) (None when no decisive runs),
  flake_score = 2*min(passes, fails) / (passes + fails) — 0.0 stable,
  1.0 perfectly split; None when no decisive runs,
  flips = adjacent decisive-status changes in file order,
  flaky = both passes and fails present and runs >= --min-runs (default 3).
Aggregate: total, unique tests, n_flaky, mean/max flake_score over tests
with a score. Exit 1 on missing file; exit 2 when --fail-on-flaky and
any test is flaky; else 0.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "continuous/test-flake-index/v1"
_STATUS_ALIASES = {
    "passed": "passed", "pass": "passed", "ok": "passed",
    "failed": "failed", "fail": "failed", "failure": "failed",
    "error": "failed", "skipped": "skipped", "skip": "skipped",
    "ignored": "skipped",
}


def _name(record: dict) -> str | None:
    for key in ("testcase", "name", "test", "id"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return None


def _status(record: dict) -> str | None:
    for key in ("status", "result"):
        value = record.get(key)
        if isinstance(value, str) and value.lower() in _STATUS_ALIASES:
            return _STATUS_ALIASES[value.lower()]
    return None


def score(records: list[dict], min_runs: int = 3) -> dict:
    histories: dict[str, list[str]] = {}
    usable = 0
    for record in records:
        name, status = _name(record), _status(record)
        if name is None or status is None:
            continue
        usable += 1
        histories.setdefault(name, []).append(status)
    per_test = {}
    for name, statuses in histories.items():
        passes = statuses.count("passed")
        fails = statuses.count("failed")
        decisive = passes + fails
        flips = sum(1 for a, b in zip(statuses, statuses[1:])
                    if a in ("passed", "failed") and b in ("passed", "failed") and a != b)
        per_test[name] = {
            "runs": len(statuses),
            "passes": passes,
            "fails": fails,
            "skips": statuses.count("skipped"),
            "pass_rate": (passes / decisive) if decisive else None,
            "flake_score": (2 * min(passes, fails) / decisive) if decisive else None,
            "flips": flips,
            "flaky": bool(passes and fails and len(statuses) >= min_runs),
        }
    ordered = sorted(per_test.items(),
                     key=lambda kv: (-(kv[1]["flake_score"] or 0.0), kv[0]))
    scores = [s["flake_score"] for s in per_test.values() if s["flake_score"] is not None]
    return {
        "schema": SCHEMA,
        "total": len(records),
        "usable": usable,
        "skipped": len(records) - usable,
        "unique_tests": len(per_test),
        "n_flaky": sum(1 for s in per_test.values() if s["flaky"]),
        "mean_flake_score": (sum(scores) / len(scores)) if scores else None,
        "max_flake_score": max(scores) if scores else None,
        "min_runs": min_runs,
        "per_test": dict(ordered),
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
    p = argparse.ArgumentParser(description="Per-test flake scores from junit-style JSONL")
    p.add_argument("--input", required=True, help="run history JSONL")
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.add_argument("--min-runs", type=int, default=3)
    p.add_argument("--fail-on-flaky", action="store_true")
    args = p.parse_args(argv)
    path = Path(args.input)
    if not path.is_file():
        print(f"missing file: {path}", file=sys.stderr)
        return 1
    result = score(load_records(path), min_runs=args.min_runs)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"total: {result['total']}  usable: {result['usable']}  skipped: {result['skipped']}")
        print(f"unique_tests: {result['unique_tests']}  n_flaky: {result['n_flaky']}")
        for key in ("mean_flake_score", "max_flake_score"):
            v = result[key]
            print(f"{key}: {v:.4f}" if v is not None else f"{key}: None")
        for name, s in result["per_test"].items():
            print(f"  {name}: runs={s['runs']} pass_rate="
                  f"{s['pass_rate']:.4f}" if s["pass_rate"] is not None
                  else f"  {name}: runs={s['runs']} pass_rate=None")
    if args.fail_on_flaky and result["n_flaky"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
