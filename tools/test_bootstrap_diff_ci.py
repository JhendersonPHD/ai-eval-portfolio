#!/usr/bin/env python3
"""Tests for tools/bootstrap_diff_ci.py (laws L1-L10 + CLI rc matrix)."""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bootstrap_diff_ci as bd  # noqa: E402

TOOL = str(Path(__file__).resolve().parent / "bootstrap_diff_ci.py")


# ------------------------------------------------------------------ helpers

def write(path: Path, text: str) -> str:
    path.write_text(text, encoding="utf-8")
    return str(path)


def paired_rows(n=12, effect=0.25, slices=3, seed=3):
    return bd.generate_rows(n, slices, seed, effect=effect, noise=0.05)


def pairs_from_rows(rows):
    return [(r["id"], r["a_score"], r["b_score"], r["task"], r["task"])
            for r in rows]


def run_json(argv):
    proc = subprocess.run([sys.executable, TOOL, *argv], capture_output=True,
                          text=True, check=False)
    return proc


# ------------------------------------------------------------------ L5 rank

def test_percentile_bounds_nearest_rank():
    reps = [float(i) for i in range(100)]
    lo, hi = bd.percentile_bounds(reps, 0.95)
    # alpha/2 = 0.025 -> ceil(2.5)-1 = 2 ; (1-alpha/2) -> ceil(97.5)-1 = 97
    assert (lo, hi) == (2.0, 97.0)


def test_percentile_bounds_two_replicates():
    assert bd.percentile_bounds([0.0, 1.0], 0.95) == (0.0, 1.0)


def test_percentile_bounds_is_monotone_in_confidence():
    reps = [float(i) for i in range(1000)]
    narrow = bd.percentile_bounds(reps, 0.80)
    wide = bd.percentile_bounds(reps, 0.99)
    assert wide[0] <= narrow[0] and wide[1] >= narrow[1]


def test_percentile_bounds_contains_median_for_symmetric_sample():
    reps = [-1.0, -0.5, 0.0, 0.5, 1.0]
    lo, hi = bd.percentile_bounds(reps, 0.90)
    assert lo < 0.0 < hi


# ---------------------------------------------------------------- L8 holm

def test_holm_doctest_values():
    assert bd.holm_adjust({"a": 0.01, "b": 0.04, "c": 0.20}) == {
        "a": 0.03, "b": 0.08, "c": 0.2}


def test_holm_single_test_is_unchanged():
    assert bd.holm_adjust({"only": 0.04}) == {"only": 0.04}


def test_holm_empty_family():
    assert bd.holm_adjust({}) == {}


def test_holm_is_step_down_monotone():
    pvals = {"x": 0.001, "y": 0.02, "z": 0.5, "w": 0.9}
    adj = bd.holm_adjust(pvals)
    ordered = sorted(adj.values())
    assert ordered == sorted(ordered)
    assert adj["x"] <= adj["y"] <= adj["z"] <= adj["w"]


def test_holm_never_exceeds_one():
    adj = bd.holm_adjust({f"s{i}": 0.9 for i in range(10)})
    assert all(v <= 1.0 for v in adj.values())


def test_holm_never_below_raw_p():
    pvals = {"a": 0.01, "b": 0.03, "c": 0.07}
    adj = bd.holm_adjust(pvals)
    assert all(adj[k] >= pvals[k] for k in pvals)


def test_holm_tie_break_is_by_name():
    adj = bd.holm_adjust({"b": 0.02, "a": 0.02})
    assert adj["a"] == pytest.approx(0.04)
    assert adj["b"] == pytest.approx(0.04)


def test_holm_matches_brute_force_definition():
    pvals = {"a": 0.004, "b": 0.011, "c": 0.03, "d": 0.2}
    adj = bd.holm_adjust(pvals)
    for name, p in pvals.items():
        worse_or_equal = [q for q in pvals.values() if q <= p]
        expect = min(1.0, max((len(pvals) - j) * q
                              for j, q in enumerate(sorted(pvals.values()))
                              if q <= p))
        assert adj[name] == pytest.approx(expect)
        assert len(worse_or_equal) >= 1


def test_holm_all_significant_case():
    adj = bd.holm_adjust({"a": 0.001, "b": 0.002, "c": 0.003})
    assert all(v <= 0.05 for v in adj.values())


# ------------------------------------------------------------- L4/L5/L6 math

def test_mean_delta_equals_mean_of_differences():
    rows = paired_rows(20)
    pairs = pairs_from_rows(rows)
    res = bd.analyze(pairs, iters=50, permutations=50, seed=1)
    diffs = [b - a for _, a, b, _, _ in pairs]
    assert res["overall"]["mean_delta"] == pytest.approx(bd.mean(diffs))


def test_mean_delta_equals_difference_of_means():
    rows = paired_rows(20)
    pairs = pairs_from_rows(rows)
    res = bd.analyze(pairs, iters=50, permutations=50, seed=1)
    a_mean = bd.mean([a for _, a, _, _, _ in pairs])
    b_mean = bd.mean([b for _, _, b, _, _ in pairs])
    assert res["overall"]["mean_delta"] == pytest.approx(b_mean - a_mean)


def test_bootstrap_ci_brackets_the_observed_delta():
    pairs = pairs_from_rows(paired_rows(60, effect=0.2))
    res = bd.analyze(pairs, iters=400, permutations=100, seed=5)
    row = res["overall"]
    assert row["ci_low"] <= row["mean_delta"] <= row["ci_high"]


