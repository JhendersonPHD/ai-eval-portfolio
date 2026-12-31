#!/usr/bin/env python3
"""Deterministic multi-metric ranking + Pareto marking for Markdown tables.

Reads the first Markdown table in a file (or stdin), sorts its rows by
one or more ``--sort COLUMN:asc|desc`` keys, and optionally marks the
Pareto-optimal rows with a ``★`` in an appended ``Pareto`` column.

Rules (stdlib only, deterministic):

* Numeric cells sort numerically; non-numeric / missing cells sort last
  in either direction, so a blank never outranks a measured value.
* Ties fall through to the next ``--sort`` key, then to the first
  column (row name) ascending, then to original row order. Same input
  always yields the same output.
* A row is Pareto-optimal when no other row is at least as good on
  every ``--pareto-max`` / ``--pareto-min`` metric and strictly better
  on at least one. Rows missing any Pareto metric are never optimal;
  exact duplicates do not dominate each other.
* Original cell text is preserved verbatim (``--`` separators, escaped
  ``\\|`` cells included). Only the appended ``Pareto`` column is new.

Usage:
    python3 tools/ablation_sort_cli.py TABLE.md --sort accuracy:desc \
        --sort latency_ms:asc --pareto-max accuracy --pareto-min latency_ms
    cat TABLE.md | python3 tools/ablation_sort_cli.py - --sort score:desc --json

Exit 0 ok, 2 bad input / unknown column / no table.
"""
import argparse
import json
import re
import sys
from pathlib import Path

PARETO_MARK = "★"
_NUM = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
_SEP_CELL = re.compile(r"^:?-{3,}:?$")


class AblationError(ValueError):
    """Bad input: no table, unknown column, bad sort spec."""


def _split_row(line):
    """Split a Markdown table row, honouring escaped ``\\|``."""
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    cells, buf, i = [], [], 0
    while i < len(line):
        if line[i] == "\\" and i + 1 < len(line) and line[i + 1] == "|":
            buf.append("|")
            i += 2
        elif line[i] == "|":
            cells.append("".join(buf).strip())
            buf = []
            i += 1
        else:
            buf.append(line[i])
            i += 1
    cells.append("".join(buf).strip())
    return cells


def parse_markdown_table(text):
    """Return (header, rows) for the first Markdown table in ``text``.

    A table is a header row followed by a ``|---|---|`` separator row.
    Fenced code blocks are skipped. Rows shorter than the header are
    padded with empty cells; longer rows keep their extra cells.
    """
    in_fence = False
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or "|" not in line or idx + 1 >= len(lines):
            continue
        header = _split_row(line)
        sep = _split_row(lines[idx + 1])
        if not header or len(sep) != len(header) or not all(
            _SEP_CELL.match(c) for c in sep
        ):
            continue
        rows = []
        for body in lines[idx + 2:]:
            if not body.strip() or "|" not in body:
                break
            row = _split_row(body)
            rows.append(row + [""] * (len(header) - len(row)) if len(row) < len(header) else row)
        return header, rows
    raise AblationError("no Markdown table found")


def _parse_number(cell):
    """Float for a plain numeric cell (``%`` / commas stripped), else None."""
    cleaned = cell.strip().rstrip("%").replace(",", "")
    return float(cleaned) if _NUM.match(cleaned) else None


def _column_index(header, name):
    try:
        return header.index(name)
    except ValueError:
        raise AblationError(f"unknown column: {name!r} (have: {', '.join(header)})") from None


def parse_sort_specs(specs):
    """``['accuracy:desc', 'latency_ms:asc']`` -> [(column, 'desc'|'asc')]."""
    parsed = []
    for spec in specs or []:
        if isinstance(spec, (tuple, list)):
            column, direction = spec
            if direction not in ("asc", "desc") or not str(column).strip():
                raise AblationError(f"sort spec needs COLUMN:asc|desc, got {spec!r}")
            parsed.append((str(column).strip(), direction))
            continue
        if ":" not in spec:
            raise AblationError(f"sort spec needs COLUMN:asc|desc, got {spec!r}")
        column, direction = spec.rsplit(":", 1)
        if direction not in ("asc", "desc") or not column.strip():
            raise AblationError(f"sort spec needs COLUMN:asc|desc, got {spec!r}")
        parsed.append((column.strip(), direction))
    return parsed


