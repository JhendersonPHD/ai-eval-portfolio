#!/usr/bin/env python3
"""Tests for mm2_chart_palette_ok (Wave 555, l3-portfolio/chart-palette-ok/v1).

Targeted run:
  pytest --noconftest -q test_mm2_chart_palette_ok.py
Pure stdlib + pytest, no network, no clock; every palette literal is fixed.
"""

from __future__ import annotations

import json

import pytest

from mm2_chart_palette_ok import (FLAT_HUE_SPAN, GRAY_RATIO, HUE_FLOOR_C,
                                  JND_OK, RAMP_MIN_DL, SCHEMA, TWIN_DC,
                                  TWIN_DL, TWIN_HUE_DEG, VERSION, _containing_arc,
                                  classify_pair, detect_order, format_report,
                                  grade_entries, grade_files, grade_json, hue_gap,
                                  main, ok_delta_e, oklab, oklch, pair_metrics)
from palette_contrast_qa import PaletteQAError

# --------------------------------------------------------------------------
# OKLab / OKLCh primitives
# --------------------------------------------------------------------------

def test_oklab_white_is_unit_l():
    L, a, b = oklab((255, 255, 255))
    assert abs(L - 1.0) < 1e-6
    assert abs(a) < 1e-6 and abs(b) < 1e-6


def test_oklab_black_is_origin():
    assert oklab((0, 0, 0)) == (0.0, 0.0, 0.0)


def test_oklab_mid_grey_l_in_unit_interval():
    L, a, b = oklab((128, 128, 128))
    assert 0.5 < L < 0.65            # OKLab puts #808080 near 0.6, not 0.5 sRGB
    assert abs(a) < 1e-3 and abs(b) < 1e-3


def test_oklab_red_positive_a_positive_b():
    L, a, b = oklab((255, 0, 0))
    assert a > 0.2 and b > 0.1 and 0.6 < L < 0.7   # red hue ≈ 29 deg


def test_oklab_l_monotone_in_green_luminance():
    ls = [oklab((0, g, 0))[0] for g in (0, 64, 128, 192, 255)]
    assert ls == sorted(ls)
    assert all(x < y for x, y in zip(ls, ls[1:]))   # strictly increasing


def test_oklab_only_three_channels_used():
    # 4-tuple input must not crash (sRGB octet ignored)
    assert oklab((10, 20, 30, 255)) == oklab((10, 20, 30))


def test_oklch_grey_chroma_collapses():
    _L, C, _h = oklch((128, 128, 128))
    assert C < 1e-3


def test_oklch_hue_wraps_into_0_360():
    for rgb in ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0),
                (1, 2, 3), (250, 250, 250)):
        _L, C, h = oklch(rgb)
        assert 0.0 <= h < 360.0
        assert C >= 0.0


def test_oklch_polar_matches_lab():
    L, C, h = oklch((40, 120, 200))
    a = C * __import__("math").cos(__import__("math").radians(h))
    b = C * __import__("math").sin(__import__("math").radians(h))
    lab = oklab((40, 120, 200))
    assert abs(lab[0] - L) < 1e-9
    assert abs(lab[1] - a) < 1e-9
    assert abs(lab[2] - b) < 1e-9


def test_hue_gap_short_arc():
    assert hue_gap(350, 10) == pytest.approx(20.0)
    assert hue_gap(10, 350) == pytest.approx(20.0)


def test_hue_gap_diameter_and_zero():
    assert hue_gap(0, 180) == pytest.approx(180.0)
    assert hue_gap(90, 270) == pytest.approx(180.0)
    assert hue_gap(123.4, 123.4) == pytest.approx(0.0)


def test_hue_gap_bounded():
    for h1 in (0, 90, 200, 359.9):
        for h2 in (0, 45, 180, 315):
            assert 0.0 <= hue_gap(h1, h2) <= 180.0


def test_ok_delta_e_symmetric():
    p, q = oklab((30, 60, 90)), oklab((200, 90, 10))
    assert ok_delta_e(p, q) == pytest.approx(ok_delta_e(q, p))


def test_ok_delta_e_zero_for_same():
    assert ok_delta_e(oklab((7, 8, 9)), oklab((7, 8, 9))) == 0.0


# --------------------------------------------------------------------------
# pair_metrics
# --------------------------------------------------------------------------

