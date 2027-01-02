"""Metrics delta badge formatter (pure Python, stdlib only).

Turns baseline vs candidate benchmark pairs into compact, direction-aware
delta badges:

* ``relative`` -- percent change (``+12.5%``); baseline 0 with a non-zero
  candidate renders ``new`` (no meaningful percent);
* ``points`` -- absolute change in percentage points (``+3.2 pts``);
* ``absolute`` -- absolute change with an optional unit (``+120 ms``);
* ``ratio`` -- candidate/baseline multiplier (``1.25x``).

Tone is direction-aware: ``good``/``bad``/``flat`` from the sign of the
change and ``higher_is_better`` (default True; pass False for latency /
error-rate metrics). Labels are signed, ``-0.0`` is normalized to ``0.0``,
and flat changes render unsigned (``0.0%``).

Distinct from ``metric_delta_pill`` (percent/latency/points with a
``role="img"`` pill and sr text): this module is a compact text-first
badge with a ratio kind, a zero-baseline ``new`` case, and batch HTML.

Verified against https://en.wikipedia.org/wiki/Percentage_point and
https://en.wikipedia.org/wiki/Percentage via search_hub (SearXNG tier1, 2027-01-02).
"""
import html
import math
import re

SCHEMA = "l3-portfolio/ft7-delta-badge/v1"
_KINDS = ("relative", "points", "absolute", "ratio")
_ARROWS = {"up": "\u25b2", "down": "\u25bc", "flat": "\u2014"}
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate", re.I)


class DeltaBadgeError(ValueError):
    """Raised for malformed inputs."""

def _number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DeltaBadgeError(f"{field} must be a number, got {value!r}")
    if not math.isfinite(value):
        raise DeltaBadgeError(f"{field} must be finite, got {value!r}")
    return float(value)


def _signed(value, decimals):
    if value == 0:
        return f"{0.0:.{decimals}f}"  # flat: unsigned, normalize -0.0
    return f"{value:+.{decimals}f}"


def format_delta_badge(before, after, *, kind="relative", higher_is_better=True,
                       unit=None, decimals=1):
    """Format one baseline -> candidate pair as a delta badge record."""
    before = _number(before, "before")
    after = _number(after, "after")
    if kind not in _KINDS:
        raise DeltaBadgeError(f"kind must be one of {_KINDS}, got {kind!r}")
    if not isinstance(higher_is_better, bool):
        raise DeltaBadgeError("higher_is_better must be a bool")
    if not isinstance(decimals, int) or isinstance(decimals, bool) or not 0 <= decimals <= 4:
        raise DeltaBadgeError("decimals must be an int in 0..4")
    if unit is not None and (not isinstance(unit, str) or not unit.strip()):
        raise DeltaBadgeError("unit must be a non-empty string or None")
    delta = after - before
    direction = "up" if delta > 0 else "down" if delta < 0 else "flat"
    if direction == "flat":
        tone = "flat"
    elif (direction == "up") == higher_is_better:
        tone = "good"
    else:
        tone = "bad"
    pct = ratio = None
    if kind == "relative":
        if before == 0:
            if delta == 0:
                label = f"{0.0:.{decimals}f}%"
            else:
                label = "new"
        else:
            pct = delta / before * 100
            label = _signed(pct, decimals) + "%"
    elif kind == "points":
        label = _signed(delta, decimals) + " pts"
    elif kind == "absolute":
        label = _signed(delta, decimals) + (f" {unit}" if unit else "")
    else:  # ratio
        if before == 0:
            label = "new" if delta != 0 else "1.00x"
        else:
            ratio = after / before
            label = f"{ratio:.{max(decimals, 2)}f}x"
    return {"schema": SCHEMA, "kind": kind, "before": before, "after": after,
            "delta": delta, "pct": pct, "ratio": ratio, "direction": direction,
            "tone": tone, "label": label, "higher_is_better": higher_is_better}


def format_badge_text(before, after, **kwargs):
    """Convenience: return just the compact label."""
    return format_delta_badge(before, after, **kwargs)["label"]


def build_badge(record, *, metric=None):
    """Render a badge record as an accessible ``<span>`` badge."""
    if not isinstance(record, dict) or "label" not in record:
        raise DeltaBadgeError("record must be a badge dict from format_delta_badge")
    aria = f"{record['label']} ({record['direction']}, {record['tone']})"
    if metric:
        aria = f"{metric}: {aria}"
    return (f'<span class="delta-badge delta-badge--{html.escape(str(record["tone"]))}" '
            f'data-direction="{html.escape(str(record["direction"]))}" '
            f'data-kind="{html.escape(str(record["kind"]))}" '
            f'aria-label="{html.escape(aria, quote=True)}">'
            f'{_ARROWS.get(record["direction"], "")} {html.escape(str(record["label"]))}</span>')


def format_delta_badges(entries, **kwargs):
    """Batch-format ``{metric, baseline|candidate|before|after, kind?, ...}`` entries."""
    if not isinstance(entries, (list, tuple)):
        raise DeltaBadgeError("entries must be a list")
    default_kind = kwargs.get("kind", "relative")
    default_higher = kwargs.get("higher_is_better", True)
    default_unit = kwargs.get("unit")
    default_decimals = kwargs.get("decimals", 1)
    records = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise DeltaBadgeError(f"entry must be a dict, got {entry!r}")
        before = entry.get("before", entry.get("baseline"))
        after = entry.get("after", entry.get("candidate"))
        if before is None or after is None:
            raise DeltaBadgeError(f"entry needs before/baseline and after/candidate: {entry!r}")
        metric = entry.get("metric") or entry.get("name")
        if metric is not None:
            if not isinstance(metric, str) or not metric.strip():
                raise DeltaBadgeError("metric must be a non-empty string")
            if _AIRGAP_RE.search(metric):
                raise DeltaBadgeError(f"metric {metric!r} breaks the strict L3 air-gap")
        record = format_delta_badge(before, after, kind=entry.get("kind", default_kind),
                                    higher_is_better=entry.get("higher_is_better", default_higher),
                                    unit=entry.get("unit", default_unit),
                                    decimals=entry.get("decimals", default_decimals))
        record["metric"] = metric
        records.append(record)
    return records


def render_badges_html(records):
    """Render badge records as a ``<ul class="delta-badges">`` list."""
    if not records:
        return '<ul class="delta-badges"></ul>'
    items = []
    for record in records:
        name = html.escape(str(record.get("metric") or ""), quote=True)
        items.append(f'<li data-metric="{name}">{build_badge(record, metric=record.get("metric"))}</li>')
    return '<ul class="delta-badges">\n' + "\n".join(items) + "\n</ul>"


def render_markdown(records):
    """Render badge records as a Markdown table."""
    lines = ["| Metric | Before | After | Delta | Tone |", "|---|---|---|---|---|"]
    for record in records:
        lines.append(f"| {record.get('metric') or ''} | {record['before']} | {record['after']} "
                     f"| {record['label']} | {record['tone']} |")
    return "\n".join(lines) + "\n"
