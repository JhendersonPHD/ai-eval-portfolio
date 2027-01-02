"""HiDPI <-> logical viewport box mapping (pure stdlib).

``devicePixelRatio`` is physical pixels per logical (CSS) pixel, so
``physical = logical * dpr``. ``logical_to_physical`` returns integer
physical bounds with near edges floored and far edges ceiled, so the
physical crop always covers the logical region. ``physical_to_logical``
divides exactly (floats, no rounding). ``convert_box`` rescales between
any two DPRs in float space. Inverted and dict boxes are normalised.

Public API: ``logical_to_physical``, ``physical_to_logical``,
``convert_box``, ``scale_point``, ``roundtrip_error``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-vp-box-scale/v1"


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def _dpr(value, name="dpr"):
    dpr = _num(value, name)
    if dpr <= 0:
        raise ValueError(f"{name} must be positive")
    return dpr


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


def logical_to_physical(box, dpr):
    """Logical box -> integer physical box (near floor, far ceil)."""
    dpr = _dpr(dpr)
    x1, y1, x2, y2 = _parse_box(box)
    return (math.floor(x1 * dpr), math.floor(y1 * dpr),
            math.ceil(x2 * dpr), math.ceil(y2 * dpr))


def physical_to_logical(box, dpr):
    """Physical box -> logical box by exact division (floats)."""
    dpr = _dpr(dpr)
    return tuple(v / dpr for v in _parse_box(box))


def convert_box(box, from_dpr, to_dpr):
    """Rescale a box from one DPR's space to another (floats)."""
    factor = _dpr(to_dpr, "to_dpr") / _dpr(from_dpr, "from_dpr")
    return tuple(v * factor for v in _parse_box(box))


def scale_point(point, factor):
    """Scale an ``(x, y)`` point by ``factor`` (floats)."""
    try:
        x, y = point
    except (TypeError, ValueError) as exc:
        raise ValueError("point must be (x, y)") from exc
    factor = _num(factor, "factor")
    return (_num(x, "x") * factor, _num(y, "y") * factor)


def roundtrip_error(box, dpr):
    """Max |logical - physical_to_logical(logical_to_physical)| per coord."""
    original = _parse_box(box)
    restored = physical_to_logical(logical_to_physical(original, dpr), dpr)
    return max(abs(a - b) for a, b in zip(original, restored))
