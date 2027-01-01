#!/usr/bin/env python3
"""Eval table sort integrity: CSV/JSON leaderboard ordering audit.

Input: a CSV file (header row) or JSON list / ``{rows|entries|leaderboard|
results: [...]}``. Identity from ``model``/``name``/``id``/``system``; score
from ``--score`` (default ``score``, else first of ``accuracy``/``value``/
``metric`` present); optional unit column from ``--unit`` (default ``unit``,
else first of ``units``/``scale`` present). Findings: ``nan-score`` (missing,
non-numeric, NaN, infinite), ``duplicate``, ``out-of-order`` (row breaks the
``--direction`` desc/asc order), ``tied-rank`` (equal adjacent scores, unless
``--allow-ties``), ``unit-mismatch`` (distinct units in one table), and
``scale-mix`` (scores on both sides of 1, e.g. 0.87 next to 87). ``--json``
prints findings + summary. Exit 0 clean, 1 findings, 2 bad input. Stdlib only.
"""
import argparse
import csv
import io
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/eval-table-sort/v1"
_LIST_KEYS = ("rows", "entries", "leaderboard", "results")
_ID_KEYS = ("model", "name", "id", "system")
_SCORE_KEYS = ("score", "accuracy", "value", "metric")
_UNIT_KEYS = ("unit", "units", "scale")


class InputError(ValueError):
    pass


def _parse_score(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, str):
        try:
            number = float(value.strip().rstrip("%"))
        except ValueError:
            return None
        return number if math.isfinite(number) else None
    return None


def _rows_from_csv(text):
    try:
        rows = list(csv.DictReader(io.StringIO(text)))
    except csv.Error as exc:
        raise InputError(f"bad CSV: {exc}") from exc
    if not rows or not rows[0].keys():
        raise InputError("CSV has no header/data rows")
    return rows


def _rows_from_json(text):
    data = json.loads(text)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        rows = next((data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)), None)
        if rows is not None:
            return rows
    raise InputError("JSON must be a list or an object with rows/entries/leaderboard/results")


def _pick(rows, keys, explicit):
    if explicit:
        return explicit
    for key in keys:
        if rows and key in rows[0]:
            return key
    return None


def audit_rows(rows, direction="desc", allow_ties=False, score_key=None, unit_key=None):
    """Return (findings, summary) for parsed leaderboard rows."""
    if not rows:
        raise InputError("no rows")
    if direction not in ("desc", "asc"):
        raise InputError("--direction must be desc or asc")
    if not all(isinstance(r, dict) for r in rows):
        raise InputError("every row must be an object")
    id_key = _pick(rows, _ID_KEYS, None)
    score_col = _pick(rows, _SCORE_KEYS, score_key)
    unit_col = _pick(rows, _UNIT_KEYS, unit_key)
    if not id_key:
        raise InputError("no identity column (model/name/id/system)")
    if not score_col:
        raise InputError("no score column (score/accuracy/value/metric or --score)")
    findings = []
    seen = {}
    parsed = []
    for i, row in enumerate(rows, 1):
        identity = row.get(id_key)
        if not isinstance(identity, str) or not identity.strip():
            identity = f"row {i}"
        if identity in seen:
            findings.append({"row": i, "kind": "duplicate",
                             "detail": f"{identity!r} already seen at row {seen[identity]}"})
        seen.setdefault(identity, i)
        score = _parse_score(row.get(score_col))
        if score is None:
            findings.append({"row": i, "kind": "nan-score",
                             "detail": f"{identity!r} score {row.get(score_col)!r} is not finite"})
        parsed.append(score)
    for i in range(1, len(parsed)):
        prev, cur = parsed[i - 1], parsed[i]
        if prev is None or cur is None:
            continue
        if (direction == "desc" and cur > prev) or (direction == "asc" and cur < prev):
            findings.append({"row": i + 1, "kind": "out-of-order",
                             "detail": f"score {cur} breaks {direction} order after {prev}"})
        elif cur == prev and not allow_ties:
            findings.append({"row": i + 1, "kind": "tied-rank",
                             "detail": f"score {cur} ties previous row"})
    finite = [s for s in parsed if s is not None]
    if any(s <= 1 for s in finite) and any(s > 1 for s in finite):
        findings.append({"row": None, "kind": "scale-mix",
                         "detail": "scores mix <=1 and >1 scales (decimal vs percent?)"})
    if unit_col:
        units = {str(r.get(unit_col)).strip() for r in rows if r.get(unit_col)}
        if len(units) > 1:
            findings.append({"row": None, "kind": "unit-mismatch",
                             "detail": f"distinct units: {sorted(units)}"})
    summary = {"schema": SCHEMA, "rows": len(rows), "findings": len(findings),
               "clean": not findings, "direction": direction}
    return findings, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="leaderboard CSV or JSON file, or - for stdin")
    ap.add_argument("--direction", default="desc", help="desc (default) or asc")
    ap.add_argument("--allow-ties", action="store_true", help="do not flag equal adjacent scores")
    ap.add_argument("--score", help="score column name (default: score/accuracy/value/metric)")
    ap.add_argument("--unit", help="unit column name (default: unit/units/scale)")
    ap.add_argument("--json", action="store_true", help="print findings + summary as JSON")
    ap.add_argument("--out", help="write output to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows = _rows_from_csv(text) if args.input.endswith(".csv") or not text.lstrip().startswith(("[", "{")) \
            else _rows_from_json(text)
        findings, summary = audit_rows(rows, direction=args.direction, allow_ties=args.allow_ties,
                                       score_key=args.score, unit_key=args.unit)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"eval_table_sort: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"findings": findings, **summary}, indent=2) + "\n"
    else:
        lines = [f"row {f['row'] or '-'}: [{f['kind']}] {f['detail']}" for f in findings]
        lines.append(f"{summary['findings']} findings over {summary['rows']} rows")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
