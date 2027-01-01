"""Showcase comparison delta label (pure Python, stdlib only).

Renders baseline-vs-new metric deltas as plain words, not just signs:
``"up 3.3% from baseline"``, ``"down 100.0 ms from baseline"``,
``"unchanged from baseline"``. Distinct from ``ft7_metric_pill_fmt``
(tone pills) and ``metric_delta_pill`` (before/after records): this
one returns a sentence label plus a short signed form, a direction
(``up``/``down``/``flat``), and whether the change improved the metric.

Public API:
    format_delta_label(baseline, current, *, kind="relative",
                       higher_is_better=None, unit=None, decimals=1,
                       baseline_label="baseline") -> dict
    render_delta_html(record) -> str
    build_delta_labels(entries) -> list[dict]
    render_markdown(records) -> str

Kinds: ``relative`` (signed %), ``pp`` (signed percentage points),
``absolute`` (signed number, optional ``unit``), ``latency`` (signed
ms, or seconds at >=1000 ms), ``score`` (fractions 0..1 -> pp).
All rounding is Decimal ROUND_HALF_UP. ``higher_is_better`` defaults
True except latency (False). Strict L2/L3 air-gap.
"""
import html
import math
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

SCHEMA = "l3-portfolio/ft7-stat-delta-fmt/v1"
_KINDS = ("relative", "pp", "absolute", "latency", "score")


class DeltaLabelError(ValueError):
    """Raised for bad values, kinds, units, or entries."""


def _decimal(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DeltaLabelError(f"{field} must be a number, got {type(value).__name__}")
    if isinstance(value, float) and not math.isfinite(value):
        raise DeltaLabelError(f"{field} must be finite, got {value!r}")
    try:
        return Decimal(str(value))
    except InvalidOperation:
        raise DeltaLabelError(f"{field} is not numeric: {value!r}") from None


def _fixed(number, places):
    """Fixed-decimal string (half-up), normalizing -0 to 0."""
    text = f"{number.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP):.{places}f}"
    return "0" + text[1:] if text.startswith("-0") and set(text[1:]) <= {"0", "."} else text


def _latency_text(delta, *, signed):
    """Signed/unsigned latency magnitude; seconds at >=1000 ms."""
    if abs(delta) >= 1000:
        text = f"{_fixed(delta / Decimal(1000), 2)} s"
    else:
        text = f"{_fixed(delta, 1)} ms"
    return f"+{text}" if signed and delta > 0 else text


def format_delta_label(baseline, current, *, kind="relative", higher_is_better=None,
                      unit=None, decimals=1, baseline_label="baseline"):
    """Delta label for ``current`` vs ``baseline``.

    Returns ``{schema, kind, text, short, direction, improved, delta}``
    where ``delta`` is the signed magnitude in the kind's units
    (% for relative, pp for pp/score, ms for latency, raw for absolute).
    """
    if kind not in _KINDS:
        raise DeltaLabelError(f"kind must be one of {_KINDS}, got {kind!r}")
    if isinstance(decimals, bool) or not isinstance(decimals, int) or decimals < 0:
        raise DeltaLabelError(f"decimals must be a non-negative int, got {decimals!r}")
    if unit is not None and (not isinstance(unit, str) or not unit.strip()):
        raise DeltaLabelError("unit must be a non-empty str or None")
    if not isinstance(baseline_label, str) or not baseline_label.strip():
        raise DeltaLabelError("baseline_label must be a non-empty str")
    if higher_is_better is None:
        higher_is_better = kind != "latency"
    if not isinstance(higher_is_better, bool):
        raise DeltaLabelError(f"higher_is_better must be bool, got {higher_is_better!r}")
    base, cur = _decimal(baseline, "baseline"), _decimal(current, "current")

    if kind == "relative":
        if base == 0:
            raise DeltaLabelError("relative delta needs a non-zero baseline")
        delta = (cur - base) / base * Decimal(100)
        magnitude = f"{_fixed(abs(delta), decimals)}%"
    elif kind == "pp":
        delta = cur - base
        magnitude = f"{_fixed(abs(delta), decimals)} pp"
    elif kind == "absolute":
        delta = cur - base
        magnitude = _fixed(abs(delta), decimals)
        if unit:
            magnitude += f" {unit.strip()}"
    elif kind == "latency":
        if base < 0 or cur < 0:
            raise DeltaLabelError("latency values must be >= 0")
        delta = cur - base
        magnitude = _latency_text(abs(delta), signed=False)
    else:  # score: fractions 0..1, reported in percentage points
        if not (Decimal(0) <= base <= Decimal(1) and Decimal(0) <= cur <= Decimal(1)):
            raise DeltaLabelError("score values must be fractions in [0, 1]")
        delta = (cur - base) * Decimal(100)
        magnitude = f"{_fixed(abs(delta), decimals)} pp"

    direction = "up" if delta > 0 else "down" if delta < 0 else "flat"
    if direction == "flat":
        text, short = f"unchanged from {baseline_label}", "0"
        if kind == "relative":
            short = f"0.{'0' * decimals}%" if decimals else "0%"
        elif kind in ("pp", "score"):
            short = f"0.{'0' * decimals} pp" if decimals else "0 pp"
        elif kind == "latency":
            short = "0.0 ms"
        improved = None
    else:
        word = "up" if direction == "up" else "down"
        text = f"{word} {magnitude} from {baseline_label}"
        short = f"+{magnitude}" if direction == "up" else f"-{magnitude}"
        improved = (delta > 0) == higher_is_better
    return {"schema": SCHEMA, "kind": kind, "text": text, "short": short,
            "direction": direction, "improved": improved, "delta": float(delta)}


def render_delta_html(record):
    """Render a delta record as an accessible ``<span>``."""
    if not isinstance(record, dict) or "text" not in record or "direction" not in record:
        raise DeltaLabelError("record must be a dict from format_delta_label")
    tone = "good" if record.get("improved") is True else "bad" if record.get("improved") is False else "flat"
    return (f'<span class="stat-delta stat-delta--{tone}" data-direction="{html.escape(str(record["direction"]))}" '
            f'data-kind="{html.escape(str(record.get("kind", "")))}" '
            f'aria-label="{html.escape(str(record["text"]))}">{html.escape(str(record["text"]))}</span>')


def build_delta_labels(entries):
    """Build delta records from ``{baseline, current, ...kwargs}`` entries."""
    try:
        records = list(entries)
    except TypeError:
        raise DeltaLabelError(f"entries must be iterable, got {type(entries).__name__}") from None
    labels = []
    for entry in records:
        if not isinstance(entry, dict) or "baseline" not in entry or "current" not in entry:
            raise DeltaLabelError("each entry must be a dict with 'baseline' and 'current'")
        kwargs = {k: v for k, v in entry.items() if k not in ("baseline", "current")}
        labels.append(format_delta_label(entry["baseline"], entry["current"], **kwargs))
    return labels


def render_markdown(records):
    """Render delta records as a Markdown list."""
    lines = [f"# Delta labels ({len(records)})", ""]
    if not records:
        lines.append("_No delta labels._")
    else:
        for record in records:
            lines.append(f"- {record['kind']} ({record['direction']}): `{record['text']}`")
    return "\n".join(lines) + "\n"
