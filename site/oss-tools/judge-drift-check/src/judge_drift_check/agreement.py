"""Pairwise agreement, bootstrap CIs, and rubric-swap sensitivity.

Cohen's kappa (exactly two raters) and pairwise Krippendorff alpha for every
rater pair; an item-level bootstrap percentile CI for alpha (and for kappa
when exactly two raters coded); and a rubric-swap sensitivity check that
re-derives agreement under alternative canonical-label policies.

Deterministic: the bootstrap draws from ``random.Random(seed)`` — same labels
plus same seed give the same interval, byte for byte.
"""

from __future__ import annotations

import random
from typing import Callable, Dict, List, Optional, Tuple

from .metrics import JudgmentSetError, alpha_band, canonical_labels, krippendorff_alpha
from .model import (
    BOOTSTRAP_SEED,
    BootstrapCI,
    Judgment,
    PairwiseAgreement,
    RubricRow,
)

#: Rubric variants: each is a canonical-label policy for picking one choice
#: per ``(rater, item)``. The first is the default baseline that every other
#: variant's ``alpha_delta`` is measured against.
RUBRIC_AB_ORDER = "ab-order"      # AB-order judgment wins, else first occurrence
RUBRIC_BA_ORDER = "ba-order"      # BA-order judgment wins, else first occurrence
RUBRIC_FILE_ORDER = "file-order"  # first occurrence in file order wins
RUBRIC_DROP_TIES = "drop-ties"    # ab-order canonical, ``tie`` labels removed
RUBRIC_VARIANTS = (RUBRIC_AB_ORDER, RUBRIC_BA_ORDER, RUBRIC_FILE_ORDER, RUBRIC_DROP_TIES)
DEFAULT_RUBRIC = RUBRIC_AB_ORDER


def cohen_kappa(pairs: List[Tuple[str, str]]) -> Optional[float]:
    """Cohen's kappa from ``(rater_a_value, rater_b_value)`` pairs.

    ``pe`` uses each rater's OWN marginal distribution (Krippendorff's alpha
    uses pooled marginals), so the two statistics genuinely differ for two
    raters with complete data. ``None`` when there are no shared items.
    ``pe == 1`` (both raters collapse onto one shared category) is defined
    as 1.0 when ``po == 1``, else 0.0.
    """
    if not pairs:
        return None
    total = len(pairs)
    observed = sum(1 for first, second in pairs if first == second) / total
    categories = sorted({first for first, _ in pairs} | {second for _, second in pairs})
    expected = 0.0
    for category in categories:
        first_share = sum(1 for first, _ in pairs if first == category) / total
        second_share = sum(1 for _, second in pairs if second == category) / total
        expected += first_share * second_share
    if expected == 1.0:
        return 1.0 if observed == 1.0 else 0.0
    return (observed - expected) / (1.0 - expected)


def _pair_subset(
    labels: Dict[Tuple[str, str], str], rater_a: str, rater_b: str
) -> Tuple[Dict[Tuple[str, str], str], List[str], List[Tuple[str, str]]]:
    """``(two-rater label subset, sorted shared item ids, value pairs)``."""
    items_a = {item for (rater, item) in labels if rater == rater_a}
    items_b = {item for (rater, item) in labels if rater == rater_b}
    shared = sorted(items_a & items_b)
    subset = {
        (rater, item): value
        for (rater, item), value in labels.items()
        if rater in (rater_a, rater_b)
    }
    pairs = [(subset[(rater_a, item)], subset[(rater_b, item)]) for item in shared]
    return subset, shared, pairs


def pairwise_agreement(labels: Dict[Tuple[str, str], str]) -> List[PairwiseAgreement]:
    """Per-rater-pair agreement over the items both raters coded.

    Pairs are sorted ``(rater_a, rater_b)`` lexicographically. ``alpha`` is
    the pairwise Krippendorff nominal alpha (pooled marginals); ``kappa`` is
    Cohen's kappa (per-rater marginals). Both are ``None`` when the pair
    shares no items.
    """
    raters = sorted({rater for (rater, _item) in labels})
    rows: List[PairwiseAgreement] = []
    for index, rater_a in enumerate(raters):
        for rater_b in raters[index + 1:]:
            subset, shared, pairs = _pair_subset(labels, rater_a, rater_b)
            if not shared:
                rows.append(PairwiseAgreement(rater_a, rater_b, 0, None, None))
                continue
            rows.append(
                PairwiseAgreement(
                    rater_a=rater_a,
                    rater_b=rater_b,
                    shared_items=len(shared),
                    alpha=krippendorff_alpha(subset),
                    kappa=cohen_kappa(pairs),
                )
            )
    return rows