def test_bootstrap_se_positive_for_noisy_data():
    pairs = pairs_from_rows(paired_rows(40, effect=0.1, seed=11))
    res = bd.analyze(pairs, iters=200, permutations=50, seed=2)
    assert res["overall"]["se"] > 0.0


def test_constant_differences_give_zero_width_interval():
    pairs = [(f"i{i}", 0.0, 0.5, "s", "s") for i in range(10)]
    res = bd.analyze(pairs, iters=100, permutations=100, seed=1)
    row = res["overall"]
    assert row["ci_low"] == pytest.approx(0.5)
    assert row["ci_high"] == pytest.approx(0.5)
    assert row["ci_width"] == pytest.approx(0.0)
    assert row["se"] == pytest.approx(0.0)


def test_all_zero_differences_include_zero():
    pairs = [(f"i{i}", 1.0, 1.0, "s", "s") for i in range(8)]
    res = bd.analyze(pairs, iters=100, permutations=100, seed=1)
    row = res["overall"]
    assert row["mean_delta"] == pytest.approx(0.0)
    assert row["ci_excludes_zero"] is False
    assert row["n_ties"] == 8


def test_bootstrap_is_deterministic_for_a_seed():
    pairs = pairs_from_rows(paired_rows(30))
    a = bd.analyze(pairs, iters=120, permutations=120, seed=42)
    b = bd.analyze(pairs, iters=120, permutations=120, seed=42)
    assert a == b


def test_bootstrap_changes_with_the_seed():
    pairs = pairs_from_rows(paired_rows(30))
    a = bd.analyze(pairs, iters=120, permutations=120, seed=42)
    b = bd.analyze(pairs, iters=120, permutations=120, seed=43)
    assert a["overall"]["ci_low"] != b["overall"]["ci_low"]


def test_group_seed_is_order_independent():
    assert bd.group_seed(7, "boot:10:100", 0) == bd.group_seed(7, "boot:10:100", 0)
    assert bd.group_seed(7, "boot:10:100", 0) != bd.group_seed(7, "boot:11:100", 0)
    assert bd.group_seed(7, "boot:10:100", 0) != bd.group_seed(8, "boot:10:100", 0)


def test_slice_ci_independent_of_other_slices():
    """LAW 6: a slice's CI/p must not move when sibling slices are added.

    The Holm-adjusted value is family-dependent BY DEFINITION, so only the raw
    bootstrap and permutation quantities are compared here.
    """
    base = [(f"a{i}", 0.0, 0.2, "alpha", "alpha") for i in range(10)]
    extra = [(f"b{i}", 0.0, -0.3, "beta", "beta") for i in range(7)]
    solo = bd.analyze(base, iters=100, permutations=100, seed=9)["slices"][0]
    both = {r["group"]: r for r in bd.analyze(base + extra, iters=100,
                                              permutations=100, seed=9)["slices"]}
    keys = ("ci_low", "ci_high", "se", "p_value", "mean_delta", "sd_delta")
    assert {k: both["alpha"][k] for k in keys} == {k: solo[k] for k in keys}


def test_more_iterations_narrow_monte_carlo_noise_but_keep_centre():
    pairs = pairs_from_rows(paired_rows(50, effect=0.2))
    small = bd.analyze(pairs, iters=200, permutations=10, seed=4)["overall"]
    large = bd.analyze(pairs, iters=4000, permutations=10, seed=4)["overall"]
    assert abs(large["ci_low"] - small["ci_low"]) < 0.05
    assert abs(large["ci_high"] - small["ci_high"]) < 0.05


def test_sample_sd_matches_statistics_module():
    import statistics
    values = [0.1, 0.4, -0.2, 0.9, 0.3]
    assert bd.sample_sd(values) == pytest.approx(statistics.stdev(values))


def test_sample_sd_none_for_singleton():
    assert bd.sample_sd([1.0]) is None


def test_mean_uses_fsum_precision():
    values = [1e16, 1.0, -1e16]
    assert bd.mean(values) == pytest.approx(1.0 / 3.0)


# ------------------------------------------------------------------ L7 p-val

def test_signflip_p_is_never_zero():
    diffs = [1.0] * 10
    out = bd.signflip_p(diffs, 200, 1)
    assert out["p_value"] > 0.0
    assert out["p_value"] == pytest.approx(1.0 / 201.0)


def test_signflip_exact_enumerates_all_patterns():
    diffs = [0.5, 0.25, 0.125]
    out = bd.signflip_p(diffs, -1, 1)
    assert out["mode"] == "exact"
    assert out["permutations"] == 8


def test_signflip_exact_two_sided_counts_both_extremes():
    """All-positive data: the all-negative mirror pattern also qualifies, so the
    smallest attainable exact two-sided p is 3/(2^n + 1), not 1/(2^n + 1)."""
    diffs = [1.0, 1.0, 1.0]
    out = bd.signflip_p(diffs, -1, 1)
    assert out["p_value"] == pytest.approx(3.0 / 9.0)


def test_signflip_exact_two_sided_counts_mirror_pattern():
    diffs = [1.0, 1.0]
    out = bd.signflip_p(diffs, -1, 1)
    # sums: 0,1,1,2 -> |2u-2| >= 2 only at u=0 and u=2 -> 2 of 4
    assert out["p_value"] == pytest.approx((1 + 2) / 5.0)


