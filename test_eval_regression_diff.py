"""Tests for eval_regression_diff — statistical regression gate."""
import html
import math

import pytest

import eval_regression_diff as erd


# ---------- helpers / fixtures ----------

def run(name, metrics):
    return {"run_name": name, "metrics": metrics}


BASE = run("synth-base-2026-12-01", {"acc": {"value": 0.80, "n": 400}})
CAND = run("synth-cand-2026-12-21", {"acc": {"value": 0.62, "n": 400}})


def verdict_of(diff, metric):
    return {r["metric"]: r for r in diff["verdicts"]}[metric]


# ---------- module surface ----------

def test_schema_constant():
    assert erd.SCHEMA == "l3-portfolio/eval-regression-diff/v1"


def test_verdicts_tuple_members():
    assert set(erd.VERDICTS) == {
        "significant_regression", "regression", "improvement",
        "untested_change", "no_change", "new", "dropped"}


def test_error_is_valueerror():
    assert issubclass(erd.RegressionError, ValueError)


# ---------- two-proportion z-test ----------

def test_ztest_moderate_pin():
    z, p = erd.two_proportion_test(356, 500, 340, 500)
    assert z == pytest.approx(1.099964251742715)
    assert p == pytest.approx(0.27134769787035706)


def test_ztest_strong_pin():
    z, p = erd.two_proportion_test(320, 400, 248, 400)
    assert z == pytest.approx(5.609954380348131)
    assert p == pytest.approx(2.023799569420642e-08)


def test_ztest_symmetric_in_sign():
    z1, p1 = erd.two_proportion_test(320, 400, 248, 400)
    z2, p2 = erd.two_proportion_test(248, 400, 320, 400)
    assert z1 == pytest.approx(-z2)
    assert p1 == pytest.approx(p2)


def test_ztest_identical_rates_zero_p_one():
    z, p = erd.two_proportion_test(100, 200, 100, 200)
    assert z == 0.0
    assert p == 1.0


def test_ztest_degenerate_all_zero_rates():
    z, p = erd.two_proportion_test(0, 50, 0, 60)
    assert (z, p) == (0.0, 1.0)


def test_ztest_degenerate_all_ones():
    z, p = erd.two_proportion_test(50, 50, 60, 60)
    assert (z, p) == (0.0, 1.0)


def test_ztest_rejects_zero_n():
    with pytest.raises(erd.RegressionError):
        erd.two_proportion_test(1, 0, 1, 10)


def test_ztest_rejects_x_over_n():
    with pytest.raises(erd.RegressionError):
        erd.two_proportion_test(11, 10, 1, 10)


def test_normal_two_sided_p_half():
    assert erd.normal_two_sided_p(0.0) == 1.0


def test_normal_two_sided_p_symmetry():
    assert erd.normal_two_sided_p(1.96) == erd.normal_two_sided_p(-1.96)


def test_normal_two_sided_p_196_close_05():
    assert abs(erd.normal_two_sided_p(1.959963985) - 0.05) < 1e-5


# ---------- exact McNemar ----------

def test_mcnemar_pin_matches_scipy_w497():
    assert erd.mcnemar_exact(39, 21) == pytest.approx(0.027340133868077935)


def test_mcnemar_balanced_is_one():
    assert erd.mcnemar_exact(5, 5) == 1.0


def test_mcnemar_no_discordants_is_one():
    assert erd.mcnemar_exact(0, 0) == 1.0


def test_mcnemar_single_vs_zero():
    assert erd.mcnemar_exact(1, 0) == pytest.approx(1.0)


def test_mcnemar_symmetric():
    assert erd.mcnemar_exact(39, 21) == erd.mcnemar_exact(21, 39)


def test_mcnemar_strongly_skewed_tiny_p():
    assert erd.mcnemar_exact(1, 49) == pytest.approx(
        9.059419880941277e-14)


def test_mcnemar_monotone_in_skew():
    assert erd.mcnemar_exact(30, 10) < erd.mcnemar_exact(25, 15)


def test_mcnemar_rejects_negatives():
    with pytest.raises(erd.RegressionError):
        erd.mcnemar_exact(-1, 5)


