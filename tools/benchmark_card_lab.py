#!/usr/bin/env python3
"""Benchmark Card Lab parity tool (stdlib only, offline, deterministic).

Python mirror of site/benchmark-card-lab.js: Wilson score interval
(z=1.96, 95%) and pass@k, matching site/oss-tools/wilson_ci_gate.py
and site/oss-tools/pass_at_k_gate.py formulas. No clock, no randomness.
"""

from __future__ import annotations

import math
from typing import Any

DEFAULT_Z = 1.96


def wilson_ci(correct: int, total: int, z: float = DEFAULT_Z) -> dict[str, Any]:
    """Wilson score interval for a success proportion."""
    if isinstance(correct, bool) or isinstance(total, bool) or not isinstance(correct, int) or not isinstance(total, int):
        raise TypeError("correct and total must be ints")
    if total < 1:
        raise ValueError("total must be >= 1")
    if not 0 <= correct <= total:
        raise ValueError("correct must satisfy 0 <= correct <= total")
    if not math.isfinite(z) or z <= 0:
        raise ValueError("z must be a positive finite number")
    p = correct / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return {
        "correct": correct,
        "total": total,
        "proportion": p,
        "z": z,
        "lower": max(0.0, centre - half),
        "upper": min(1.0, centre + half),
    }


def pass_at_k(num_problems: int, num_successes: int, n: int, k: int) -> float:
    """pass@k = 1 - C(n-c, k) / C(n, k); 1.0 if k > n-c (guaranteed hit)."""
    for name, v in (("num_problems", num_problems), ("num_successes", num_successes), ("n", n), ("k", k)):
        if isinstance(v, bool) or not isinstance(v, int):
            raise TypeError(f"{name} must be an int")
    if num_problems < 1 or n < 1 or k < 1:
        raise ValueError("num_problems, n and k must be >= 1")
    if k > n:
        raise ValueError("k must be <= n")
    if not 0 <= num_successes <= n:
        raise ValueError("num_successes must satisfy 0 <= num_successes <= n")
    if k > n - num_successes:
        return 1.0
    return 1.0 - math.comb(n - num_successes, k) / math.comb(n, k)

def delta_ci(correct1: int, total1: int, correct2: int, total2: int,
             z: float = DEFAULT_Z) -> dict[str, Any]:
    """Newcombe (method 3) CI for p1 - p2 from per-arm Wilson intervals."""
    arm1 = wilson_ci(correct1, total1, z)
    arm2 = wilson_ci(correct2, total2, z)
    diff = arm1["proportion"] - arm2["proportion"]
    lower = diff - math.sqrt((arm1["proportion"] - arm1["lower"]) ** 2
                             + (arm2["upper"] - arm2["proportion"]) ** 2)
    upper = diff + math.sqrt((arm1["upper"] - arm1["proportion"]) ** 2
                             + (arm2["proportion"] - arm2["lower"]) ** 2)
    return {"correct1": correct1, "total1": total1, "correct2": correct2,
            "total2": total2, "difference": diff, "z": z,
            "lower": max(-1.0, lower), "upper": min(1.0, upper),
            "significant": lower > 0}


def command_snippet(kind: str, *, correct: int | None = None, total: int | None = None,
                    n: int | None = None, k: int | None = None, successes: int | None = None,
                    correct1: int | None = None, total1: int | None = None,
                    correct2: int | None = None, total2: int | None = None) -> str:
    """Reproducible CLI snippet for the matching oss-tools gate."""
    if kind == "wilson":
        if correct is None or total is None:
            raise ValueError("wilson snippet needs correct and total")
        return (
            f'printf \'{{"correct": {correct}, "total": {total}}}\\n\' > /tmp/wilson-input.json\n'
            f"python3 site/oss-tools/wilson_ci_gate.py --input /tmp/wilson-input.json"
        )
    if kind == "pass_at_k":
        if n is None or k is None or successes is None:
            raise ValueError("pass_at_k snippet needs n, k and successes")
        return (
            f'printf \'{{"problems": [{{"n": {n}, "c": {successes}}}]}}\\n\' > /tmp/pass-at-k-input.json\n'
            f"python3 site/oss-tools/pass_at_k_gate.py --input /tmp/pass-at-k-input.json --k {k}"
        )
    if kind == "delta":
        if None in (correct1, total1, correct2, total2):
            raise ValueError("delta snippet needs correct1, total1, correct2, total2")
        return (
            f'printf \'{{"correct1": {correct1}, "total1": {total1}, "correct2": {correct2}, "total2": {total2}}}\\n\' > /tmp/delta-input.json\n'
            f"python3 tools/benchmark_card_lab.py --delta /tmp/delta-input.json"
        )

    raise ValueError(f"unknown kind: {kind!r}")
