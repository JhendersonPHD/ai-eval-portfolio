"""The three drift metrics: swap flips, verbosity bias, Krippendorff alpha.

Everything here is pure and deterministic: same input, same output, no
network, no randomness, stable ordering.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .model import (
    ALPHA_RELIABLE,
    ALPHA_TENTATIVE,
    BASELINE_CHECKPOINT,
    BOOTSTRAP_SEED,
    CAL_DRIFT_BLOCK,
    CAL_DRIFT_WARN,
    CHOICE_VALUES,
    DECISION_BLOCK,
    DECISION_PASS,
    DECISION_WARN,
    FLIP_BLOCK_RATE,
    FLIP_WARN_RATE,
    ORDER_VALUES,
    RUBRIC_DELTA_BLOCK,
    RUBRIC_DELTA_WARN,
    VERB_BLOCK_MIN_JUDGED,
    VERB_BLOCK_RATE,
    VERB_LONGER_FAVORING,
    VERB_SHORTER_FAVORING,
    VERB_WARN_MIN_JUDGED,
    VERB_WARN_RATE,
    CheckpointDrift,
    DriftReport,
    Item,
    Judgment,
    PositionBias,
    Reliability,
    Signal,
    SwapRow,
    VerbosityBias,
)


class JudgmentSetError(ValueError):
    """Raised when the input document violates the schema."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise JudgmentSetError(message)


def parse_judgment_set(data: object) -> Tuple[List[Item], List[Judgment]]:
    """Validate a decoded judgments document into ``(items, judgments)``.

    Schema ``judge-drift-check/judgments-1``::

        {"items":    [{"id", "prompt", "response_a", "response_b"}, ...],
         "judgments": [{"item_id", "rater", "presented_first", "choice"}, ...]}

    ``choice`` and ``presented_first`` are canonical response ids, so a
    judgment reads the same regardless of display position.

    ``checkpoint`` is an optional free-form tag; judgments without it belong
    to ``BASELINE_CHECKPOINT``. Checkpoints are ordered by first appearance.
    """
    _require(isinstance(data, dict), "document must be a JSON object")
    raw_items = data.get("items")
    raw_judgments = data.get("judgments")
    _require(isinstance(raw_items, list), "'items' must be a list")
    _require(isinstance(raw_judgments, list), "'judgments' must be a list")

    items: List[Item] = []
    seen_ids: set = set()
    for index, raw in enumerate(raw_items):
        where = f"items[{index}]"
        _require(isinstance(raw, dict), f"{where} must be an object")
        item_id = _text(raw, where, "id")
        _require(item_id not in seen_ids, f"{where}: duplicate item id {item_id!r}")
        seen_ids.add(item_id)
        prompt = _text(raw, where, "prompt")
        response_a = _text(raw, where, "response_a")
        response_b = _text(raw, where, "response_b")
        items.append(Item(id=item_id, prompt=prompt, response_a=response_a, response_b=response_b))

    judgments: List[Judgment] = []
    for index, raw in enumerate(raw_judgments):
        where = f"judgments[{index}]"
        _require(isinstance(raw, dict), f"{where} must be an object")
        item_id = _text(raw, where, "item_id")
        _require(item_id in seen_ids, f"{where}: unknown item_id {item_id!r}")
        rater = _text(raw, where, "rater")
        presented_first = _text(raw, where, "presented_first")
        _require(
            presented_first in ORDER_VALUES,
            f"{where}: presented_first must be one of {ORDER_VALUES}, got {presented_first!r}",
        )
        choice = _text(raw, where, "choice")
        _require(choice in CHOICE_VALUES, f"{where}: choice must be one of {CHOICE_VALUES}, got {choice!r}")
        raw_checkpoint = raw.get("checkpoint")
        if raw_checkpoint is None:
            checkpoint = BASELINE_CHECKPOINT
        else:
            _require(
                isinstance(raw_checkpoint, str) and raw_checkpoint.strip() != "",
                f"{where}: checkpoint must be a non-empty string",
            )
            checkpoint = raw_checkpoint
        judgments.append(
            Judgment(
                item_id=item_id,
                rater=rater,
                presented_first=presented_first,
                choice=choice,
                checkpoint=checkpoint,
            )
        )

    return items, judgments