def test_signflip_exact_refuses_large_n():
    with pytest.raises(bd.InputLaw):
        bd.signflip_p([0.1] * (bd.EXACT_MAX_N + 1), -1, 1)


def test_signflip_p_is_symmetric_under_negation():
    diffs = [0.3, -0.1, 0.4, 0.2, 0.05]
    pos = bd.signflip_p(diffs, 500, 3)["p_value"]
    neg = bd.signflip_p([-d for d in diffs], 500, 3)["p_value"]
    assert pos == pytest.approx(neg)


def test_signflip_p_one_when_effect_is_tiny_vs_noise():
    diffs = [1.0, -1.0, 1.0, -1.0, 0.0, 0.0]
    out = bd.signflip_p(diffs, 400, 1)
    assert out["p_value"] > 0.5


def test_signflip_sampled_mode_label():
    out = bd.signflip_p([0.2, 0.3, 0.1], 50, 1)
    assert out["mode"] == "sampled"
    assert out["permutations"] == 50


# ----------------------------------------------------------------- L1 parse

def test_parse_run_record_minimal():
    assert bd.parse_run_record({"id": "x", "score": 0.5}, "w", None, None,
                               None) == ("x", 0.5, "-")


def test_parse_run_record_accepts_alternate_keys():
    assert bd.parse_run_record({"item_id": 7, "correct": True, "category": "t"},
                               "w", None, None, None) == ("7", 1.0, "t")


def test_parse_run_record_int_id_normalises_to_str():
    got = bd.parse_run_record({"id": 12, "score": 1}, "w", None, None, None)
    assert got[0] == "12" and isinstance(got[0], str)


def test_parse_run_record_bool_false_is_zero():
    assert bd.parse_run_record({"id": "a", "score": False}, "w", None, None,
                               None)[1] == 0.0


def test_parse_run_record_rejects_string_score():
    with pytest.raises(bd.InputLaw):
        bd.parse_run_record({"id": "a", "score": "0.5"}, "w", None, None, None)


def test_parse_run_record_rejects_nan_score():
    with pytest.raises(bd.InputLaw):
        bd.parse_run_record({"id": "a", "score": float("nan")}, "w", None, None,
                            None)


def test_parse_run_record_rejects_inf_score():
    with pytest.raises(bd.InputLaw):
        bd.parse_run_record({"id": "a", "score": float("inf")}, "w", None, None,
                            None)


def test_parse_run_record_rejects_missing_id():
    with pytest.raises(bd.InputLaw):
        bd.parse_run_record({"score": 1.0}, "w", None, None, None)


def test_parse_run_record_rejects_empty_id():
    with pytest.raises(bd.InputLaw):
        bd.parse_run_record({"id": "   ", "score": 1.0}, "w", None, None, None)


def test_parse_run_record_rejects_bool_id():
    with pytest.raises(bd.InputLaw):
        bd.parse_run_record({"id": True, "score": 1.0}, "w", None, None, None)


def test_parse_run_record_rejects_float_id():
    with pytest.raises(bd.InputLaw):
        bd.parse_run_record({"id": 1.5, "score": 1.0}, "w", None, None, None)


def test_parse_run_record_rejects_missing_score():
    with pytest.raises(bd.InputLaw):
        bd.parse_run_record({"id": "a"}, "w", None, None, None)


def test_parse_run_record_rejects_non_object():
    with pytest.raises(bd.InputLaw):
        bd.parse_run_record([1, 2], "w", None, None, None)


def test_parse_run_record_rejects_empty_slice():
    with pytest.raises(bd.InputLaw):
        bd.parse_run_record({"id": "a", "score": 1.0, "task": ""}, "w", None,
                            None, None)


def test_parse_run_record_explicit_keys_win():
    got = bd.parse_run_record({"id": "a", "score": 0.1, "custom": 0.9}, "w",
                              None, "custom", None)
    assert got[1] == 0.9


def test_parse_paired_record():
    got = bd.parse_paired_record({"id": "a", "a_score": 0.1, "b_score": 0.4,
                                  "task": "t"}, "w", None, None)
    assert got == ("a", 0.1, 0.4, "t")


def test_parse_paired_record_requires_both_sides():
    with pytest.raises(bd.InputLaw):
        bd.parse_paired_record({"id": "a", "a_score": 0.1}, "w", None, None)


def test_parse_text_skips_blank_lines():
    text = '{"id":"a","score":1}\n\n{"id":"b","score":0}\n'
    rows = bd.parse_text(text, "s", None, None, None, False)
    assert [r[0] for r in rows] == ["a", "b"]


def test_parse_text_accepts_json_array():
    rows = bd.parse_text('[{"id":"a","score":1},{"id":"b","score":2}]', "s",
                         None, None, None, False)
    assert [r[0] for r in rows] == ["a", "b"]


def test_parse_text_rejects_empty():
    with pytest.raises(bd.InputLaw):
        bd.parse_text("   \n\n", "s", None, None, None, False)


def test_parse_text_rejects_bad_json_line():
    with pytest.raises(bd.InputLaw):
        bd.parse_text('{"id":"a"\n', "s", None, None, None, False)


def test_parse_text_rejects_non_array_json_document():
    with pytest.raises(bd.InputLaw):
        bd.parse_text('[1,2', "s", None, None, None, False)


def test_parse_text_rejects_scalar_line():
    with pytest.raises(bd.InputLaw):
        bd.parse_text("42\n", "s", None, None, None, False)


