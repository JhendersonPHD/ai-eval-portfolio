"""IoU threshold curve (pure stdlib).

Accuracy across IoU thresholds 0.3..0.9 (step 0.1) for GUI element
grounding suites: a pair counts at threshold ``t`` when
``iou(pred, gold) >= t``. Boxes are ``(x1, y1, x2, y2)`` (dicts with
``x1``/``y1``/``x2``/``y2`` or ``x``/``y``/``width``/``height`` also
accepted) in any shared coordinate space. No CLI.

Public API: ``iou``, ``accuracy_at``, ``threshold_curve``,
``evaluate_pairs``.
Report schema ``l3-portfolio/wt4-iou-hist-r19/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-iou-hist-r19/v1"
DEFAULT_THRESHOLDS = tuple(round(0.3 + 0.1 * i, 1) for i in range(7))  # 0.3..0.9


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _box(box):
    if isinstance(box, dict):
        if {"x1", "y1", "x2", "y2"} <= box.keys():
            coords = (box["x1"], box["y1"], box["x2"], box["y2"])
        elif {"x", "y"} <= box.keys() and (
                {"width", "height"} <= box.keys() or {"w", "h"} <= box.keys()):
            width, height = box.get("width", box.get("w")), box.get("height", box.get("h"))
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
    if not x1 < x2 or not y1 < y2:
        raise ValueError(f"box needs x1 < x2 and y1 < y2, got {(x1, y1, x2, y2)}")
    return x1, y1, x2, y2


def iou(a, b):
    """Intersection-over-union of two boxes."""
    ax1, ay1, ax2, ay2 = _box(a)
    bx1, by1, bx2, by2 = _box(b)
    inter = (max(0.0, min(ax2, bx2) - max(ax1, bx1))
             * max(0.0, min(ay2, by2) - max(ay1, by1)))
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter
    return inter / union if union > 0 else 0.0


def _check_thresholds(thresholds):
    checked = []
    for t in thresholds:
        t = _num(t, "threshold")
        if not 0.0 <= t <= 1.0:
            raise ValueError(f"threshold must be in [0, 1], got {t!r}")
        checked.append(t)
    if not checked:
        raise ValueError("thresholds must be non-empty")
    return checked


def accuracy_at(ious, threshold):
    """Fraction of IoU values >= threshold (0.0 when empty)."""
    threshold = _num(threshold, "threshold")
    if not 0.0 <= threshold <= 1.0:
        raise ValueError(f"threshold must be in [0, 1], got {threshold!r}")
    values = [_num(v, "iou") for v in ious]
    if not values:
        return 0.0
    return sum(1 for v in values if v >= threshold) / len(values)


def threshold_curve(ious, thresholds=DEFAULT_THRESHOLDS):
    """``{str(threshold): accuracy}`` for each threshold."""
    values = [_num(v, "iou") for v in ious]
    return {str(t): (sum(1 for v in values if v >= t) / len(values)
                     if values else 0.0)
            for t in _check_thresholds(thresholds)}


def evaluate_pairs(pairs, thresholds=DEFAULT_THRESHOLDS):
    """Score (pred, gold) pairs; return (entries, aggregate report)."""
    thresholds = _check_thresholds(thresholds)
    entries = [{"iou": iou(pred, gold)} for pred, gold in pairs]
    values = [e["iou"] for e in entries]
    curve = threshold_curve(values, thresholds)
    report = {
        "schema": SCHEMA,
        "checked": len(entries),
        "mean_iou": sum(values) / len(values) if values else 0.0,
        "curve": curve,
        "auc": sum(curve.values()) / len(curve),
    }
    return entries, report
