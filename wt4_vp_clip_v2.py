"""Viewport clip bounds for predicted boxes (pure stdlib).

Clamps a predicted bounding box to the active viewport rectangle
``[0, width] x [0, height]`` and reports how much area was clipped.
A box with no visible area clips to ``None``. Boxes may be
``(x1, y1, x2, y2)`` sequences or dicts with ``x1``/``y1``/``x2``/``y2``
or ``x``/``y``/``width``/``height`` (or ``w``/``h``); viewports are
``(width, height)`` pairs or dicts with ``width``/``height`` (or
``w``/``h``). No CLI.

Public API: ``normalize_viewport``, ``normalize_box``, ``box_area``,
``clip_box``, ``clip_report``, ``clip_boxes``, ``clip_boxes_report``.
Report schema ``l3-portfolio/wt4-vp-clip-v2/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-vp-clip-v2/v1"


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return float(value)


def normalize_viewport(viewport):
    """Return ``(width, height)`` floats; both must be positive."""
    if isinstance(viewport, dict):
        if "width" in viewport and "height" in viewport:
            coords = (viewport["width"], viewport["height"])
        elif "w" in viewport and "h" in viewport:
            coords = (viewport["w"], viewport["h"])
        else:
            raise ValueError(f"viewport dict needs width/height: {viewport!r}")
    else:
        try:
            coords = tuple(viewport)
        except TypeError:
            raise ValueError(f"viewport must be a pair or dict, got {viewport!r}") from None
        if len(coords) != 2:
            raise ValueError(f"viewport needs 2 values, got {viewport!r}")
    width, height = _num(coords[0], "width"), _num(coords[1], "height")
    if width <= 0 or height <= 0:
        raise ValueError(f"viewport dimensions must be positive: {viewport!r}")
    return width, height


def normalize_box(box):
    """Return ``(x1, y1, x2, y2)`` floats; requires x2 >= x1, y2 >= y1."""
    if isinstance(box, dict):
        if {"x1", "y1", "x2", "y2"} <= box.keys():
            coords = (box["x1"], box["y1"], box["x2"], box["y2"])
        elif {"x", "y"} <= box.keys() and (
                {"width", "height"} <= box.keys() or {"w", "h"} <= box.keys()):
            width = box.get("width", box.get("w"))
            height = box.get("height", box.get("h"))
            coords = (box["x"], box["y"], box["x"] + width, box["y"] + height)
        else:
            raise ValueError(f"box dict needs x1/y1/x2/y2 or x/y/width/height: {box!r}")
    else:
        try:
            coords = tuple(box)
        except TypeError:
            raise ValueError(f"box must be a sequence or dict, got {box!r}") from None
        if len(coords) != 4:
            raise ValueError(f"box sequence needs 4 coords, got {box!r}")
    x1, y1, x2, y2 = (_num(c, n) for c, n in zip(coords, ("x1", "y1", "x2", "y2")))
    if x2 < x1 or y2 < y1:
        raise ValueError(f"box corners out of order: {box!r}")
    return x1, y1, x2, y2


def box_area(box):
    """Area of a normalized box (0 for degenerate boxes)."""
    x1, y1, x2, y2 = normalize_box(box)
    return (x2 - x1) * (y2 - y1)


def _clamp(value, lo, hi):
    return min(max(value, lo), hi)


def clip_box(box, viewport):
    """Clipped ``(x1, y1, x2, y2)``, or None when fully outside."""
    width, height = normalize_viewport(viewport)
    x1, y1, x2, y2 = normalize_box(box)
    clipped = (_clamp(x1, 0.0, width), _clamp(y1, 0.0, height),
               _clamp(x2, 0.0, width), _clamp(y2, 0.0, height))
    if clipped[2] <= clipped[0] or clipped[3] <= clipped[1]:
        return None
    return clipped


def clip_report(box, viewport):
    """Clipped box plus original/visible/clipped areas and fraction."""
    width, height = normalize_viewport(viewport)
    original = normalize_box(box)
    clipped = clip_box(original, (width, height))
    original_area = (original[2] - original[0]) * (original[3] - original[1])
    visible_area = ((clipped[2] - clipped[0]) * (clipped[3] - clipped[1])
                    if clipped else 0.0)
    clipped_area = original_area - visible_area
    return {"schema": SCHEMA, "viewport": (width, height),
            "original": original, "clipped": clipped,
            "original_area": original_area, "visible_area": visible_area,
            "clipped_area": clipped_area,
            "clipped_fraction": round(clipped_area / original_area, 4)
            if original_area > 0 else 0.0,
            "fully_outside": clipped is None}


def clip_boxes(boxes, viewport):
    """Clipped boxes in input order (None for fully-outside boxes)."""
    width, height = normalize_viewport(viewport)
    return [clip_box(b, (width, height)) for b in boxes]


def clip_boxes_report(boxes, viewport):
    """Per-box clip reports plus aggregate counts and clipped area."""
    entries = [clip_report(b, viewport) for b in boxes]
    return {"schema": SCHEMA, "checked": len(entries),
            "fully_outside": sum(1 for e in entries if e["fully_outside"]),
            "unchanged": sum(1 for e in entries
                             if e["clipped"] == e["original"]),
            "total_clipped_area": sum(e["clipped_area"] for e in entries),
            "entries": entries}
