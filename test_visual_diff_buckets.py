"""Behaviour tests for visual_diff_buckets.

No browser, no image library, no clock, no network. Two fixtures are literals
taken from this repo and pin the shipped defaults:

* ``CENSUS`` is every labelled row of ``ops/evals/pixel_diff_sweep_example.csv``
  (11 cases, 7 benign / 4 regressions) — the same data
  ``runs/pixel-diff-threshold-sweep/sweep.html`` reports as
  "best tradeoff t=0.05 (FPR 14.3% + missed 0.0% = 14.3%)". Tests here assert
  that the default pixel bounds reproduce that measured property, so editing a
  default re-earns a missed regression instead of silently hiding one.
* ``WEBDEV_CLS`` pins the published Core Web Vitals boundaries and the
  boundary convention inherited from
  ``ops/evals/multi_viewport_cls_scorecard.py`` (``<= good`` good, ``> poor``
  poor), so the lane keeps one CLS ladder and one tie-break rule.
"""
from __future__ import annotations

import itertools
import json

import pytest

import visual_diff_buckets as vdb

# (case, diff_ratio, is_regression) verbatim from the repo CSV.
CENSUS = [
    ("checkout_hero", 0.01, 0),
    ("checkout_form", 0.03, 0),
    ("nav_bar", 0.02, 0),
    ("nav_bar_state", 0.04, 0),
    ("footer_links", 0.01, 0),
    ("footer_typography", 0.02, 0),
    ("promo_banner", 0.45, 0),
    ("search_hero", 0.86, 1),
    ("search_results", 0.91, 1),
    ("hero_gradient", 0.78, 1),
    ("subtle_typography", 0.08, 1),
]

CLS_GRID = [0.0, 0.05, 0.099, 0.1, 0.101, 0.2, 0.249, 0.25, 0.251, 0.4, 1.2]
DIFF_GRID = [0.0, 0.01, 0.049, 0.05, 0.051, 0.3, 0.749, 0.75, 0.751, 0.9, 1.0]


def obs(cls=0.0, ratio=0.0, **extra):
    o = {"layout_shift": cls, "diff_ratio": ratio}
    o.update(extra)
    return o


def codes(rep):
    return {f["code"] for f in rep["findings"]}


def sev(rep, code):
    return [f for f in rep["findings"] if f["code"] == code][0]["severity"]


# --------------------------------------------------------------- happy path

def test_both_clean_passes():
    rep = vdb.classify(obs(cls=0.02, ratio=0.005))
    assert rep["tier"] == vdb.PASS
    assert rep["findings"] == []
    assert rep["drivers"] == []
    assert rep["measured"] == {"layout_shift": True, "pixel_diff": True}


def test_report_identity_fields():
    rep = vdb.classify(obs(target="/checkout", viewport="mobile-390"))
    assert rep["schema"] == vdb.SCHEMA
    assert rep["version"] == vdb.VERSION
    assert rep["target"] == "/checkout"
    assert rep["viewport"] == "mobile-390"
    assert rep["metrics"]["pixel_diff"]["value"] == pytest.approx(0.0)


def test_thresholds_are_recorded_in_the_report():
    rep = vdb.classify(obs(), diff_pass_at_most=0.1, diff_regression_above=0.6)
    assert rep["thresholds"] == {"cls_good_at_most": 0.10, "cls_poor_above": 0.25,
                                 "diff_pass_at_most": 0.1, "diff_regression_above": 0.6}


# ------------------------------------------------------------ CLS banding

@pytest.mark.parametrize("value", [0.0, 0.05, 0.099, 0.1])
def test_cls_at_or_below_good_bound_is_good(value):
    assert vdb.band_layout_shift(value)[0] == vdb.GOOD


@pytest.mark.parametrize("value", [0.101, 0.2, 0.249, 0.25])
def test_cls_above_good_but_at_poor_bound_is_needs_improvement(value):
    assert vdb.band_layout_shift(value)[0] == vdb.NEEDS_IMPROVEMENT


@pytest.mark.parametrize("value", [0.251, 0.4, 1.2])
def test_cls_above_poor_bound_is_poor(value):
    assert vdb.band_layout_shift(value)[0] == vdb.POOR


def test_cls_boundaries_match_the_incumbent_scorecard_convention():
    # multi_viewport_cls_scorecard._band: value <= good_at_most -> good,
    # value > poor_above -> poor. Exactly 0.25 must be needs_improvement here too,
    # or the lane ships two CLS ladders.
    assert vdb.band_layout_shift(0.25) == (vdb.NEEDS_IMPROVEMENT, vdb.INSPECT)
    assert vdb.band_layout_shift(0.1) == (vdb.GOOD, vdb.PASS)
    assert vdb.band_layout_shift(0.251)[1] == vdb.REGRESSION


