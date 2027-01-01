"""Retry success lift: pass@1 vs pass@k marginal gain per extra attempt.

Pure Python, stdlib only. No CLI wrapper.

Each task contributes an ordered tuple of attempt outcomes (True =
success). ``pass@k`` is the fraction of tasks with any success in
their first ``k`` attempts. The lift curve reports, per extra
attempt, the marginal gain over the previous k and the conditional
gain among tasks still failing at k-1. ``summarize`` also gives the
first-success distribution, expected attempts (capped at max
attempts, counting never-solved tasks as max+1), and a recommended
stop k: the smallest k whose next marginal gain falls below
``min_marginal`` (or the max k if gains never flatten).

Report schema ``l3-portfolio/retry-lift/v1``.
"""
from dataclasses import dataclass

SCHEMA = "l3-portfolio/retry-lift/v1"


@dataclass(frozen=True)
class AttemptRecord:
    task_id: str
    attempts: tuple  # ordered bools, True = success

    def __post_init__(self):
        if not self.task_id:
            raise ValueError("task_id must be non-empty")
        if not self.attempts:
            raise ValueError("attempts must be non-empty")
        if any(not isinstance(a, bool) for a in self.attempts):
            raise ValueError("attempts must be bools")
        object.__setattr__(self, "attempts", tuple(self.attempts))


def _records(records):
    out = []
    for r in records:
        if isinstance(r, AttemptRecord):
            out.append(r)
        elif isinstance(r, (list, tuple)) and r and isinstance(r[0], (list, tuple)):
            raise ValueError("expected AttemptRecord, not nested lists")
        else:
            raise TypeError("records must be AttemptRecord instances")
    if not out:
        raise ValueError("records must be non-empty")
    return out


def pass_at_k(records, k):
    """Fraction of tasks with any success in first k attempts."""
    if not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive int")
    recs = _records(records)
    return sum(1 for r in recs if any(r.attempts[:k])) / len(recs)


def lift_curve(records):
    """Per-k pass@k, marginal and conditional lift up to max attempts."""
    recs = _records(records)
    max_k = max(len(r.attempts) for r in recs)
    curve, prev = [], 0.0
    for k in range(1, max_k + 1):
        rate = sum(1 for r in recs if any(r.attempts[:k])) / len(recs)
        still_failing = sum(1 for r in recs if not any(r.attempts[:k - 1])) if k > 1 else len(recs)
        curve.append({
            "k": k,
            "pass_at_k": round(rate, 6),
            "marginal_lift": round(rate - prev, 6),
            "conditional_lift": round((rate - prev) / (still_failing / len(recs)), 6)
            if still_failing else 0.0,
            "still_failing_before": still_failing,
        })
        prev = rate
    return curve


def summarize(records, *, min_marginal=0.01):
    """Full report: curve, first-success distribution, stop recommendation."""
    if not 0 <= min_marginal <= 1:
        raise ValueError("min_marginal must be in 0..1")
    recs = _records(records)
    curve = lift_curve(recs)
    max_k = curve[-1]["k"]
    first_success = {}
    expected = 0.0
    for r in recs:
        try:
            idx = r.attempts.index(True) + 1
        except ValueError:
            idx = len(r.attempts) + 1  # never solved within recorded attempts
        first_success[idx] = first_success.get(idx, 0) + 1
        expected += min(idx, max_k + 1)
    stop_k = max_k
    for row in curve[1:]:  # k>=2: stop at k-1 if this attempt's gain is small
        if row["marginal_lift"] < min_marginal:
            stop_k = row["k"] - 1
            break
    return {
        "schema": SCHEMA, "tasks": len(recs), "max_attempts": max_k,
        "pass_at_1": curve[0]["pass_at_k"],
        "pass_at_max": curve[-1]["pass_at_k"],
        "total_lift": round(curve[-1]["pass_at_k"] - curve[0]["pass_at_k"], 6),
        "curve": curve,
        "first_success": dict(sorted(first_success.items())),
        "expected_attempts": round(expected / len(recs), 6),
        "recommended_stop_k": stop_k,
        "min_marginal": min_marginal,
    }