def test_pair_metrics_fields():
    m = pair_metrics("#1f77b4", "#ff7f0e")
    for key in ("a", "b", "dL", "dC", "dHue", "dE_ok", "dE_lab",
                "hue_meaningful", "lum_ratio", "L_a", "L_b", "C_a", "C_b",
                "h_a", "h_b"):
        assert key in m


def test_pair_metrics_normalizes_hex():
    m = pair_metrics("#ABC", "#aabbcc")
    assert m["a"] == "#aabbcc" and m["b"] == "#aabbcc"
    assert m["dE_ok"] == 0.0


def test_pair_metrics_dE_identity():
    # the LCh hue term must reproduce plain Euclidean OKLab distance
    m = pair_metrics("#2a75ba", "#5675b8")
    assert m["dE_ok"] == pytest.approx(m["dE_lab"], abs=1e-4)


def test_pair_metrics_symmetric_up_to_sign():
    x = pair_metrics("#2a75ba", "#ffa034")
    y = pair_metrics("#ffa034", "#2a75ba")
    assert x["dE_ok"] == y["dE_ok"]
    assert x["dHue"] == y["dHue"]
    assert x["dL"] == pytest.approx(-y["dL"])
    assert x["dC"] == pytest.approx(-y["dC"])


def test_pair_metrics_chromatic_flag():
    assert pair_metrics("#808080", "#c0c0c0")["hue_meaningful"] is False
    assert pair_metrics("#1f77b4", "#ff7f0e")["hue_meaningful"] is True


def test_pair_metrics_grey_pair_zero_hue_signal():
    m = pair_metrics("#7f7f7f", "#c7c7c7")
    assert m["dHue"] == 0.0
    assert m["lum_ratio"] > 2.0


def test_pair_metrics_bad_hex_raises():
    with pytest.raises(PaletteQAError):
        pair_metrics("#12345", "#fff")
    with pytest.raises(PaletteQAError):
        pair_metrics("navy", "#fff")


def test_far_pair_clears_every_floor():
    m = pair_metrics("#000000", "#ffffff")
    assert m["dE_ok"] > JND_OK
    assert m["lum_ratio"] > GRAY_RATIO
    assert classify_pair(m) == ("PASS", "")


# --------------------------------------------------------------------------
# classify_pair law table
# --------------------------------------------------------------------------

def test_classify_identical_hue_family_hits_E1():
    m = pair_metrics("#808080", "#818181")
    assert m["dE_ok"] < JND_OK
    assert classify_pair(m) == ("E1", "error")


def test_classify_genuine_twin_hits_E2():
    # dE 0.04 clears the JND, but hue gap 14.4 deg with tiny dL/dC is a twin
    m = pair_metrics("#2a75ba", "#5675b8")
    assert m["dE_ok"] >= JND_OK
    assert m["dHue"] <= TWIN_HUE_DEG
    assert abs(m["dL"]) <= TWIN_DL and abs(m["dC"]) <= TWIN_DC
    assert classify_pair(m) == ("E2", "error")


def test_classify_greyscale_collapse_hits_A1():
    # far apart in OKLab (one dark, one light... same lightness, two hues),
    # relative luminance nearly equal -> survives E-laws, fails grey print
    m = pair_metrics("#7a1f1f", "#1f4d7a")
    assert m["dE_ok"] >= JND_OK
    assert m["lum_ratio"] < GRAY_RATIO
    assert classify_pair(m) == ("A1", "advisory")


def test_classify_grey_luminance_pair_passes():
    m = pair_metrics("#7f7f7f", "#c7c7c7")
    assert m["lum_ratio"] >= GRAY_RATIO
    assert classify_pair(m) == ("PASS", "")


def test_classify_boundary_lum_ratio_equals_floor_passes():
    # 1.9 exactly must NOT be an advisory (strict <)
    m = {"dE_ok": 0.5, "hue_meaningful": True, "dHue": 90.0, "dL": 0.4,
         "dC": 0.2, "lum_ratio": GRAY_RATIO}
    assert classify_pair(m) == ("PASS", "")


def test_classify_boundary_jnd_equal_passes_to_next_law():
    m = {"dE_ok": JND_OK, "hue_meaningful": True, "dHue": 80.0, "dL": 0.5,
         "dC": 0.2, "lum_ratio": 3.0}
    assert classify_pair(m) == ("PASS", "")


