"""Pairwise BBox IoU + center-hit evaluator (pure stdlib).

Scores each predicted box against *every* golden box (pairwise matrix),
then reduces per prediction to its best match: highest IoU and whether
its center lands inside any golden box. Zero-area boxes are safe:
IoU is 1.0 for identical zero-area boxes, 0.0 for distinct ones, and
never divides by zero. Boxes are ``(x1, y1, x2, y2)`` sequences or
dicts with ``x1``/``y1``/``x2``/``y2`` or ``x``/``y``/``width``/``height``.

Public API: ``normalize_box``, ``iou``, ``center``, ``center_hit``,
``pairwise_iou_matrix``, ``evaluate_pairwise``.
Report schema ``l3-portfolio/wt4-r0905-bbox-iou/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-r0905-bbox-iou/v1"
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
    """Intersection-over-union; 0.0 when disjoint or zero-area distinct."""
    px1, py1, px2, py2 = normalize_box(pred)
    gx1, gy1, gx2, gy2 = normalize_box(gold)
    inter = (max(0.0, min(px2, gx2) - max(px1, gx1))
             * max(0.0, min(py2, gy2) - max(py1, gy1)))
    union = (px2 - px1) * (py2 - py1) + (gx2 - gx1) * (gy2 - gy1) - inter
    if union <= 0.0:
        return 1.0 if (px1, py1, px2, py2) == (gx1, gy1, gx2, gy2) else 0.0
    return inter / union


def center(box):
    """Center point ``(cx, cy)`` of a box (the point itself if zero-area)."""
    x1, y1, x2, y2 = normalize_box(box)
    return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)


def center_hit(pred, gold):
    """True when pred's center lies inside gold (edges inclusive)."""
    cx, cy = center(pred)
    gx1, gy1, gx2, gy2 = normalize_box(gold)
    return gx1 <= cx <= gx2 and gy1 <= cy <= gy2


def pairwise_iou_matrix(preds, golds):
    """Matrix of IoUs: ``matrix[i][j]`` = IoU(preds[i], golds[j])."""
    return [[iou(p, g) for g in golds] for p in preds]


def evaluate_pairwise(preds, golds, thresholds=DEFAULT_THRESHOLDS):
    """Per-prediction best-match report; return (entries, aggregate).

    Each entry has best_iou, best_gold_index (first max on ties),
    center_hit_any, and pass flags at the given thresholds. Empty golds
    yield best_iou 0.0 / best_gold_index None for every prediction.
    """
    preds, golds = list(preds), list(golds)
    matrix = pairwise_iou_matrix(preds, golds)
    entries = []
    for i, pred in enumerate(preds):
        row = matrix[i]
        if row:
            best_index = max(range(len(row)), key=lambda j: row[j])
            best_iou = row[best_index]
        else:
            best_index, best_iou = None, 0.0
        entries.append({
            "best_iou": best_iou,
            "best_gold_index": best_index,
            "center_hit_any": any(center_hit(pred, g) for g in golds),
            "passes": {str(t): best_iou >= t for t in thresholds},
        })
    n = len(entries)
    report = {
        "schema": SCHEMA,
        "predictions": n,
        "gold_boxes": len(golds),
        "mean_best_iou": sum(e["best_iou"] for e in entries) / n if n else 0.0,
        "center_hit_rate": sum(e["center_hit_any"] for e in entries) / n if n else 0.0,
    }
    for t in thresholds:
        report[f"accuracy@{t}"] = (
            sum(e["passes"][str(t)] for e in entries) / n if n else 0.0)
    return entries, report
