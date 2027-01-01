"""Deterministic normalized SVG sparkline PATH strings + min/max labels.

Pure Python, stdlib only, offline, no I/O, no CLI wrapper. A benchmark
row needs a 12-point trend line, and every hand-rolled version in this
portfolio recomputes the same three things differently: the normalizing
map (``value -> y``), the path string, and the accessible name. Getting
any of them wrong produces a sparkline that lies — an inverted y-axis, a
flat series that divides by zero, ``0.30000000000000004`` inside a `d`
attribute, or a chart whose meaning exists only as colour.

Laws this module guarantees (and the tests assert):
  * SVG Y IS DOWN: the maximum value maps to the SMALLEST y, so a rising
    series renders as a line going up, not a reflected one.
  * X SPANS THE FULL WIDTH: ``x_i = i * width / (n - 1)``, so the first
    point sits at 0 and the last at ``width`` exactly; strictly
    increasing index order is preserved.
  * FLAT IS NOT DIVISION BY ZERO: when ``max == min`` the series is
    centred at ``height / 2`` (never NaN, never an empty path).
  * FINITE ONLY: NaN/inf values, a non-finite domain span (e.g.
    ``[-1e308, 1e308]``), bools, strings, generators, empty input,
    non-positive dimensions and padding that would leave no drawing
    height all raise ``SparklineError``.
  * NO FLOATING-POINT NOISE IN MARKUP: coordinates round to ``digits``
    and the text is trimmed, so ``-0`` and ``1e-05`` can never appear.
  * DETERMINISTIC: the same input emits byte-identical path, labels and
    markup — no clock, no randomness, no dict-order dependence.
  * MEANING WITHOUT COLOUR: min and max are named in text (value +
    position), ties resolve to the FIRST occurrence so the label matches
    the marker the renderer draws, and ``lower_is_better`` re-labels
    best/worst without touching geometry (WCAG 1.4.1: colour is not the
    only carrier; https://www.w3.org/WAI/WCAG22/quickref/#use-of-color).
  * THE ROOT IS ANNOUNCED: ``render_inline_svg`` emits ``role="img"``
    with ``<title>``/``<desc>`` as the first children, wired through
    ``aria-labelledby``/``aria-describedby``, plus ``data-*`` machine
    attributes so a published sparkline can be re-checked against its
    source series (https://www.w3.org/TR/svg-aam-1.0/).

Numbers arrive as a plain sequence ``[0.62, 0.58, ...]`` — exactly what
an eval run log carries. Sibling generators (``tools/svg_line_spark.py``,
``tools/svg_spark_chart.py``, ``tools/svg_range_spark.py``) build whole
standalone dark-theme documents behind CLIs; this is the reusable
geometry + label law they, and any card builder, can import.
"""
from __future__ import annotations

import html
import math
import re

SCHEMA = "l3-portfolio/sparkline-path/v1"

DEFAULT_WIDTH = 240.0
DEFAULT_HEIGHT = 48.0
DEFAULT_PADDING = 2.0
DEFAULT_DIGITS = 3

#: SC 1.4.11 non-text contrast floor for the stroke against its canvas.
MIN_STROKE_CONTRAST = 3.0
DEFAULT_STROKE = "#1d4ed8"
DEFAULT_BACKGROUND = "#ffffff"
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class SparklineError(ValueError):
    """Input is malformed, non-finite, or too small to draw honestly."""


def _num(value, what):
    """Return ``value`` as a float, rejecting bool and non-numerics."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SparklineError(f"{what}: must be an int or float, got "
                             f"{type(value).__name__} {value!r}")
    number = float(value)
    if not math.isfinite(number):
        raise SparklineError(f"{what}: must be finite, got {value!r}")
    return number


def _fmt(value, digits):
    """Trim a rounded coordinate to markup-safe text (never '-0'/exponent)."""
    text = f"{value:.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _parse_hex(color):
    if not isinstance(color, str) or not _HEX_RE.match(color.strip()):
        raise SparklineError(f"colour {color!r} must be a #rrggbb hex string")
    text = color.strip()
    return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))


def _luminance(color):
    channels = []
    for value in _parse_hex(color):
        channel = value / 255.0
        channels.append(channel / 12.92 if channel <= 0.03928
                        else ((channel + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(foreground, background):
    """WCAG contrast ratio between two ``#rrggbb`` colours (1.0 to 21.0)."""
    light, dark = sorted((_luminance(foreground), _luminance(background)),
                         reverse=True)
    return (light + 0.05) / (dark + 0.05)