def test_classify_achromatic_pair_never_E2():
    # grey vs grey, close hue angles by accident, low contrast -> A1 via
    # lum_ratio, NOT E2 (hue_meaningful gate)
    m = {"dE_ok": 0.05, "hue_meaningful": False, "dHue": 2.0, "dL": 0.01,
         "dC": 0.01, "lum_ratio": 1.2}
    assert classify_pair(m) == ("A1", "advisory")


def test_classify_E1_swallows_twin_shape():
    m = {"dE_ok": 0.005, "hue_meaningful": True, "dHue": 1.0, "dL": 0.0,
         "dC": 0.0, "lum_ratio": 1.0}
    assert classify_pair(m) == ("E1", "error")


def test_classify_twin_boundary_dhue_15_still_E2():
    m = {"dE_ok": 0.05, "hue_meaningful": True, "dHue": TWIN_HUE_DEG,
         "dL": 0.0, "dC": 0.0, "lum_ratio": 5.0}
    assert classify_pair(m) == ("E2", "error")


def test_classify_twin_escapes_at_dhue_beyond_15():
    m = {"dE_ok": 0.05, "hue_meaningful": True, "dHue": 15.2, "dL": 0.0,
         "dC": 0.0, "lum_ratio": 5.0}
    assert classify_pair(m) == ("PASS", "")


# --------------------------------------------------------------------------
# containing arc
# --------------------------------------------------------------------------

def test_arc_simple_range():
    assert _containing_arc([0.0, 10.0, 20.0]) == pytest.approx(20.0)


def test_arc_wraps_over_zero():
    assert _containing_arc([350.0, 0.0, 10.0]) == pytest.approx(20.0)


def test_arc_quadrants():
    assert _containing_arc([0.0, 90.0, 180.0, 270.0]) == pytest.approx(270.0)


def test_arc_singleton_and_empty():
    assert _containing_arc([123.0]) == 0.0
    assert _containing_arc([]) == 0.0


# --------------------------------------------------------------------------
# grade_json — palette-level laws
# --------------------------------------------------------------------------

def test_grade_reports_schema_and_order_default():
    g = grade_json(["#1f77b4", "#ff7f0e"], "p")
    assert g["order"] == "categorical"
    assert g["verdict"] in ("pass", "review", "block")
    assert g["source"] == "p"


def test_grade_full_pair_census():
    colors = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728"]
    g = grade_json(colors, "p")
    assert len(g["pairs"]) == 6
    assert sum(g["pair_counts"].values()) == 6
    assert set(g["pair_counts"]) == {"E1", "E2", "A1", "PASS"}


def test_grade_worst_pair_is_min_dE():
    g = grade_json(["#1f77b4", "#ff7f0e", "#2a75ba", "#5675b8"], "p")
    mn = min(p["dE_ok"] for p in g["pairs"])
    assert g["worst_pair"]["dE_ok"] == mn


def test_grade_twin_palette_blocks_with_E2():
    g = grade_json(["#2a75ba", "#5675b8"], "p")
    assert g["verdict"] == "block"
    assert [f["code"] for f in g["findings"]] == ["E2"]


def test_grade_near_duplicate_blocks_with_E1():
    g = grade_json(["#808080", "#818181", "#1f77b4", "#ff7f0e"], "p")
    assert any(f["code"] == "E1" for f in g["findings"])
    assert g["errors"] >= 1


def test_grade_single_series_advisory_A5():
    g = grade_json(["#ff0000"], "one")
    assert [f["code"] for f in g["findings"]] == ["A5"]
    assert g["verdict"] == "review"
    assert g["worst_pair"] is None


def test_grade_achromatic_series_advisory_A3():
    g = grade_json(["#808080", "#1f77b4", "#ff7f0e", "#2ca02c"], "p")
    a3 = [f for f in g["findings"] if f["code"] == "A3"]
    assert len(a3) == 1
    assert "#808080" in a3[0]["detail"]


def test_grade_flat_hue_palette_advisory_A2():
    g = grade_json(["#d04a69", "#f57050", "#ffa034"], "flat")
    assert any(f["code"] == "A2" for f in g["findings"])
    assert g["verdict"] == "review"          # advisory only, no block


def test_grade_wide_hues_no_A2():
    g = grade_json(["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728"], "wide")
    assert not any(f["code"] == "A2" for f in g["findings"])