# ------------------------------------------------------------- L2/L3 pairing

def test_pair_runs_pairs_by_id_not_position():
    a = [("x", 1.0, "s"), ("y", 2.0, "s")]
    b = [("y", 20.0, "s"), ("x", 10.0, "s")]
    pairs, da, db = bd.pair_runs(a, b)
    assert pairs == [("x", 1.0, 10.0, "s", "s"), ("y", 2.0, 20.0, "s", "s")]
    assert (da, db) == ([], [])


def test_pair_runs_preserves_run_a_order():
    a = [("c", 1.0, "s"), ("a", 2.0, "s"), ("b", 3.0, "s")]
    b = [("a", 9.0, "s"), ("b", 8.0, "s"), ("c", 7.0, "s")]
    pairs, _, _ = bd.pair_runs(a, b)
    assert [p[0] for p in pairs] == ["c", "a", "b"]


def test_pair_runs_drops_unshared_ids():
    a = [("x", 1.0, "s"), ("only_a", 2.0, "s")]
    b = [("x", 3.0, "s"), ("only_b", 4.0, "s")]
    pairs, da, db = bd.pair_runs(a, b)
    assert [p[0] for p in pairs] == ["x"]
    assert da == ["only_a"] and db == ["only_b"]


def test_pair_runs_rejects_duplicate_in_a():
    with pytest.raises(bd.InputLaw):
        bd.pair_runs([("x", 1.0, "s"), ("x", 2.0, "s")], [("x", 3.0, "s")])


def test_pair_runs_rejects_duplicate_in_b():
    with pytest.raises(bd.InputLaw):
        bd.pair_runs([("x", 1.0, "s")], [("x", 3.0, "s"), ("x", 4.0, "s")])


def test_pair_runs_keeps_both_slice_labels():
    a = [("x", 1.0, "left")]
    b = [("x", 2.0, "right")]
    pairs, _, _ = bd.pair_runs(a, b)
    assert pairs[0][3] == "left" and pairs[0][4] == "right"


def test_pairing_is_invariant_to_run_b_order():
    a = [("x", 0.1, "s"), ("y", 0.2, "s"), ("z", 0.3, "s")]
    b1 = [("x", 0.5, "s"), ("y", 0.6, "s"), ("z", 0.7, "s")]
    b2 = list(reversed(b1))
    assert bd.pair_runs(a, b1)[0] == bd.pair_runs(a, b2)[0]


# ---------------------------------------------------------- L8/L9 aggregation

def test_analyze_excludes_overall_from_holm_family():
    pairs = pairs_from_rows(paired_rows(12, slices=3))
    res = bd.analyze(pairs, iters=80, permutations=80, seed=1)
    assert res["holm_family_size"] == res["n_slices"] == 3
    assert "overall" not in res["holm_rejected"]
    assert res["overall"]["p_value"] is not None


def test_analyze_insufficient_slice_is_reported_not_tested():
    pairs = [("x", 0.0, 0.5, "big", "big"), ("y", 0.0, 0.5, "big", "big"),
             ("z", 0.0, 0.9, "solo", "solo")]
    res = bd.analyze(pairs, iters=60, permutations=60, seed=1)
    solo = [r for r in res["slices"] if r["group"] == "solo"][0]
    assert solo["insufficient"] is True
    assert solo["ci_low"] is None and solo["p_value"] is None
    assert solo["p_holm"] is None and solo["holm_rejected"] is None
    assert solo["n"] == 1
    assert res["insufficient"] == ["solo"]
    assert res["holm_family_size"] == 1


def test_analyze_slices_sorted_by_adjusted_p():
    pairs = pairs_from_rows(paired_rows(30, slices=5))
    res = bd.analyze(pairs, iters=60, permutations=60, seed=2)
    holms = [r["p_holm"] for r in res["slices"]]
    assert holms == sorted(holms)


def test_analyze_counts_slice_mismatch():
    pairs = [("x", 0.0, 1.0, "a", "b"), ("y", 0.0, 1.0, "a", "a")]
    res = bd.analyze(pairs, iters=50, permutations=50, seed=1)
    assert res["n_slice_mismatched"] == 1


def test_analyze_slice_mismatch_side_a():
    pairs = [("x", 0.0, 1.0, "left", "right"), ("y", 0.0, 1.0, "left", "right")]
    res = bd.analyze(pairs, iters=50, permutations=50, seed=1,
                     slice_mismatch="a")
    assert [r["group"] for r in res["slices"]] == ["left"]


def test_analyze_slice_mismatch_side_b():
    pairs = [("x", 0.0, 1.0, "left", "right"), ("y", 0.0, 1.0, "left", "right")]
    res = bd.analyze(pairs, iters=50, permutations=50, seed=1,
                     slice_mismatch="b")
    assert [r["group"] for r in res["slices"]] == ["right"]


def test_analyze_missing_slice_label_lands_in_default_group():
    pairs = [("x", 0.0, 1.0, "-", "-"), ("y", 0.0, 2.0, "-", "-")]
    res = bd.analyze(pairs, iters=50, permutations=50, seed=1)
    assert [r["group"] for r in res["slices"]] == ["-"]