def test_mcnemar_rejects_floats_and_bools():
    with pytest.raises(erd.RegressionError):
        erd.mcnemar_exact(3.5, 2)
    with pytest.raises(erd.RegressionError):
        erd.mcnemar_exact(True, 2)


# ---------- Holm step-down ----------

def test_holm_basic_stepdown():
    assert erd.holm_adjust([0.01, 0.04, 0.03]) == [0.03, 0.06, 0.06]


def test_holm_clamps_to_one():
    assert erd.holm_adjust([0.5, 0.6]) == [1.0, 1.0]


def test_holm_ties_share_value():
    assert erd.holm_adjust([0.02, 0.02]) == [0.04, 0.04]


def test_holm_empty():
    assert erd.holm_adjust([]) == []


def test_holm_single_unchanged():
    assert erd.holm_adjust([0.3]) == [0.3]


def test_holm_monotone_after_sort():
    ps = [0.4, 0.001, 0.02, 0.3]
    adj = erd.holm_adjust(ps)
    pairs = sorted(zip(ps, adj))
    assert all(b >= a for (_, a), (_, b) in zip(pairs, pairs[1:]))


def test_holm_never_below_raw():
    ps = [0.01, 0.2, 0.03]
    for raw, adj in zip(ps, erd.holm_adjust(ps)):
        assert adj >= raw - 1e-12


def test_holm_rejects_out_of_range():
    with pytest.raises(erd.RegressionError):
        erd.holm_adjust([0.01, 1.5])
    with pytest.raises(erd.RegressionError):
        erd.holm_adjust([-0.1])


# ---------- spec parsing / validation ----------

def test_scalar_spec_accepted():
    d = erd.compare_runs(run("b", {"x": 1.0}), run("c", {"x": 1.1}))
    assert verdict_of(d, "x")["baseline"] == 1.0


def test_rejects_non_dict_baseline():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(["not", "a", "run"], CAND)


def test_rejects_empty_metrics():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {}), CAND)


def test_rejects_non_numeric_metric():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": "high"}), run("c", {"acc": 0.5}))


def test_rejects_nan_inf():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": math.nan}), run("c", {"acc": 0.5}))
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": math.inf}), run("c", {"acc": 0.5}))


def test_rejects_bool_metric():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": True}), run("c", {"acc": False}))


def test_rejects_zero_n():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": {"value": 0.5, "n": 0}}),
                         run("c", {"acc": {"value": 0.5, "n": 10}}))


def test_rejects_float_n():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": {"value": 0.5, "n": 10.0}}),
                         run("c", {"acc": {"value": 0.5, "n": 10}}))


def test_rejects_rate_outside_unit_interval():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": {"value": 1.2, "n": 10}}),
                         run("c", {"acc": {"value": 0.5, "n": 10}}))


def test_rejects_non_integral_success_count():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": {"value": 1 / 3, "n": 10}}),
                         run("c", {"acc": {"value": 0.5, "n": 10}}))


def test_accepts_integral_rate():
    d = erd.compare_runs(run("b", {"acc": {"value": 5 / 10, "n": 10}}),
                         run("c", {"acc": {"value": 7 / 10, "n": 10}}))
    assert verdict_of(d, "acc")["test"] == "two_proportion_z"


def test_rejects_unknown_spec_keys():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": {"value": 0.5, "sigma": 1}}),
                         run("c", {"acc": 0.5}))


def test_rejects_items_mixed_with_value():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": {"items": [1, 0], "value": 0.5}}),
                         run("c", {"acc": {"items": [1, 0]}}))


def test_rejects_bad_item_values():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": {"items": [1, 2]}}),
                         run("c", {"acc": {"items": [1, 0]}}))


def test_rejects_empty_items():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": {"items": []}}),
                         run("c", {"acc": {"items": [1]}}))


def test_rejects_item_length_mismatch():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": {"items": [1, 0, 1]}}),
                         run("c", {"acc": {"items": [1, 0]}}))


def test_items_only_one_side_rejected():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"acc": {"items": [1, 0, 1, 1]}}),
                         run("c", {"acc": {"value": 0.75}}))


def test_rejects_bad_alpha():
    for bad in (0.0, 1.0, -0.1, 1.5, "0.05", True):
        with pytest.raises(erd.RegressionError):
            erd.compare_runs(BASE, CAND, alpha=bad)


