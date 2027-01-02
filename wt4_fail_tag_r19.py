"""Grounding error tags for missed clicks (pure stdlib).

Buckets a predicted click that missed its golden element into one of:

- ``scroll-needed``: golden element is not fully inside the viewport
  (below the fold / off-screen), so no in-viewport click could hit it.
- ``wrong-sibling``: predicted point lands inside a different candidate
  element's box than the golden one.
- ``off-by-margin``: predicted point is outside the golden box but within
  ``margin_px`` of it (near miss).
- ``hallucinated``: predicted point is inside no candidate box and farther
  than ``margin_px`` from the golden box (empty space / invented target).

Precedence: scroll-needed > wrong-sibling > off-by-margin > hallucinated.
A hit (point inside the golden box) is not a miss: ``classify_miss`` raises
``ValueError`` for it; use ``is_hit`` first if hits are possible.

Boxes are ``(x, y, width, height)`` with ``x, y`` the top-left corner;
points are ``(x, y)``. ``candidates`` are ``(element_id, box)`` pairs and
must include the golden element (identified by ``gold_id`` when given,
otherwise the first candidate whose box equals ``gold``). No CLI.

Public API: ``is_hit``, ``point_in_box``, ``distance_to_box``,
``classify_miss``, ``tag_misses``, ``summarize``.
Report schema ``l3-portfolio/wt4-fail-tag-r19/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-fail-tag-r19/v1"
TAGS = ("scroll-needed", "wrong-sibling", "off-by-margin", "hallucinated")
DEFAULT_MARGIN_PX = 16.0


def _validate_box(box, name="box"):
    try:
        x, y, w, h = box
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be (x, y, width, height), got {box!r}")
    if w < 0 or h < 0:
        raise ValueError(f"{name} width/height must be >= 0, got {box!r}")
    return float(x), float(y), float(w), float(h)


def _validate_point(point, name="point"):
    try:
        x, y = point
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be (x, y), got {point!r}")
    return float(x), float(y)


def point_in_box(point, box):
    """True when point lies in box, edges inclusive."""
    px, py = _validate_point(point)
    x, y, w, h = _validate_box(box)
    return x <= px <= x + w and y <= py <= y + h


def is_hit(point, gold):
    """True when the predicted point lands inside the golden box."""
    return point_in_box(point, gold)


def distance_to_box(point, box):
    """Euclidean distance from point to nearest point of box; 0.0 inside."""
    px, py = _validate_point(point)
    x, y, w, h = _validate_box(box)
    dx = max(x - px, 0.0, px - (x + w))
    dy = max(y - py, 0.0, py - (y + h))
    return math.hypot(dx, dy)


def _gold_visible(gold, viewport):
    if viewport is None:
        return True
    vx, vy, vw, vh = _validate_box(viewport, "viewport")
    x, y, w, h = _validate_box(gold, "gold")
    return x >= vx and y >= vy and x + w <= vx + vw and y + h <= vy + vh


def classify_miss(pred, gold, candidates=(), viewport=None,
                  margin_px=DEFAULT_MARGIN_PX, gold_id=None):
    """Tag one missed click. Raises ValueError on a hit or bad margin."""
    if margin_px < 0:
        raise ValueError(f"margin_px must be >= 0, got {margin_px!r}")
    _validate_point(pred, "pred")
    _validate_box(gold, "gold")
    if is_hit(pred, gold):
        raise ValueError(f"pred {pred!r} is a hit on gold {gold!r}, not a miss")
    dist = distance_to_box(pred, gold)
    if not _gold_visible(gold, viewport):
        tag, hit_id = "scroll-needed", None
    else:
        hit_id = None
        for cid, box in candidates:
            if point_in_box(pred, box) and tuple(box) != tuple(gold):
                hit_id = cid
                break
        if hit_id is not None:
            tag = "wrong-sibling"
        elif dist <= margin_px:
            tag = "off-by-margin"
        else:
            tag = "hallucinated"
    return {
        "tag": tag,
        "distance_to_gold": dist,
        "hit_element_id": hit_id,
        "gold_id": gold_id,
        "margin_px": float(margin_px),
    }


def tag_misses(records, margin_px=DEFAULT_MARGIN_PX):
    """Tag records: dicts with pred/gold and optional candidates/viewport/gold_id.

    Returns (entries, report); entries echo each record's ``id`` when present.
    """
    entries = []
    for rec in records:
        result = classify_miss(
            rec["pred"], rec["gold"], candidates=rec.get("candidates", ()),
            viewport=rec.get("viewport"), margin_px=margin_px,
            gold_id=rec.get("gold_id"))
        if "id" in rec:
            result = {"id": rec["id"], **result}
        entries.append(result)
    return entries, summarize(entries)


def summarize(entries):
    """Count tags over classified entries; rates are shares of the total."""
    counts = {tag: 0 for tag in TAGS}
    for entry in entries:
        if entry["tag"] not in counts:
            raise ValueError(f"unknown tag {entry['tag']!r}")
        counts[entry["tag"]] += 1
    n = len(entries)
    return {
        "schema": SCHEMA,
        "checked": n,
        "counts": counts,
        "rates": {tag: counts[tag] / n if n else 0.0 for tag in TAGS},
        "mean_distance_to_gold": (
            sum(e["distance_to_gold"] for e in entries) / n if n else 0.0),
    }
