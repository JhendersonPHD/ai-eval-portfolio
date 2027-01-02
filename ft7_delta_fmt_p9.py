"""Signed percentage-point delta badges (pure Python, stdlib).

pp-only, delta-first formatter for showcase cards: the caller supplies
an already-computed signed delta in percentage points (``+2.3`` means
2.3 pp higher), not a before/after pair -- ``pp_delta_from_pair`` is
the pair convenience. Distinct from ``ft7_stat_delta_fmt`` (multi-kind
before/after labels) and ``ft7_delta_badge_fmt`` / ``metric_delta_pill``
(relative/percent + HTML pills): this returns direction, trend
(improving/worsening/flat), tone (good/bad/neutral), and arrow in one
plain dict, with an ``epsilon`` dead-band and direction decided on the
*rounded* value so ``0.04`` at 1 decimal reads flat, not up.

Public API:
    format_pp_delta(delta, *, higher_is_better=True, decimals=1,
                    epsilon=0.0) -> dict
    pp_delta_from_pair(before, after, **kwargs) -> dict
    trend_for(delta, *, higher_is_better=True, epsilon=0.0) -> str
    format_pp_deltas(deltas, **kwargs) -> list[dict]
    render_markdown(records) -> str
"""
import math
from decimal import Decimal, ROUND_HALF_UP

SCHEMA = "l3-portfolio/ft7-delta-fmt-p9/v1"
_ARROWS = {"up": "\u25b2", "down": "\u25bc", "flat": "\u2014"}


class DeltaFmtError(ValueError):
    """Raised for bad deltas, decimals, epsilon, or flags."""


def _check_number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise DeltaFmtError(f"{field} must be a finite number, got {value!r}")
    return float(value)


def _check_options(decimals, epsilon, higher_is_better):
    if isinstance(decimals, bool) or not isinstance(decimals, int) \
            or not 0 <= decimals <= 4:
        raise DeltaFmtError(f"decimals must be an int 0..4, got {decimals!r}")
    epsilon = _check_number(epsilon, "epsilon")
    if epsilon < 0:
        raise DeltaFmtError(f"epsilon must be >= 0, got {epsilon!r}")
    if not isinstance(higher_is_better, bool):
        raise DeltaFmtError(f"higher_is_better must be a bool, got {higher_is_better!r}")
    return epsilon


def _rounded(delta, decimals):
    quantum = Decimal(1).scaleb(-decimals)
    return Decimal(str(delta)).quantize(quantum, rounding=ROUND_HALF_UP)


def trend_for(delta, *, higher_is_better=True, epsilon=0.0):
    """Trend word for a signed pp delta: improving / worsening / flat."""
    _check_options(0, epsilon, higher_is_better)
    delta = _check_number(delta, "delta")
    if abs(delta) <= epsilon:
        return "flat"
    if (delta > 0) == higher_is_better:
        return "improving"
    return "worsening"


def format_pp_delta(delta, *, higher_is_better=True, decimals=1, epsilon=0.0):
    """Format a signed pp delta with direction, trend, tone, and arrow.

    Returns ``{schema, delta, text, direction, trend, tone, arrow,
    decimals, epsilon, higher_is_better}``. ``text`` is always signed
    (``+2.3 pp`` / ``-1.0 pp`` / ``0.0 pp``). Direction is decided on
    the half-up rounded value, so a delta that rounds to zero is flat.
    """
    epsilon = _check_options(decimals, epsilon, higher_is_better)
    delta = _check_number(delta, "delta")
    rounded = _rounded(delta, decimals)
    if rounded == 0 or abs(delta) <= epsilon:
        direction = "flat"
    else:
        direction = "up" if rounded > 0 else "down"
    if direction == "flat":
        trend, tone = "flat", "neutral"
    elif (direction == "up") == higher_is_better:
        trend, tone = "improving", "good"
    else:
        trend, tone = "worsening", "bad"
    sign = "" if direction == "flat" else ("+" if direction == "up" else "-")
    text = f"{sign}{abs(rounded):.{decimals}f} pp"
    return {"schema": SCHEMA, "delta": delta, "text": text,
            "direction": direction, "trend": trend, "tone": tone,
            "arrow": _ARROWS[direction], "decimals": decimals,
            "epsilon": epsilon, "higher_is_better": higher_is_better}


def pp_delta_from_pair(before, after, **kwargs):
    """pp delta badge for a before/after pair (``after - before``)."""
    before = _check_number(before, "before")
    after = _check_number(after, "after")
    return format_pp_delta(after - before, **kwargs)


def format_pp_deltas(deltas, **kwargs):
    """Format an iterable of signed pp deltas, preserving order."""
    if isinstance(deltas, (str, bytes)) or not isinstance(deltas, (list, tuple)):
        raise DeltaFmtError(f"deltas must be a list or tuple, got {deltas!r}")
    return [format_pp_delta(d, **kwargs) for d in deltas]


def render_markdown(records):
    """Render pp-delta records as a Markdown table."""
    lines = ["## Percentage-point deltas", "",
             "| delta | text | direction | trend | tone |",
             "|---|---|---|---|---|"]
    for record in records:
        lines.append(f"| {record['delta']} | `{record['text']}` | "
                     f"{record['direction']} | {record['trend']} | {record['tone']} |")
    return "\n".join(lines) + "\n"
