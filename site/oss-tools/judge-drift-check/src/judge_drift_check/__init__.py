"""judge-drift-check — measure LLM-judge drift: position bias, verbosity, reliability.

Zero dependencies, stdlib only, deterministic. Public API::

    from judge_drift_check import load_fixture_parsed, evaluate, render_html, render_json

    items, judgments = load_fixture_parsed()
    report = evaluate(items, judgments)
    print(report.decision, report.score, report.counts)
    open("report.html", "w").write(render_html(report))
"""

from __future__ import annotations

from .agreement import (
    DEFAULT_RUBRIC,
    RUBRIC_AB_ORDER,
    RUBRIC_BA_ORDER,
    RUBRIC_DROP_TIES,
    RUBRIC_FILE_ORDER,
    RUBRIC_VARIANTS,
    alpha_bootstrap_ci,
    bootstrap_ci,
    cohen_kappa,
    kappa_bootstrap_ci,
    pairwise_agreement,
    rubric_labels,
    rubric_sensitivity,
)

from .fixtures import load_fixture, load_fixture_parsed, load_tutor_fixture, load_tutor_fixture_parsed
from .metrics import (
    alpha_band,
    calibration_drift,
    canonical_labels,
    evaluate,
    JudgmentSetError,
    krippendorff_alpha,
    parse_judgment_set,
    position_bias,
    reliability,
    verbosity_bias,
)
from .model import (
    BASELINE_CHECKPOINT,
    BOOTSTRAP_SEED,
    DECISION_BLOCK,
    DECISION_PASS,
    DECISION_WARN,
    RUBRIC_DELTA_BLOCK,
    RUBRIC_DELTA_WARN,
    BootstrapCI,
    CheckpointDrift,
    DriftReport,
    Item,
    Judgment,
    PairwiseAgreement,
    PositionBias,
    Reliability,
    RubricRow,
    Signal,
    SwapRow,
    VerbosityBias,
)
from .report import render_html, render_json, render_summary_html

__version__ = "0.4.0"

__all__ = [
    "BASELINE_CHECKPOINT",
    "CheckpointDrift",
    "DECISION_BLOCK",
    "DECISION_PASS",
    "DECISION_WARN",
    "DriftReport",
    "Item",
    "Judgment",
    "JudgmentSetError",
    "PositionBias",
    "Reliability",
    "Signal",
    "SwapRow",
    "VerbosityBias",
    "canonical_labels",
    "calibration_drift",
    "evaluate",
    "krippendorff_alpha",
    "load_fixture",
    "load_fixture_parsed",
    "parse_judgment_set",
    "position_bias",
    "reliability",
    "render_html",
    "render_json",
    "render_summary_html",
    "verbosity_bias",
    "DEFAULT_RUBRIC",
    "RUBRIC_AB_ORDER",
    "RUBRIC_BA_ORDER",
    "RUBRIC_DELTA_BLOCK",
    "RUBRIC_DELTA_WARN",
    "RUBRIC_DROP_TIES",
    "RUBRIC_FILE_ORDER",
    "RUBRIC_VARIANTS",
    "BOOTSTRAP_SEED",
    "BootstrapCI",
    "PairwiseAgreement",
    "RubricRow",
    "alpha_band",
    "alpha_bootstrap_ci",
    "bootstrap_ci",
    "cohen_kappa",
    "kappa_bootstrap_ci",
    "load_tutor_fixture",
    "load_tutor_fixture_parsed",
    "pairwise_agreement",
    "rubric_labels",
    "rubric_sensitivity",
]
