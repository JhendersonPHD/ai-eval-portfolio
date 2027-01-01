#!/usr/bin/env python3
"""test_rank_stability_sweep.py -- behaviour pins for the rank_stability_sweep CLI.

Run: python3 tools/test_rank_stability_sweep.py     (or pytest -q)

The pins below are computed from the published definition of tie-corrected
Kendall tau-b, ``(C-D)/sqrt((n0-n1)(n0-n2))``, and were cross-checked against
scipy.stats.kendalltau (scipy 1.18.1) to 1e-12. ``test_scipy_crosscheck`` re-runs
that comparison when scipy is importable; the hard pins do not need it.

Fixture shapes
--------------
BALANCED  5 models x 3 objectives, all distinct. No ties anywhere.
TIED      alpha and bravo carry identical objective values, so they tie at
          EVERY weight vector: the rank-1 set must credit both.
CONSTANT  one objective is constant across all models -> normalises to 0.
DEGENERATE 2 models with identical rows -> every composite equal -> every rank
          vector all-tied -> tau-b undefined at every point.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL_PATH = os.path.join(HERE, "rank_stability_sweep.py")
sys.path.insert(0, HERE)

import rank_stability_sweep as R  # noqa: E402


# --------------------------------------------------------------- fixtures --
BALANCED = {
    "objectives": {"accuracy": "higher", "cost_usd": "lower", "latency_s": "lower"},
    "rows": [
        {"model": "alpha", "accuracy": 0.90, "cost_usd": 12.0, "latency_s": 1.8},
        {"model": "bravo", "accuracy": 0.80, "cost_usd": 6.0, "latency_s": 1.1},
        {"model": "charlie", "accuracy": 0.70, "cost_usd": 2.0, "latency_s": 0.6},
        {"model": "delta", "accuracy": 0.60, "cost_usd": 4.0, "latency_s": 1.3},
        {"model": "echo", "accuracy": 0.50, "cost_usd": 7.0, "latency_s": 0.9},
    ],
}

TIED = {
    "objectives": {"accuracy": "higher", "cost_usd": "lower"},
    "rows": [
        {"model": "alpha", "accuracy": 0.90, "cost_usd": 1.0},
        {"model": "bravo", "accuracy": 0.90, "cost_usd": 1.0},
        {"model": "charlie", "accuracy": 0.50, "cost_usd": 9.0},
        {"model": "delta", "accuracy": 0.40, "cost_usd": 5.0},
    ],
}

CONSTANT = {
    "objectives": {"accuracy": "higher", "build_id": "higher"},
    "rows": [
        {"model": "alpha", "accuracy": 0.9, "build_id": 7},
        {"model": "bravo", "accuracy": 0.8, "build_id": 7},
        {"model": "charlie", "accuracy": 0.7, "build_id": 7},
    ],
}

DEGENERATE = {
    "objectives": {"accuracy": "higher", "cost_usd": "lower"},
    "rows": [
        {"model": "alpha", "accuracy": 0.8, "cost_usd": 2.0},
        {"model": "bravo", "accuracy": 0.8, "cost_usd": 2.0},
    ],
}


def run(payload, baseline=None, points=None, top_k=3, tie_digits=R.DEFAULT_TIE_DIGITS):
    """Parse + sweep a payload, returning (result, weight_points).

    The baseline point is appended when absent, matching what main() does, so
    the L9 identity law is satisfiable for any baseline.
    """
    parsed = R.parse_input(payload, [])
    objectives, rows = parsed["objectives"], parsed["rows"]
    k = len(objectives)
    base = R.parse_weights(baseline, k) if baseline else R.parse_weights(None, k)
    if points is None:
        points = [list(base)]
    points = [R.normalise_weights(p) for p in points]
    if not any(all(abs(a - b) <= 1e-9 for a, b in zip(p, base)) for p in points):
        points.append(list(base))
    res = R.sweep(objectives, rows, base, points, tie_digits, top_k)
    return res, points


def expect_bad_input(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except R.BadInput:
        return
    raise AssertionError(f"{fn.__name__} accepted invalid input {args!r}")


# ------------------------------------------------------- tau-b arithmetic --
def test_tau_b_no_ties():
    r = R.kendall_tau([1, 2, 3, 4, 5], [1, 2, 3, 5, 4])
    assert (r["concordant"], r["discordant"]) == (9, 1)
    assert r["n1"] == 0 and r["n2"] == 0
    assert abs(r["tau_a"] - 0.8) < 1e-12
    assert abs(r["tau_b"] - 0.8) < 1e-12


def test_tau_b_tie_in_x_only():
    r = R.kendall_tau([1, 2, 2, 4], [1, 3, 2, 4])
    assert (r["concordant"], r["discordant"], r["n1"], r["n2"]) == (5, 0, 1, 0)
    assert abs(r["tau_a"] - 5 / 6) < 1e-12
    assert abs(r["tau_b"] - 0.912870929175) < 1e-9


def test_tau_b_tie_in_y_only():
    r = R.kendall_tau([1, 2, 3, 4], [1, 1, 3, 4])
    assert (r["concordant"], r["discordant"], r["n1"], r["n2"]) == (5, 0, 0, 1)
    assert abs(r["tau_b"] - 0.912870929175) < 1e-9


def test_tau_b_reversal_is_minus_one():
    r = R.kendall_tau([1, 2, 3, 4], [4, 3, 2, 1])
    assert (r["concordant"], r["discordant"]) == (0, 6)
    assert r["tau_b"] == -1.0


def test_tau_b_identity_is_exactly_one():
    assert R.kendall_tau([1, 2, 3, 4], [1, 2, 3, 4])["tau_b"] == 1.0


def test_tau_b_all_tied_is_undefined_not_zero():
    """An all-tied vector has denominator 0. It must be None, never 0 or 1."""
    r = R.kendall_tau([1, 1, 1, 1], [1, 2, 3, 4])
    assert r["n1"] == 6 and r["n2"] == 0
    assert r["tau_b"] is None
    assert r["tau_a"] == 0.0


def test_tau_b_tie_correction_reaches_one_where_tau_a_cannot():
    """Identical tie structure: tau-b is 1.0, tau-a is capped at 2/3."""
    r = R.kendall_tau([1, 1, 2, 2], [1, 1, 2, 2])
    assert (r["n1"], r["n2"]) == (2, 2)
    assert r["tau_b"] == 1.0
    assert abs(r["tau_a"] - 2 / 3) < 1e-12


def test_tau_b_six_point_mixed_ties():
    r = R.kendall_tau([1, 2, 2, 4, 5, 5], [1, 3, 2, 4, 5, 4])
    assert (r["concordant"], r["discordant"], r["n1"], r["n2"]) == (12, 0, 2, 1)
    assert abs(r["tau_b"] - 0.889499179993) < 1e-9


def test_tau_b_two_point():
    r = R.kendall_tau([1, 2], [2, 1])
    assert (r["concordant"], r["discordant"]) == (0, 1)
    assert r["tau_b"] == -1.0


def test_tau_b_competition_rank_vector():
    r = R.kendall_tau([1, 2, 2, 4, 5], [1, 2, 3, 4, 5])
    assert abs(r["tau_b"] - 0.948683298051) < 1e-9


def test_tau_b_stays_in_range_on_random_vectors():
    import random

    rng = random.Random(11)
    for _ in range(200):
        n = rng.randint(2, 9)
        x = [rng.randint(1, 4) for _ in range(n)]
        y = [rng.randint(1, 4) for _ in range(n)]
        tb = R.kendall_tau(x, y)["tau_b"]
        assert tb is None or -1.0 - 1e-12 <= tb <= 1.0 + 1e-12, (x, y, tb)


def test_scipy_crosscheck():
    try:
        from scipy.stats import kendalltau
    except ImportError:  # pragma: no cover - optional dependency
        return
    cases = [
        ([1, 2, 3, 4, 5], [1, 2, 3, 5, 4]),
        ([1, 2, 2, 4], [1, 3, 2, 4]),
        ([1, 2, 3, 4], [1, 1, 3, 4]),
        ([1, 2, 3, 4], [4, 3, 2, 1]),
        ([1, 1, 2, 2], [1, 1, 2, 2]),
        ([1, 2, 2, 4, 5, 5], [1, 3, 2, 4, 5, 4]),
        ([1, 2, 2, 4, 5], [1, 2, 3, 4, 5]),
        ([3, 1, 4, 1, 5, 9, 2, 6], [2, 7, 1, 8, 2, 8, 1, 8]),
    ]
    for x, y in cases:
        mine = R.kendall_tau(x, y)["tau_b"]
        ref = float(kendalltau(x, y).statistic)
        assert abs(mine - ref) < 1e-12, (x, y, mine, ref)


# ---------------------------------------------------- competition ranks ----
def test_competition_ranks_descending_no_ties():
    assert R.competition_ranks([0.1, 0.9, 0.5], 12) == [3, 1, 2]


def test_competition_ranks_share_a_rank_on_ties():
    assert R.competition_ranks([0.9, 0.5, 0.5, 0.1], 12) == [1, 2, 2, 4]


def test_competition_ranks_respect_tie_digits():
    """Composites 1e-6 apart are distinct at 12 digits and tied at 3."""
    vals = [0.5000004, 0.5000000]
    assert R.competition_ranks(vals, 12) == [1, 2]
    assert R.competition_ranks(vals, 3) == [1, 1]


def test_competition_ranks_all_equal():
    assert R.competition_ranks([0.4, 0.4, 0.4], 12) == [1, 1, 1]


# ------------------------------------------------------------- simplex -----
def test_simplex_grid_count_k3_s10():
    pts = R.simplex_grid(3, 0.1)
    assert len(pts) == math.comb(10 + 3 - 1, 3 - 1) == 66


def test_simplex_grid_count_k2_s4():
    pts = R.simplex_grid(2, 0.25)
    assert len(pts) == math.comb(4 + 2 - 1, 2 - 1) == 5


def test_simplex_grid_count_k4_s2():
    assert len(R.simplex_grid(4, 0.5)) == math.comb(2 + 4 - 1, 4 - 1) == 10


def test_simplex_grid_points_are_valid_distributions():
    for k, step in ((3, 0.1), (2, 0.25), (4, 0.5), (5, 0.2)):
        for p in R.simplex_grid(k, step):
            assert len(p) == k
            assert all(w >= 0.0 for w in p)
            assert abs(math.fsum(p) - 1.0) < 1e-12


def test_simplex_grid_contains_uniform_when_on_lattice():
    """k=2, step=0.25 -> the uniform vector (0.5, 0.5) is a lattice point."""
    pts = R.simplex_grid(2, 0.25)
    assert any(all(abs(a - 0.5) < 1e-12 for a in p) for p in pts)


def test_simplex_grid_rejects_step_not_dividing_one():
    for bad in (0.3, 0.07, 1.5, 0.0, -0.1):
        expect_bad_input(R.simplex_grid, 3, bad)


def test_simplex_grid_single_objective_is_the_unit_vertex():
    """k=1 is legitimate: the 1-simplex is the single point [1.0]."""
    pts = R.simplex_grid(1, 0.5)
    assert len(pts) == 1 and pts[0] == [1.0]


def test_dirichlet_draws_are_seeded_and_valid():
    a = R.dirichlet_draws(3, 30.0, 50, 7)
    b = R.dirichlet_draws(3, 30.0, 50, 7)
    c = R.dirichlet_draws(3, 30.0, 50, 8)
    assert a == b
    assert a != c
    for p in a:
        assert all(w >= 0.0 for w in p)
        assert abs(math.fsum(p) - 1.0) < 1e-12


def test_dirichlet_concentration_moves_mass_toward_centre():
    tight = R.dirichlet_draws(3, 300.0, 400, 3)
    loose = R.dirichlet_draws(3, 0.3, 400, 3)
    spread_t = sum(max(p) - min(p) for p in tight) / len(tight)
    spread_l = sum(max(p) - min(p) for p in loose) / len(loose)
    assert spread_t < spread_l


def test_dirichlet_rejects_bad_flags():
    expect_bad_input(R.dirichlet_draws, 3, 0.0, 10, 1)
    expect_bad_input(R.dirichlet_draws, 3, 1.0, 0, 1)


# ------------------------------------------------------------- weights -----
def test_parse_weights_default_is_uniform():
    assert R.parse_weights(None, 4) == [0.25] * 4


def test_parse_weights_normalises():
    w = R.parse_weights("2,2,4", 3)
    assert w == [0.25, 0.25, 0.5]
    assert abs(math.fsum(w) - 1.0) < 1e-12


def test_parse_weights_rejects_wrong_arity():
    expect_bad_input(R.parse_weights, "1,2", 3)


def test_parse_weights_rejects_negative_and_zero_sum():
    expect_bad_input(R.parse_weights, "1,-1,2", 3)
    expect_bad_input(R.parse_weights, "0,0,0", 3)


def test_parse_weights_rejects_non_numeric():
    expect_bad_input(R.parse_weights, "1,x,2", 3)


def test_scale_law_constant_multiple_is_inert():
    """L3: 1,1,1 and 5,5,5 must give byte-identical results."""
    pts = R.simplex_grid(3, 0.25)
    a, _ = run(BALANCED, baseline="1,1,1", points=pts)
    b, _ = run(BALANCED, baseline="5,5,5", points=pts)
    assert a["baseline_composites"] == b["baseline_composites"]
    assert a["baseline_ranks"] == b["baseline_ranks"]
    assert a["flip_count"] == b["flip_count"]
    assert [p["tau_b"] for p in a["points"]] == [p["tau_b"] for p in b["points"]]


# ------------------------------------------------------------ contract -----
def test_parse_input_accepts_wrapper_keys():
    for key in ("rows", "items", "records", "results", "models"):
        payload = {"objectives": {"accuracy": "higher"},
                   key: [{"model": "a", "accuracy": 1}, {"model": "b", "accuracy": 2}]}
        parsed = R.parse_input(payload, [])
        assert len(parsed["rows"]) == 2, key


def test_parse_input_accepts_bare_list_with_flags():
    payload = [{"name": "a", "acc": 1, "cost": 2}, {"name": "b", "acc": 2, "cost": 1}]
    parsed = R.parse_input(payload, ["acc:higher", "cost:lower"])
    assert [n for n, _ in parsed["objectives"]] == ["acc", "cost"]
    assert parsed["rows"][0][0] == "a"


def test_parse_input_direction_aliases():
    for raw, want in (("max", "higher"), ("MAXIMIZE", "higher"), ("up", "higher"),
                      ("min", "lower"), ("Down", "lower"), ("-", "lower")):
        parsed = R.parse_input(
            {"objectives": {"x": raw},
             "rows": [{"model": "a", "x": 1}, {"model": "b", "x": 2}]}, [])
        assert parsed["objectives"][0][1] == want, raw


def test_parse_input_direction_object_form():
    parsed = R.parse_input(
        {"objectives": {"x": {"direction": "lower"}},
         "rows": [{"model": "a", "x": 1}, {"model": "b", "x": 2}]}, [])
    assert parsed["objectives"][0][1] == "lower"


def test_parse_input_rejects_single_model():
    expect_bad_input(R.parse_input,
                     {"objectives": {"x": "higher"}, "rows": [{"model": "a", "x": 1}]}, [])


def test_parse_input_rejects_duplicate_models():
    expect_bad_input(
        R.parse_input,
        {"objectives": {"x": "higher"},
         "rows": [{"model": "a", "x": 1}, {"model": "a", "x": 2}]}, [])


def test_parse_input_rejects_missing_objective_cell():
    expect_bad_input(
        R.parse_input,
        {"objectives": {"x": "higher", "y": "higher"},
         "rows": [{"model": "a", "x": 1}, {"model": "b", "y": 2}]}, [])


def test_parse_input_rejects_non_numeric_and_non_finite():
    expect_bad_input(
        R.parse_input,
        {"objectives": {"x": "higher"},
         "rows": [{"model": "a", "x": "high"}, {"model": "b", "x": 2}]}, [])
    expect_bad_input(
        R.parse_input,
        {"objectives": {"x": "higher"},
         "rows": [{"model": "a", "x": True}, {"model": "b", "x": 2}]}, [])
    expect_bad_input(
        R.parse_input,
        {"objectives": {"x": "higher"},
         "rows": [{"model": "a", "x": 1}, {"model": "b", "x": float("nan")}]}, [])


def test_parse_input_rejects_blank_model_name():
    expect_bad_input(
        R.parse_input,
        {"objectives": {"x": "higher"},
         "rows": [{"model": "  ", "x": 1}, {"model": "b", "x": 2}]}, [])


def test_parse_input_rejects_unknown_direction():
    expect_bad_input(
        R.parse_input,
        {"objectives": {"x": "sideways"},
         "rows": [{"model": "a", "x": 1}, {"model": "b", "x": 2}]}, [])


def test_parse_input_rejects_no_objectives():
    expect_bad_input(R.parse_input, [{"model": "a"}, {"model": "b"}], [])


# ------------------------------------------------------------- laws --------
def test_direction_law_inverts_the_column():
    """L2: with one objective, flipping direction swaps who ranks first."""
    hi, _ = run({"objectives": {"x": "higher"},
                 "rows": [{"model": "a", "x": 1}, {"model": "b", "x": 2}]})
    lo, _ = run({"objectives": {"x": "lower"},
                 "rows": [{"model": "a", "x": 1}, {"model": "b", "x": 2}]})
    assert hi["baseline_ranks"] == [2, 1]
    assert lo["baseline_ranks"] == [1, 2]
    assert hi["objectives"][0]["direction"] == "higher"
    assert lo["objectives"][0]["direction"] == "lower"


def test_zero_weight_law_objective_cannot_move_composite():
    """L4: with weights 1,0,0 only objective 0 contributes, but all 3 are listed."""
    res, _ = run(BALANCED, baseline="1,0,0")
    assert [m["objective"] for m in res["objectives"]] == ["accuracy", "cost_usd", "latency_s"]
    norm, _ = R.normalise_columns(
        [(m["objective"], m["direction"]) for m in res["objectives"]],
        [(m, v) for m, v in zip(res["models"], res["raw_values"])],
    )
    expected = [row[0] for row in norm]
    assert res["baseline_composites"] == expected
    assert res["baseline_ranks"] == R.competition_ranks(expected, 12)


def test_constant_column_law_normalises_to_zero():
    """L5: a constant column has no spread, so it cannot penalise anyone."""
    res, _ = run(CONSTANT)
    meta = {m["objective"]: m for m in res["objectives"]}
    assert meta["build_id"]["constant"] is True
    assert meta["build_id"]["spread"] == 0.0
    assert meta["accuracy"]["constant"] is False
    norm, _ = R.normalise_columns(
        [(m["objective"], m["direction"]) for m in res["objectives"]],
        [(m, v) for m, v in zip(res["models"], res["raw_values"])],
    )
    assert all(row[1] == 0.0 for row in norm)


def test_constant_column_cannot_change_ranks():
    """L5 consequence: the composite is exactly w_acc * acc_norm.

    The constant column contributes 0 at every weight vector, so the ranking
    equals the accuracy-only ranking whenever w_acc > 0, and is all-tied
    (undefined tau) at the vertex where accuracy carries no weight at all.
    """
    pts = [[0.5, 0.5], [1.0, 0.0], [0.0, 1.0]]
    with_const, points = run(CONSTANT, points=pts)
    only_acc, _ = run(
        {"objectives": {"accuracy": "higher"},
         "rows": [{"model": r["model"], "accuracy": r["accuracy"]} for r in CONSTANT["rows"]]},
        points=[[1.0]],
    )
    acc_ranks = only_acc["baseline_ranks"]
    assert with_const["baseline_ranks"] == acc_ranks
    by_w = {tuple(round(w, 9) for w in p["weights"]): p for p in with_const["points"]}
    assert by_w[(0.5, 0.5)]["ranks"] == acc_ranks
    assert by_w[(1.0, 0.0)]["ranks"] == acc_ranks
    # w_acc == 0: every composite is 0.0, so everyone ties at rank 1.
    assert by_w[(0.0, 1.0)]["ranks"] == [1, 1, 1]
    assert by_w[(0.0, 1.0)]["tau_b"] is None
    # And no composite anywhere picks up a contribution from the constant column.
    for p in with_const["points"]:
        w_acc = p["weights"][0]
        for i, comp in enumerate(p["composites"]):
            expected = w_acc * (CONSTANT["rows"][i]["accuracy"] - 0.7) / 0.2
            assert abs(comp - expected) < 1e-12, (p["weights"], i, comp, expected)
    assert len(points) == 3


def test_tie_law_credits_every_rank1_model():
    """L6: alpha and bravo are identical, so a rank-1 set must name both."""
    res, _ = run(TIED, baseline="1,0")
    assert res["baseline_ranks"][0] == res["baseline_ranks"][1] == 1
    assert res["baseline_top1"] == ["alpha", "bravo"]
    by_model = {r["model"]: r for r in res["per_model"]}
    assert by_model["alpha"]["top1_share"] == by_model["bravo"]["top1_share"] == 1.0
    assert by_model["alpha"]["best_rank"] == by_model["alpha"]["worst_rank"] == 1


def test_tie_law_top1_shares_can_exceed_one_in_total():
    """Set-crediting means the per-model shares need not sum to 1."""
    res, _ = run(TIED, baseline="1,0")
    total = sum(r["top1_share"] for r in res["per_model"])
    assert total > 1.0
    assert abs(sum(e["share"] for e in res["top1_sets"]) - 1.0) < 1e-12


def test_tie_law_flip_needs_a_different_set_not_a_different_member():
    """A tie that grows the rank-1 set IS a flip; the same set is not."""
    pts = R.simplex_grid(2, 0.5)
    res, _ = run(TIED, baseline="1,0", points=pts)
    base = set(res["baseline_top1"])
    for p in res["points"]:
        assert p["flip"] == (set(p["top1"]) != base)


def test_identity_law_baseline_point_is_always_evaluated():
    """L9: a uniform baseline is off-lattice for k=3, step=0.1, but must appear."""
    parsed = R.parse_input(BALANCED, [])
    k = len(parsed["objectives"])
    base = R.parse_weights(None, k)
    pts = [R.normalise_weights(p) for p in R.simplex_grid(k, 0.1)]
    assert not any(all(abs(a - b) <= 1e-9 for a, b in zip(p, base)) for p in pts)
    pts.append(list(base))
    res = R.sweep(parsed["objectives"], parsed["rows"], base, pts, 12, 3)
    assert res["n_points"] == 67
    idx = R._find_identity_point(res, pts)
    assert idx is not None
    assert res["points"][idx]["tau_b"] == 1.0
    assert res["points"][idx]["flip"] is False


def test_identity_law_baseline_point_ranks_are_baseline_ranks():
    res, pts = run(BALANCED, baseline="2,1,1", points=[[2, 1, 1], [1, 0, 0], [0, 1, 0]])
    idx = R._find_identity_point(res, pts)
    assert res["points"][idx]["ranks"] == res["baseline_ranks"]


def test_degenerate_law_all_tied_ranks_give_undefined_tau():
    """L7: identical rows -> all composites equal -> tau-b undefined everywhere."""
    res, _ = run(DEGENERATE)
    assert res["baseline_ranks"] == [1, 1]
    assert res["tau"]["n_degenerate"] == res["n_points"]
    assert res["tau"]["n_defined"] == 0
    assert res["tau"]["min"] is None and res["tau"]["mean"] is None and res["tau"]["median"] is None
    assert all(p["tau_b"] is None for p in res["points"])


def test_degenerate_point_still_counts_as_a_flip_when_top1_changes():
    payload = {
        "objectives": {"a": "higher", "b": "higher"},
        "rows": [
            {"model": "x", "a": 1.0, "b": 0.0},
            {"model": "y", "a": 1.0, "b": 0.0},
            {"model": "z", "a": 0.0, "b": 1.0},
        ],
    }
    res, _ = run(payload, baseline="1,0", points=[[1, 0], [0, 1]])
    assert res["points"][0]["top1"] == ["x", "y"]
    assert res["points"][1]["top1"] == ["z"]
    assert res["points"][0]["flip"] is False
    assert res["points"][1]["flip"] is True
    assert res["flip_count"] == 1


def test_flip_rate_and_top1_sets_agree():
    res, _ = run(BALANCED, points=R.simplex_grid(3, 0.1))
    assert res["flip_count"] == sum(1 for p in res["points"] if p["flip"])
    assert abs(res["flip_rate"] - res["flip_count"] / res["n_points"]) < 1e-15
    assert sum(e["count"] for e in res["top1_sets"]) == res["n_points"]
    assert abs(sum(e["share"] for e in res["top1_sets"]) - 1.0) < 1e-12


def test_flip_count_equals_number_of_non_baseline_top1_sets():
    res, _ = run(BALANCED, points=R.simplex_grid(3, 0.1))
    base = tuple(res["baseline_top1"])
    others = sum(e["count"] for e in res["top1_sets"] if tuple(e["top1"]) != base)
    assert others == res["flip_count"]


def test_best_and_worst_rank_bracket_the_baseline():
    res, _ = run(BALANCED, points=R.simplex_grid(3, 0.1))
    for row in res["per_model"]:
        assert 1 <= row["best_rank"] <= row["baseline_rank"] <= row["worst_rank"] <= res["n_models"]
        assert row["rank_range"] == row["worst_rank"] - row["best_rank"]


def test_best_rank_is_one_for_some_model_at_a_vertex():
    """At each simplex vertex one objective decides, so someone must be rank 1."""
    res, _ = run(BALANCED, points=[[1, 0, 0], [0, 1, 0], [0, 0, 1]])
    assert all(1 in p["ranks"] for p in res["points"])
    assert min(r["best_rank"] for r in res["per_model"]) == 1


def test_topk_share_is_at_least_top1_share():
    res, _ = run(BALANCED, points=R.simplex_grid(3, 0.1), top_k=2)
    for row in res["per_model"]:
        assert row["topk_share"] >= row["top1_share"]


def test_topk_is_clamped_to_model_count():
    res, _ = run(BALANCED, points=[[1 / 3] * 3], top_k=99)
    assert res["top_k"] == res["n_models"]
    assert all(r["topk_share"] == 1.0 for r in res["per_model"])


def test_single_objective_sweep_never_moves_the_ranking():
    """One objective: every weight vector is the same point, so tau is 1.0."""
    payload = {"objectives": {"accuracy": "higher"},
               "rows": [{"model": "a", "accuracy": 0.9},
                        {"model": "b", "accuracy": 0.8},
                        {"model": "c", "accuracy": 0.7}]}
    res, _ = run(payload, points=[[1.0], [1.0]])
    assert all(p["tau_b"] == 1.0 for p in res["points"])
    assert res["flip_count"] == 0
    assert all(r["rank_range"] == 0 for r in res["per_model"])


def test_perfect_anticorrelation_fixture_gives_minus_one():
    payload = {"objectives": {"a": "higher", "b": "higher"},
               "rows": [{"model": "m1", "a": 1.0, "b": 0.0},
                        {"model": "m2", "a": 0.5, "b": 0.5},
                        {"model": "m3", "a": 0.0, "b": 1.0}]}
    res, _ = run(payload, baseline="1,0", points=[[1, 0], [0, 1]])
    assert res["points"][0]["tau_b"] == 1.0
    assert res["points"][1]["tau_b"] == -1.0
    assert res["flip_count"] == 1
    assert res["tau"]["min"] == -1.0


def test_raw_values_round_trip_for_the_audit():
    res, _ = run(BALANCED)
    assert len(res["raw_values"]) == res["n_models"]
    assert res["raw_values"][0] == [0.90, 12.0, 1.8]


# ------------------------------------------------------- model audit -------
def test_model_audit_clean_on_every_fixture():
    for payload in (BALANCED, TIED, CONSTANT, DEGENERATE):
        for pts in (None, R.simplex_grid(len(payload["objectives"]), 0.25)):
            res, points = run(payload, points=pts)
            assert R.audit_model(res, points) == [], payload["objectives"]


def test_model_audit_clean_on_dirichlet_sweep():
    res, points = run(BALANCED, points=R.dirichlet_draws(3, 30.0, 120, 5))
    assert R.audit_model(res, points) == []


def test_model_audit_catches_corrupted_tau():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    res["points"][0]["tau_b"] = 0.123456
    findings = R.audit_model(res, points)
    assert any("tau_b does not recompute" in f for f in findings), findings


def test_model_audit_catches_corrupted_ranks():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    res["points"][2]["ranks"] = list(reversed(res["points"][2]["ranks"]))
    findings = R.audit_model(res, points)
    assert any("ranks do not recompute" in f for f in findings), findings


def test_model_audit_catches_corrupted_composites():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    res["points"][1]["composites"][0] += 0.01
    findings = R.audit_model(res, points)
    assert any("composites do not recompute" in f for f in findings), findings


def test_model_audit_catches_corrupted_flip_flag():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    res["points"][0]["flip"] = not res["points"][0]["flip"]
    findings = R.audit_model(res, points)
    assert any("flip flag does not recompute" in f for f in findings), findings


def test_model_audit_catches_corrupted_top1_set():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    res["points"][0]["top1"] = ["nobody"]
    findings = R.audit_model(res, points)
    assert any("top1 set does not recompute" in f for f in findings), findings


def test_model_audit_catches_corrupted_share():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    res["per_model"][0]["top1_share"] = 0.999
    findings = R.audit_model(res, points)
    assert any("top1_share does not recompute" in f for f in findings), findings


def test_model_audit_catches_corrupted_best_worst_rank():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    res["per_model"][0]["worst_rank"] = 1
    findings = R.audit_model(res, points)
    assert any("best/worst rank does not recompute" in f for f in findings), findings


def test_model_audit_catches_corrupted_flip_rate():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    res["flip_rate"] = 0.0
    findings = R.audit_model(res, points)
    assert any("flip_rate does not recompute" in f for f in findings), findings


def test_model_audit_catches_corrupted_degenerate_count():
    res, points = run(DEGENERATE)
    res["tau"]["n_degenerate"] = 0
    findings = R.audit_model(res, points)
    assert any("degenerate count does not recompute" in f for f in findings), findings


def test_model_audit_catches_corrupted_baseline_ranks():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    res["baseline_ranks"] = [1] * res["n_models"]
    findings = R.audit_model(res, points)
    assert any("baseline ranks do not recompute" in f for f in findings), findings


def test_model_audit_catches_corrupted_baseline_composites():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    res["baseline_composites"][0] += 0.05
    findings = R.audit_model(res, points)
    assert any("baseline composites do not recompute" in f for f in findings), findings


def test_model_audit_catches_missing_identity_point():
    """L9: dropping the baseline point must be a finding, not a silent pass.

    ``run()`` appends the baseline, so the sweep is built by hand here with a
    baseline that is genuinely absent from the point list.
    """
    parsed = R.parse_input(BALANCED, [])
    base = R.parse_weights("2,1,1", 3)
    pts = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]
    res = R.sweep(parsed["objectives"], parsed["rows"], base, pts, 12, 3)
    assert R._find_identity_point(res, pts) is None
    findings = R.audit_model(res, pts)
    assert any("absent from the sweep (L9)" in f for f in findings), findings


def test_model_audit_catches_point_count_mismatch():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    findings = R.audit_model(res, points[:-1])
    assert any("!= weight_points" in f for f in findings), findings


def test_model_audit_catches_unnormalised_weights():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    bad_points = [list(p) for p in points]
    bad_points[0] = [0.5, 0.5, 0.5]
    findings = R.audit_model(res, bad_points)
    assert any("weights sum to" in f for f in findings), findings


def test_model_audit_catches_negative_weight():
    res, points = run(BALANCED, points=R.simplex_grid(3, 0.25))
    bad_points = [list(p) for p in points]
    bad_points[0] = [1.2, -0.2, 0.0]
    findings = R.audit_model(res, bad_points)
    assert any("negative weight" in f for f in findings), findings


def test_model_audit_raises_on_misaligned_raw_values():
    res, points = run(BALANCED)
    res["raw_values"] = res["raw_values"][:-1]
    try:
        R.audit_model(res, points)
    except R.Violation as exc:
        assert "raw_values" in str(exc)
        return
    raise AssertionError("audit_model accepted misaligned raw_values")


# ---------------------------------------------------------- svg audit ------
def _svg_for(payload=BALANCED, points=None, **kw):
    res, pts = run(payload, points=points)
    return R.render_svg(res, "test title"), res, pts


def test_svg_audit_clean():
    svg, res, _ = _svg_for()
    assert R.audit_svg(svg, res) == []


def test_svg_audit_clean_on_tied_and_degenerate_fixtures():
    for payload in (TIED, CONSTANT, DEGENERATE):
        svg, res, _ = _svg_for(payload)
        assert R.audit_svg(svg, res) == [], payload["objectives"]


def test_svg_audit_catches_script():
    svg, res, _ = _svg_for()
    poisoned = svg.replace("</svg>", "<script>alert(1)</script></svg>")
    findings = R.audit_svg(poisoned, res)
    assert any("<script>" in f for f in findings), findings


def test_svg_audit_catches_non_finite_attribute():
    svg, res, _ = _svg_for()
    poisoned = svg.replace('r="6"', 'r="NaN"', 1)
    findings = R.audit_svg(poisoned, res)
    assert any("non-finite" in f for f in findings), findings


def test_svg_audit_catches_empty_text():
    svg, res, _ = _svg_for()
    poisoned = svg.replace(">rank<", "><", 1)
    findings = R.audit_svg(poisoned, res)
    assert any("empty <text>" in f for f in findings), findings


def test_svg_audit_catches_dropped_circle():
    svg, res, _ = _svg_for()
    idx = svg.index("<circle")
    end = svg.index("/>", idx) + 2
    findings = R.audit_svg(svg[:idx] + svg[end:], res)
    assert any("circle count" in f for f in findings), findings


def test_svg_audit_catches_dropped_rect():
    svg, res, _ = _svg_for()
    idx = svg.index("<rect", svg.index("<rect") + 1)
    end = svg.index("/>", idx) + 2
    findings = R.audit_svg(svg[:idx] + svg[end:], res)
    assert any("rect count" in f for f in findings), findings


def test_svg_audit_catches_dropped_text():
    svg, res, _ = _svg_for()
    idx = svg.index("<text")
    end = svg.index("</text>", idx) + len("</text>")
    findings = R.audit_svg(svg[:idx] + svg[end:], res)
    assert any("text count" in f for f in findings), findings


def test_svg_audit_catches_text_escaping_the_viewbox():
    svg, res, _ = _svg_for()
    poisoned = svg.replace('x="24"', 'x="4000"', 1)
    findings = R.audit_svg(poisoned, res)
    assert any("escapes viewBox" in f for f in findings), findings


def test_svg_audit_catches_low_contrast_palette():
    svg, res, _ = _svg_for()
    original = R.MUTED_FG
    try:
        R.MUTED_FG = "#1b2028"  # nearly the background
        findings = R.audit_svg(svg, res)
    finally:
        R.MUTED_FG = original
    assert any("muted contrast" in f for f in findings), findings


def test_svg_audit_catches_unparseable_svg():
    _, res, _ = _svg_for()
    findings = R.audit_svg("<svg><text>oops</svg>", res)
    assert any("does not parse" in f for f in findings), findings


def test_svg_parser_localises_namespaced_tags():
    """The audit must count namespaced ET tags; a bare-name compare is dead code."""
    dom = R.parse_svg(
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
        '<rect x="0" y="0" width="1" height="1"/>'
        '<circle cx="1" cy="1" r="1"/>'
        '<text x="1" y="1" font-size="10">hi</text></svg>'
    )
    assert dom["rects"] == 1 and dom["circles"] == 1 and len(dom["texts"]) == 1


def test_svg_declared_palette_meets_contrast_floors():
    for fg, floor in ((R.TEXT_FG, 4.5), (R.MUTED_FG, 4.5), (R.ALERT_FG, 4.5),
                      (R.BAR_FG, 3.0), (R.DOT_FG, 3.0)):
        assert R._contrast(fg, R.BG) >= floor, (fg, R._contrast(fg, R.BG))


def test_svg_contrast_helper_known_values():
    assert abs(R._contrast("#ffffff", "#000000") - 21.0) < 1e-9
    assert abs(R._contrast("#000000", "#000000") - 1.0) < 1e-12


def test_svg_escapes_markup_in_model_names():
    res, _ = run({"objectives": {"x": "higher"},
                  "rows": [{"model": "<b>&amp;</b>", "x": 1},
                           {"model": "plain", "x": 2}]})
    svg = R.render_svg(res, "t")
    assert "<b>" not in svg
    assert "&lt;b&gt;" in svg


def test_svg_long_model_name_is_clipped_not_overflowing():
    long_name = "m" * 200
    res, _ = run({"objectives": {"x": "higher"},
                  "rows": [{"model": long_name, "x": 1}, {"model": "b", "x": 2}]})
    svg = R.render_svg(res, "t")
    assert long_name not in svg
    assert R.audit_svg(svg, res) == []


# --------------------------------------------------------------- CLI -------
def _cli(args, payload=BALANCED):
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "in.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        proc = subprocess.run(
            [sys.executable, TOOL_PATH, path] + args,
            capture_output=True, text=True, timeout=120,
        )
    return proc


def test_cli_clean_exit_zero():
    proc = _cli(["--grid-step", "0.25", "--check"])
    assert proc.returncode == 0, proc.stderr
    assert "rank-stability-sweep/v1" in proc.stdout


def test_cli_json_envelope_is_pure_stdout():
    proc = _cli(["--grid-step", "0.25", "--json"])
    assert proc.returncode == 0, proc.stderr
    doc = json.loads(proc.stdout)
    assert doc["schema"] == "rank-stability-sweep/v1"
    assert doc["n_models"] == 5
    assert len(doc["points"]) == doc["n_points"]


def test_cli_diagnostics_go_to_stderr_only():
    proc = _cli(["--grid-step", "0.25", "--alert-rank-range", "0"])
    assert proc.returncode == 0
    assert "rss:alert" in proc.stderr
    assert "rss:alert" not in proc.stdout


def test_cli_markdown_mode():
    proc = _cli(["--grid-step", "0.25", "--markdown"])
    assert proc.returncode == 0
    assert "| model | base rank |" in proc.stdout
    assert "| rank-1 set |" in proc.stdout


def test_cli_quiet_prints_nothing():
    proc = _cli(["--grid-step", "0.25", "--quiet"])
    assert proc.returncode == 0
    assert proc.stdout == ""


def test_cli_min_tau_gate_trips_exit_three():
    proc = _cli(["--grid-step", "0.1", "--min-tau", "0.99", "--quiet"])
    assert proc.returncode == 3, proc.stderr
    assert "rss:gate" in proc.stderr


def test_cli_min_tau_gate_passes_when_robust():
    payload = {"objectives": {"x": "higher"},
               "rows": [{"model": "a", "x": 0.9}, {"model": "b", "x": 0.1}]}
    proc = _cli(["--min-tau", "0.99", "--quiet"], payload=payload)
    assert proc.returncode == 0, proc.stderr


def test_cli_max_flip_rate_gate_trips_exit_three():
    proc = _cli(["--grid-step", "0.1", "--max-flip-rate", "0.0", "--quiet"])
    assert proc.returncode == 3, proc.stderr
    assert "flip rate" in proc.stderr


def test_cli_degenerate_point_fails_min_tau_gate():
    """L10: an undefined rank correlation is not a pass."""
    proc = _cli(["--min-tau", "0.0", "--quiet"], payload=DEGENERATE)
    assert proc.returncode == 3, proc.stderr
    assert "undefined" in proc.stderr


def test_cli_bad_input_exit_two():
    proc = _cli([], payload={"objectives": {"x": "higher"},
                             "rows": [{"model": "only", "x": 1}]})
    assert proc.returncode == 2
    assert "rss:input" in proc.stderr


def test_cli_missing_file_exit_two():
    proc = subprocess.run([sys.executable, TOOL_PATH, "/nonexistent/rss.json"],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode != 0


def test_cli_bad_grid_step_exit_two():
    proc = _cli(["--grid-step", "0.3"])
    assert proc.returncode == 2
    assert "rss:input" in proc.stderr


def test_cli_bad_tie_digits_exit_two():
    proc = _cli(["--tie-digits", "0"])
    assert proc.returncode == 2


def test_cli_bad_top_k_exit_two():
    proc = _cli(["--top-k", "0"])
    assert proc.returncode == 2


def test_cli_svg_and_check_exit_zero():
    with tempfile.TemporaryDirectory() as td:
        inp = os.path.join(td, "in.json")
        out = os.path.join(td, "chart.svg")
        with open(inp, "w", encoding="utf-8") as fh:
            json.dump(BALANCED, fh)
        proc = subprocess.run(
            [sys.executable, TOOL_PATH, inp, "--grid-step", "0.25",
             "--svg", out, "--check", "--quiet"],
            capture_output=True, text=True, timeout=120,
        )
        assert proc.returncode == 0, proc.stderr
        assert os.path.getsize(out) > 1000
        with open(out, encoding="utf-8") as fh:
            assert fh.read().startswith("<svg")


def test_cli_audit_violation_exit_one():
    """A corrupted sweep result must reach exit 1 through main()."""
    original = R.sweep

    def corrupted(*args, **kwargs):
        res = original(*args, **kwargs)
        res["flip_rate"] = 0.0
        res["per_model"][0]["top1_share"] = 0.5
        return res

    with tempfile.TemporaryDirectory() as td:
        inp = os.path.join(td, "in.json")
        with open(inp, "w", encoding="utf-8") as fh:
            json.dump(BALANCED, fh)
        R.sweep = corrupted
        try:
            rc = R.main([inp, "--grid-step", "0.25", "--check", "--quiet"])
        finally:
            R.sweep = original
    assert rc == 1


def test_cli_svg_audit_violation_exit_one():
    original = R.render_svg

    def poisoned(result, title):
        return original(result, title).replace("</svg>", "<script>x</script></svg>")

    with tempfile.TemporaryDirectory() as td:
        inp = os.path.join(td, "in.json")
        out = os.path.join(td, "chart.svg")
        with open(inp, "w", encoding="utf-8") as fh:
            json.dump(BALANCED, fh)
        R.render_svg = poisoned
        try:
            rc = R.main([inp, "--grid-step", "0.25", "--svg", out,
                         "--check", "--quiet"])
        finally:
            R.render_svg = original
    assert rc == 1


def test_cli_stdin_input():
    proc = subprocess.run(
        [sys.executable, TOOL_PATH, "-", "--grid-step", "0.5", "--quiet"],
        input=json.dumps(BALANCED), capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stderr


def test_cli_dirichlet_sweep_clean():
    proc = _cli(["--sweep", "dirichlet", "--dirichlet-draws", "80",
                 "--seed", "3", "--check", "--quiet"])
    assert proc.returncode == 0, proc.stderr


def test_cli_dirichlet_is_deterministic_for_a_seed():
    a = _cli(["--sweep", "dirichlet", "--dirichlet-draws", "40", "--seed", "9", "--json"])
    b = _cli(["--sweep", "dirichlet", "--dirichlet-draws", "40", "--seed", "9", "--json"])
    assert a.stdout == b.stdout


def test_cli_baseline_off_lattice_still_reports_identity():
    proc = _cli(["--grid-step", "0.5", "--weights", "0.7,0.2,0.1", "--check", "--json"])
    assert proc.returncode == 0, proc.stderr
    doc = json.loads(proc.stdout)
    base = doc["baseline_weights"]
    hits = [p for p in doc["points"]
            if all(abs(a - b) <= 1e-9 for a, b in zip(p["weights"], base))]
    assert len(hits) == 1
    assert hits[0]["tau_b"] == 1.0
    assert hits[0]["flip"] is False


def test_cli_objective_flags_on_bare_list():
    payload = [{"name": "a", "acc": 0.9, "cost": 5}, {"name": "b", "acc": 0.5, "cost": 1}]
    proc = _cli(["--objective", "acc:higher", "--objective", "cost:lower",
                 "--grid-step", "0.5", "--check", "--quiet"], payload=payload)
    assert proc.returncode == 0, proc.stderr


# ------------------------------------------------------------- runner ------
def _main() -> int:
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    failed = []
    for name, fn in tests:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - a pin runner reports everything
            failed.append((name, exc))
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - len(failed)} passed, {len(failed)} failed, {len(tests)} total")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(_main())