def test_analyze_sign_counts_match_differences():
    pairs = [("x", 0.0, 1.0, "s", "s"), ("y", 1.0, 0.0, "s", "s"),
             ("z", 1.0, 1.0, "s", "s")]
    res = bd.analyze(pairs, iters=50, permutations=50, seed=1)
    row = res["overall"]
    assert (row["n_positive"], row["n_negative"], row["n_ties"]) == (1, 1, 1)


def test_analyze_n_paired_matches_input():
    pairs = pairs_from_rows(paired_rows(17, slices=2))
    res = bd.analyze(pairs, iters=40, permutations=40, seed=1)
    assert res["n_paired"] == 17


def test_analyze_schema_and_version():
    pairs = pairs_from_rows(paired_rows(6, slices=2))
    res = bd.analyze(pairs, iters=40, permutations=40, seed=1)
    assert res["schema"] == bd.SCHEMA == "l3-portfolio/bootstrap-diff-ci/v1"
    assert res["version"] == bd.VERSION


def test_analyze_payload_is_json_serialisable():
    pairs = pairs_from_rows(paired_rows(9, slices=2))
    res = bd.analyze(pairs, iters=40, permutations=40, seed=1)
    assert json.loads(json.dumps(res, sort_keys=True)) == res


def test_analyze_ci_excludes_zero_flag_true_for_strong_effect():
    pairs = [(f"i{i}", 0.0, 0.5, "s", "s") for i in range(20)]
    res = bd.analyze(pairs, iters=200, permutations=200, seed=1)
    assert res["overall"]["ci_excludes_zero"] is True


def test_analyze_ci_excludes_zero_flag_false_for_noise():
    pairs = [(f"i{i}", 0.0, (0.5 if i % 2 else -0.5), "s", "s")
             for i in range(20)]
    res = bd.analyze(pairs, iters=200, permutations=200, seed=1)
    assert res["overall"]["ci_excludes_zero"] is False


def test_analyze_alpha_changes_rejection():
    pairs = pairs_from_rows(paired_rows(60, effect=0.1, slices=6))
    strict = bd.analyze(pairs, iters=100, permutations=100, seed=3, alpha=1e-9)
    loose = bd.analyze(pairs, iters=100, permutations=100, seed=3, alpha=0.99)
    assert len(loose["holm_rejected"]) >= len(strict["holm_rejected"])
    assert strict["holm_rejected"] == []


def test_analyze_holm_rejected_subset_of_family():
    pairs = pairs_from_rows(paired_rows(40, slices=4))
    res = bd.analyze(pairs, iters=80, permutations=80, seed=6)
    family = {r["group"] for r in res["slices"] if r["p_value"] is not None}
    assert set(res["holm_rejected"]) <= family


def test_analyze_pooled_overall_equals_single_slice_when_one_slice():
    pairs = [(f"i{i}", 0.0, 0.3, "only", "only") for i in range(12)]
    res = bd.analyze(pairs, iters=100, permutations=100, seed=2)
    assert res["n_slices"] == 1
    assert res["slices"][0]["n"] == res["overall"]["n"] == 12


# ------------------------------------------------------------------- gates

def test_gate_require_significant_passes():
    res = {"confidence": 0.95,
           "overall": {"ci_low": 0.1, "ci_high": 0.3, "ci_excludes_zero": True}}
    assert bd.check_gates(res, require_significant=True) == []


def test_gate_require_significant_fails_when_ci_spans_zero():
    res = {"confidence": 0.95,
           "overall": {"ci_low": -0.1, "ci_high": 0.3, "ci_excludes_zero": False}}
    fails = bd.check_gates(res, require_significant=True)
    assert len(fails) == 1 and "includes 0" in fails[0]


def test_gate_require_same_ids_flags_drops():
    res = {"confidence": 0.95, "overall": {}}
    fails = bd.check_gates(res, require_same_ids=True, dropped=(2, 1))
    assert len(fails) == 1 and "id sets differ" in fails[0]


def test_gate_require_same_ids_clean_when_no_drops():
    res = {"confidence": 0.95, "overall": {}}
    assert bd.check_gates(res, require_same_ids=True, dropped=(0, 0)) == []


def test_gate_min_holm_significant():
    res = {"confidence": 0.95, "overall": {}, "holm_rejected": ["a"]}
    assert bd.check_gates(res, min_holm_significant=1) == []
    fails = bd.check_gates(res, min_holm_significant=2)
    assert len(fails) == 1 and "1 slice(s) significant" in fails[0]


def test_gate_zero_min_holm_never_fails():
    res = {"confidence": 0.95, "overall": {}, "holm_rejected": []}
    assert bd.check_gates(res, min_holm_significant=0) == []


def test_gates_accumulate_multiple_failures():
    res = {"confidence": 0.95,
           "overall": {"ci_low": -0.1, "ci_high": 0.1, "ci_excludes_zero": False},
           "holm_rejected": []}
    fails = bd.check_gates(res, require_significant=True, require_same_ids=True,
                           min_holm_significant=1, dropped=(1, 0))
    assert len(fails) == 3


# ------------------------------------------------------------------- render

def test_render_table_has_overall_and_slices():
    pairs = pairs_from_rows(paired_rows(12, slices=3))
    res = bd.analyze(pairs, iters=50, permutations=50, seed=1)
    text = bd.render_table(res)
    assert "overall" in text
    assert "holm-rejected:" in text
    assert "paired=12" in text


