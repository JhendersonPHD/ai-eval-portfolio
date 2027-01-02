"""Click error distance percentiles for GUI grounding evals (pure stdlib).

Measures Euclidean distance between a predicted click point and the
golden target (a point, or the center of a golden box), then reports
p50/p90/p99 using linear interpolation (the numpy default). Distances
are also normalized by the viewport diagonal (``sqrt(w^2 + h^2)``) so
runs on different screen sizes are comparable; records without a
viewport contribute only to the raw-pixel percentiles.

Public API: ``percentile``, ``click_error``, ``evaluate_runs``.
Report schema ``l3-portfolio/wt4-clk-pct-r57/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-clk-pct-r57/v1"
DEFAULT_PERCENTILES = (50, 90, 99)


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _point(point, name="point"):
    try:
        x, y = point
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be (x, y), got {point!r}") from None
    return _num(x, f"{name}.x"), _num(y, f"{name}.y")


def percentile(values, p):
    """Linear-interpolation percentile for ``p`` in [0, 100]."""
    if not 0 <= p <= 100:
        raise ValueError(f"p must be in [0, 100], got {p!r}")
    vals = sorted(_num(v, "value") for v in values)
    if not vals:
        raise ValueError("percentile of empty values")
    if len(vals) == 1:
        return vals[0]
    rank = p / 100 * (len(vals) - 1)
    lo, hi = math.floor(rank), math.ceil(rank)
    if lo == hi:
        return vals[lo]
    return vals[lo] + (vals[hi] - vals[lo]) * (rank - lo)


def _gold_point(gold):
    """Golden point from a 2-tuple point or a 4-coordinate box (center)."""
    try:
        coords = tuple(gold)
    except TypeError:
        raise ValueError(f"gold must be a point or box, got {gold!r}") from None
    if len(coords) == 2:
        return _point(coords, "gold")
    if len(coords) == 4:
        x1, y1, x2, y2 = (_num(c, "gold coordinate") for c in coords)
        if x2 < x1 or y2 < y1:
            raise ValueError(f"gold box must have x2 >= x1 and y2 >= y1, got {gold!r}")
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
    raise ValueError(f"gold must be a point (2 coords) or box (4 coords), got {gold!r}")


def click_error(pred, gold, viewport=None):
    """Return (error_px, error_norm) for one click; norm is None w/o viewport."""
    px, py = _point(pred, "pred")
    gx, gy = _gold_point(gold)
    error_px = math.hypot(px - gx, py - gy)
    if viewport is None:
        return error_px, None
    try:
        vw, vh = viewport
    except (TypeError, ValueError):
        raise ValueError(f"viewport must be (width, height), got {viewport!r}") from None
    vw, vh = _num(vw, "viewport width"), _num(vh, "viewport height")
    if vw <= 0 or vh <= 0:
        raise ValueError(f"viewport dimensions must be > 0, got {viewport!r}")
    return error_px, error_px / math.hypot(vw, vh)


def _percentile_block(values, percentiles):
    if not values:
        return {f"p{p}": None for p in percentiles}
    return {f"p{p}": percentile(values, p) for p in percentiles}


def evaluate_runs(records, percentiles=DEFAULT_PERCENTILES):
    """Score records of dicts with pred/gold and optional viewport.

    Returns (entries, report). Report has raw-pixel and normalized
    percentile blocks plus counts and means (normalized block covers
    only records that supplied a viewport).
    """
    entries = []
    for rec in records:
        error_px, error_norm = click_error(rec["pred"], rec["gold"],
                                           viewport=rec.get("viewport"))
        entry = {"error_px": error_px, "error_norm": error_norm}
        if "id" in rec:
            entry = {"id": rec["id"], **entry}
        entries.append(entry)
    px_values = [e["error_px"] for e in entries]
    norm_values = [e["error_norm"] for e in entries if e["error_norm"] is not None]
    report = {
        "schema": SCHEMA,
        "checked": len(entries),
        "with_viewport": len(norm_values),
        "mean_error_px": sum(px_values) / len(px_values) if px_values else None,
        "mean_error_norm": (sum(norm_values) / len(norm_values)
                            if norm_values else None),
        "error_px": _percentile_block(px_values, percentiles),
        "error_norm": _percentile_block(norm_values, percentiles),
    }
    return entries, report
