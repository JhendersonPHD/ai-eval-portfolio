"""Overlapping box merger (pure stdlib).

Non-maximum suppression (NMS) across duplicate GUI detector boxes:
detections are sorted by descending score and kept greedily, each
suppressing later boxes with IoU >= threshold (same class only when
``class_aware`` and a class/label is present). Detections are dicts
with ``box`` (``(x1, y1, x2, y2)`` or ``x``/``y``/``width``/``height``)
and ``score``, or ``(box, score)`` pairs. No CLI.

Public API: ``parse_detection``, ``iou``, ``non_maximum_suppression``,
``merge_boxes``.
Report schema ``l3-portfolio/wt4-box-mrg-r54/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-box-mrg-r54/v1"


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


def _box(box):
    x1, y1, x2, y2 = (_num(c, n) for c, n in zip(_raw_box(box),
                                                 ("x1", "y1", "x2", "y2")))
    if not x1 < x2 or not y1 < y2:
        raise ValueError(f"box needs x1 < x2 and y1 < y2, got {(x1, y1, x2, y2)}")
    return x1, y1, x2, y2


def parse_detection(detection):
    """Return ``{"box": (x1, y1, x2, y2), "score": float, "class": ...}``."""
    if isinstance(detection, dict):
        if "box" not in detection or "score" not in detection:
            raise ValueError(f"detection dict needs box and score: {detection!r}")
        box, score = detection["box"], detection["score"]
        cls = detection.get("class", detection.get("label"))
    else:
        try:
            box, score = detection
        except (TypeError, ValueError):
            raise ValueError(f"detection must be dict or (box, score), got {detection!r}") from None
        cls = None
    score = _num(score, "score")
    if not 0.0 <= score <= 1.0:
        raise ValueError(f"score must be in [0, 1], got {score!r}")
    return {"box": _box(box), "score": score, "class": cls}


def iou(a, b):
    """Intersection-over-union of two boxes in any shared coordinate space."""
    ax1, ay1, ax2, ay2 = _box(a)
    bx1, by1, bx2, by2 = _box(b)
    inter = (max(0.0, min(ax2, bx2) - max(ax1, bx1))
             * max(0.0, min(ay2, by2) - max(ay1, by1)))
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter
    return inter / union if union > 0 else 0.0


def non_maximum_suppression(detections, iou_threshold=0.5, class_aware=True):
    """Greedily keep highest-score boxes, suppressing IoU >= threshold."""
    if isinstance(iou_threshold, bool) or not isinstance(iou_threshold, (int, float)) \
            or not 0.0 <= iou_threshold <= 1.0:
        raise ValueError(f"iou_threshold must be in [0, 1], got {iou_threshold!r}")
    parsed = [parse_detection(d) for d in detections]
    ordered = sorted(enumerate(parsed), key=lambda item: -item[1]["score"])  # stable
    kept = []
    for _, detection in ordered:
        suppressed = any(
            iou(detection["box"], other["box"]) >= iou_threshold
            and (not class_aware or detection["class"] == other["class"])
            for other in kept)
        if not suppressed:
            kept.append(detection)
    return kept


def merge_boxes(detections, iou_threshold=0.5, class_aware=True):
    """Alias for ``non_maximum_suppression`` (kept boxes only)."""
    return non_maximum_suppression(detections, iou_threshold, class_aware)
