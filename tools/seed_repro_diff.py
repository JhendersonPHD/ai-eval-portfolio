#!/usr/bin/env python3
"""Run-to-run diff for JSONL eval outputs, with float tolerances (stdlib).

Compares two JSONL files row-by-row, keyed by ``--key`` (default
``item_id``; rows lacking the key fall back to their line index).
Numeric fields compare with ``math.isclose`` (``--abs-tol`` /
``--rel-tol``); other scalars compare exactly; nested values compare
by equality. Fields present in only one file, rows present in only
one file, and duplicate keys are reported. Output is deterministic:
keys and fields are sorted, and per-field max absolute diff is
reported for numeric fields.

Usage:
    python3 tools/seed_repro_diff.py RUN_A.jsonl RUN_B.jsonl
        [--key item_id] [--fields score,verdict] [--ignore latency_s]
        [--abs-tol 1e-6] [--rel-tol 1e-6] [--json]
Exit 0 identical within tolerance, 1 differences, 2 bad input.
"""
import argparse
import json
import math
import sys
from pathlib import Path


class DiffError(ValueError):
    """Bad input: unparseable JSONL, duplicate key, empty file."""


def load_jsonl(path, key="item_id"):
    """Return {key_value: row} preserving nothing but sorted access later.

    Rows without ``key`` are keyed by ``__line_<n>`` (1-based). Duplicate
    keys raise DiffError. Blank lines are skipped.
    """
    rows = {}
    for lineno, line in enumerate(Path(path).read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DiffError(f"{path}:{lineno}: bad JSON: {exc}") from None
        if not isinstance(row, dict):
            raise DiffError(f"{path}:{lineno}: row is not an object")
        row_key = row.get(key, f"__line_{lineno}")
        if row_key in rows:
            raise DiffError(f"{path}:{lineno}: duplicate {key}={row_key!r}")
        rows[row_key] = row
    if not rows:
        raise DiffError(f"{path}: no rows")
    return rows


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _field_status(a, b, abs_tol, rel_tol):
    """Return (status, abs_diff) for one field pair."""
    if _is_number(a) and _is_number(b):
        if a == b:
            return "same", 0.0
        diff = abs(float(a) - float(b))
        if math.isclose(float(a), float(b), rel_tol=rel_tol, abs_tol=abs_tol):
            return "within_tol", diff
        return "differ", diff
    return ("same" if a == b else "differ"), None


def diff_rows(rows_a, rows_b, fields=None, ignore=(), abs_tol=1e-9, rel_tol=1e-9):
    """Diff two keyed row dicts. Returns a deterministic report dict."""
    ignore = set(ignore)
    if fields is None:
        fields = sorted({f for row in list(rows_a.values()) + list(rows_b.values())
                         for f in row} - ignore)
    else:
        fields = [f for f in fields if f not in ignore]

    field_stats = {f: {"same": 0, "within_tol": 0, "differ": 0, "missing": 0,
                       "max_abs_diff": None} for f in fields}
    row_diffs = []
    for key in sorted(set(rows_a) | set(rows_b), key=str):
        if key not in rows_a:
            row_diffs.append({"key": key, "kind": "added"})
            continue
        if key not in rows_b:
            row_diffs.append({"key": key, "kind": "removed"})
            continue
        for field in fields:
            if field not in rows_a[key] or field not in rows_b[key]:
                field_stats[field]["missing"] += 1
                row_diffs.append({"key": key, "kind": "field", "field": field,
                                  "a": rows_a[key].get(field),
                                  "b": rows_b[key].get(field),
                                  "status": "missing"})
                continue
            status, diff = _field_status(rows_a[key][field], rows_b[key][field],
                                         abs_tol, rel_tol)
            field_stats[field][status] += 1
            if diff is not None:
                current = field_stats[field]["max_abs_diff"]
                field_stats[field]["max_abs_diff"] = diff if current is None else max(current, diff)
            if status == "differ":
                row_diffs.append({"key": key, "kind": "field", "field": field,
                                  "a": rows_a[key][field], "b": rows_b[key][field],
                                  "status": status, "abs_diff": diff})
    identical = not row_diffs
    return {"identical": identical, "rows_a": len(rows_a), "rows_b": len(rows_b),
            "fields": field_stats, "row_diffs": row_diffs}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file_a", help="first JSONL run")
    ap.add_argument("file_b", help="second JSONL run")
    ap.add_argument("--key", default="item_id", help="row key field (default item_id)")
    ap.add_argument("--fields", help="comma-separated fields to compare (default: all)")
    ap.add_argument("--ignore", action="append", default=[], metavar="FIELD",
                    help="field to skip (repeatable)")
    ap.add_argument("--abs-tol", type=float, default=1e-9)
    ap.add_argument("--rel-tol", type=float, default=1e-9)
    ap.add_argument("--json", action="store_true", help="emit JSON report")
    args = ap.parse_args(argv)
    try:
        rows_a = load_jsonl(args.file_a, args.key)
        rows_b = load_jsonl(args.file_b, args.key)
        fields = args.fields.split(",") if args.fields else None
        report = diff_rows(rows_a, rows_b, fields, args.ignore,
                           args.abs_tol, args.rel_tol)
    except (OSError, DiffError) as exc:
        print(f"seed_repro_diff: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True, default=str))
    else:
        print(f"{'IDENTICAL' if report['identical'] else 'DIFFERENT'}: "
              f"{report['rows_a']} rows vs {report['rows_b']} rows")
        for field, stats in report["fields"].items():
            print(f"  {field}: same={stats['same']} within_tol={stats['within_tol']} "
                  f"differ={stats['differ']} missing={stats['missing']} "
                  f"max_abs_diff={stats['max_abs_diff']}")
        for diff in report["row_diffs"]:
            print(f"  {diff['key']}: {diff}")
    return 0 if report["identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
