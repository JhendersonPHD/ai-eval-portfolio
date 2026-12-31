#!/usr/bin/env python3
"""Strict field-type and range checks over eval benchmark JSONL runs.

Schema (grounded in ``runs/eval-pipeline-production/raw/*.jsonl``):

* ``item_id`` str (required), ``verdict`` str (required),
  ``score`` int in [0, 100] or null, ``score_parsed`` bool,
  ``latency_s`` number >= 0, ``prompt_tokens`` / ``completion_tokens``
  int >= 0, ``accepted`` bool, ``error`` str or null, and
  ``class`` / ``framing`` / ``prompt_id`` str.

Booleans are never accepted as ints (JSON ``true`` is not ``1``).
``--strict`` also rejects unknown fields. ``--generate N --seed S``
prints N valid synthetic records (deterministic) for smoke tests.

Usage: python3 tools/eval_schema_check.py --input FILE.jsonl [...]
        [--root DIR] [--strict] [--json]
Exit 0 clean, 1 issues, 2 bad input.
"""
import argparse
import json
import random
import sys
from pathlib import Path

# field -> (kind, nullable, min, max); kind in str/int/number/bool
SCHEMA = {
    "item_id": ("str", False, None, None),
    "verdict": ("str", False, None, None),
    "score": ("int", True, 0, 100),
    "score_parsed": ("bool", False, None, None),
    "latency_s": ("number", False, 0.0, None),
    "prompt_tokens": ("int", False, 0, None),
    "completion_tokens": ("int", False, 0, None),
    "accepted": ("bool", False, None, None),
    "error": ("str", True, None, None),
    "class": ("str", False, None, None),
    "framing": ("str", False, None, None),
    "prompt_id": ("str", False, None, None),
}
REQUIRED = tuple(SCHEMA)


def _type_ok(value, kind):
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, str)


def check_record(record, strict=False):
    """Return issue strings for one parsed JSON value."""
    if not isinstance(record, dict):
        return [f"record is not an object: {record!r}"]
    issues = []
    for field, (kind, nullable, lo, hi) in SCHEMA.items():
        if field not in record:
            issues.append(f"missing required field {field!r}")
            continue
        value = record[field]
        if value is None:
            if not nullable:
                issues.append(f"{field} must be {kind}, got null")
            continue
        if not _type_ok(value, kind):
            issues.append(f"{field} must be {kind}, got {value!r}")
            continue
        if lo is not None and value < lo:
            issues.append(f"{field} {value} below minimum {lo}")
        if hi is not None and value > hi:
            issues.append(f"{field} {value} above maximum {hi}")
    if strict:
        for field in sorted(set(record) - set(SCHEMA)):
            issues.append(f"unknown field {field!r}")
    return issues


def validate_text(text, strict=False):
    """Return (record_count, issues) for one JSONL document."""
    count, issues = 0, []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            issues.append(f"line {lineno}: invalid JSON ({exc.msg})")
            continue
        count += 1
        issues.extend(f"line {lineno}: {issue}"
                      for issue in check_record(record, strict))
    return count, issues


def generate(n, seed=0):
    """Return N valid synthetic records (deterministic)."""
    rng = random.Random(seed)
    records = []
    for i in range(n):
        score = rng.choice([None, rng.randint(0, 100)])
        records.append({
            "item_id": f"synth_{i:04d}",
            "verdict": rng.choice(["SAME", "DIFFERENT"]),
            "score": score,
            "score_parsed": score is not None,
            "latency_s": round(rng.uniform(0.1, 15.0), 3),
            "prompt_tokens": rng.randint(0, 5000),
            "completion_tokens": rng.randint(0, 500),
            "accepted": rng.random() < 0.5,
            "error": None,
            "class": rng.choice(["positive", "negative"]),
            "framing": "render",
            "prompt_id": "synthetic",
        })
    return records


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", type=Path, action="append", default=[],
                    help="JSONL file to check (repeatable)")
    ap.add_argument("--root", type=Path, action="append", default=[],
                    help="directory scanned recursively for *.jsonl")
    ap.add_argument("--strict", action="store_true",
                    help="also reject unknown fields")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--generate", type=int, default=0,
                    help="print N synthetic valid records and exit")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)
    if args.generate:
        for record in generate(args.generate, args.seed):
            print(json.dumps(record))
        return 0
    files = list(args.input)
    for root in args.root:
        files.extend(sorted(root.rglob("*.jsonl")))
    if not files:
        ap.error("give --input FILE or --root DIR (or --generate N)")
    for path in files:
        if not path.is_file():
            print(f"error: not a file: {path}", file=sys.stderr)
            return 2
    rows, issues, total = [], [], 0
    for path in files:
        count, file_issues = validate_text(
            path.read_text(encoding="utf-8"), args.strict)
        total += count
        if file_issues:
            rows.append({"file": str(path), "records": count,
                         "issues": file_issues})
            issues.extend(f"{path}: {issue}" for issue in file_issues)
    if args.json:
        print(json.dumps({"records": total, "files_with_issues": len(rows),
                          "issues": issues, "rows": rows}, indent=2))
    elif issues:
        for issue in issues:
            print(issue)
        print(f"checked {total} record(s) in {len(files)} file(s), "
              f"{len(issues)} issues")
    else:
        print(f"checked {total} record(s) in {len(files)} file(s), 0 issues")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
