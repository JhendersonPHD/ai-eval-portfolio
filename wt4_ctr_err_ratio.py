"""Element center offset ratio for click grounding (pure stdlib).

Normalizes click error relative to the target box: the Euclidean
distance from the click point to the box center divided by the box
diagonal ``sqrt(width**2 + height**2)``. Ratio 0.0 is a dead-center
click; 0.5 is a corner (or any point at center-to-corner distance);
above 0.5 the click is outside the box. Boxes may be ``(x1, y1, x2,
y2)`` sequences or dicts with ``x1``/``y1``/``x2``/``y2`` or
``x``/``y``/``width``/``height`` (or ``w``/``h``); points are
``(x, y)`` sequences or dicts with ``x``/``y``. No CLI.

Public API: ``normalize_box``, ``normalize_point``, ``box_center``,
``box_diagonal``, ``center_offset_ratio``, ``evaluate_click``,
``evaluate_clicks``.
Report schema ``l3-portfolio/wt4-ctr-err-ratio/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-ctr-err-ratio/v1"
DEFAULT_THRESHOLD = 0.5  # ratio <= 0.5 means the click is inside the box


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return float(value)


def normalize_box(box):
    """Return ``(x1, y1, x2, y2)`` floats; requires positive size."""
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
    if x2 <= x1 or y2 <= y1:
        raise ValueError(f"box must have positive width and height: {box!r}")
    return x1, y1, x2, y2


def normalize_point(point):
    """Return ``(x, y)`` floats for a sequence or ``x``/``y`` dict."""
    if isinstance(point, dict):
        if "x" not in point or "y" not in point:
            raise ValueError(f"point dict needs x and y: {point!r}")
        coords = (point["x"], point["y"])
    else:
        try:
            coords = tuple(point)
        except TypeError:
            raise ValueError(f"point must be a sequence or dict, got {point!r}") from None
        if len(coords) != 2:
            raise ValueError(f"point sequence needs 2 coords, got {point!r}")
    return _num(coords[0], "x"), _num(coords[1], "y")


def box_center(box):
    """Center ``(cx, cy)`` of a box."""
    x1, y1, x2, y2 = normalize_box(box)
    return (x1 + x2) / 2, (y1 + y2) / 2


def box_diagonal(box):
    """Diagonal length ``sqrt(width**2 + height**2)`` of a box."""
    x1, y1, x2, y2 = normalize_box(box)
    return math.hypot(x2 - x1, y2 - y1)


def center_offset_ratio(point, box):
    """Distance from point to box center, divided by box diagonal."""
    px, py = normalize_point(point)
    cx, cy = box_center(box)
    return math.hypot(px - cx, py - cy) / box_diagonal(box)


def evaluate_click(point, box, threshold=DEFAULT_THRESHOLD):
    """Score one click against its target box."""
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must be in [0, 1]")
    px, py = normalize_point(point)
    x1, y1, x2, y2 = normalize_box(box)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    diagonal = math.hypot(x2 - x1, y2 - y1)
    offset = math.hypot(px - cx, py - cy)
    ratio = offset / diagonal
    return {"schema": SCHEMA, "point": (px, py), "center": (cx, cy),
            "offset_px": round(offset, 4), "diagonal": round(diagonal, 4),
            "ratio": round(ratio, 4), "inside": x1 <= px <= x2 and y1 <= py <= y2,
            "threshold": threshold, "pass": ratio <= threshold}


def evaluate_clicks(pairs, threshold=DEFAULT_THRESHOLD):
    """Score ``(point, box)`` pairs; return (results, report)."""
    results = [evaluate_click(p, b, threshold=threshold) for p, b in pairs]
    return results, {"schema": SCHEMA, "checked": len(results),
                     "inside": sum(1 for r in results if r["inside"]),
                     "passed": sum(1 for r in results if r["pass"]),
                     "mean_ratio": round(
                         sum(r["ratio"] for r in results) / len(results), 4)
                     if results else 0.0,
                     "entries": results}
