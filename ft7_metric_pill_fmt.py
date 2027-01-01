"""Benchmark metric badge/pill formatter (pure Python, stdlib only).

One consistent rounding policy for showcase latency, score, and delta
pills. Distinct from ``metric_unit_fmt`` (bare unit strings, Python
round-half-even) and ``metric_delta_pill`` (before/after delta records):
here every pill is a dict ``{schema, kind, text, tone, value}`` with
``Decimal`` ROUND_HALF_UP quantization, a tone (good/bad/warn/flat/
neutral), and HTML/text renderers.

Rounding policy (all half-up, never banker's):
    latency: <1000 ms -> ``347.3 ms`` (1 decimal); >=1000 ms ->
             ``1.23 s`` (2 decimals).
    score:   fraction 0..1 (or percent 0..100 with scale="percent")
             -> ``83.3%`` (1 decimal).
    delta:   relative -> signed ``+3.2%``; pp -> signed ``+3.2 pp``;
             latency -> signed ms/s with the latency rules above.

Public API:
    format_latency_pill(ms, *, label=None) -> dict
    format_score_pill(value, *, scale="fraction", label=None) -> dict
    format_delta_pill(before, after, *, kind="relative",
                      higher_is_better=None, label=None) -> dict
    format_pill(kind, value, **kwargs) -> dict
    render_pill_html(pill) -> str
    render_pill_text(pill) -> str
    build_pills(entries) -> list[dict]
    render_markdown(pills) -> str

Strict L2/L3 air-gap: no lane/host/private terms.
"""
import html
import math
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

SCHEMA = "l3-portfolio/ft7-metric-pill-fmt/v1"
_KINDS = ("latency", "score", "delta")
_DELTA_KINDS = ("relative", "pp", "latency")


class PillError(ValueError):
    """Raised for bad values, scales, delta kinds, or entries."""


def _decimal(value, field="value"):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PillError(f"{field} must be a number, got {type(value).__name__}")
    if isinstance(value, float) and not math.isfinite(value):
        raise PillError(f"{field} must be finite, got {value!r}")
    try:
        return Decimal(str(value))
    except InvalidOperation:
        raise PillError(f"{field} is not numeric: {value!r}") from None


def _quantize(number, places):
    return number.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _fmt_fixed(number, places):
    """Fixed-decimal string, normalizing -0 to 0."""
    text = f"{_quantize(number, places):.{places}f}"
    return "0" + text[1:] if text.startswith("-0") and set(text[1:]) <= {"0", "."} else text


def _fmt_latency_ms(ms):
    """Latency text from a Decimal ms value (sign preserved by caller)."""
    if abs(ms) >= 1000:
        return f"{_fmt_fixed(ms / Decimal(1000), 2)} s"
    return f"{_fmt_fixed(ms, 1)} ms"


def _pill(kind, text, tone, value, label=None):
    display = f"{label}: {text}" if label else text
    return {"schema": SCHEMA, "kind": kind, "text": display,
            "tone": tone, "value": value}


def _check_label(label):
    if label is not None and (not isinstance(label, str) or not label.strip()):
        raise PillError("label must be a non-empty str or None")
    return label.strip() if isinstance(label, str) else None


def format_latency_pill(ms, *, label=None):
    """Latency pill for a non-negative millisecond value; tone neutral."""
    value = _decimal(ms, "ms")
    if value < 0:
        raise PillError(f"latency must be >= 0, got {ms!r}")
    return _pill("latency", _fmt_latency_ms(value), "neutral", float(value),
                 _check_label(label))


def format_score_pill(value, *, scale="fraction", label=None):
    """Score pill: fraction 0..1 or percent 0..100 -> ``83.3%``.

    Tone: >=0.8 good, >=0.5 warn, else bad (fraction scale).
    """
    if scale not in ("fraction", "percent"):
        raise PillError(f"scale must be 'fraction' or 'percent', got {scale!r}")
    number = _decimal(value, "score")
    if scale == "fraction":
        if not Decimal(0) <= number <= Decimal(1):
            raise PillError(f"fraction score must be in [0, 1], got {value!r}")
        percent = number * Decimal(100)
        tone = "good" if number >= Decimal("0.8") else "warn" if number >= Decimal("0.5") else "bad"
    else:
        if not Decimal(0) <= number <= Decimal(100):
            raise PillError(f"percent score must be in [0, 100], got {value!r}")
        percent = number
        tone = "good" if number >= Decimal(80) else "warn" if number >= Decimal(50) else "bad"
    return _pill("score", f"{_fmt_fixed(percent, 1)}%", tone, float(number),
                 _check_label(label))