def test_render_table_marks_insufficient_slice():
    pairs = [("x", 0.0, 0.5, "big", "big"), ("y", 0.0, 0.5, "big", "big"),
             ("z", 0.0, 0.9, "solo", "solo")]
    text = bd.render_table(bd.analyze(pairs, iters=40, permutations=40, seed=1))
    assert "insufficient (n<2): solo" in text


def test_render_table_flags_mismatch_advisory():
    pairs = [("x", 0.0, 1.0, "a", "b"), ("y", 0.0, 1.0, "a", "b")]
    text = bd.render_table(bd.analyze(pairs, iters=40, permutations=40, seed=1))
    assert "different slice labels" in text


def test_render_markdown_is_a_table():
    pairs = pairs_from_rows(paired_rows(9, slices=2))
    md = bd.render_markdown(bd.analyze(pairs, iters=40, permutations=40, seed=1))
    assert md.startswith("# Paired bootstrap diff significance")
    assert "| group | n | mean delta |" in md
    assert md.endswith("\n")


def test_row_line_handles_missing_values():
    row = {"group": "g", "n": 1, "mean_delta": 0.1, "sd_delta": None,
           "ci_low": None, "ci_high": None, "p_value": None, "p_holm": None,
           "insufficient": True, "holm_rejected": None}
    line = bd._row_line(row)
    assert line.split()[0] == "g" and line.split()[1] == "!"
    assert line.count("n/a") == 4


# ---------------------------------------------------------------- generator

def test_generate_rows_is_deterministic():
    assert bd.generate_rows(20, 3, 5) == bd.generate_rows(20, 3, 5)


def test_generate_rows_shape_and_ids():
    rows = bd.generate_rows(10, 2, 1)
    assert len(rows) == 10
    assert len({r["id"] for r in rows}) == 10
    assert {r["task"] for r in rows} == {"task-01", "task-02"}


def test_generate_rows_scores_stay_in_unit_range():
    rows = bd.generate_rows(200, 4, 9, effect=0.4, noise=0.3)
    assert all(0.0 <= r["a_score"] <= 1.0 and 0.0 <= r["b_score"] <= 1.0
               for r in rows)


def test_generate_rows_effect_moves_mean_delta():
    low = bd.generate_rows(200, 1, 4, effect=0.0, noise=0.05)
    high = bd.generate_rows(200, 1, 4, effect=0.3, noise=0.05)
    d_low = bd.mean([r["b_score"] - r["a_score"] for r in low])
    d_high = bd.mean([r["b_score"] - r["a_score"] for r in high])
    assert d_high > d_low + 0.1


def test_generate_rows_single_slice():
    rows = bd.generate_rows(6, 1, 2)
    assert {r["task"] for r in rows} == {"task-01"}


def test_render_jsonl_roundtrips_through_parser():
    rows = bd.generate_rows(8, 2, 3)
    parsed = bd.parse_text(bd.render_jsonl(rows), "s", None, None, None, True)
    assert [p[0] for p in parsed] == [r["id"] for r in rows]


# --------------------------------------------------------------- CLI rc 0/1/2/3

def test_cli_generate_then_paired_roundtrip(tmp_path):
    gen = run_json(["--generate", "24", "--slices", "3", "--seed", "5"])
    assert gen.returncode == 0
    src = write(tmp_path / "p.jsonl", gen.stdout)
    out = run_json(["--paired", src, "--iterations", "100",
                    "--permutations", "100", "--seed", "5", "--json"])
    assert out.returncode == 0
    payload = json.loads(out.stdout)
    assert payload["n_paired"] == 24
    assert payload["n_slices"] == 3


def test_cli_two_run_mode(tmp_path):
    a = "\n".join(json.dumps({"id": f"i{i}", "score": 0.2, "task": "t"})
                  for i in range(10))
    b = "\n".join(json.dumps({"id": f"i{i}", "score": 0.7, "task": "t"})
                  for i in range(10))
    pa = write(tmp_path / "a.jsonl", a + "\n")
    pb = write(tmp_path / "b.jsonl", b + "\n")
    out = run_json([pa, pb, "--iterations", "100", "--permutations", "100",
                    "--json"])
    assert out.returncode == 0
    payload = json.loads(out.stdout)
    assert payload["overall"]["mean_delta"] == pytest.approx(0.5)
    assert payload["overall"]["ci_excludes_zero"] is True


def test_cli_two_run_mode_ignores_run_b_order(tmp_path):
    a = "\n".join(json.dumps({"id": f"i{i}", "score": i / 10, "task": "t"})
                  for i in range(10))
    b_rows = [json.dumps({"id": f"i{i}", "score": 1 - i / 10, "task": "t"})
              for i in range(10)]
    pa = write(tmp_path / "a.jsonl", a + "\n")
    pb1 = write(tmp_path / "b1.jsonl", "\n".join(b_rows) + "\n")
    pb2 = write(tmp_path / "b2.jsonl", "\n".join(reversed(b_rows)) + "\n")
    r1 = run_json([pa, pb1, "--iterations", "80", "--permutations", "80",
                   "--seed", "3", "--json"])
    r2 = run_json([pa, pb2, "--iterations", "80", "--permutations", "80",
                   "--seed", "3", "--json"])
    assert json.loads(r1.stdout) == json.loads(r2.stdout)


def test_cli_quiet_line_format(tmp_path):
    gen = run_json(["--generate", "12", "--slices", "2", "--seed", "1"])
    src = write(tmp_path / "p.jsonl", gen.stdout)
    out = run_json(["--paired", src, "--iterations", "60", "--permutations",
                    "60", "--quiet"])
    assert out.returncode == 0
    assert out.stdout.startswith("BOOTDIFF CLEAN rc=0 paired=12")