def test_cls_needs_improvement_only_because_of_cls_is_inspect():
    rep = vdb.classify(obs(cls=0.2, ratio=0.0))
    assert rep["tier"] == vdb.INSPECT
    assert rep["drivers"] == ["layout_shift"]
    assert "layout_shift_needs_improvement" in codes(rep)


def test_cls_poor_is_a_regression_driven_by_layout_shift():
    rep = vdb.classify(obs(cls=0.31, ratio=0.0))
    assert rep["tier"] == vdb.REGRESSION
    assert rep["drivers"] == ["layout_shift"]
    assert rep["totals"]["violations"] == 1
    assert sev(rep, "layout_shift_poor") == vdb.VIOLATION


def test_cls_zero_and_cls_large_are_banded_on_the_same_scale():
    # CLS is a unitless score, not a percentage: 1.2 is terrible, not "1.2%".
    assert vdb.band_layout_shift(1.2) == (vdb.POOR, vdb.REGRESSION)


@pytest.mark.parametrize("cls", CLS_GRID)
def test_layout_shift_metric_tier_tracks_band(cls):
    rep = vdb.classify(obs(cls=cls, ratio=0.0))
    band = rep["metrics"]["layout_shift"]["band"]
    if band == vdb.GOOD:
        assert rep["tier"] == vdb.PASS
    elif band == vdb.POOR:
        assert rep["tier"] == vdb.REGRESSION
    else:
        assert rep["tier"] == vdb.INSPECT


# --------------------------------------------------------- pixel-diff banding

@pytest.mark.parametrize("ratio", [0.0, 0.01, 0.049, 0.05])
def test_ratio_at_or_below_pass_bound_is_within_tolerance(ratio):
    assert vdb.band_pixel_diff(ratio) == (vdb.PASS, "within_tolerance")


@pytest.mark.parametrize("ratio", [0.051, 0.3, 0.749, 0.75])
def test_ratio_above_pass_but_at_regression_bound_is_ambiguous(ratio):
    assert vdb.band_pixel_diff(ratio) == (vdb.INSPECT, "ambiguous_change")


@pytest.mark.parametrize("ratio", [0.751, 0.9, 1.0])
def test_ratio_above_regression_bound_is_extensive(ratio):
    assert vdb.band_pixel_diff(ratio) == (vdb.REGRESSION, "extensive_change")


@pytest.mark.parametrize("diff", [0.0, 0.01, 0.049, 0.05, 0.051, 0.3, 0.749,
                                  0.75, 0.751, 0.9, 1.0], ids=str)
def test_diff_metric_bands_alone_when_layout_is_stable(diff):
    rep = vdb.classify(obs(cls=0.0, ratio=diff))
    expected = vdb.band_pixel_diff(diff)[0]
    # A repaint with zero shift only ever reaches inspect: the disagreement note
    # is informational, so an extensive diff is the sole violation path.
    assert rep["tier"] == (vdb.PASS if expected == vdb.PASS else expected)


def test_extensive_diff_is_a_regression_with_pixel_driver():
    rep = vdb.classify(obs(cls=0.01, ratio=0.86))
    assert rep["tier"] == vdb.REGRESSION
    assert rep["drivers"] == ["pixel_diff"]
    assert sev(rep, "pixel_diff_extensive") == vdb.VIOLATION


def test_ambiguous_diff_is_inspect_and_names_the_ambiguity():
    rep = vdb.classify(obs(cls=0.01, ratio=0.30))
    assert rep["tier"] == vdb.INSPECT
    assert rep["totals"]["violations"] == 0
    assert rep["totals"]["advisories"] == 1
    assert "pixel_diff_ambiguous" in codes(rep)


def test_both_metrics_breach_and_both_are_drivers():
    rep = vdb.classify(obs(cls=0.5, ratio=0.9))
    assert rep["tier"] == vdb.REGRESSION
    assert rep["drivers"] == ["layout_shift", "pixel_diff"]
    assert rep["totals"]["violations"] == 2


# ------------------------------------------------------- defaults vs repo data

def test_default_pass_bound_is_the_measured_best_tradeoff():
    assert vdb.DEFAULT_DIFF_PASS_AT_MOST == 0.05


@pytest.mark.parametrize("case,ratio,label", CENSUS)
def test_no_labelled_regression_in_the_repo_census_is_graded_pass(case, ratio, label):
    rep = vdb.classify(obs(cls=0.0, ratio=ratio), target=case)
    if label:
        assert rep["tier"] != vdb.PASS, f"{case} is a labelled regression but passed"


@pytest.mark.parametrize("case,ratio,label", CENSUS)
def test_every_benign_case_at_or_below_the_pass_bound_is_clean(case, ratio, label):
    rep = vdb.classify(obs(cls=0.0, ratio=ratio), target=case)
    if not label and ratio <= vdb.DEFAULT_DIFF_PASS_AT_MOST:
        assert rep["tier"] == vdb.PASS


