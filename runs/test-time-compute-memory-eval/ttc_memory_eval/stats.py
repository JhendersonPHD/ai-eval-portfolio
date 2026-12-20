"""Statistical estimators for Test-Time Compute (TTC) and Agentic Memory evaluations.

Includes:
- Exact unbiased `pass@k` estimator (Chen et al., Codex 2021)
- Exact combinatorial / deterministic bootstrap `majority@k` and verifier `best_of_n@k`
- Seeded percentile bootstrap 95% confidence intervals
- Wilson score binomial 95% confidence intervals
- 2D Pareto frontier extraction (minimize cost/tokens, maximize accuracy)
- Cost-per-correct-answer (tokens per solved task & latency per solved task)
"""
from __future__ import annotations

import math
import random
from collections import Counter
from itertools import combinations
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple


def unbiased_pass_at_k(n: int, c: int, k: int) -> float:
    """Exact unbiased pass@k estimator from Chen et al. (2021).

    pass@k = 1 - C(n - c, k) / C(n, k).
    """
    if k <= 0:
        raise ValueError(f"k must be >= 1, got {k}")
    if n < k:
        raise ValueError(f"n ({n}) must be >= k ({k})")
    if c < 0 or c > n:
        raise ValueError(f"c ({c}) must be in [0, {n}]")
    if n - c < k:
        return 1.0
    # Numerically stable product form
    prod = 1.0
    for i in range(k):
        prod *= (n - c - i) / (n - i)
    return max(0.0, min(1.0, 1.0 - prod))


def exact_majority_at_k(
    answers: Sequence[Optional[str]],
    correct_flags: Sequence[bool],
    k: int,
) -> float:
    """Exact expected accuracy of majority@k over all C(n, k) subsets.

    Each candidate has a canonicalized `answer` (or None if unparseable) and
    ground-truth boolean `correct_flags[i]`. For each k-subset:
      - Unparseable (None) answers cannot win a vote unless all answers are None.
      - Ties among top vote counts are broken deterministically by first appearance
        in the subset, averaged over all C(n, k) subsets (equivalent to random tie-break
        in expectation when combined with symmetric subset enumeration, or we explicitly
        average the correctness probability across tied winners!).
    Averaging correctness across tied winners makes the estimator strictly order-invariant.
    """
    n = len(answers)
    if n != len(correct_flags):
        raise ValueError("answers and correct_flags must have identical length")
    if k < 1 or k > n:
        raise ValueError(f"k ({k}) must be in [1, {n}]")

    total = 0.0
    count = 0
    for idxs in combinations(range(n), k):
        count += 1
        valid = [i for i in idxs if answers[i] is not None]
        if not valid:
            continue
        votes = Counter(answers[i] for i in valid)
        max_v = max(votes.values())
        tied_ans = [a for a, v in votes.items() if v == max_v]
        # Average correctness over tied modal answers (order-invariant expectation)
        ans_correct_probs = []
        for a in tied_ans:
            members = [i for i in valid if answers[i] == a]
            ans_correct_probs.append(sum(1.0 for i in members if correct_flags[i]) / len(members))
        total += sum(ans_correct_probs) / len(ans_correct_probs)
    return total / count if count else 0.0


def exact_verifier_bon_at_k(
    verifier_scores: Sequence[float],
    correct_flags: Sequence[bool],
    k: int,
) -> float:
    """Exact expected accuracy of verifier-guided Best-of-N over all C(n, k) subsets.

    Selects the candidate(s) with maximal `verifier_score` in each k-subset.
    Ties at the maximum verifier score are averaged over tied candidates so the
    estimate is strictly order-invariant.
    """
    n = len(verifier_scores)
    if n != len(correct_flags):
        raise ValueError("verifier_scores and correct_flags must have identical length")
    if k < 1 or k > n:
        raise ValueError(f"k ({k}) must be in [1, {n}]")

    total = 0.0
    count = 0
    for idxs in combinations(range(n), k):
        count += 1
        best_s = max(verifier_scores[i] for i in idxs)
        winners = [i for i in idxs if abs(verifier_scores[i] - best_s) <= 1e-12]
        total += sum(1.0 for i in winners if correct_flags[i]) / len(winners)
    return total / count if count else 0.0


def wilson_ci(successes: float, total: int, z: float = 1.959963984540054) -> Tuple[float, float]:
    """Wilson score 95% confidence interval for a binomial proportion."""
    if total <= 0:
        return (0.0, 0.0)
    p = max(0.0, min(1.0, successes / total))
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) / total) + (z * z) / (4.0 * total * total))
    return (max(0.0, round(center - half, 4)), min(1.0, round(center + half, 4)))


def bootstrap_mean_ci(
    values: Sequence[float],
    n_boot: int = 2000,
    seed: int = 42,
    alpha: float = 0.05,
) -> Dict[str, float]:
    """Deterministic seeded percentile bootstrap CI for the sample mean."""
    vals = [float(v) for v in values]
    n = len(vals)
    if n == 0:
        return {"mean": 0.0, "ci_low": 0.0, "ci_high": 0.0, "n": 0}
    mean_val = sum(vals) / n
    if n == 1:
        return {"mean": round(mean_val, 4), "ci_low": round(mean_val, 4), "ci_high": round(mean_val, 4), "n": 1}

    rng = random.Random(seed)
    means: List[float] = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += vals[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    lo_idx = max(0, min(n_boot - 1, int(math.floor((alpha / 2.0) * n_boot))))
    hi_idx = max(0, min(n_boot - 1, int(math.ceil((1.0 - alpha / 2.0) * n_boot)) - 1))
    return {
        "mean": round(mean_val, 4),
        "ci_low": round(means[lo_idx], 4),
        "ci_high": round(means[hi_idx], 4),
        "n": n,
    }


def extract_pareto_frontier(
    points: Sequence[Dict[str, Any]],
    cost_key: str = "mean_total_tokens",
    acc_key: str = "accuracy",
) -> List[Dict[str, Any]]:
    """Return non-dominated points (minimize cost_key, maximize acc_key), sorted by cost ascending."""
    ordered = sorted(points, key=lambda p: (float(p[cost_key]), -float(p[acc_key])))
    frontier: List[Dict[str, Any]] = []
    best_acc = -1.0
    for pt in ordered:
        acc = float(pt[acc_key])
        if acc > best_acc + 1e-12:
            frontier.append(pt)
            best_acc = acc
    return frontier


def cost_per_correct(total_cost: float, accuracy: float) -> Optional[float]:
    """Compute expected cost per correct answer (total_cost / accuracy), or None if accuracy == 0."""
    if accuracy <= 1e-12:
        return None
    return round(total_cost / accuracy, 2)