def test_cli_markdown_output(tmp_path):
    gen = run_json(["--generate", "12", "--slices", "2", "--seed", "1"])
    src = write(tmp_path / "p.jsonl", gen.stdout)
    out = run_json(["--paired", src, "--iterations", "60", "--permutations",
                    "60", "--markdown"])
    assert out.returncode == 0
    assert out.stdout.startswith("# Paired bootstrap diff significance")


def test_cli_json_out_writes_file(tmp_path):
    gen = run_json(["--generate", "12", "--slices", "2", "--seed", "1"])
    src = write(tmp_path / "p.jsonl", gen.stdout)
    dest = tmp_path / "report.json"
    out = run_json(["--paired", src, "--iterations", "60", "--permutations",
                    "60", "--json-out", str(dest), "--quiet"])
    assert out.returncode == 0
    assert json.loads(dest.read_text(encoding="utf-8"))["schema"] == bd.SCHEMA


def test_cli_require_significant_gate_fails_rc1(tmp_path):
    rows = [{"id": f"i{i}", "a_score": 0.5, "b_score": 0.5} for i in range(10)]
    src = write(tmp_path / "p.jsonl", bd.render_jsonl(rows))
    out = run_json(["--paired", src, "--iterations", "100", "--permutations",
                    "100", "--require-significant", "--quiet"])
    assert out.returncode == 1
    assert "GATE FAIL overall" in out.stderr


def test_cli_require_significant_gate_passes_rc0(tmp_path):
    rows = [{"id": f"i{i}", "a_score": 0.1, "b_score": 0.9} for i in range(10)]
    src = write(tmp_path / "p.jsonl", bd.render_jsonl(rows))
    out = run_json(["--paired", src, "--iterations", "100", "--permutations",
                    "100", "--require-significant", "--quiet"])
    assert out.returncode == 0


def test_cli_require_same_ids_gate_fails_rc1(tmp_path):
    a = "\n".join(json.dumps({"id": f"i{i}", "score": 0.2}) for i in range(6))
    b = "\n".join(json.dumps({"id": f"i{i}", "score": 0.8}) for i in range(5))
    pa = write(tmp_path / "a.jsonl", a + "\n")
    pb = write(tmp_path / "b.jsonl", b + "\n")
    out = run_json([pa, pb, "--iterations", "60", "--permutations", "60",
                    "--require-same-ids", "--quiet"])
    assert out.returncode == 1
    assert "id sets differ" in out.stderr


def test_cli_min_holm_significant_gate_fails_rc1(tmp_path):
    rows = [{"id": f"i{i}", "a_score": 0.5, "b_score": 0.5,
             "task": f"t{i % 2}"} for i in range(10)]
    src = write(tmp_path / "p.jsonl", bd.render_jsonl(rows))
    out = run_json(["--paired", src, "--iterations", "100", "--permutations",
                    "100", "--min-holm-significant", "1", "--quiet"])
    assert out.returncode == 1
    assert "GATE FAIL holm" in out.stderr


def test_cli_min_holm_significant_gate_passes_rc0(tmp_path):
    rows = [{"id": f"i{i}", "a_score": 0.0, "b_score": 0.9,
             "task": f"t{i % 2}"} for i in range(20)]
    src = write(tmp_path / "p.jsonl", bd.render_jsonl(rows))
    out = run_json(["--paired", src, "--iterations", "200", "--permutations",
                    "200", "--min-holm-significant", "2", "--quiet"])
    assert out.returncode == 0


def test_cli_deterministic_across_invocations(tmp_path):
    gen = run_json(["--generate", "30", "--slices", "3", "--seed", "9"])
    src = write(tmp_path / "p.jsonl", gen.stdout)
    args = ["--paired", src, "--iterations", "150", "--permutations", "150",
            "--seed", "9", "--json"]
    assert run_json(args).stdout == run_json(args).stdout


def test_cli_rc2_without_second_run():
    out = run_json(["--quiet"])
    assert out.returncode == 2
    assert "two runs are required" in out.stderr


def test_cli_rc2_paired_with_run_b():
    out = run_json(["--paired", "a.jsonl", "b.jsonl"])
    assert out.returncode == 2
    assert "do not pass run_b" in out.stderr


def test_cli_rc2_iterations_below_two():
    out = run_json(["--paired", "-", "--iterations", "1"])
    assert out.returncode == 2
    assert "--iterations must be >= 2" in out.stderr


def test_cli_rc2_bad_confidence():
    out = run_json(["--paired", "-", "--confidence", "1.5"])
    assert out.returncode == 2


def test_cli_rc2_bad_alpha():
    out = run_json(["--paired", "-", "--alpha", "0"])
    assert out.returncode == 2


def test_cli_rc2_bad_permutations():
    out = run_json(["--paired", "-", "--permutations", "many"])
    assert out.returncode == 2


def test_cli_rc2_negative_permutations():
    out = run_json(["--paired", "-", "--permutations", "-5"])
    assert out.returncode == 2


def test_cli_rc2_negative_min_holm():
    out = run_json(["--paired", "-", "--min-holm-significant", "-1"])
    assert out.returncode == 2


def test_cli_rc2_bad_generate_count():
    out = run_json(["--generate", "0"])
    assert out.returncode == 2


