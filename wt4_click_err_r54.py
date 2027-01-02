"""Click distance metrics (pure stdlib).

Normalized L2 pointer error for GUI grounding evals: predicted and
golden points are normalized to ``[0, 1]`` (pixel inputs divided by
``viewport=(width, height)`` when given), then the Euclidean distance
is reported. ``hit_at`` / ``hit_curve`` give the fraction of points
within each threshold (``distance <= threshold``). No CLI.

Public API: ``normalize_point``, ``l2_error``, ``hit_at``,
``hit_curve``, ``evaluate_pairs``.
Report schema ``l3-portfolio/wt4-click-err-r54/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-click-err-r54/v1"
DEFAULT_THRESHOLDS = (0.01, 0.02, 0.05, 0.1)


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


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


def normalize_point(point, viewport=None):
    """Return a normalized ``(x, y)`` in ``[0, 1]``.

    With ``viewport`` the input is pixels and divided by width/height;
    without, the input must already be normalized. Dicts with
    ``x``/``y`` are accepted.
    """
    if isinstance(point, dict):
        if "x" not in point or "y" not in point:
            raise ValueError(f"point dict needs x and y: {point!r}")
        point = (point["x"], point["y"])
    try:
        x, y = point
    except (TypeError, ValueError):
        raise ValueError(f"point must be an (x, y) pair, got {point!r}") from None
    x, y = _num(x, "x"), _num(y, "y")
    viewport = _viewport(viewport)
    if viewport is not None:
        x, y = x / viewport[0], y / viewport[1]
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        raise ValueError(f"normalized point needs 0 <= x, y <= 1, got {(x, y)}")
    return x, y


def l2_error(pred, gold, viewport=None):
    """Normalized Euclidean distance between predicted and golden points."""
    px, py = normalize_point(pred, viewport)
    gx, gy = normalize_point(gold, viewport)
    return math.hypot(px - gx, py - gy)


def _check_thresholds(thresholds):
    checked = []
    for t in thresholds:
        t = _num(t, "threshold")
        if t < 0:
            raise ValueError(f"threshold must be >= 0, got {t!r}")
        checked.append(t)
    return checked


def hit_at(errors, threshold):
    """Fraction of ``errors`` with ``error <= threshold`` (0.0 if empty)."""
    threshold = _num(threshold, "threshold")
    if threshold < 0:
        raise ValueError(f"threshold must be >= 0, got {threshold!r}")
    errors = list(errors)
    if not errors:
        return 0.0
    return sum(1 for e in errors if e <= threshold) / len(errors)


def hit_curve(errors, thresholds=DEFAULT_THRESHOLDS):
    """``{str(threshold): hit rate}`` for each threshold."""
    return {str(t): hit_at(errors, t) for t in _check_thresholds(thresholds)}


def _median(values):
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return 0.0
    mid = n // 2
    return ordered[mid] if n % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def evaluate_pairs(pairs, thresholds=DEFAULT_THRESHOLDS, viewport=None):
    """Score (pred, gold) pairs; return (entries, aggregate report)."""
    thresholds = _check_thresholds(thresholds)
    entries = [{"error": l2_error(p, g, viewport=viewport)} for p, g in pairs]
    errors = [e["error"] for e in entries]
    report = {
        "schema": SCHEMA,
        "checked": len(entries),
        "mean_error": sum(errors) / len(errors) if errors else 0.0,
        "median_error": _median(errors),
        "max_error": max(errors) if errors else 0.0,
        "hit_curve": hit_curve(errors, thresholds),
    }
    return entries, report
