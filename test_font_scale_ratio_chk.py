"""Tests for font_scale_ratio_chk: parsing, evaluation, laws, reports."""
import copy

import pytest

from font_scale_ratio_chk import (
    DEFAULT_BREAKPOINTS,
    FSR_BODY_FLOOR,
    FSR_DISORDER,
    FSR_FLAT,
    FSR_INDISTINCT,
    FSR_INVERSION,
    FSR_NEG_SLOPE,
    FontScaleRatioError,
    SCHEMA,
    check_scale,
    eval_size,
    format_findings,
)

GOOD = {
    "h1": "clamp(1.75rem, 1.2rem + 2.5vw, 2.7rem)",
    "h2": "clamp(1.4rem, 1.25rem + 0.8vw, 1.9rem)",
    "h3": "1.2rem",
    "body": "16px",
}


# ---------------------------------------------------------------- eval_size

def test_px_rem_vw_exact():
    assert eval_size("16px", 1000) == 16
    assert eval_size("1.5rem", 1000) == 24
    assert eval_size("10vw", 800) == 80


def test_bare_number_is_px():
    assert eval_size(20, 500) == 20
    assert eval_size(1.5, 500) == 1.5


def test_clamp_pref_between_bounds():
    # 1.2rem + 1.5vw at 1440 = 19.2 + 21.6 = 40.8, inside [24, 48]
    assert eval_size("clamp(1.5rem, 1.2rem + 1.5vw, 3rem)", 1440) == 40.8


def test_clamp_floor_binds():
    # pref at 360 = 19.2 + 5.4 = 24.6 -> above the 24 floor, pref wins
    assert eval_size("clamp(1.5rem, 1.2rem + 1.5vw, 3rem)", 360) == 24.6
    # floor 2rem binds: pref 8 + 3.6 = 11.6 < 32
    assert eval_size("clamp(2rem, 0.5rem + 1vw, 3rem)", 360) == 32


def test_clamp_ceiling_binds():
    # pref at 1440 = 19.2 + 28.8 = 48 -> capped at max 2.7rem = 43.2
    assert eval_size("clamp(1rem, 1.2rem + 2vw, 2.7rem)", 1440) == 43.2


def test_clamp_css_order_max_min_not_min_max():
    # clamp() == max(min, min(pref, max)): with min(100px) max(10px),
    # pref 20 -> min(20, 10) = 10 -> max(100, 10) = 100
    assert eval_size("clamp(100px, 20px, 10px)", 500) == 100


def test_rem_respects_root_px():
    assert eval_size("1.5rem", 1000, root_px=10) == 15


def test_sum_with_plus_and_minus():
    assert eval_size("1.2rem + 1.5vw", 1000) == 34.2
    assert eval_size("3rem - 10px", 800) == 38.0


def test_case_insensitive_units_and_function():
    assert eval_size("16PX", 500) == 16
    assert eval_size("CLAMP(1.5REM, 1.2REM + 1.5VW, 3REM)", 1440) == 40.8


def test_whitespace_tolerated():
    assert eval_size("  16px  ", 500) == 16
    assert eval_size("clamp(1.5rem , 1.2rem + 1.5vw , 3rem)", 1440) == 40.8


def test_zero_result_rejected():
    with pytest.raises(FontScaleRatioError, match="must be > 0"):
        eval_size("0px", 500)


def test_negative_result_rejected():
    with pytest.raises(FontScaleRatioError, match="resolves to"):
        eval_size("0.5vw - 10rem", 360)


@pytest.mark.parametrize("spec", ["2.5em", "50vh", "6vmin", "120%"])
def test_bad_units_rejected(spec):
    with pytest.raises(FontScaleRatioError):
        eval_size(spec, 800)


@pytest.mark.parametrize("spec", [
    "calc(100vw - 20px)", "min(1rem, 2vw)", "max(1rem, 2vw)",
    "round(1.23rem, 1px)", "clamp(clamp(1px, 2px, 3px), 2px, 4px)",
])
def test_unsupported_functions_rejected(spec):
    with pytest.raises(FontScaleRatioError):
        eval_size(spec, 800)


