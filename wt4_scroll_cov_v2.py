"""Scroll depth coverage meter (pure stdlib).

Measures the fraction of the *scrollable* document height inspected
during an eval run. The scrollable region is ``[viewport_height,
page_height)`` — content beyond the first viewport — so a run that
never scrolls scores 0.0 and one that reaches the bottom scores 1.0.
Each trace entry is a scroll offset (viewport top) as a number or a
dict with ``scroll_y``/``scroll_top``/``offset``/``scroll_offset``/``y``;
offsets are clamped into the legal range and visited intervals are
unioned before measuring. No CLI.

Public API: ``scrollable_height``, ``scroll_depth_coverage``,
``depth_fraction``, ``scroll_depth_report``.
Report schema ``l3-portfolio/wt4-scroll-cov-v2/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-scroll-cov-v2/v1"
_OFFSET_KEYS = ("scroll_y", "scroll_top", "offset", "scroll_offset", "y")


def _positive(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite number > 0, got {value!r}")
    return float(value)


def scrollable_height(page_height, viewport_height):
    """Height beyond the first viewport; 0 when the page fits."""
    return max(0.0, _positive(page_height, "page_height")
               - _positive(viewport_height, "viewport_height"))


def _offset(entry):
    if isinstance(entry, dict):
        for key in _OFFSET_KEYS:
            if key in entry:
                entry = entry[key]
                break
        else:
            raise ValueError(f"scroll entry dict needs one of {_OFFSET_KEYS}: {entry!r}")
    if isinstance(entry, bool) or not isinstance(entry, (int, float)) \
            or not math.isfinite(entry):
        raise ValueError(f"scroll offsets must be finite numbers, got {entry!r}")
    return float(entry)


def _union(intervals):
    intervals.sort()
    merged = []
    for start, end in intervals:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(s, e) for s, e in merged]


def scroll_depth_coverage(trace, viewport_height, page_height):
    """Coverage of the scrollable region plus depth/gap details."""
    vh = _positive(viewport_height, "viewport_height")
    ph = _positive(page_height, "page_height")
    scrollable = max(0.0, ph - vh)
    max_offset = scrollable
    intervals = []
    max_seen = 0.0
    for entry in trace:
        start = min(max(_offset(entry), 0.0), max_offset)
        max_seen = max(max_seen, start)
        intervals.append((start, min(start + vh, ph)))
    merged = _union(intervals)
    visited_px = sum(e - s for s, e in merged)
    if scrollable <= 0:
        return {"schema": SCHEMA, "coverage_ratio": 1.0, "depth_fraction": 0.0,
                "visited_px": round(visited_px, 4),
                "scrollable_height": 0.0, "gaps": [], "positions": len(intervals),
                "viewport_height": vh, "page_height": ph}
    inspected = sum(max(0.0, min(e, ph) - max(s, vh)) for s, e in merged)
    gaps, cursor = [], vh
    for start, end in merged:
        if start > cursor:
            gaps.append([round(cursor, 4), round(min(start, ph), 4)])
        cursor = max(cursor, min(end, ph))
    if cursor < ph:
        gaps.append([round(cursor, 4), round(ph, 4)])
    return {"schema": SCHEMA, "coverage_ratio": round(inspected / scrollable, 4),
            "depth_fraction": round(max_seen / scrollable, 4),
            "visited_px": round(visited_px, 4),
            "scrollable_height": scrollable, "gaps": gaps,
            "positions": len(intervals), "viewport_height": vh,
            "page_height": ph}


def depth_fraction(trace, viewport_height, page_height):
    """Convenience: max scroll depth as a fraction of scrollable height."""
    return scroll_depth_coverage(trace, viewport_height, page_height)["depth_fraction"]


def scroll_depth_report(runs, viewport_height, page_height):
    """Per-run coverage reports plus aggregate mean/min/max coverage."""
    entries = [scroll_depth_coverage(run, viewport_height, page_height)
               for run in runs]
    ratios = [e["coverage_ratio"] for e in entries]
    return {"schema": SCHEMA, "checked": len(entries),
            "mean_coverage": round(sum(ratios) / len(ratios), 4) if ratios else 0.0,
            "min_coverage": min(ratios) if ratios else 0.0,
            "max_coverage": max(ratios) if ratios else 0.0,
            "entries": entries}