def test_census_false_positive_rate_matches_the_sweep_headline():
    # sweep.html: "best tradeoff t=0.05 (FPR 14.3% + missed 0.0% ...)".
    # 14.3% of 7 benign cases = exactly one case flagged, and zero of the 4
    # regressions may be missed (graded pass).
    benign = [(c, r) for c, r, l in CENSUS if not l]
    regressions = [(c, r) for c, r, l in CENSUS if l]
    flagged = [c for c, r in benign
               if vdb.classify(obs(cls=0.0, ratio=r))["tier"] != vdb.PASS]
    missed = [c for c, r in regressions
              if vdb.classify(obs(cls=0.0, ratio=r))["tier"] == vdb.PASS]
    assert flagged == ["promo_banner"]
    assert missed == []
    assert round(100.0 * len(flagged) / len(benign), 1) == 14.3


def test_the_inspect_tier_is_load_bearing_on_the_census():
    # The reason a pass/fail gate is not enough: the benign 45% promo banner and
    # the true 8% typography regression are labelled differently but are
    # indistinguishable by pixels alone, so both must land in `inspect` rather
    # than one being called a regression and the other a pass.
    benign = vdb.classify(obs(cls=0.0, ratio=0.45), target="promo_banner")
    real = vdb.classify(obs(cls=0.0, ratio=0.08), target="subtle_typography")
    assert benign["tier"] == real["tier"] == vdb.INSPECT
    assert benign["metrics"]["pixel_diff"]["band"] == "ambiguous_change"


# ----------------------------------------------------------- unmeasured law

def test_missing_cls_caps_the_verdict_at_inspect():
    rep = vdb.classify({"diff_ratio": 0.0})
    assert rep["tier"] == vdb.INSPECT
    assert rep["metrics"]["layout_shift"] == {"value": None, "band": None,
                                              "tier": vdb.INSPECT}
    assert rep["drivers"] == ["layout_shift"]
    assert sev(rep, "layout_shift_unmeasured") == vdb.ADVISORY


def test_missing_pixel_diff_caps_the_verdict_at_inspect():
    rep = vdb.classify({"layout_shift": 0.01})
    assert rep["tier"] == vdb.INSPECT
    assert rep["metrics"]["pixel_diff"]["value"] is None
    assert rep["drivers"] == ["pixel_diff"]
    assert sev(rep, "pixel_diff_unmeasured") == vdb.ADVISORY


def test_explicit_none_layout_shift_is_unmeasured_not_zero():
    # 0.0 means "measured, perfectly stable"; None means "we did not look".
    # Collapsing them is how a run without performance traces ships green.
    assert vdb.classify({"layout_shift": 0.0, "diff_ratio": 0.0})["tier"] == vdb.PASS
    assert vdb.classify({"layout_shift": None, "diff_ratio": 0.0})["tier"] == vdb.INSPECT


def test_unmeasured_does_not_mask_a_real_regression():
    rep = vdb.classify({"layout_shift": 0.9, "diff_ratio": 0.0})
    assert rep["tier"] == vdb.REGRESSION
    assert rep["drivers"] == ["layout_shift"]


def test_nothing_measured_at_all_raises():
    with pytest.raises(vdb.DiffBucketError, match="nothing was measured"):
        vdb.classify({})
    with pytest.raises(vdb.DiffBucketError, match="nothing was measured"):
        vdb.classify({"layout_shift": None, "target": "/x"})


def test_unmeasured_never_produces_a_fourth_state():
    for o in ({"layout_shift": 0.0, "diff_ratio": 0.0}, {"layout_shift": 0.0},
              {"diff_ratio": 0.0}):
        assert vdb.classify(o)["tier"] in vdb.TIERS


# ---------------------------------------------------------------- units

def test_ambiguous_diff_field_is_refused_not_guessed():
    with pytest.raises(vdb.DiffBucketError, match="ambiguous field 'diff'"):
        vdb.classify({"layout_shift": 0.0, "diff": 0.05})


def test_unit_collision_is_refused():
    with pytest.raises(vdb.DiffBucketError, match="unit collision"):
        vdb.classify({"diff_ratio": 0.5, "diff_pct": 50.0, "layout_shift": 0.0})


def test_ratio_must_not_exceed_one_and_says_where_it_belongs():
    with pytest.raises(vdb.DiffBucketError, match="belongs in diff_pct"):
        vdb.classify({"layout_shift": 0.0, "diff_ratio": 50.0})


def test_pct_must_not_exceed_hundred():
    with pytest.raises(vdb.DiffBucketError, match="diff_pct must be within"):
        vdb.classify({"layout_shift": 0.0, "diff_pct": 101.0})


