"""Metric unit normalizer (pure Python, stdlib).

Formats latency, memory, and percentages with consistent
auto-scaling: latency in ms below 1000, seconds at/above 1000 ms;
memory in binary units (KiB/MiB/GiB/TiB) from a byte count;
percentages as ``%`` with fraction-vs-percent-value disambiguation.
Distinct from ``metric_unit_fmt`` (ms-only latency, no memory) and
``ft7_metric_unit_fmt`` (ms/percent/x/tokens, no memory, no
seconds): this one scales every family and parses back.

Public API:
    format_latency(ms) -> str
    format_memory(bytes) -> str
    format_percent(value, *, percent_value=False) -> str
    parse_latency(text) -> float (ms)
    parse_memory(text) -> int (bytes)
    parse_percent(text) -> float (fraction)
    normalize_metric(value, kind) -> str
    render_markdown(rows) -> str
"""
import re

SCHEMA = "l3-portfolio/ft7-unit-nm-q13/v1"
_MEMORY_UNITS = (("TiB", 1024 ** 4), ("GiB", 1024 ** 3),
                 ("MiB", 1024 ** 2), ("KiB", 1024), ("B", 1))
_MEMORY_FACTORS = {name.lower(): factor for name, factor in _MEMORY_UNITS}
_MEMORY_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(B|KiB|MiB|GiB|TiB)\s*$",
                        re.IGNORECASE)
_LATENCY_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(ms|s)\s*$", re.IGNORECASE)
_PERCENT_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*%\s*$")


class UnitNmError(ValueError):
    """Raised for bad values, units, or kinds."""


def _check_number(value, name="value"):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or value != value or value in (float("inf"), float("-inf")):
        raise UnitNmError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _trim(x, decimals=3):
    text = f"{x:.{decimals}f}".rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


def format_latency(ms):
    """Format milliseconds, switching to seconds at >= 1000 ms."""
    value = _check_number(ms, "ms")
    if value < 0:
        raise UnitNmError(f"latency must be >= 0, got {ms!r}")
    if value >= 1000:
        return f"{_trim(value / 1000.0)} s"
    return f"{_trim(value)} ms"


def format_memory(nbytes):
    """Format a byte count in the largest binary unit that fits."""
    value = _check_number(nbytes, "nbytes")
    if value < 0:
        raise UnitNmError(f"memory must be >= 0, got {nbytes!r}")
    for name, factor in _MEMORY_UNITS:
        if value >= factor:
            return f"{_trim(value / factor)} {name}"
    return f"{_trim(value)} B"


def format_percent(value, *, percent_value=False):
    """Format a fraction (0.87 -> '87%') or a percent value (87 -> '87%')."""
    number = _check_number(value, "value")
    if number < 0:
        raise UnitNmError(f"percent must be >= 0, got {value!r}")
    percent = number if percent_value else number * 100.0
    if percent > 100 and not percent_value:
        raise UnitNmError(f"fraction percent must be <= 1, got {value!r}")
    return f"{_trim(percent)}%"


def parse_latency(text):
    """Parse '250 ms' / '1.5 s' back to milliseconds."""
    if not isinstance(text, str):
        raise UnitNmError(f"latency must be a string, got {text!r}")
    match = _LATENCY_RE.match(text)
    if not match:
        raise UnitNmError(f"unrecognized latency: {text!r}")
    value = float(match.group(1))
    return value * 1000.0 if match.group(2).lower() == "s" else value


def parse_memory(text):
    """Parse '512 MiB' / '1.5 GiB' back to whole bytes."""
    if not isinstance(text, str):
        raise UnitNmError(f"memory must be a string, got {text!r}")
    match = _MEMORY_RE.match(text)
    if not match:
        raise UnitNmError(f"unrecognized memory: {text!r}")
    factor = _MEMORY_FACTORS[match.group(2).lower()]
    return int(round(float(match.group(1)) * factor))


def parse_percent(text):
    """Parse '87%' back to a fraction (0.87)."""
    if not isinstance(text, str):
        raise UnitNmError(f"percent must be a string, got {text!r}")
    match = _PERCENT_RE.match(text)
    if not match:
        raise UnitNmError(f"unrecognized percent: {text!r}")
    return float(match.group(1)) / 100.0


def normalize_metric(value, kind, **kwargs):
    """Dispatch to the formatter for ``kind`` in latency|memory|percent."""
    if kind == "latency":
        return format_latency(value)
    if kind == "memory":
        return format_memory(value)
    if kind == "percent":
        return format_percent(value, **kwargs)
    raise UnitNmError(f"kind must be latency|memory|percent, got {kind!r}")


def render_markdown(rows):
    """Render ``[{label, value, kind, ...}]`` rows as a Markdown table."""
    lines = ["## Normalized metrics", "",
             "| label | value | kind | normalized |", "|---|---|---|---|"]
    for row in rows:
        extra = {k: v for k, v in row.items()
                 if k not in ("label", "value", "kind")}
        normalized = normalize_metric(row["value"], row["kind"], **extra)
        lines.append(f"| {row['label']} | {row['value']} | {row['kind']} | "
                     f"`{normalized}` |")
    return "\n".join(lines) + "\n"
