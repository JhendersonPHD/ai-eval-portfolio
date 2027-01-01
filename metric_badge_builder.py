"""Grounded metric badge builder (pure Python, stdlib only).

Generates static SVG metric badges directly from verified eval JSON
records — no hand-typed numbers. A record must be grounded before it
can render:

* ``label``: non-empty string, strict L3 air-gap (no ``L2``/``GlassThorn``).
* ``value``: finite number.
* ``n``: positive integer (sample size behind the metric).
* ``ci``: ``[lo, hi]`` with ``lo <= value <= hi`` (95% CI by convention).
* ``source``: non-empty string naming the verified output (e.g. a run
  artifact or case-study id).

``unit`` is optional: ``"percent"`` renders ``0.854`` as ``85.4%`` and
``85.4`` as ``85.4%``; ``"count"`` renders an integer; ``"ratio"``
renders three decimals; anything else renders ``value:g``. The badge
SVG is ``role="img"`` with ``aria-label`` and a ``<title>``/``<desc>``
carrying value, CI and n, so screen readers get the grounding, not
just the number.
"""
import html
import math
import re

SCHEMA = "l3-portfolio/metric-badge/v1"
_LABEL_BG = "#555555"
_DEFAULT_VALUE_BG = "#1d4ed8"
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_CHAR_W = 7.2  # conservative advance width for 11px monospace-ish text
_PAD = 10


class BadgeError(ValueError):
    pass


def _validate(record):
    if not isinstance(record, dict):
        raise BadgeError("record must be an object")
    label = record.get("label")
    if not isinstance(label, str) or not label.strip():
        raise BadgeError("label must be a non-empty string")
    if re.search(r"\bL2\b|GlassThorn", label, re.I):
        raise BadgeError(f"label {label!r} breaks the strict L3 air-gap")
    value = record.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise BadgeError(f"value for {label!r} must be a finite number")
    n = record.get("n")
    if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
        raise BadgeError(f"n for {label!r} must be a positive integer")
    ci = record.get("ci")
    if not isinstance(ci, (list, tuple)) or len(ci) != 2 \
            or any(isinstance(v, bool) or not isinstance(v, (int, float))
                   or not math.isfinite(v) for v in ci):
        raise BadgeError(f"ci for {label!r} must be [lo, hi] finite numbers")
    if ci[0] > ci[1] or not ci[0] <= value <= ci[1]:
        raise BadgeError(f"ci {list(ci)} must contain value {value:g} for {label!r}")
    source = record.get("source")
    if not isinstance(source, str) or not source.strip():
        raise BadgeError(f"source for {label!r} must be a non-empty string")
    unit = record.get("unit", "")
    if unit not in ("", "percent", "count", "ratio"):
        raise BadgeError(f"unit for {label!r} must be percent, count, ratio, or omitted")
    return {"label": label.strip(), "value": value, "n": n,
            "ci": (ci[0], ci[1]), "source": source.strip(), "unit": unit}


def format_value(record):
    """Format a validated record's value for the badge face."""
    rec = _validate(record)
    value, unit = rec["value"], rec["unit"]
    if unit == "percent":
        pct = value * 100 if 0 <= value <= 1 else value
        return f"{pct:.1f}%"
    if unit == "count":
        if value != int(value):
            raise BadgeError(f"count value {value:g} must be integral")
        return f"{int(value):,}"
    if unit == "ratio":
        return f"{value:.3f}"
    return f"{value:g}"


def build_badge(record, color=_DEFAULT_VALUE_BG):
    """Validate a record and return its badge model (display text + aria)."""
    rec = _validate(record)
    if not isinstance(color, str) or not _HEX_RE.match(color.strip()):
        raise BadgeError("color must be a #rrggbb hex string")
    display = format_value(rec)
    aria = (f"{rec['label']}: {display} (95% CI [{rec['ci'][0]:g}, "
            f"{rec['ci'][1]:g}], n={rec['n']}, source: {rec['source']})")
    return {**rec, "display": display, "color": color.strip(), "aria": aria}


def _segment_width(text):
    return max(20, math.ceil(len(text) * _CHAR_W) + _PAD)


def render_badge(record, color=_DEFAULT_VALUE_BG):
    """Render one validated record as a static SVG badge string."""
    badge = build_badge(record, color=color)
    esc = html.escape
    label_w = _segment_width(badge["label"])
    value_w = _segment_width(badge["display"])
    width = label_w + value_w
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="20" '
        f'viewBox="0 0 {width} 20" role="img" aria-label="{esc(badge["aria"])}" '
        f'data-schema="{SCHEMA}">',
        f'  <title>{esc(badge["aria"])}</title>',
        f'  <desc>{esc(badge["label"])}: {esc(badge["display"])} '
        f'from {esc(badge["source"])}.</desc>',
        f'  <rect width="{label_w}" height="20" fill="{_LABEL_BG}"/>',
        f'  <rect x="{label_w}" width="{value_w}" height="20" fill="{esc(badge["color"])}"/>',
        f'  <text x="{_PAD}" y="14" font-family="monospace" font-size="11" '
        f'fill="#ffffff">{esc(badge["label"])}</text>',
        f'  <text x="{label_w + _PAD}" y="14" font-family="monospace" font-size="11" '
        f'fill="#ffffff">{esc(badge["display"])}</text>',
        "</svg>",
    ]) + "\n"


def render_badges(records):
    """Render a list of records as newline-joined SVG badges."""
    if not isinstance(records, list) or not records:
        raise BadgeError("records must be a non-empty list")
    return "".join(render_badge(record) for record in records)
