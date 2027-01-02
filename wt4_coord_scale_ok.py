"""Normalized 0-1000 coordinate converter (pure stdlib).

Translates relative coordinates in ``[0, 1000]`` (the GUI-grounding
convention) into pixel space and back, using integer arithmetic only
so repeated conversions do not drift. Relative ``1000`` maps to the
last valid pixel (``dim - 1``); out-of-range values are clamped.
No CLI.

Public API: ``rel_to_pixel``, ``pixel_to_rel``, ``convert_point``,
``convert_box``, ``convert_box_to_rel``.
Report schema ``l3-portfolio/wt4-coord-scale-ok/v1``.
"""
SCHEMA = "l3-portfolio/wt4-coord-scale-ok/v1"
REL_MAX = 1000


def _dim(dim, name):
    if isinstance(dim, bool) or not isinstance(dim, int) or dim < 2:
        raise ValueError(f"{name} must be an int >= 2")
    return dim


def _rel(value, name):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an int in [0, 1000]")
    return min(max(value, 0), REL_MAX)


def rel_to_pixel(rel, dim):
    """Map relative coordinate in [0, 1000] to pixel in [0, dim-1].

    Integer rounding: ``(rel * (dim - 1) + 500) // 1000``.
    """
    dim = _dim(dim, "dim")
    rel = _rel(rel, "rel")
    return (rel * (dim - 1) + REL_MAX // 2) // REL_MAX


def pixel_to_rel(pixel, dim):
    """Map pixel in [0, dim-1] back to relative [0, 1000]."""
    dim = _dim(dim, "dim")
    if isinstance(pixel, bool) or not isinstance(pixel, int):
        raise ValueError("pixel must be an int")
    pixel = min(max(pixel, 0), dim - 1)
    return (pixel * REL_MAX + (dim - 1) // 2) // (dim - 1)


def convert_point(point, width, height):
    """Convert a relative (x, y) point to pixels (x_px, y_px)."""
    try:
        x, y = point
    except (TypeError, ValueError) as exc:
        raise ValueError("point must be (x, y)") from exc
    return rel_to_pixel(x, width), rel_to_pixel(y, height)


def convert_box(box, width, height):
    """Convert a relative (x1, y1, x2, y2) box to pixel space."""
    try:
        x1, y1, x2, y2 = box
    except (TypeError, ValueError) as exc:
        raise ValueError("box must be (x1, y1, x2, y2)") from exc
    px1, py1 = convert_point((x1, y1), width, height)
    px2, py2 = convert_point((x2, y2), width, height)
    if px2 < px1:
        px1, px2 = px2, px1
    if py2 < py1:
        py1, py2 = py2, py1
    return {"schema": SCHEMA, "x1": px1, "y1": py1, "x2": px2, "y2": py2,
            "width": width, "height": height}


def convert_box_to_rel(box, width, height):
    """Convert a pixel (x1, y1, x2, y2) box back to relative space."""
    try:
        x1, y1, x2, y2 = box
    except (TypeError, ValueError) as exc:
        raise ValueError("box must be (x1, y1, x2, y2)") from exc
    rx1, ry1 = pixel_to_rel(x1, width), pixel_to_rel(y1, height)
    rx2, ry2 = pixel_to_rel(x2, width), pixel_to_rel(y2, height)
    if rx2 < rx1:
        rx1, rx2 = rx2, rx1
    if ry2 < ry1:
        ry1, ry2 = ry2, ry1
    return {"schema": SCHEMA, "x1": rx1, "y1": ry1, "x2": rx2, "y2": ry2,
            "width": width, "height": height}
