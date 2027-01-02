"""Bounding-box clamp helper for predicted GUI rects (pure stdlib).

Clamps a predicted rectangle inside viewport bounds, optionally
expanding it by ``pad`` first. A rect that fits after padding keeps
its size and is shifted inside; a rect larger than the viewport is
shrunk to the viewport. Inverted corners are normalized. No CLI.

Public API: ``clamp_bbox``, ``clamp_rects``, ``is_inside``.
Report schema ``l3-portfolio/wt4-bbox-pad-clamp/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-bbox-pad-clamp/v1"


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def _parse_rect(rect):
    """Return (x1, y1, x2, y2) floats from dict or 4-sequence."""
    if isinstance(rect, dict):
        try:
            x1, y1, x2, y2 = rect["x1"], rect["y1"], rect["x2"], rect["y2"]
        except KeyError as exc:
            raise ValueError("rect dict needs x1, y1, x2, y2") from exc
    else:
        try:
            x1, y1, x2, y2 = rect
        except (TypeError, ValueError) as exc:
            raise ValueError("rect must be dict or 4-sequence (x1, y1, x2, y2)") from exc
    return (_num(x1, "x1"), _num(y1, "y1"), _num(x2, "x2"), _num(y2, "y2"))


def _parse_viewport(viewport):
    try:
        width, height = viewport
    except (TypeError, ValueError) as exc:
        raise ValueError("viewport must be (width, height)") from exc
    width, height = _num(width, "viewport width"), _num(height, "viewport height")
    if width <= 0 or height <= 0:
        raise ValueError("viewport width and height must be > 0")
    return width, height


def clamp_bbox(rect, viewport, pad=0):
    """Clamp ``rect`` inside ``viewport`` (width, height) after padding.

    ``pad`` expands the rect on all sides before clamping; negative
    pad shrinks it. Returns ``{schema, x1, y1, x2, y2, width, height,
    clamped, padded}`` where ``clamped`` is True if any edge moved
    from the padded rect.
    """
    vw, vh = _parse_viewport(viewport)
    pad = _num(pad, "pad")
    x1, y1, x2, y2 = _parse_rect(rect)
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    px1, py1, px2, py2 = x1 - pad, y1 - pad, x2 + pad, y2 + pad
    # Preserve size when it fits; otherwise shrink to viewport.
    if px2 - px1 <= vw:
        nx1 = min(max(px1, 0.0), vw - (px2 - px1))
    else:
        nx1 = 0.0
    if py2 - py1 <= vh:
        ny1 = min(max(py1, 0.0), vh - (py2 - py1))
    else:
        ny1 = 0.0
    nx2 = nx1 + min(px2 - px1, vw)
    ny2 = ny1 + min(py2 - py1, vh)
    return {
        "schema": SCHEMA, "x1": nx1, "y1": ny1, "x2": nx2, "y2": ny2,
        "width": nx2 - nx1, "height": ny2 - ny1,
        "clamped": (nx1, ny1, nx2, ny2) != (px1, py1, px2, py2),
        "padded": pad != 0,
    }


def is_inside(rect, viewport):
    """True iff rect (after normalizing inverted corners) lies in viewport."""
    vw, vh = _parse_viewport(viewport)
    x1, y1, x2, y2 = _parse_rect(rect)
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    return x1 >= 0 and y1 >= 0 and x2 <= vw and y2 <= vh


def clamp_rects(rects, viewport, pad=0):
    """Clamp each rect; return (clamped_list, report). Input not mutated."""
    if not isinstance(rects, list):
        raise ValueError("rects must be a list")
    clamped = [clamp_bbox(r, viewport, pad=pad) for r in rects]
    return clamped, {"schema": SCHEMA, "checked": len(clamped),
                     "clamped": sum(1 for c in clamped if c["clamped"]),
                     "entries": clamped}
