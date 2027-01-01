"""Consistent eval metric rounding (pure Python, stdlib only).

One fixed decimal rule per kind, applied with Decimal ROUND_HALF_UP (not
banker's rounding, so 0.125 -> 0.13 and 83.25% -> 83.3% everywhere):
percent = 1 dp with ``%``, score = 3 dp (0..1, unitless), timing_ms = 1 dp
with ``ms``, timing_s = 2 dp with ``s``. Distinct from ``ft7_metric_unit_fmt``
(canonical unit cleanup/parsing) and ``ft7_stat_delta_fmt`` (signed deltas).
No I/O. Strict L2/L3 air-gap.
"""
import math
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

SCHEMA = "l3-portfolio/ft7-stat-round-rule/v1"

# kind -> (decimal places, suffix, validator)
_RULES = {
    "percent": (1, "%", lambda v: None),
    "score": (3, "", lambda v: _require_range(v, 0, 1, "score")),
    "timing_ms": (1, " ms", lambda v: _require_non_negative(v, "timing_ms")),
    "timing_s": (2, " s", lambda v: _require_non_negative(v, "timing_s")),
}


class StatRoundError(ValueError):
    """Raised for bad values or unknown kinds."""


def _require_range(value, lo, hi, kind):
    if not lo <= value <= hi:
        raise StatRoundError(f"{kind} must be in [{lo}, {hi}], got {value!r}")


def _require_non_negative(value, kind):
    if value < 0:
        raise StatRoundError(f"{kind} must be >= 0, got {value!r}")


def _rule(kind):
    if not isinstance(kind, str) or kind not in _RULES:
        raise StatRoundError(f"unknown kind: {kind!r} (expected one of {sorted(_RULES)})")
    return _RULES[kind]


def _to_decimal(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise StatRoundError(f"value must be a number, got {value!r}")
    if isinstance(value, float) and not math.isfinite(value):
        raise StatRoundError(f"value must be finite, got {value!r}")
    try:
        return Decimal(str(value))
    except InvalidOperation:
        raise StatRoundError(f"value must be a number, got {value!r}") from None


def round_stat(value, kind):
    """Round ``value`` per the fixed rule for ``kind``; returns Decimal."""
    places, _suffix, validate = _rule(kind)
    decimal = _to_decimal(value)
    validate(decimal)
    return decimal.quantize(Decimal(f"1e-{places}"), rounding=ROUND_HALF_UP)


def format_stat(value, kind):
    """Format ``value`` with the fixed decimals and suffix for ``kind``."""
    _places, suffix, _validate = _rule(kind)
    return f"{round_stat(value, kind):f}{suffix}"


def format_stats(rows):
    """Format a batch of ``{label, value, kind}`` rows, preserving order.

    Bad rows are reported (``ok``/``formatted``/``errors``), not raised.
    """
    if not isinstance(rows, (list, tuple)):
        raise StatRoundError("rows must be a list of mappings")
    out = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or "value" not in row or "kind" not in row:
            out.append({"index": index, "label": None, "ok": False,
                        "formatted": None, "errors": ["row needs 'value' and 'kind'"]})
            continue
        try:
            formatted = format_stat(row["value"], row["kind"])
        except StatRoundError as exc:
            out.append({"index": index, "label": row.get("label"), "ok": False,
                        "formatted": None, "errors": [str(exc)]})
        else:
            out.append({"index": index, "label": row.get("label"), "ok": True,
                        "formatted": formatted, "errors": []})
    return out


def render_markdown_table(results):
    """Render formatted rows as a Markdown comparison table."""
    lines = ["| Metric | Value |", "|---|---|"]
    for r in results:
        lines.append(f"| {r.get('label') or r['index']} | "
                     f"{r['formatted'] if r['ok'] else 'ERROR: ' + '; '.join(r['errors'])} |")
    return "\n".join(lines) + "\n"