def test_cli_rc2_negative_effect():
    out = run_json(["--generate", "5", "--effect", "-1"])
    assert out.returncode == 2


def test_cli_rc3_missing_file():
    out = run_json(["--paired", "/nonexistent/nope.jsonl"])
    assert out.returncode == 3
    assert out.stderr.startswith("ERROR:")


def test_cli_rc3_duplicate_id(tmp_path):
    rows = [{"id": "x", "a_score": 0.1, "b_score": 0.2}] * 2
    src = write(tmp_path / "p.jsonl", bd.render_jsonl(rows))
    out = run_json(["--paired", src])
    assert out.returncode == 3
    assert "duplicate id" in out.stderr


def test_cli_rc3_single_paired_item(tmp_path):
    src = write(tmp_path / "p.jsonl",
                bd.render_jsonl([{"id": "x", "a_score": 0.1, "b_score": 0.2}]))
    out = run_json(["--paired", src])
    assert out.returncode == 3
    assert "at least 2 paired items" in out.stderr


def test_cli_rc3_duplicate_id_in_run_b(tmp_path):
    a = write(tmp_path / "a.jsonl",
              bd.render_jsonl([{"id": "x", "score": 0.1}]))
    b = write(tmp_path / "b.jsonl",
              bd.render_jsonl([{"id": "x", "score": 0.2},
                               {"id": "x", "score": 0.3}]))
    out = run_json([a, b])
    assert out.returncode == 3
    assert "run B: duplicate id" in out.stderr


def test_cli_rc3_exact_permutations_too_many_items(tmp_path):
    rows = [{"id": f"i{i}", "a_score": 0.1, "b_score": 0.2}
            for i in range(bd.EXACT_MAX_N + 2)]
    src = write(tmp_path / "p.jsonl", bd.render_jsonl(rows))
    out = run_json(["--paired", src, "--permutations", "exact"])
    assert out.returncode == 3
    assert "exact needs n <=" in out.stderr


def test_cli_exact_permutations_small_n(tmp_path):
    rows = [{"id": f"i{i}", "a_score": 0.0, "b_score": 0.5}
            for i in range(6)]
    src = write(tmp_path / "p.jsonl", bd.render_jsonl(rows))
    out = run_json(["--paired", src, "--permutations", "exact", "--json"])
    assert out.returncode == 0
    payload = json.loads(out.stdout)
    assert payload["overall"]["permutation_mode"] == "exact"
    assert payload["overall"]["permutations"] == 64


def test_cli_protected_path_is_refused():
    out = run_json(["--paired", "/home/jonathon/ZWork/x.jsonl"])
    assert out.returncode == 3
    assert "protected archive" in out.stderr


def test_cli_version_flag():
    out = run_json(["--version"])
    assert out.returncode == 0
    assert bd.VERSION in out.stdout


def test_cli_stdin_paired_stream():
    rows = bd.generate_rows(10, 2, 4)
    proc = subprocess.run([sys.executable, TOOL, "--paired", "-",
                           "--iterations", "60", "--permutations", "60",
                           "--json"],
                          input=bd.render_jsonl(rows), capture_output=True,
                          text=True, check=False)
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["n_paired"] == 10


def test_cli_advisory_on_dropped_ids(tmp_path):
    a = "\n".join(json.dumps({"id": f"i{i}", "score": 0.2}) for i in range(6))
    b = "\n".join(json.dumps({"id": f"i{i}", "score": 0.8}) for i in range(4))
    pa = write(tmp_path / "a.jsonl", a + "\n")
    pb = write(tmp_path / "b.jsonl", b + "\n")
    out = run_json([pa, pb, "--iterations", "60", "--permutations", "60",
                    "--quiet"])
    assert out.returncode == 0
    assert "ADVISORY dropped 2 id(s) from run A, 0 from run B" in out.stderr


def test_cli_advisory_on_insufficient_slice(tmp_path):
    rows = [{"id": f"i{i}", "a_score": 0.1, "b_score": 0.2,
             "task": "solo" if i == 0 else "big"} for i in range(6)]
    src = write(tmp_path / "p.jsonl", bd.render_jsonl(rows))
    out = run_json(["--paired", src, "--iterations", "60", "--permutations",
                    "60", "--quiet"])
    assert out.returncode == 0
    assert "ADVISORY solo: fewer than 2 paired items" in out.stderr


def test_cli_no_network_or_clock_imports():
    """The air-gap check scans IMPORT lines, not prose (the docstring is
    allowed to say the words)."""
    imported = {line.split()[1].split(".")[0]
                for line in Path(TOOL).read_text(encoding="utf-8").splitlines()
                if line.startswith("import ") or line.startswith("from ")}
    for banned in ("socket", "urllib", "requests", "time", "datetime",
                   "subprocess", "http", "ssl", "asyncio"):
        assert banned not in imported, banned


def test_module_has_no_third_party_imports():
    source = Path(TOOL).read_text(encoding="utf-8")
    imported = {line.split()[1].split(".")[0]
                for line in source.splitlines()
                if line.startswith("import ") or line.startswith("from ")}
    assert imported <= {"__future__", "argparse", "json", "math", "os",
                        "random", "sys", "zlib"}


def test_shipped_constant_is_math_finite():
    assert math.isfinite(bd.DEFAULT_CONFIDENCE) and bd.DEFAULT_CONFIDENCE < 1.0
