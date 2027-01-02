"""Nice axis tick interval selection for SVG plots (pure stdlib).

Interval-first companion to ``ft7_chart_tick_nice`` (1/2/5 x 10^k,
full axis spec) and ``chart_axis_ticks`` (target-count step). This
module answers one question first: *what single interval should the
axis use?* It adds the 2.5 rung (1, 2, 2.5, 5, 10 x 10^k) so a span
that is too dense at 2 but wastefully sparse at 5 still gets a tight,
human-readable step, and it validates / formats / enumerates ticks
for an already-chosen interval.

Public API:
    nice_interval(span, *, max_ticks=5, allow_2_5=True) -> float
    is_nice_interval(value, *, allow_2_5=True) -> bool
    ticks_for_interval(lo, hi, interval) -> list[float]
    format_tick(value, interval) -> str
    plan_axis(lo, hi, *, max_ticks=5, allow_2_5=True) -> dict
    render_markdown(plan) -> str

Result dict: ``{schema, lo, hi, interval, ticks, labels, max_ticks}``
where ``lo``/``hi`` are the interval-aligned domain bounds.
"""
import math

SCHEMA = "l3-portfolio/ft7-nice-axis-stp/v1"
_LADDER = (1.0, 2.0, 2.5, 5.0, 10.0)
_LADDER_NO_25 = (1.0, 2.0, 5.0, 10.0)


class NiceAxisError(ValueError):
    """Raised for bad spans, domains, intervals, or tick budgets."""


def _check_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise NiceAxisError(f"{name} must be a number, got {value!r}")
    if not math.isfinite(value):
        raise NiceAxisError(f"{name} must be finite, got {value!r}")
    return float(value)


def _check_max_ticks(max_ticks):
    if isinstance(max_ticks, bool) or not isinstance(max_ticks, int) or max_ticks < 2:
        raise NiceAxisError(f"max_ticks must be an int >= 2, got {max_ticks!r}")
    return max_ticks


def _ladder(allow_2_5):
    return _LADDER if allow_2_5 else _LADDER_NO_25


def _decimals_for(step):
    """Smallest d >= 0 with round(step, d) == step (capped at 12)."""
    for d in range(13):
        if round(step, d) == step:
            return d
    return 12


def _scrub(value, step):
    """Remove float noise: a tick should be an exact interval multiple."""
    return round(value, _decimals_for(step) + 12)


def nice_interval(span, *, max_ticks=5, allow_2_5=True):
    """Smallest nice interval whose tick count over ``span`` fits budget.

    Tick count is estimated as ``ceil(span / interval) + 1`` (both
    endpoints). The first ladder rung (ascending) satisfying
    ``count <= max_ticks`` wins; if none fits, the largest rung is
    returned (best effort, still nice). ``span`` must be > 0.
    """
    span = _check_number(span, "span")
    if span <= 0:
        raise NiceAxisError(f"span must be > 0, got {span!r}")
    max_ticks = _check_max_ticks(max_ticks)
    magnitude = 10.0 ** math.floor(math.log10(span))
    for rung in _ladder(allow_2_5):
        candidate = rung * magnitude
        if math.ceil(span / candidate) + 1 <= max_ticks:
            return candidate
    return _ladder(allow_2_5)[-1] * magnitude


def is_nice_interval(value, *, allow_2_5=True):
    """True iff ``value`` is exactly a ladder rung x 10^k (k any int)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if not math.isfinite(value) or value <= 0:
        return False
    magnitude = 10.0 ** math.floor(math.log10(value))
    return any(math.isclose(value, rung * magnitude, rel_tol=0.0, abs_tol=1e-12)
               for rung in _ladder(allow_2_5))


def ticks_for_interval(lo, hi, interval):
    """Ticks at multiples of ``interval`` covering [lo, hi], inclusive.

    Domain is snapped outward to interval boundaries. A zero-length
    domain yields a single tick at that (snapped) value.
    """
    lo = _check_number(lo, "lo")
    hi = _check_number(hi, "hi")
    interval = _check_number(interval, "interval")
    if lo > hi:
        raise NiceAxisError(f"empty domain: lo={lo!r} > hi={hi!r}")
    if interval <= 0:
        raise NiceAxisError(f"interval must be > 0, got {interval!r}")
    if not is_nice_interval(interval):
        raise NiceAxisError(f"interval must be nice (1/2/2.5/5/10 x 10^k), got {interval!r}")
    first = _scrub(math.floor(lo / interval) * interval, interval)
    last = _scrub(math.ceil(hi / interval) * interval, interval)
    count = int(round((last - first) / interval)) + 1
    return [_scrub(first + i * interval, interval) for i in range(count)]

def format_tick(value, interval):
    """Format a tick label at the interval's precision, no sci notation."""
    value = _check_number(value, "value")
    interval = _check_number(interval, "interval")
    if interval <= 0:
        raise NiceAxisError(f"interval must be > 0, got {interval!r}")
    text = f"{value:.{_decimals_for(interval)}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def plan_axis(lo, hi, *, max_ticks=5, allow_2_5=True):
    """Full axis plan: nice interval + aligned bounds + ticks + labels."""
    lo = _check_number(lo, "lo")
    hi = _check_number(hi, "hi")
    if lo > hi:
        raise NiceAxisError(f"empty domain: lo={lo!r} > hi={hi!r}")
    max_ticks = _check_max_ticks(max_ticks)
    if lo == hi:
        interval = nice_interval(1.0, max_ticks=max_ticks, allow_2_5=allow_2_5)
        ticks = [_scrub(lo, interval)]
        return {"schema": SCHEMA, "lo": ticks[0], "hi": ticks[0],
                "interval": interval, "ticks": ticks,
                "labels": [format_tick(t, interval) for t in ticks],
                "max_ticks": max_ticks}
    interval = nice_interval(hi - lo, max_ticks=max_ticks, allow_2_5=allow_2_5)
    ticks = ticks_for_interval(lo, hi, interval)
    return {"schema": SCHEMA, "lo": ticks[0], "hi": ticks[-1],
            "interval": interval, "ticks": ticks,
            "labels": [format_tick(t, interval) for t in ticks],
            "max_ticks": max_ticks}


def render_markdown(plan):
    """Render a plan_axis result as a Markdown axis summary."""
    lines = [
        "## Nice axis plan",
        "",
        f"- interval: `{plan['interval']}`",
        f"- aligned domain: `[{plan['lo']}, {plan['hi']}]`",
        f"- ticks ({len(plan['ticks'])}): `{plan['ticks']}`",
        f"- labels: `{plan['labels']}`",
        f"- max_ticks: `{plan['max_ticks']}`",
        "",
    ]
    return "\n".join(lines)
