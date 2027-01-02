"""Bounding-box aspect-ratio distortion metric (pure stdlib).

Measures how much a predicted grounding box distorts the target's
aspect ratio. Error is ``|log(pred_ar / target_ar)|``: symmetric
under width/height swap, 0 for a perfect match, scale-invariant.
No CLI.

Public API: ``aspect_ratio``, ``aspect_error``, ``evaluate_aspect_errors``.
Report schema ``l3-portfolio/wt4-bbox-aspect-err/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-bbox-aspect-err/v1"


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
    vals = []
    for name, value in (("x1", x1), ("y1", y1), ("x2", x2), ("y2", y2)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a real number")
        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite")
        vals.append(float(value))
    x1, y1, x2, y2 = vals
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


def aspect_error(pred, target):
    """Score one predicted box against its target box."""
    pred_ar, target_ar = aspect_ratio(pred), aspect_ratio(target)
    return {"schema": SCHEMA, "pred_aspect": round(pred_ar, 4),
            "target_aspect": round(target_ar, 4),
            "log_error": round(abs(math.log(pred_ar / target_ar)), 4),
            "relative_error": round(abs(pred_ar - target_ar) / target_ar, 4),
            "ratio": round(pred_ar / target_ar, 4)}


def evaluate_aspect_errors(pairs):
    """Score ``(pred, target)`` pairs; return (entries, aggregate report)."""
    entries = [aspect_error(p, t) for p, t in pairs]
    errors = sorted(e["log_error"] for e in entries)
    n = len(errors)
    median = (errors[n // 2] if n % 2 else
              (errors[n // 2 - 1] + errors[n // 2]) / 2) if n else 0.0
    return entries, {"schema": SCHEMA, "checked": n,
                     "mean_log_error": round(sum(errors) / n, 4) if n else 0.0,
                     "median_log_error": round(median, 4),
                     "max_log_error": errors[-1] if n else 0.0,
                     "entries": entries}