@pytest.mark.parametrize("spec", [
    "clamp(1rem, 2rem)", "clamp(1rem, 2rem, 3rem, 4rem)",
    "clamp(1rem, 2rem, 3px", "banana", "", "16", "-5px",
])
def test_malformed_sizes_rejected(spec):
    with pytest.raises(FontScaleRatioError):
        eval_size(spec, 800)


@pytest.mark.parametrize("spec", [0, -3, True, None, ["16px"], 0.0])
def test_bad_number_specs_rejected(spec):
    with pytest.raises(FontScaleRatioError):
        eval_size(spec, 800)


@pytest.mark.parametrize("viewport", [0, -640, "768", True, None])
def test_bad_viewports_rejected(viewport):
    with pytest.raises(FontScaleRatioError):
        eval_size("16px", viewport)


def test_bad_root_px_rejected():
    with pytest.raises(FontScaleRatioError):
        eval_size("1rem", 800, root_px=0)


# ------------------------------------------------------------- laws FSR00x

def test_good_scale_passes_clean():
    report = check_scale(GOOD)
    assert report["ok"] is True
    assert report["findings"] == []
    assert report["schema"] == SCHEMA


def test_default_breakpoints_used():
    report = check_scale(GOOD)
    assert report["breakpoints"] == list(DEFAULT_BREAKPOINTS)


def test_body_floor_is_warning_not_error():
    report = check_scale({"h1": "32px", "body": "14px"})
    codes = {f["code"]: f for f in report["findings"]}
    assert FSR_BODY_FLOOR in codes
    assert codes[FSR_BODY_FLOOR]["severity"] == "warning"
    assert report["ok"] is True  # warnings never flip ok


def test_heading_equal_to_body_is_inversion():
    report = check_scale({"h2": "16px", "body": "16px"}, (768,))
    codes = {f["code"] for f in report["findings"]}
    assert FSR_INVERSION in codes
    assert report["ok"] is False


def test_disorder_child_bigger_than_parent():
    report = check_scale({"h1": "20px", "h2": "30px", "body": "16px"}, (768,))
    hit = [f for f in report["findings"] if f["code"] == FSR_DISORDER]
    assert hit and hit[0]["role"] == "h2"
    assert report["ok"] is False


def test_indistinct_step_below_ratio():
    report = check_scale({"h1": "16.5px", "body": "16px"}, (768,))
    hit = [f for f in report["findings"] if f["code"] == FSR_INDISTINCT]
    assert hit and hit[0]["ratio"] == pytest.approx(1.0313, abs=1e-3)
    assert report["ok"] is False


def test_step_ratio_knob_relaxes():
    report = check_scale({"h1": "16.5px", "body": "16px"}, (768,),
                         min_step_ratio=1.02)
    assert report["ok"] is True


def test_flattened_top_is_warning():
    report = check_scale({"h1": "19px", "body": "16px"}, (768,))
    hit = [f for f in report["findings"] if f["code"] == FSR_FLAT]
    assert hit and hit[0]["severity"] == "warning"
    assert report["ok"] is True  # 19/16=1.1875: flat but step>=1.1


def test_negative_slope_detected_across_widths():
    report = check_scale(
        {"h1": "clamp(2rem, 3rem - 2vw, 4rem)", "body": "16px"})
    hits = [f for f in report["findings"] if f["code"] == FSR_NEG_SLOPE]
    assert report["ok"] is False
    assert {h["breakpoint"] for h in hits} >= {768, 1440}


def test_inversion_only_at_narrow_breakpoint():
    scale = {"h1": "clamp(0.9rem, 0.5rem + 1.5vw, 3rem)", "body": "16px"}
    report = check_scale(scale, (360, 768, 1440))
    inv = [f for f in report["findings"] if f["code"] == FSR_INVERSION]
    assert len(inv) == 1 and inv[0]["breakpoint"] == 360


def test_absent_ladder_roles_skipped():
    report = check_scale({"h1": "40px", "body": "16px"})
    assert report["rungs"] == ["h1", "body"]
    assert report["ok"] is True


def test_custom_body_role():
    report = check_scale({"h1": "40px", "p": "16px"}, body_role="p")
    assert report["rungs"] == ["h1", "p"]
    assert report["ok"] is True


def test_duplicate_ladder_entries_counted_once():
    report = check_scale({"h1": "40px", "body": "16px"},
                         ladder=("h1", "h1"))
    assert report["rungs"] == ["h1", "body"]


