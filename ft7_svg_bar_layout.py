"""Horizontal SVG bar-chart geometry (pure Python, stdlib only).

Layout only — no SVG string. Computes bar x/width, category-label and
value-label offsets, the zero line, and the viewBox height for a
horizontal bar chart. Distinct from ``svg_bar_scale_calc`` (vertical
heights) and ``svg_bar_chart`` (full vertical SVG rendering): here
bars run left-to-right, negative values extend left of the zero line,
and value labels sit outside the bar end when they fit in the reserved
value-label gutter, otherwise inside near the bar end.

Public API:
    compute_viewbox_height(count, *, row_height=28, margin_top=16,
                           margin_bottom=16) -> int/float
    layout_horizontal_bars(rows, *, width=800, label_width=180,
                           value_label_reserve=64, margin_top=16,
                           margin_bottom=16, row_height=28,
                           bar_height=16, label_gap=8) -> dict
    render_markdown(layout) -> str

Layout dict: ``{schema, viewBox, domain, scale, zero_x, plot, bars}``.
Each bar: ``{label, value, x, y, width, height, direction, row_y,
label_x, label_y, label_anchor, value_label_x, value_label_y,
value_label_anchor}``. Coordinates are viewBox pixels; text y is the
bar's vertical center (use ``dominant-baseline="central"`` in SVG).
Domain always includes zero (honest ratios); all-zero input gets
domain ``[0, 1]``. Strict L2/L3 air-gap: no lane/host terms.
"""
import math

SCHEMA = "l3-portfolio/ft7-svg-bar-layout/v1"


class BarLayoutError(ValueError):
    """Raised for bad rows or layout parameters."""


def _number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise BarLayoutError(f"{field} must be a finite number, got {value!r}")
    return float(value)


def compute_viewbox_height(count, *, row_height=28, margin_top=16, margin_bottom=16):
    """ViewBox height for ``count`` rows: margins + count * row_height."""
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise BarLayoutError(f"count must be a positive int, got {count!r}")
    row_height = _number(row_height, "row_height")
    margin_top = _number(margin_top, "margin_top")
    margin_bottom = _number(margin_bottom, "margin_bottom")
    if row_height <= 0 or margin_top < 0 or margin_bottom < 0:
        raise BarLayoutError("row_height must be > 0; margins must be >= 0")
    return margin_top + count * row_height + margin_bottom


def _validate_rows(rows):
    if not isinstance(rows, (list, tuple)) or not rows:
        raise BarLayoutError("rows must be a non-empty list of {'label', 'value'} dicts")
    validated = []
    for row in rows:
        if not isinstance(row, dict) or "label" not in row or "value" not in row:
            raise BarLayoutError("each row must be a dict with 'label' and 'value'")
        if not isinstance(row["label"], str) or not row["label"].strip():
            raise BarLayoutError("row label must be a non-empty str")
        validated.append({"label": row["label"].strip(),
                          "value": _number(row["value"], "row value")})
    return validated


def layout_horizontal_bars(rows, *, width=800, label_width=180,
                          value_label_reserve=64, margin_top=16,
                          margin_bottom=16, row_height=28,
                          bar_height=16, label_gap=8):
    """Compute horizontal bar geometry for ``rows`` in a ``width`` viewBox.

    Plot area starts at ``x=label_width`` (category-label gutter) and
    ends ``value_label_reserve`` px before the right edge (value-label
    gutter). Negative values extend left of the zero line.
    """
    validated = _validate_rows(rows)
    width = _number(width, "width")
    label_width = _number(label_width, "label_width")
    value_label_reserve = _number(value_label_reserve, "value_label_reserve")
    margin_top = _number(margin_top, "margin_top")
    margin_bottom = _number(margin_bottom, "margin_bottom")
    row_height = _number(row_height, "row_height")
    bar_height = _number(bar_height, "bar_height")
    label_gap = _number(label_gap, "label_gap")
    if label_width < 0 or value_label_reserve < 0 or label_gap < 0:
        raise BarLayoutError("label_width, value_label_reserve, label_gap must be >= 0")
    if margin_top < 0 or margin_bottom < 0:
        raise BarLayoutError("margins must be >= 0")
    if row_height <= 0 or bar_height <= 0 or bar_height > row_height:
        raise BarLayoutError("need 0 < bar_height <= row_height")
    plot_left, plot_right = label_width, width - value_label_reserve
    if plot_right - plot_left < 40:
        raise BarLayoutError("plot area too narrow: reduce label_width/value_label_reserve or increase width")

    values = [row["value"] for row in validated]
    lo, hi = min(0.0, min(values)), max(0.0, max(values))
    if hi == lo:
        hi = lo + 1.0
    scale = (plot_right - plot_left) / (hi - lo)
    zero_x = plot_left + (0.0 - lo) * scale

    bars = []
    for index, row in enumerate(validated):
        row_y = margin_top + index * row_height
        bar_y = row_y + (row_height - bar_height) / 2
        value_x = zero_x + row["value"] * scale
        direction = "positive" if row["value"] > 0 else "negative" if row["value"] < 0 else "zero"
        if direction == "positive":
            x, bar_width = zero_x, value_x - zero_x
            if value_x + label_gap <= plot_right:
                label_x, anchor = value_x + label_gap, "start"
            else:
                label_x, anchor = value_x - label_gap, "end"
        elif direction == "negative":
            x, bar_width = value_x, zero_x - value_x
            if value_x - label_gap >= plot_left:
                label_x, anchor = value_x - label_gap, "end"
            else:
                label_x, anchor = value_x + label_gap, "start"
        else:
            x, bar_width = zero_x, 0.0
            label_x, anchor = zero_x + label_gap, "start"
        bars.append({
            "label": row["label"], "value": row["value"],
            "x": x, "y": bar_y, "width": bar_width, "height": bar_height,
            "direction": direction, "row_y": row_y,
            "label_x": plot_left - label_gap, "label_y": bar_y + bar_height / 2,
            "label_anchor": "end",
            "value_label_x": label_x, "value_label_y": bar_y + bar_height / 2,
            "value_label_anchor": anchor,
        })
    height = compute_viewbox_height(len(validated), row_height=row_height,
                                    margin_top=margin_top, margin_bottom=margin_bottom)
    return {
        "schema": SCHEMA,
        "viewBox": {"width": width, "height": height, "x": 0, "y": 0},
        "domain": [lo, hi], "scale": scale, "zero_x": zero_x,
        "plot": {"left": plot_left, "right": plot_right,
                 "top": margin_top, "bottom": height - margin_bottom},
        "bars": bars,
    }


def render_markdown(layout):
    """Render a layout as a Markdown geometry summary."""
    lines = [f"# Horizontal bar layout ({len(layout['bars'])} bars)", "",
             f"- viewBox: {layout['viewBox']['width']:g} x {layout['viewBox']['height']:g}",
             f"- domain: [{layout['domain'][0]:g}, {layout['domain'][1]:g}], zero_x: {layout['zero_x']:g}", ""]
    for bar in layout["bars"]:
        lines.append(f"- {bar['label']}: value {bar['value']:g}, x={bar['x']:g}, "
                     f"width={bar['width']:g}, value-label x={bar['value_label_x']:g} ({bar['value_label_anchor']})")
    return "\n".join(lines) + "\n"
