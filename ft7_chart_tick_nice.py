"""SVG chart nice-tick generator (pure Python, stdlib only).

Axis-tick calculator for benchmark bar and line charts: chooses a
readable 1/2/5 x 10^k step, expands the domain to tick boundaries,
and returns the full axis spec (ticks, step, expanded domain,
formatted labels). Distinct from the many step-only helpers in this
repo (``chart_axis_ticks.nice_step``, ``tools/chart_tick_nice_cli``):
this one returns ticks + domain + labels in one call, and can derive
the domain from raw data values.

Public API:
    nice_step(raw) -> float
    nice_ticks(lo, hi, *, max_ticks=5, include_zero=False) -> dict
    ticks_for_values(values, *, max_ticks=5, include_zero=False) -> dict
    format_tick(value, step) -> str
    render_markdown(axis) -> str

Result dict: ``{schema, lo, hi, step, ticks, labels, max_ticks}``
where ``lo``/``hi`` are the tick-aligned domain bounds.
"""
import math

SCHEMA = "l3-portfolio/ft7-chart-tick-nice/v1"
_LADDER = (1.0, 2.0, 5.0, 10.0)


class TickError(ValueError):
    """Raised for bad domains, steps, or value sets."""


def nice_step(raw):
    """Smallest 1/2/5 x 10^k step >= ``raw`` (raw > 0)."""
    if not isinstance(raw, (int, float)) or isinstance(raw, bool) or not math.isfinite(raw) or raw <= 0:
        raise TickError(f"raw step must be a positive finite number, got {raw!r}")
    magnitude = 10.0 ** math.floor(math.log10(raw))
    for factor in _LADDER:
        step = factor * magnitude
        if step >= raw:
            return step
    return 10.0 * magnitude  # pragma: no cover - ladder ends at 10x


def _snap(value, step, *, direction):
    """Snap ``value`` to a multiple of ``step`` (floor/ceil)."""
    quotient = value / step
    snapped = math.floor(quotient) if direction == "floor" else math.ceil(quotient)
    return round(snapped * step, 12)


def nice_ticks(lo, hi, *, max_ticks=5, include_zero=False):
    """Nice axis spec covering [lo, hi] with at most ``max_ticks`` ticks.

    The domain expands outward to tick boundaries. With
    ``include_zero=True`` the domain also includes 0 (bar charts).
    A degenerate domain (lo == hi) is widened by 1 before stepping.
    """
    if not isinstance(max_ticks, int) or isinstance(max_ticks, bool) or max_ticks < 2:
        raise TickError(f"max_ticks must be an int >= 2, got {max_ticks!r}")
    for name, value in (("lo", lo), ("hi", hi)):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            raise TickError(f"{name} must be a finite number, got {value!r}")
    if hi < lo:
        raise TickError(f"hi ({hi}) must be >= lo ({lo})")
    if hi == lo:
        hi = lo + 1.0
    if include_zero:
        lo, hi = min(lo, 0.0), max(hi, 0.0)
    step = nice_step((hi - lo) / max_ticks)
    new_lo = _snap(lo, step, direction="floor")
    new_hi = _snap(hi, step, direction="ceil")
    if new_hi == new_lo:  # pragma: no cover - defensive
        new_hi = new_lo + step
    count = int(round((new_hi - new_lo) / step)) + 1
    ticks = [round(new_lo + i * step, 12) for i in range(count)]
    return {"schema": SCHEMA, "lo": new_lo, "hi": new_hi, "step": step,
            "ticks": ticks, "labels": [format_tick(t, step) for t in ticks],
            "max_ticks": max_ticks}

def ticks_for_values(values, *, max_ticks=5, include_zero=False):
    """Nice axis spec derived from raw data values (min/max domain)."""
    if not isinstance(values, (list, tuple)) or not values:
        raise TickError("values must be a non-empty list or tuple")
    for value in values:
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            raise TickError(f"values must be finite numbers, got {value!r}")
    return nice_ticks(min(values), max(values), max_ticks=max_ticks,
                      include_zero=include_zero)


def format_tick(value, step):
    """Format a tick label: no trailing zeros, no scientific notation.

    Precision is derived from the step's decimal places so labels
    never show spurious digits (e.g. step 0.5 -> '0.5', not '0.50').
    """
    if not isinstance(step, (int, float)) or not math.isfinite(step) or step <= 0:
        raise TickError(f"step must be a positive finite number, got {step!r}")
    decimals = len(repr(step).split(".", 1)[1]) if step < 1 and "." in repr(step) else 0
    text = f"{value:.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def render_markdown(axis):
    """Render a nice_ticks result as a Markdown axis summary."""
    lines = [f"# Chart Axis ({axis['schema']})", "",
             f"- domain: [{axis['lo']}, {axis['hi']}]  step: {axis['step']}  "
             f"ticks: {len(axis['ticks'])} (max {axis['max_ticks']})", ""]
    for tick, label in zip(axis["ticks"], axis["labels"]):
        lines.append(f"- tick {tick} -> label `{label}`")
    return "\n".join(lines) + "\n"
