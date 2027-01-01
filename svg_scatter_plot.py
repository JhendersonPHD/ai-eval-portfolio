"""Accessible SVG scatter plot module (pure Python, stdlib only).

Renders quality-vs-latency Pareto scatter plots for L3 Portfolio
benchmarks: x = latency (finite, >= 0), y = quality (finite, 0..1).
Points are coloured from a WCAG >= 4.5:1 palette; the Pareto frontier
(higher quality at lower latency dominates) is drawn as a polyline and
each point carries a ``<title>`` tooltip. The SVG has ``role="img"``
with ``aria-labelledby`` pointing at a ``<title>``/``<desc>`` pair.
Strict L3 air-gap: titles and labels must not mention L2 / GlassThorn.
"""
import html
import math
import re

SCHEMA = "l3-portfolio/svg-scatter-plot/v1"
DEFAULT_PALETTE = ("#1d4ed8", "#047857", "#b45309",
                   "#be185d", "#6d28d9", "#0f766e")
MIN_CONTRAST = 4.5
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_LEFT, _RIGHT, _TOP, _BOTTOM = 70, 20, 48, 48
_PLOT_H = 360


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
    seen, points = set(), []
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
        latency, quality = row.get("latency"), row.get("quality")
        if isinstance(latency, bool) or not isinstance(latency, (int, float)) \
                or not math.isfinite(latency) or latency < 0:
            raise ChartError(f"latency for {label!r} must be a finite number >= 0")
        if isinstance(quality, bool) or not isinstance(quality, (int, float)) \
                or not math.isfinite(quality) or not 0 <= quality <= 1:
            raise ChartError(f"quality for {label!r} must be a finite number in 0..1")
        points.append({"label": label.strip(), "latency": latency,
                       "quality": quality})
    return points


def pareto_frontier(points):
    """Non-dominated points, sorted by latency ascending.

    A point is dominated when another has latency <= and quality >=
    (at least one strict). Input rows are validated dicts with
    ``label``/``latency``/``quality`` keys.
    """
    frontier = []
    for point in points:
        dominated = any(other is not point
                        and other["latency"] <= point["latency"]
                        and other["quality"] >= point["quality"]
                        and (other["latency"] < point["latency"]
                             or other["quality"] > point["quality"])
                        for other in points)
        if not dominated:
            frontier.append(point)
    return sorted(frontier, key=lambda p: (p["latency"], -p["quality"]))


def render_scatter_plot(data, *, title, description=None, width=640,
                        palette=DEFAULT_PALETTE, background="#ffffff"):
    """Render validated points as an accessible Pareto scatter SVG string."""
    points = _validate(data, title, palette, background)
    if not isinstance(width, int) or isinstance(width, bool) or width < 320:
        raise ChartError("width must be an integer >= 320")
    esc = html.escape
    plot_w = width - _LEFT - _RIGHT
    height = _TOP + _BOTTOM + _PLOT_H
    max_latency = max(p["latency"] for p in points) or 1.0
    max_quality = max(p["quality"] for p in points) or 1.0

    def _x(latency):
        return _LEFT + round(plot_w * latency / max_latency)

    def _y(quality):
        return _TOP + _PLOT_H - round(_PLOT_H * quality / max_quality)

    prefix = _slug(title)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
             f'height="{height}" viewBox="0 0 {width} {height}" '
             f'role="img" aria-labelledby="{prefix}-title {prefix}-desc" '
             f'data-schema="{SCHEMA}">',
             f'  <title id="{prefix}-title">{esc(title.strip())}</title>',
             f'  <desc id="{prefix}-desc">{esc(description or "Quality-vs-latency Pareto scatter plot.")}</desc>',
             f'  <rect x="0" y="0" width="{width}" height="{height}" fill="{esc(background)}"/>',
             f'  <text x="{_LEFT}" y="28" font-size="16" font-weight="bold" '
             f'fill="#111111">{esc(title.strip())}</text>']
    frontier = pareto_frontier(points)
    if len(frontier) >= 2:
        coords = " ".join(f"{_x(p['latency'])},{_y(p['quality'])}"
                          for p in frontier)
        parts.append(f'  <polyline class="pareto-frontier" points="{coords}" '
                     f'fill="none" stroke="#111111" stroke-width="2" '
                     f'stroke-dasharray="6 4"/>')
    for index, point in enumerate(points):
        on_frontier = point in frontier
        parts.append(f'  <g class="point{" frontier" if on_frontier else ""}">'
                     f'<title>{esc(point["label"])}: quality {point["quality"]:g}, '
                     f'latency {point["latency"]:g}</title>'
                     f'<circle cx="{_x(point["latency"])}" cy="{_y(point["quality"])}" '
                     f'r="6" fill="{esc(palette[index % len(palette)])}" '
                     f'stroke="#111111" stroke-width="1"/></g>')
    parts.append(f'  <line x1="{_LEFT}" y1="{_TOP + _PLOT_H}" '
                 f'x2="{width - _RIGHT}" y2="{_TOP + _PLOT_H}" '
                 f'stroke="#111111" stroke-width="1"/>')
    parts.append(f'  <line x1="{_LEFT}" y1="{_TOP}" x2="{_LEFT}" '
                 f'y2="{_TOP + _PLOT_H}" stroke="#111111" stroke-width="1"/>')
    parts.append(f'  <text x="{_LEFT + plot_w / 2}" y="{height - 12}" '
                 f'text-anchor="middle" font-size="13" fill="#111111">Latency</text>')
    parts.append(f'  <text x="16" y="{_TOP + _PLOT_H / 2}" text-anchor="middle" '
                 f'font-size="13" fill="#111111" '
                 f'transform="rotate(-90 16 {_TOP + _PLOT_H / 2})">Quality</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"