@pytest.mark.parametrize("cls,ratio,pct,pixels", [
    (0.0, 0.5, 50.0, 500),
    (0.1, 0.05, 5.0, 50),
    (0.3, 0.75, 75.0, 750),
])
def test_the_three_unit_spellings_normalise_identically(cls, ratio, pct, pixels):
    a = vdb.classify({"layout_shift": cls, "diff_ratio": ratio})
    b = vdb.classify({"layout_shift": cls, "diff_pct": pct})
    c = vdb.classify({"layout_shift": cls, "diff_pixels": pixels, "total_pixels": 1000})
    assert a["tier"] == b["tier"] == c["tier"]
    assert a["metrics"]["pixel_diff"]["value"] == pytest.approx(
        b["metrics"]["pixel_diff"]["value"])
    assert b["metrics"]["pixel_diff"]["value"] == pytest.approx(
        c["metrics"]["pixel_diff"]["value"])
    assert (a["metrics"]["pixel_diff"]["source"],
            b["metrics"]["pixel_diff"]["source"],
            c["metrics"]["pixel_diff"]["source"]) == ("diff_ratio", "diff_pct",
                                                      "diff_pixels")


def test_pixel_count_divides_by_declared_dimensions():
    rep = vdb.classify({"layout_shift": 0.0, "diff_pixels": 120,
                        "width": 1600, "height": 900})
    assert rep["metrics"]["pixel_diff"]["value"] == pytest.approx(120 / 1_440_000)
    assert rep["tier"] == vdb.PASS


def test_pixel_count_needs_a_denominator():
    with pytest.raises(vdb.DiffBucketError, match="total_pixels, or width and height"):
        vdb.classify({"layout_shift": 0.0, "diff_pixels": 10})
    with pytest.raises(vdb.DiffBucketError, match="total_pixels, or width and height"):
        vdb.classify({"layout_shift": 0.0, "diff_pixels": 10, "width": 1600})


def test_diff_pixels_larger_than_the_image_is_refused():
    with pytest.raises(vdb.DiffBucketError, match="cannot be larger than the image"):
        vdb.classify({"layout_shift": 0.0, "diff_pixels": 1001, "total_pixels": 1000})


@pytest.mark.parametrize("bad", [1.5, "12", True, -3])
def test_pixel_count_must_be_a_whole_number(bad):
    with pytest.raises(vdb.DiffBucketError, match="diff_pixels"):
        vdb.classify({"layout_shift": 0.0, "diff_pixels": bad, "total_pixels": 1000})


@pytest.mark.parametrize("bad_total", [0, -5, 2.0, "1000", True])
def test_denominator_must_be_a_positive_pixel_count(bad_total):
    with pytest.raises(vdb.DiffBucketError, match="total_pixels"):
        vdb.classify({"layout_shift": 0.0, "diff_pixels": 5,
                      "total_pixels": bad_total})


@pytest.mark.parametrize("bad_dim", ["1600", 0, -1, 1.0, True])
def test_dimensions_must_be_positive_pixel_counts(bad_dim):
    with pytest.raises(vdb.DiffBucketError, match="width"):
        vdb.classify({"layout_shift": 0.0, "diff_pixels": 5,
                      "width": bad_dim, "height": 900})


def test_normalise_diff_reports_no_unit_for_an_absent_metric():
    assert vdb.normalise_diff({"layout_shift": 0.1}) == (None, None)


def test_normalise_diff_rejects_a_non_dict():
    with pytest.raises(vdb.DiffBucketError, match="must be a dict"):
        vdb.normalise_diff(["diff_ratio", 0.1])


def test_zero_diff_pct_is_not_suspect():
    # 0% is a legitimate perfect match, not a mislabelled ratio.
    rep = vdb.classify({"layout_shift": 0.0, "diff_pct": 0.0})
    assert rep["tier"] == vdb.PASS
    assert "unit_looks_like_ratio" not in codes(rep)


def test_sub_one_pct_raises_unit_suspicion_without_changing_the_tier():
    rep = vdb.classify({"layout_shift": 0.0, "diff_pct": 0.5})
    assert rep["tier"] == vdb.PASS
    assert sev(rep, "unit_looks_like_ratio") == vdb.NOTE
    assert rep["totals"]["advisories"] == 0
    assert rep["totals"]["notes"] == 1


def test_suspicion_is_silent_once_the_number_cannot_be_a_ratio():
    # 2% cannot have been a ratio (2.0 > 1 is refused outright), so no note.
    assert "unit_looks_like_ratio" not in codes(
        vdb.classify({"layout_shift": 0.0, "diff_pct": 2.0}))


def test_suspicion_detail_states_the_alternative_verdict():
    rep = vdb.classify({"layout_shift": 0.0, "diff_pct": 0.9})
    detail = [f for f in rep["findings"] if f["code"] == "unit_looks_like_ratio"][0]
    assert "regression" in detail["detail"]
    assert "maxDiffPixelRatio" in detail["detail"]


