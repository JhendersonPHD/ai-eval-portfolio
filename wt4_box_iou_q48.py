"""Click target IoU scorer (pure stdlib).

Computes intersection-over-union between predicted and target boxes
and hit@threshold (default hit@0.5: IoU >= threshold). Boxes may be
``(x1, y1, x2, y2)`` sequences or dicts with ``x1``/``y1``/``x2``/``y2``
or ``x``/``y``/``width``/``height`` (or ``w``/``h``). No CLI.

Public API: ``normalize_box``, ``iou``, ``score_pair``, ``score_pairs``,
``best_match``.
Report schema ``l3-portfolio/wt4-box-iou-q48/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-box-iou-q48/v1"
DEFAULT_THRESHOLD = 0.5


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"box {name} must be a number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"box {name} must be finite, got {value!r}")
    return float(value)


def normalize_box(box):
    """Return ``(x1, y1, x2, y2)`` floats; requires x2 >= x1, y2 >= y1."""
    if isinstance(box, dict):
        if {"x1", "y1", "x2", "y2"} <= box.keys():
            coords = (box["x1"], box["y1"], box["x2"], box["y2"])
        elif {"x", "y"} <= box.keys() and (
                {"width", "height"} <= box.keys() or {"w", "h"} <= box.keys()):
            width = box.get("width", box.get("w"))
            height = box.get("height", box.get("h"))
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
    if x2 < x1 or y2 < y1:
        raise ValueError(f"box corners out of order: {box!r}")
    return x1, y1, x2, y2


def iou(a, b):
    """Intersection over union of two boxes; 0.0 when disjoint/degenerate."""
    ax1, ay1, ax2, ay2 = normalize_box(a)
    bx1, by1, bx2, by2 = normalize_box(b)
    inter = (max(0.0, min(ax2, bx2) - max(ax1, bx1))
             * max(0.0, min(ay2, by2) - max(ay1, by1)))
    union = ((ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter)
    return inter / union if union > 0 else 0.0


def _check_threshold(threshold):
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must be in [0, 1]")
    return threshold


def score_pair(pred, target, threshold=DEFAULT_THRESHOLD):
    """Score one predicted box against its target box."""
    _check_threshold(threshold)
    value = iou(pred, target)
    return {"schema": SCHEMA, "pred": normalize_box(pred),
            "target": normalize_box(target), "iou": round(value, 4),
            "threshold": threshold, "hit": value >= threshold}


def score_pairs(pairs, thresholds=(DEFAULT_THRESHOLD,)):
    """Score ``(pred, target)`` pairs; return (results, report)."""
    thresholds = tuple(_check_threshold(t) for t in thresholds)
    results = [score_pair(p, t, threshold=thresholds[0])
               if len(thresholds) == 1 else
               {"schema": SCHEMA, "pred": normalize_box(p),
                "target": normalize_box(t), "iou": round(iou(p, t), 4)}
               for p, t in pairs]
    report = {"schema": SCHEMA, "checked": len(results),
              "mean_iou": round(sum(r["iou"] for r in results) / len(results), 4)
              if results else 0.0,
              "entries": results}
    for t in thresholds:
        report[f"hit@{t:g}"] = sum(1 for r in results if r["iou"] >= t)
    return results, report


def best_match(pred, targets, threshold=DEFAULT_THRESHOLD):
    """Highest-IoU target for one prediction (ties: first), or None if empty."""
    _check_threshold(threshold)
    if not targets:
        return None
    scored = [(iou(pred, t), i, normalize_box(t)) for i, t in enumerate(targets)]
    value, index, target = max(scored, key=lambda s: s[0])
    return {"schema": SCHEMA, "pred": normalize_box(pred), "index": index,
            "target": target, "iou": round(value, 4),
            "threshold": threshold, "hit": value >= threshold}