def _read_values(values):
    """Validate the series contract: a non-empty list/tuple of finite numbers."""
    if isinstance(values, (list, tuple)):
        rows = list(values)
    else:
        raise SparklineError(
            f"values: must be a list or tuple of numbers, got "
            f"{type(values).__name__}")
    if not rows:
        raise SparklineError("values: empty series has no sparkline")
    return [_num(value, f"values[{index}]")
            for index, value in enumerate(rows)]


def _read_frame(width, height, padding, digits):
    """Validate the drawing box; raise when padding eats the canvas."""
    width = _num(width, "width")
    height = _num(height, "height")
    padding = _num(padding, "padding")
    if width <= 0 or height <= 0:
        raise SparklineError(f"width/height must be > 0, got {width}x{height}")
    if padding < 0:
        raise SparklineError(f"padding must be >= 0, got {padding}")
    if isinstance(digits, bool) or not isinstance(digits, int):
        raise SparklineError(f"digits: must be an int, got {digits!r}")
    if not 0 <= digits <= 8:
        raise SparklineError(f"digits: must be in 0..8, got {digits}")
    if padding * 2 >= height:
        raise SparklineError(
            f"padding {padding} leaves no drawing height for {height}")
    return width, height, padding, digits


def summarize(values, *, lower_is_better=False, unit="", digits=DEFAULT_DIGITS):
    """Describe a series: extremes with positions, endpoints, trend, labels.

    ``min``/``max`` report the value and its 1-based ``position``; a tie
    keeps the FIRST occurrence, so a label never points at a marker the
    renderer did not draw. With ``lower_is_better`` the ``best``/``worst``
    pair (and their labels) swap meaning while ``min``/``max`` stay literal.
    """
    numbers = _read_values(values)
    if not isinstance(lower_is_better, bool):
        raise SparklineError("lower_is_better: must be a bool")
    if (isinstance(digits, bool) or not isinstance(digits, int)
            or not 0 <= digits <= 8):
        raise SparklineError(f"digits: must be an int in 0..8, got {digits!r}")
    if not isinstance(unit, str):
        raise SparklineError(f"unit: must be a str, got {type(unit).__name__}")

    lo = min(numbers)
    hi = max(numbers)
    min_pos = numbers.index(lo)
    max_pos = numbers.index(hi)
    first, last = numbers[0], numbers[-1]
    if last > first:
        trend = "rising"
    elif last < first:
        trend = "falling"
    else:
        trend = "flat"
    best, worst = (lo, hi) if lower_is_better else (hi, lo)
    best_pos, worst_pos = (min_pos, max_pos) if lower_is_better else (max_pos, min_pos)

    def suffix(pos):
        return f" at position {pos + 1} of {len(numbers)}" if len(numbers) > 1 else ""

    def shaped(value):
        text = _fmt(value, digits)
        return f"{text} {unit}".strip() if unit else text

    return {
        "schema": SCHEMA,
        "n": len(numbers),
        "min": lo, "min_position": min_pos + 1,
        "max": hi, "max_position": max_pos + 1,
        "span": hi - lo,
        "first": first, "last": last, "trend": trend,
        "best": best, "best_position": best_pos + 1,
        "worst": worst, "worst_position": worst_pos + 1,
        "lower_is_better": lower_is_better,
        "unit": unit,
        "min_label": f"minimum {shaped(lo)}{suffix(min_pos)}",
        "max_label": f"maximum {shaped(hi)}{suffix(max_pos)}",
        "best_label": f"best {shaped(best)}{suffix(best_pos)}",
        "worst_label": f"worst {shaped(worst)}{suffix(worst_pos)}",
    }