# ------------------------------------------------------------ fail-closed

def test_missing_body_role_rejected():
    with pytest.raises(FontScaleRatioError, match="body"):
        check_scale({"h1": "40px"})


def test_empty_or_nondict_scale_rejected():
    for bad in ({}, None, "x", []):
        with pytest.raises(FontScaleRatioError):
            check_scale(bad)


def test_body_in_ladder_rejected():
    with pytest.raises(FontScaleRatioError, match="body role"):
        check_scale({"h1": "40px", "body": "16px"}, ladder=("body",))


def test_no_matching_roles_rejected():
    with pytest.raises(FontScaleRatioError, match="no scale roles"):
        check_scale({"lead": "40px", "body": "16px"})


@pytest.mark.parametrize("bps", [(), 768, "768", (768, 360), (500, 500),
                                 (0,), (-40,), (True,), ("768",)])
def test_bad_breakpoints_rejected(bps):
    with pytest.raises(FontScaleRatioError):
        check_scale(GOOD, bps)


@pytest.mark.parametrize("name", ["min_step_ratio", "min_heading_ratio"])
@pytest.mark.parametrize("value", [0.9, 1, True, "1.2", float("nan")])
def test_bad_ratio_knobs_rejected(name, value):
    with pytest.raises(FontScaleRatioError, match=name):
        check_scale(GOOD, (768,), **{name: value})


def test_bad_min_body_px_rejected():
    with pytest.raises(FontScaleRatioError, match="min_body_px"):
        check_scale(GOOD, (768,), min_body_px=0)


def test_bad_body_role_type_rejected():
    with pytest.raises(FontScaleRatioError, match="body_role"):
        check_scale({"h1": "40px", "body": "16px"}, (768,), body_role=5)


def test_string_ladder_rejected():
    with pytest.raises(FontScaleRatioError, match="ladder"):
        check_scale({"h1": "40px", "body": "16px"}, (768,), ladder="h1")


def test_unparseable_role_size_rejected():
    with pytest.raises(FontScaleRatioError):
        check_scale({"h1": "2em", "body": "16px"}, (768,))


# ---------------------------------------------------------------- reports

def test_matrix_math_at_each_width():
    report = check_scale(GOOD, (360, 768, 1440))
    row = report["matrix"]["360"]
    assert row["body"] == 16.0
    assert row["h3"] == 19.2
    assert row["h2"] == pytest.approx(22.88)
    assert row["h1"] == pytest.approx(28.2)
    assert report["matrix"]["1440"]["h1"] == pytest.approx(43.2)


def test_report_shape():
    report = check_scale(GOOD)
    assert set(report) == {"schema", "ok", "breakpoints", "rungs", "matrix",
                           "findings", "counts"}
    assert report["counts"] == {"breakpoints": 3, "roles": 4, "errors": 0,
                                "warnings": 0}


def test_findings_sorted_deterministic():
    scale = {"h1": "clamp(0.9rem, 0.5rem + 1.5vw, 3rem)",
             "h2": "16.5px", "body": "16px"}
    r1, r2 = check_scale(scale), check_scale(scale)
    assert r1 == r2
    keys = [(f["breakpoint"], f["role"], f["code"]) for f in r1["findings"]]
    assert keys == sorted(keys)


def test_input_not_mutated():
    scale = copy.deepcopy(GOOD)
    bps = (360, 768, 1440)
    check_scale(scale, bps)
    assert scale == GOOD
    assert bps == (360, 768, 1440)


def test_format_findings_lines():
    report = check_scale({"h1": "32px", "body": "14px"}, (768,))
    lines = format_findings(report)
    assert len(lines) == len(report["findings"])
    assert lines[0].startswith("@768px body FSR001_body_floor [warning] ")


def test_counts_split_errors_warnings():
    report = check_scale({"h1": "15px", "h2": "16px", "body": "15.5px"},
                         (768,))
    c = report["counts"]
    assert c["errors"] + c["warnings"] == len(report["findings"])
    assert c["errors"] >= 1
    assert report["ok"] is False


def test_float_breakpoints_ok():
    report = check_scale(GOOD, (400.5, 1200.25))
    assert report["breakpoints"] == [400.5, 1200.25]