def bootstrap_ci(
    labels: Dict[Tuple[str, str], str],
    statistic: Callable[[Dict[Tuple[str, str], str]], Optional[float]],
    iterations: int = 1000,
    seed: int = BOOTSTRAP_SEED,
    level: float = 0.95,
) -> BootstrapCI:
    """Percentile bootstrap CI for ``statistic`` under item-level resampling.

    Each of the ``iterations`` resamples draws ONE item WITH replacement;
    every draw is an independent unit, so a duplicated item never merges with
    its twin. Deterministic via ``random.Random(seed)``. ``iterations <= 0``
    disables the interval (the point estimate is kept; low/high are None).
    Percentile indices on the sorted resample values are ``int(tail * m)`` and
    ``int((1 - tail) * m) - 1`` with ``tail = (1 - level) / 2``, clamped to
    ``[0, m - 1]``.
    """
    by_item: Dict[str, List[Tuple[str, str]]] = {}
    for (rater, item_id), value in labels.items():
        by_item.setdefault(item_id, []).append((rater, value))
    item_ids = sorted(by_item)
    point = statistic(labels)
    if iterations <= 0 or not item_ids:
        return BootstrapCI(
            point=point, low=None, high=None, level=level,
            iterations=iterations, valid=0, seed=seed,
        )
    rng = random.Random(seed)
    total = len(item_ids)
    estimates: List[float] = []
    for draw in range(iterations):
        picked = item_ids[rng.randrange(total)]
        draw_labels = {(rater, f"boot{draw}"): value for rater, value in by_item[picked]}
        estimate = statistic(draw_labels)
        if estimate is not None:
            estimates.append(estimate)
    if not estimates:
        return BootstrapCI(
            point=point, low=None, high=None, level=level,
            iterations=iterations, valid=0, seed=seed,
        )
    estimates.sort()
    count = len(estimates)
    tail = (1.0 - level) / 2.0
    low_index = min(count - 1, max(0, int(tail * count)))
    high_index = min(count - 1, max(0, int((1.0 - tail) * count) - 1))
    return BootstrapCI(
        point=point, low=estimates[low_index], high=estimates[high_index],
        level=level, iterations=iterations, valid=count, seed=seed,
    )


def alpha_bootstrap_ci(
    labels: Dict[Tuple[str, str], str],
    iterations: int = 1000,
    seed: int = BOOTSTRAP_SEED,
    level: float = 0.95,
) -> BootstrapCI:
    """Bootstrap CI for Krippendorff's alpha (see :func:`bootstrap_ci`)."""
    return bootstrap_ci(labels, krippendorff_alpha, iterations=iterations, seed=seed, level=level)


def _kappa_of_draw(labels: Dict[Tuple[str, str], str]) -> Optional[float]:
    raters = sorted({rater for (rater, _item) in labels})
    if len(raters) != 2:
        return None
    _subset, _shared, pairs = _pair_subset(labels, raters[0], raters[1])
    return cohen_kappa(pairs)


def kappa_bootstrap_ci(
    labels: Dict[Tuple[str, str], str],
    iterations: int = 1000,
    seed: int = BOOTSTRAP_SEED,
    level: float = 0.95,
) -> BootstrapCI:
    """Bootstrap CI for Cohen's kappa; requires exactly two raters.

    With one or three-plus raters kappa is undefined, so the point estimate
    and the interval are all ``None`` (a ``BootstrapCI`` shape with
    ``valid=0`` is still returned).
    """
    return bootstrap_ci(labels, _kappa_of_draw, iterations=iterations, seed=seed, level=level)


def rubric_labels(
    judgments: List[Judgment], variant: str = DEFAULT_RUBRIC
) -> Dict[Tuple[str, str], str]:
    """Canonical ``(rater, item) -> choice`` labels under one rubric variant.

    ``ab-order``   the AB-order judgment wins, else first occurrence
                   (identical to :func:`metrics.canonical_labels`).
    ``ba-order``   the BA-order judgment wins, else first occurrence.
    ``file-order`` the first occurrence in file order wins.
    ``drop-ties``  ab-order canonical, ``tie`` labels removed.
    """
    if variant not in RUBRIC_VARIANTS:
        raise JudgmentSetError(
            f"unknown rubric variant {variant!r}; expected one of {RUBRIC_VARIANTS}"
        )
    if variant == RUBRIC_AB_ORDER:
        labels = canonical_labels(judgments)
    else:
        preferred = "response_b" if variant == RUBRIC_BA_ORDER else None
        labels = {}
        for judgment in judgments:
            key = (judgment.rater, judgment.item_id)
            if key not in labels or (
                preferred is not None and judgment.presented_first == preferred
            ):
                labels[key] = judgment.choice
    if variant == RUBRIC_DROP_TIES:
        labels = {key: value for key, value in labels.items() if value != "tie"}
    return labels


def rubric_sensitivity(judgments: List[Judgment]) -> List[RubricRow]:
    """Agreement under every rubric variant, plus alpha delta vs the default.

    Rows come out in :data:`RUBRIC_VARIANTS` order — the default first, so
    its ``alpha_delta`` is None and every later row is measured against it.
    ``alpha_delta`` stays None for any variant whose alpha (or the default's)
    is missing; the same exemption applies to band comparisons downstream.
    """
    rows: List[RubricRow] = []
    baseline_alpha: Optional[float] = None
    for variant in RUBRIC_VARIANTS:
        labels = rubric_labels(judgments, variant)
        alpha = krippendorff_alpha(labels)
        by_item: Dict[str, int] = {}
        for (_rater, item_id) in labels:
            by_item[item_id] = by_item.get(item_id, 0) + 1
        pairable = sum(1 for count in by_item.values() if count >= 2)
        delta: Optional[float] = None
        if baseline_alpha is not None and alpha is not None:
            delta = alpha - baseline_alpha
        if variant == DEFAULT_RUBRIC:
            baseline_alpha = alpha
        rows.append(
            RubricRow(
                variant=variant,
                raters=len({rater for (rater, _item) in labels}),
                pairable_items=pairable,
                alpha=alpha,
                band=alpha_band(alpha),
                alpha_delta=delta,
            )
        )
    return rows
