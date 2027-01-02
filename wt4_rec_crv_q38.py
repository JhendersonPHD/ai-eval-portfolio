"""Grounding recall curve (pure stdlib).

Computes hit-rate curves across radial pixel tolerances for click
evaluation: for each tolerance ``t`` in a ladder, the recall is the
fraction of predicted clicks whose Euclidean pixel distance to the
ground-truth point is ``<= t``. Distances are computed once, so the
curve is a monotone step function over the ladder. Pairs are
``(pred, target)`` points (sequences or ``{x, y}`` dicts, as in
``wt4_pt_dist_q13``). No CLI.

Public API: ``recall_curve``, ``recall_at``, ``tolerance_for_recall``.
Report schema ``l3-portfolio/wt4-rec-crv-q38/v1``.
"""
import math

from wt4_pt_dist_q13 import pixel_distance

SCHEMA = "l3-portfolio/wt4-rec-crv-q38/v1"
DEFAULT_TOLERANCES = (0, 5, 10, 20, 30, 50, 100)


def _check_tolerances(tolerances):
    if not tolerances:
        raise ValueError("tolerances must be non-empty")
    checked = []
    for tolerance in tolerances:
        if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) \
                or not math.isfinite(tolerance) or tolerance < 0:
            raise ValueError(f"tolerance must be a finite number >= 0, got {tolerance!r}")
        checked.append(float(tolerance))
    return sorted(set(checked))


def _distances(pairs):
    return [pixel_distance(pred, target) for pred, target in pairs]


def recall_curve(pairs, tolerances=DEFAULT_TOLERANCES):
    """Hit-rate curve over pixel tolerances; return (curve, report)."""
    ladder = _check_tolerances(tolerances)
    distances = _distances(pairs)
    n = len(distances)
    curve = []
    for tolerance in ladder:
        hits = sum(1 for d in distances if d <= tolerance)
        curve.append({"tolerance_px": tolerance, "hits": hits,
                      "checked": n,
                      "hit_rate": round(hits / n, 4) if n else 0.0})
    report = {"schema": SCHEMA, "checked": n,
              "mean_pixel_distance": round(sum(distances) / n, 4) if n else 0.0,
              "max_pixel_distance": round(max(distances), 4) if n else 0.0,
              "curve": curve}
    return curve, report


def recall_at(pairs, tolerance):
    """Hit rate at a single pixel tolerance."""
    ladder = _check_tolerances((tolerance,))
    distances = _distances(pairs)
    hits = sum(1 for d in distances if d <= ladder[0])
    return round(hits / len(distances), 4) if distances else 0.0


def tolerance_for_recall(pairs, target_recall, tolerances=DEFAULT_TOLERANCES):
    """Smallest ladder tolerance reaching ``target_recall``, or None."""
    if isinstance(target_recall, bool) or not isinstance(target_recall, (int, float)) \
            or not 0 <= target_recall <= 1:
        raise ValueError(f"target_recall must be in [0, 1], got {target_recall!r}")
    curve, _ = recall_curve(pairs, tolerances)
    for point in curve:
        if point["hit_rate"] >= target_recall:
            return point["tolerance_px"]
    return None