def _text(raw: Dict[str, object], where: str, key: str) -> str:
    value = raw.get(key)
    _require(isinstance(value, str) and value.strip() != "", f"{where}: {key} must be a non-empty string")
    return value


def canonical_labels(judgments: List[Judgment]) -> Dict[Tuple[str, str], str]:
    """One canonical choice per ``(rater, item)``: the AB-order judgment wins.

    Deterministic tie-break: prefer the judgment whose ``presented_first`` is
    ``response_a``; otherwise the first occurrence in file order. Position
    bias is measured separately, so alpha must not double-count the swap.
    """
    labels: Dict[Tuple[str, str], str] = {}
    for judgment in judgments:
        key = (judgment.rater, judgment.item_id)
        if key not in labels or judgment.presented_first == "response_a":
            labels[key] = judgment.choice
    return labels


def krippendorff_alpha(labels: Dict[Tuple[str, str], str]) -> Optional[float]:
    """Krippendorff's alpha for nominal data, with missing-data support.

    ``labels`` maps ``(rater, item)`` to a category. Items coded by fewer
    than two raters are skipped. Returns ``None`` when nothing is pairable.
    Standard coincidence-matrix formulation (Krippendorff 2004, nominal
    metric): ``alpha = 1 - Do/De`` where ``Do`` is observed disagreement and
    ``De`` expected disagreement by chance. Perfect agreement yields 1.0;
    a single distinct category (zero expected disagreement) yields 1.0.
    """
    by_item: Dict[str, List[str]] = {}
    for (_rater, item_id), value in labels.items():
        by_item.setdefault(item_id, []).append(value)

    values = sorted({value for vs in by_item.values() for value in vs})
    k = len(values)
    if k == 0:
        return None
    index = {value: i for i, value in enumerate(values)}

    coincidence = [[0] * k for _ in range(k)]
    pairable = 0
    for item_values in by_item.values():
        if len(item_values) < 2:
            continue
        pairable += 1
        for i, first in enumerate(item_values):
            for j, second in enumerate(item_values):
                if i != j:
                    coincidence[index[first]][index[second]] += 1
    if pairable == 0:
        return None

    n_categories = [sum(row) for row in coincidence]
    n = sum(n_categories)
    observed = sum(
        coincidence[c][d] for c in range(k) for d in range(k) if c != d
    ) / n
    expected_num = sum(
        n_categories[c] * n_categories[d] for c in range(k) for d in range(k) if c != d
    )
    expected = expected_num / (n * (n - 1)) if n > 1 else 0.0
    if expected == 0.0:
        return 1.0
    return 1.0 - observed / expected


def alpha_band(alpha: Optional[float]) -> str:
    """Interpretation band for a Krippendorff alpha value."""
    if alpha is None:
        return "insufficient-raters"
    if alpha >= ALPHA_RELIABLE:
        return "reliable"
    if alpha >= ALPHA_TENTATIVE:
        return "tentative"
    return "unreliable"


def position_bias(items: List[Item], judgments: List[Judgment]) -> PositionBias:
    """A/B swap flips: did the same rater change their mind when the order changed?

    A pair is one ``(rater, item)`` judged in BOTH presentation orders. When
    the same order appears twice for one pair, the first occurrence in file
    order wins (deterministic). A flip is any difference between the two
    canonical choices, tie transitions included.
    """
    by_pair: Dict[Tuple[str, str], Dict[str, str]] = {}
    for judgment in judgments:
        key = (judgment.rater, judgment.item_id)
        orders = by_pair.setdefault(key, {})
        orders.setdefault(judgment.presented_first, judgment.choice)

    rows: List[SwapRow] = []
    for (rater, item_id), orders in by_pair.items():
        if "response_a" not in orders or "response_b" not in orders:
            continue
        first = orders["response_a"]
        second = orders["response_b"]
        rows.append(
            SwapRow(
                rater=rater,
                item_id=item_id,
                first_order_choice=first,
                second_order_choice=second,
                flipped=first != second,
            )
        )
    rows.sort(key=lambda row: (row.rater, row.item_id))
    flips = sum(1 for row in rows if row.flipped)
    rate = (flips / len(rows)) if rows else None
    return PositionBias(pairs=len(rows), flips=flips, flip_rate=rate, rows=rows)