# ------------------------------------------------------- strict numeric law

@pytest.mark.parametrize("field", ["layout_shift", "diff_ratio", "diff_pct"])
def test_nan_is_refused_because_it_compares_false_against_every_bound(field):
    with pytest.raises(vdb.DiffBucketError, match="finite"):
        vdb.classify({"layout_shift": 0.0, field: float("nan")})


@pytest.mark.parametrize("field", ["layout_shift", "diff_ratio", "diff_pct"])
def test_infinity_is_refused(field):
    with pytest.raises(vdb.DiffBucketError, match="finite"):
        vdb.classify({"layout_shift": 0.0, field: float("inf")})


@pytest.mark.parametrize("field", ["layout_shift", "diff_ratio", "diff_pct"])
def test_negative_magnitudes_are_refused(field):
    with pytest.raises(vdb.DiffBucketError, match="negative"):
        vdb.classify({"layout_shift": 0.0, field: -0.01})


@pytest.mark.parametrize("field", ["layout_shift", "diff_ratio", "diff_pct"])
def test_booleans_are_not_numbers(field):
    with pytest.raises(vdb.DiffBucketError, match="must be a number"):
        vdb.classify({"layout_shift": 0.0, field: True})


@pytest.mark.parametrize("field", ["layout_shift", "diff_ratio", "diff_pct"])
def test_strings_are_not_numbers(field):
    with pytest.raises(vdb.DiffBucketError, match="must be a number"):
        vdb.classify({"layout_shift": 0.0, field: "0.05"})


def test_a_non_string_target_is_refused():
    with pytest.raises(vdb.DiffBucketError, match="target must be a string"):
        vdb.classify(obs(), target=42)


def test_a_non_string_viewport_is_refused():
    with pytest.raises(vdb.DiffBucketError, match="viewport must be a string"):
        vdb.classify(obs(), viewport=["mobile"])


def test_classify_rejects_a_non_dict_observation():
    with pytest.raises(vdb.DiffBucketError, match="must be a dict"):
        vdb.classify("layout_shift=0.1")  # type: ignore[arg-type]


# --------------------------------------------------- threshold argument law

def test_cls_bands_must_not_cross():
    with pytest.raises(vdb.DiffBucketError, match="cls_poor_above"):
        vdb.classify(obs(), cls_poor_above=0.05, cls_good_at_most=0.1)


def test_diff_bands_must_not_cross():
    with pytest.raises(vdb.DiffBucketError, match="diff_regression_above"):
        vdb.classify(obs(), diff_pass_at_most=0.5, diff_regression_above=0.2)


@pytest.mark.parametrize("kwargs", [
    {"diff_pass_at_most": 1.5},
    {"diff_regression_above": 40.0},
    {"cls_good_at_most": -1},
    {"diff_pass_at_most": float("nan")},
])
def test_out_of_range_thresholds_are_refused(kwargs):
    with pytest.raises(vdb.DiffBucketError):
        vdb.classify(obs(), **kwargs)


def test_tightened_thresholds_actually_move_the_verdict():
    assert vdb.classify(obs(cls=0.0, ratio=0.06))["tier"] == vdb.INSPECT
    assert vdb.classify(obs(cls=0.0, ratio=0.06),
                        diff_pass_at_most=0.1)["tier"] == vdb.PASS
    assert vdb.classify(obs(cls=0.2, ratio=0.0))["tier"] == vdb.INSPECT
    assert vdb.classify(obs(cls=0.2, ratio=0.0),
                        cls_poor_above=0.15)["tier"] == vdb.REGRESSION


def test_zero_thresholds_are_legal_for_a_strict_gate():
    assert vdb.classify(obs(cls=0.0, ratio=0.0),
                        diff_pass_at_most=0.0)["tier"] == vdb.PASS
    assert vdb.classify(obs(cls=0.0, ratio=0.001),
                        diff_pass_at_most=0.0)["tier"] == vdb.INSPECT
    assert vdb.classify(obs(cls=0.001, ratio=0.0),
                        cls_good_at_most=0.0)["tier"] == vdb.INSPECT


# --------------------------------------------------------- disagreement law

def test_shift_without_pixel_change_is_a_note_on_a_regression():
    rep = vdb.classify(obs(cls=0.4, ratio=0.001))
    assert rep["tier"] == vdb.REGRESSION
    assert rep["drivers"] == ["layout_shift"]
    assert sev(rep, "shift_without_pixel_change") == vdb.NOTE


def test_pixel_change_without_shift_is_a_note_on_a_regression():
    rep = vdb.classify(obs(cls=0.02, ratio=0.9))
    assert rep["tier"] == vdb.REGRESSION
    assert rep["drivers"] == ["pixel_diff"]
    assert sev(rep, "pixel_change_without_shift") == vdb.NOTE


