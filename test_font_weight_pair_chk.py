"""Tests for font_weight_pair_chk (mm2 W548).

Citations for the encoded laws:
  * w3.org/TR/css-fonts-4 §2.2.1 Relative Weights (bolder/lighter bands)
  * w3.org/TR/css-fonts-4 font matching (weight search order per band)
  * developer.mozilla.org/en-US/docs/Web/CSS/font-weight (1-1000 range,
    keyword table, out-of-range declarations invalid/dropped)
  * CSS 2.1 §19.5 initial values (h1-h6 bold / UA default; body 400)
  * simplewoody.com font-weight-hierarchy guide + Toptal typographic
    hierarchy: adjacent 100-steps (400 vs 500) read identically in most
    families, so a <100 step is not a hierarchy signal.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import font_weight_pair_chk as fw  # noqa: E402


# ---------------------------------------------------------------- parse ----


def test_parse_numeric_forms():
    # MDN: bare number 1-1000 valid; decimals allowed
    assert fw.parse_weight("700") == (700.0, "numeric")
    assert fw.parse_weight("450.5") == (450.5, "numeric")
    assert fw.parse_weight(600) == (600.0, "numeric")
    assert fw.parse_weight("bold !important") == (700.0, "keyword")


def test_parse_keywords():
    # CSS 2.1/MDN: normal=400, bold=700; CSS Fonts 4 named weights
    assert fw.parse_weight("normal") == (400.0, "keyword")
    assert fw.parse_weight("BOLD") == (700.0, "keyword")
    assert fw.parse_weight("light") == (300.0, "keyword")
    assert fw.parse_weight("semibold") == (600.0, "keyword")
    assert fw.parse_weight("black") == (900.0, "keyword")


def test_parse_relative_keeps_number_none():
    assert fw.parse_weight("bolder") == (None, "bolder")
    assert fw.parse_weight("lighter") == (None, "lighter")


def test_parse_rejects_junk_and_bool():
    # fail-closed: never guess a weight
    for bad in ("", "heavier", "500px", "normal bold", None, [], True, 3 + 2j):
        with pytest.raises(fw.ScanError):
            fw.parse_weight(bad)


# ----------------------------------------------------------- relative -----


def test_relative_weight_bolder_bands():
    # CSS Fonts 4 §2.2.1 table, verbatim
    assert fw.relative_weight(100, "bolder") == 400
    assert fw.relative_weight(349, "bolder") == 400
    assert fw.relative_weight(350, "bolder") == 700
    assert fw.relative_weight(549, "bolder") == 700
    assert fw.relative_weight(550, "bolder") == 900
    assert fw.relative_weight(899, "bolder") == 900
    # 900 <= w: no change (next bolder face does not exist)
    assert fw.relative_weight(900, "bolder") == 900
    assert fw.relative_weight(950, "bolder") == 950


def test_relative_weight_lighter_bands():
    # w < 100: no change; 100<=w<550 -> 100; 550-750 -> 400;
    # 750-900 -> 700; >=900 -> 800
    assert fw.relative_weight(50, "lighter") == 50
    assert fw.relative_weight(100, "lighter") == 100
    assert fw.relative_weight(400, "lighter") == 100
    assert fw.relative_weight(549, "lighter") == 100
    assert fw.relative_weight(550, "lighter") == 400
    assert fw.relative_weight(749, "lighter") == 400
    assert fw.relative_weight(750, "lighter") == 700
    assert fw.relative_weight(899, "lighter") == 700
    assert fw.relative_weight(900, "lighter") == 800


def test_relative_weight_bad_direction():
    with pytest.raises(fw.ScanError):
        fw.relative_weight(400, "heavier")


# ------------------------------------------------------------ faces -------


def test_match_face_exact_hit():
    assert fw.match_face(700, [300, 400, 700]) == 700


def test_match_face_midband_prefers_up_to_500():
    # CSS Fonts 4 matching: 400<=desired<=500 checks >= desired ascending
    # up to 500 first, then below descending. Spec example: faces {300,700}
    # -> desired 400 renders 300, desired 500 renders 300.
    assert fw.match_face(400, [300, 700]) == 300
    assert fw.match_face(500, [300, 700]) == 300
    assert fw.match_face(600, [300, 700]) == 700


def test_match_face_midband_with_real_500():
    # faces {400,500,700}: desired 450 -> 500 (up to 500 first)
    assert fw.match_face(450, [400, 500, 700]) == 500
    # desired 400 -> exact
    assert fw.match_face(400, [400, 500, 700]) == 400


def test_match_face_below_four_hundred_searches_down():
    # desired < 400: <= desired descending first, then > desired ascending
    assert fw.match_face(250, [100, 400, 700]) == 100
    assert fw.match_face(200, [300, 400]) == 300  # nothing <=, go up


def test_match_face_above_five_hundred_searches_up():
    # desired > 500: >= desired ascending first, then < descending
    assert fw.match_face(600, [400, 500, 800]) == 800
    assert fw.match_face(600, [400, 500]) == 500
    assert fw.match_face(950, [100, 900]) == 900


def test_match_face_empty_raises():
    with pytest.raises(fw.ScanError):
        fw.match_face(400, [])


def test_effective_weight_substitution_changes_declared():
    # h1 declares 600; family has {300,700} -> renders 700, not 600
    w, notes = fw.effective_weight("600", available=[300, 700])
    assert (w, notes) == (700.0, [])


def test_effective_weight_relative_against_parent():
    w, _ = fw.effective_weight("bolder", parent=400)
    assert w == 700
    w, _ = fw.effective_weight("lighter", parent=700)
    assert w == 400


def test_effective_weight_out_of_range_not_clamped():
    # MDN: values outside 1-1000 make the declaration invalid; the browser
    # drops it rather than clamping, so callers must fall back to the UA.
    w, notes = fw.effective_weight("1200")
    assert w is None and notes[0]["reason"] == "out_of_range"
    w, notes = fw.effective_weight("0")
    assert w is None and notes[0]["reason"] == "out_of_range"


def test_effective_weight_unparsable():
    w, notes = fw.effective_weight("quite bold")
    assert w is None and notes[0]["reason"] == "unparsable"


# --------------------------------------------------------------- scan -----


def test_scan_bare_roles_only():
    decls = fw.scan_css_weights(
        "h1 { font-weight: 300 }\n"
        ".h1 { font-weight: 900 }\n"
        "h1 .inner { font-weight: 900 }\n"
        "body { font-weight: 400 }\n"
        "p { font-weight: 200 }\n")
    assert [(d["role"], d["value"]) for d in decls] == [("h1", "300"),
                                                        ("body", "400")]


def test_scan_last_wins_order_recorded():
    decls = fw.scan_css_weights("h1{font-weight:200} h1{font-weight:800}")
    assert [d["value"] for d in decls] == ["200", "800"]
    assert [d["order"] for d in decls] == [1, 2]


def test_scan_media_envelope():
    decls = fw.scan_css_weights(
        "@media (min-width: 768px) { h1 { font-weight: 800 } }\n"
        "@media (max-width: 767px) { h1 { font-weight: 400 } }\n")
    assert [(d["min_width"], d["max_width"], d["value"]) for d in decls] == [
        (768.0, fw.INF, "800"), (0.0, 767.0, "400")]


def test_scan_print_dropped_and_nonwidth_kept():
    decls = fw.scan_css_weights(
        "@media print { h1 { font-weight: 100 } }\n"
        "@media (prefers-reduced-motion: reduce) { h2 { font-weight: 500 } }\n")
    # print never applies on screen; a non-width feature still applies at
    # every breakpoint (conservative: full envelope)
    assert [(d["role"], d["value"]) for d in decls] == [("h2", "500")]


def test_scan_comments_and_strings_ignored():
    decls = fw.scan_css_weights(
        "/* h1 { font-weight: 100 } */\n"
        "h2::before { content: 'font-weight: 100' }\n"
        "h3 { font-weight: 600 }")
    assert [(d["role"], d["value"]) for d in decls] == [("h3", "600")]


def test_scan_shorthand_not_mistaken():
    # `font: 600 16px/1.4 Inter` sets weight via shorthand; the longhand
    # regex must not grab '600' from an unrelated property name.
    decls = fw.scan_css_weights("h1 { font-weighty: 600 }\n"
                                "h2 { -webkit-font-weight: 600 }\n"
                                "h3 { font-weight: 600 }")
    assert [d["role"] for d in decls] == ["h3"]


def test_scan_rejects_non_string():
    with pytest.raises(fw.ScanError):
        fw.scan_css_weights(42)


def test_resolve_scale_folds_per_breakpoint():
    decls = fw.scan_css_weights(
        "body{font-weight:400}\n"
        "@media (min-width:768px){h1{font-weight:800}}\n"
        "h1{font-weight:400}\n")
    weights, unresolved = fw.resolve_weight_scale(decls, [360, 1200])
    # source order: the later flat h1:400 wins at both breakpoints,
    # except 1200 where the media rule has higher order too -> still 400.
    assert weights[360]["h1"] == "400"
    assert weights[1200]["h1"] == "400"
    assert unresolved == []


def test_resolve_scale_unparsable_goes_to_unresolved():
    decls = fw.scan_css_weights("h1{font-weight:banana} h2{font-weight:700}")
    weights, unresolved = fw.resolve_weight_scale(decls, [768])
    assert "h1" not in weights[768]
    assert unresolved[0]["role"] == "h1"
    assert "cannot parse" in unresolved[0]["reason"]


def test_resolve_scale_empty_breakpoints():
    with pytest.raises(fw.ScanError):
        fw.resolve_weight_scale([], [])


# ------------------------------------------------------------ grading -----


def test_ua_defaults_pass_when_nothing_declared():
    # CSS 2.1 §19.5: headings are bold (700) vs body 400 -> delta 300.
    # A page with no font-weight rules passes by construction.
    rep = fw.check_weights({"body": "400"})
    assert rep["ok"] is True
    assert rep["matrix"][360]["h1"] == 700
    assert rep["findings"] == []


def test_fw001_equal_weight_with_sizes_is_error():
    rep = fw.check_weights({"body": "400", "h1": "400"},
                           sizes={"body": 16, "h1": 16})
    codes = [f["code"] for f in rep["findings"]]
    assert fw.FW_NO_CONTRAST in codes
    f = [x for x in rep["findings"] if x["code"] == fw.FW_NO_CONTRAST][0]
    assert f["severity"] == "error"
    assert rep["ok"] is False


def test_fw001_silent_when_size_carries_the_step():
    # h1 at body weight but 2.5x body size is a legitimate hierarchy
    # (UA size ladder CSS 2.1 §19.5 pairs 2em/1.5em with 700/400).
    rep = fw.check_weights({"body": "400", "h1": "400"},
                           sizes={"body": 16, "h1": 40})
    assert [f for f in rep["findings"] if f["role"] == "h1"] == []


def test_fw001_tie_silent_without_size_evidence_by_default():
    # No sizes passed -> the size step is unknown, not presumed broken.
    # flag_size_unknown=True opts into the audit warning instead.
    rep = fw.check_weights({"body": "400", "h1": "400"})
    assert [f for f in rep["findings"] if f["role"] == "h1"] == []
    rep2 = fw.check_weights({"body": "400", "h1": "400"},
                            flag_size_unknown=True)
    f = [x for x in rep2["findings"] if x["code"] == fw.FW_NO_CONTRAST][0]
    assert f["severity"] == "warning"
    assert rep2["ok"] is True


def test_fw002_lighter_than_body_is_error():
    rep = fw.check_weights({"body": "700", "h1": "400"})
    f = [x for x in rep["findings"] if x["code"] == fw.FW_LIGHTER][0]
    assert f["severity"] == "error"
    assert rep["ok"] is False


def test_fw003_flat_ladder_headings():
    rep = fw.check_weights({"body": "400", "h1": "700", "h2": "700",
                            "h3": "900"}, [360], flag_size_unknown=True)
    flats = [f for f in rep["findings"] if f["code"] == fw.FW_FLAT]
    assert [f["role"] for f in flats] == ["h2"]
    assert flats[0]["severity"] == "warning"


def test_fw003_covered_by_size_step():
    rep = fw.check_weights({"body": "400", "h1": "700", "h2": "700"},
                           sizes={"body": 16, "h1": 32, "h2": 32 * 1.5})
    assert [f for f in rep["findings"] if f["code"] == fw.FW_FLAT] == []


def test_fw004_indistinct_delta():
    # 400 vs 500: the classic regular/medium mush (simplewoody, Toptal)
    rep = fw.check_weights({"body": "400", "h1": "500", "h2": "600",
                            "h3": "900"}, [360])
    ids = [f for f in rep["findings"] if f["code"] == fw.FW_INDISTINCT]
    assert sorted(f["role"] for f in ids) == ["h1", "h2"]
    assert all(f["severity"] == "warning" for f in ids)
    assert rep["ok"] is True


def test_fw004_min_delta_configurable():
    rep = fw.check_weights({"body": "400", "h1": "500"}, min_delta=0)
    assert [f for f in rep["findings"] if f["code"] == fw.FW_INDISTINCT] == []


def test_fw005_out_of_range_flags_before_fallback():
    rep = fw.check_weights({"body": "400", "h1": "1200"}, [360])
    oob = [f for f in rep["findings"] if f["code"] == fw.FW_OUT_OF_RANGE]
    assert len(oob) == 1 and oob[0]["severity"] == "error"
    assert rep["ok"] is False
    # declaration dropped -> UA 700 applies, so no FW001 as well
    assert [f for f in rep["findings"] if f["code"] == fw.FW_NO_CONTRAST] == []
    assert rep["matrix"][360]["h1"] == 700


def test_fw005_zero_weight():
    rep = fw.check_weights({"body": "400", "h1": "0"})
    assert any(f["code"] == fw.FW_OUT_OF_RANGE for f in rep["findings"])


def test_relative_keyword_graded_after_resolution():
    # body 400, h1 bolder -> 700: clean. body 900, h1 bolder -> 900: equal.
    assert fw.check_weights({"body": "400", "h1": "bolder"})["ok"] is True
    rep = fw.check_weights({"body": "900", "h1": "bolder"},
                           sizes={"body": 16, "h1": 16})
    assert any(f["code"] == fw.FW_NO_CONTRAST and f["severity"] == "error"
               for f in rep["findings"])


def test_per_breakpoint_matrix_and_media_split():
    css = ("body{font-weight:400}\n"
           "h1{font-weight:400}\n"
           "@media (min-width:768px){h1{font-weight:800}}\n")
    rep = fw.check_css(css, breakpoints=[360, 1200],
                       sizes={"body": 16, "h1": 16})
    # media rule is later in source order -> 800 wins at 1200 only
    assert rep["matrix"][360]["h1"] == 400
    assert rep["matrix"][1200]["h1"] == 800
    errs = [f for f in rep["findings"] if f["severity"] == "error"]
    assert [f["breakpoint"] for f in errs] == [360]
    assert errs[0]["code"] == fw.FW_NO_CONTRAST


def test_nested_input_shape_passthrough():
    rep = fw.check_weights({360: {"body": "400", "h1": "400"},
                            1200: {"body": "400", "h1": "900"}},
                           breakpoints=[360, 1200])
    assert rep["matrix"][360]["h1"] == 400
    assert rep["matrix"][1200]["h1"] == 900


def test_custom_ladder_and_body_role():
    rep = fw.check_weights({"p": "400", "h1": "400"},
                           body_role="p", ladder=("h1",),
                           sizes={"p": 16, "h1": 16})
    assert rep["rungs"] == ["p", "h1"]
    assert any(f["code"] == fw.FW_NO_CONTRAST and f["severity"] == "error"
               for f in rep["findings"])


def test_empty_weights_raises():
    with pytest.raises(fw.ScanError):
        fw.check_weights({})
    with pytest.raises(fw.ScanError):
        fw.check_weights("h1: 700")


def test_unresolved_input_is_carried_to_report():
    rep = fw.check_weights({"body": "400", "h1": "700"},
                           unresolved=[{"breakpoint": 360, "role": "h2",
                                        "value": "banana",
                                        "reason": "cannot parse"}])
    assert rep["unresolved"][0]["role"] == "h2"


def test_findings_sorted_and_counts_consistent():
    rep = fw.check_css(["body{font-weight:700} h1{font-weight:400}"],
                       breakpoints=[360, 768])
    keys = [(f["breakpoint"], f["role"], f["code"]) for f in rep["findings"]]
    assert keys == sorted(keys)
    assert rep["counts"]["errors"] + rep["counts"]["warnings"] == \
        len(rep["findings"])
    assert rep["counts"]["roles"] == len(rep["rungs"])
    assert rep["schema"] == fw.SCHEMA


def test_available_faces_can_create_fw001():
    # Declared h1:500 looks distinct from body:400, but a family shipping
    # only {400,700} matches 500 to 400 -> zero contrast (CSS Fonts 4
    # substitution hides the defect without available=).
    clean = fw.check_weights({"body": "400", "h1": "500"},
                             sizes={"body": 16, "h1": 16})
    assert [f for f in clean["findings"]
            if f["code"] == fw.FW_NO_CONTRAST] == []
    caught = fw.check_weights({"body": "400", "h1": "500"},
                              available=[400, 700],
                              sizes={"body": 16, "h1": 16})
    f = [x for x in caught["findings"] if x["code"] == fw.FW_NO_CONTRAST][0]
    assert f["severity"] == "error"
    assert caught["matrix"][360]["h1"] == 400


def test_format_findings_lines():
    rep = fw.check_weights({"body": "400", "h1": "400"},
                           sizes={"body": 16, "h1": 16})
    lines = fw.format_findings(rep)
    assert any(l.startswith("@360px h1 FW001_no_contrast [error]")
               for l in lines)


def test_check_css_accepts_list_and_rejects_empty():
    rep = fw.check_css(["h1{font-weight:700}", "body{font-weight:400}"])
    assert rep["ok"] is True
    with pytest.raises(fw.ScanError):
        fw.check_css([])


def test_deterministic_repeat_runs():
    css = "body{font-weight:400} h1{font-weight:500} h2{font-weight:500}"
    a = fw.check_css(css, sizes={"body": 16, "h1": 20, "h2": 20})
    b = fw.check_css(css, sizes={"body": 16, "h1": 20, "h2": 20})
    assert a == b


def test_html_style_blocks_end_to_end():
    html = ("<style>\n"
            "body { font-weight: 400 }\n"
            "h1 { font-weight: 400 }\n"
            "</style>")
    blocks = [html[html.index("<style>") + 7:html.index("</style>")]]
    rep = fw.check_css(blocks, sizes={"body": 16, "h1": 16})
    assert rep["ok"] is False
    assert any(f["code"] == fw.FW_NO_CONTRAST for f in rep["findings"])
