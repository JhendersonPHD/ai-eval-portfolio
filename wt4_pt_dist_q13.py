"""Normalized point distance for click grounding (pure stdlib).

Computes the L2 distance between a predicted click point and a
ground-truth point, normalized per-axis by screen dimensions:
``hypot(dx / width, dy / height)``. Normalization makes the error
resolution-independent, so one radial ``tolerance`` (in normalized
units) applies on any screen size. Points are ``(x, y)`` sequences
or dicts with ``x``/``y``. No CLI.

Public API: ``normalize_point``, ``pixel_distance``,
``normalized_distance``, ``score_point``, ``score_points``.
Report schema ``l3-portfolio/wt4-pt-dist-q13/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-pt-dist-q13/v1"
DEFAULT_TOLERANCE = 0.05


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def normalize_point(point):
    """Return ``(x, y)`` floats from a sequence or ``{x, y}`` dict."""
    if isinstance(point, dict):
        if "x" not in point or "y" not in point:
            raise ValueError(f"point dict needs x and y: {point!r}")
        return _num(point["x"], "x"), _num(point["y"], "y")
    try:
        coords = tuple(point)
    except TypeError:
        raise ValueError(f"point must be a sequence or dict, got {point!r}") from None
    if len(coords) != 2:
        raise ValueError(f"point sequence needs 2 values, got {point!r}")
    return _num(coords[0], "x"), _num(coords[1], "y")


def _dim(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive int, got {value!r}")
    return value


def _check_tolerance(tolerance):
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) \
            or not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError(f"tolerance must be a finite number >= 0, got {tolerance!r}")
    return float(tolerance)


def pixel_distance(pred, target):
    """Euclidean distance in pixels between two points."""
    px, py = normalize_point(pred)
    tx, ty = normalize_point(target)
    return math.hypot(px - tx, py - ty)


def normalized_distance(pred, target, width, height):
    """Per-axis screen-normalized L2 distance (resolution-independent)."""
    _dim(width, "width")
    _dim(height, "height")
    px, py = normalize_point(pred)
    tx, ty = normalize_point(target)
    return math.hypot((px - tx) / width, (py - ty) / height)


def score_point(pred, target, width, height, tolerance=DEFAULT_TOLERANCE):
    """Score one predicted click against a ground-truth point."""
    _check_tolerance(tolerance)
    normalized = normalized_distance(pred, target, width, height)
    return {"schema": SCHEMA, "pixel_distance": round(pixel_distance(pred, target), 4),
            "normalized_distance": round(normalized, 6),
            "tolerance": tolerance, "pass": normalized <= tolerance}


def score_points(pairs, width, height, tolerances=(DEFAULT_TOLERANCE,)):
    """Score ``(pred, target)`` pairs; return (entries, report)."""
    if not tolerances:
        raise ValueError("tolerances must be non-empty")
    for tolerance in tolerances:
        _check_tolerance(tolerance)
    entries = []
    for pred, target in pairs:
        entry = score_point(pred, target, width, height, tolerances[0])
        entry["passes"] = {str(t): normalized_distance(pred, target, width, height) <= t
                           for t in tolerances}
        entries.append(entry)
    n = len(entries)
    report = {"schema": SCHEMA, "checked": n,
              "mean_normalized_distance": round(
                  sum(e["normalized_distance"] for e in entries) / n, 6) if n else 0.0,
              "mean_pixel_distance": round(
                  sum(e["pixel_distance"] for e in entries) / n, 4) if n else 0.0}
    for tolerance in tolerances:
        report[f"pass@{tolerance}"] = sum(1 for e in entries if e["passes"][str(tolerance)])
    report["entries"] = entries
    return entries, report
