"""Clamp normalized ROI crop coordinates safely within image dimensions.

ROIs arrive as normalized ``(x1, y1, x2, y2)`` in [0, 1] (fraction of
image width / height), often out of range or inverted from model output.
``clamp_normalized_box`` normalises order and clamps to [0, 1].
``clamp_roi_pixels`` additionally converts to integer pixel bounds:
``floor`` for the near edges and ``ceil`` for the far edges (so the pixel
crop always covers the normalized region), clamps to ``[0, width] x
[0, height]``, and guarantees a minimum ``min_px`` extent by expanding
toward the image interior — a crop is never empty or outside the frame.

Public API: ``clamp_normalized_box``, ``clamp_roi_pixels``.
No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-crop-box-clamp/v1"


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


def _dim(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive int")
    return value


def _clamp(value, lo, hi):
    return max(lo, min(hi, value))


def clamp_normalized_box(box):
    """Order-normalise and clamp a normalized box to [0, 1] on each axis."""
    x1, y1, x2, y2 = _parse_box(box)
    return (_clamp(x1, 0.0, 1.0), _clamp(y1, 0.0, 1.0),
            _clamp(x2, 0.0, 1.0), _clamp(y2, 0.0, 1.0))


def _ensure_extent(lo, hi, limit, min_px):
    """Guarantee ``hi - lo >= min_px`` (capped by ``limit``), in-bounds."""
    min_px = min(min_px, limit)
    if hi - lo < min_px:
        hi = min(limit, lo + min_px)
        if hi - lo < min_px:
            lo = max(0, hi - min_px)
    return lo, hi


def clamp_roi_pixels(box, width, height, min_px=1):
    """Clamp a normalized ROI to integer pixel bounds within the image.

    Returns ``(x1, y1, x2, y2)`` ints with ``0 <= x1 < x2 <= width``
    and ``0 <= y1 < y2 <= height`` (extent at least ``min_px``, capped
    by the image size). Near edges floor, far edges ceil.
    """
    width, height = _dim(width, "width"), _dim(height, "height")
    min_px = _dim(min_px, "min_px")
    nx1, ny1, nx2, ny2 = clamp_normalized_box(box)
    x1 = _clamp(math.floor(nx1 * width), 0, width)
    y1 = _clamp(math.floor(ny1 * height), 0, height)
    x2 = _clamp(math.ceil(nx2 * width), 0, width)
    y2 = _clamp(math.ceil(ny2 * height), 0, height)
    x1, x2 = _ensure_extent(x1, x2, width, min_px)
    y1, y2 = _ensure_extent(y1, y2, height, min_px)
    return (x1, y1, x2, y2)