def format_delta_pill(before, after, *, kind="relative", higher_is_better=None, label=None):
    """Signed delta pill for before -> after.

    ``kind``: ``relative`` (signed %), ``pp`` (signed percentage points),
    ``latency`` (signed ms/s). ``higher_is_better`` defaults True except
    latency (False). Zero delta -> tone ``flat``; improvement -> ``good``.
    """
    if kind not in _DELTA_KINDS:
        raise PillError(f"kind must be one of {_DELTA_KINDS}, got {kind!r}")
    if higher_is_better is None:
        higher_is_better = kind != "latency"
    if not isinstance(higher_is_better, bool):
        raise PillError(f"higher_is_better must be bool, got {higher_is_better!r}")
    b, a = _decimal(before, "before"), _decimal(after, "after")
    if kind == "relative":
        if b == 0:
            raise PillError("relative delta needs a non-zero before value")
        delta = (a - b) / b * Decimal(100)
        text = f"{_fmt_fixed(delta, 1)}%"
        if delta == 0:
            text = "0.0%"
        elif delta > 0:
            text = f"+{text}"
    elif kind == "pp":
        delta = a - b
        text = f"{_fmt_fixed(delta, 1)} pp"
        if delta == 0:
            text = "0.0 pp"
        elif delta > 0:
            text = f"+{text}"
    else:
        if b < 0 or a < 0:
            raise PillError("latency delta values must be >= 0")
        delta = a - b
        text = _fmt_latency_ms(delta)
        if delta > 0 and not text.startswith("-"):
            text = f"+{text}"
        elif delta == 0:
            text = "0.0 ms"
    tone = "flat" if delta == 0 else "good" if (delta > 0) == higher_is_better else "bad"
    return _pill("delta", text, tone, float(delta), _check_label(label))


def format_pill(kind, value, **kwargs):
    """Dispatch: latency/score take ``value``; delta takes before/after."""
    if kind == "latency":
        return format_latency_pill(value, **kwargs)
    if kind == "score":
        return format_score_pill(value, **kwargs)
    if kind == "delta":
        try:
            before, after = value
        except (TypeError, ValueError):
            raise PillError("delta value must be a (before, after) pair") from None
        return format_delta_pill(before, after, **kwargs)
    raise PillError(f"kind must be one of {_KINDS}, got {kind!r}")


def render_pill_html(pill):
    """Render a pill dict as an accessible ``<span>``."""
    if not isinstance(pill, dict) or "text" not in pill or "kind" not in pill:
        raise PillError("pill must be a dict from a format_*_pill call")
    return (f'<span class="metric-pill metric-pill--{html.escape(str(pill.get("tone", "neutral")))}" '
            f'data-kind="{html.escape(str(pill["kind"]))}" '
            f'data-tone="{html.escape(str(pill.get("tone", "neutral")))}" '
            f'aria-label="{html.escape(str(pill["text"]))}">{html.escape(str(pill["text"]))}</span>')


def render_pill_text(pill):
    """Plain-text form of a pill dict."""
    if not isinstance(pill, dict) or "text" not in pill:
        raise PillError("pill must be a dict from a format_*_pill call")
    return str(pill["text"])


def build_pills(entries):
    """Build pills from ``{kind, value, ...kwargs}`` entry dicts."""
    try:
        records = list(entries)
    except TypeError:
        raise PillError(f"entries must be iterable, got {type(entries).__name__}") from None
    pills = []
    for entry in records:
        if not isinstance(entry, dict) or "kind" not in entry or "value" not in entry:
            raise PillError("each entry must be a dict with 'kind' and 'value'")
        kwargs = {k: v for k, v in entry.items() if k not in ("kind", "value")}
        pills.append(format_pill(entry["kind"], entry["value"], **kwargs))
    return pills


def render_markdown(pills):
    """Render pills as a Markdown list (``- kind (tone): text``)."""
    lines = [f"# Metric pills ({len(pills)})", ""]
    if not pills:
        lines.append("_No metric pills._")
    else:
        for pill in pills:
            lines.append(f"- {pill['kind']} ({pill['tone']}): `{pill['text']}`")
    return "\n".join(lines) + "\n"
