"""Showcase card-grid orphan checker (pure Python, stdlib only).

Flags trailing orphan (widow) cards: a final grid row holding exactly one
card when the grid has more than one card. Checks the 2/3/4-column
breakpoints used by the showcase and suggests add/remove/span fixes.
No I/O. Strict L2/L3 air-gap.
"""
SCHEMA = "l3-portfolio/ft7-card-grid-even/v1"
DEFAULT_BREAKPOINTS = (2, 3, 4)


class GridError(ValueError):
    """Raised for bad counts or column counts."""


def _check_count(count):
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise GridError(f"count must be a non-negative int, got {count!r}")
    return count


def _check_columns(columns):
    if isinstance(columns, bool) or not isinstance(columns, int) or columns < 1:
        raise GridError(f"columns must be a positive int, got {columns!r}")
    return columns


def last_row_size(count, columns):
    """Cards in the final row (0 when the grid is empty or exactly full)."""
    _check_count(count)
    _check_columns(columns)
    return count % columns


def is_orphan(count, columns):
    """True iff the final row holds exactly one card and count > 1."""
    return count > 1 and last_row_size(count, columns) == 1


def check_grid(count, columns):
    """Audit one grid: rows, final-row size, orphan flag, and fixes."""
    _check_count(count)
    _check_columns(columns)
    last = last_row_size(count, columns)
    orphan = count > 1 and last == 1
    return {
        "schema": SCHEMA,
        "count": count,
        "columns": columns,
        "rows": -(-count // columns) if count else 0,
        "last_row": last,
        "orphan": orphan,
        "ok": not orphan,
        "fixes": suggest_fix(count, columns),
    }


def suggest_fix(count, columns):
    """Concrete fixes for an orphan final row; empty list when not orphan."""
    _check_count(count)
    _check_columns(columns)
    if not is_orphan(count, columns):
        return []
    last = last_row_size(count, columns)
    return [
        {"action": "add", "count": columns - last,
         "detail": f"add {columns - last} placeholder card(s) to fill the row"},
        {"action": "remove", "count": last,
         "detail": f"remove the last {last} card(s) to complete the previous row"},
        {"action": "span", "count": last,
         "detail": "span the last card across all columns"},
    ]


def check_grids(count, breakpoints=DEFAULT_BREAKPOINTS):
    """Audit one card count across breakpoints (default 2, 3, 4)."""
    _check_count(count)
    if not isinstance(breakpoints, (list, tuple)) or not breakpoints:
        raise GridError("breakpoints must be a non-empty list/tuple of columns")
    return [check_grid(count, columns) for columns in breakpoints]


def validate_grid_counts(counts, breakpoints=DEFAULT_BREAKPOINTS):
    """Audit several grids (e.g. showcase sections), preserving order."""
    if not isinstance(counts, (list, tuple)):
        raise GridError("counts must be a list of ints")
    out = []
    for index, count in enumerate(counts):
        try:
            results = check_grids(count, breakpoints)
        except GridError as exc:
            out.append({"index": index, "count": count, "ok": False,
                        "errors": [str(exc)], "results": []})
        else:
            out.append({"index": index, "count": count,
                        "ok": all(r["ok"] for r in results), "errors": [],
                        "results": results})
    return out


def render_markdown(results):
    """Render ``check_grids`` results as a Markdown report."""
    lines = [f"# Card grid orphan check ({SCHEMA})", ""]
    for r in results:
        status = "OK" if r["ok"] else "ORPHAN"
        lines.append(f"- [{status}] count={r['count']} columns={r['columns']} "
                     f"last_row={r['last_row']} rows={r['rows']}")
        for fix in r["fixes"]:
            lines.append(f"  - {fix['action']}: {fix['detail']}")
    lines.append("")
    return "\n".join(lines)