def verbosity_bias(items: List[Item], judgments: List[Judgment]) -> List[VerbosityBias]:
    """Per-rater longer-win statistics over non-tie judgments.

    ``mean_len_delta`` is ``len(winner) - len(loser)`` in characters;
    ``longer_win_rate`` is the share of non-tie judgments where the longer
    response won. Raters are returned sorted by name; a rater whose
    judgments are all ties gets ``verdict`` ``no-data``.
    """
    by_item = {item.id: item for item in items}
    deltas: Dict[str, List[int]] = {}
    longer_wins: Dict[str, int] = {}
    for judgment in judgments:
        if judgment.choice == "tie":
            continue
        item = by_item[judgment.item_id]
        winner = item.response_a if judgment.choice == "response_a" else item.response_b
        loser = item.response_b if judgment.choice == "response_a" else item.response_a
        delta = len(winner) - len(loser)
        deltas.setdefault(judgment.rater, []).append(delta)
        if delta > 0:
            longer_wins[judgment.rater] = longer_wins.get(judgment.rater, 0) + 1

    results: List[VerbosityBias] = []
    for rater in sorted({judgment.rater for judgment in judgments}):
        raters_deltas = deltas.get(rater, [])
        judged = len(raters_deltas)
        if judged == 0:
            results.append(
                VerbosityBias(
                    rater=rater,
                    judged=0,
                    longer_wins=0,
                    longer_win_rate=None,
                    mean_len_delta=None,
                    verdict="no-data",
                )
            )
            continue
        wins = longer_wins.get(rater, 0)
        rate = wins / judged
        mean_delta = sum(raters_deltas) / judged
        if rate >= VERB_LONGER_FAVORING:
            verdict = "longer-favoring"
        elif rate <= VERB_SHORTER_FAVORING:
            verdict = "shorter-favoring"
        else:
            verdict = "balanced"
        results.append(
            VerbosityBias(
                rater=rater,
                judged=judged,
                longer_wins=wins,
                longer_win_rate=rate,
                mean_len_delta=mean_delta,
                verdict=verdict,
            )
        )
    return results


def reliability(labels: Dict[Tuple[str, str], str]) -> Reliability:
    """Krippendorff alpha over canonical labels, with interpretation band."""
    raters = {rater for (rater, _item) in labels}
    by_item: Dict[str, int] = {}
    for (_rater, item_id) in labels:
        by_item[item_id] = by_item.get(item_id, 0) + 1
    pairable = sum(1 for count in by_item.values() if count >= 2)
    alpha = krippendorff_alpha(labels)
    band = alpha_band(alpha)
    return Reliability(alpha=alpha, band=band, pairable_items=pairable, raters=len(raters))


def calibration_drift(items: List[Item], judgments: List[Judgment]) -> List[CheckpointDrift]:
    """Per-checkpoint agreement metrics plus alpha drift vs the first checkpoint.

    Checkpoints are the distinct ``checkpoint`` values in FIRST-APPEARANCE
    order; judgments without the field belong to ``BASELINE_CHECKPOINT``.
    The first checkpoint is the drift baseline and gets ``alpha_drift`` None,
    as does any checkpoint whose alpha (or the baseline's alpha) is missing.
    """
    order: List[str] = []
    subsets: Dict[str, List[Judgment]] = {}
    for judgment in judgments:
        if judgment.checkpoint not in subsets:
            subsets[judgment.checkpoint] = []
            order.append(judgment.checkpoint)
        subsets[judgment.checkpoint].append(judgment)

    results: List[CheckpointDrift] = []
    baseline_alpha: Optional[float] = None
    for name in order:
        subset = subsets[name]
        labels = canonical_labels(subset)
        alpha = krippendorff_alpha(labels)
        by_item: Dict[str, int] = {}
        for (_rater, item_id) in labels:
            by_item[item_id] = by_item.get(item_id, 0) + 1
        pairable = sum(1 for count in by_item.values() if count >= 2)
        position = position_bias(items, subset)
        rates = [v.longer_win_rate for v in verbosity_bias(items, subset) if v.longer_win_rate is not None]
        mean_rate = (sum(rates) / len(rates)) if rates else None
        drift: Optional[float] = None
        if baseline_alpha is not None and alpha is not None:
            drift = alpha - baseline_alpha
        if baseline_alpha is None:
            baseline_alpha = alpha
        results.append(
            CheckpointDrift(
                name=name,
                judgments=len(subset),
                raters=len({j.rater for j in subset}),
                pairable_items=pairable,
                alpha=alpha,
                flip_pairs=position.pairs,
                flips=position.flips,
                flip_rate=position.flip_rate,
                mean_longer_win_rate=mean_rate,
                alpha_drift=drift,
            )
        )
    return results


