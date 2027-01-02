"""Safe crop box padder (pure stdlib).

Expand a target UI bounding box by a context margin, clamped cleanly
inside viewport bounds so a crop never leaves the screen. Boxes are
``(x1, y1, x2, y2)`` (dicts with ``x1``/``y1``/``x2``/``y2`` or
``x``/``y``/``width``/``height`` also accepted). Without a viewport
the box is normalized ``[0, 1]`` and ``margin`` is an absolute
fraction of the viewport; with ``viewport=(width, height)`` the box
and margin are pixels. ``pad_relative`` scales the margin by the
box's own width/height instead. No CLI.

Public API: ``pad_box``, ``pad_relative``, ``pad_boxes``.
Report schema ``l3-portfolio/wt4-crop-pad-r05/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-crop-pad-r05/v1"


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _raw_box(box):
    if isinstance(box, dict):
        if {"x1", "y1", "x2", "y2"} <= box.keys():
            return (box["x1"], box["y1"], box["x2"], box["y2"])
        if {"x", "y"} <= box.keys() and (
                {"width", "height"} <= box.keys() or {"w", "h"} <= box.keys()):
            width, height = box.get("width", box.get("w")), box.get("height", box.get("h"))
            return (box["x"], box["y"], box["x"] + width, box["y"] + height)
        raise ValueError(f"box dict needs x1/y1/x2/y2 or x/y/width/height: {box!r}")
    try:
        coords = tuple(box)
    except TypeError:
        raise ValueError(f"box must be a sequence or dict, got {box!r}") from None
    if len(coords) != 4:
        raise ValueError(f"box sequence needs 4 coords, got {box!r}")
    return coords


def _viewport(viewport):
    if viewport is None:
        return None
    try:
        width, height = viewport
    except (TypeError, ValueError):
        raise ValueError(f"viewport must be (width, height), got {viewport!r}") from None
    if isinstance(width, bool) or not isinstance(width, int) or width <= 0 \
            or isinstance(height, bool) or not isinstance(height, int) or height <= 0:
        raise ValueError(f"viewport must be positive ints, got {viewport!r}")
    return width, height


def _validate(box, viewport):
    x1, y1, x2, y2 = (_num(c, n) for c, n in zip(_raw_box(box),
                                                 ("x1", "y1", "x2", "y2")))
    if not x1 < x2 or not y1 < y2:
        raise ValueError(f"box needs x1 < x2 and y1 < y2, got {(x1, y1, x2, y2)}")
    if viewport is None:
        if not (0 <= x1 and x2 <= 1 and 0 <= y1 and y2 <= 1):
            raise ValueError(f"normalized box needs 0 <= coords <= 1, got {(x1, y1, x2, y2)}")
        return x1, y1, x2, y2, 1.0, 1.0
    width, height = viewport
    if not (0 <= x1 and x2 <= width and 0 <= y1 and y2 <= height):
        raise ValueError(f"box must lie inside viewport {viewport}, got {(x1, y1, x2, y2)}")
    return x1, y1, x2, y2, float(width), float(height)


def _pad(x1, y1, x2, y2, mx, my, max_x, max_y):
    return (max(0.0, x1 - mx), max(0.0, y1 - my),
            min(max_x, x2 + mx), min(max_y, y2 + my))


def pad_box(box, margin, viewport=None):
    """Expand ``box`` by ``margin`` on every side, clamped to bounds.

    ``margin`` is an absolute fraction (no viewport) or pixels
    (with viewport); must be >= 0. Returns a 4-tuple of floats.
    """
    margin = _num(margin, "margin")
    if margin < 0:
        raise ValueError(f"margin must be >= 0, got {margin!r}")
    x1, y1, x2, y2, max_x, max_y = _validate(box, _viewport(viewport))
    return _pad(x1, y1, x2, y2, margin, margin, max_x, max_y)


def pad_relative(box, relative, viewport=None):
    """Expand ``box`` by ``relative`` * its own width/height per side.

    ``relative`` must be >= 0; result clamped to viewport bounds.
    """
    relative = _num(relative, "relative")
    if relative < 0:
        raise ValueError(f"relative must be >= 0, got {relative!r}")
    x1, y1, x2, y2, max_x, max_y = _validate(box, _viewport(viewport))
    return _pad(x1, y1, x2, y2, relative * (x2 - x1), relative * (y2 - y1),
                max_x, max_y)


def pad_boxes(boxes, margin, viewport=None, relative=False):
    """Pad every box in ``boxes``; returns a list of padded boxes."""
    fn = pad_relative if relative else pad_box
    return [fn(box, margin, viewport=viewport) for box in boxes]