def test_rejects_negative_min_delta():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(BASE, CAND, min_delta=-0.01)


def test_rejects_non_bool_holm():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(BASE, CAND, holm="yes")


def test_rejects_unknown_direction():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(BASE, CAND, directions={"acc": "sideways"})


def test_rejects_non_dict_directions():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(BASE, CAND, directions=["acc"])


# ---------- air-gap guard ----------

def test_airgap_rejects_l2_run_name():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("L2 trial", {"acc": 0.5}), CAND)


def test_airgap_rejects_glassthorn_metric_name():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("b", {"GlassThorn acc": 0.5}), CAND)


def test_airgap_rejects_title():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(BASE, CAND, title="probate metrics")


def test_airgap_rejects_empty_run_name():
    with pytest.raises(erd.RegressionError):
        erd.compare_runs(run("   ", {"acc": 0.5}), CAND)


# ---------- verdicts ----------

def test_significant_regression_blocks():
    d = erd.compare_runs(BASE, CAND)
    assert d["blocking"] == ["acc"]
    r = verdict_of(d, "acc")
    assert r["verdict"] == "significant_regression"
    assert r["test"] == "two_proportion_z"
    assert r["p_value"] < 1e-6


def test_improvement_opposite_delta():
    d = erd.compare_runs(CAND, BASE)
    assert verdict_of(d, "acc")["verdict"] == "improvement"
    assert d["blocking"] == []


def test_lower_direction_flips_regression():
    base = run("b", {"latency_ms": 100.0, "n_extra": 1.0})
    cand = run("c", {"latency_ms": 130.0, "n_extra": 1.0})
    d = erd.compare_runs(base, cand, directions={"latency_ms": "lower"})
    assert verdict_of(d, "latency_ms")["verdict"] == "untested_change"
    d2 = erd.compare_runs(base, cand)  # higher-better: 130 is improvement
    assert verdict_of(d2, "latency_ms")["verdict"] == "improvement"


def test_holm_can_degrade_significance_across_metrics():
    base = run("b", {"a": {"value": 0.5775, "n": 400},
                     "c": {"value": 0.50, "n": 400}})
    cand = run("c", {"a": {"value": 0.50, "n": 400},
                     "c": {"value": 0.5725, "n": 400}})
    d = erd.compare_runs(base, cand, alpha=0.05)
    ra = verdict_of(d, "a")
    assert 0.0 < ra["p_value"] < 0.05           # raw would pass
    assert ra["p_adjusted"] > 0.05              # Holm-adjusted fails
    assert ra["verdict"] == "regression"
    assert d["blocking"] == []
    d_off = erd.compare_runs(base, cand, alpha=0.05, holm=False)
    assert verdict_of(d_off, "a")["verdict"] == "significant_regression"
    assert d_off["blocking"] == ["a"]


def test_min_delta_suppresses_small_drop():
    base = run("b", {"acc": {"value": 0.80, "n": 100}})
    cand = run("c", {"acc": {"value": 0.78, "n": 100}})
    d = erd.compare_runs(base, cand, min_delta=0.05)
    assert verdict_of(d, "acc")["verdict"] == "no_change"


def test_min_delta_allows_big_drop():
    d = erd.compare_runs(BASE, CAND, min_delta=0.05)
    assert verdict_of(d, "acc")["verdict"] == "significant_regression"


def test_regression_nonsignificant_when_small_n():
    base = run("b", {"acc": {"value": 0.80, "n": 10}})
    cand = run("c", {"acc": {"value": 0.60, "n": 10}})
    d = erd.compare_runs(base, cand)
    r = verdict_of(d, "acc")
    assert r["verdict"] == "regression"
    assert r["p_value"] >= 0.05
    assert "not significant" in r["note"]
    assert d["blocking"] == []


def test_untested_bare_number_not_p_value():
    base = run("b", {"latency_ms": 100.0})
    cand = run("c", {"latency_ms": 140.0})
    d = erd.compare_runs(base, cand, directions={"latency_ms": "lower"})
    r = verdict_of(d, "latency_ms")
    assert r["verdict"] == "untested_change"
    assert r["p_value"] is None
    assert "no significance test possible" in r["note"]