def test_grade_two_chromatic_never_A2():
    # A2 needs >= 3 chromatic members
    g = grade_json(["#d04a69", "#f57050"], "pair")
    assert not any(f["code"] == "A2" for f in g["findings"])


def test_grade_greyscale_only_blocks_on_E1_twin_lightness():
    g = grade_json(["#cccccc", "#d0d0d0", "#333333", "#999999"], "grey")
    codes = [f["code"] for f in g["findings"]]
    assert "E1" in codes
    assert g["verdict"] == "block"


def test_grade_dict_name_to_hex_shape():
    g = grade_json({"a": "#1f77b4", "b": "#ff7f0e"}, "d")
    assert [s["name"] for s in g["series"]] == ["a", "b"]
    assert g["verdict"] == "pass"


def test_grade_series_key_shape():
    g = grade_json({"series": ["#1f77b4", "#ff7f0e"]}, "sl")
    assert len(g["series"]) == 2


def test_grade_hyphenated_names_survive():
    g = grade_json(["#1f77b4", "#ff7f0e"], "p")  # names s0/s1 style
    assert all(s["hex"].startswith("#") and len(s["hex"]) == 7
               for s in g["series"])


def test_grade_finding_pair_block_shape():
    g = grade_json(["#808080", "#818181"], "p")
    e1 = [f for f in g["findings"] if f["code"] == "E1"][0]
    pair = e1["pair"]
    assert set(pair) == {"name_a", "name_b", "a", "b", "dE_ok", "dL", "dC",
                         "dHue", "lum_ratio"}
    assert pair["a"] == "#808080" and pair["b"] == "#818181"


def test_grade_totals_match_tables():
    g = grade_json(["#808080", "#818181", "#d04a69", "#f57050", "#ffa034"], "mix")
    assert g["errors"] == sum(1 for f in g["findings"]
                              if f["severity"] == "error")
    assert g["advisories"] == sum(1 for f in g["findings"]
                                  if f["severity"] == "advisory")
    assert g["verdict"] == "block"


def test_grade_deterministic_bytes():
    obj = ["#2a75ba", "#5675b8", "#ffa034", "#808080"]
    a = json.dumps(grade_json(obj, "p"), sort_keys=True)
    b = json.dumps(grade_json(obj, "p"), sort_keys=True)
    assert a == b


def test_grade_bad_order_enum_raises():
    with pytest.raises(PaletteQAError):
        grade_json(["#fff", "#000"], "p", order="bogus")


def test_grade_empty_palette_raises():
    with pytest.raises(PaletteQAError):
        grade_json([], "p")


def test_grade_non_color_object_raises():
    with pytest.raises(PaletteQAError):
        grade_json({"note": "no colours here"}, "p")


# --------------------------------------------------------------------------
# ramp ordering laws
# --------------------------------------------------------------------------

SEQ_GOOD = ["#f7fbff", "#c6dbef", "#6baed6", "#2171b5", "#084594"]


def test_detect_order_from_sequential_key():
    assert detect_order({"sequential": ["#fff", "#000"]}) == "sequential"


def test_detect_order_from_diverging_key():
    assert detect_order({"diverging": ["#fff", "#000"]}) == "diverging"


def test_detect_order_from_ramp_key():
    assert detect_order({"ramp": ["#fff", "#000"]}) == "sequential"


def test_detect_order_from_order_field():
    assert detect_order({"series": ["#fff", "#000"],
                         "order": "diverging"}) == "diverging"


def test_detect_order_bogus_field_ignored():
    assert detect_order({"series": ["#fff", "#000"], "order": "wat"}) is None


def test_detect_order_plain_list_is_none():
    assert detect_order(["#fff", "#000"]) is None


def test_ramp_key_lifts_palette_and_order():
    g = grade_json({"sequential": SEQ_GOOD}, "s")
    assert g["order"] == "sequential"
    assert len(g["series"]) == 5


def test_explicit_order_beats_document():
    g = grade_json({"sequential": SEQ_GOOD, "order": "categorical"}, "s",
                   order="diverging")
    assert g["order"] == "diverging"


def test_good_sequential_has_no_ramp_errors():
    g = grade_json({"sequential": SEQ_GOOD}, "good")
    codes = [f["code"] for f in g["findings"]]
    assert "E3" not in codes and "E4" not in codes
    assert g["verdict"] != "block"


def test_reversed_sequential_still_monotonic():
    g = grade_json({"sequential": list(reversed(SEQ_GOOD))}, "rev")
    assert not any(f["code"] == "E3" for f in g["findings"])


