#!/usr/bin/env python3
"""Benchmark table unit normalization checker (stdlib only).

Input: ``{"tables": [...]}`` (or a bare list, or one ``{"columns",
"rows"}`` table) where columns are ``{"name", "unit"?}`` and cells are
numbers, ``"94%"`` / ``"42 ms"`` / ``"1.2 s"`` strings, or
``{"value": ..., "unit": ...}``. Units canonicalize to fraction (0-1),
percent (0-100), seconds, or count; milliseconds convert to seconds
and percents to fractions. A comparable column mixing families (raw
fractions with percentages, ms with seconds) fails, as do suffixes
disagreeing with the declared column unit, out-of-range fractions /
percents, and negative times. Strict L3 only. Exit 0/1/2, --json/--out.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/bench-unit-norm/v1"
_CELL_RE = re.compile(r"^(-?\d+(?:\.\d+)?)\s*([A-Za-z%]*)$")
_UNIT_FAMILY = {
    "%": "percent", "percent": "percent", "pct": "percent",
    "fraction": "fraction", "ratio": "fraction", "proportion": "fraction",
    "ms": "seconds", "millisecond": "seconds", "milliseconds": "seconds",
    "s": "seconds", "sec": "seconds", "second": "seconds", "seconds": "seconds",
    "count": "count", "counts": "count", "token": "count", "tokens": "count",
    "": "bare",
}
_CANONICAL_UNIT = {"fraction": "fraction", "percent": "fraction",
                   "seconds": "seconds", "count": "count", "bare": "number"}


class InputError(ValueError):
    pass


def _family(unit, where):
    if not isinstance(unit, str):
        raise InputError(f"{where}: unit must be a string, got {unit!r}")
    family = _UNIT_FAMILY.get(unit.strip().lower())
    if family is None:
        raise InputError(f"{where}: unknown unit {unit!r}")
    return family


def parse_cell(cell, where):
    """Return (numeric value, family) for a cell, or raise InputError."""
    if isinstance(cell, dict):
        if "value" not in cell:
            raise InputError(f"{where}: cell object needs value")
        value, unit = cell["value"], cell.get("unit", "")
        if isinstance(value, str):
            match = _CELL_RE.match(value.strip())
            if not match:
                raise InputError(f"{where}: bad numeric string {value!r}")
            value, unit = float(match.group(1)), unit or match.group(2)
    elif isinstance(cell, str):
        match = _CELL_RE.match(cell.strip())
        if not match:
            raise InputError(f"{where}: bad numeric string {cell!r}")
        value, unit = float(match.group(1)), match.group(2)
    elif isinstance(cell, bool) or not isinstance(cell, (int, float)):
        raise InputError(f"{where}: numeric cell required, got {cell!r}")
    else:
        value = cell
        unit = ""
    family = _family(unit, where)
    if family == "bare":
        family = "fraction" if -1 <= value <= 1 else "number"
    return float(value), family


def _normalize(value, family, unit):
    """Canonical value: fractions 0-1, times in seconds."""
    if family == "percent":
        return value / 100
    if family == "seconds" and unit.strip().lower() in ("ms", "millisecond", "milliseconds"):
        return value / 1000
    return value


def _cell_unit(cell):
    if isinstance(cell, dict):
        return cell.get("unit", "")
    if isinstance(cell, str):
        match = _CELL_RE.match(cell.strip())
        return match.group(2) if match else ""
    return ""


def audit_tables(data, require_units=False):
    """Return (rows, summary); rows are per-table audit results."""
    if isinstance(data, dict) and isinstance(data.get("tables"), list):
        tables = data["tables"]
    elif isinstance(data, dict) and isinstance(data.get("columns"), list):
        tables = [data]
    elif isinstance(data, list):
        tables = data
    else:
        raise InputError("input must be a list of tables, {tables: [...]}, or one table")
    if not tables:
        raise InputError("no tables")
    rows = []
    for ti, table in enumerate(tables, 1):
        if not isinstance(table, dict):
            raise InputError(f"table {ti}: object required")
        table_id = table.get("id") or table.get("name") or f"table-{ti}"
        if not isinstance(table_id, str) or not table_id.strip():
            raise InputError(f"table {ti}: non-empty id/name required")
        columns, rows_data = table.get("columns"), table.get("rows")
        if not isinstance(columns, list) or not columns:
            raise InputError(f"{table_id}: non-empty columns required")
        if not isinstance(rows_data, list) or not rows_data:
            raise InputError(f"{table_id}: non-empty rows required")
        issues = []
        if re.search(r"\bL2\b|GlassThorn", table_id, re.IGNORECASE):
            issues.append({"kind": "air_gap", "column": None,
                           "detail": "L2 reference breaks the strict L3 air-gap"})
        col_families, col_units, normalized_rows = {}, {}, []
        for ci, column in enumerate(columns):
            if not isinstance(column, dict) or not isinstance(column.get("name"), str) \
                    or not column["name"].strip():
                raise InputError(f"{table_id}: column {ci + 1} needs a non-empty name")
            name = column["name"].strip()
            declared = _family(column["unit"], f"{table_id}.{name}") if "unit" in column else None
            if require_units and declared is None:
                issues.append({"kind": "missing_unit", "column": name,
                               "detail": "column declares no unit"})
            if re.search(r"\bL2\b|GlassThorn", name, re.IGNORECASE):
                issues.append({"kind": "air_gap", "column": name,
                               "detail": "L2 reference breaks the strict L3 air-gap"})
            col_families[name] = set()
            col_units[name] = set()
        for ri, row in enumerate(rows_data, 1):
            if not isinstance(row, dict):
                raise InputError(f"{table_id} row {ri}: object required")
            normalized = {}
            for column in columns:
                name = column["name"].strip()
                if name not in row:
                    issues.append({"kind": "missing_cell", "column": name,
                                   "detail": f"row {ri} has no {name!r} cell"})
                where = f"{table_id} row {ri} {name}"
                value, family = parse_cell(row[name], where)
                if "unit" in column and family == "number":
                    family = _family(column["unit"], where)
                col_families[name].add(family)
                raw_unit = _cell_unit(row[name]).strip().lower()
                if raw_unit:
                    col_units[name].add(raw_unit)
                if "unit" in column and family != _family(column["unit"], where):
                    issues.append({"kind": "unit_mismatch", "column": name,
                                   "detail": f"row {ri}: {family} cell in "
                                             f"{column['unit']!r} column"})
                if family == "fraction" and not 0 <= value <= 1:
                    issues.append({"kind": "range", "column": name,
                                   "detail": f"row {ri}: fraction {value:g} outside 0-1"})
                if family == "percent" and not 0 <= value <= 100:
                    issues.append({"kind": "range", "column": name,
                                   "detail": f"row {ri}: percent {value:g} outside 0-100"})
                if family == "seconds" and value < 0:
                    issues.append({"kind": "range", "column": name,
                                   "detail": f"row {ri}: negative time {value:g}"})
                normalized[name] = _normalize(value, family, _cell_unit(row[name]))
            normalized_rows.append(normalized)
        for name, families in col_families.items():
            if len(families) > 1:
                issues.append({"kind": "mixed_units", "column": name,
                               "detail": f"column mixes {sorted(families)}"})
            if len(col_units[name]) > 1:
                issues.append({"kind": "mixed_units", "column": name,
                               "detail": f"column mixes sub-units {sorted(col_units[name])}"})
        rows.append({"id": table_id.strip(), "ok": not issues, "issues": issues,
                     "normalized": normalized_rows})
    summary = {"schema": SCHEMA, "tables": len(rows),
               "pass": sum(r["ok"] for r in rows), "fail": sum(not r["ok"] for r in rows)}
    return rows, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="benchmark table JSON file, or - for stdin")
    ap.add_argument("--require-units", action="store_true",
                    help="every column must declare a unit")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows, summary = audit_tables(json.loads(text), require_units=args.require_units)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"bench_unit_norm: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['id']}: {'PASS' if r['ok'] else 'FAIL'}"
                 + (f" ({'; '.join(i['detail'] for i in r['issues'])})" if r["issues"] else "")
                 for r in rows]
        lines.append(f"{summary['pass']}/{summary['tables']} tables pass")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