def normalize_points(values, *, width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT,
                     padding=DEFAULT_PADDING, digits=DEFAULT_DIGITS):
    """Map a plain sequence to point dicts in SVG user units.

    Returns ``[{"index", "value", "x", "y"}, ...]`` with ``x``/``y`` as
    markup-safe strings (rounded to ``digits``, trailing zeros trimmed)
    and the raw float kept under ``value`` for label rendering.
    """
    numbers = _read_values(values)
    box = _read_frame(width, height, padding, digits)
    width, height, padding, digits = box
    usable = height - 2 * padding
    lo = min(numbers)
    hi = max(numbers)
    span = hi - lo
    if not math.isfinite(span):
        raise SparklineError(
            f"domain span {span!r} is not finite; the series range overflows")
    count = len(numbers)
    if count == 1:
        center_x = width / 2.0
        return [{"index": 0, "value": numbers[0],
                 "x": _fmt(center_x, digits), "y": _fmt(height / 2.0, digits)}]
    step = width / (count - 1)
    points = []
    for index, value in enumerate(numbers):
        if span == 0:
            y = height / 2.0
        else:
            y = padding + (hi - value) / span * usable
        points.append({"index": index, "value": value,
                       "x": _fmt(index * step, digits), "y": _fmt(y, digits)})
    return points


def points_to_path(points, *, digits=None):
    """Join point dicts into an ``M x y L x y ...`` polyline path string."""
    if not isinstance(points, (list, tuple)):
        raise SparklineError(f"points: must be a list or tuple, got "
                             f"{type(points).__name__}")
    rows = list(points)
    if not rows:
        raise SparklineError("points: empty path draws nothing")
    chunks = []
    for index, point in enumerate(rows):
        if not isinstance(point, dict):
            raise SparklineError(f"points[{index}]: must be a point dict")
        try:
            x, y = point["x"], point["y"]
        except KeyError as exc:
            raise SparklineError(f"points[{index}]: missing {exc.args[0]!r}") from exc
        if digits is not None:
            if isinstance(x, bool) or not isinstance(x, (int, float)):
                raise SparklineError(f"points[{index}]: x must be numeric")
            if isinstance(y, bool) or not isinstance(y, (int, float)):
                raise SparklineError(f"points[{index}]: y must be numeric")
            x, y = _fmt(float(x), digits), _fmt(float(y), digits)
        elif not (isinstance(x, str) and isinstance(y, str)):
            raise SparklineError(f"points[{index}]: x/y must be str unless "
                                 f"digits is given")
        if not x or not y:
            raise SparklineError(f"points[{index}]: empty coordinate")
        chunks.append(f"{x} {y}")
    return "M " + chunks[0] + "".join(f" L {chunk}" for chunk in chunks[1:])


def build_sparkline(values, *, name=None, width=DEFAULT_WIDTH,
                    height=DEFAULT_HEIGHT, padding=DEFAULT_PADDING,
                    digits=DEFAULT_DIGITS, unit="", lower_is_better=False):
    """Build the whole sparkline record: path, points, stats, a11y text.

    ``name`` is the accessible name (defaults to a generated one); the
    description always states the count, the endpoints, the trend and
    both extremes with positions, so the shape is readable as text.
    """
    numbers = _read_values(values)
    if name is not None and not isinstance(name, str):
        raise SparklineError(f"name: must be a str or None, got "
                             f"{type(name).__name__}")
    stats = summarize(numbers, lower_is_better=lower_is_better, unit=unit,
                      digits=digits)
    points = normalize_points(numbers, width=width, height=height,
                              padding=padding, digits=digits)
    box = _read_frame(width, height, padding, digits)
    width, height = box[0], box[1]
    title = (name.strip() if isinstance(name, str) and name.strip()
             else f"Sparkline of {stats['n']} values")
    described = (
        f"{stats['n']} values, {title}; from {_fmt(stats['first'], digits)}"
        f"{' ' + unit if unit else ''} to {_fmt(stats['last'], digits)}"
        f"{' ' + unit if unit else ''}, {stats['trend']}; {stats['min_label']};"
        f" {stats['max_label']}")
    extremes = [p for p in points if p["index"] in (stats["min_position"] - 1,
                                                    stats["max_position"] - 1)]
    return {
        "schema": SCHEMA,
        "width": _fmt(width, 6), "height": _fmt(height, 6),
        "values": numbers,
        "stats": stats,
        "points": points,
        "path": points_to_path(points),
        "title": title,
        "description": described,
        "min_label": stats["min_label"],
        "max_label": stats["max_label"],
        "markers": [{"index": p["index"], "value": p["value"],
                     "cx": p["x"], "cy": p["y"],
                     "kind": ("min" if p["index"] == stats["min_position"] - 1
                              else "max")}
                    for p in extremes],
    }


