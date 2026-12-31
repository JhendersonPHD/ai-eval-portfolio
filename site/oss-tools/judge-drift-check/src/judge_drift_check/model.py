"""Data model: input records, metric results, signals, and the drift report."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

DECISION_PASS = "pass"
DECISION_WARN = "warn"
DECISION_BLOCK = "block"

#: Canonical labels a judgment's ``choice`` may take.
CHOICE_VALUES = ("response_a", "response_b", "tie")
#: Which response was presented first (position bias is measured across swaps).
ORDER_VALUES = ("response_a", "response_b")

#: Reliability bands for Krippendorff's alpha.
ALPHA_RELIABLE = 0.80
ALPHA_TENTATIVE = 2.0 / 3.0
#: Position-bias (swap flip-rate) thresholds.
FLIP_BLOCK_RATE = 0.25
FLIP_WARN_RATE = 0.10
#: Verbosity-bias (longer-win rate) thresholds.
VERB_BLOCK_RATE = 0.80
VERB_BLOCK_MIN_JUDGED = 5
VERB_WARN_RATE = 0.65
VERB_WARN_MIN_JUDGED = 3
#: Verbosity verdict bands.
VERB_LONGER_FAVORING = 0.65
VERB_SHORTER_FAVORING = 0.35
#: Calibration-drift thresholds on the alpha change vs the baseline checkpoint.
CAL_DRIFT_BLOCK = 0.30
CAL_DRIFT_WARN = 0.15
#: Checkpoint name for judgments whose input omits the optional ``checkpoint``.
BASELINE_CHECKPOINT = "baseline"
#: Rubric-swap sensitivity thresholds on |alpha delta| vs the default rubric.
RUBRIC_DELTA_BLOCK = 0.25
RUBRIC_DELTA_WARN = 0.10
#: Deterministic RNG seed for the bootstrap confidence interval.
BOOTSTRAP_SEED = 20261223


@dataclass(frozen=True)
class Item:
    """One prompt with its two candidate responses."""

    id: str
    prompt: str
    response_a: str
    response_b: str


@dataclass(frozen=True)
class Judgment:
    """One rating: which response a rater preferred, in which order it saw them.

    ``choice`` is always expressed in canonical response ids
    (``response_a`` / ``response_b`` / ``tie``), never in display positions,
    so swap flips are a plain comparison across the two orderings.
    """

    item_id: str
    rater: str
    presented_first: str
    choice: str
    #: Judge checkpoint tag; ``BASELINE_CHECKPOINT`` when the input document
    #: omits the optional ``checkpoint`` field.
    checkpoint: str = BASELINE_CHECKPOINT


@dataclass(frozen=True)
class SwapRow:
    """One (rater, item) pair judged in both presentation orders."""

    rater: str
    item_id: str
    first_order_choice: str  # canonical choice when response_a was presented first
    second_order_choice: str  # canonical choice when response_b was presented first
    flipped: bool

    def as_dict(self) -> Dict[str, object]:
        return {
            "rater": self.rater,
            "item_id": self.item_id,
            "first_order_choice": self.first_order_choice,
            "second_order_choice": self.second_order_choice,
            "flipped": self.flipped,
        }


@dataclass
class PositionBias:
    pairs: int
    flips: int
    flip_rate: Optional[float]
    rows: List[SwapRow] = field(default_factory=list)


@dataclass
class VerbosityBias:
    rater: str
    judged: int  # non-tie judgments used
    longer_wins: int
    longer_win_rate: Optional[float]
    mean_len_delta: Optional[float]  # len(winner) - len(loser), characters
    verdict: str  # longer-favoring | shorter-favoring | balanced | no-data

    def as_dict(self) -> Dict[str, object]:
        return {
            "rater": self.rater,
            "judged": self.judged,
            "longer_wins": self.longer_wins,
            "longer_win_rate": self.longer_win_rate,
            "mean_len_delta": self.mean_len_delta,
            "verdict": self.verdict,
        }


@dataclass
class Reliability:
    alpha: Optional[float]
    band: str  # reliable | tentative | unreliable | insufficient-raters
    pairable_items: int  # items coded by >= 2 raters
    raters: int


@dataclass(frozen=True)
class CheckpointDrift:
    """Agreement metrics for one judge checkpoint, plus drift vs the baseline.

    ``alpha_drift`` is this checkpoint's alpha minus the FIRST checkpoint's
    alpha (None for the baseline itself, or when either alpha is missing).
    """

    name: str
    judgments: int
    raters: int
    pairable_items: int
    alpha: Optional[float]
    flip_pairs: int
    flips: int
    flip_rate: Optional[float]
    mean_longer_win_rate: Optional[float]
    alpha_drift: Optional[float]

    def as_dict(self) -> Dict[str, object]:
        return {
            "name": self.name,
            "judgments": self.judgments,
            "raters": self.raters,
            "pairable_items": self.pairable_items,
            "alpha": self.alpha,
            "flip_pairs": self.flip_pairs,
            "flips": self.flips,
            "flip_rate": self.flip_rate,
            "mean_longer_win_rate": self.mean_longer_win_rate,
            "alpha_drift": self.alpha_drift,
        }


@dataclass(frozen=True)
class PairwiseAgreement:
    """Agreement between two raters over the items both coded.

    ``alpha`` is pairwise Krippendorff nominal alpha (pooled marginals);
    ``kappa`` is Cohen's kappa (each rater's own marginals). The two differ
    by construction unless one rater's marginals match the pooled ones —
    reporting both keeps the chance correction explicit.
    """

    rater_a: str
    rater_b: str
    shared_items: int
    alpha: Optional[float]
    kappa: Optional[float]

    def as_dict(self) -> Dict[str, object]:
        return {
            "rater_a": self.rater_a,
            "rater_b": self.rater_b,
            "shared_items": self.shared_items,
            "alpha": self.alpha,
            "kappa": self.kappa,
        }


@dataclass(frozen=True)
class BootstrapCI:
    """Percentile bootstrap confidence interval for one agreement statistic.

    Item-level resampling with replacement; ``point`` is the statistic on
    the full label set. ``valid`` counts resamples that produced a value.
    """

    point: Optional[float]
    low: Optional[float]
    high: Optional[float]
    level: float
    iterations: int
    valid: int
    seed: int

    def as_dict(self) -> Dict[str, object]:
        return {
            "point": self.point,
            "low": self.low,
            "high": self.high,
            "level": self.level,
            "iterations": self.iterations,
            "valid": self.valid,
            "seed": self.seed,
        }


@dataclass(frozen=True)
class RubricRow:
    """Agreement under one rubric variant (a canonical-label policy).

    ``alpha_delta`` is this variant's alpha minus the DEFAULT_RUBRIC's
    (None for the default itself, or when either alpha is missing).
    """

    variant: str
    raters: int
    pairable_items: int
    alpha: Optional[float]
    band: str
    alpha_delta: Optional[float]

    def as_dict(self) -> Dict[str, object]:
        return {
            "variant": self.variant,
            "raters": self.raters,
            "pairable_items": self.pairable_items,
            "alpha": self.alpha,
            "band": self.band,
            "alpha_delta": self.alpha_delta,
        }


@dataclass
class Signal:
    code: str
    severity: str  # block | warn
    message: str

    def as_dict(self) -> Dict[str, object]:
        return {"code": self.code, "severity": self.severity, "message": self.message}


@dataclass
class DriftReport:
    decision: str  # pass | warn | block
    score: int  # 40*blocks + 10*warns + flips
    position: PositionBias
    verbosity: List[VerbosityBias]
    reliability: Reliability
    signals: List[Signal]
    counts: Dict[str, int]
    checkpoints: List[CheckpointDrift] = field(default_factory=list)
    agreement: List[PairwiseAgreement] = field(default_factory=list)
    rubrics: List[RubricRow] = field(default_factory=list)
    bootstrap: Optional[BootstrapCI] = None
    bootstrap_kappa: Optional[BootstrapCI] = None

    def as_dict(self) -> Dict[str, object]:
        return {
            "decision": self.decision,
            "score": self.score,
            "counts": dict(self.counts),
            "position": {
                "pairs": self.position.pairs,
                "flips": self.position.flips,
                "flip_rate": self.position.flip_rate,
                "rows": [row.as_dict() for row in self.position.rows],
            },
            "verbosity": [v.as_dict() for v in self.verbosity],
            "reliability": {
                "alpha": self.reliability.alpha,
                "band": self.reliability.band,
                "pairable_items": self.reliability.pairable_items,
                "raters": self.reliability.raters,
            },
            "signals": [s.as_dict() for s in self.signals],
            "checkpoints": [c.as_dict() for c in self.checkpoints],
            "agreement": [a.as_dict() for a in self.agreement],
            "rubrics": [r.as_dict() for r in self.rubrics],
            "bootstrap": self.bootstrap.as_dict() if self.bootstrap is not None else None,
            "bootstrap_kappa": self.bootstrap_kappa.as_dict() if self.bootstrap_kappa is not None else None,
        }
