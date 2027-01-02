"""Resolution-independent coordinate normalizer (pure stdlib).

Converts raw screen pixel coordinates into normalized floats in
``[0.0, 1.0]`` (``x / width``, ``y / height``) so grounding predictions
and gold boxes can be compared across screen resolutions, and back.
Points are ``(x, y)``; boxes are ``(x1, y1, x2, y2)``. By default,
out-of-range inputs raise ``ValueError``; ``clamp=True`` clips them
into range instead. Denormalized coordinates are returned as floats
(no pixel rounding).

Public API: ``normalize_point``, ``denormalize_point``,
``normalize_box``, ``denormalize_box``, ``normalize_records``.
Report schema ``l3-portfolio/wt4-res-nrm-r57/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-res-nrm-r57/v1"


def _dim(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive finite number, got {value!r}")
    return float(value)


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _coords(value, count, name):
    try:
        coords = tuple(value)
    except TypeError:
        raise ValueError(f"{name} must be a sequence of {count} numbers, got {value!r}") from None
    if len(coords) != count:
        raise ValueError(f"{name} must have {count} coordinates, got {value!r}")
    return tuple(_num(c, f"{name}[{i}]") for i, c in enumerate(coords))


def _scale(coords, dims, clamp, to_normalized):
    out = []
    for value, dim in zip(coords, dims):
        if to_normalized:
            if clamp:
                value = min(max(value, 0.0), dim)
            elif not 0.0 <= value <= dim:
                raise ValueError(f"coordinate {value!r} outside [0, {dim!r}]")
            out.append(value / dim)
        else:
            if clamp:
                value = min(max(value, 0.0), 1.0)
            elif not 0.0 <= value <= 1.0:
                raise ValueError(f"normalized coordinate {value!r} outside [0, 1]")
            out.append(value * dim)
    return tuple(out)


def normalize_point(point, width, height, clamp=False):
    """Pixel point -> normalized ``(x/width, y/height)`` floats."""
    return _scale(_coords(point, 2, "point"),
                  (_dim(width, "width"), _dim(height, "height")),
                  clamp, True)


def denormalize_point(point, width, height, clamp=False):
    """Normalized point -> pixel floats (no rounding)."""
    return _scale(_coords(point, 2, "point"),
                  (_dim(width, "width"), _dim(height, "height")),
                  clamp, False)


def normalize_box(box, width, height, clamp=False):
    """Pixel box ``(x1, y1, x2, y2)`` -> normalized box."""
    coords = _coords(box, 4, "box")
    if coords[2] < coords[0] or coords[3] < coords[1]:
        raise ValueError(f"box must have x2 >= x1 and y2 >= y1, got {box!r}")
    return _scale(coords, (_dim(width, "width"), _dim(height, "height"),
                           _dim(width, "width"), _dim(height, "height")),
                  clamp, True)


def denormalize_box(box, width, height, clamp=False):
    """Normalized box -> pixel box floats (no rounding)."""
    coords = _coords(box, 4, "box")
    if coords[2] < coords[0] or coords[3] < coords[1]:
        raise ValueError(f"box must have x2 >= x1 and y2 >= y1, got {box!r}")
    return _scale(coords, (_dim(width, "width"), _dim(height, "height"),
                           _dim(width, "width"), _dim(height, "height")),
                  clamp, False)


def normalize_records(records, width, height, clamp=False):
    """Normalize dict records carrying ``point`` and/or ``box`` pixel data.

    Returns new dicts (inputs untouched) with normalized ``point`` /
    ``box`` values; other fields pass through unchanged.
    """
    out = []
    for rec in records:
        new = dict(rec)
        if "point" in new:
            new["point"] = normalize_point(new["point"], width, height, clamp=clamp)
        if "box" in new:
            new["box"] = normalize_box(new["box"], width, height, clamp=clamp)
        out.append(new)
    return out
