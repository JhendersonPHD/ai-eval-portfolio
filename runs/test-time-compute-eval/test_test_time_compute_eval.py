"""Offline verification suite for CS 28 test-time compute scaling benchmark."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import eval_test_time_compute as bench

RESULTS_PATH = HERE / "results.json"


def _committed() -> dict:
    return json.loads(RESULTS_PATH.read_text(encoding="utf-8"))


def _digest(results: dict) -> str:
    import hashlib
    canonical = json.dumps(
        bench._strip_ms({
            "config": results["config"],
            "headline": results["headline"],
            "budget_sweep": results["budget_sweep"],
            "verifier_calibration": results["verifier_calibration"],
            "noise_sweep": results["noise_sweep"],
            "iso_compute": results["iso_compute"],
        }),
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _row(rows, **filt):
    return next(r for r in rows if all(r[k] == v for k, v in filt.items()))


# ---- Determinism / reproducibility gate ----

def test_committed_results_match_regenerated_digest():
    """Re-running the benchmark in-process must reproduce the committed digest."""
    committed = _committed()
    regen = bench.run_benchmark(seed=bench.DEFAULT_SEED)
    assert _digest(regen) == committed["raw_sha256"], (
        f"regenerated digest {_digest(regen)[:12]} != committed {committed['raw_sha256'][:12]}"
    )
    assert committed["study"] == bench.STUDY_SLUG
    assert committed["version"] == "1.0.0"
    assert committed["date"] == "2026-12-18"


def test_rerun_is_bit_identical_after_stripping_wall_clock():
    """Two independent runs agree on every deterministic field."""
    a = bench.run_benchmark(seed=bench.DEFAULT_SEED)
    b = bench.run_benchmark(seed=bench.DEFAULT_SEED)
    assert _digest(a) == _digest(b)


# ---- Strategy invariants ----

def test_single_candidate_budget_collapses_all_strategies_to_pass_at_1():
    """At N=1 every strategy selects the one candidate: accuracies must be equal."""
    committed = _committed()
    row = _row(committed["budget_sweep"], n=1)
    assert row["strategy"] == "pass_at_1"
    for strat in bench.STRATEGIES:
        assert _row(committed["budget_sweep"], n=1, strategy=strat)["accuracy"] == row["accuracy"]
    for strat in bench.VERIFIER_STRATEGIES:
        assert _row(committed["noise_sweep"], n=1, strategy=strat)["accuracy"] == row["accuracy"]


def test_oracle_dominates_and_scales_monotonically():
    """Oracle Best-of-N is a ceiling: >= every strategy at equal N, non-decreasing in N."""
    committed = _committed()
    oracle = {r["n"]: r["accuracy"] for r in committed["budget_sweep"]
              if r["strategy"] == "best_of_n_oracle"}
    ns = sorted(oracle)
    for a, b in zip(ns, ns[1:]):
        assert oracle[b] >= oracle[a], f"oracle not monotone: {a}->{b}"
    for r in committed["budget_sweep"]:
        if r["strategy"] != "best_of_n_oracle":
            assert oracle[r["n"]] >= r["accuracy"], (
                f"oracle below {r['strategy']} at N={r['n']}"
            )


def test_perfect_verifier_reduces_to_oracle():
    """At sigma_v = 0 the verifier separates correct from incorrect: BoN == oracle."""
    committed = _committed()
    for r in committed["noise_sweep"]:
        if r["noise"] == 0.0 and r["strategy"] == "best_of_n_verifier":
            assert r["accuracy"] == _row(committed["budget_sweep"],
                                         n=r["n"], strategy="best_of_n_oracle")["accuracy"]


def test_verifier_ranking_auc_degrades_monotonically_with_noise():
    """More calibration noise can only hurt pooled ranking quality."""
    committed = _committed()
    aucs = [r["auc"] for r in sorted(committed["verifier_calibration"], key=lambda r: r["noise"])]
    assert aucs[0] == 1.0
    for a, b in zip(aucs, aucs[1:]):
        assert b < a, f"AUC not strictly degrading: {aucs}"


def test_bon_verifier_beats_majority_vote_at_every_budget():
    """Verifier reranking >= self-consistency voting at equal N (strict for N >= 2)."""
    committed = _committed()
    for n in bench.BUDGETS:
        bon = _row(committed["budget_sweep"], n=n, strategy="best_of_n_verifier")["accuracy"]
        mv = _row(committed["budget_sweep"], n=n, strategy="majority_vote")["accuracy"]
        assert bon >= mv, f"BoN-verifier below majority-vote at N={n}"
        if n >= 2:
            assert bon > mv, f"BoN-verifier ties majority-vote at N={n}"


def test_verify_then_vote_beats_majority_vote_and_is_capped_by_bon_at_base_noise():
    """Hybrid filter+vote >= pure vote; at BASE_NOISE it never exceeds direct rerank."""
    committed = _committed()
    for n in bench.BUDGETS:
        vtv = _row(committed["budget_sweep"], n=n, strategy="verify_then_vote")["accuracy"]
        mv = _row(committed["budget_sweep"], n=n, strategy="majority_vote")["accuracy"]
        bon = _row(committed["budget_sweep"], n=n, strategy="best_of_n_verifier")["accuracy"]
        assert vtv >= mv, f"vtv below majority-vote at N={n}"
        assert vtv <= bon, f"vtv above direct rerank at N={n} (base noise)"


def test_majority_vote_hard_regime_collapses_below_pass_at_1():
    """Falsified claim: on hard problems correlated trap mass makes plurality voting
    WORSE than a single sample at N=64 (the CS 28 headline negative result)."""
    committed = _committed()
    mv = _row(committed["budget_sweep"], n=64, strategy="majority_vote")
    p1 = _row(committed["budget_sweep"], n=1, strategy="pass_at_1")
    assert mv["hard_accuracy"] < p1["hard_accuracy"], (
        f"hard majvote {mv['hard_accuracy']} >= hard pass@1 {p1['hard_accuracy']}"
    )


def test_easy_regime_never_worse_than_hard_regime():
    """Every row: easy_accuracy >= hard_accuracy; strict at N=1 (disjoint p ranges)."""
    committed = _committed()
    sections = ("budget_sweep", "noise_sweep", "iso_compute")
    for sec in sections:
        for r in committed[sec]:
            assert r["easy_accuracy"] >= r["hard_accuracy"], f"{sec} row {r} inverted"
    for strat in bench.STRATEGIES:
        r = _row(committed["budget_sweep"], n=1, strategy=strat)
        assert r["easy_accuracy"] > r["hard_accuracy"]


def test_wilson_cis_are_valid_and_bracket_accuracy():
    committed = _committed()
    for sec in ("budget_sweep", "noise_sweep", "iso_compute"):
        for r in committed[sec]:
            lo, hi = r["wilson_ci"]
            assert 0.0 <= lo <= r["accuracy"] <= hi <= 1.0, f"bad CI in {sec}: {r}"


# ---- Cost accounting ----

def test_cost_units_follow_the_declared_model():
    committed = _committed()
    for r in committed["budget_sweep"]:
        strat = r["strategy"]
        if strat == "pass_at_1":
            expected = bench.C_GEN
        elif strat in bench.VERIFIER_STRATEGIES:
            expected = r["n"] * (bench.C_GEN + bench.C_VER)
        else:
            expected = r["n"] * bench.C_GEN
        assert r["cost_units"] == pytest.approx(expected), f"cost mismatch: {r}"
    for r in committed["noise_sweep"]:
        assert r["cost_units"] == pytest.approx(r["n"] * (bench.C_GEN + bench.C_VER))


def test_iso_compute_picks_largest_feasible_budget_capped_at_n_max():
    committed = _committed()
    for r in committed["iso_compute"]:
        per_cand = (bench.C_GEN + bench.C_VER) if r["strategy"] in bench.VERIFIER_STRATEGIES else bench.C_GEN
        if r["strategy"] == "pass_at_1":
            expected_n = 1
        else:
            expected_n = min(bench.N_MAX, max(1, int(r["budget_units"] // per_cand)))
        assert r["n_used"] == expected_n, f"iso-compute N mismatch: {r}"
        assert r["cost_units"] == pytest.approx(r["n_used"] * per_cand)


# ---- Generator structure ----

def test_perfect_verifier_score_separation_at_zero_noise():
    """sigma_v=0: min correct-candidate score strictly exceeds max incorrect score."""
    problems = bench.generate_problems(bench.DEFAULT_SEED)
    for prob in problems[:50]:
        s = bench.verifier_scores(prob, 0.0)
        c = prob["correct"]
        assert s[c].min() > s[~c].max()


def test_candidate_budgets_are_nested_prefixes():
    """The N_MAX stream must contain every smaller budget as its first N draws."""
    problems = bench.generate_problems(bench.DEFAULT_SEED)
    prob = problems[0]
    assert len(prob["correct"]) == bench.N_MAX
    for n in bench.BUDGETS:
        assert prob["answers"][:n].shape == (n,)
        assert prob["eps"][:n].shape == (n,)


# ---- Artifacts ----

def test_chart_artifacts_exist_and_are_listed():
    committed = _committed()
    expected = {
        "chart_ttc_scaling.svg", "chart_ttc_scaling.png",
        "chart_verifier_economics.svg", "chart_verifier_economics.png",
    }
    assert set(committed["charts"]) == expected
    for name in expected:
        p = HERE / name
        assert p.is_file(), f"missing chart {name}"
        assert p.stat().st_size > 20_000, f"chart {name} suspiciously small"
