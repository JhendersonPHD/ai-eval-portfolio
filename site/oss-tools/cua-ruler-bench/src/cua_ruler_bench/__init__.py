"""cua-ruler-bench: Set-of-Marks vs coordinate-ruler grounding evaluator.

One session JSON in, one zero-CDN HTML report out: per-strategy hit rates,
miss-margin statistics (mean/median/worst), a Set-of-Marks target overlay and
a click-miss heatmap. Standard library only; deterministic; offline.
"""

from .fixtures import load_fixture
from .model import (
    STRATEGIES,
    BenchReport,
    Element,
    SessionError,
    StrategyStats,
    TrialResult,
    __version__,
    evaluate,
    parse_session,
)
from .report import render_html, render_json

__all__ = [
    "STRATEGIES",
    "BenchReport",
    "Element",
    "SessionError",
    "StrategyStats",
    "TrialResult",
    "__version__",
    "evaluate",
    "load_fixture",
    "parse_session",
    "render_html",
    "render_json",
]
