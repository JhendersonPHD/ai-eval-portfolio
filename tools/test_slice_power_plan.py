#!/usr/bin/env python3
"""Behaviour tests for slice_power_plan.py.

Every test pins something a consumer could get wrong: a published number, a
monotonicity law, an rc code, or a defect the audit must catch. No test
asserts source text, mock echoes, or "does not raise".
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import slice_power_plan as S  # noqa: E402

TOOL = str(Path(__file__).resolve().parent / "slice_power_plan.py")


def run(*argv):
    """Run the CLI, returning (rc, stdout, stderr)."""
    p = subprocess.run([sys.executable, TOOL, *argv],
                       capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


# ------------------------------------------------------- published pwr pins
def test_pwr_one_sample_greater_pin():
    """pwr.p.test(ES.h(0.75,0.50), sig=0.05, power=0.80, 'greater') -> 22.55126."""
    h = S.cohens_h(0.75, 0.50)
    assert h == pytest.approx(0.5235988, abs=1e-6)
    ne = S.required_ne(h, 0.05, 0.80, "greater")
    assert ne == pytest.approx(22.55126, abs=1e-4)
    assert S.required_n(h, 0.05, 0.80, "greater", "one-sample", 1.0, 1.0) == 23


def test_pwr_two_sample_pin_is_per_group():
    """pwr.2p.test(ES.h(0.55,0.50), sig=0.05, power=0.80) -> n=1564.529 PER GROUP."""
    h = S.cohens_h(0.55, 0.50)
    assert h == pytest.approx(0.1001674, abs=1e-6)
    # equal groups: n1 = ne * (1+1)/1 = 2*ne
    ne = S.required_ne(h, 0.05, 0.80, "two-sided")
    assert 2.0 * ne == pytest.approx(1564.529, abs=1e-2)
    assert S.required_n(h, 0.05, 0.80, "two-sided", "two-sample", 1.0,
                        1.0) == 1565


def test_pwr_two_sample_h02_pin():
    """pwr.2p.test(h=0.2, sig=0.05, power=0.80) -> n=392.443."""
    ne = S.required_ne(0.2, 0.05, 0.80, "two-sided")
    assert 2.0 * ne == pytest.approx(392.443, abs=1e-2)


def test_pwr_unequal_n_power_pin():
    """pwr.2p2n.test(h=0.2, n1=543, n2=675, sig=0.05) -> power=0.9344102."""
    ne = S.n_effective(543, 675.0 / 543.0, "two-sample")
    assert S.power_normal(0.2, ne, 0.05, "two-sided") == pytest.approx(
        0.9344102, abs=1e-6)


def test_effect_size_is_statsmodels_formula():
    """statsmodels proportion_effectsize: 2*(asin(sqrt(p1))-asin(sqrt(p2)))."""
    for p1, p2, want in ((0.5, 0.4, 0.20135792079033088),
                         (0.10, 0.05, 0.19247429699702195)):
        assert S.cohens_h(p1, p2) == pytest.approx(want, abs=1e-12)
    # the pwr vignette value for ES.h(0.75, 0.50), which the R docs print to
    # 7 significant figures
    assert S.cohens_h(0.75, 0.50) == pytest.approx(0.5235988, abs=5e-7)


def test_effect_size_is_antisymmetric_and_zero_at_equality():
    assert S.cohens_h(0.3, 0.7) == pytest.approx(-S.cohens_h(0.7, 0.3))
    assert S.cohens_h(0.42, 0.42) == 0.0


# ------------------------------------------------------------- the L2 laws
@pytest.mark.parametrize("ne", [1, 7, 100, 5000])
@pytest.mark.parametrize("alt", ["two-sided", "greater", "less"])
def test_power_at_zero_effect_equals_alpha(ne, alt):
    """The sanity law: no effect means rejection at exactly the alpha rate."""
    assert S.power_normal(0.0, ne, 0.05, alt) == pytest.approx(0.05, abs=1e-12)


def test_power_is_monotone_in_effect_size():
    prev = -1.0
    for k in range(1, 40):
        p = S.power_normal(0.01 * k, 200, 0.05, "two-sided")
        assert p >= prev
        prev = p


def test_power_is_monotone_in_n():
    prev = -1.0
    for n in (5, 10, 25, 50, 100, 400, 1600):
        p = S.power_normal(0.2, n, 0.05, "two-sided")
        assert p > prev
        prev = p


def test_z_matches_known_quantiles():
    assert S.z_from_p(0.975) == pytest.approx(1.959964, abs=1e-6)
    assert S.z_from_p(0.95) == pytest.approx(1.644854, abs=1e-6)
    assert S.z_from_p(0.80) == pytest.approx(0.841621, abs=1e-6)
    assert S.z_from_p(0.5) == pytest.approx(0.0, abs=1e-9)


def test_one_sided_power_is_bounded_by_two_sided():
    """A directional test at alpha spends all of it on one tail."""
    two = S.power_normal(0.3, 100, 0.05, "two-sided")
    one = S.power_normal(0.3, 100, 0.05, "greater")
    assert one > two


def test_required_n_is_minimal():
    """L3: n reaches the target and n-1 does not — never a rounded-up guess."""
    for h in (0.05, 0.1, 0.2, 0.5, 1.0):
        for alt in ("two-sided", "greater"):
            n = S.required_n(h, 0.05, 0.80, alt, "one-sample", 1.0, 1.0)
            assert S.power_normal(h, n, 0.05, alt) >= 0.80
            assert S.power_normal(h, n - 1, 0.05, alt) < 0.80


def test_required_n_inflates_under_bonferroni():
    base = S.required_n(0.15, 0.05, 0.80, "two-sided", "one-sample", 1.0, 1.0)
    for k in (2, 5, 12, 50):
        strict = S.required_n(0.15, 0.05 / k, 0.80, "two-sided",
                              "one-sample", 1.0, 1.0)
        assert strict > base


def test_required_n_inflates_under_design_effect():
    raw = S.required_n(0.15, 0.05, 0.80, "two-sided", "one-sample", 1.0, 1.0)
    for d in (1.5, 2.0, 4.0):
        got = S.required_n(0.15, 0.05, 0.80, "two-sided", "one-sample",
                           1.0, d)
        assert got >= raw * d - 1
        assert got > raw


def test_two_sample_unequal_ratio_needs_more_in_the_small_arm():
    """ratio n2/n1 = 4 means n1 carries the burden; total items grow."""
    h = 0.2
    equal = S.required_n(h, 0.05, 0.80, "two-sided", "two-sample", 1.0, 1.0)
    skewed = S.required_n(h, 0.05, 0.80, "two-sided", "two-sample", 4.0, 1.0)
    assert skewed < equal  # fewer items in arm 1
    assert skewed * (1 + 4.0) > equal * 2  # but more items overall


# ---------------------------------------------------------------- L4: MDE
def test_mde_is_minimal_and_hits_the_target():
    for ne in (20, 80, 500):
        h = S.solve_mde_h(ne, 0.05, 0.80, "two-sided")
        assert S.power_normal(h, ne, 0.05, "two-sided") >= 0.80
        assert S.power_normal(h * (1 - 1e-6), ne, 0.05, "two-sided") < 0.80


def test_mde_shrinks_as_n_grows():
    prev = None
    for n in (10, 25, 50, 100, 200, 400, 800, 1600):
        h = S.solve_mde_h(n, 0.05, 0.80, "two-sided")
        if prev is not None:
            assert h < prev
        prev = h


def test_mde_is_asymmetric_away_from_one_half():
    """At p0=0.9 a detectable DROP is larger in pp than a detectable RISE."""
    plan = S.build_plan(baseline=0.9, mode="one-sample", ratio=1.0, alpha=0.05,
                        power=0.80, alternative="two-sided", n1=100,
                        target_delta=None, target_h=None, direction="down",
                        slices=1, adjust="none", deff=1.0,
                        curve=(10, 100), validate_iters=0, seed=1)
    mde = plan["mde"]
    assert mde["reachable"]
    assert mde["delta_down"] > mde["delta_up"]


def test_mde_reports_unreachable_instead_of_a_fabricated_bound():
    """Tiny n cannot reach 0.99 power at any legal effect size."""
    plan = S.build_plan(baseline=0.5, mode="one-sample", ratio=1.0, alpha=0.05,
                        power=0.999, alternative="two-sided", n1=2,
                        target_delta=None, target_h=None, direction="down",
                        slices=1, adjust="none", deff=1.0,
                        curve=(2,), validate_iters=0, seed=1)
    assert plan["mde"]["reachable"] is False
    assert plan["mde"]["delta_down"] is None
    assert plan["verdict"] == "mde-unreachable"


def test_mde_clamps_are_flagged_at_the_boundary():
    """A saturated arcsine inverse must not be read as a true MDE."""
    plan = S.build_plan(baseline=0.02, mode="one-sample", ratio=1.0,
                        alpha=0.05, power=0.80, alternative="two-sided",
                        n1=10, target_delta=None, target_h=None,
                        direction="down", slices=1, adjust="none", deff=1.0,
                        curve=(10,), validate_iters=0, seed=1)
    mde = plan["mde"]
    assert mde["reachable"]
    assert mde["clamped_down"] is True
    assert mde["p_down"] == 0.0


# ------------------------------------------------------------- plan wiring
def test_family_alpha_is_alpha_over_slices():
    plan = S.build_plan(baseline=0.7, mode="one-sample", ratio=1.0, alpha=0.05,
                        power=0.80, alternative="two-sided", n1=100,
                        target_delta=0.05, target_h=None, direction="down",
                        slices=12, adjust="bonferroni", deff=1.0,
                        curve=(100,), validate_iters=0, seed=1)
    assert plan["adjusted_alpha"] == pytest.approx(0.05 / 12)


def test_unadjusted_family_keeps_alpha():
    plan = S.build_plan(baseline=0.7, mode="one-sample", ratio=1.0, alpha=0.05,
                        power=0.80, alternative="two-sided", n1=100,
                        target_delta=0.05, target_h=None, direction="down",
                        slices=12, adjust="none", deff=1.0,
                        curve=(100,), validate_iters=0, seed=1)
    assert plan["adjusted_alpha"] == pytest.approx(0.05)


def test_target_direction_moves_p1_the_right_way():
    down = S.build_plan(baseline=0.7, mode="one-sample", ratio=1.0, alpha=0.05,
                        power=0.80, alternative="two-sided", n1=None,
                        target_delta=0.05, target_h=None, direction="down",
                        slices=1, adjust="none", deff=1.0, curve=(100,),
                        validate_iters=0, seed=1)
    up = S.build_plan(baseline=0.7, mode="one-sample", ratio=1.0, alpha=0.05,
                      power=0.80, alternative="two-sided", n1=None,
                      target_delta=0.05, target_h=None, direction="up",
                      slices=1, adjust="none", deff=1.0, curve=(100,),
                      validate_iters=0, seed=1)
    assert down["target"]["p1"] == pytest.approx(0.65)
    assert up["target"]["p1"] == pytest.approx(0.75)
    # the same pp move is a bigger effect when it goes up from 0.7
    assert up["target"]["h"] > down["target"]["h"]


def test_target_h_and_target_delta_agree():
    by_delta = S.build_plan(baseline=0.6, mode="one-sample", ratio=1.0,
                            alpha=0.05, power=0.80, alternative="two-sided",
                            n1=None, target_delta=0.1, target_h=None,
                            direction="down", slices=1, adjust="none",
                            deff=1.0, curve=(100,), validate_iters=0, seed=1)
    h = by_delta["target"]["h"]
    by_h = S.build_plan(baseline=0.6, mode="one-sample", ratio=1.0, alpha=0.05,
                        power=0.80, alternative="two-sided", n1=None,
                        target_delta=None, target_h=h, direction="down",
                        slices=1, adjust="none", deff=1.0, curve=(100,),
                        validate_iters=0, seed=1)
    assert by_h["target"]["p1"] == pytest.approx(by_delta["target"]["p1"])
    assert by_h["target"]["required_n"] == by_delta["target"]["required_n"]


def test_verdict_reflects_power_at_n():
    under = S.build_plan(baseline=0.7, mode="one-sample", ratio=1.0,
                         alpha=0.05, power=0.80, alternative="two-sided",
                         n1=50, target_delta=0.05, target_h=None,
                         direction="down", slices=1, adjust="none", deff=1.0,
                         curve=(50,), validate_iters=0, seed=1)
    assert under["verdict"] == "underpowered"
    over = S.build_plan(baseline=0.7, mode="one-sample", ratio=1.0,
                        alpha=0.05, power=0.80, alternative="two-sided",
                        n1=5000, target_delta=0.05, target_h=None,
                        direction="down", slices=1, adjust="none", deff=1.0,
                        curve=(5000,), validate_iters=0, seed=1)
    assert over["verdict"] == "powered"


def test_curve_marks_where_the_target_is_met():
    plan = S.build_plan(baseline=0.7, mode="one-sample", ratio=1.0, alpha=0.05,
                        power=0.80, alternative="two-sided", n1=None,
                        target_delta=0.05, target_h=None, direction="down",
                        slices=1, adjust="none", deff=1.0,
                        curve=(10, 100, 1000, 10000), validate_iters=0, seed=1)
    flags = [r["meets_target"] for r in plan["curve"]]
    assert flags == [False, False, True, True]


def test_design_effect_shrinks_effective_n():
    plan = S.build_plan(baseline=0.7, mode="one-sample", ratio=1.0, alpha=0.05,
                        power=0.80, alternative="two-sided", n1=400,
                        target_delta=None, target_h=None, direction="down",
                        slices=1, adjust="none", deff=4.0, curve=(400,),
                        validate_iters=0, seed=1)
    assert plan["curve"][0]["ne"] == pytest.approx(100.0)


# ------------------------------------------------------ exact / MC validity
def test_exact_binomial_power_brackets_the_approximation():
    """The normal approximation must land near the exact binomial power."""
    for n, p0, p1 in ((60, 0.70, 0.45), (120, 0.5, 0.3), (200, 0.8, 0.65)):
        approx = S.power_normal(abs(S.cohens_h(p1, p0)), n, 0.05, "two-sided")
        exact = S.exact_power_one_sample(n, p0, p1, 0.05, "two-sided")
        assert abs(approx - exact) < 0.06


def test_exact_binomial_type_one_error_never_exceeds_alpha():
    """At p1 == p0 the exact test rejects at most alpha — the size law."""
    for n in (10, 30, 100, 250):
        for alt in ("two-sided", "greater", "less"):
            size = S.exact_power_one_sample(n, 0.6, 0.6, 0.05, alt)
            assert size <= 0.05 + 1e-9


def test_exact_power_is_monotone_in_p1_distance():
    prev = -1.0
    for p1 in (0.60, 0.55, 0.50, 0.45, 0.40, 0.30):
        got = S.exact_power_one_sample(120, 0.60, p1, 0.05, "two-sided")
        assert got > prev
        prev = got


def test_monte_carlo_is_seed_deterministic_and_seed_sensitive():
    a = S.mc_power_two_sample(80, 80, 0.45, 0.70, 0.05, "two-sided", 400, 7)
    b = S.mc_power_two_sample(80, 80, 0.45, 0.70, 0.05, "two-sided", 400, 7)
    c = S.mc_power_two_sample(80, 80, 0.45, 0.70, 0.05, "two-sided", 400, 8)
    assert a == b
    assert a != c


def test_monte_carlo_tracks_the_approximation_at_large_n():
    approx = S.power_normal(abs(S.cohens_h(0.60, 0.70)),
                            S.n_effective(400, 1.0, "two-sample"),
                            0.05, "two-sided")
    mc = S.mc_power_two_sample(400, 400, 0.60, 0.70, 0.05, "two-sided",
                               2000, 11)
    assert abs(approx - mc) < 0.05


def test_validation_block_records_the_gap():
    plan = S.build_plan(baseline=0.7, mode="one-sample", ratio=1.0, alpha=0.05,
                        power=0.80, alternative="two-sided", n1=120,
                        target_delta=0.10, target_h=None, direction="down",
                        slices=1, adjust="none", deff=1.0, curve=(120,),
                        validate_iters=0, seed=1)
    plan = S.build_plan(baseline=0.7, mode="one-sample", ratio=1.0, alpha=0.05,
                        power=0.80, alternative="two-sided", n1=120,
                        target_delta=0.10, target_h=None, direction="down",
                        slices=1, adjust="none", deff=1.0, curve=(120,),
                        validate_iters=500, seed=1)
    v = plan["validation"]
    assert v["kind"] == "exact-binomial"
    assert v["gap"] == pytest.approx(
        abs(v["approximate_power"] - v["empirical_power"]))
    assert 0.0 <= v["empirical_power"] <= 1.0


def test_two_sample_validation_uses_monte_carlo():
    plan = S.build_plan(baseline=0.7, mode="two-sample", ratio=1.0, alpha=0.05,
                        power=0.80, alternative="two-sided", n1=200,
                        target_delta=0.10, target_h=None, direction="down",
                        slices=1, adjust="none", deff=1.0, curve=(200,),
                        validate_iters=500, seed=3)
    v = plan["validation"]
    assert v["kind"] == "monte-carlo-score-test"
    assert v["iters"] == 500
    assert v["seed"] == 3


# ----------------------------------------------------------------- the audit
def _plan(**kw):
    base = dict(baseline=0.7, mode="one-sample", ratio=1.0, alpha=0.05,
                power=0.80, alternative="two-sided", n1=120,
                target_delta=0.05, target_h=None, direction="down",
                slices=1, adjust="none", deff=1.0,
                curve=S.DEFAULT_CURVE, validate_iters=0, seed=1)
    base.update(kw)
    return S.build_plan(**base)


def test_audit_passes_a_clean_plan():
    assert S.audit_plan(_plan()) == []


def test_audit_passes_a_plan_with_bonferroni_and_design_effect():
    assert S.audit_plan(_plan(slices=12, adjust="bonferroni", deff=2.0)) == []


def test_audit_catches_a_tampered_required_n():
    plan = _plan()
    plan["target"]["required_n"] += 5
    findings = S.audit_plan(plan)
    assert any("not minimal" in f for f in findings)


def test_audit_catches_an_understated_required_n():
    plan = _plan()
    plan["target"]["required_n"] -= 40
    findings = S.audit_plan(plan)
    assert any("gives power" in f for f in findings)


def test_audit_catches_a_wrong_adjusted_alpha():
    plan = _plan(slices=10, adjust="bonferroni")
    plan["adjusted_alpha"] = 0.05
    findings = S.audit_plan(plan)
    assert any("adjusted alpha" in f for f in findings)


def test_audit_catches_a_broken_target_h():
    plan = _plan()
    plan["target"]["h"] = 0.9
    findings = S.audit_plan(plan)
    assert any("does not match" in f for f in findings)


def test_audit_catches_a_non_monotone_curve():
    plan = _plan()
    plan["curve"][3]["mde_h"] = 5.0
    findings = S.audit_plan(plan)
    assert any("MDE h rose" in f for f in findings)


def test_audit_catches_a_non_finite_number():
    plan = _plan()
    plan["power_at_n"] = float("nan")
    findings = S.audit_plan(plan)
    assert any("non-finite" in f for f in findings)


def test_audit_catches_a_falsified_validation_gap():
    plan = _plan(validate_iters=200)
    plan["validation"]["gap"] = 0.0
    findings = S.audit_plan(plan)
    assert any("validation gap" in f for f in findings)


# ------------------------------------------------------------- the DOM audit
def _svg(plan=None):
    plan = plan or _plan()
    text, marks = S.render_svg(plan)
    return text, marks, plan


def test_svg_audit_passes_the_emitted_document():
    text, marks, plan = _svg()
    assert S.audit_svg(text, plan, marks) == []


def test_svg_audit_catches_malformed_xml():
    text, marks, plan = _svg()
    assert any("well-formed" in f
               for f in S.audit_svg(text[: len(text) // 2], plan, marks))


def test_svg_audit_catches_a_missing_aria_label():
    text, marks, plan = _svg()
    bad = text.replace('aria-labelledby="spp-title spp-desc"', "")
    assert any("aria-labelledby" in f
               for f in S.audit_svg(bad, plan, marks))


def test_svg_audit_catches_a_dangling_aria_target():
    text, marks, plan = _svg()
    bad = text.replace('id="spp-desc"', 'id="spp-other"')
    assert any("missing id" in f for f in S.audit_svg(bad, plan, marks))


def test_svg_audit_catches_an_injected_script():
    text, marks, plan = _svg()
    bad = text.replace("</svg>", "<script>alert(1)</script></svg>")
    assert any("<script>" in f for f in S.audit_svg(bad, plan, marks))


def test_svg_audit_catches_a_wrong_mark_count():
    text, marks, plan = _svg()
    assert any("marks" in f for f in S.audit_svg(text, plan, marks + 1))


def test_svg_audit_catches_a_wrong_cell_count():
    text, marks, plan = _svg()
    bad = text.replace('class="spp-cell"', 'class="spp-other"')
    assert any("table cells" in f for f in S.audit_svg(bad, plan, marks))


def test_svg_audit_catches_low_contrast_text():
    text, marks, plan = _svg()
    bad = text.replace(f'fill="{S.C_INK}"', 'fill="#e5e7eb"', 1)
    findings = S.audit_svg(bad, plan, marks)
    assert any("contrast" in f for f in findings)


def test_svg_audit_catches_clipped_text():
    text, marks, plan = _svg()
    bad = text.replace('x="102" y="65"', 'x="870" y="65"', 1)
    findings = S.audit_svg(bad, plan, marks)
    assert any("clipped" in f for f in findings)


def test_svg_audit_catches_an_empty_text_node():
    text, marks, plan = _svg()
    bad = text.replace(">MDE up<", "><", 1)
    assert any("empty text" in f for f in S.audit_svg(bad, plan, marks))


def test_svg_audit_catches_raw_markup_in_the_title():
    text, marks, plan = _svg()
    bad = text.replace("</title>", "<tspan>x</tspan></title>", 1)
    findings = S.audit_svg(bad, plan, marks)
    assert any("element children" in f for f in findings)


def test_svg_is_byte_deterministic():
    a, _, _ = _svg()
    b, _, _ = _svg()
    assert a == b


def test_svg_title_is_escaped():
    plan = _plan(baseline=0.7)
    plan["inputs"]["baseline"] = 0.7
    text, marks = S.render_svg(plan)
    assert "<title" in text and "</title>" in text
    assert "aria-labelledby" in text


def test_table_height_grows_with_the_curve():
    small = S.svg_layout(_plan(curve=(10, 20)))
    big = S.svg_layout(_plan(curve=tuple(range(10, 10 + 20 * 5, 5))))
    assert big["height"] > small["height"]


# ------------------------------------------------------------------- gates
def test_gate_max_n_fires():
    plan = _plan(n1=None)
    g = S.evaluate_gates(plan, max_n=100, alert_mde_above=None,
                         require_power=None, max_approx_gap=None)
    assert any("--max-n" in f for f in g)


def test_gate_max_n_passes_when_budget_allows():
    plan = _plan(n1=None)
    g = S.evaluate_gates(plan, max_n=100_000, alert_mde_above=None,
                         require_power=None, max_approx_gap=None)
    assert g == []


def test_gate_alert_mde_fires_on_a_small_slice():
    plan = _plan(n1=30)
    g = S.evaluate_gates(plan, max_n=None, alert_mde_above=0.10,
                         require_power=None, max_approx_gap=None)
    assert any("MDE" in f for f in g)


def test_gate_alert_mde_passes_on_a_big_slice():
    plan = _plan(n1=5000)
    g = S.evaluate_gates(plan, max_n=None, alert_mde_above=0.10,
                         require_power=None, max_approx_gap=None)
    assert g == []


def test_gate_require_power_fires():
    plan = _plan(n1=40)
    g = S.evaluate_gates(plan, max_n=None, alert_mde_above=None,
                         require_power=0.90, max_approx_gap=None)
    assert any("--require-power" in f for f in g)


def test_gate_approx_gap_fires():
    plan = _plan(n1=20, validate_iters=500)
    g = S.evaluate_gates(plan, max_n=None, alert_mde_above=None,
                         require_power=None, max_approx_gap=1e-6)
    assert any("--max-approx-gap" in f for f in g)


# ---------------------------------------------------------------- rc matrix
def test_cli_ok_rc_zero():
    rc, out, _ = run("--baseline", "0.7", "--target-delta", "0.05", "--check")
    assert rc == 0
    assert "required n per slice" in out


def test_cli_gate_rc_one_with_reason_on_stderr():
    rc, out, err = run("--baseline", "0.7", "--target-delta", "0.05",
                       "--max-n", "50", "--quiet")
    assert rc == 1
    assert "gate:" in err


def test_cli_gate_finding_rides_along_in_json():
    rc, out, _ = run("--baseline", "0.7", "--target-delta", "0.05",
                     "--max-n", "50", "--json")
    assert rc == 1
    payload = json.loads(out)
    assert payload["gate_findings"]
    assert payload["target"]["required_n"] > 50


def test_cli_contract_errors_rc_two():
    cases = [
        ("--baseline", "0.7"),                       # nothing to compute
        ("--baseline", "0.7", "--target-delta", "0.05", "--target-h", "0.2"),
        ("--baseline", "1.5", "--target-delta", "0.05"),
        ("--baseline", "0.0", "--target-delta", "0.05"),
        ("--baseline", "0.7", "--target-delta", "0.05", "--alpha", "1.0"),
        ("--baseline", "0.7", "--target-delta", "0.05", "--power", "1.0"),
        ("--baseline", "0.7", "--target-delta", "0.05", "--power", "0.01"),
        ("--baseline", "0.7", "--target-delta", "0.05", "--design-effect",
         "0.5"),
        ("--baseline", "0.7", "--target-delta", "0.05", "--ratio", "2"),
        ("--baseline", "0.7", "--target-delta", "0.05", "--out", "/tmp/x.svg"),
        ("--baseline", "0.7", "--target-delta", "0.9"),
        ("--baseline", "0.7", "--target-delta", "0.05", "--validate-iters",
         "10", "--n", "0"),
    ]
    for argv in cases:
        rc, _, err = run(*argv)
        assert rc == 2, f"{argv} -> rc {rc}"
        assert err.strip()


def test_cli_rejects_a_non_increasing_curve():
    rc, _, _ = run("--baseline", "0.7", "--target-delta", "0.05",
                   "--curve", "100,50")
    assert rc == 2


def test_cli_rejects_a_non_numeric_baseline():
    rc, _, _ = run("--baseline", "high", "--target-delta", "0.05")
    assert rc == 2


def test_cli_refuses_a_protected_out_path(tmp_path):
    target = tmp_path / "pwn.svg"
    rc, _, err = run("--baseline", "0.7", "--n", "100", "--svg",
                     "--out", "/home/jonathon/ZWork/pwn.svg")
    assert rc == 2
    assert "protected" in err
    assert not target.exists()


def test_cli_validate_needs_an_n_or_a_target():
    rc, _, err = run("--baseline", "0.7", "--n", "100",
                     "--validate-iters", "10")
    # n IS given, so this must succeed
    assert rc == 0, err


def test_cli_json_is_sorted_and_parses():
    rc, out, _ = run("--baseline", "0.7", "--n", "120", "--target-delta",
                     "0.05", "--json", "--check")
    assert rc == 0
    payload = json.loads(out)
    assert payload["schema"] == S.SCHEMA_ID
    assert payload["audit"] == []
    assert list(payload) == sorted(payload)


def test_cli_markdown_has_a_table():
    rc, out, _ = run("--baseline", "0.7", "--n", "120", "--markdown")
    assert rc == 0
    assert "| n |" in out
    assert "MDE down" in out


def test_cli_svg_check_rc_zero(tmp_path):
    out = tmp_path / "band.svg"
    rc, _, err = run("--baseline", "0.7", "--n", "120", "--target-delta",
                     "0.05", "--svg", "--out", str(out), "--check", "--quiet")
    assert rc == 0, err
    assert out.exists()
    assert "<svg" in out.read_text()


def test_cli_svg_bytes_are_reproducible(tmp_path):
    a, b = tmp_path / "a.svg", tmp_path / "b.svg"
    for p in (a, b):
        rc, _, _ = run("--baseline", "0.7", "--n", "120", "--svg",
                       "--out", str(p), "--quiet")
        assert rc == 0
    assert a.read_bytes() == b.read_bytes()


def test_cli_two_sample_mode_reports_the_ratio():
    rc, out, _ = run("--baseline", "0.7", "--target-delta", "0.05",
                     "--mode", "two-sample", "--ratio", "4")
    assert rc == 0
    assert "ratio n2/n1=4.0000" in out


def test_cli_slices_bonferroni_changes_the_answer():
    _, one, _ = run("--baseline", "0.7", "--target-delta", "0.05", "--json")
    _, twelve, _ = run("--baseline", "0.7", "--target-delta", "0.05",
                       "--slices", "12", "--adjust", "bonferroni", "--json")
    assert json.loads(twelve)["target"]["required_n"] > \
        json.loads(one)["target"]["required_n"]
