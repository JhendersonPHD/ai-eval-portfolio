"""Viewport scroll coverage calculator (pure stdlib).

Computes the fraction of a tall page's height visited during an
agent scroll trace. Each trace entry is a scroll offset (viewport
top); the visited region is the union of ``[offset, offset +
viewport_height)`` intervals clamped to the page. No CLI.

Public API: ``scroll_coverage``, ``coverage_ratio``.
Report schema ``l3-portfolio/wt4-scroll-cov-ratio/v1``.
"""
SCHEMA = "l3-portfolio/wt4-scroll-cov-ratio/v1"


def _positive(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    if value <= 0:
        raise ValueError(f"{name} must be > 0")
    return float(value)


def scroll_coverage(trace, viewport_height, page_height):
    """Coverage report for a scroll-offset trace.

    Offsets are clamped into ``[0, page_height - viewport_height]``
    (or 0 when the page fits in one viewport). Returns union length,
    coverage ratio, max offset seen, and position count.
    """
    vh = _positive(viewport_height, "viewport_height")
    ph = _positive(page_height, "page_height")
    max_offset = max(0.0, ph - vh)
    intervals = []
    for offset in trace:
        if isinstance(offset, bool) or not isinstance(offset, (int, float)):
            raise ValueError("scroll offsets must be numbers")
        start = min(max(float(offset), 0.0), max_offset)
        intervals.append((start, min(start + vh, ph)))
    intervals.sort()
    visited = 0.0
    cur_start = cur_end = None
    for start, end in intervals:
        if cur_start is None:
            cur_start, cur_end = start, end
        elif start <= cur_end:
            cur_end = max(cur_end, end)
        else:
            visited += cur_end - cur_start
            cur_start, cur_end = start, end
    if cur_start is not None:
        visited += cur_end - cur_start
    return {"schema": SCHEMA, "visited_px": round(visited, 4),
            "coverage_ratio": round(visited / ph, 4),
            "max_offset": round(max_offset, 4),
            "positions": len(intervals),
            "viewport_height": vh, "page_height": ph}


def coverage_ratio(trace, viewport_height, page_height):
    """Convenience: just the coverage ratio in [0, 1]."""
    return scroll_coverage(trace, viewport_height, page_height)["coverage_ratio"]
