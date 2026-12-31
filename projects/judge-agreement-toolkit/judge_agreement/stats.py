"""Agreement statistics for LLM-judge evaluation logs.

Pure standard library — no numpy/scipy, fully deterministic.

Implements:
  * observed / expected agreement and Cohen's kappa (two raters, nominal),
  * Krippendorff's alpha via the coincidence matrix (nominal + interval
    metrics, missing data allowed),
  * percentile bootstrap confidence intervals (unit-level resampling),
  * Landis & Koch (1977) interpretation bands for kappa.

Conventions (pinned by tests/test_stats.py):
  * Cohen's kappa with pe == 1 (both raters constant): 1.0 when po == 1,
    else 0.0.
  * Krippendorff's alpha with a single category present: 1.0.
  * Alpha normalization: alpha = 1 - n * Do_raw / De_raw, with
    Do_raw = sum_{c != k} o_ck * delta^2(c, k) and
    De_raw = sum_{c != k} n_c * n_k * delta^2(c, k), where o is the
    coincidence matrix (each unit contributes every ordered within-unit
    pair with weight 1/(n_u - 1)), n = sum(o) is the total value count
    and n_c are the row sums. Equivalent to 1 - Do/De with Do = observed
    within-unit pair disagreement rate and De = expected disagreement
    under the value marginals.
  * Bootstrap CIs: nearest-rank percentile method.
"""
from __future__ import annotations

import math
import random
from collections import Counter
from itertools import combinations
from typing import Callable, Sequence

__all__ = [
    "bootstrap_ci",
    "cohen_kappa",
    "confusion_counts",
    "expected_agreement",
    "interpret_kappa",
    "krippendorff_alpha",
    "mean_pairwise_kappa",
    "observed_agreement",
]


def _check_pair(labels_a: Sequence, labels_b: Sequence) -> tuple[list, list]:
    a = list(labels_a)
    b = list(labels_b)
    if len(a) != len(b):
        raise ValueError(f"rater label lists differ in length: {len(a)} vs {len(b)}")
    if not a:
        raise ValueError("rater label lists are empty")
    return a, b


def observed_agreement(labels_a: Sequence, labels_b: Sequence) -> float:
    """Fraction of units where the two raters assigned the same label."""
    a, b = _check_pair(labels_a, labels_b)
    return sum(1 for x, y in zip(a, b) if x == y) / len(a)


def expected_agreement(labels_a: Sequence, labels_b: Sequence) -> float:
    """Cohen's pe: sum over categories of the two raters' marginal products."""
    a, b = _check_pair(labels_a, labels_b)
    n = len(a)
    ca, cb = Counter(a), Counter(b)
    return sum((ca[c] / n) * (cb[c] / n) for c in set(ca) | set(cb))


def cohen_kappa(labels_a: Sequence, labels_b: Sequence) -> float:
    """Cohen's kappa = (po - pe) / (1 - pe) for two nominal raters."""
    po = observed_agreement(labels_a, labels_b)
    pe = expected_agreement(labels_a, labels_b)
    if pe == 1.0:
        return 1.0 if po == 1.0 else 0.0
    return (po - pe) / (1.0 - pe)


def mean_pairwise_kappa(rows: Sequence[Sequence]) -> float:
    """Mean Cohen's kappa over every rater pair of a units x raters matrix."""
    matrix = [list(r) for r in rows]
    if not matrix:
        raise ValueError("empty matrix")
    width = len(matrix[0])
    if any(len(r) != width for r in matrix):
        raise ValueError("ragged matrix")
    if width < 2:
        raise ValueError("need >= 2 raters for pairwise kappa")
    cols = [list(c) for c in zip(*matrix)]
    kappas = [cohen_kappa(cols[i], cols[j]) for i, j in combinations(range(width), 2)]
    return sum(kappas) / len(kappas)