def test_agreement_produces_no_disagreement_note():
    assert "shift_without_pixel_change" not in codes(vdb.classify(obs(cls=0.4, ratio=0.9)))
    assert "pixel_change_without_shift" not in codes(vdb.classify(obs(cls=0.02, ratio=0.01)))


def test_notes_never_add_to_the_advisory_or_violation_census():
    rep = vdb.classify(obs(cls=0.4, ratio=0.001))
    t = rep["totals"]
    assert t["violations"] == 1 and t["advisories"] == 0 and t["notes"] == 1
    assert sum(t.values()) == len(rep["findings"])


def test_disagreement_notes_need_both_metrics():
    only_cls = vdb.classify({"layout_shift": 0.4})
    assert not (codes(only_cls) & {"shift_without_pixel_change",
                                   "pixel_change_without_shift"})


# -------------------------------------------------------- monotonicity law

def test_tier_is_monotone_in_both_metrics():
    # Larger must never be better, for any combination of the two signals.
    for cls_a, cls_b in itertools.combinations(CLS_GRID, 2):
        for d in DIFF_GRID:
            lo = vdb.TIER_RANK[vdb.classify(obs(cls=cls_a, ratio=d))["tier"]]
            hi = vdb.TIER_RANK[vdb.classify(obs(cls=cls_b, ratio=d))["tier"]]
            assert lo <= hi, f"cls {cls_a}->{cls_b} improved the verdict at diff {d}"
    for d_a, d_b in itertools.combinations(DIFF_GRID, 2):
        for c in CLS_GRID:
            lo = vdb.TIER_RANK[vdb.classify(obs(cls=c, ratio=d_a))["tier"]]
            hi = vdb.TIER_RANK[vdb.classify(obs(cls=c, ratio=d_b))["tier"]]
            assert lo <= hi, f"diff {d_a}->{d_b} improved the verdict at cls {c}"


def test_worst_of_two_viewport_grades_wins():
    desktop = vdb.classify(obs(cls=0.01, ratio=0.01), viewport="desktop",
                           target="/checkout")
    mobile = vdb.classify(obs(cls=0.33, ratio=0.01), viewport="mobile",
                          target="/checkout")
    rolled = vdb.roll_up([desktop, mobile])
    assert rolled["tier"] == vdb.REGRESSION
    assert rolled["causes"] == ["mobile"]
    assert rolled["by_tier"] == {"pass": 1, "inspect": 0, "regression": 1}


def test_all_clean_viewports_roll_up_to_pass():
    rolled = vdb.roll_up([vdb.classify(obs(cls=0.0, ratio=0.0), viewport=v)
                          for v in ("desktop", "tablet", "mobile")])
    assert rolled["tier"] == vdb.PASS
    assert rolled["causes"] == []
    assert rolled["findings"] == []


def test_inspect_wins_over_pass_in_the_roll_up():
    rolled = vdb.roll_up([vdb.classify(obs(cls=0.0, ratio=0.0), viewport="desktop"),
                          vdb.classify(obs(cls=0.2, ratio=0.0), viewport="mobile")])
    assert rolled["tier"] == vdb.INSPECT
    assert rolled["causes"] == ["mobile"]


def test_notes_do_not_decide_the_roll_up_tier():
    reports = [vdb.classify({"layout_shift": 0.0, "diff_pct": 0.5}, viewport="desktop"),
               vdb.classify({"layout_shift": 0.0, "diff_pct": 0.4}, viewport="mobile")]
    rolled = vdb.roll_up(reports)
    assert rolled["tier"] == vdb.PASS
    assert rolled["totals"]["notes"] == 2
    assert rolled["totals"]["advisories"] == 0


def test_roll_up_tags_each_finding_with_its_viewport():
    # Only reports that produced a finding contribute labels, so both sides
    # need to cross a bound for the tagging to be observable.
    rolled = vdb.roll_up([vdb.classify(obs(cls=0.3, ratio=0.0), viewport="mobile"),
                          vdb.classify({"layout_shift": 0.0, "diff_pct": 0.5},
                                       viewport="desktop")])
    assert {f["viewport"] for f in rolled["findings"]} == {"mobile", "desktop"}


def test_roll_up_survives_input_order():
    a = vdb.classify(obs(cls=0.0, ratio=0.0), viewport="desktop", target="/x")
    b = vdb.classify(obs(cls=0.3, ratio=0.0), viewport="mobile", target="/x")
    forward, reverse = vdb.roll_up([a, b]), vdb.roll_up([b, a])
    assert forward["tier"] == reverse["tier"]
    assert forward["totals"] == reverse["totals"]
    assert forward["causes"] == reverse["causes"]


def test_roll_up_ignores_input_order_for_untagged_reports():
    # No viewport label at all -> the single cause list must still be sorted.
    rolled = vdb.roll_up([vdb.classify(obs(cls=0.3, ratio=0.0)),
                          vdb.classify(obs(cls=0.4, ratio=0.0))])
    assert rolled["causes"] == ["?"]


