"""Accessible SVG heatmap grid module (pure Python, stdlib only).

Renders a metric matrix (rows x columns of finite numbers) as a
standalone SVG heatmap: cell fill interpolates a sequential scale
from light (low) to dark blue (high), and the in-cell value text is
coloured black or white, whichever reaches >= 4.5:1 WCAG contrast
against the fill. The SVG has ``role="img"`` with
``aria-labelledby`` pointing at a ``<title>``/``<desc>`` pair, every
cell carries a ``<title>`` tooltip, and row/column labels are
HTML-escaped axis text. Strict L3 air-gap: title and axis labels
must not mention ``L2`` / ``GlassThorn``.
"""
import html
import math
import re

SCHEMA = "l3-portfolio/svg-heatmap-grid/v1"
MIN_CONTRAST = 4.5
_LOW = "#f1f5f9"
_HIGH = "#1d4ed8"
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_LEFT, _RIGHT, _TOP, _BOTTOM = 150, 20, 48, 36
_CELL = 36


class ChartError(ValueError):
    pass


def _parse_hex(color):
    if not isinstance(color, str) or not _HEX_RE.match(color.strip()):
        raise ChartError(f"colour {color!r} must be a #rrggbb hex string")
    return tuple(int(color.strip()[i:i + 2], 16) for i in (1, 3, 5))


def _luminance(color):
    channels = []
    for value in _parse_hex(color):
        channel = value / 255.0
        channels.append(channel / 12.92 if channel <= 0.03928
                        else ((channel + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(foreground, background):
    """WCAG contrast ratio between two #rrggbb colours (1.0 to 21.0)."""
    light, dark = sorted((_luminance(foreground), _luminance(background)),
                         reverse=True)
    return (light + 0.05) / (dark + 0.05)


def interpolate_color(low, high, t):
    """Interpolate #rrggbb colours; t is clamped to 0..1."""
    if not 0 <= t <= 1:
        raise ChartError("t must be between 0 and 1")
    lo, hi = _parse_hex(low), _parse_hex(high)
    return "#" + "".join(
        f"{round(a + (b - a) * t):02x}" for a, b in zip(lo, hi))


def text_color_for(fill):
    """Black or white text, whichever contrasts more against fill."""
    return "#111111" if contrast_ratio("#111111", fill) >= \
        contrast_ratio("#ffffff", fill) else "#ffffff"


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "chart"


def _validate(data, title):
    if not isinstance(title, str) or not title.strip():
        raise ChartError("title must be a non-empty string")
    if re.search(r"\bL2\b|GlassThorn", title, re.I):
        raise ChartError("title breaks the strict L3 air-gap")
    if not isinstance(data, dict):
        raise ChartError("data must be an object with row_labels, col_labels, values")
    row_labels, col_labels, values = (data.get("row_labels"),
                                      data.get("col_labels"), data.get("values"))
    for name, labels in (("row_labels", row_labels), ("col_labels", col_labels)):
        if not isinstance(labels, list) or not labels:
            raise ChartError(f"{name} must be a non-empty list")
        for label in labels:
            if not isinstance(label, str) or not label.strip():
                raise ChartError(f"{name} entries must be non-empty strings")
            if re.search(r"\bL2\b|GlassThorn", label, re.I):
                raise ChartError(f"label {label!r} breaks the strict L3 air-gap")
        if len(set(labels)) != len(labels):
            raise ChartError(f"{name} must be unique")
    if not isinstance(values, list) or len(values) != len(row_labels):
        raise ChartError("values must have one row per row_label")
    for row in values:
        if not isinstance(row, list) or len(row) != len(col_labels):
            raise ChartError("each values row must have one value per col_label")
        for value in row:
            if isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or not math.isfinite(value):
                raise ChartError("values must be finite numbers")
    return ([str(l).strip() for l in row_labels],
            [str(l).strip() for l in col_labels], values)


def render_heatmap(data, *, title, description=None, width=640,
                   low=_LOW, high=_HIGH):
    """Render a validated matrix as an accessible SVG heatmap string."""
    row_labels, col_labels, values = _validate(data, title)
    if not isinstance(width, int) or isinstance(width, bool) or width < 320:
        raise ChartError("width must be an integer >= 320")
    _parse_hex(low)
    _parse_hex(high)
    flat = [v for row in values for v in row]
    vmin, vmax = min(flat), max(flat)
    span = vmax - vmin
    esc = html.escape
    plot_w = width - _LEFT - _RIGHT
    cell_w = max(24, plot_w // len(col_labels))
    height = _TOP + _BOTTOM + _CELL * len(row_labels)
    prefix = _slug(title)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
             f'height="{height}" viewBox="0 0 {width} {height}" '
             f'role="img" aria-labelledby="{prefix}-title {prefix}-desc" '
             f'data-schema="{SCHEMA}">',
             f'  <title id="{prefix}-title">{esc(title.strip())}</title>',
             f'  <desc id="{prefix}-desc">{esc(description or "Metric heatmap.")}</desc>',
             f'  <rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>',
             f'  <text x="{_LEFT}" y="28" font-size="16" font-weight="bold" '
             f'fill="#111111">{esc(title.strip())}</text>']
    for col, label in enumerate(col_labels):
        parts.append(f'  <text x="{_LEFT + col * cell_w + cell_w // 2}" '
                     f'y="{_TOP - 8}" text-anchor="middle" font-size="12" '
                     f'fill="#111111">{esc(label)}</text>')
    for row, label in enumerate(row_labels):
        y = _TOP + row * _CELL
        parts.append(f'  <text x="{_LEFT - 8}" y="{y + 23}" text-anchor="end" '
                     f'font-size="12" fill="#111111">{esc(label)}</text>')
        for col, value in enumerate(values[row]):
            t = 0.0 if span == 0 else (value - vmin) / span
            fill = interpolate_color(low, high, t)
            x = _LEFT + col * cell_w
            parts.append(f'  <g class="cell"><title>{esc(label)} / '
                         f'{esc(col_labels[col])}: {value:g}</title>'
                         f'<rect x="{x}" y="{y}" width="{cell_w}" height="{_CELL}" '
                         f'fill="{fill}" stroke="#ffffff"/>'
                         f'<text x="{x + cell_w // 2}" y="{y + 23}" '
                         f'text-anchor="middle" font-size="12" '
                         f'fill="{text_color_for(fill)}">{value:g}</text></g>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"
