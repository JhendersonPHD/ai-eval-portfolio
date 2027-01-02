"""Demo-card benchmark metric badge formatter (pure stdlib).

Formats one benchmark metric into a portfolio project-card badge with
exact, metric-specific rounding and a unit label. Distinct from
``ft7_metric_pill_fmt`` (single-kind latency/score/delta pills) and
``ft7_metric_unit_fmt`` (cleaning a number+unit pair): this module is
keyed by metric name, carries per-metric range/tone rules, and formats
whole cards (``metrics`` dict or ``badges`` list) at once.

Rounding is Decimal half-up on ``str(value)`` (no binary-float drift),
``-0`` is normalized to ``0``, and every badge carries
``{schema, metric, label, text, tone, value, unit, decimals}``.
"""
import html
import math
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

SCHEMA = "l3-portfolio/ft7-bdg-fmt-r56/v1"

# metric -> (kind, display label, unit, good_at, warn_at)
# good_at/warn_at are thresholds on the *displayed* scale (percent points
# for fraction metrics, raw value otherwise); higher is better for all
# registered metrics except latency_ms / cost_usd, where lower is better.
_SPECS = {
    "accuracy": ("fraction", "Accuracy", "%", 80.0, 50.0),
    "f1_score": ("fraction", "F1 score", "%", 80.0, 50.0),
    "pass_rate": ("fraction", "Pass rate", "%", 80.0, 50.0),
    "success_rate": ("fraction", "Success rate", "%", 80.0, 50.0),
    "hallucination_rate": ("fraction", "Hallucination rate", "%", 10.0, 25.0),
    "latency_ms": ("latency_ms", "Latency", "ms", 200.0, 1000.0),
    "throughput_tok_s": ("throughput", "Throughput", "tok/s", 100.0, 20.0),
    "requests_per_sec": ("throughput", "Requests", "req/s", 100.0, 20.0),
    "eval_count": ("count", "Evals run", "", None, None),
    "sample_count": ("count", "Samples", "", None, None),
    "speedup": ("ratio", "Speedup", "x", 2.0, 1.0),
    "cost_usd": ("money", "Cost", "$", 1.0, 10.0),
    "score_0_100": ("score100", "Score", "/100", 80.0, 50.0),
    "percent_points": ("percent_points", "Percent", "%", 80.0, 50.0),
}
_KINDS = {"fraction", "percent_points", "score100", "latency_ms",
          "throughput", "count", "ratio", "money"}


class BadgeError(ValueError):
    """Raised for unknown metrics, bad values, or bad card shapes."""


def _decimal(value, field="value"):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BadgeError(f"{field} is not numeric: {value!r}")
    if isinstance(value, float) and not math.isfinite(value):
        raise BadgeError(f"{field} is not finite: {value!r}")
    try:
        return Decimal(str(value))
    except InvalidOperation:
        raise BadgeError(f"{field} is not numeric: {value!r}") from None


def _quantize(number, places):
    return number.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _fixed(number, places):
    """Fixed-decimal string, normalizing -0 to 0."""
    text = f"{_quantize(number, places):.{places}f}"
    if text.startswith("-") and set(text[1:]) <= {"0", "."}:
        text = text[1:]
    return text


def _check_range(kind, number, metric):
    if kind == "fraction" and not Decimal(0) <= number <= Decimal(1):
        raise BadgeError(f"{metric} fraction must be in [0, 1], got {number}")
    if kind in ("percent_points", "score100") and not Decimal(0) <= number <= Decimal(100):
        raise BadgeError(f"{metric} must be in [0, 100], got {number}")
    if kind in ("latency_ms", "throughput", "count") and number < 0:
        raise BadgeError(f"{metric} must be >= 0, got {number}")
    if kind == "count" and number != number.to_integral_value():
        raise BadgeError(f"{metric} must be an integer, got {number}")
    if kind == "ratio" and number <= 0:
        raise BadgeError(f"{metric} must be > 0, got {number}")


def _fmt(kind, number):
    """Return (text, unit, decimals) for a validated Decimal."""
    if kind == "fraction":
        return f"{_fixed(number * 100, 1)}%", "%", 1
    if kind == "percent_points":
        return f"{_fixed(number, 1)}%", "%", 1
    if kind == "score100":
        return f"{_fixed(number, 1)}/100", "/100", 1
    if kind == "latency_ms":
        if number >= 1000:
            return f"{_fixed(number / 1000, 2)} s", "s", 2
        return f"{_fixed(number, 1)} ms", "ms", 1
    if kind == "throughput":
        if number >= 1_000_000:
            return f"{_fixed(number / 1_000_000, 1)}M/s", "M/s", 1
        if number >= 1000:
            return f"{_fixed(number / 1000, 1)}k/s", "k/s", 1
        return f"{_fixed(number, 1)}/s", "/s", 1
    if kind == "count":
        n = int(number)
        if n >= 1_000_000:
            text = _fixed(Decimal(n) / 1_000_000, 1)
            return f"{text.rstrip('0').rstrip('.')}M", "M", 1
        return f"{n:,}", "", 0
    if kind == "ratio":
        return f"{_fixed(number, 2)}x", "x", 2
    if kind == "money":
        return f"${_fixed(number, 2)}", "$", 2
    raise BadgeError(f"unknown kind: {kind!r}")  # pragma: no cover


