"""Case-study metric unit cleaner (pure Python, stdlib only).

Standardizes the four units used across comparison tables -- ``ms``, ``%``,
``x`` (multiplier/speedup), and ``tokens`` -- from messy inputs (aliases,
suffixed strings, ``k``/``M`` token abbreviations) into one canonical form
per unit. No I/O. Distinct from ``metric_unit_fmt`` (percent/pp/latency/
count/ratio dispatch, no ``x``/token scaling, no string parsing) and
``ft7_stat_delta_fmt`` (deltas). Strict L2/L3 air-gap.
"""
import math
import re

SCHEMA = "l3-portfolio/ft7-metric-unit-fmt/v1"

_UNITS = {
    "ms": "ms", "millisecond": "ms", "milliseconds": "ms",
    "%": "%", "pct": "%", "percent": "%", "percentage": "%",
    "x": "x", "×": "x", "multiplier": "x", "speedup": "x",
    "tokens": "tokens", "token": "tokens", "tok": "tokens",
}

_NUM = r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_PARSE_RE = re.compile(
    rf"^\s*({_NUM})\s*(k|m|b|ms|milliseconds?|%|pct|percent|percentage|×|x|multiplier|speedup|tokens?|tok)?(?:\s*tokens?)?\s*$",
    re.IGNORECASE,
)


class MetricUnitError(ValueError):
    """Raised for bad values, unknown units, or unparseable strings."""


def normalize_unit(unit):
    """Map a unit alias to its canonical form: ms, %, x, or tokens."""
    if not isinstance(unit, str) or not unit.strip():
        raise MetricUnitError(f"unit must be a non-empty string, got {unit!r}")
    try:
        return _UNITS[unit.strip().lower()]
    except KeyError:
        raise MetricUnitError(f"unknown unit: {unit!r}") from None


def _check_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise MetricUnitError(f"value must be a number, got {value!r}")
    if isinstance(value, float) and not math.isfinite(value):
        raise MetricUnitError(f"value must be finite, got {value!r}")
    return value


def _fmt_ms(value):
    _check_number(value)
    if value < 0:
        raise MetricUnitError(f"ms must be >= 0, got {value!r}")
    return f"{int(value)} ms" if float(value).is_integer() else f"{value:.1f} ms"


def _fmt_percent(value):
    _check_number(value)
    return f"{value:.1f}%"


def _fmt_x(value):
    _check_number(value)
    if value < 0:
        raise MetricUnitError(f"x must be >= 0, got {value!r}")
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return f"{text}x"


def _fmt_tokens(value):
    _check_number(value)
    if value < 0 or not float(value).is_integer():
        raise MetricUnitError(f"tokens must be a non-negative integer, got {value!r}")
    n = int(value)
    if n >= 1_000_000_000:
        return f"{n / 1e9:.2f}B tokens"
    if n >= 1_000_000:
        return f"{n / 1e6:.2f}M tokens"
    return f"{n:,} tokens"


_FORMATTERS = {"ms": _fmt_ms, "%": _fmt_percent, "x": _fmt_x, "tokens": _fmt_tokens}


def format_metric(value, unit):
    """Format ``value`` in canonical form for ``unit`` (alias accepted)."""
    return _FORMATTERS[normalize_unit(unit)](value)


def parse_metric_string(text):
    """Parse ``"83.3%"``, ``"347 ms"``, ``"2.5x"``, ``"1.2M tokens"``.

    Returns ``(value, canonical_unit)``. Token suffixes ``k``/``M``/``B``
    scale the value; a bare number is rejected (unit required).
    """
    if not isinstance(text, str) or not text.strip():
        raise MetricUnitError(f"metric string must be non-empty, got {text!r}")
    match = _PARSE_RE.match(text)
    if not match:
        raise MetricUnitError(f"unparseable metric string: {text!r}")
    raw, suffix = match.group(1), (match.group(2) or "").lower()
    if not suffix:
        raise MetricUnitError(f"missing unit in metric string: {text!r}")
    value = float(raw.replace(",", ""))
    if suffix in ("k", "m", "b"):
        value *= {"k": 1e3, "m": 1e6, "b": 1e9}[suffix]
        return value, "tokens"
    return value, normalize_unit(suffix)


def clean_metric(value, unit=None):
    """Clean a number+unit or a suffixed string into canonical form.

    ``unit`` is required for numeric input; for string input it may be
    omitted (parsed from the string) or given to cross-check the parsed unit.
    """
    if isinstance(value, str):
        parsed, parsed_unit = parse_metric_string(value)
        if unit is not None and normalize_unit(unit) != parsed_unit:
            raise MetricUnitError(
                f"unit mismatch: string implies {parsed_unit}, got {unit!r}")
        return format_metric(parsed, parsed_unit)
    if unit is None:
        raise MetricUnitError("unit is required for numeric values")
    return format_metric(value, unit)


def clean_metric_units(rows):
    """Clean a comparison-table batch of ``{label, value, unit?}`` dicts.

    Returns one result dict per row (``ok``/``formatted``/``errors``),
    preserving order; bad rows are reported, not raised.
    """
    if not isinstance(rows, (list, tuple)):
        raise MetricUnitError("rows must be a list of mappings")
    out = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or "value" not in row:
            out.append({"index": index, "label": None, "ok": False,
                        "formatted": None, "errors": ["row needs a 'value'"]})
            continue
        try:
            formatted = clean_metric(row["value"], row.get("unit"))
        except MetricUnitError as exc:
            out.append({"index": index, "label": row.get("label"), "ok": False,
                        "formatted": None, "errors": [str(exc)]})
        else:
            out.append({"index": index, "label": row.get("label"), "ok": True,
                        "formatted": formatted, "errors": []})
    return out


def render_markdown_table(results):
    """Render cleaned rows as a Markdown comparison table."""
    lines = ["| Metric | Value |", "|---|---|"]
    for r in results:
        lines.append(f"| {r.get('label') or r['index']} | "
                     f"{r['formatted'] if r['ok'] else 'ERROR: ' + '; '.join(r['errors'])} |")
    return "\n".join(lines) + "\n"
