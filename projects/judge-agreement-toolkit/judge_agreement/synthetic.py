"""Deterministic synthetic LLM-judge evaluation logs.

Each unit carries a hidden ground-truth label plus one rating per judge.
A judge copies the truth with probability ``agreement``; otherwise it
picks uniformly among the OTHER categories — so ``agreement`` directly
controls the achievable kappa / alpha. Same seed -> byte-identical logs.
"""
from __future__ import annotations

import random
from typing import Any, Sequence

__all__ = [
    "as_rating_matrix",
    "category_names",
    "judge_ids",
    "make_synthetic_eval_logs",
]


def category_names(n_categories: int) -> list[str]:
    """Canonical synthetic category labels: cat_0 ... cat_(n-1)."""
    return [f"cat_{i}" for i in range(n_categories)]


def make_synthetic_eval_logs(
    n_units: int = 200,
    n_judges: int = 3,
    n_categories: int = 4,
    agreement: float = 0.75,
    seed: int | None = 42,
) -> list[dict[str, Any]]:
    """Generate ``n_units`` synthetic eval units rated by ``n_judges`` judges.

    Unit schema: ``{"id": int, "truth": str, "ratings": {judge_id: label}}``
    with judge ids ``judge_0 ... judge_(n_judges-1)``.
    """
    if n_units < 1:
        raise ValueError("n_units must be >= 1")
    if n_judges < 2:
        raise ValueError("n_judges must be >= 2")
    if n_categories < 1:
        raise ValueError("n_categories must be >= 1")
    if not (0.0 <= agreement <= 1.0):
        raise ValueError("agreement must be in [0, 1]")

    categories = category_names(n_categories)
    jids = [f"judge_{j}" for j in range(n_judges)]
    rng = random.Random(seed)

    units: list[dict[str, Any]] = []
    for i in range(n_units):
        truth = rng.choice(categories)
        ratings: dict[str, str] = {}
        for jid in jids:
            if rng.random() < agreement:
                ratings[jid] = truth
            else:
                others = [c for c in categories if c != truth]
                ratings[jid] = rng.choice(others) if others else truth
        units.append({"id": i, "truth": truth, "ratings": ratings})
    return units


def judge_ids(units: Sequence[dict[str, Any]]) -> list[str]:
    """Judge ids in rating order (taken from the first unit)."""
    if not units:
        raise ValueError("empty logs")
    return list(units[0]["ratings"].keys())


def as_rating_matrix(
    units: Sequence[dict[str, Any]], ids: Sequence[str] | None = None
) -> list[list[str]]:
    """units x judges matrix of labels (column order = ``ids``, else first unit's order)."""
    ids = list(ids) if ids is not None else judge_ids(units)
    return [[u["ratings"][j] for j in ids] for u in units]
