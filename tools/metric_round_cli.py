#!/usr/bin/env python3
"""Benchmark decimal-rounding parity audit (stdlib only).

Leaderboard JSON tables (``{tables: [...]}`` / bare table list / a single
``{rows: [...]}`` table) -> every sibling row must report a metric column
at the same number of decimal places. Floats are parsed as ``Decimal`` so
``0.90`` keeps precision 2 (plain ``json`` would collapse it to ``0.9``);
numeric strings (``"94.0%"``, ``"42 ms"``) are measured from their text.
Flags precision mismatches against the column's modal precision, missing
cells, non-numeric cells, duplicate/missing row ids, and strict L3
air-gap leaks. ``--expected-decimals N`` enforces one precision for all
metric columns instead of the modal one. Exit 0/1/2, --json/--out.
"""
import argparse
import json
import re
import sys
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

SCHEMA = "l3-portfolio/metric-round/v1"
_ID_KEYS = ("id", "name", "model", "system", "entry")
_NUM_RE = re.compile(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+))\s*(?:%|[A-Za-z/]*\s*)$")


class InputError(ValueError):
    pass


def _precision(value):
    """Decimal places for a numeric cell, or None if not numeric."""
    if isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return max(0, -value.as_tuple().exponent)
    if isinstance(value, int):
        return 0
    if isinstance(value, float):
        return _precision(repr(value))
    if isinstance(value, str):
        match = _NUM_RE.match(value)
        if not match:
            return None
        number = match.group(1)
        return len(number.split(".", 1)[1]) if "." in number else 0
    return None


def _is_numeric(value):
    if isinstance(value, (Decimal, int, float)) and not isinstance(value, bool):
        return True
    return isinstance(value, str) and bool(_NUM_RE.match(value))


def _extract_tables(data):
    if isinstance(data, dict):
        tables = next((data[k] for k in ("tables", "leaderboards", "boards")
                       if isinstance(data.get(k), list)), None)
        if tables is not None:
            return tables
        if isinstance(data.get("rows"), list):
            return [data]
        return None
    if isinstance(data, list):
        if data and all(isinstance(t, dict) and isinstance(t.get("rows"), list)
                        for t in data):
            return data
        if data and all(isinstance(r, dict) for r in data):
            return [{"rows": data}]
        return data
    return None


def audit_tables(data, expected_decimals=None):
    if expected_decimals is not None and (not isinstance(expected_decimals, int)
                                          or isinstance(expected_decimals, bool)
                                          or not 0 <= expected_decimals <= 6):
        raise InputError("--expected-decimals must be an integer 0..6")
    tables = _extract_tables(data)
    if not tables:
        raise InputError("input must be {tables: [...]} or a table/row list")
    rows_out, total_rows = [], 0
    for t_index, table in enumerate(tables, 1):
        if not isinstance(table, dict) or not isinstance(table.get("rows"), list):
            raise InputError(f"table {t_index}: object with rows list required")
        rows = table["rows"]
        if not rows:
            raise InputError(f"table {t_index}: rows must not be empty")
        table_id = table.get("id") or table.get("name") or f"table-{t_index}"
        if not isinstance(table_id, str) or not table_id.strip():
            raise InputError(f"table {t_index}: non-empty id/name required")
        total_rows += len(rows)
        issues, seen_ids = [], set()
        for r_index, row in enumerate(rows, 1):
            if not isinstance(row, dict):
                raise InputError(f"table {table_id}: row {r_index}: object required")
            row_id = next((row[k] for k in _ID_KEYS if isinstance(row.get(k), str)
                           and row[k].strip()), None)
            if row_id is None:
                issues.append({"kind": "missing_id", "row": r_index,
                               "detail": "no non-empty id/name/model/system/entry"})
            elif row_id.strip() in seen_ids:
                issues.append({"kind": "duplicate_id", "row": row_id.strip(),
                               "detail": f"duplicate row id {row_id.strip()!r}"})
            else:
                seen_ids.add(row_id.strip())
            for key in _ID_KEYS:
                if isinstance(row.get(key), str) and re.search(r"\bL2\b|GlassThorn", row[key], re.I):
                    issues.append({"kind": "air_gap", "row": row_id or r_index,
                                   "detail": f"{key} breaks the strict L3 air-gap"})
        columns = sorted({k for row in rows if isinstance(row, dict) for k in row}
                         - set(_ID_KEYS))
        column_info = {}
        for column in columns:
            present = [(row, _precision(row.get(column)))
                       for row in rows if isinstance(row, dict) and column in row]
            if not present or not any(_is_numeric(row.get(column)) for row, _ in present):
                continue  # purely textual column, not a metric
            precisions = [p for _, p in present if p is not None]
            expected = expected_decimals
            if expected is None:
                expected = Counter(precisions).most_common(1)[0][0] if precisions else 0
            column_info[column] = {"expected_decimals": expected,
                                   "precisions": sorted(set(precisions))}
            for row, precision in present:
                row_id = next((row[k] for k in _ID_KEYS if isinstance(row.get(k), str)
                               and row[k].strip()), None) or "?"
                if precision is None:
                    issues.append({"kind": "non_numeric", "row": row_id,
                                   "column": column,
                                   "detail": f"{column} value {row.get(column)!r} is not numeric"})
                elif precision != expected:
                    issues.append({"kind": "precision_mismatch", "row": row_id,
                                   "column": column,
                                   "detail": f"{column} has {precision} decimal(s), "
                                             f"expected {expected}"})
            for row in rows:
                if isinstance(row, dict) and column not in row:
                    row_id = next((row[k] for k in _ID_KEYS if isinstance(row.get(k), str)
                                   and row[k].strip()), None) or "?"
                    issues.append({"kind": "missing_metric", "row": row_id,
                                   "column": column, "detail": f"{column} missing"})
        rows_out.append({"id": table_id.strip(), "rows": len(rows),
                         "ok": not issues, "issues": issues,
                         "columns": column_info})
    summary = {"schema": SCHEMA, "tables": len(rows_out), "rows": total_rows,
               "pass": sum(r["ok"] for r in rows_out),
               "fail": sum(not r["ok"] for r in rows_out),
               "findings": sum(len(r["issues"]) for r in rows_out)}
    return rows_out, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="leaderboard JSON file, or - for stdin")
    ap.add_argument("--expected-decimals", type=int, default=None,
                    help="enforce this precision for all metric columns (0..6)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows, summary = audit_tables(json.loads(text, parse_float=Decimal),
                                     args.expected_decimals)
    except (InputError, OSError, json.JSONDecodeError, InvalidOperation) as exc:
        print(f"metric_round: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"results": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['id']}: {'PASS' if r['ok'] else 'FAIL'} "
                 f"({r['rows']} rows, {len(r['issues'])} findings)"
                 for r in rows]
        lines.append(f"{summary['pass']}/{summary['tables']} tables pass, "
                     f"{summary['findings']} findings")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
