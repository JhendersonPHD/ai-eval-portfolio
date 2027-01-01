#!/usr/bin/env python3
"""Benchmark table Markdown exporter: structured eval JSON -> aligned GFM table.

Pure Python, stdlib only. Accepts a JSON list of row objects, or a JSON
object wrapping rows under ``results`` / ``benchmarks`` / ``rows`` /
``entries``. Columns are inferred in first-seen order unless ``--columns``
pins them; numeric columns (every non-empty value an int/float, bools
excluded) get right alignment (``---:``), others left. Cell values are
escaped for GFM: ``|`` -> ``\\|``, newlines -> ``<br>``, ``None``/missing
-> empty cell. ``--sort COLUMN:asc|desc`` (repeatable, first key wins)
sorts with missing values last in both directions, numeric-aware.
``--title`` emits an H2 heading and ``--caption`` an italic caption line
so the table is self-describing when pasted into a case study.
Exit 0 ok, 2 bad input / unknown column / bad sort spec.
"""
import argparse
import json
import sys
from pathlib import Path

_LIST_KEYS = ("results", "benchmarks", "rows", "entries")


def extract_rows(data):
    """Return (rows, error); rows is a list of dicts or error is a string."""
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        for key in _LIST_KEYS:
            if isinstance(data.get(key), list):
                rows = data[key]
                break
        else:
            return None, "expected a JSON list or an object with results/benchmarks/rows/entries"
    else:
        return None, "expected a JSON list or object"
    if not rows:
        return None, "no rows"
    if not all(isinstance(r, dict) for r in rows):
        return None, "every row must be a JSON object"
    return rows, None


def infer_columns(rows, exclude=()):
    cols, seen = [], set()
    for row in rows:
        for key in row:
            if key not in exclude and key not in seen:
                seen.add(key)
                cols.append(key)
    return cols


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_numeric_column(rows, column):
    present = [r.get(column) for r in rows if r.get(column) not in (None, "")]
    return bool(present) and all(_is_number(v) for v in present)


def format_value(value, precision=None):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and precision is not None:
        return f"{value:.{precision}f}"
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    return str(value)


def escape_cell(text):
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("\r\n", "<br>").replace("\n", "<br>").replace("\r", "<br>")


def parse_sort(spec):
    """Parse 'COLUMN:asc|desc' -> (column, descending) or (None, error)."""
    if ":" not in spec:
        return None, f"sort spec {spec!r} needs COLUMN:asc|desc"
    column, _, direction = spec.rpartition(":")
    if not column or direction not in ("asc", "desc"):
        return None, f"sort spec {spec!r} needs COLUMN:asc|desc"
    return (column, direction == "desc"), None


def sort_rows(rows, sorts):
    """Stable multi-key sort; first spec is primary, missing last either way."""
    result = list(rows)
    for column, descending in reversed(sorts):
        present = [r for r in result if r.get(column) not in (None, "")]
        missing = [r for r in result if r.get(column) in (None, "")]
        numeric = all(_is_number(r.get(column)) for r in present)
        if numeric:
            key = lambda r: r.get(column)  # noqa: E731
        else:
            key = lambda r: str(r.get(column))  # noqa: E731
        present.sort(key=key, reverse=descending)
        result = present + missing
    return result


def render_table(rows, columns, precision=None):
    lines = ["| " + " | ".join(escape_cell(str(c)) for c in columns) + " |"]
    lines.append("| " + " | ".join("---:" if is_numeric_column(rows, c) else "---" for c in columns) + " |")
    for row in rows:
        lines.append("| " + " | ".join(escape_cell(format_value(row.get(c), precision)) for c in columns) + " |")
    return "\n".join(lines) + "\n"


def build_markdown(rows, columns, title=None, caption=None, precision=None):
    parts = []
    if title:
        parts.append(f"## {title}\n")
    if caption:
        parts.append(f"*{caption}*\n")
    parts.append(render_table(rows, columns, precision))
    return "\n".join(parts)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="eval JSON file (list or {results|benchmarks|rows|entries})")
    ap.add_argument("--out", help="write Markdown here (default: stdout)")
    ap.add_argument("--columns", help="comma-separated column order (default: first-seen union)")
    ap.add_argument("--exclude", help="comma-separated columns to drop")
    ap.add_argument("--sort", action="append", default=[], metavar="COLUMN:asc|desc",
                    help="sort key, repeatable; first is primary, missing last")
    ap.add_argument("--title", help="emit an H2 heading above the table")
    ap.add_argument("--caption", help="emit an italic caption line above the table")
    ap.add_argument("--precision", type=int, default=None,
                    help="format floats to this many decimal places")
    ap.add_argument("--json", action="store_true", help="print a JSON summary instead of the table")
    args = ap.parse_args(argv)

    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    rows, error = extract_rows(data)
    if error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    exclude = tuple(c.strip() for c in args.exclude.split(",") if c.strip()) if args.exclude else ()
    if args.columns:
        columns = [c.strip() for c in args.columns.split(",") if c.strip()]
        unknown = [c for c in columns if c not in {k for r in rows for k in r}]
        if unknown:
            print(f"error: unknown column(s): {', '.join(unknown)}", file=sys.stderr)
            return 2
    else:
        columns = infer_columns(rows, exclude)
    if not columns:
        print("error: no columns to export", file=sys.stderr)
        return 2

    sorts = []
    for spec in args.sort:
        parsed, error = parse_sort(spec)
        if error:
            print(f"error: {error}", file=sys.stderr)
            return 2
        if parsed[0] not in columns:
            print(f"error: sort column {parsed[0]!r} not in columns", file=sys.stderr)
            return 2
        sorts.append(parsed)
    rows = sort_rows(rows, sorts)

    markdown = build_markdown(rows, columns, title=args.title, caption=args.caption,
                              precision=args.precision)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(markdown, encoding="utf-8")
    if args.json:
        print(json.dumps({"row_count": len(rows), "columns": columns,
                          "numeric_columns": [c for c in columns if is_numeric_column(rows, c)],
                          "output": str(args.out) if args.out else None}))
    elif not args.out:
        sys.stdout.write(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
