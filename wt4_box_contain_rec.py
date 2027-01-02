"""Box containment recall: fraction of target area enclosed by prediction.

``containment_recall(pred, target) = area(pred ∩ target) / area(target)``.
Unlike IoU (intersection / union) it ignores how much extra area the
prediction adds, and unlike precision (intersection / pred area) it is
anchored on the ground truth: 1.0 means the prediction fully encloses the
target element, 0.0 means no overlap. Oversized predictions score high
here, so pair with IoU / precision for a full picture.

Degenerate zero-area targets (point / line): 1.0 iff the target lies
inside the prediction (edges inclusive), else 0.0. Inverted boxes are
normalised; dict boxes ``{x1, y1, x2, y2}`` accepted.

Public API: ``box_area``, ``intersection_area``, ``containment_recall``,
``is_full_containment``, ``check_containment``, ``check_containments``.
Report schema ``l3-portfolio/wt4-box-contain-rec/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-box-contain-rec/v1"


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def _parse_box(box):
    if isinstance(box, dict):
        try:
            x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]
        except KeyError as exc:
            raise ValueError("box dict needs x1, y1, x2, y2") from exc
    else:
        try:
            x1, y1, x2, y2 = box
        except (TypeError, ValueError) as exc:
            raise ValueError("box must be dict or (x1, y1, x2, y2)") from exc
    x1, y1, x2, y2 = (_num(v, n) for v, n in
                      ((x1, "x1"), (y1, "y1"), (x2, "x2"), (y2, "y2")))
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    return x1, y1, x2, y2


def box_area(box):
    """Area of a box; 0.0 for degenerate (point / line) boxes."""
    x1, y1, x2, y2 = _parse_box(box)
    return max(0.0, x2 - x1) * max(0.0, y2 - y1)


def intersection_area(pred, target):
    """Overlap area of two boxes; 0.0 when disjoint or only touching."""
    px1, py1, px2, py2 = _parse_box(pred)
    tx1, ty1, tx2, ty2 = _parse_box(target)
    width = min(px2, tx2) - max(px1, tx1)
    height = min(py2, ty2) - max(py1, ty1)
    return max(0.0, width) * max(0.0, height)


def containment_recall(pred, target):
    """Fraction of ``target`` area enclosed by ``pred``; in [0.0, 1.0]."""
    px1, py1, px2, py2 = _parse_box(pred)
    tx1, ty1, tx2, ty2 = _parse_box(target)
    target_area = max(0.0, tx2 - tx1) * max(0.0, ty2 - ty1)
    if target_area == 0.0:
        inside = px1 <= tx1 <= px2 and py1 <= ty1 <= py2
        return 1.0 if inside else 0.0
    return intersection_area((px1, py1, px2, py2),
                             (tx1, ty1, tx2, ty2)) / target_area


def is_full_containment(pred, target):
    """True iff the prediction encloses the whole target (recall == 1.0)."""
    return containment_recall(pred, target) == 1.0


def check_containment(pred, target, threshold=1.0):
    """Score one predicted box against one ground-truth box."""
    recall = containment_recall(pred, target)
    return {"schema": SCHEMA, "pred": list(_parse_box(pred)),
            "target": list(_parse_box(target)),
            "recall": round(recall, 4),
            "full": recall == 1.0,
            "passes": recall >= _num(threshold, "threshold"),
            "threshold": _num(threshold, "threshold")}


def check_containments(pairs, threshold=1.0):
    """Score ``(pred, target)`` pairs; return (entries, report)."""
    entries = [check_containment(p, t, threshold=threshold) for p, t in pairs]
    n = len(entries)
    return entries, {"schema": SCHEMA, "checked": n,
                     "full": sum(1 for e in entries if e["full"]),
                     "passed": sum(1 for e in entries if e["passes"]),
                     "pass_rate": round(sum(1 for e in entries if e["passes"]) / n, 4) if n else 0.0,
                     "mean_recall": round(sum(e["recall"] for e in entries) / n, 4) if n else 0.0,
                     "min_recall": min((e["recall"] for e in entries), default=0.0),
                     "threshold": _num(threshold, "threshold"),
                     "entries": entries}