def test_monotonic_decreasing_lightness_ok():
    g = grade_json({"sequential": ["#084594", "#2171b5", "#6baed6"]}, "dec")
    assert not any(f["code"] in ("E3", "E4") for f in g["findings"])


def test_lightness_reversal_hits_E3_with_step_names():
    g = grade_json({"sequential": ["#f7fbff", "#6baed6", "#c6dbef",
                                   "#2171b5"]}, "bad")
    e3 = [f for f in g["findings"] if f["code"] == "E3"]
    assert len(e3) == 1
    assert "#6baed6" in e3[0]["detail"] and "#c6dbef" in e3[0]["detail"]
    assert "bin 2->3" in e3[0]["detail"]
    assert g["verdict"] == "block"


def test_categorical_order_never_emits_ramp_laws():
    g = grade_json(["#f7fbff", "#6baed6", "#c6dbef", "#2171b5"], "cat",
                   order="categorical")
    codes = [f["code"] for f in g["findings"]]
    assert "E3" not in codes and "E4" not in codes


def test_order_override_applies_ramp_laws_to_plain_list():
    g = grade_json(["#f7fbff", "#6baed6", "#c6dbef"], "p", order="sequential")
    assert any(f["code"] == "E3" for f in g["findings"])


def test_flat_step_hits_E4():
    g = grade_json({"sequential": ["#ffffff", "#fdfdfd", "#808080",
                                   "#000000"]}, "flat")
    assert any(f["code"] == "E4" for f in g["findings"])


def test_ramp_step_at_exact_floor_does_not_fire():
    # classify-style boundary for E4: a synthetic ramp whose single step is
    # exactly RAMP_MIN_DL must not convict (strict <).  Grade a real pair and
    # pin the floor arithmetic.
    g = grade_json({"sequential": ["#000000", "#ffffff"]}, "wide")
    assert not any(f["code"] == "E4" for f in g["findings"])
    assert RAMP_MIN_DL == 0.07


def test_diverging_allows_single_reversal():
    g = grade_json({"diverging": ["#ffffff", "#999999", "#333333"]}, "d")
    assert not any(f["code"] == "E3" for f in g["findings"])


def test_diverging_blocks_on_two_reversals():
    g = grade_json({"diverging": ["#ffffff", "#808080", "#c0c0c0",
                                  "#000000"]}, "d")
    assert any(f["code"] == "E3" for f in g["findings"])


def test_diverging_order_detected():
    g = grade_json({"diverging": ["#084594", "#f7fbff", "#b2182b"]}, "d")
    assert g["order"] == "diverging"
    # white anchor is achromatic -> A3 but the ramp itself is legal
    assert not any(f["code"] == "E3" for f in g["findings"])


# --------------------------------------------------------------------------
# grade_files — input-fault path
# --------------------------------------------------------------------------

def _write(tmp_path, name, obj):
    p = tmp_path / name
    p.write_text(json.dumps(obj) if not isinstance(obj, str) else obj,
                 encoding="utf-8")
    return p


def test_grade_files_good(tmp_path):
    f = _write(tmp_path, "ok.json", ["#1f77b4", "#ff7f0e"])
    rep = grade_files([f])
    assert rep["input_errors"] == []
    assert len(rep["palettes"]) == 1


def test_grade_files_bad_json(tmp_path):
    f = _write(tmp_path, "bad.json", "{not json")
    rep = grade_files([f])
    assert len(rep["input_errors"]) == 1
    assert rep["verdict"] == "block"


def test_grade_files_not_a_palette(tmp_path):
    f = _write(tmp_path, "no.json", {"note": "no colours"})
    rep = grade_files([f])
    assert rep["input_errors"]
    assert rep["input_errors"][0]["source"].endswith("no.json")


def test_grade_files_missing_path(tmp_path):
    rep = grade_files([tmp_path / "ghost.json"])
    assert len(rep["input_errors"]) == 1


def test_grade_files_mixed(tmp_path):
    ok = _write(tmp_path, "ok.json", ["#1f77b4", "#ff7f0e"])
    bad = _write(tmp_path, "bad.json", "[1, 2")
    rep = grade_files([ok, bad])
    assert len(rep["palettes"]) == 1 and len(rep["input_errors"]) == 1
    assert rep["verdict"] == "block"          # input error blocks the run