def test_roll_up_target_falls_back_to_the_first_report():
    rolled = vdb.roll_up([vdb.classify(obs(), target="/pricing")])
    assert rolled["target"] == "/pricing"
    assert vdb.roll_up([vdb.classify(obs(), target="/pricing")],
                       target="override")["target"] == "override"


def test_roll_up_rejects_an_empty_list_instead_of_passing():
    with pytest.raises(vdb.DiffBucketError, match="at least one"):
        vdb.roll_up([])


@pytest.mark.parametrize("bad", [
    {},
    {"tier": "pass"},
    {"schema": vdb.SCHEMA},
    {"schema": vdb.SCHEMA, "tier": "wat"},
    {"schema": "other/schema/v1", "tier": "pass", "findings": [], "totals": {}},
    "not-a-dict",
])
def test_roll_up_rejects_foreign_reports(bad):
    with pytest.raises(vdb.DiffBucketError, match="visual-diff-buckets"):
        vdb.roll_up([bad])


def test_roll_up_uses_a_placeholder_for_an_unlabelled_report():
    rolled = vdb.roll_up([vdb.classify({"layout_shift": 0.3, "diff_ratio": 0.0})])
    assert rolled["tier"] == vdb.REGRESSION
    assert rolled["causes"] == ["?"]


# ---------------------------------------------------------- determinism law

def test_reports_are_identical_across_calls():
    a = vdb.classify(obs(cls=0.2, ratio=0.3), target="/a", viewport="mobile")
    b = vdb.classify(obs(cls=0.2, ratio=0.3), target="/a", viewport="mobile")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_report_round_trips_through_json():
    rep = vdb.classify(obs(cls=0.3, ratio=0.8), target="/x", viewport="mobile")
    assert json.loads(json.dumps(rep, sort_keys=True)) == rep


def test_markdown_is_byte_identical_twice():
    rep = vdb.classify(obs(cls=0.3, ratio=0.8), target="/x", viewport="mobile")
    assert vdb.render_markdown(rep) == vdb.render_markdown(rep)


# ------------------------------------------------------------- rendering

def test_single_report_markdown_names_the_verdict_and_drivers():
    md = vdb.render_markdown(vdb.classify(obs(cls=0.31, ratio=0.0),
                                          target="/checkout", viewport="mobile"))
    assert "# Visual diff bucket — `/checkout` @ mobile" in md
    assert "**Tier `regression`** · driven by layout_shift" in md
    assert "| layout_shift | 0.31 | poor | regression |" in md
    assert "web.dev/cls" in md
    assert "diff unit diff_ratio" in md
    assert "Cls good <=0.1, poor >0.25" in md


def test_clean_report_markdown_says_so():
    md = vdb.render_markdown(vdb.classify(obs(cls=0.0, ratio=0.0), target="/ok"))
    assert "**Tier `pass`** · no metric crossed a bound" in md
    assert "No findings: both metrics measured and inside tolerance." in md


def test_roll_up_markdown_lists_causes_and_per_viewport_findings():
    rolled = vdb.roll_up([vdb.classify(obs(cls=0.3, ratio=0.0), viewport="mobile",
                                       target="/x"),
                          vdb.classify(obs(cls=0.0, ratio=0.0), viewport="desktop",
                                       target="/x")])
    md = vdb.render_markdown(rolled)
    assert "(roll-up)" in md
    assert "causes mobile" in md
    assert "[mobile]" in md
    assert "layout_shift_poor" in md


def test_clean_roll_up_markdown():
    md = vdb.render_markdown(vdb.roll_up(
        [vdb.classify(obs(cls=0.0, ratio=0.0), viewport="desktop")]))
    assert "No findings: every viewport measured clean on both metrics." in md


@pytest.mark.parametrize("report", [
    vdb.classify(obs(cls=0.3, ratio=0.8), target="/x", viewport="mobile"),
    vdb.classify({"layout_shift": 0.1}),
    vdb.roll_up([vdb.classify({"diff_pct": 0.5}, viewport="mobile")]),
])
def test_no_output_carries_a_lan_ip_or_a_scheme(report):
    blob = json.dumps(report, sort_keys=True) + vdb.render_markdown(report)
    assert "http" not in blob
    assert "192.168" not in blob
    assert "10.0." not in blob


def test_note_details_reach_the_markdown():
    md = vdb.render_markdown(vdb.classify(obs(cls=0.4, ratio=0.001), target="/x"))
    assert "do not trust this baseline" in md


# ----------------------------------------------------------- summarise

