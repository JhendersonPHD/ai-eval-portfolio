"""Judge-agreement toolkit — Cohen's kappa, Krippendorff's alpha, bootstrap CIs, dark-mode SVG charts.

Standalone and stdlib-only: no numpy/scipy, no plotting library.
Deterministic: same seed -> byte-identical logs, statistics and SVGs.
"""
from __future__ import annotations

from .stats import (
    bootstrap_ci,
    cohen_kappa,
    confusion_counts,
    expected_agreement,
    interpret_kappa,
    krippendorff_alpha,
    mean_pairwise_kappa,
    observed_agreement,
)
from .synthetic import (
    as_rating_matrix,
    category_names,
    judge_ids,
    make_synthetic_eval_logs,
)

__version__ = "1.0.0"

__all__ = [
    "bootstrap_ci",
    "cohen_kappa",
    "confusion_counts",
    "expected_agreement",
    "interpret_kappa",
    "krippendorff_alpha",
    "mean_pairwise_kappa",
    "observed_agreement",
    "as_rating_matrix",
    "category_names",
    "judge_ids",
    "make_synthetic_eval_logs",
    "__version__",
]
