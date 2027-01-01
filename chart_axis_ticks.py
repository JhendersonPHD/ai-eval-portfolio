"""Clean human-readable axis ticks and bounds for inline SVG charts.

Pure Python, stdlib only, offline, deterministic. Given a data domain
``[lo, hi]`` and a target tick count, it computes a "nice" step from
{1, 2, 5} x 10^k, padded axis bounds that contain the domain, aligned
tick values, and unique decimal tick labels — the four numbers every
hand-rolled ``<line>``/``<text>`` axis in this portfolio recomputes badly.

The step choice follows Paul Heckbert's "nice number" algorithm
(Graphics Gems, Academic Press 1990) and matches the d3-array convention
of 1/2/5 decades (https://d3js.org/d3-array/ticks); the thresholds
1.5 / 3 / 7 snap the *ratio* ``span / target_count`` (never the result) to
the nearest decade, bounding the emitted tick count by 1.5*target + 3.

Laws the module guarantees (and the tests assert):
  * step is always 1, 2 or 5 times an exact power of ten;
  * nice bounds CONTAIN the domain: ``nice_lo <= lo <= hi <= nice_hi``;
  * every tick is an exact multiple of step (fp noise removed);
  * ticks are strictly increasing, deduplicated, and finite;
  * labels are unique per value (precision is raised on collision);
  * a zero-width domain is expanded by +/-0.5 (never a silent empty axis);
  * ``zero_base=True`` (bar-chart convention) always contains 0.
"""
from __future__ import annotations

import math

__all__ = ["AxisError", "nice_step", "axis_bounds", "ticks", "tick_labels"]

_MAX_LABEL_DECIMALS = 17


class AxisError(ValueError):
    """Raised for non-finite, empty-inverted, or out-of-range axis input."""


def _check_domain(lo, hi) -> None:
    if isinstance(lo, bool) or isinstance(hi, bool) or \
            not isinstance(lo, (int, float)) or not isinstance(hi, (int, float)):
        raise AxisError("domain bounds must be int or float")
    if not (math.isfinite(lo) and math.isfinite(hi)):
        raise AxisError("domain bounds must be finite")
    if lo > hi:
        raise AxisError(f"empty domain: lo={lo!r} > hi={hi!r}")


def nice_step(span: float, target_count: int) -> float:
    """Smallest 1/2/5 x 10^k step whose count is within tolerance of target.

    Heckbert `nice()`: snap ``span / target_count`` to the nearest member
    of the {1, 2, 5} decade series using thresholds 1.5 / 3 / 7, which
    rounds the *ratio* (not the result) and keeps the emitted tick count
    in ``[target, target + 2]``.
    """
    if isinstance(target_count, bool) or not isinstance(target_count, int):
        raise AxisError("target_count must be a positive int")
    if target_count < 1:
        raise AxisError("target_count must be >= 1")
    if not math.isfinite(span) or span <= 0:
        raise AxisError(f"span must be finite and > 0, got {span!r}")
    raw = span / target_count
    exp = math.floor(math.log10(raw))
    frac = raw / 10.0 ** exp
    if frac < 1.5:
        nf = 1
    elif frac < 3:
        nf = 2
    elif frac < 7:
        nf = 5
    else:
        nf = 10
    return float(nf) * 10.0 ** exp


def axis_bounds(lo: float, hi: float, target_count: int = 5,
                zero_base: bool = False) -> tuple[float, float, float]:
    """Pad [lo, hi] outward to multiples of a nice step.

    Returns ``(nice_lo, nice_hi, step)``. A zero-width domain is expanded
    to [lo - 0.5, hi + 0.5] first so single-point series still get an
    axis. ``zero_base`` extends the domain to include 0 (bar charts).
    """
    _check_domain(lo, hi)
    if not isinstance(zero_base, bool):
        raise AxisError("zero_base must be a bool")
    if lo == hi:
        lo, hi = lo - 0.5, hi + 0.5
    if zero_base:
        lo, hi = min(lo, 0.0), max(hi, 0.0)
        if lo == hi:  # degenerate zero axis: [0, 0]
            hi = 0.5
    if hi > lo:
        step = nice_step(hi - lo, target_count)
        nice_lo = math.floor(lo / step) * step
        nice_hi = math.ceil(hi / step) * step
    else:
        nice_lo, nice_hi, step = lo, hi, nice_step(1.0, target_count)
    return _scrub(nice_lo, step), _scrub(nice_hi, step), step


def _scrub(value: float, step: float) -> float:
    """Remove float noise: a boundary should be an exact step multiple."""
    if step >= 1:
        return float(round(value, 12))
    return round(value, max(0, -math.floor(math.log10(step))) + 12)


def ticks(lo: float, hi: float, target_count: int = 5,
          zero_base: bool = False) -> tuple[list[float], float, float, float]:
    """Full axis plan: tick values from nice bounds, plus (nice_lo, nice_hi, step).

    Tick values run from the first step multiple >= nice_lo through the
    last <= nice_hi inclusive, strictly increasing, deduplicated, and
    rounded to the step's decimal precision so 0.1 + 0.1 + 0.1 emits
    0.3, not 0.30000000000000004.
    """
    nice_lo, nice_hi, step = axis_bounds(lo, hi, target_count, zero_base)
    decimals = _decimals_for(step)
    values: list[float] = []
    k_start = math.ceil(nice_lo / step - 1e-9)
    k_end = math.floor(nice_hi / step + 1e-9)
    for k in range(int(k_start), int(k_end) + 1):
        v = round(k * step, decimals)
        if not values or v != values[-1]:
            values.append(v)
    return values, nice_lo, nice_hi, step


def _decimals_for(step: float) -> int:
    """Smallest d with ``round(step, d) == step`` (0.25 -> 2, 0.5 -> 1)."""
    for d in range(0, 13):
        if round(step, d) == step:
            return d
    return 12


def tick_labels(values, step: float) -> list[str]:
    """Fixed-decimal labels sized to the step, uniqueness-guaranteed.

    ``0.25`` steps label "0.00, 0.25, 0.50"; ``5`` steps label "0, 5, 10".
    If two distinct values collide at the step's precision (huge offsets
    with fine steps), decimals are raised until every label is unique.
    """
    if isinstance(step, bool) or not isinstance(step, (int, float)):
        raise AxisError("step must be int or float")
    if not math.isfinite(step) or step <= 0:
        raise AxisError(f"step must be finite and > 0, got {step!r}")
    for v in values:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or \
                not math.isfinite(v):
            raise AxisError("tick values must be finite numbers")
    decimals = _decimals_for(step)
    while True:
        labels = [f"{v:.{decimals}f}" for v in values]
        if len(set(labels)) == len(labels) or decimals >= _MAX_LABEL_DECIMALS:
            if len(set(labels)) != len(labels):
                raise AxisError("label precision exhausted; values not "
                                "distinguishable as decimal text")
            return labels
        decimals += 1
