"""jepa-occlusion-probe — occlusion cosine-drift + RankMe collapse probe.

Score how gracefully JEPA-style embeddings degrade under occlusion:
per-model cosine drift across the 0-80% occlusion ladder, RankMe
effective-rank collapse, and a zero-CDN HTML report.

Stdlib only. No clock: the same session JSON always produces the
same report, byte for byte.
"""

from .fixtures import load_fixture
from .model import (
    DEFAULT_PASS_COS,
    DEFAULT_PASS_RATIO,
    DEFAULT_WARN_COS,
    DEFAULT_WARN_RATIO,
    EXIT_CODES,
    EXIT_USAGE,
    RATES,
    BenchReport,
    ModelStats,
    Probe,
    SessionError,
    evaluate,
    rankme,
)
from .report import render_html, render_json

__version__ = "0.1.0"

__all__ = [
    "BenchReport",
    "DEFAULT_PASS_COS",
    "DEFAULT_PASS_RATIO",
    "DEFAULT_WARN_COS",
    "DEFAULT_WARN_RATIO",
    "EXIT_CODES",
    "EXIT_USAGE",
    "ModelStats",
    "Probe",
    "RATES",
    "SessionError",
    "evaluate",
    "load_fixture",
    "rankme",
    "render_html",
    "render_json",
    "__version__",
]