def test_new_metric_never_regression():
    d = erd.compare_runs(BASE, run("c", {"acc": {"value": 0.01, "n": 400},
                                         "extra": 0.5}))
    assert verdict_of(d, "extra")["verdict"] == "new"


def test_dropped_metric_verdict():
    d = erd.compare_runs(run("b", {"acc": 0.9, "gone": 0.1}),
                         run("c", {"acc": 0.9}))
    r = verdict_of(d, "gone")
    assert r["verdict"] == "dropped"
    assert r["candidate"] is None


def test_significant_but_within_min_delta_note():
    base = run("b", {"acc": {"value": 0.99, "n": 2000}})
    cand = run("c", {"acc": {"value": 0.977, "n": 2000}})
    d = erd.compare_runs(base, cand, min_delta=0.05)
    r = verdict_of(d, "acc")
    assert r["verdict"] == "no_change"
    assert "within min_delta" in r["note"]


def test_paired_items_significant_regression():
    b = [1, 1, 1, 1, 1, 1, 1, 0, 0, 0] * 4
    c = [1, 0, 0, 0, 0, 0, 0, 0, 0, 0] * 4
    base = run("b", {"pass": {"items": b}})
    cand = run("c", {"pass": {"items": c}})
    d = erd.compare_runs(base, cand)
    r = verdict_of(d, "pass")
    assert r["test"] == "mcnemar_exact"
    assert "b=24, c=0" in r["note"]
    assert r["verdict"] == "significant_regression"


def test_paired_items_balanced_no_change():
    b = [1, 0, 1, 0] * 10
    c = [0, 1, 0, 1] * 10
    d = erd.compare_runs(run("b", {"p": {"items": b}}),
                         run("c", {"p": {"items": c}}))
    r = verdict_of(d, "p")
    assert r["p_value"] == 1.0
    assert r["verdict"] == "no_change"


def test_items_value_derived_from_list():
    d = erd.compare_runs(run("b", {"p": {"items": [1, 1, 0, 0]}}),
                         run("c", {"p": {"items": [1, 0, 0, 0]}}))
    r = verdict_of(d, "p")
    assert r["baseline"] == 0.5 and r["candidate"] == 0.25


# ---------- holm on/off in compare ----------

def test_holm_off_reports_raw_p():
    d_on = erd.compare_runs(BASE, CAND, holm=True)
    d_off = erd.compare_runs(BASE, CAND, holm=False)
    r_on, r_off = verdict_of(d_on, "acc"), verdict_of(d_off, "acc")
    assert r_on["p_adjusted"] == pytest.approx(min(1.0, r_on["p_value"]))
    assert r_off["p_adjusted"] == r_off["p_value"]


# ---------- envelope / document wrapper ----------

def test_envelope_fields():
    d = erd.compare_runs(BASE, CAND, title="Wave gate")
    assert d["schema"] == erd.SCHEMA
    assert d["title"] == "Wave gate"
    assert d["baseline_run"] == "synth-base-2026-12-01"
    assert d["candidate_run"] == "synth-cand-2026-12-21"
    assert d["alpha"] == 0.05 and d["holm"] is True
    assert d["counts"]["significant_regression"] == 1


def test_counts_cover_all_verdicts():
    d = erd.compare_runs(BASE, CAND)
    assert set(d["counts"]) == set(erd.VERDICTS)
    assert sum(d["counts"].values()) == len(d["verdicts"])


def test_diff_from_document_fixture_shape():
    doc = {"title": "Synthetic eval run regression changelog",
           "directions": {"latency_ms": "lower"},
           "baseline": {"run_name": "synth-base-2026-12-01",
                        "metrics": {"acc": 0.712, "latency_ms": 90}},
           "candidate": {"run_name": "synth-cand-2026-12-21",
                         "metrics": {"acc": 0.781, "latency_ms": 120}}}
    d = erd.diff_from_document(doc)
    assert verdict_of(d, "acc")["verdict"] == "improvement"
    assert verdict_of(d, "latency_ms")["verdict"] == "untested_change"
    assert d["blocking"] == []


def test_diff_from_document_kwargs_passthrough():
    doc = {"baseline": {"run_name": "b", "metrics": {"acc": 0.5}},
           "candidate": {"run_name": "c", "metrics": {"acc": 0.4}}}
    with pytest.raises(erd.RegressionError):
        erd.diff_from_document(doc, min_delta=-1)


