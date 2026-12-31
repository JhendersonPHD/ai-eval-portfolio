"""Unit tests: pairwise agreement, bootstrap CIs, rubric-swap sensitivity."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from judge_drift_check import (  # noqa: E402
    DECISION_BLOCK,
    RUBRIC_AB_ORDER,
    RUBRIC_BA_ORDER,
    RUBRIC_DROP_TIES,
    RUBRIC_FILE_ORDER,
    RUBRIC_VARIANTS,
    JudgmentSetError,
    alpha_band,
    alpha_bootstrap_ci,
    canonical_labels,
    cohen_kappa,
    evaluate,
    kappa_bootstrap_ci,
    load_tutor_fixture_parsed,
    pairwise_agreement,
    parse_judgment_set,
    rubric_labels,
    rubric_sensitivity,
)
from judge_drift_check.model import ALPHA_RELIABLE, ALPHA_TENTATIVE, BOOTSTRAP_SEED  # noqa: E402


# -- tutor fixture -----------------------------------------------------------


def test_tutor_fixture_parses():
    items, judgments = load_tutor_fixture_parsed()
    assert len(items) == 6
    assert len(judgments) == 30
    assert {j.rater for j in judgments} == {"judge-lincoln", "judge-lucas", "parent-dana"}


# -- Cohen's kappa -----------------------------------------------------------


def test_cohen_kappa_hand_computed_zero():
    # 4 pairs: po = 0.5, pe = 0.5 (balanced marginals) -> kappa = 0.
    pairs = [("a", "a"), ("b", "a"), ("a", "b"), ("b", "b")]
    assert cohen_kappa(pairs) == pytest.approx(0.0)


def test_cohen_kappa_perfect_is_one():
    assert cohen_kappa([("a", "a"), ("b", "b")]) == pytest.approx(1.0)


def test_cohen_kappa_empty_is_none():
    assert cohen_kappa([]) is None


def test_cohen_kappa_single_shared_category():
    # po == pe == 1: defined as 1.0 when observed agreement is perfect.
    assert cohen_kappa([("tie", "tie"), ("tie", "tie")]) == pytest.approx(1.0)


# -- pairwise agreement ------------------------------------------------------


def test_pairwise_agreement_tutor_fixture_pins():
    _items, judgments = load_tutor_fixture_parsed()
    rows = pairwise_agreement(canonical_labels(judgments))
    assert [(r.rater_a, r.rater_b, r.shared_items) for r in rows] == [
        ("judge-lincoln", "judge-lucas", 6),
        ("judge-lincoln", "parent-dana", 6),
        ("judge-lucas", "parent-dana", 6),
    ]
    lincoln_lucas = next(r for r in rows if r.rater_b == "judge-lucas")
    assert lincoln_lucas.alpha == pytest.approx(0.37142857142857144)
    assert lincoln_lucas.kappa == pytest.approx(0.33333333333333326)
    lincoln_dana = next(r for r in rows if r.rater_b == "parent-dana")
    assert lincoln_dana.alpha == pytest.approx(0.15384615384615385)
    assert lincoln_dana.kappa == pytest.approx(0.10000000000000003)
    lucas_dana = next(r for r in rows if (r.rater_a, r.rater_b) == ("judge-lucas", "parent-dana"))
    assert lucas_dana.alpha == pytest.approx(0.46341463414634154)
    assert lucas_dana.kappa == pytest.approx(0.42857142857142855)


def test_pairwise_agreement_kappa_differs_from_alpha():
    # kappa uses per-rater marginals, alpha pooled ones: for two raters with
    # unbalanced marginals the two statistics genuinely differ.
    _items, judgments = load_tutor_fixture_parsed()
    pair = next(
        r for r in pairwise_agreement(canonical_labels(judgments)) if r.rater_b == "judge-lucas"
    )
    assert abs(pair.alpha - pair.kappa) > 0.01


def test_pairwise_agreement_no_shared_items():
    rows = pairwise_agreement({("r1", "i1"): "a", ("r2", "i2"): "b"})
    assert len(rows) == 1
    assert rows[0].shared_items == 0
    assert rows[0].alpha is None and rows[0].kappa is None


def test_pairwise_agreement_single_rater_is_empty():
    assert pairwise_agreement({("r1", "i1"): "a"}) == []


# -- bootstrap CI ------------------------------------------------------------


def test_bootstrap_ci_is_deterministic():
    labels = {("r1", f"i{i}"): v for i, v in enumerate("abba", 1)}
    labels.update({("r2", f"i{i}"): v for i, v in enumerate("abaa", 1)})
    first = alpha_bootstrap_ci(labels, iterations=200, seed=42)
    second = alpha_bootstrap_ci(labels, iterations=200, seed=42)
    assert first == second
    assert first.valid == 200
    assert first.low <= first.high


def test_bootstrap_ci_zero_iterations_disables():
    ci = alpha_bootstrap_ci({("r1", "i1"): "a", ("r2", "i1"): "a"}, iterations=0)
    assert ci.point == pytest.approx(1.0)
    assert ci.low is None and ci.high is None and ci.valid == 0


def test_bootstrap_ci_tutor_fixture_pin():
    _items, judgments = load_tutor_fixture_parsed()
    ci = alpha_bootstrap_ci(canonical_labels(judgments), iterations=200, seed=20261223)
    assert ci.point == pytest.approx(0.29597701149425293)
    assert ci.low == pytest.approx(-0.25)
    assert ci.high == pytest.approx(1.0)


def test_kappa_bootstrap_needs_two_raters():
    _items, judgments = load_tutor_fixture_parsed()
    labels = canonical_labels(judgments)
    three = kappa_bootstrap_ci(labels, iterations=50)
    assert three.point is None and three.valid == 0
    two = kappa_bootstrap_ci(
        {k: v for k, v in labels.items() if k[0] != "parent-dana"}, iterations=50
    )
    assert two.point == pytest.approx(0.33333333333333326)
    assert two.valid == 50


# -- rubric sensitivity ------------------------------------------------------


def test_alpha_band():
    assert alpha_band(None) == "insufficient-raters"
    assert alpha_band(ALPHA_RELIABLE) == "reliable"
    assert alpha_band(ALPHA_TENTATIVE) == "tentative"
    assert alpha_band(ALPHA_TENTATIVE - 0.001) == "unreliable"


def test_rubric_labels_variants():
    doc = {
        "items": [{"id": "q1", "prompt": "p", "response_a": "a", "response_b": "b"}],
        "judgments": [
            {"item_id": "q1", "rater": "r", "presented_first": "response_a", "choice": "response_b"},
            {"item_id": "q1", "rater": "r", "presented_first": "response_b", "choice": "response_a"},
        ],
    }
    _items, judgments = parse_judgment_set(doc)
    assert rubric_labels(judgments, RUBRIC_AB_ORDER) == canonical_labels(judgments)
    assert rubric_labels(judgments, RUBRIC_AB_ORDER) == {("r", "q1"): "response_b"}
    assert rubric_labels(judgments, RUBRIC_BA_ORDER) == {("r", "q1"): "response_a"}
    assert rubric_labels(judgments, RUBRIC_FILE_ORDER) == {("r", "q1"): "response_b"}
    with pytest.raises(JudgmentSetError, match="unknown rubric variant"):
        rubric_labels(judgments, "nope")


def test_rubric_drop_ties_removes_ties():
    doc = {
        "items": [
            {"id": "q1", "prompt": "p", "response_a": "a", "response_b": "b"},
            {"id": "q2", "prompt": "p", "response_a": "a", "response_b": "b"},
        ],
        "judgments": [
            {"item_id": "q1", "rater": "r1", "presented_first": "response_a", "choice": "tie"},
            {"item_id": "q2", "rater": "r1", "presented_first": "response_a", "choice": "response_a"},
        ],
    }
    _items, judgments = parse_judgment_set(doc)
    assert rubric_labels(judgments, RUBRIC_DROP_TIES) == {("r1", "q2"): "response_a"}


def test_rubric_sensitivity_tutor_fixture_pins():
    _items, judgments = load_tutor_fixture_parsed()
    rows = rubric_sensitivity(judgments)
    assert [r.variant for r in rows] == list(RUBRIC_VARIANTS)
    assert rows[0].alpha_delta is None  # the default baseline
    by_variant = {r.variant: r for r in rows}
    assert by_variant[RUBRIC_BA_ORDER].alpha == pytest.approx(0.4473684210526315)
    assert by_variant[RUBRIC_BA_ORDER].alpha_delta == pytest.approx(0.1513914095583786)
    assert by_variant[RUBRIC_FILE_ORDER].alpha_delta == pytest.approx(0.0)
    assert by_variant[RUBRIC_DROP_TIES].alpha == pytest.approx(0.5263157894736843)
    assert by_variant[RUBRIC_DROP_TIES].alpha_delta == pytest.approx(0.23033877797943136)
    assert all(r.band == "unreliable" for r in rows)


# -- evaluate integration ----------------------------------------------------


def test_evaluate_tutor_panel():
    items, judgments = load_tutor_fixture_parsed()
    report = evaluate(items, judgments)
    assert report.decision == DECISION_BLOCK
    assert sorted(s.code for s in report.signals) == [
        "POS-002", "REL-001", "RUB-002", "VERB-002",
    ]
    assert report.score == 40 * 1 + 10 * 3 + 2 == 72
    assert len(report.agreement) == 3
    assert len(report.rubrics) == 4
    assert report.bootstrap is None and report.bootstrap_kappa is None


def test_evaluate_tutor_panel_with_bootstrap():
    items, judgments = load_tutor_fixture_parsed()
    report = evaluate(items, judgments, bootstraps=200)
    assert report.decision == DECISION_BLOCK
    assert {s.code for s in report.signals} == {
        "POS-002", "REL-001", "VERB-002", "RUB-002", "BOOT-001",
    }
    assert report.score == 40 * 1 + 10 * 4 + 2 == 82
    assert report.counts["signals_block"] == 1 and report.counts["signals_warn"] == 4
    assert report.bootstrap is not None and report.bootstrap.valid == 200
    # three raters: kappa is undefined, so its interval stays empty
    assert report.bootstrap_kappa is not None and report.bootstrap_kappa.valid == 0


# -- CI regression pins (wave 444) ---------------------------------------------


def test_alpha_ci_tutor_fixture_regression_pins():
    # Exact pins: tutor panel, 200 resamples, default seed. Any change to the
    # bootstrap law (resample size, percentile indices, seed) breaks these.
    items, judgments = load_tutor_fixture_parsed()
    report = evaluate(items, judgments, bootstraps=200)
    ci = report.bootstrap
    assert ci is not None
    assert ci.point == pytest.approx(0.29597701149425293)
    assert ci.low == pytest.approx(-0.25)
    assert ci.high == pytest.approx(1.0)
    assert (ci.level, ci.iterations, ci.valid) == (0.95, 200, 200)
    assert ci.seed == BOOTSTRAP_SEED


def test_kappa_ci_two_rater_subset_regression_pins():
    # Drop parent-dana -> exactly two raters, so kappa is defined and booted.
    _items, judgments = load_tutor_fixture_parsed()
    labels = {k: v for k, v in canonical_labels(judgments).items() if k[0] != "parent-dana"}
    ci = kappa_bootstrap_ci(labels, iterations=200)
    assert ci.point == pytest.approx(0.33333333333333326)
    assert ci.low == pytest.approx(0.0)
    assert ci.high == pytest.approx(1.0)
    assert ci.valid == 200


def test_ci_contains_point_across_seeds():
    _items, judgments = load_tutor_fixture_parsed()
    labels = canonical_labels(judgments)
    for seed in (1, 2, 3, BOOTSTRAP_SEED):
        ci = alpha_bootstrap_ci(labels, iterations=50, seed=seed)
        assert ci.low is not None and ci.high is not None
        assert ci.low <= ci.point <= ci.high


def test_ci_same_seed_is_identical():
    _items, judgments = load_tutor_fixture_parsed()
    labels = canonical_labels(judgments)
    first = alpha_bootstrap_ci(labels, iterations=50, seed=42)
    second = alpha_bootstrap_ci(labels, iterations=50, seed=42)
    assert (first.point, first.low, first.high, first.valid) == (
        second.point,
        second.low,
        second.high,
        second.valid,
    )


def test_ci_point_is_seed_independent():
    _items, judgments = load_tutor_fixture_parsed()
    labels = canonical_labels(judgments)
    assert (
        alpha_bootstrap_ci(labels, iterations=50, seed=11).point
        == alpha_bootstrap_ci(labels, iterations=50, seed=99).point
    )


def test_ci_percentile_levels_are_nested():
    # Percentile intervals nest: the 90% cut never exceeds the 95% cut.
    _items, judgments = load_tutor_fixture_parsed()
    labels = canonical_labels(judgments)
    ci90 = alpha_bootstrap_ci(labels, iterations=200, level=0.90)
    ci95 = alpha_bootstrap_ci(labels, iterations=200, level=0.95)
    assert ci90.low >= ci95.low
    assert ci90.high <= ci95.high


def test_cohen_kappa_pe_one_guard():
    # Both raters collapse onto one shared category: pe == 1, so the
    # ZeroDivision guard defines kappa as 1.0 when po == 1, else 0.0.
    assert cohen_kappa([("a", "a"), ("a", "a")]) == pytest.approx(1.0)
    assert cohen_kappa([("a", "a"), ("b", "a")]) == pytest.approx(0.0)


def test_kappa_bootstrap_ci_rater_count_guards():
    two = {("r1", "i1"): "a", ("r1", "i2"): "b", ("r2", "i1"): "a", ("r2", "i2"): "b"}
    ci = kappa_bootstrap_ci(two)
    assert ci.point is not None and ci.valid > 0

    one = {("r1", "i1"): "a"}
    ci = kappa_bootstrap_ci(one)
    assert ci.point is None and ci.low is None and ci.high is None and ci.valid == 0

    three = {("r1", "i1"): "a", ("r2", "i1"): "a", ("r3", "i1"): "a"}
    ci = kappa_bootstrap_ci(three)
    assert ci.point is None and ci.valid == 0


def test_alpha_bootstrap_ci_nan_guards():
    # Single rater: every draw and the point estimate are None -> valid=0 CI
    # shape, no NaN float leaks through.
    single = {("r1", "i1"): "a", ("r1", "i2"): "b"}
    ci = alpha_bootstrap_ci(single)
    assert ci.point is None and ci.low is None and ci.high is None and ci.valid == 0

    # iterations=0 disables the interval but keeps the point estimate.
    two = {("r1", "i1"): "a", ("r1", "i2"): "b", ("r2", "i1"): "a", ("r2", "i2"): "b"}
    ci = alpha_bootstrap_ci(two, iterations=0)
    assert ci.point is not None and ci.low is None and ci.high is None and ci.valid == 0


def test_rubric_sensitivity_single_rater_nan_guards():
    doc = {
        "items": [{"id": "q1", "prompt": "p", "response_a": "a", "response_b": "b"}],
        "judgments": [
            {"item_id": "q1", "rater": "solo", "presented_first": "response_a", "choice": "tie"},
            {"item_id": "q1", "rater": "solo", "presented_first": "response_b", "choice": "tie"},
        ],
    }
    _items, judgments = parse_judgment_set(doc)
    rows = rubric_sensitivity(judgments)
    assert [r.variant for r in rows] == list(RUBRIC_VARIANTS)
    for row in rows:
        assert row.alpha is None
        assert row.band == "insufficient-raters"
        assert row.alpha_delta is None
        assert row.pairable_items == 0


def test_rubric_ba_order_multi_judge_invariance():
    # BA-order rubric: the BA judgment wins per (rater, item) and the result
    # is invariant to file interleaving; distinct from the ab-order law.
    doc = {
        "items": [{"id": "q1", "prompt": "p", "response_a": "a", "response_b": "b"}],
        "judgments": [
            {"item_id": "q1", "rater": "r1", "presented_first": "response_a", "choice": "response_a"},
            {"item_id": "q1", "rater": "r1", "presented_first": "response_b", "choice": "response_b"},
            {"item_id": "q1", "rater": "r2", "presented_first": "response_a", "choice": "response_b"},
            {"item_id": "q1", "rater": "r2", "presented_first": "response_b", "choice": "response_a"},
        ],
    }
    _items, judgments = parse_judgment_set(doc)
    expected = {("r1", "q1"): "response_b", ("r2", "q1"): "response_a"}
    assert rubric_labels(judgments, RUBRIC_BA_ORDER) == expected
    assert rubric_labels(list(reversed(judgments)), RUBRIC_BA_ORDER) == expected
