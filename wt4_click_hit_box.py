"""Point-in-box click accuracy checker (pure stdlib).

Checks whether predicted clicks land inside ground-truth rects.
Edges are inclusive. ``margin`` insets the box (positive = stricter,
negative = expands). Also reports Euclidean distance to the box
(0 when inside). No CLI.

Public API: ``point_in_box``, ``distance_to_box``, ``check_click``,
``check_clicks``.
Report schema ``l3-portfolio/wt4-click-hit-box/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-click-hit-box/v1"


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def _parse_point(point):
    try:
        x, y = point
    except (TypeError, ValueError) as exc:
        raise ValueError("point must be (x, y)") from exc
    return _num(x, "x"), _num(y, "y")


def _parse_box(box):
    if isinstance(box, dict):
        try:
            x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]
        except KeyError as exc:
            raise ValueError("box dict needs x1, y1, x2, y2") from exc
    else:
        try:
            x1, y1, x2, y2 = box
        except (TypeError, ValueError) as exc:
            raise ValueError("box must be dict or (x1, y1, x2, y2)") from exc
    x1, y1, x2, y2 = (_num(v, n) for v, n in
                      ((x1, "x1"), (y1, "y1"), (x2, "x2"), (y2, "y2")))
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    return x1, y1, x2, y2


def _inset(box, margin):
    x1, y1, x2, y2 = box
    return x1 + margin, y1 + margin, x2 - margin, y2 - margin


def point_in_box(point, box, margin=0):
    """True iff point lies in box (inclusive edges), after margin inset."""
    x, y = _parse_point(point)
    margin = _num(margin, "margin")
    x1, y1, x2, y2 = _inset(_parse_box(box), margin)
    if x2 < x1 or y2 < y1:  # margin larger than half the box
        return False
    return x1 <= x <= x2 and y1 <= y <= y2


def distance_to_box(point, box):
    """Euclidean distance from point to box; 0.0 when inside."""
    x, y = _parse_point(point)
    x1, y1, x2, y2 = _parse_box(box)
    dx = max(x1 - x, 0.0, x - x2)
    dy = max(y1 - y, 0.0, y - y2)
    return math.hypot(dx, dy)


def check_click(point, box, margin=0):
    """Score one predicted click against one ground-truth box."""
    return {"schema": SCHEMA, "point": list(_parse_point(point)),
            "hit": point_in_box(point, box, margin=margin),
            "distance": round(distance_to_box(point, box), 4),
            "margin": _num(margin, "margin")}


def check_clicks(pairs, margin=0):
    """Score ``(point, box)`` pairs; return (entries, report)."""
    entries = [check_click(p, b, margin=margin) for p, b in pairs]
    n = len(entries)
    return entries, {"schema": SCHEMA, "checked": n,
                     "hits": sum(1 for e in entries if e["hit"]),
                     "accuracy": round(sum(1 for e in entries if e["hit"]) / n, 4) if n else 0.0,
                     "mean_distance": round(sum(e["distance"] for e in entries) / n, 4) if n else 0.0,
                     "entries": entries}
