"""Card grid breakpoint column planner (pure Python, stdlib only).

Chooses balanced column counts for mobile/tablet/desktop given a card
count, instead of auditing fixed 2/3/4 grids (``ft7_card_grid_even``):
per breakpoint, pick the largest affordable column count whose final
row is full (no orphan), falling back to the largest affordable count
when no count divides evenly. Affordability caps columns so cards stay
at least ``min_card_width`` px wide at the breakpoint's viewport.
"""
SCHEMA = "l3-portfolio/ft7-grid-col-plan/v1"
DEFAULT_BREAKPOINTS = {
    "mobile": {"viewport": 375, "max_cols": 1},
    "tablet": {"viewport": 768, "max_cols": 2},
    "desktop": {"viewport": 1440, "max_cols": 4},
}
_TABLET_MIN = 768
_DESKTOP_MIN = 1024


class GridColPlanError(ValueError):
    """Raised for malformed counts, breakpoints, or geometry."""


def _check_int(value, name, *, minimum):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise GridColPlanError(f"{name} must be an int >= {minimum}, got {value!r}")


def _affordable_max(viewport, min_card_width, gap, padding, max_cols):
    """Largest column count keeping cards >= min_card_width px."""
    available = viewport - 2 * padding
    affordable = 0
    for cols in range(1, max_cols + 1):
        if (available - (cols - 1) * gap) // cols >= min_card_width:
            affordable = cols
    return max(1, affordable)


def _choose_columns(count, affordable_max):
    """Largest affordable count with a full final row, else largest."""
    if count == 0:
        return 1
    for cols in range(min(affordable_max, count), 1, -1):
        if count % cols == 0:
            return cols
    return min(affordable_max, count)


def plan_grid(count, *, breakpoints=DEFAULT_BREAKPOINTS, min_card_width=280,
              gap=16, padding=16):
    """Plan column counts per breakpoint for ``count`` cards."""
    _check_int(count, "count", minimum=0)
    _check_int(min_card_width, "min_card_width", minimum=1)
    _check_int(gap, "gap", minimum=0)
    _check_int(padding, "padding", minimum=0)
    if not isinstance(breakpoints, dict) or not breakpoints:
        raise GridColPlanError("breakpoints must be a non-empty dict")
    plans = {}
    for name, spec in breakpoints.items():
        if not isinstance(spec, dict) or "viewport" not in spec or "max_cols" not in spec:
            raise GridColPlanError(f"breakpoint {name!r} needs viewport and max_cols")
        _check_int(spec["viewport"], f"{name}.viewport", minimum=1)
        _check_int(spec["max_cols"], f"{name}.max_cols", minimum=1)
        affordable = _affordable_max(spec["viewport"], min_card_width, gap,
                                     padding, spec["max_cols"])
        columns = _choose_columns(count, affordable)
        rows = -(-count // columns) if count else 0
        plans[name] = {
            "viewport": spec["viewport"], "max_cols": spec["max_cols"],
            "affordable_max": affordable, "columns": columns,
            "rows": rows, "last_row": count % columns if count else 0,
        }
    return {"schema": SCHEMA, "count": count, "plans": plans}


def columns_for_viewport(width, count, *, min_card_width=280, gap=16,
                         padding=16):
    """Column count for a concrete viewport width (768/1024 thresholds)."""
    _check_int(width, "width", minimum=1)
    _check_int(count, "count", minimum=0)
    if width < _TABLET_MIN:
        spec = DEFAULT_BREAKPOINTS["mobile"]
    elif width < _DESKTOP_MIN:
        spec = DEFAULT_BREAKPOINTS["tablet"]
    else:
        spec = DEFAULT_BREAKPOINTS["desktop"]
    affordable = _affordable_max(width, min_card_width, gap, padding,
                                 spec["max_cols"])
    return _choose_columns(count, affordable)


def render_css(plan, *, selector=".card-grid"):
    """Render a plan as CSS grid media queries."""
    lines = [f"{selector} {{ display: grid; gap: 16px; }}"]
    for name, entry in plan["plans"].items():
        if name == "mobile":
            lines.append(f"{selector} {{ grid-template-columns: "
                         f"repeat({entry['columns']}, 1fr); }}")
        else:
            lines.append(f"@media (min-width: {_TABLET_MIN if name == 'tablet' else _DESKTOP_MIN}px) "
                         f"{{ {selector} {{ grid-template-columns: "
                         f"repeat({entry['columns']}, 1fr); }} }}")
    return "\n".join(lines) + "\n"


def render_markdown(plan):
    """Render a plan as a Markdown table."""
    lines = ["| breakpoint | viewport | columns | rows | last_row |",
             "|---|---|---|---|---|"]
    for name, entry in plan["plans"].items():
        lines.append(f"| {name} | {entry['viewport']} | {entry['columns']} "
                     f"| {entry['rows']} | {entry['last_row']} |")
    return "\n".join(lines) + "\n"
