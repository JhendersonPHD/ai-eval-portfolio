"""Angular error between predicted and target drag vectors (pure stdlib).

A drag is a displacement ``(dx, dy)`` (use ``vector_from_drag`` to derive
it from start/end points). ``angular_error`` is the unsigned angle in
degrees, in [0, 180], computed via ``atan2(|cross|, dot)`` so it is
magnitude-invariant and numerically stable near 0 / 180. ``signed_angle_
error`` is in (-180, 180]: positive when the prediction is rotated
counter-clockwise from the target in math coordinates (y up; on screen
y-down the visual sense flips).

Zero-length vectors have no direction: ``angular_error`` returns None.
``check_drag`` scores both-zero as 0.0 and exactly-one-zero as 90.0 with
``zero_vector=True`` so batch reports never drop a drag silently.

Public API: ``vector_from_drag``, ``vector_magnitude``, ``angular_error``,
``signed_angle_error``, ``check_drag``, ``check_drags``.
Report schema ``l3-portfolio/wt4-drag-angle-acc/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-drag-angle-acc/v1"


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def _parse_vector(vector, name):
    try:
        dx, dy = vector
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a (dx, dy) pair") from exc
    return _num(dx, f"{name}.dx"), _num(dy, f"{name}.dy")


def _parse_point(point, name):
    try:
        x, y = point
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be an (x, y) pair") from exc
    return _num(x, f"{name}.x"), _num(y, f"{name}.y")


def vector_from_drag(start, end):
    """Displacement ``(dx, dy)`` of a drag from start to end point."""
    sx, sy = _parse_point(start, "start")
    ex, ey = _parse_point(end, "end")
    return (ex - sx, ey - sy)


def vector_magnitude(vector):
    """Euclidean length of a ``(dx, dy)`` vector."""
    dx, dy = _parse_vector(vector, "vector")
    return math.hypot(dx, dy)


def _angles(pred, target):
    px, py = _parse_vector(pred, "pred")
    tx, ty = _parse_vector(target, "target")
    if math.hypot(px, py) == 0.0 or math.hypot(tx, ty) == 0.0:
        return None, None
    dot = px * tx + py * ty
    cross = tx * py - ty * px
    return (math.degrees(math.atan2(abs(cross), dot)),
            math.degrees(math.atan2(cross, dot)))


def angular_error(pred, target):
    """Unsigned angle in degrees between vectors; None if either is zero."""
    return _angles(pred, target)[0]


def signed_angle_error(pred, target):
    """Signed angle in (-180, 180] degrees; None if either vector is zero."""
    return _angles(pred, target)[1]


def check_drag(pred, target, max_error_deg=15.0):
    """Score one predicted drag vector against one target drag vector."""
    unsigned, signed = _angles(pred, target)
    zero = unsigned is None
    if zero:
        both_zero = (vector_magnitude(pred) == 0.0
                     and vector_magnitude(target) == 0.0)
        unsigned, signed = (0.0, 0.0) if both_zero else (90.0, 0.0)
    limit = _num(max_error_deg, "max_error_deg")
    return {"schema": SCHEMA, "pred": list(_parse_vector(pred, "pred")),
            "target": list(_parse_vector(target, "target")),
            "error_deg": round(unsigned, 4),
            "signed_error_deg": round(signed, 4),
            "zero_vector": zero,
            "passes": unsigned <= limit,
            "max_error_deg": limit}


def check_drags(pairs, max_error_deg=15.0):
    """Score ``(pred, target)`` vector pairs; return (entries, report)."""
    entries = [check_drag(p, t, max_error_deg=max_error_deg) for p, t in pairs]
    n = len(entries)
    return entries, {"schema": SCHEMA, "checked": n,
                     "passed": sum(1 for e in entries if e["passes"]),
                     "pass_rate": round(sum(1 for e in entries if e["passes"]) / n, 4) if n else 0.0,
                     "mean_error_deg": round(sum(e["error_deg"] for e in entries) / n, 4) if n else 0.0,
                     "max_error_deg_observed": max((e["error_deg"] for e in entries), default=0.0),
                     "zero_vectors": sum(1 for e in entries if e["zero_vector"]),
                     "max_error_deg": _num(max_error_deg, "max_error_deg"),
                     "entries": entries}
