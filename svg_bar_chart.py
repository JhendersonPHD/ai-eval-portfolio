"""Accessible SVG bar chart module (pure Python, stdlib only).

Renders benchmark comparison data as a clean, self-contained SVG:
``<title>``/``<desc>`` as the first two children, ``role="img"`` with
``aria-labelledby``, per-bar ``<title>`` tooltips, escaped text, and a
default palette whose every colour meets WCAG AA contrast (>= 4.5:1)
against the chart background. ``contrast_ratio`` implements the WCAG
relative-luminance formula. Strict L3 air-gap: no L2/GlassThorn in
titles or labels. No I/O, no CLI wrapper.
"""
import html
import math
import re

SCHEMA = "l3-portfolio/svg-bar-chart/v1"
DEFAULT_PALETTE = ("#1d4ed8", "#047857", "#b45309",
                   "#be185d", "#6d28d9", "#0f766e")
MIN_CONTRAST = 4.5
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_LEFT, _RIGHT, _TOP, _BOTTOM, _ROW_H = 150, 20, 48, 36, 34


class ChartError(ValueError):
    pass


def _parse_hex(color):
    if not isinstance(color, str) or not _HEX_RE.match(color.strip()):
        raise ChartError(f"colour must be #rrggbb, got {color!r}")
    return tuple(int(color.strip()[i:i + 2], 16) / 255
                 for i in (1, 3, 5))


def _luminance(color):
    channels = []
    for channel in _parse_hex(color):
        channels.append(channel / 12.92 if channel <= 0.03928
                        else ((channel + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(foreground, background):
    """WCAG contrast ratio between two #rrggbb colours (1.0 to 21.0)."""
    lum_fg, lum_bg = _luminance(foreground), _luminance(background)
    light, dark = max(lum_fg, lum_bg), min(lum_fg, lum_bg)
    return (light + 0.05) / (dark + 0.05)


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "chart"


def _validate(data, title, palette, background):
    if not isinstance(title, str) or not title.strip():
        raise ChartError("title must be a non-empty string")
    if re.search(r"\bL2\b|GlassThorn", title, re.I):
        raise ChartError("title breaks the strict L3 air-gap")
    if not isinstance(data, list) or not data:
        raise ChartError("data must be a non-empty list")
    _parse_hex(background)
    if not palette:
        raise ChartError("palette must be non-empty")
    for colour in palette:
        if contrast_ratio(colour, background) < MIN_CONTRAST:
            raise ChartError(
                f"palette colour {colour} has < {MIN_CONTRAST}:1 contrast "
                f"against {background}")
    seen, rows = set(), []
    for row in data:
        if not isinstance(row, dict):
            raise ChartError("each row must be an object")
        label = row.get("label")
        if not isinstance(label, str) or not label.strip():
            raise ChartError("label must be a non-empty string")
        if re.search(r"\bL2\b|GlassThorn", label, re.I):
            raise ChartError(f"label {label!r} breaks the strict L3 air-gap")
        if label in seen:
            raise ChartError(f"duplicate label {label!r}")
        seen.add(label)
        value = row.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value) or value < 0:
            raise ChartError(f"value for {label!r} must be a finite number >= 0")
        rows.append((label.strip(), value))
    return rows


def render_bar_chart(data, *, title, description=None, width=640,
                     max_value=None, palette=DEFAULT_PALETTE,
                     background="#ffffff"):
    """Render validated data as an accessible SVG bar chart string."""
    rows = _validate(data, title, palette, background)
    if not isinstance(width, int) or isinstance(width, bool) or width < 320:
        raise ChartError("width must be an integer >= 320")
    if max_value is None:
        max_value = max(value for _, value in rows) or 1.0
    if isinstance(max_value, bool) or not isinstance(max_value, (int, float)) \
            or not math.isfinite(max_value) or max_value <= 0:
        raise ChartError("max_value must be a positive finite number")
    if max_value < max(value for _, value in rows):
        raise ChartError("max_value must be >= every value")
    esc = html.escape
    plot_w = width - _LEFT - _RIGHT
    height = _TOP + _BOTTOM + _ROW_H * len(rows)
    prefix = _slug(title)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
             f'height="{height}" viewBox="0 0 {width} {height}" '
             f'role="img" aria-labelledby="{prefix}-title {prefix}-desc" '
             f'data-schema="{SCHEMA}">',
             f'  <title id="{prefix}-title">{esc(title.strip())}</title>',
             f'  <desc id="{prefix}-desc">{esc(description or "Benchmark comparison bar chart.")}</desc>',
             f'  <rect x="0" y="0" width="{width}" height="{height}" fill="{esc(background)}"/>',
             f'  <text x="{_LEFT}" y="28" font-size="16" font-weight="bold" '
             f'fill="#111111">{esc(title.strip())}</text>']
    for index, (label, value) in enumerate(rows):
        y = _TOP + index * _ROW_H
        bar_w = round(plot_w * value / max_value)
        colour = palette[index % len(palette)]
        parts.append(f'  <g class="bar">'
                     f'<title>{esc(label)}: {_fmt(value)}</title>'
                     f'<text x="{_LEFT - 8}" y="{y + 18}" text-anchor="end" '
                     f'font-size="13" fill="#111111">{esc(label)}</text>'
                     f'<rect x="{_LEFT}" y="{y}" width="{bar_w}" height="22" '
                     f'fill="{esc(colour)}"/>'
                     f'<text x="{_LEFT + bar_w + 6}" y="{y + 18}" '
                     f'font-size="13" fill="#111111">{_fmt(value)}</text></g>')
    baseline_y = _TOP + _ROW_H * len(rows) - 6
    parts.append(f'  <line x1="{_LEFT}" y1="{baseline_y}" x2="{width - _RIGHT}" '
                 f'y2="{baseline_y}" stroke="#111111" stroke-width="1"/>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _fmt(value):
    return f"{value:g}"
