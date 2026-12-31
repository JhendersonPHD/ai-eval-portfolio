"""W346 offline tests: tools/check_css_zindex_layer_collision_cli.py.

Media-band z-index collision auditor. tmp_path fixtures only — no network,
no browser, no clock, no shared state.

Laws: L1 dead_band_override (error), L2 contested_overlap_band (error,
boundary_touch), L3 sign_crossing_band (error), L4 band_dependent_tier
(advisory, non-monotonic only), L5 opaque_scope (advisory, excluded from
L1-L4).
rc: 0 clean | 1 IO/audit failure | 2 findings / vacuous scope / strict.
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "check_css_zindex_layer_collision_cli.py"
FIXTURE = ROOT / "tools" / "css_zindex_layer_collision_example.css"

_spec = importlib.util.spec_from_file_location("zcoll", CLI)
zcoll = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(zcoll)

INF = float("inf")


def run(*args):
    return subprocess.run(
        [sys.executable, str(CLI), *map(str, args)],
        capture_output=True, text=True, timeout=120,
    )


def css(tmp_path, text, name="a.css"):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def audit(tmp_path, text, *extra, name="a.css"):
    p = css(tmp_path, text, name=name)
    r = run(p, "--json", *extra)
    assert r.returncode in (0, 2), r.stderr
    return json.loads(r.stdout)


def laws(env):
    return sorted(f["law"] for f in env["findings"])


def one(env, law):
    hits = [f for f in env["findings"] if f["law"] == law]
    assert len(hits) == 1, (law, env["findings"])
    return hits[0]


# ============================================================ length_px
def test_length_px_face_value():
    assert zcoll.length_px("640px", 16) == 640.0


def test_length_px_unitless_is_px():
    assert zcoll.length_px("900", 16) == 900.0


def test_length_px_rem_scales():
    assert zcoll.length_px("40rem", 16) == 640.0
    assert zcoll.length_px("40rem", 10) == 400.0


def test_length_px_em_scales_like_rem():
    assert zcoll.length_px("20em", 16) == 320.0


def test_length_px_pt_and_pc():
    assert zcoll.length_px("72pt", 16) == 96.0
    assert zcoll.length_px("1pc", 16) == 8.0


def test_length_px_negative_allowed():
    assert zcoll.length_px("-12px", 16) == -12.0


def test_length_px_calc_unordered():
    assert zcoll.length_px("calc(100vw - 10px)", 16) is None


def test_length_px_percent_unordered():
    assert zcoll.length_px("50%", 16) is None


def test_length_px_viewport_units_unordered():
    assert zcoll.length_px("90vh", 16) is None
    assert zcoll.length_px("2dppx", 16) is None


def test_length_px_garbage_unordered():
    assert zcoll.length_px("", 16) is None
    assert zcoll.length_px("banana", 16) is None


# ======================================================== classify_media
def test_classify_min_width_interval():
    assert zcoll.classify_media("(min-width: 900px)", 16)[:3] == \
        ("interval", 900.0, INF)


def test_classify_max_width_interval():
    assert zcoll.classify_media("(max-width: 700px)", 16)[:3] == \
        ("interval", 0.0, 700.0)


def test_classify_and_conjunction_intersects():
    assert zcoll.classify_media(
        "(min-width: 600px) and (max-width: 1000px)", 16)[:3] == \
        ("interval", 600.0, 1000.0)


def test_classify_width_equality_single_point():
    assert zcoll.classify_media("(width: 500px)", 16)[:3] == \
        ("interval", 500.0, 500.0)

def test_classify_range_syntax_inclusive():
    assert zcoll.classify_media("(width >= 600px)", 16)[:3] == \
        ("interval", 600.0, INF)
    assert zcoll.classify_media("(600px <= width)", 16)[:3] == \
        ("interval", 600.0, INF)


def test_classify_range_syntax_strict_is_opaque():
    kind, _, _, reason = zcoll.classify_media("(width > 600px)", 16)
    assert kind == "opaque" and "strict" in reason


def test_classify_bare_screen_is_all():
    assert zcoll.classify_media("screen", 16)[:3] == ("all", 0.0, INF)
    assert zcoll.classify_media("all", 16)[0] == "all"


def test_classify_screen_and_width_interval():
    assert zcoll.classify_media("screen and (min-width: 700px)", 16)[:3] == \
        ("interval", 700.0, INF)


def test_classify_rem_breakpoint():
    assert zcoll.classify_media("(min-width: 40em)", 16)[:3] == \
        ("interval", 640.0, INF)


def test_classify_comma_query_opaque():
    kind, _, _, reason = zcoll.classify_media(
        "(min-width: 100px), (max-width: 50px)", 16)
    assert kind == "opaque" and "comma" in reason


def test_classify_not_query_opaque():
    assert zcoll.classify_media("not all", 16)[0] == "opaque"


def test_classify_only_query_opaque():
    assert zcoll.classify_media("only screen and (min-width: 600px)", 16)[0] \
        == "opaque"


def test_classify_orientation_opaque():
    kind, _, _, reason = zcoll.classify_media("(orientation: landscape)", 16)
    assert kind == "opaque" and "orientation" in reason


def test_classify_device_width_opaque():
    assert zcoll.classify_media("(max-device-width: 480px)", 16)[0] == "opaque"


def test_classify_height_opaque():
    assert zcoll.classify_media("(min-height: 400px)", 16)[0] == "opaque"


def test_classify_resolution_opaque():
    assert zcoll.classify_media("(min-resolution: 2dppx)", 16)[0] == "opaque"


def test_classify_prefers_opaque():
    kind, _, _, reason = zcoll.classify_media(
        "(prefers-reduced-motion: reduce)", 16)
    assert kind == "opaque" and "prefers-reduced-motion" in reason


def test_classify_hover_pointer_opaque():
    assert zcoll.classify_media("(hover: none)", 16)[0] == "opaque"
    assert zcoll.classify_media("(pointer: coarse)", 16)[0] == "opaque"


def test_classify_unsatisfiable_band_opaque():
    kind, _, _, reason = zcoll.classify_media(
        "(min-width: 900px) and (max-width: 500px)", 16)
    assert kind == "opaque" and "unsatisfiable" in reason


def test_classify_calc_length_opaque():
    assert zcoll.classify_media("(min-width: calc(100vw - 10px))", 16)[0] \
        == "opaque"


def test_classify_unknown_feature_opaque():
    assert zcoll.classify_media("(monochrome: 1)", 16)[0] == "opaque"


def test_classify_empty_opaque():
    assert zcoll.classify_media("", 16)[0] == "opaque"


# ========================================================= combine_scopes
def test_combine_scopes_empty_is_band_universal():
    assert zcoll.combine_scopes([], 16)[:3] == ("band", 0.0, INF)


def test_combine_scopes_nested_media_intersects():
    assert zcoll.combine_scopes(
        ["(min-width: 600px)", "(max-width: 1000px)"], 16)[:3] == \
        ("band", 600.0, 1000.0)


def test_combine_scopes_any_opaque_poisons():
    kind, _, _, reason = zcoll.combine_scopes(
        ["(min-width: 600px)", "(orientation: landscape)"], 16)
    assert kind == "opaque" and "orientation" in reason


def test_combine_scopes_bare_screen_band():
    assert zcoll.combine_scopes(["screen"], 16)[:3] == ("band", 0.0, INF)


# =========================================================== specificity
def test_specificity_simple_class():
    assert zcoll.specificity(".a") == (0, 1, 0)


def test_specificity_id_class_type():
    assert zcoll.specificity("#id .c d") == (1, 1, 1)


def test_specificity_pseudo_class_counts_b():
    assert zcoll.specificity(".a:hover") == (0, 2, 0)


def test_specificity_pseudo_element_counts_c():
    assert zcoll.specificity(".a::before") == (0, 1, 1)


def test_specificity_where_contributes_zero():
    assert zcoll.specificity(":where(.x) .a") == (0, 1, 0)


def test_specificity_not_takes_argument():
    assert zcoll.specificity(".a:not(#id)") == (1, 1, 0)


def test_specificity_no_parens_selector_does_not_crash():
    assert zcoll.specificity("[data-x=y]") == (0, 1, 0)


# ========================================================= final_compound
def test_final_compound_class_only():
    assert zcoll.final_compound(".nav") == "||nav"


def test_final_compound_drops_pseudo_and_attr():
    assert zcoll.final_compound("header .nav:not(.open)") == "||nav"
    assert zcoll.final_compound(".a[data-x]") == "||a"


def test_final_compound_element_and_class_sorted():
    assert zcoll.final_compound("div.b.a") == "div||a,b"


def test_final_compound_id():
    assert zcoll.final_compound("#top") == "|top|"


def test_final_compound_star():
    assert zcoll.final_compound("*") == "||"


def test_final_compound_empty():
    assert zcoll.final_compound("") == "||"


def test_final_compound_element_lowercased_classes_kept():
    # type selectors are case-insensitive in HTML; class names are not
    assert zcoll.final_compound("DIV.Foo") == "div||Foo"


# ============================================================ resolve_int
def test_resolve_int_literal():
    assert zcoll.resolve_int("42", {}) == (42, "int")


def test_resolve_int_negative():
    assert zcoll.resolve_int("-5", {}) == (-5, "int")


def test_resolve_int_strips_important():
    assert zcoll.resolve_int("10 !important", {}) == (10, "int")


def test_resolve_int_auto():
    assert zcoll.resolve_int("auto", {}) == (None, "auto")


def test_resolve_int_global_keyword():
    assert zcoll.resolve_int("inherit", {}) == (None, "keyword")
    assert zcoll.resolve_int("revert-layer", {}) == (None, "keyword")


def test_resolve_int_var_from_props():
    assert zcoll.resolve_int("var(--z-hi)", {"--z-hi": "50"}) == (50, "int")


def test_resolve_int_var_fallback():
    assert zcoll.resolve_int("var(--missing, 7)", {}) == (7, "int")


def test_resolve_int_var_unresolvable():
    assert zcoll.resolve_int("var(--missing)", {}) == (None, "var_unresolved")


def test_resolve_int_calc_other():
    assert zcoll.resolve_int("calc(1 + 2)", {}) == (None, "other")


# ============================================================ parse step
def test_parse_basic_decl_fields():
    d, c = zcoll.parse_stylesheet(".a { z-index: 5 }")
    assert len(d) == 1
    rec = d[0]
    assert rec["selector"] == ".a" and rec["value"] == 5
    assert rec["line"] == 1 and rec["order"] == 0
    assert rec["important"] is False and rec["opaque"] is False


def test_parse_media_keeps_chain_and_band():
    d, _ = zcoll.parse_stylesheet(
        "@media (min-width:900px){ .a{ z-index: 5 } }")
    assert d[0]["media"] == ["(min-width:900px)"]
    assert d[0]["lo"] == 900.0 and d[0]["hi"] == INF


def test_parse_nested_media_intersect():
    d, _ = zcoll.parse_stylesheet(
        "@media (min-width:600px){@media (max-width:1000px){.b{z-index:3}}}")
    assert d[0]["lo"] == 600.0 and d[0]["hi"] == 1000.0
    assert d[0]["media"] == ["(min-width:600px)", "(max-width:1000px)"]


def test_parse_important_flag():
    d, _ = zcoll.parse_stylesheet(".a{ z-index: 1 !important }")
    assert d[0]["important"] is True and d[0]["value"] == 1


def test_parse_selector_list_expands_census():
    d, c = zcoll.parse_stylesheet(".a, .b > .c { z-index: 4 }")
    assert [x["selector"] for x in d] == [".a", ".b > .c"]
    assert c["selector_lists_expanded"] == 2


def test_parse_keyframes_body_skipped():
    d, c = zcoll.parse_stylesheet(
        "@keyframes k { from { z-index: 9 } } .a{z-index:1}")
    assert [x["value"] for x in d] == [1]
    assert c["at_wrappers_opaque"] == 0


def test_parse_layer_wrapped_opaque():
    d, c = zcoll.parse_stylesheet("@layer base { .l { z-index: 9 } }")
    assert d[0]["opaque"] is True
    assert c["at_wrappers_opaque"] == 1


def test_parse_supports_wrapped_opaque():
    d, _ = zcoll.parse_stylesheet(
        "@supports (display: grid) { .s { z-index: 3 } }")
    assert d[0]["opaque"] is True


def test_parse_container_wrapped_opaque():
    d, _ = zcoll.parse_stylesheet("@container w (min-width: 500px){.c{z-index:2}}")
    assert d[0]["opaque"] is True


def test_parse_css_nesting_joins_descendant():
    d, c = zcoll.parse_stylesheet(".p{ .q{ z-index: 2 } }")
    assert d[0]["selector"] == ".p .q"
    assert d[0]["spec"] == (0, 2, 0)
    assert c["nested_rule_blocks"] == 1


def test_parse_nested_media_inside_rule():
    d, _ = zcoll.parse_stylesheet(
        ".p{ @media (min-width:800px){ .q{ z-index: 2 } } }")
    assert d[0]["selector"] == ".p .q"
    assert d[0]["lo"] == 800.0


def test_parse_child_combinator_nesting():
    d, _ = zcoll.parse_stylesheet(".p{ > .q{ z-index: 2 } }")
    assert d[0]["selector"] == ".p> .q" or d[0]["selector"] == ".p > .q"


def test_parse_custom_property_feeds_var():
    d, _ = zcoll.parse_stylesheet(
        ":root { --z-hi: 50 } .a { z-index: var(--z-hi) }")
    assert d[0]["value"] == 50


def test_parse_comments_do_not_shift_lines():
    d, _ = zcoll.parse_stylesheet("/* hello\nworld */\n.a{ z-index: 5 }")
    assert d[0]["line"] == 3


def test_parse_non_zindex_props_ignored():
    d, _ = zcoll.parse_stylesheet(".a { position: relative; z-index: 2; }")
    assert len(d) == 1 and d[0]["value"] == 2


# ======================================================= sampling helpers
def test_sample_widths_includes_bounds_midpoints_and_above():
    pts = zcoll.sample_widths([(0.0, 700.0), (900.0, INF)])
    assert 700.0 in pts and 900.0 in pts
    assert any(0.0 < p < 700.0 for p in pts)
    assert any(p > 900.0 for p in pts)
    assert pts == sorted(pts)


def test_active_at_band_edges_inclusive():
    d, _ = zcoll.parse_stylesheet("@media (max-width:700px){.a{z-index:1}}")
    assert zcoll.active_at(d, 700.0) == d  # max-width matches AT boundary
    assert zcoll.active_at(d, 700.1) == []


def test_winner_prefers_important():
    d, _ = zcoll.parse_stylesheet(
        ".a{ z-index: 1000 } .a{ z-index: 5 !important }")
    w = zcoll.winner_at(d, 500.0)
    assert w["value"] == 5


def test_winner_prefers_specificity_then_order():
    d, _ = zcoll.parse_stylesheet(
        "#x.a{ z-index: 1 } .a{ z-index: 2 }")
    assert zcoll.winner_at(d, 500.0)["value"] == 1
    e, _ = zcoll.parse_stylesheet(".a{ z-index: 1 } .a{ z-index: 2 }")
    assert zcoll.winner_at(e, 500.0)["value"] == 2


def test_band_segments_collapse_equal_runs():
    d, _ = zcoll.parse_stylesheet(
        ".a{ z-index: 1 }\n@media (min-width:600px){ .a{ z-index: 9 } }")
    segs = zcoll.band_segments([0.0, 300.0, 600.0, 1200.0], d)
    assert [s["value"] for s in segs] == [1, 9]
    assert "_key" not in segs[0]


def test_band_segments_empty_when_no_active():
    d, _ = zcoll.parse_stylesheet(
        "@media (min-width:600px){ .a{ z-index: 9 } }")
    segs = zcoll.band_segments([100.0, 200.0], d)
    assert segs == []


def test_fmt_band_forms():
    assert zcoll.fmt_band(0.0, INF) == "any width"
    assert zcoll.fmt_band(900.0, INF) == ">=900px"
    assert zcoll.fmt_band(0.0, 700.0) == "<=700px"
    assert zcoll.fmt_band(500.0, 500.0) == "==500px"
    assert zcoll.fmt_band(100.0, 700.0) == "100-700px"


def test_contains_and_overlap():
    assert zcoll.contains((0.0, 1000.0), (300.0, 700.0))
    assert zcoll.overlap_of((0.0, 700.0), (500.0, 1600.0)) == (500.0, 700.0)
    assert zcoll.overlap_of((0.0, 500.0), (700.0, INF)) is None


# ==================================================== collect/fragments
def test_collect_paths_sorts_and_walks(tmp_path):
    css(tmp_path, ".a{z-index:1}", name="b.css")
    css(tmp_path, ".a{z-index:1}", name="a.css")
    (tmp_path / "sub").mkdir()
    css(tmp_path, ".a{z-index:1}", name="sub/c.html")
    out = zcoll.collect_paths([], [str(tmp_path)])
    assert [Path(p).name for p in out] == ["a.css", "b.css", "c.html"]


def test_collect_paths_skips_vendor_dirs(tmp_path):
    (tmp_path / "node_modules").mkdir()
    css(tmp_path, ".a{z-index:1}", name="node_modules/x.css")
    css(tmp_path, ".a{z-index:1}", name="keep.css")
    out = zcoll.collect_paths([], [str(tmp_path)])
    assert [Path(p).name for p in out] == ["keep.css"]


def test_collect_paths_dedupes(tmp_path):
    p = css(tmp_path, ".a{z-index:1}")
    out = zcoll.collect_paths([str(p), str(p)], [])
    assert out == [str(p)]


def test_collect_paths_missing_root_raises(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        zcoll.collect_paths([], [str(tmp_path / "nope")])


def test_fragments_html_style_blocks():
    frs = zcoll.fragments("a.html", "<p>x</p>\n<style>.a{z-index:2}</style>")
    assert len(frs) == 1 and frs[0][0] > 0


def test_fragments_css_is_whole_file():
    assert zcoll.fragments("a.css", ".a{z-index:2}") == [(0, ".a{z-index:2}")]


# ============================================================== L1 law

def test_l1_media_rule_never_wins_later_important_base(tmp_path):
    env = audit(tmp_path, (
        "@media (min-width:900px){ .nav{ z-index: 5 } }\n"
        ".nav{ z-index: 500 !important }"))
    f = one(env, "L1")
    assert f["severity"] == "error"
    assert f["line"] == 1 and f["band"] == ">=900px"
    assert f["winner_value"] == 500


def test_l1_dead_rule_survives_even_specificity(tmp_path):
    env = audit(tmp_path, (
        "@media (min-width:900px){ .nav{ z-index: 5 } }\n"
        "header .nav{ z-index: 1000 }"))
    assert env["by_law"]["L1"] == 1


def test_l1_base_only_dupes_not_reported(tmp_path):
    env = audit(tmp_path, ".a{ z-index: 1 }\n.a{ z-index: 2 }")
    assert env["by_law"]["L1"] == 0
    assert env["by_law"]["L2"] == 0  # W324/W334 own base-scope axis


def test_l1_live_media_rule_clean(tmp_path):
    env = audit(tmp_path, (
        ".nav{ z-index: 500 }\n"
        "@media (min-width:900px){ .nav{ z-index: 5 !important } }"))
    assert env["by_law"]["L1"] == 0


def test_l1_specific_base_outwins_media_rule(tmp_path):
    env = audit(tmp_path, (
        "header .a{ z-index: 10 }\n"
        "@media (min-width:900px){ .a{ z-index: 9 } }"))
    f = one(env, "L1")
    assert f["winner_value"] == 10 and f["band"] == ">=900px"


def test_l1_equal_cascade_later_media_rule_live(tmp_path):
    # media rule is last in source order -> it DOES win its band: no L1
    env = audit(tmp_path, (
        ".a{ z-index: 10 }\n@media (min-width:900px){ .a{ z-index: 9 } }"))
    assert env["findings"] == []


def test_l1_auto_value_excluded(tmp_path):
    env = audit(tmp_path, (
        ".a{ z-index: 10 }\n@media (min-width:900px){ .a{ z-index: auto } }"))
    assert env["census"]["auto"] == 1
    assert env["by_law"]["L1"] == 0


# ============================================================== L2 law
def test_l2_overlapping_bands_fire(tmp_path):
    env = audit(tmp_path, (
        "@media (min-width:100px) and (max-width:700px){.t{z-index:60}}\n"
        "@media (min-width:500px) and (max-width:1600px){.t{z-index:70}}"))
    f = one(env, "L2")
    assert f["severity"] == "error"
    assert f["overlap"] == "500-700px"
    assert f["winner_value"] == 70
    assert f["boundary_touch"] is False


def test_l2_boundary_touch_single_width(tmp_path):
    env = audit(tmp_path, (
        "@media (max-width:700px){.t{z-index:20}}\n"
        "@media (min-width:700px){.t{z-index:30}}"))
    f = one(env, "L2")
    assert f["boundary_touch"] is True
    assert f["overlap"] == "==700px"


def test_l2_disjoint_bands_clean(tmp_path):
    env = audit(tmp_path, (
        "@media (max-width:700px){.t{z-index:20}}\n"
        "@media (min-width:701px){.t{z-index:30}}"))
    assert env["findings"] == []


def test_l2_containment_not_l2(tmp_path):
    env = audit(tmp_path, (
        ".t{z-index:10}\n@media (min-width:1200px){.t{z-index:40}}"))
    assert env["by_law"]["L2"] == 0
    assert env["by_law"]["L3"] == 0


def test_l2_same_value_no_conflict(tmp_path):
    env = audit(tmp_path, (
        "@media (min-width:100px) and (max-width:700px){.t{z-index:60}}\n"
        "@media (min-width:500px) and (max-width:1600px){.t{z-index:60}}"))
    assert env["by_law"]["L2"] == 0


def test_l2_different_targets_not_compared(tmp_path):
    env = audit(tmp_path, (
        "@media (min-width:100px) and (max-width:700px){.a{z-index:60}}\n"
        "@media (min-width:500px) and (max-width:1600px){.b{z-index:70}}"))
    assert env["by_law"]["L2"] == 0


def test_l2_base_band_excluded(tmp_path):
    env = audit(tmp_path, (
        ".t{z-index:5}\n@media (min-width:500px){.t{z-index:70}}"))
    assert env["by_law"]["L2"] == 0  # base rule always active = L1 territory


# ============================================================== L3 law
def test_l3_sign_crossing_fires(tmp_path):
    env = audit(tmp_path, (
        ".b{ z-index: -5 }\n"
        "@media (min-width:800px){ .b{ z-index: 5 } }"))
    f = one(env, "L3")
    assert f["severity"] == "error"
    assert f["neg_band"] == "<=800px"
    assert "800" in f["pos_band"]


def test_l3_all_negative_clean(tmp_path):
    env = audit(tmp_path, (
        ".b{ z-index: -5 }\n@media (min-width:800px){ .b{ z-index: -1 } }"))
    assert env["by_law"]["L3"] == 0


def test_l3_zero_not_negative(tmp_path):
    env = audit(tmp_path, ".b{ z-index: 0 }")
    assert env["by_law"]["L3"] == 0


def test_l3_effective_only_when_it_wins(tmp_path):
    # -1 exists in source but never wins the cascade at any width
    env = audit(tmp_path, (
        ".b{ z-index: 5 }\n.b{ z-index: -1 }\n.b{ z-index: 7 }"))
    assert env["by_law"]["L3"] == 0


# ============================================================== L4 law
def test_l4_non_monotonic_ladder_fires(tmp_path):
    env = audit(tmp_path, (
        ".f{ z-index: 50 }\n"
        "@media (min-width:600px) and (max-width:1000px){.f{z-index:30}}\n"
        "@media (min-width:1001px){.f{z-index:70}}"))
    f = one(env, "L4")
    assert f["severity"] == "advisory"
    assert "50 -> 30" in f["detail"]
    assert f["segments"] and f["truncated"] is False


def test_l4_monotonic_ladder_clean(tmp_path):
    env = audit(tmp_path, (
        ".f{ z-index: 10 }\n"
        "@media (min-width:600px){.f{z-index:20}}\n"
        "@media (min-width:1000px){.f{z-index:30}}"))
    assert env["by_law"]["L4"] == 0


def test_l4_two_step_monotonic_clean(tmp_path):
    env = audit(tmp_path, (
        ".f{ z-index: 20 }\n@media (min-width:600px){.f{z-index:30}}"))
    assert env["findings"] == []


def test_l4_two_step_decreasing_monotonic_clean(tmp_path):
    env = audit(tmp_path, (
        ".f{ z-index: 30 }\n@media (min-width:600px){.f{z-index:20}}"))
    assert env["by_law"]["L4"] == 0


def test_l4_table_capped(tmp_path):
    body = ".g%d{ z-index: 50 }\n@media (min-width:600px) and " \
           "(max-width:1000px){.g%d{z-index:30}}\n" \
           "@media (min-width:1001px){.g%d{z-index:70}}\n"
    env = audit(tmp_path, "".join(body % (i, i, i) for i in range(3)),
                "--max-band-tables", "1")
    tables = [f for f in env["findings"]
              if f["law"] == "L4" and f["segments"]]
    assert len(tables) == 1
    trunks = [f for f in env["findings"]
              if f["law"] == "L4" and f["truncated"]]
    assert len(trunks) == 2


# ============================================================== L5 law
def test_l5_orientation_opaque_fires(tmp_path):
    env = audit(tmp_path,
                "@media (orientation: landscape){ .r{ z-index: 40 } }")
    f = one(env, "L5")
    assert f["severity"] == "advisory"
    assert "orientation" in f["reason"]
    assert f["media"] == ["(orientation: landscape)"]


def test_l5_excluded_from_other_laws(tmp_path):
    # same target: opaque band + a real band — L1-L4 must stay silent
    env = audit(tmp_path, (
        "@media (orientation: landscape){ .r{ z-index: 40 } }\n"
        "@media (orientation: portrait){ .r{ z-index: 1 } }"))
    assert laws(env) == ["L5", "L5"]


def test_l5_layer_wrapped_opaque(tmp_path):
    env = audit(tmp_path, "@layer base { .l { z-index: 9 } }")
    assert one(env, "L5")["reason"]


def test_l5_css_var_unresolved_only_censused(tmp_path):
    env = audit(tmp_path, ".v{ z-index: var(--nope) }")
    assert env["census"]["var_unresolved"] == 1
    assert env["findings"] == []


# =============================================== combined / determinism
def test_repo_fixture_contract(tmp_path):
    r = run(FIXTURE, "--json")
    assert r.returncode == 2
    env = json.loads(r.stdout)
    counts = {f["law"] for f in env["findings"]}
    assert counts == {"L1", "L2", "L3", "L4", "L5"}
    by = {c: n for c, n in env["by_law"].items() if n}
    assert by == {"L1": 1, "L2": 1, "L3": 1, "L4": 1, "L5": 1}
    for f in env["findings"]:
        assert "bad-" in f["selector"]  # good block produces zero


def test_output_deterministic(tmp_path):
    p = css(tmp_path, (
        "@media (max-width:700px){.t{z-index:20}}\n"
        "@media (min-width:500px){.t{z-index:30}}\n"
        ".u{z-index:-1}\n@media (orientation: landscape){.u{z-index:2}}"))
    a = run(p, "--json").stdout
    b = run(p, "--json").stdout
    assert a == b


def test_html_style_blocks_judged(tmp_path):
    p = css(tmp_path, (
        "<html><body><style>\n"
        "body .a{ z-index: 10 }\n"
        "@media (min-width:900px){ .a{ z-index: 5 } }\n"
        "</style></body></html>"), name="page.html")
    r = run(p, "--json")
    env = json.loads(r.stdout)
    assert env["census"]["style_blocks"] == 1
    f = one(env, "L1")
    assert f["line"] == 3  # fragment offset added back
    assert f["winner_value"] == 10


def test_two_files_scoped_separately(tmp_path):
    a = css(tmp_path, "@media (min-width:900px){ .n{ z-index: 5 } }",
            name="a.css")
    b = css(tmp_path, ".n{ z-index: 500 !important }", name="b.css")
    env = json.loads(run(a, b, "--json").stdout)
    # cross-file cascade is out of scope by design: L1 can't fire
    assert env["by_law"]["L1"] == 0
    assert env["scope"]["files_scanned"] == 2


def test_nesting_flips_detect(tmp_path):
    env = audit(tmp_path, (
        ".p{ .q{ z-index: 30 } }\n"
        ".p > .q{ z-index: 40 }\n"
        "@media (min-width: 600px) and (max-width: 1000px){ .p .q{z-index:20} }"))
    l4 = [f for f in env["findings"] if f["law"] == "L4"]
    assert len(l4) == 1  # 40 wins base, 20 mid-band, 40 above: non-monotonic


# ============================================================ CLI contract
def test_rc_zero_on_clean(tmp_path):
    p = css(tmp_path, ".a{ z-index: 5 }")
    assert run(p).returncode == 0


def test_rc_two_on_errors(tmp_path):
    p = css(tmp_path, (
        "@media (max-width:700px){.t{z-index:20}}\n"
        "@media (min-width:700px){.t{z-index:30}}"))
    assert run(p).returncode == 2


def test_rc_two_advisory_only_not_strict(tmp_path):
    p = css(tmp_path, "@media (orientation: landscape){.r{z-index:1}}")
    assert run(p).returncode == 0  # advisories alone do not fail


def test_rc_two_strict_advisories(tmp_path):
    p = css(tmp_path, "@media (orientation: landscape){.r{z-index:1}}")
    assert run(p, "--strict-advisories").returncode == 2


def test_rc_two_vacuous(tmp_path):
    assert run("--root", str(tmp_path)).returncode == 2


def test_rc_one_missing_file(tmp_path):
    r = run(tmp_path / "nope.css")
    assert r.returncode == 1 and "error" in r.stderr.lower()


def test_version_flag():
    r = run("--version")
    assert r.returncode == 0
    assert "1.0.0" in r.stdout and zcoll.SCHEMA in r.stdout


def test_summary_lines(tmp_path):
    p = css(tmp_path, (
        ".b{ z-index: -5 }\n@media (min-width:800px){ .b{ z-index: 5 } }"))
    r = run(p)
    assert r.returncode == 2
    out = r.stdout
    assert "1 finding" in out and "1 error" in out
    assert "L3 sign_crossing_band: 1" in out


def test_quiet_suppresses_summary(tmp_path):
    p = css(tmp_path, ".a{ z-index: 5 }")
    assert run(p, "--quiet").stdout.strip() == ""


def test_json_out_file(tmp_path):
    src = css(tmp_path, ".a{ z-index: 5 }")
    out = tmp_path / "rep.json"
    r = run(src, "--json-out", str(out))
    assert r.returncode == 0
    env = json.loads(out.read_text())
    assert env["schema"] == zcoll.SCHEMA
    assert env["totals"]["z_index_declarations"] == 1


def test_md_out_file(tmp_path):
    src = css(tmp_path, ".b{ z-index: -5 }\n"
                        "@media (min-width:800px){ .b{ z-index: 5 } }")
    out = tmp_path / "rep.md"
    run(src, "--md-out", str(out))
    md = out.read_text()
    assert md.startswith("# ")
    assert "| law | name | severity | count |" in md
    assert "L3" in md and "sign_crossing_band" in md


def test_md_custom_title(tmp_path):
    src = css(tmp_path, ".a{z-index:1}")
    out = tmp_path / "r.md"
    run(src, "--md-out", str(out), "--title", "Portfolio CSS audit")
    assert out.read_text().startswith("# Portfolio CSS audit")


def test_rem_px_option_changes_bands(tmp_path):
    src = css(tmp_path, (
        "@media (min-width: 50rem){ .a{ z-index: 5 } }\n"
        ".a{ z-index: 9 }"))
    env16 = json.loads(run(src, "--json", "--rem-px", "16").stdout)
    env20 = json.loads(run(src, "--json", "--rem-px", "20").stdout)
    b16 = one(env16, "L1")["band"]
    b20 = one(env20, "L1")["band"]
    assert b16 == ">=800px" and b20 == ">=1000px"


def test_report_shape_keys(tmp_path):
    env = audit(tmp_path, ".a{z-index:1}")
    for k in ("schema", "tool", "version", "scope", "totals", "by_law",
              "census", "options", "findings", "law_names", "notes"):
        assert k in env, k
    assert env["schema"] == "l3-portfolio/css-zindex-layer-collision-audit/v1"
    assert list(env["by_law"]) == ["L1", "L2", "L3", "L4", "L5"]


def test_root_walk_finds_files(tmp_path):
    css(tmp_path, ".a{ z-index: -5 }\n@media (min-width:800px){ .a{z-index:5} }",
        name="deep/one.css")
    r = run("--root", str(tmp_path))
    assert r.returncode == 2


def test_stdlib_only_imports():
    src = CLI.read_text()
    head = src[: src.index("SCHEMA =")]
    assert "import tinycss" not in head
    for forbidden in ("subprocess", "socket", "urllib", "requests"):
        assert f"import {forbidden}" not in head


def test_empty_css_no_findings(tmp_path):
    env = audit(tmp_path, "")
    assert env["findings"] == []
    assert env["totals"]["z_index_declarations"] == 0


def test_cascade_direction_important_beats_specificity(tmp_path):
    # !important on the LOWER number must still win -> the higher-spec plain
    # rule is dead in-band (L1), proving cascade_key ordering
    env = audit(tmp_path, (
        "@media (min-width:900px){ #hdr .n{ z-index: 20 } }\n"
        ".n{ z-index: 30 !important }"))
    f = one(env, "L1")
    assert f["winner_value"] == 30