def krippendorff_alpha(data: Sequence[Sequence], metric: str = "nominal") -> float:
    """Krippendorff's alpha for a units x raters matrix.

    ``data`` rows are units; cells are labels (hashable) or None (missing).
    Every unit needs >= 2 non-missing values. ``metric`` is "nominal"
    (default) or "interval" (numeric values, delta^2 = (c - k)^2).
    """
    if metric not in ("nominal", "interval"):
        raise ValueError(f"unknown metric {metric!r}; use 'nominal' or 'interval'")
    units: list[list] = []
    for row in data:
        vals = [v for v in row if v is not None]
        if len(vals) < 2:
            continue  # unpairable: contributes no coincidences (Krippendorff)
        units.append(vals)
    if not units:
        raise ValueError("reliability matrix needs >= 1 unit with >= 2 values")

    values = sorted({v for u in units for v in u})
    if metric == "interval":
        for v in values:
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError("interval metric requires numeric values")
    index = {v: i for i, v in enumerate(values)}
    nv = len(values)

    # Coincidence matrix: every ordered within-unit position pair (i != j)
    # gets weight 1/(m_u - 1); a paired unit contributes total weight m_u,
    # so sum(o) == n (single-value units dropped out above).
    o = [[0.0] * nv for _ in range(nv)]
    for vals in units:
        m = len(vals)
        w = 1.0 / (m - 1)
        ix = [index[v] for v in vals]
        for i in range(m):
            for j in range(m):
                if i == j:
                    continue
                o[ix[i]][ix[j]] += w

    n_c = [sum(o[i]) for i in range(nv)]
    n = sum(n_c)

    def delta2(ci: int, ki: int) -> float:
        if metric == "nominal":
            return 0.0 if ci == ki else 1.0
        return (values[ci] - values[ki]) ** 2

    do_raw = 0.0
    de_raw = 0.0
    for ci in range(nv):
        for ki in range(nv):
            if ci == ki:
                continue
            d2 = delta2(ci, ki)
            do_raw += o[ci][ki] * d2
            de_raw += n_c[ci] * n_c[ki] * d2

    if de_raw == 0.0:  # single category: nothing to correct for
        return 1.0
    return 1.0 - (n - 1) * do_raw / de_raw


def bootstrap_ci(
    rows: Sequence[Sequence],
    statistic: Callable[[list], float],
    n_resamples: int = 2000,
    confidence: float = 0.95,
    seed: int | None = None,
) -> tuple[float, float, float]:
    """Percentile bootstrap CI for ``statistic`` over unit resamples.

    ``rows`` are resampled WITH REPLACEMENT at the unit level; the
    statistic receives each resampled row list and returns a float.
    Returns ``(point_estimate, low, high)`` via the nearest-rank
    percentile method. Deterministic for a given ``seed``.
    """
    matrix = [list(r) for r in rows]
    if not matrix:
        raise ValueError("empty rows")
    if n_resamples < 1:
        raise ValueError("n_resamples must be >= 1")
    if not (0.0 < confidence < 1.0):
        raise ValueError("confidence must be in (0, 1)")
    rng = random.Random(seed)
    point = float(statistic(matrix))
    n = len(matrix)
    estimates: list[float] = []
    for _ in range(n_resamples):
        sample = [matrix[rng.randrange(n)] for _ in range(n)]
        estimates.append(float(statistic(sample)))
    estimates.sort()
    tail = (1.0 - confidence) / 2.0
    lo = estimates[min(int(math.floor(tail * n_resamples)), n_resamples - 1)]
    hi = estimates[min(int(math.ceil((1.0 - tail) * n_resamples)), n_resamples - 1)]
    return point, lo, hi


_LANDIS_KOCH = (
    (0.20, "slight"),
    (0.40, "fair"),
    (0.60, "moderate"),
    (0.80, "substantial"),
)


def interpret_kappa(kappa: float) -> str:
    """Landis & Koch (1977) bands, half-open intervals [lower, upper)."""
    if kappa < 0.0:
        return "less than chance"
    for upper, label in _LANDIS_KOCH:
        if kappa < upper:
            return label
    return "almost perfect"


def confusion_counts(rows: Sequence[Sequence]) -> Counter:
    """Count (row_label, col_label) pairs over 2-column unit rows."""
    counts: Counter = Counter()
    for row in rows:
        if len(row) != 2:
            raise ValueError("confusion_counts expects 2-column rows")
        counts[(row[0], row[1])] += 1
    return counts
