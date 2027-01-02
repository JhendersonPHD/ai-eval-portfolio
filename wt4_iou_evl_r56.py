"""BBox IoU + center-point hit evaluator for GUI grounding (pure stdlib).

Scores predicted boxes against golden boxes in any shared coordinate
space. Boxes may be ``(x1, y1, x2, y2)`` sequences, or dicts with
``x1``/``y1``/``x2``/``y2`` or ``x``/``y``/``width``/``height``.
Degenerate (zero-area) boxes are allowed: IoU is 0.0 unless both boxes
are identical points, in which case it is 1.0. Center-point hit means
the predicted box's center lies inside the golden box (edges inclusive).

Public API: ``normalize_box``, ``iou``, ``center``, ``center_hit``,
``score_pair``, ``evaluate_pairs``.
Report schema ``l3-portfolio/wt4-iou-evl-r56/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-iou-evl-r56/v1"
DEFAULT_THRESHOLDS = (0.5, 0.75)


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def normalize_box(box):
    """Return ``(x1, y1, x2, y2)`` floats; require x2 >= x1, y2 >= y1."""
    if isinstance(box, dict):
        if {"x1", "y1", "x2", "y2"} <= box.keys():
            coords = (box["x1"], box["y1"], box["x2"], box["y2"])
        elif {"x", "y"} <= box.keys() and {"width", "height"} <= box.keys():
            coords = (box["x"], box["y"],
                      box["x"] + box["width"], box["y"] + box["height"])
        else:
            raise ValueError(f"box dict needs x1/y1/x2/y2 or x/y/width/height: {box!r}")
    else:
        try:
            coords = tuple(box)
        except TypeError:
            raise ValueError(f"box must be a sequence or dict, got {box!r}") from None
    if len(coords) != 4:
        raise ValueError(f"box must have 4 coordinates, got {box!r}")
    x1, y1, x2, y2 = (_num(c, "coordinate") for c in coords)
    if x2 < x1 or y2 < y1:
        raise ValueError(f"box must have x2 >= x1 and y2 >= y1, got {box!r}")
    return x1, y1, x2, y2


def iou(pred, gold):
    """Intersection-over-union of two boxes; 0.0 when disjoint."""
    px1, py1, px2, py2 = normalize_box(pred)
    gx1, gy1, gx2, gy2 = normalize_box(gold)
    inter_w = max(0.0, min(px2, gx2) - max(px1, gx1))
    inter_h = max(0.0, min(py2, gy2) - max(py1, gy1))
    inter = inter_w * inter_h
    union = (px2 - px1) * (py2 - py1) + (gx2 - gx1) * (gy2 - gy1) - inter
    if union <= 0.0:
        return 1.0 if (px1, py1, px2, py2) == (gx1, gy1, gx2, gy2) else 0.0
    return inter / union


def center(box):
    """Center point ``(cx, cy)`` of a box."""
    x1, y1, x2, y2 = normalize_box(box)
    return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)


def center_hit(pred, gold):
    """True when pred's center lies inside gold (edges inclusive)."""
    cx, cy = center(pred)
    gx1, gy1, gx2, gy2 = normalize_box(gold)
    return gx1 <= cx <= gx2 and gy1 <= cy <= gy2


def score_pair(pred, gold, thresholds=DEFAULT_THRESHOLDS):
    """Score one predicted box against its golden box."""
    value = iou(pred, gold)
    return {
        "iou": value,
        "center_hit": center_hit(pred, gold),
        "passes": {str(t): value >= t for t in thresholds},
    }


def evaluate_pairs(pairs, thresholds=DEFAULT_THRESHOLDS):
    """Score (pred, gold) pairs; return (entries, aggregate report)."""
    entries = [score_pair(p, g, thresholds) for p, g in pairs]
    n = len(entries)
    report = {
        "schema": SCHEMA,
        "checked": n,
        "mean_iou": sum(e["iou"] for e in entries) / n if n else 0.0,
        "center_hit_rate": sum(e["center_hit"] for e in entries) / n if n else 0.0,
    }
    for t in thresholds:
        report[f"accuracy@{t}"] = (
            sum(e["passes"][str(t)] for e in entries) / n if n else 0.0)
    return entries, report
