"""Non-maximum suppression for candidate GUI boxes (pure stdlib).

Greedy deduplication: sort candidates by score descending (stable for
ties), keep the top box, then drop every remaining box whose IoU with
a kept box is strictly greater than ``iou_threshold`` (IoU equal to the
threshold is kept). Boxes may be ``(x1, y1, x2, y2)`` sequences or
dicts with ``x1``/``y1``/``x2``/``y2`` or ``x``/``y``/``width``/``height``
(or ``w``/``h``). Scores come from a parallel ``scores`` iterable, or
from a dict box's ``score``/``confidence`` key, defaulting to 1.0.
Kept boxes are returned as the original objects, in score order.
No CLI.

Public API: ``normalize_box``, ``iou``, ``nms``, ``nms_report``.
Report schema ``l3-portfolio/wt4-box-nms-prune/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-box-nms-prune/v1"
DEFAULT_IOU_THRESHOLD = 0.5


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"box {name} must be a number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"box {name} must be finite, got {value!r}")
    return float(value)


def normalize_box(box):
    """Return ``(x1, y1, x2, y2)`` floats for a sequence or dict box."""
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


def _resolve_scores(boxes, scores):
    if scores is not None:
        scores = list(scores)
        if len(scores) != len(boxes):
            raise ValueError("scores length must match boxes length")
        return [_num(s, "score") for s in scores]
    resolved = []
    for box in boxes:
        if isinstance(box, dict) and ("score" in box or "confidence" in box):
            resolved.append(_num(box.get("score", box.get("confidence")), "score"))
        else:
            resolved.append(1.0)
    return resolved


def _run(boxes, scores, iou_threshold):
    if not 0 <= iou_threshold <= 1:
        raise ValueError("iou_threshold must be in [0, 1]")
    boxes = list(boxes)
    resolved = _resolve_scores(boxes, scores)
    order = sorted(range(len(boxes)), key=lambda i: -resolved[i])  # stable
    kept, suppressed = [], []
    for idx in order:
        if any(iou(boxes[idx], boxes[k]) > iou_threshold for k in kept):
            suppressed.append(idx)
        else:
            kept.append(idx)
    return kept, suppressed


def nms(boxes, scores=None, iou_threshold=DEFAULT_IOU_THRESHOLD):
    """Return kept boxes (original objects) in descending score order."""
    boxes = list(boxes)
    kept, _ = _run(boxes, scores, iou_threshold)
    return [boxes[i] for i in kept]


def nms_report(boxes, scores=None, iou_threshold=DEFAULT_IOU_THRESHOLD):
    """Kept/suppressed boxes plus counts for one NMS pass."""
    boxes = list(boxes)
    kept, suppressed = _run(boxes, scores, iou_threshold)
    return {"schema": SCHEMA, "iou_threshold": iou_threshold,
            "kept": [boxes[i] for i in kept],
            "suppressed": [boxes[i] for i in suppressed],
            "kept_count": len(kept), "suppressed_count": len(suppressed),
            "checked": len(boxes)}