def sort_rows(header, rows, sort_specs):
    """Sort rows by ``sort_specs``; deterministic name/index tiebreak.

    Successive stable passes (last key first) so each key honours its
    own direction. Missing/empty cells sort last in either direction.
    A pre-sort by first column (name) ascending makes ties deterministic
    regardless of input order.
    """
    keys = [(_column_index(header, col), direction) for col, direction in sort_specs]
    ordered = sorted(enumerate(rows),
                     key=lambda item: ((item[1][0].lower() if item[1] else ""),
                                       item[0]))
    for col_idx, direction in reversed(keys):
        valued, missing = [], []
        for item in ordered:
            cell = item[1][col_idx] if col_idx < len(item[1]) else ""
            if cell.strip() == "":
                missing.append(item)
            else:
                valued.append(item)

        def value_key(item, idx=col_idx):
            number = _parse_number(item[1][idx]) if idx < len(item[1]) else None
            return (0, number, "") if number is not None else (1, 0.0, item[1][idx].lower())

        valued.sort(key=value_key, reverse=(direction == "desc"))
        ordered = valued + missing
    return [row for _, row in ordered]


def pareto_optimal(header, rows, pareto_specs):
    """Return a set of row indices (into ``rows``) on the Pareto front.

    ``pareto_specs`` is [(column, 'max'|'min')]. A row dominates another
    when it is at least as good on every metric and strictly better on
    at least one. Rows missing any metric are never optimal.
    """
    keys = [(_column_index(header, col), direction) for col, direction in pareto_specs]
    values = []
    for row in rows:
        parsed = [_parse_number(row[i]) if i < len(row) else None for i, _ in keys]
        values.append(parsed if all(v is not None for v in parsed) else None)

    def dominates(a, b):
        strict = False
        for (_, direction), va, vb in zip(keys, a, b):
            better = va > vb if direction == "max" else va < vb
            worse = va < vb if direction == "max" else va > vb
            if worse:
                return False
            strict = strict or better
        return strict

    optimal = set()
    for i, vi in enumerate(values):
        if vi is None:
            continue
        if not any(j != i and vj is not None and dominates(vj, vi)
                   for j, vj in enumerate(values)):
            optimal.add(i)
    return optimal


def render_table(header, rows, pareto_indices=None):
    """Re-emit a Markdown table, appending a ``Pareto`` column if asked."""
    if pareto_indices is None:
        out_header, out_rows = list(header), [list(r) for r in rows]
    else:
        out_header = list(header) + ["Pareto"]
        out_rows = [list(r) + [PARETO_MARK if i in pareto_indices else ""]
                    for i, r in enumerate(rows)]
    width = max(len(out_header), max((len(r) for r in out_rows), default=0))
    out_header += [""] * (width - len(out_header))
    out_rows = [r + [""] * (width - len(r)) for r in out_rows]

    def fmt(cells):
        return "| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |"

    lines = [fmt(out_header), fmt(["---"] * width)]
    lines += [fmt(r) for r in out_rows]
    return "\n".join(lines) + "\n"


def process(text, sort_specs=(), pareto_specs=()):
    """Parse, sort, Pareto-mark. Returns (rendered_markdown, ranked_rows)."""
    header, rows = parse_markdown_table(text)
    if sort_specs:
        rows = sort_rows(header, rows, parse_sort_specs(sort_specs))
    indices = pareto_optimal(header, rows, pareto_specs) if pareto_specs else None
    return render_table(header, rows, indices), rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="Markdown file, or '-' for stdin")
    ap.add_argument("--sort", action="append", default=[],
                    metavar="COLUMN:asc|desc", help="sort key (repeatable)")
    ap.add_argument("--pareto-max", action="append", default=[],
                    metavar="COLUMN", help="Pareto metric, higher is better")
    ap.add_argument("--pareto-min", action="append", default=[],
                    metavar="COLUMN", help="Pareto metric, lower is better")
    ap.add_argument("--json", action="store_true",
                    help="emit ranked rows as JSON instead of a table")
    args = ap.parse_args(argv)

    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text()
        pareto_specs = ([(c, "max") for c in args.pareto_max] +
                        [(c, "min") for c in args.pareto_min])
        rendered, rows = process(text, args.sort, pareto_specs)
    except (OSError, AblationError) as exc:
        print(f"ablation_sort_cli: {exc}", file=sys.stderr)
        return 2
    if args.json:
        header, _ = parse_markdown_table(text)
        print(json.dumps([dict(zip(header, r)) for r in rows], indent=2))
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
