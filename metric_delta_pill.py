"""Before/after delta pills for case-study metrics.

Pure Python, stdlib only. Formats signed percentage changes and
latency improvements as accessible pills: a visual label (``+12.5%``,
``-120 ms (-18.2%)``) plus screen-reader text that states direction,
magnitude, and the before -> after values (``role="img"`` +
``aria-label``). Tone is direction-aware: for latency, lower is
better, so a decrease is ``good``.

Kinds: ``percent`` (relative change, higher better by default),
``latency`` (absolute + relative change, lower better by default),
``points`` (absolute percentage-point change, higher better).
"""

import html as _html
import math
import re

SCHEMA = "l3-portfolio/metric-delta-pill/v1"

_KINDS = ("percent", "latency", "points")
_DEFAULT_HIGHER_BETTER = {"percent": True, "latency": False, "points": True}
_ARROWS = {"up": "▲", "down": "▼", "flat": "—"}
_AIR_GAP_RE = re.compile(r"\bL2\b|\bGlassThorn\b|\bconsulting\b|\bSOW\b", re.IGNORECASE)


class DeltaError(ValueError):
    pass


def _number(value, field):
    if isinstance(value, bool):
        raise DeltaError(f"{field} must be a number, got {value!r}")
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except ValueError:
            raise DeltaError(f"{field} must be a number, got {value!r}") from None
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise DeltaError(f"{field} must be a finite number, got {value!r}")
    return float(value)


def _check_air_gap(text, field):
    if isinstance(text, str) and _AIR_GAP_RE.search(text):
        raise DeltaError(f"{field} breaks the strict L3 air-gap: {text!r}")


def format_delta(before, after, *, kind="percent", higher_is_better=None, unit="ms"):
    """Compute a delta record for ``before`` -> ``after``.

    Returns ``{before, after, delta, pct, kind, higher_is_better,
    direction, tone, label, sr_text, aria_label}``. ``pct`` is None
    for ``points``. ``label`` is the signed visual text; ``sr_text``
    is the full accessible description.
    """
    if kind not in _KINDS:
        raise DeltaError(f"kind must be one of {_KINDS}, got {kind!r}")
    before = _number(before, "before")
    after = _number(after, "after")
    if higher_is_better is None:
        higher_is_better = _DEFAULT_HIGHER_BETTER[kind]
    if not isinstance(higher_is_better, bool):
        raise DeltaError(f"higher_is_better must be bool, got {higher_is_better!r}")
    if kind == "latency":
        if before < 0 or after < 0:
            raise DeltaError("latency values must be non-negative")
        if before == 0:
            raise DeltaError("latency before must be > 0 for a percentage")
        if not isinstance(unit, str) or not unit.strip():
            raise DeltaError("latency unit must be a non-empty string")
        unit = unit.strip()
    if kind == "percent" and before == 0:
        raise DeltaError("percent before must be non-zero")

    delta = after - before
    pct = None if kind == "points" else (delta / before * 100.0)
    direction = "up" if delta > 0 else "down" if delta < 0 else "flat"
    if direction == "flat":
        tone = "flat"
    elif (direction == "up") == higher_is_better:
        tone = "good"
    else:
        tone = "bad"

    if kind == "percent":
        label = f"{pct:.1f}%" if delta == 0 else f"{pct:+.1f}%"
        magnitude = f"{abs(pct):.1f}%"
    elif kind == "latency":
        label = (
            f"0 {unit} (0.0%)" if delta == 0 else f"{delta:+.0f} {unit} ({pct:+.1f}%)"
        )
        magnitude = f"{abs(pct):.1f}%"
    else:
        label = f"{delta:.1f} pts" if delta == 0 else f"{delta:+.1f} pts"
        magnitude = f"{abs(delta):.1f} percentage points"
    if direction == "flat":
        sr_text = f"No change: {before:g} to {after:g}."
    else:
        verb = "improved" if tone == "good" else "worsened"
        if kind == "latency":
            sr_text = (
                f"Latency {verb} by {magnitude} "
                f"(from {before:g} {unit} to {after:g} {unit})."
            )
        elif kind == "points":
            sr_text = (
                f"{verb.capitalize()} by {magnitude} "
                f"(from {before:g} to {after:g})."
            )
        else:
            sr_text = (
                f"{verb.capitalize()} by {magnitude} "
                f"(from {before:g} to {after:g})."
            )

    return {
        "before": before,
        "after": after,
        "delta": delta,
        "pct": pct,
        "kind": kind,
        "higher_is_better": higher_is_better,
        "direction": direction,
        "tone": tone,
        "label": label,
        "sr_text": sr_text,
        "aria_label": sr_text,
    }


def format_delta_text(before, after, **kwargs):
    """Convenience: return just the signed visual label."""
    return format_delta(before, after, **kwargs)["label"]


def build_pill(record):
    """Render a delta record as an accessible ``<span>`` pill."""
    if not isinstance(record, dict) or "label" not in record or "tone" not in record:
        raise DeltaError("record must come from format_delta")
    return (
        f'<span class="metric-delta metric-delta--{record["tone"]}" '
        f'role="img" aria-label="{_html.escape(record["aria_label"], quote=True)}">'
        f'{_ARROWS[record["direction"]]} {_html.escape(record["label"])}</span>'
    )


def summarize_deltas(entries):
    """Numbered delta records for ``{metric, before, after, kind?, ...}`` entries.

    Preserves input order; each record gains a ``metric`` field.
    Metric names are air-gap checked.
    """
    records = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise DeltaError(f"entry must be a dict, got {entry!r}")
        metric = entry.get("metric") or entry.get("name") or ""
        if not isinstance(metric, str) or not metric.strip():
            raise DeltaError("entry requires a non-empty metric name")
        _check_air_gap(metric, "metric")
        record = format_delta(
            entry.get("before"),
            entry.get("after"),
            kind=entry.get("kind", "percent"),
            higher_is_better=entry.get("higher_is_better"),
            unit=entry.get("unit", "ms"),
        )
        record["metric"] = metric.strip()
        records.append(record)
    return records


def render_delta_list(records):
    """Render ``<ul class="metric-deltas">`` of metric name + pill."""
    parts = ['<ul class="metric-deltas">']
    for record in records:
        name = _html.escape(record.get("metric", ""))
        parts.append(f"  <li>{name} {build_pill(record)}</li>")
    parts.append("</ul>")
    return "\n".join(parts)
