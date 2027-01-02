"""Click-point distance scorer: normalized distance to target center.

``center_distance`` is the raw Euclidean distance (pixels) from a predicted
click to the ground-truth box center. ``normalized_center_distance``
divides by the image diagonal when ``width``/``height`` are given, else by
the target box's own diagonal (scale-invariant per target, in the spirit
of DotD normalized center distance). ``distance_score`` is
``1 - min(1, normalized)``: 1.0 at the center, 0.0 at or beyond one
normalization unit. Degenerate (zero-area) target: normalized is 0.0 on
the exact center, 1.0 anywhere else.

Public API: ``box_center``, ``center_distance``,
``normalized_center_distance``, ``distance_score``, ``check_click_distance``,
``check_click_distances``. Report schema
``l3-portfolio/wt4-click-dist-sc/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-click-dist-sc/v1"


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


def _dim(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive int")
    return value


def box_center(box):
    """Center ``(cx, cy)`` of a box (inverted boxes normalised first)."""
    x1, y1, x2, y2 = _parse_box(box)
    return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)


def center_distance(point, box):
    """Euclidean distance in pixels from ``point`` to the box center."""
    x, y = _parse_point(point)
    cx, cy = box_center(box)
    return math.hypot(x - cx, y - cy)


def _normalizer(box, width, height):
    if (width is None) != (height is None):
        raise ValueError("width and height must be given together")
    if width is not None:
        return math.hypot(_dim(width, "width"), _dim(height, "height"))
    x1, y1, x2, y2 = _parse_box(box)
    return math.hypot(x2 - x1, y2 - y1)


def normalized_center_distance(point, box, width=None, height=None):
    """Distance to center / image diagonal (or target-box diagonal)."""
    distance = center_distance(point, box)
    scale = _normalizer(box, width, height)
    if scale == 0.0:  # degenerate target: exact center only
        return 0.0 if distance == 0.0 else 1.0
    return distance / scale


def distance_score(point, box, width=None, height=None):
    """1.0 at the center, decaying linearly to 0.0 at one unit away."""
    return 1.0 - min(1.0, normalized_center_distance(point, box, width, height))


def check_click_distance(point, box, width=None, height=None, max_normalized=0.05):
    """Score one predicted click against one ground-truth box."""
    normalized = normalized_center_distance(point, box, width, height)
    return {"schema": SCHEMA, "point": list(_parse_point(point)),
            "center": list(box_center(box)),
            "distance_px": round(center_distance(point, box), 4),
            "normalized": round(normalized, 4),
            "score": round(1.0 - min(1.0, normalized), 4),
            "passes": normalized <= _num(max_normalized, "max_normalized"),
            "max_normalized": _num(max_normalized, "max_normalized"),
            "normalizer": "image_diagonal" if width is not None else "box_diagonal"}


def check_click_distances(pairs, width=None, height=None, max_normalized=0.05):
    """Score ``(point, box)`` pairs; return (entries, report)."""
    entries = [check_click_distance(p, b, width=width, height=height,
                                    max_normalized=max_normalized)
               for p, b in pairs]
    n = len(entries)
    return entries, {"schema": SCHEMA, "checked": n,
                     "passed": sum(1 for e in entries if e["passes"]),
                     "pass_rate": round(sum(1 for e in entries if e["passes"]) / n, 4) if n else 0.0,
                     "mean_distance_px": round(sum(e["distance_px"] for e in entries) / n, 4) if n else 0.0,
                     "mean_normalized": round(sum(e["normalized"] for e in entries) / n, 4) if n else 0.0,
                     "mean_score": round(sum(e["score"] for e in entries) / n, 4) if n else 0.0,
                     "max_normalized": _num(max_normalized, "max_normalized"),
                     "normalizer": "image_diagonal" if width is not None else "box_diagonal",
                     "entries": entries}