def _tone(metric, kind, spec, displayed):
    """good/warn/neutral from thresholds; lower-is-better metrics invert."""
    _, _, _, good_at, warn_at = spec
    if good_at is None:
        return "neutral"
    if metric in ("latency_ms", "money", "hallucination_rate"):
        if displayed <= good_at:
            return "good"
        return "warn" if displayed <= warn_at else "neutral"
    if displayed >= good_at:
        return "good"
    return "warn" if displayed >= warn_at else "neutral"


def format_badge(metric, value, *, label=None, tone=None):
    """Format one metric value as a badge dict.

    ``metric`` must be a registered key (see ``METRIC_SPECS``).
    ``label`` overrides the display label; ``tone`` overrides the
    threshold-derived tone. Raises ``BadgeError`` on unknown metric,
    non-numeric/non-finite value, or out-of-range value.
    """
    if not isinstance(metric, str) or metric not in _SPECS:
        raise BadgeError(f"unknown metric: {metric!r} (known: {sorted(_SPECS)})")
    if label is not None and (not isinstance(label, str) or not label.strip()
                              or "\n" in label):
        raise BadgeError("label must be a non-empty single-line str or None")
    if tone is not None and tone not in ("good", "warn", "neutral", "bad"):
        raise BadgeError(f"tone must be good/warn/neutral/bad, got {tone!r}")
    spec = _SPECS[metric]
    kind = spec[0]
    number = _decimal(value)
    _check_range(kind, number, metric)
    text, unit, decimals = _fmt(kind, number)
    # Tone thresholds compare on the displayed scale: percent points for
    # fractions, seconds for latency >= 1000 ms, raw value otherwise.
    if kind == "fraction":
        displayed = float(_quantize(number * 100, 1))
    elif kind == "latency_ms" and number >= 1000:
        displayed = float(_quantize(number / 1000, 2)) * 1000
    else:
        displayed = float(number)
    return {
        "schema": SCHEMA,
        "metric": metric,
        "label": (label.strip() if label else spec[1]),
        "text": text,
        "tone": tone if tone is not None else _tone(metric, kind, spec, displayed),
        "value": value,
        "unit": unit,
        "decimals": decimals,
    }


def format_badge_text(metric, value, **kwargs):
    """Plain-text form of ``format_badge``: ``"Accuracy: 83.5%"``."""
    badge = format_badge(metric, value, **kwargs)
    return f"{badge['label']}: {badge['text']}"


def format_card_badges(card):
    """Format all badges on one project card dict.

    Accepts ``card["metrics"]`` as ``{metric: value}`` or
    ``card["badges"]`` as a list of ``{metric, value, label?, tone?}``.
    Exactly one of the two must be present and non-empty.
    """
    if not isinstance(card, dict):
        raise BadgeError(f"card must be a dict, got {type(card).__name__}")
    metrics, badges = card.get("metrics"), card.get("badges")
    if metrics is not None and badges is not None:
        raise BadgeError("card has both 'metrics' and 'badges'; use one")
    if isinstance(metrics, dict) and metrics:
        return [format_badge(m, v) for m, v in metrics.items()]
    if isinstance(badges, list) and badges:
        out = []
        for entry in badges:
            if not isinstance(entry, dict) or "metric" not in entry or "value" not in entry:
                raise BadgeError(f"badge entry needs metric+value: {entry!r}")
            out.append(format_badge(entry["metric"], entry["value"],
                                    label=entry.get("label"), tone=entry.get("tone")))
        return out
    raise BadgeError("card needs non-empty 'metrics' dict or 'badges' list")


def build_badges_html(badges):
    """Render badge dicts as accessible ``<span>`` badges (escaped)."""
    parts = []
    for badge in badges:
        parts.append(
            f'<span class="badge badge-{html.escape(str(badge["tone"]))}" '
            f'data-metric="{html.escape(str(badge["metric"]))}" '
            f'aria-label="{html.escape(str(badge["label"]))}: '
            f'{html.escape(str(badge["text"]))}">'
            f'{html.escape(str(badge["label"]))}: '
            f'{html.escape(str(badge["text"]))}</span>')
    return "".join(parts)


def render_markdown(badges):
    """Render badge dicts as a Markdown list."""
    lines = ["# Demo card badges", ""]
    for badge in badges:
        lines.append(f"- {badge['label']}: {badge['text']} ({badge['tone']})")
    return "\n".join(lines) + "\n"


METRIC_SPECS = {name: {"kind": spec[0], "label": spec[1], "unit": spec[2],
                       "good_at": spec[3], "warn_at": spec[4]}
                for name, spec in _SPECS.items()}

__all__ = ["SCHEMA", "METRIC_SPECS", "BadgeError", "format_badge",
           "format_badge_text", "format_card_badges", "build_badges_html",
           "render_markdown"]
