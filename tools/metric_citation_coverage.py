#!/usr/bin/env python3
"""Metric citation coverage check (stdlib only).

Verifies that percentages reported in a Markdown case study are backed
by a numeric value in one or more result JSON files: a reported ``52.5%``
matches a JSON number ``52.5`` or ``0.525`` (fraction form, tolerance
0.05 percentage points after scaling). Each percentage outside fenced
code blocks becomes a row with its line, value, first matching JSON key
path, and status ``cited`` / ``unmatched``.

Usage:
    python3 tools/metric_citation_coverage.py FILE.md --results JSON [...]
        [--json]
Exit 0 all cited, 1 any unmatched, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

_PERCENT = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*%")
_FENCE = re.compile(r"^(```+|~~~+)")
_TOL = 0.05  # percentage points


def flatten_numbers(node, path=""):
    """Yield (key_path, number) for every numeric leaf in JSON data."""
    if isinstance(node, bool):
        return
    if isinstance(node, (int, float)):
        yield path or "(root)", float(node)
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from flatten_numbers(value, f"{path}.{key}" if path else str(key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from flatten_numbers(value, f"{path}[{index}]")


def extract_percentages(text):
    """Return [{line, value}] for percentages outside fenced code blocks."""
    found = []
    fence = None
    for lineno, line in enumerate(text.splitlines(), start=1):
        m = _FENCE.match(line.strip())
        if m:
            fence = None if fence and m.group(1)[0] == fence[0] else m.group(1)
            continue
        if fence is None:
            for match in _PERCENT.finditer(line):
                found.append({"line": lineno, "value": float(match.group(1))})
    return found


def find_match(value, numbers):
    """First key path whose number equals value (percent or fraction form)."""
    for path, number in numbers:
        if abs(number - value) <= _TOL or abs(number * 100 - value) <= _TOL:
            return path
    return None


def check_file(path, result_paths):
    """Return percentage rows for one Markdown file against result JSONs."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    numbers = []
    for result_path in result_paths:
        try:
            data = json.loads(Path(result_path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"{result_path}: {exc}") from exc
        numbers.extend(flatten_numbers(data))
    rows = []
    for item in extract_percentages(text):
        match = find_match(item["value"], numbers)
        rows.append({"file": str(path), "line": item["line"], "value": item["value"],
                     "status": "cited" if match else "unmatched", "key": match})
    return rows


def summarize(rows):
    return {"percentages": len(rows), "cited": sum(r["status"] == "cited" for r in rows),
            "unmatched": sum(r["status"] == "unmatched" for r in rows)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="Markdown file(s)")
    ap.add_argument("--results", nargs="+", required=True, help="result JSON file(s)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    rows = []
    for target in args.targets:
        if not Path(target).is_file():
            print(f"metric_citation_coverage: no such file: {target}", file=sys.stderr)
            return 2
        try:
            rows.extend(check_file(target, args.results))
        except ValueError as exc:
            print(f"metric_citation_coverage: {exc}", file=sys.stderr)
            return 2
    summary = summarize(rows)
    if args.json:
        print(json.dumps({"percentages": rows, "summary": summary}, indent=2))
    else:
        for row in rows:
            print(f"{row['file']}:{row['line']} {row['value']}% {row['status']} key={row['key']}")
        print(f"summary: {summary}")
    return 1 if summary["unmatched"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