def test_summarise_digests_a_single_report():
    s = vdb.summarise(vdb.classify(obs(cls=0.3, ratio=0.8), target="/x"))
    assert s == {"schema": vdb.SCHEMA, "kind": "single", "tier": "regression",
                 "target": "/x", "drivers": ["layout_shift", "pixel_diff"],
                 "codes": ["layout_shift_poor", "pixel_diff_extensive"],
                 "violations": 2, "advisories": 0, "notes": 0}


def test_summarise_digests_a_roll_up():
    s = vdb.summarise(vdb.roll_up([vdb.classify(obs(cls=0.2, ratio=0.0),
                                                viewport="mobile")]))
    assert s["kind"] == "roll_up"
    assert s["tier"] == vdb.INSPECT
    assert s["codes"] == ["layout_shift_needs_improvement"]


def test_summarise_tolerates_a_missing_note_count():
    bare = {"schema": vdb.SCHEMA, "tier": "pass", "target": "/x",
            "findings": [], "totals": {"violations": 0, "advisories": 0}}
    assert vdb.summarise(bare)["notes"] == 0


def test_summarise_finds_every_code():
    rep = vdb.classify(obs(cls=0.4, ratio=0.001), target="/x")
    assert vdb.summarise(rep)["codes"] == sorted(codes(rep))


# ------------------------------------------------------------- air-gap law

@pytest.mark.parametrize("bad", [
    "l2-glassthorn", "http://glassthorn", "Probate notes", "explicit page",
    "nsfw-render", "uncensored hub",
])
def test_an_l2_word_in_the_target_is_refused(bad):
    with pytest.raises(vdb.DiffBucketError, match="air-gap word"):
        vdb.classify(obs(), target=bad)


@pytest.mark.parametrize("bad", ["192.168.1.20", "10.0.0.7", "172.16.0.1",
                                 "see http://192.168.1.20:9095/ for shots"])
def test_a_raw_lan_ip_in_the_target_is_refused(bad):
    with pytest.raises(vdb.DiffBucketError, match="raw LAN IP"):
        vdb.classify(obs(), target=bad)


def test_a_raw_lan_ip_in_the_viewport_label_is_refused():
    with pytest.raises(vdb.DiffBucketError, match="raw LAN IP in viewport"):
        vdb.classify(obs(), viewport="bowser 192.168.1.24")


def test_public_looking_addresses_are_not_air_gap_violations():
    # Only private ranges are banned; a public host or an 8.8.8.8-style label
    # must not trip the guard or the lane cannot name where a shot came from.
    assert vdb.classify(obs(), target="1.1.1.20", viewport="ai-eval-portfolio")["tier"]


def test_air_gap_guard_does_not_fire_on_a_substring():
    # "l2" must be a whole word: a route called /alt2 or a viewport called
    # tablet-l2x is ordinary input, and refusing it would be a false positive.
    assert vdb.classify(obs(), target="/alt2", viewport="tablet-l2x")["tier"]


def test_ten_dot_prefix_outside_the_private_range_is_allowed():
    assert vdb.classify(obs(), target="host10.example.com/checkout")["tier"]


# ------------------------------------------------------------ shape contract

def test_finding_shape_is_uniform():
    rep = vdb.classify(obs(cls=0.3, ratio=0.8), target="/x", viewport="mobile")
    for f in rep["findings"]:
        assert set(f) == {"code", "severity", "metric", "value", "detail", }
        assert f["severity"] in (vdb.VIOLATION, vdb.ADVISORY, vdb.NOTE)
        assert f["metric"] in ("layout_shift", "pixel_diff", "disagreement")
        assert f["detail"]


def test_drivers_are_always_a_subset_of_measured_metrics():
    for o in (obs(), {"layout_shift": 0.3}, {"diff_ratio": 0.9},
              {"layout_shift": 0.3, "diff_ratio": 0.9}):
        rep = vdb.classify(o)
        assert set(rep["drivers"]) <= {"layout_shift", "pixel_diff"}
        if rep["tier"] != vdb.PASS:
            assert rep["drivers"], f"{rep['tier']} with no driver: {rep['findings']}"
        else:
            assert rep["drivers"] == []


def test_tier_rank_is_ordered_and_covers_every_tier():
    assert vdb.TIER_RANK[vdb.PASS] < vdb.TIER_RANK[vdb.INSPECT] < \
        vdb.TIER_RANK[vdb.REGRESSION]
    assert set(vdb.TIER_RANK) == set(vdb.TIERS) == {"pass", "inspect", "regression"}


def test_module_has_no_cli_or_io_surface():
    # A library, not a tool: the lane's CLIs live in scripts/ and ops/evals/.
    assert not hasattr(vdb, "main")
    assert not hasattr(vdb, "argparse")
    src = open("visual_diff_buckets.py", encoding="utf-8").read()
    for banned in ("import os", "import socket", "import subprocess",
                   "import datetime", "from datetime", "import time",
                   "open(", "requests", "PIL"):
        assert banned not in src, f"unexpected dependency: {banned}"
