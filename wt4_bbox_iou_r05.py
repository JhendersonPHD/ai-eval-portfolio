"""BBox IoU grounder (pure stdlib).

UI grounding evaluation in normalized ``[0, 1]`` box space (as in
ScreenSpot-style datasets): boxes are ``(x1, y1, x2, y2)`` with
``0 <= x1 < x2 <= 1`` and ``0 <= y1 < y2 <= 1`` (dicts with
``x1``/``y1``/``x2``/``y2`` or ``x``/``y``/``width``/``height`` also
accepted). ``normalize_box`` converts pixel boxes to normalized
space given screen ``width``/``height``. Scoring reports IoU,
``center_hit`` (predicted box center inside the target box,
inclusive), and tolerance passes (``iou >= threshold``). No CLI.

Public API: ``normalize_box``, ``iou``, ``center_hit``, ``score_pair``,
``evaluate_pairs``.
Report schema ``l3-portfolio/wt4-bbox-iou-r05/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-bbox-iou-r05/v1"
DEFAULT_THRESHOLDS = (0.5,)


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _raw_box(box):
    if isinstance(box, dict):
        if {"x1", "y1", "x2", "y2"} <= box.keys():
            return (box["x1"], box["y1"], box["x2"], box["y2"])
        if {"x", "y"} <= box.keys() and (
                {"width", "height"} <= box.keys() or {"w", "h"} <= box.keys()):
            width, height = box.get("width", box.get("w")), box.get("height", box.get("h"))
            return (box["x"], box["y"], box["x"] + width, box["y"] + height)
        raise ValueError(f"box dict needs x1/y1/x2/y2 or x/y/width/height: {box!r}")
    try:
        coords = tuple(box)
    except TypeError:
        raise ValueError(f"box must be a sequence or dict, got {box!r}") from None
    if len(coords) != 4:
        raise ValueError(f"box sequence needs 4 coords, got {box!r}")
    return coords


def normalize_box(box, width=None, height=None):
    """Return a normalized ``(x1, y1, x2, y2)`` in ``[0, 1]``.

    With ``width``/``height`` the input is treated as pixels and
    divided by them; without, the input must already be normalized.
    """
    x1, y1, x2, y2 = (_num(c, n) for c, n in zip(_raw_box(box),
                                                 ("x1", "y1", "x2", "y2")))
    if (width is None) != (height is None):
        raise ValueError("width and height must be given together")
    if width is not None:
        if isinstance(width, bool) or not isinstance(width, int) or width <= 0 \
                or isinstance(height, bool) or not isinstance(height, int) or height <= 0:
            raise ValueError("width/height must be positive ints")
        x1, x2, y1, y2 = x1 / width, x2 / width, y1 / height, y2 / height
    if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
        raise ValueError(f"normalized box needs 0 <= x1 < x2 <= 1 and "
                         f"0 <= y1 < y2 <= 1, got {(x1, y1, x2, y2)}")
    return x1, y1, x2, y2


def iou(a, b):
    """Intersection-over-union of two normalized boxes."""
    ax1, ay1, ax2, ay2 = normalize_box(a)
    bx1, by1, bx2, by2 = normalize_box(b)
    inter = (max(0.0, min(ax2, bx2) - max(ax1, bx1))
             * max(0.0, min(ay2, by2) - max(ay1, by1)))
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter
    return inter / union if union > 0 else 0.0


def center_hit(pred, target):
    """True when the predicted box center lies inside the target box."""
    px1, py1, px2, py2 = normalize_box(pred)
    tx1, ty1, tx2, ty2 = normalize_box(target)
    cx, cy = (px1 + px2) / 2.0, (py1 + py2) / 2.0
    return tx1 <= cx <= tx2 and ty1 <= cy <= ty2


def _check_thresholds(thresholds):
    if not thresholds:
        raise ValueError("thresholds must be non-empty")
    checked = []
    for threshold in thresholds:
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) \
                or not 0 <= threshold <= 1:
            raise ValueError(f"threshold must be in [0, 1], got {threshold!r}")
        checked.append(float(threshold))
    return sorted(set(checked))


def score_pair(pred, target, thresholds=DEFAULT_THRESHOLDS):
    """Score one predicted box against its target box."""
    ladder = _check_thresholds(thresholds)
    value = iou(pred, target)
    return {"schema": SCHEMA, "iou": round(value, 6),
            "center_hit": center_hit(pred, target),
            "passes": {str(t): value >= t for t in ladder}}


def evaluate_pairs(pairs, thresholds=DEFAULT_THRESHOLDS):
    """Score ``(pred, target)`` pairs; return (entries, report)."""
    ladder = _check_thresholds(thresholds)
    entries = [score_pair(pred, target, ladder) for pred, target in pairs]
    n = len(entries)
    report = {"schema": SCHEMA, "checked": n,
              "mean_iou": round(sum(e["iou"] for e in entries) / n, 6) if n else 0.0,
              "center_hit_accuracy": round(
                  sum(e["center_hit"] for e in entries) / n, 4) if n else 0.0}
    for threshold in ladder:
        report[f"pass@{threshold}"] = sum(1 for e in entries if e["passes"][str(threshold)])
    report["entries"] = entries
    return entries, report