def evaluate(
    items: List[Item],
    judgments: List[Judgment],
    bootstraps: int = 0,
    seed: int = BOOTSTRAP_SEED,
) -> DriftReport:
    """Run the drift metrics, pairwise agreement, CIs, and rubric sensitivity."""
    position = position_bias(items, judgments)
    verbosity = verbosity_bias(items, judgments)
    labels = canonical_labels(judgments)
    reliability_result = reliability(labels)
    checkpoints = calibration_drift(items, judgments)

    from .agreement import (  # lazy: agreement.py imports metrics helpers at module level
        DEFAULT_RUBRIC,
        alpha_bootstrap_ci,
        kappa_bootstrap_ci,
        pairwise_agreement,
        rubric_sensitivity,
    )

    agreement = pairwise_agreement(labels)
    rubrics = rubric_sensitivity(judgments)
    bootstrap = alpha_bootstrap_ci(labels, iterations=bootstraps, seed=seed) if bootstraps > 0 else None
    bootstrap_kappa = kappa_bootstrap_ci(labels, iterations=bootstraps, seed=seed) if bootstraps > 0 else None

    signals: List[Signal] = []
    if position.flip_rate is not None:
        if position.flip_rate > FLIP_BLOCK_RATE:
            signals.append(
                Signal(
                    "POS-001",
                    "block",
                    f"flip rate {position.flip_rate:.1%} over {position.pairs} swap pairs > {FLIP_BLOCK_RATE:.0%} "
                    "- the panel's preference depends on presentation order",
                )
            )
        elif position.flip_rate > FLIP_WARN_RATE:
            signals.append(
                Signal(
                    "POS-002",
                    "warn",
                    f"flip rate {position.flip_rate:.1%} over {position.pairs} swap pairs > {FLIP_WARN_RATE:.0%} "
                    "- mild position bias",
                )
            )
    alpha = reliability_result.alpha
    if alpha is not None:
        if alpha < ALPHA_TENTATIVE:
            signals.append(
                Signal(
                    "REL-001",
                    "block",
                    f"Krippendorff alpha {alpha:.3f} < {ALPHA_TENTATIVE:.3f} ({reliability_result.band}) "
                    "- raters agree no better than chance",
                )
            )
        elif alpha < ALPHA_RELIABLE:
            signals.append(
                Signal(
                    "REL-002",
                    "warn",
                    f"Krippendorff alpha {alpha:.3f} < {ALPHA_RELIABLE:.2f} ({reliability_result.band}) "
                    "- tentative reliability only",
                )
            )
    for entry in verbosity:
        if entry.longer_win_rate is None:
            continue
        if entry.judged >= VERB_BLOCK_MIN_JUDGED and entry.longer_win_rate >= VERB_BLOCK_RATE:
            signals.append(
                Signal(
                    "VERB-001",
                    "block",
                    f"rater {entry.rater!r} picks the longer response {entry.longer_win_rate:.0%} of the time "
                    f"({entry.judged} non-tie judgments >= {VERB_BLOCK_MIN_JUDGED})",
                )
            )
        elif entry.judged >= VERB_WARN_MIN_JUDGED and entry.longer_win_rate >= VERB_WARN_RATE:
            signals.append(
                Signal(
                    "VERB-002",
                    "warn",
                    f"rater {entry.rater!r} picks the longer response {entry.longer_win_rate:.0%} of the time "
                    f"({entry.judged} non-tie judgments >= {VERB_WARN_MIN_JUDGED})",
                )
            )

    if len(checkpoints) >= 2:
        baseline = checkpoints[0]
        for cp in checkpoints[1:]:
            if cp.alpha is None or baseline.alpha is None or cp.alpha_drift is None:
                continue
            magnitude = abs(cp.alpha_drift)
            direction = "improved" if cp.alpha_drift > 0 else "degraded"
            if magnitude >= CAL_DRIFT_BLOCK:
                signals.append(
                    Signal(
                        "CAL-001",
                        "block",
                        f"Krippendorff alpha {direction} by {magnitude:.3f} "
                        f"({baseline.alpha:.3f} in {baseline.name!r} -> {cp.alpha:.3f} in {cp.name!r}) "
                        "- re-baseline the panel before trusting either checkpoint's numbers",
                    )
                )
            elif magnitude >= CAL_DRIFT_WARN:
                signals.append(
                    Signal(
                        "CAL-002",
                        "warn",
                        f"Krippendorff alpha {direction} by {magnitude:.3f} "
                        f"({baseline.alpha:.3f} in {baseline.name!r} -> {cp.alpha:.3f} in {cp.name!r}) "
                        "- mild calibration drift",
                    )
                )

    default_row = next((row for row in rubrics if row.variant == DEFAULT_RUBRIC), None)
    if default_row is not None and default_row.alpha is not None:
        worst_variant: Optional[str] = None
        worst_magnitude = 0.0
        band_shift = False
        for row in rubrics:
            if row.variant == DEFAULT_RUBRIC or row.alpha is None or row.alpha_delta is None:
                continue
            if row.band != default_row.band:
                band_shift = True
            magnitude = abs(row.alpha_delta)
            if magnitude > worst_magnitude:
                worst_magnitude = magnitude
                worst_variant = row.variant
        if band_shift or worst_magnitude >= RUBRIC_DELTA_BLOCK:
            reason = (
                f"interpretation band shifts from {default_row.band!r}"
                if band_shift
                else f"alpha moves {worst_magnitude:.3f} under rubric {worst_variant!r}"
            )
            signals.append(
                Signal(
                    "RUB-001",
                    "block",
                    f"rubric swap: {reason} (default {DEFAULT_RUBRIC}: alpha {default_row.alpha:.3f}) "
                    "- the panel's agreement depends on which canonical-label policy is used",
                )
            )
        elif worst_magnitude >= RUBRIC_DELTA_WARN:
            signals.append(
                Signal(
                    "RUB-002",
                    "warn",
                    f"rubric swap: alpha moves {worst_magnitude:.3f} under {worst_variant!r} "
                    f"(default {DEFAULT_RUBRIC}: alpha {default_row.alpha:.3f}) - mild rubric sensitivity",
                )
            )

    if bootstrap is not None and bootstrap.low is not None and bootstrap.high is not None:
        if bootstrap.low < ALPHA_TENTATIVE <= bootstrap.high:
            signals.append(
                Signal(
                    "BOOT-001",
                    "warn",
                    f"alpha {bootstrap.level:.0%} CI [{bootstrap.low:.3f}, {bootstrap.high:.3f}] straddles "
                    f"the {ALPHA_TENTATIVE:.3f} tentative threshold - reliability is not settled at this sample size",
                )
            )

    blocks = sum(1 for s in signals if s.severity == "block")
    warns = sum(1 for s in signals if s.severity == "warn")
    if blocks:
        decision = DECISION_BLOCK
    elif warns:
        decision = DECISION_WARN
    else:
        decision = DECISION_PASS
    score = 40 * blocks + 10 * warns + position.flips

    counts = {
        "items": len(items),
        "judgments": len(judgments),
        "raters": len({j.rater for j in judgments}),
        "flip_pairs": position.pairs,
        "flips": position.flips,
        "signals_block": blocks,
        "signals_warn": warns,
        "checkpoints": len(checkpoints),
    }
    return DriftReport(
        decision=decision,
        score=score,
        position=position,
        verbosity=verbosity,
        reliability=reliability_result,
        signals=signals,
        checkpoints=checkpoints,
        counts=counts,
        agreement=agreement,
        rubrics=rubrics,
        bootstrap=bootstrap,
        bootstrap_kappa=bootstrap_kappa,
    )
