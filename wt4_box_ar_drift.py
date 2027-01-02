"""Signed aspect-ratio drift between predicted and target boxes.

Complements ``wt4_bbox_aspect_err`` (unsigned log / relative error) with
direction: ``signed_drift = log(pred_ar / target_ar)`` is positive when
the prediction is too wide, negative when too tall, 0 for a match.
Scale-invariant and symmetric under swapping pred/target (sign flips).
Degenerate (zero width or height) boxes raise ``ValueError``.

Public API: ``aspect_ratio``, ``signed_drift``, ``drift_class``,
``check_ar_drift``, ``check_ar_drifts``.
Report schema ``l3-portfolio/wt4-box-ar-drift/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-box-ar-drift/v1"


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


def aspect_ratio(box):
    """Width / height of a box; raises on degenerate (zero-area) boxes."""
    x1, y1, x2, y2 = _parse_box(box)
    if x2 == x1 or y2 == y1:
        raise ValueError("box must have non-zero width and height")
    return (x2 - x1) / (y2 - y1)


def signed_drift(pred, target):
    """``log(pred_ar / target_ar)``: >0 too wide, <0 too tall, 0 match."""
    return math.log(aspect_ratio(pred) / aspect_ratio(target))


def drift_class(drift, tolerance=0.1):
    """``stretched_wide`` / ``stretched_tall`` / ``ok`` vs ``tolerance``."""
    drift = _num(drift, "drift")
    tolerance = _num(tolerance, "tolerance")
    if drift > tolerance:
        return "stretched_wide"
    if drift < -tolerance:
        return "stretched_tall"
    return "ok"


def check_ar_drift(pred, target, max_abs_drift=0.1):
    """Score one predicted box against one ground-truth box."""
    drift = signed_drift(pred, target)
    return {"schema": SCHEMA, "pred_aspect": round(aspect_ratio(pred), 4),
            "target_aspect": round(aspect_ratio(target), 4),
            "drift": round(drift, 4), "abs_drift": round(abs(drift), 4),
            "classification": drift_class(drift, tolerance=max_abs_drift),
            "passes": abs(drift) <= _num(max_abs_drift, "max_abs_drift"),
            "max_abs_drift": _num(max_abs_drift, "max_abs_drift")}


def check_ar_drifts(pairs, max_abs_drift=0.1):
    """Score ``(pred, target)`` pairs; return (entries, report)."""
    entries = [check_ar_drift(p, t, max_abs_drift=max_abs_drift) for p, t in pairs]
    n = len(entries)
    return entries, {"schema": SCHEMA, "checked": n,
                     "passed": sum(1 for e in entries if e["passes"]),
                     "pass_rate": round(sum(1 for e in entries if e["passes"]) / n, 4) if n else 0.0,
                     "mean_drift": round(sum(e["drift"] for e in entries) / n, 4) if n else 0.0,
                     "mean_abs_drift": round(sum(e["abs_drift"] for e in entries) / n, 4) if n else 0.0,
                     "max_abs_drift_observed": max((e["abs_drift"] for e in entries), default=0.0),
                     "stretched_wide": sum(1 for e in entries if e["classification"] == "stretched_wide"),
                     "stretched_tall": sum(1 for e in entries if e["classification"] == "stretched_tall"),
                     "ok": sum(1 for e in entries if e["classification"] == "ok"),
                     "max_abs_drift": _num(max_abs_drift, "max_abs_drift"),
                     "entries": entries}