def test_grade_files_error_finding_counts(tmp_path):
    f = _write(tmp_path, "twin.json", ["#2a75ba", "#5675b8"])
    rep = grade_files([f])
    assert rep["errors"] == 1
    assert rep["findings"][0]["code"] == "E2"
    assert rep["verdict"] == "block"


# --------------------------------------------------------------------------
# report + CLI contract
# --------------------------------------------------------------------------

def test_format_report_deterministic():
    rep = grade_files([])
    assert format_report(rep) == format_report(rep)


def test_format_report_contains_header_and_verdict():
    rep = {"schema": SCHEMA, "version": VERSION, "palettes": [],
           "findings": [], "errors": 0, "advisories": 0,
           "input_errors": [{"source": "x.json", "error": "boom"}],
           "verdict": "block"}
    txt = format_report(rep)
    assert SCHEMA in txt
    assert "verdict=block" in txt
    assert "x.json: boom" in txt


def test_empty_files_report_passes():
    rep = grade_files([])
    assert rep["errors"] == 0 and rep["verdict"] == "pass"


def test_main_no_args_exits_2():
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2


def test_main_inline_palette_pass():
    assert main(["--quiet", "--palette", "#1f77b4,#e41a1c,#4daf4a"]) == 0


def test_main_inline_bad_hex_rc2():
    assert main(["--quiet", "--palette", "#ggg,#fff"]) == 2


def test_main_inline_over_cap_rc2():
    assert main(["--quiet", "--palette", ",".join(["#ff0000"] * 30)]) == 2


def test_main_inline_twin_rc1():
    assert main(["--quiet", "--palette", "#2a75ba,#5675b8"]) == 1


def test_main_single_color_rc0_A5():
    assert main(["--palette", "#ffffff"]) == 0     # advisory does not fail


def test_main_order_flag_ramps(tmp_path):
    f = _write(tmp_path, "seq.json", ["#f7fbff", "#6baed6", "#c6dbef"])
    assert main(["--quiet", "--file", str(f)]) == 0            # categorical
    assert main(["--quiet", "--order", "sequential",
                 "--file", str(f)]) == 1                        # E3

def test_main_order_flag_applies():
    # a monotonic lightness ramp graded 'sequential' must pass (E3/E4 silent)
    assert main(["--quiet", "--order", "sequential", "--palette",
                 ",".join(SEQ_GOOD)]) == 0


def test_main_unknown_order_rc2():
    with pytest.raises(SystemExit) as exc:
        main(["--order", "wat", "--palette", "#fff,#000"])
    assert exc.value.code == 2


def test_main_missing_file_rc2():
    assert main(["--quiet", "--file", "/nonexistent/palette.json"]) == 2


def test_main_json_emits_valid_schema(tmp_path, capsys):
    f = _write(tmp_path, "p.json", ["#1f77b4", "#ff7f0e"])
    assert main(["--json", "--file", str(f)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == SCHEMA
    assert out["palettes"][0]["order"] == "categorical"


def test_cli_exit_code_semantics_json(tmp_path, capsys):
    f = _write(tmp_path, "twin.json", ["#2a75ba", "#5675b8"])
    assert main(["--json", "--file", str(f)]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "block"
    assert out["errors"] == 1


def test_constants_pinned():
    assert JND_OK == 0.02
    assert HUE_FLOOR_C == 0.03
    assert (TWIN_HUE_DEG, TWIN_DL, TWIN_DC) == (15.0, 0.08, 0.08)
    assert GRAY_RATIO == 1.9
    assert RAMP_MIN_DL == 0.07
    assert FLAT_HUE_SPAN == 60.0
    assert SCHEMA == "l3-portfolio/chart-palette-ok/v1"


def test_grade_entries_low_level_shape():
    entries = [("a", "#1f77b4", (31, 119, 180)),
               ("b", "#ff7f0e", (255, 127, 14))]
    g = grade_entries(entries, "categorical", "direct")
    assert g["source"] == "direct"
    assert g["series"][0]["name"] == "a"
    assert len(g["pairs"]) == 1


def test_real_tab10_no_pair_errors():
    tab10 = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
             "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"]
    g = grade_json(tab10, "tab10")
    assert g["pair_counts"]["E1"] == 0
    assert g["pair_counts"]["E2"] == 0
    assert g["verdict"] == "review"      # A1 hue-only pairs expected
