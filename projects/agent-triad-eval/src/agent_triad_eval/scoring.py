"""Score aggregation: grade bands, mean, composite.

Bands are fixed thresholds on a 0..1 axis score, ordered highest first:

===========  ============
band         threshold
===========  ============
ceiling      >= 0.95
strong       >= 0.80
developing   >= 0.60
weak         >= 0.40
breaking     <  0.40
===========  ============

The composite is the equal-weight mean over the axes actually run (a subset
run composites over its subset only — no phantom axes dilute the number).
"""
from __future__ import annotations

from typing import Iterable

GRADE_BANDS: tuple = (
    ("ceiling", 0.95),
    ("strong", 0.80),
    ("developing", 0.60),
    ("weak", 0.40),
    ("breaking", 0.0),
)


def grade_band(score: float) -> str:
    """Map a 0..1 score onto its grade band (boundary-inclusive, highest wins)."""
    for name, threshold in GRADE_BANDS:
        if score >= threshold:
            return name
    return "breaking"


def mean(values: Iterable[float]) -> float:
    vals = [float(v) for v in values]
    return (sum(vals) / len(vals)) if vals else 0.0


def composite_score(axis_scores: dict) -> float:
    """Equal-weight mean over the provided axes.

    Keys are summed in sorted order so the float sum is deterministic even
    when callers pass differently-ordered dicts.
    """
    if not axis_scores:
        return 0.0
    return mean(axis_scores[k] for k in sorted(axis_scores))
