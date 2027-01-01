"""SVG bar-chart scale calculator (pure Python, stdlib only).

Maps metric values onto pixel heights for a vertical bar chart.
Layout only — no SVG rendering. The domain always includes zero
unless ``baseline="auto"`` is requested, so bar lengths stay honest
(truncated axes distort ratios). All-zero input gets a unit domain
instead of dividing by zero.

Public API:
    compute_scale(values, *, plot_height, baseline="zero", headroom=0.05)
    bar_geometry(values, *, plot_height, plot_top=0, baseline="zero",
                 headroom=0.05)
"""
import math

SCHEMA = "l3-portfolio/svg-bar-scale-calc/v1"


def _validate_values(values):
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError("values must be a non-empty list of numbers")
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            raise ValueError("every value must be a finite number")
    return [float(v) for v in values]


def _validate_plot(plot_height):
    if isinstance(plot_height, bool) or not isinstance(plot_height, (int, float)) \
            or not math.isfinite(plot_height) or plot_height <= 0:
        raise ValueError("plot_height must be a positive number")
    return float(plot_height)


def compute_scale(values, *, plot_height, baseline="zero", headroom=0.05):
    """Return the value->pixel scale for a plot area of ``plot_height`` px.

    ``baseline="zero"`` (default) forces the domain to include 0.
    ``headroom`` expands only the top of the domain by that fraction
    of the range, leaving room for value labels.
    """
    values = _validate_values(values)
    plot_height = _validate_plot(plot_height)
    if baseline not in ("zero", "auto"):
        raise ValueError("baseline must be 'zero' or 'auto'")
    if isinstance(headroom, bool) or not isinstance(headroom, (int, float)) \
            or not math.isfinite(headroom) or headroom < 0:
        raise ValueError("headroom must be a non-negative number")
    lo, hi = min(values), max(values)
    if baseline == "zero":
        lo, hi = min(0.0, lo), max(0.0, hi)
    if hi == lo:
        hi = lo + 1.0
    if headroom:
        hi += headroom * (hi - lo)
    scale = plot_height / (hi - lo)
    return {"schema": SCHEMA, "domain": [lo, hi], "scale": scale,
            "plot_height": plot_height, "baseline": baseline,
            "headroom": float(headroom),
            "zero_y": (hi - 0.0) * scale}


def bar_geometry(values, *, plot_height, plot_top=0, baseline="zero",
                 headroom=0.05):
    """One geometry dict per value: pixel height and top y in plot coords.

    ``y`` is the bar's top edge (plot_top + pixels above the value);
    ``baseline_y`` is the zero line's y. Negative bars extend below
    the zero line, so their ``y`` equals ``baseline_y``.
    """
    scale_info = compute_scale(values, plot_height=plot_height,
                               baseline=baseline, headroom=headroom)
    lo, hi, scale = scale_info["domain"][0], scale_info["domain"][1], scale_info["scale"]
    baseline_y = plot_top + (hi - 0.0) * scale
    geometry = []
    for value in _validate_values(values):
        value_y = plot_top + (hi - value) * scale
        geometry.append({"value": value,
                         "height": abs(baseline_y - value_y),
                         "y": min(value_y, baseline_y),
                         "baseline_y": baseline_y,
                         "direction": "positive" if value > 0 else
                         "negative" if value < 0 else "zero"})
    return geometry