def test_diff_from_document_rejects_list():
    with pytest.raises(erd.RegressionError):
        erd.diff_from_document([1, 2])


def test_diff_from_document_rejects_bad_directions():
    doc = {"directions": "nope",
           "baseline": {"run_name": "b", "metrics": {"x": 1}},
           "candidate": {"run_name": "c", "metrics": {"x": 2}}}
    with pytest.raises(erd.RegressionError):
        erd.diff_from_document(doc)


def test_run_name_defaults_to_side_label():
    d = erd.compare_runs({"metrics": {"x": 1.0}}, {"metrics": {"x": 1.0}})
    assert d["baseline_run"] == "baseline"
    assert d["candidate_run"] == "candidate"


# ---------- summarise ----------

def test_summarise_row_shape():
    rows = erd.summarise(erd.compare_runs(BASE, CAND))
    assert rows[0]["metric"] == "acc"
    assert set(rows[0]) == {"metric", "baseline", "candidate", "delta",
                            "test", "p_value", "p_adjusted", "verdict"}
    assert len(rows) == 1


def test_summarise_includes_new_and_dropped():
    d = erd.compare_runs(run("b", {"gone": 1.0}), run("c", {"fresh": 2.0}))
    rows = {r["metric"]: r for r in erd.summarise(d)}
    assert rows["gone"]["verdict"] == "dropped"
    assert rows["fresh"]["verdict"] == "new"


# ---------- render_markdown ----------

def test_markdown_headers_and_gates():
    md = erd.render_markdown(erd.compare_runs(BASE, CAND, alpha=0.01))
    assert md.startswith("## Eval regression diff —")
    assert "synth-base-2026-12-01 → synth-cand-2026-12-21" in md
    assert "alpha = 0.01" in md
    assert "| metric | baseline | candidate |" in md


def test_markdown_title_heading():
    md = erd.render_markdown(erd.compare_runs(BASE, CAND, title="W528 gate"))
    assert md.startswith("# W528 gate\n")


def test_markdown_blocking_callout():
    md = erd.render_markdown(erd.compare_runs(BASE, CAND))
    assert "**BLOCKING regressions:** `acc`" in md


def test_markdown_clean_callout():
    md = erd.render_markdown(erd.compare_runs(CAND, BASE))
    assert "No statistically significant regressions." in md


def test_markdown_escapes_html_in_names():
    base = run("b<x>", {"&acc": 0.5})
    cand = run("c", {"&acc": 0.5})
    md = erd.render_markdown(erd.compare_runs(base, cand))
    assert html.escape("b<x>") in md
    assert html.escape("&acc") in md
    assert "<x>" not in md


def test_markdown_pipe_in_metric_escaped():
    md = erd.render_markdown(erd.compare_runs(
        run("b", {"a|b": 0.5}), run("c", {"a|b": 0.5})))
    assert "a\\|b" in md


def test_markdown_delta_sign():
    md = erd.render_markdown(erd.compare_runs(BASE, CAND))
    assert "-0.18" in md


def test_markdown_counts_line():
    md = erd.render_markdown(erd.compare_runs(BASE, CAND))
    assert "significant_regression × 1" in md


def test_markdown_rejects_envelope_missing_keys():
    with pytest.raises(erd.RegressionError):
        erd.render_markdown({"baseline_run": "b"})


def test_markdown_deterministic():
    a = erd.render_markdown(erd.compare_runs(BASE, CAND, title="t"))
    b = erd.render_markdown(erd.compare_runs(BASE, CAND, title="t"))
    assert a == b


def test_compare_deterministic_full_envelope():
    d1 = erd.compare_runs(BASE, CAND, directions={"q": "lower"})
    d2 = erd.compare_runs(BASE, CAND, directions={"q": "lower"})
    assert d1 == d2


def test_metric_order_baseline_first():
    base = run("b", {"zeta": 1.0, "alpha": 1.0})
    cand = run("c", {"mid": 1.0, "alpha": 1.0, "zeta": 1.0})
    d = erd.compare_runs(base, cand)
    assert [r["metric"] for r in d["verdicts"]] == ["zeta", "alpha", "mid"]
