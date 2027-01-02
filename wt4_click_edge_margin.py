"""Signed inward pixel margin from a click point to a target box (pure stdlib).

Complements ``wt4_click_hit_box`` (hit / Euclidean distance) with how *far
inside* a click sits: a click 1px from an edge is a hit but fragile under
rendering / coordinate jitter, while a centred click is robust.

Definition: for a point inside the box (edges inclusive), the margin is the
minimum distance to any of the four edges (``>= 0``). For a point outside,
the margin is the negated Euclidean distance to the box (``< 0``), so the
sign alone classifies inside / on-edge / outside and magnitude is always
in pixels. Degenerate (zero-area) boxes work: only the exact point scores 0.

Public API: ``edge_margins``, ``click_edge_margin``, ``classify_margin``,
``is_safe_click``, ``check_click_margin``, ``check_click_margins``.
Report schema ``l3-portfolio/wt4-click-edge-margin/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-click-edge-margin/v1"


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


def edge_margins(point, box):
    """Signed inward distance to each edge: left/right/top/bottom.

    Positive when the point is on the inward side of that edge, zero on
    the edge, negative beyond it. All four ``>= 0`` iff inside (inclusive).
    """
    x, y = _parse_point(point)
    x1, y1, x2, y2 = _parse_box(box)
    return {"left": x - x1, "right": x2 - x, "top": y - y1,
            "bottom": y2 - y}


def click_edge_margin(point, box):
    """Signed inward pixel margin: min edge distance inside, else -distance."""
    margins = edge_margins(point, box)
    if all(v >= 0 for v in margins.values()):
        return min(margins.values())
    x, y = _parse_point(point)
    x1, y1, x2, y2 = _parse_box(box)
    dx = max(x1 - x, 0.0, x - x2)
    dy = max(y1 - y, 0.0, y - y2)
    return -math.hypot(dx, dy)


def classify_margin(margin):
    """``"inside"`` (>0), ``"on_edge"`` (==0), or ``"outside"`` (<0)."""
    margin = _num(margin, "margin")
    if margin > 0:
        return "inside"
    if margin < 0:
        return "outside"
    return "on_edge"


def is_safe_click(point, box, min_margin=0):
    """True iff the click's signed margin is at least ``min_margin`` px."""
    return click_edge_margin(point, box) >= _num(min_margin, "min_margin")


def check_click_margin(point, box, min_margin=0):
    """Score one predicted click against one ground-truth box."""
    margin = click_edge_margin(point, box)
    return {"schema": SCHEMA, "point": list(_parse_point(point)),
            "margin": round(margin, 4),
            "classification": classify_margin(margin),
            "edge_margins": {k: round(v, 4)
                             for k, v in edge_margins(point, box).items()},
            "safe": margin >= _num(min_margin, "min_margin"),
            "min_margin": _num(min_margin, "min_margin")}


def check_click_margins(pairs, min_margin=0):
    """Score ``(point, box)`` pairs; return (entries, report)."""
    entries = [check_click_margin(p, b, min_margin=min_margin)
               for p, b in pairs]
    n = len(entries)
    return entries, {"schema": SCHEMA, "checked": n,
                     "safe": sum(1 for e in entries if e["safe"]),
                     "safe_rate": round(sum(1 for e in entries if e["safe"]) / n, 4) if n else 0.0,
                     "inside": sum(1 for e in entries if e["classification"] == "inside"),
                     "on_edge": sum(1 for e in entries if e["classification"] == "on_edge"),
                     "outside": sum(1 for e in entries if e["classification"] == "outside"),
                     "mean_margin": round(sum(e["margin"] for e in entries) / n, 4) if n else 0.0,
                     "min_observed_margin": min((e["margin"] for e in entries), default=0.0),
                     "min_margin": _num(min_margin, "min_margin"),
                     "entries": entries}