def render_inline_svg(spark, *, id_prefix="spark", stroke=DEFAULT_STROKE,
                      background=DEFAULT_BACKGROUND, stroke_width=1.5,
                      markers=True):
    """Render a ``build_sparkline`` record as an accessible inline ``<svg>``.

    ``role="img"`` with ``<title>``/``<desc>`` first, wired through
    ``aria-labelledby``/``aria-describedby``; the line is a ``<path>`` and
    the extremes are marked as ``<circle>`` dots, so min/max survive as
    shape plus text. Fails closed on a non-hex colour, a zero-width
    stroke, or a stroke that cannot reach 3:1 against the canvas.
    """
    if not isinstance(spark, dict) or spark.get("schema") != SCHEMA:
        raise SparklineError("spark: must be a build_sparkline result")
    if not isinstance(id_prefix, str) or not re.match(r"^[A-Za-z_][\w:-]*$",
                                                      id_prefix):
        raise SparklineError(f"id_prefix: must be an XML-safe id, got "
                             f"{id_prefix!r}")
    stroke_w = _num(stroke_width, "stroke_width")
    if stroke_w <= 0:
        raise SparklineError(f"stroke_width must be > 0, got {stroke_width!r}")
    if markers and not isinstance(markers, bool):
        raise SparklineError("markers: must be a bool")
    if contrast_ratio(stroke, background) < MIN_STROKE_CONTRAST:
        raise SparklineError(
            f"stroke {stroke} is below {MIN_STROKE_CONTRAST}:1 against "
            f"{background} (WCAG SC 1.4.11)")

    title_id = f"{id_prefix}-title"
    desc_id = f"{id_prefix}-desc"
    stats = spark["stats"]
    root = (
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        f'aria-labelledby="{title_id}" aria-describedby="{desc_id}" '
        f'viewBox="0 0 {spark["width"]} {spark["height"]}" '
        f'width="{spark["width"]}" height="{spark["height"]}" '
        f'data-schema="{SCHEMA}" data-n="{stats["n"]}" '
        f'data-min="{_fmt(stats["min"], 6)}" data-max="{_fmt(stats["max"], 6)}" '
        f'data-first="{_fmt(stats["first"], 6)}" '
        f'data-last="{_fmt(stats["last"], 6)}" data-trend="{stats["trend"]}">')
    lines = [
        root,
        f"  <title id=\"{title_id}\">{html.escape(spark['title'], quote=True)}</title>",
        f"  <desc id=\"{desc_id}\">{html.escape(spark['description'], quote=True)}</desc>",
        f'  <path d="{spark["path"]}" fill="none" stroke="{stroke}" '
        f'stroke-width="{_fmt(stroke_w, 3)}" stroke-linejoin="round" '
        f'stroke-linecap="round"/>',
    ]
    if markers:
        for marker in spark["markers"]:
            lines.append(
                f'  <circle cx="{marker["cx"]}" cy="{marker["cy"]}" r="{_fmt(stroke_w, 3)}" '
                f'fill="{stroke}"><title>{stats["max_label"] if marker["kind"] == "max" else stats["min_label"]}</title></circle>')
    lines.append("</svg>")
    return "\n".join(lines)
