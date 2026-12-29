"""W347 offline tests: tools/css_breakpoint_selector_coverage_cli.py.

Per-component (selector x property) media-band gap / boundary-collision
auditor. tmp_path fixtures only — no network, no browser, no shared state.

Laws: B1 component_band_gap (error), B2 component_boundary_collision
(error, boundary_touch), B3 sub_threshold_seam (advisory), B4
solo_off_ladder_breakpoint (advisory), B5 opaque_scope (advisory).
rc: 0 clean | 1 IO failure | 2 findings / vacuous scope / strict.
"""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "css_breakpoint_selector_coverage_cli.py"
FIXTURE = ROOT / "tools" / "css_breakpoint_selector_coverage_example.css"

_spec = importlib.util.spec_from_file_location("bscov", CLI)
assert _spec and _spec.loader
bscov = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bscov)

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
    r = run("--root", p.parent, "--file", name, "--json", *extra)
    assert r.returncode in (0, 2), (r.returncode, r.stderr)
    return r


def findings(r):
    return json.loads(r.stdout)["findings"]


# ---------------------------------------------------------------------------
# B1 — component band gap
# ---------------------------------------------------------------------------
def test_b1_gap_with_devices_is_error(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 599px) { .g { grid-template-columns: 1fr } }
        @media (min-width: 900px) { .g { grid-template-columns: 2fr } }
    """)
    assert r.returncode == 2
    b1 = [f for f in findings(r) if f["law"] == "B1"]
    assert len(b1) == 1
    assert b1[0]["severity"] == "error"
    assert b1[0]["gap"] == [599.0, 900.0]
    assert any("iPad mini" in d for d in b1[0]["devices_hit"])  # 768 in hole


def test_b1_base_rule_fills_gap_silently(tmp_path):
    r = audit(tmp_path, """
        .g { grid-template-columns: 1fr }
        @media (max-width: 599px) { .g { grid-template-columns: 1fr } }
        @media (min-width: 900px) { .g { grid-template-columns: 2fr } }
    """)
    assert [f for f in findings(r) if f["law"] == "B1"] == []


def test_b1_media_all_base_counts_as_fill(tmp_path):
    r = audit(tmp_path, """
        @media all { .g { display: flex } }
        @media (max-width: 599px) { .g { display: block } }
        @media (min-width: 900px) { .g { display: grid } }
    """)
    assert [f for f in findings(r) if f["law"] == "B1"] == []


def test_b1_gap_message_names_component_and_property(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 359px) { .hole { padding: 4px } }
        @media (min-width: 1281px) { .hole { padding: 8px } }
    """)
    b1 = [f for f in findings(r) if f["law"] == "B1"]
    assert b1 and ".hole" in b1[0]["message"]
    assert "padding" in b1[0]["message"]
    assert b1[0]["target"] == "||hole"


def test_b1_three_bands_two_holes(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 300px) { .t { gap: 1px } }
        @media (400px <= width <= 500px) { .t { gap: 2px } }
        @media (min-width: 700px) { .t { gap: 3px } }
    """)
    b1 = [f for f in findings(r) if f["law"] == "B1"]
    assert sorted(tuple(f["gap"]) for f in b1) == \
        [(300.0, 400.0), (500.0, 700.0)]


# ---------------------------------------------------------------------------
# B2 — boundary collision
# ---------------------------------------------------------------------------
def test_b2_exact_boundary_double_match(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 600px) { .n { display: block } }
        @media (min-width: 600px) { .n { display: flex } }
    """)
    assert r.returncode == 2
    b2 = [f for f in findings(r) if f["law"] == "B2"]
    assert len(b2) == 1
    assert b2[0]["boundary_touch"] is True
    assert b2[0]["overlap"] == [600.0, 600.0]
    assert "exactly 600px" in b2[0]["message"]


def test_b2_winner_is_later_at_equal_specificity(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 600px) { .n { display: block } }
        @media (min-width: 600px) { .n { display: flex } }
    """)
    b2 = [f for f in findings(r) if f["law"] == "B2"][0]
    assert b2["winner_line"] > b2["loser_line"]
    assert b2["values"] == ["flex", "block"]  # raw value, prop stripped


def test_b2_higher_specificity_wins_regardless_of_order(tmp_path):
    # same component target (.n:hover collapses to .n), higher specificity,
    # written FIRST — specificity must beat source order.
    r = audit(tmp_path, """
        @media (min-width: 600px) { .n:hover { display: flex } }
        @media (max-width: 900px) { .n { display: block } }
    """)
    b2 = [f for f in findings(r) if f["law"] == "B2"]
    assert len(b2) == 1
    assert b2[0]["winner_selector"] == ".n:hover"
    assert b2[0]["winner_line"] < b2[0]["loser_line"]


def test_b2_important_beats_specificity(tmp_path):
    r = audit(tmp_path, """
        @media (min-width: 600px) { .n { display: flex } }
        @media (max-width: 900px) { .n { display: block !important } }
    """)
    b2 = [f for f in findings(r) if f["law"] == "B2"]
    assert b2 and b2[0]["winner_line"] == 3  # !important row survives (L1 blank)
    assert b2[0]["values"][0] == "block"


def test_b2_overlap_zone_not_just_boundary(tmp_path):
    r = audit(tmp_path, """
        @media (min-width: 500px) and (max-width: 800px) {
            .z { flex-direction: row } }
        @media (min-width: 700px) and (max-width: 1000px) {
            .z { flex-direction: column } }
    """)
    b2 = [f for f in findings(r) if f["law"] == "B2"]
    assert len(b2) == 1
    assert b2[0]["boundary_touch"] is False
    assert b2[0]["overlap"] == [700.0, 800.0]
    assert "700-800px" in b2[0]["message"]


def test_b2_containment_is_intentional_silence(tmp_path):
    r = audit(tmp_path, """
        @media (min-width: 600px) { .c { gap: 1rem } }
        @media (min-width: 600px) and (max-width: 900px) {
            .c { gap: 2rem } }
    """)
    assert [f for f in findings(r) if f["law"] == "B2"] == []


def test_b2_identical_value_reuse_silent(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 900px) { .r { order: 2 } }
        @media (min-width: 600px) { .r { order: 2 } }
    """)
    assert [f for f in findings(r) if f["law"] == "B2"] == []
    d = json.loads(r.stdout)
    assert d["census"]["identical_value_reuses"] >= 1


def test_b2_value_case_insensitive_match(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 900px) { .r { overflow: NONE } }
        @media (min-width: 600px) { .r { overflow: none } }
    """)
    assert [f for f in findings(r) if f["law"] == "B2"] == []


def test_b2_different_properties_never_collide(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 600px) { .p { display: block } }
        @media (min-width: 600px) { .p { overflow: hidden } }
    """)
    assert [f for f in findings(r) if f["law"] == "B2"] == []


def test_b2_different_components_never_collide(tmp_path):
    # different ids/structure -> different targets -> cascade never crosses
    r = audit(tmp_path, """
        @media (min-width: 600px) { #x { display: flex } }
        @media (max-width: 900px) { p { display: block } }
    """)
    assert [f for f in findings(r) if f["law"] == "B2"] == []


# ---------------------------------------------------------------------------
# B3 — sub-threshold seam
# ---------------------------------------------------------------------------
def test_b3_small_seam_is_advisory(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 600px) { .s { padding: 8px } }
        @media (min-width: 612px) { .s { padding: 24px } }
    """, "--min-gap-px", "24")
    b3 = [f for f in findings(r) if f["law"] == "B3"]
    assert len(b3) == 1 and b3[0]["severity"] == "advisory"
    assert r.returncode == 0  # advisories alone do not fail


def test_b3_threshold_moves_law(tmp_path):
    src = """
        @media (max-width: 600px) { .s { padding: 8px } }
        @media (min-width: 612px) { .s { padding: 24px } }
    """
    wide = audit(tmp_path, src, "--min-gap-px", "24", name="w.css")
    assert [f["law"] for f in findings(wide) if f["law"] in ("B1", "B3")] \
        == ["B3"]        # 12px < 24 -> advisory
    tight = audit(tmp_path, src, "--min-gap-px", "8", name="t.css")
    assert [f["law"] for f in findings(tight) if f["law"] in ("B1", "B3")] \
        == ["B1"]        # 12px >= 8 -> error


def test_b3_message_mentions_fractional_viewport(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 600px) { .s { padding: 8px } }
        @media (min-width: 612px) { .s { padding: 24px } }
    """)
    b3 = [f for f in findings(r) if f["law"] == "B3"][0]
    assert "fractional" in b3["message"] and "12px seam" in b3["message"]


# ---------------------------------------------------------------------------
# B4 — solo off-ladder breakpoint
# ---------------------------------------------------------------------------
def test_b4_solo_endpoint_advisory(tmp_path):
    r = audit(tmp_path, """
        @media (min-width: 817px) { .hero { margin: 0 auto } }
        @media (max-width: 599px) { .other { display: block } }
        @media (min-width: 600px) { .other { display: flex } }
    """)
    b4 = [f for f in findings(r) if f["law"] == "B4"]
    assert len(b4) == 1
    assert b4[0]["px"] == 817.0
    assert b4[0]["severity"] == "advisory"


def test_b4_ladder_shared_endpoint_silent(tmp_path):
    r = audit(tmp_path, """
        @media (min-width: 768px) { .hero { margin: 0 auto } }
        @media (max-width: 767px) { .other { display: block } }
    """)
    assert [f for f in findings(r) if f["law"] == "B4"] == []


def test_b4_two_groups_share_endpoint_silent(tmp_path):
    r = audit(tmp_path, """
        @media (min-width: 817px) { .hero { margin: 0 auto } }
        @media (min-width: 817px) { .side { padding: 1px } }
    """)
    assert [f for f in findings(r) if f["law"] == "B4"] == []


def test_b4_capped_by_max_solo_breakpoints(tmp_path):
    body = "\n".join(
        f"@media (min-width: {900 + 40 * i}px) {{ .c{i} {{ margin: 0 }} }}"
        for i in range(6))
    r = audit(tmp_path, body, "--max-solo-breakpoints", "2")
    b4 = [f for f in findings(r) if f["law"] == "B4"]
    assert len(b4) == 2


# ---------------------------------------------------------------------------
# B5 — opaque scope disclosure + print exclusion
# ---------------------------------------------------------------------------
def test_b5_non_width_axis_disclosed(tmp_path):
    r = audit(tmp_path, """
        @media (hover: hover) { .t { visibility: hidden } }
        @media (pointer: fine) { .u { overflow: auto } }
    """)
    b5 = [f for f in findings(r) if f["law"] == "B5"]
    assert len(b5) == 2  # aggregated per distinct reason
    assert r.returncode == 0


def test_b5_prefers_and_strict_range_disclosed(tmp_path):
    r = audit(tmp_path, """
        @media (prefers-reduced-motion: reduce) { .t { overflow: auto } }
        @media (width > 700px) { .u { display: flex } }
    """)
    reasons = [f["reason"] for f in findings(r) if f["law"] == "B5"]
    assert any("prefers" in x for x in reasons)
    assert "strict range comparison (MQ4)" in reasons


def test_b5_not_and_only_disclosed(tmp_path):
    r = audit(tmp_path, """
        @media not all and (min-width: 600px) { .t { display: flex } }
        @media only screen { .u { display: grid } }
    """)
    reasons = [f["reason"] for f in findings(r) if f["law"] == "B5"]
    assert "negated query (not)" in reasons
    assert "only-qualified query" in reasons


def test_b5_print_is_excluded_silently(tmp_path):
    r = audit(tmp_path, """
        @media print { .s { display: none } }
    """)
    assert findings(r) == []
    assert json.loads(r.stdout)["census"]["non_screen_decls"] == 1


def test_b5_aggregates_repeated_reason(tmp_path):
    body = "\n".join(
        f"@media (hover: hover) {{ .t{i} {{ visibility: hidden }} }}"
        for i in range(4))
    r = audit(tmp_path, body)
    b5 = [f for f in findings(r) if f["law"] == "B5"]
    assert len(b5) == 1 and b5[0]["count"] == 4


def test_container_wrapped_rules_census_not_b5(tmp_path):
    # documented design: @container bodies are never judged and never
    # claimed clean as bands — counted in census, silent in findings.
    r = audit(tmp_path, """
        @container (min-width: 400px) { .c { display: flex } }
    """)
    assert findings(r) == []
    d = json.loads(r.stdout)
    assert d["census"]["container_wrapped_rules"] == 1
    assert d["census"]["layout_decls"] == 0


def test_supports_wrapper_census_not_b5(tmp_path):
    r = audit(tmp_path, """
        @supports (display: grid) { .s { display: grid } }
    """)
    assert findings(r) == []
    assert json.loads(r.stdout)["census"]["opaque_at_wrappers"] == 1


# ---------------------------------------------------------------------------
# @media classification units
# ---------------------------------------------------------------------------
def test_classify_min_max_and_pair():
    assert bscov.classify_media("(min-width: 600px)", 16) == \
        ("band", 600.0, INF, "")
    assert bscov.classify_media("(max-width: 600px)", 16) == \
        ("band", 0.0, 600.0, "")
    assert bscov.classify_media(
        "(min-width: 600px) and (max-width: 900px)", 16) == \
        ("band", 600.0, 900.0, "")


def test_classify_bare_screen_is_all():
    assert bscov.classify_media("screen", 16)[0] == "all"


def test_classify_chained_range_both_orders():
    # MQ4 range syntax, both operand orientations
    # (https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media)
    assert bscov.classify_media("(600px <= width <= 1200px)", 16) == \
        ("band", 600.0, 1200.0, "")
    assert bscov.classify_media("(1200px >= width >= 600px)", 16) == \
        ("band", 600.0, 1200.0, "")


def test_classify_strict_range_opaque():
    kind, _, _, reason = bscov.classify_media("(width < 600px)", 16)
    assert kind == "opaque"
    assert "strict range" in reason


def test_classify_unsatisfiable_band_opaque():
    kind, _, _, reason = bscov.classify_media(
        "(min-width: 900px) and (max-width: 600px)", 16)
    assert kind == "opaque" and "unsatisfiable" in reason


def test_classify_comma_same_band_folds():
    assert bscov.classify_media(
        "(min-width: 600px), (min-width: 600px)", 16) == \
        ("band", 600.0, INF, "")


def test_classify_comma_different_bands_opaque():
    kind, _, _, _ = bscov.classify_media(
        "(min-width: 600px), (max-width: 400px)", 16)
    assert kind == "opaque"


def test_combine_scopes_nested_intersection():
    kind, lo, hi, _ = bscov.combine_scopes(
        ["(min-width: 600px)", "(max-width: 900px)"], 16)
    assert (kind, lo, hi) == ("band", 600.0, 900.0)


def test_combine_scopes_any_opaque_wins():
    kind, _, _, reason = bscov.combine_scopes(
        ["(min-width: 600px)", "(hover: hover)"], 16)
    assert kind == "opaque" and "hover" in reason


def test_length_units():
    # 1in=96px, 1pt=1/72in, 1pc=12pt=16px — W3C css-values anchor
    # (http://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/length)
    assert bscov.length_px("10rem", 16) == 160
    assert bscov.length_px("2em", 16) == 32
    assert bscov.length_px("96pt", 16) == 128
    assert bscov.length_px("10pc", 16) == 160
    assert bscov.length_px("50%", 16) is None
    assert bscov.length_px("10", 16) == 10  # unitless px per legacy


def test_rem_feature_boundary():
    kind, lo, hi, _ = bscov.classify_media("(min-width: 40rem)", 16)
    assert (kind, lo) == ("band", 640.0)


def test_specificity_and_cascade_units():
    assert bscov.specificity("#a") > bscov.specificity(".b")
    assert bscov.specificity(".b") > bscov.specificity("div")
    a = {"selector": "p", "raw": "x", "line": 1, "order": 1,
         "important": False, "spec": bscov.specificity("p")}
    b = dict(a, selector="#i", line=2, order=2,
             spec=bscov.specificity("#i"))
    winner, loser = bscov.cascade_pick([a], [b])
    assert winner is b and loser is a
    c = dict(b, important=True)          # !important outranks id
    assert bscov.cascade_pick([c], [b])[0] is c


def test_final_compound_state_pseudo_collapses():
    assert bscov.final_compound(".card:hover") == bscov.final_compound(".card")
    assert bscov.final_compound("ul > li.x[data-a]") == "li||x"


def test_display_target_readable():
    assert bscov.display_target("||gallery") == ".gallery"
    assert bscov.display_target("div||a,b") == "div.a.b"
    assert bscov.display_target("|hero|") == "#hero"


# ---------------------------------------------------------------------------
# structure: nesting, selector lists, html <style>
# ---------------------------------------------------------------------------
def test_nested_chain_band_label_proves_intersection(tmp_path):
    # (min-width:600){(max-width:900){...}} must act as [600,900];
    # the 1px seam at 900 against [901,inf] names the intersected band.
    r = audit(tmp_path, """
        @media (min-width: 600px) {
            @media (max-width: 900px) { .n { display: flex } }
        }
        @media (min-width: 901px) { .n { display: grid } }
    """)
    seam = [f for f in findings(r) if f["law"] == "B3"]
    assert len(seam) == 1
    assert "[600,900]" in (seam[0]["left_band"], seam[0]["right_band"])
    assert not [f for f in findings(r) if f["law"] == "B1"]


def test_nested_gap_detected_with_intersection(tmp_path):
    r = audit(tmp_path, """
        @media (min-width: 600px) {
            @media (max-width: 700px) { .n { display: flex } }
        }
        @media (min-width: 900px) { .n { display: grid } }
    """)
    b1 = [f for f in findings(r) if f["law"] == "B1"]
    assert len(b1) == 1
    assert b1[0]["gap"] == [700.0, 900.0]


def test_selector_list_expands_per_target(tmp_path):
    r = audit(tmp_path, """
        .a, .b { padding: 1px }
        @media (min-width: 600px) { .a, .b { padding: 2px } }
    """)
    d = json.loads(r.stdout)
    assert d["census"]["selector_lists_expanded"] >= 1
    assert d["census"]["component_groups"] == 2  # ||a, ||b separate


def test_html_style_block_scanned_with_abs_lines(tmp_path):
    p = css(tmp_path, """<!doctype html><html><head><style>
@media (max-width: 599px) { .h { display: block } }
@media (min-width: 900px) { .h { display: flex } }
</style></head><body></body></html>""", name="a.html")
    r = run("--root", p.parent, "--file", "a.html", "--json")
    assert r.returncode == 2
    b1 = [f for f in findings(r) if f["law"] == "B1"]
    assert b1 and b1[0]["line"] == 2
    assert json.loads(r.stdout)["census"]["style_blocks"] == 1


def test_keyframes_and_fontface_never_records(tmp_path):
    r = audit(tmp_path, """
        @keyframes spin { from { display: none } to { display: block } }
        @font-face { font-family: X; src: url(x.woff2) }
        @media (min-width: 600px) { .k { font-size: 20px } }
    """)
    d = json.loads(r.stdout)
    assert d["summary"]["errors"] == 0
    assert d["census"]["layout_decls"] == 1


# ---------------------------------------------------------------------------
# grouping semantics
# ---------------------------------------------------------------------------
def test_pseudo_state_shares_component_target(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 600px) { .btn:hover { overflow: auto } }
        @media (min-width: 900px) { .btn:focus { overflow: visible } }
        @media (min-width: 601px) and (max-width: 899px) {
            .btn { overflow: hidden } }
    """)
    # one component; the middle band fills -> no B1 hole
    assert [f for f in findings(r) if f["law"] == "B1"] == []


def test_descendant_and_direct_child_same_target(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 500px) { .card .img { object-fit: cover } }
        @media (min-width: 501px) { .card > .img { object-fit: contain } }
    """)
    assert [f for f in findings(r) if f["law"] == "B1"] == []
    assert [f for f in findings(r) if f["law"] == "B2"] == []


def test_non_layout_property_ignored(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 599px) { .x { color: red } }
        @media (min-width: 900px) { .x { color: blue } }
    """)
    d = json.loads(r.stdout)
    assert d["summary"]["errors"] == 0
    assert d["census"]["non_layout_decls"] == 2


def test_custom_property_ignored(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 599px) { .x { --gap-px: 4 } }
        @media (min-width: 900px) { .x { --gap-px: 8 } }
    """)
    assert json.loads(r.stdout)["summary"]["errors"] == 0


# ---------------------------------------------------------------------------
# CLI contract
# ---------------------------------------------------------------------------
def test_clean_file_rc0(tmp_path):
    r = audit(tmp_path, """
        .ok { display: block }
        @media (min-width: 600px) { .ok { display: flex } }
    """)
    assert r.returncode == 0
    d = json.loads(r.stdout)
    assert d["summary"]["errors"] == 0
    assert d["schema"] == "l3-portfolio/css-breakpoint-selector-coverage/v1"
    assert d["wave"] == 347


def test_missing_root_rc1():
    r = run("--root", "/nonexistent/w347/dir")
    assert r.returncode == 1
    assert "not a directory" in r.stderr


def test_vacuous_filter_rc2(tmp_path):
    css(tmp_path, ".a { display: block }", name="a.css")
    r = run("--root", tmp_path, "--file", "nomatch", "--json")
    assert r.returncode == 2
    assert "no CSS/HTML files" in r.stderr


def test_strict_advisories_rc2(tmp_path):
    r = audit(tmp_path, """
        @media (hover: hover) { .t { visibility: hidden } }
    """)
    assert r.returncode == 0
    r2 = audit(tmp_path, """
        @media (hover: hover) { .t2 { visibility: hidden } }
    """, "--strict-advisories", name="b.css")
    assert r2.returncode == 2


def test_json_schema_keys(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 599px) { .g { display: block } }
        @media (min-width: 900px) { .g { display: flex } }
    """)
    d = json.loads(r.stdout)
    for k in ("schema", "tool", "wave", "generated_at", "root", "args",
              "laws", "devices", "summary", "census", "findings"):
        assert k in d, k
    assert set(d["laws"]) == {"B1", "B2", "B3", "B4", "B5"}
    assert d["summary"]["exit_code"] == 2
    assert len(d["devices"]) == 11


def test_md_out_and_json_out_files(tmp_path):
    p = css(tmp_path, """
        @media (max-width: 599px) { .g { display: block } }
        @media (min-width: 900px) { .g { display: flex } }
    """)
    jo, mo = tmp_path / "o.json", tmp_path / "o.md"
    r = run("--root", p.parent, "--file", "a.css", "--quiet",
            "--json-out", jo, "--md-out", mo)
    assert r.returncode == 2
    d = json.loads(jo.read_text())
    assert d["findings"][0]["law"] == "B1"
    assert "component_band_gap" in mo.read_text()


def test_version_flag():
    r = run("--version")
    assert r.returncode == 0
    assert "wave=347" in r.stdout


def test_idempotent_double_run(tmp_path):
    src = """
        @media (max-width: 600px) { .n { display: block } }
        @media (min-width: 600px) { .n { display: flex } }
    """
    a = audit(tmp_path, src, name="i.css")
    b = audit(tmp_path, src, name="i.css")
    fa = json.loads(a.stdout)["findings"]
    fb = json.loads(b.stdout)["findings"]
    assert [(f["law"], f.get("line")) for f in fa] == \
           [(f["law"], f.get("line")) for f in fb]


def test_custom_properties_flag_narrows_laws(tmp_path):
    src = """
        @media (max-width: 599px) { .g { grid-template-columns: 1fr } }
        @media (min-width: 900px) { .g { grid-template-columns: 2fr } }
    """
    r = audit(tmp_path, src, "--properties", "display,overflow")
    assert r.returncode == 0  # gap property no longer judged


def test_findings_sorted_by_law(tmp_path):
    r = audit(tmp_path, """
        @media (min-width: 817px) { .hero { margin: 0 auto } }
        @media (max-width: 599px) { .gallery { grid-template-columns: 1fr } }
        @media (min-width: 900px) { .gallery { grid-template-columns: 2fr } }
        @media (hover: hover) { .tile { visibility: hidden } }
    """)
    order = [f["law"] for f in findings(r)]
    assert order == sorted(order, key="B1B2B3B4B5".index)
    assert set(order) == {"B1", "B4", "B5"}


def test_census_math(tmp_path):
    r = audit(tmp_path, """
        @media (max-width: 599px) { .a { display: block } }
        @media (min-width: 900px) { .a { display: flex } }
        @media (max-width: 600px) { .b { display: block } }
        @media (min-width: 600px) { .b { display: flex } }
    """)
    d = json.loads(r.stdout)
    assert d["census"]["layout_decls"] == 4
    assert d["census"]["component_groups"] == 2
    assert d["census"]["media_bands"] == 4
    assert d["census"]["band_pairs_evaluated"] == 2


def test_unreadable_file_counted(tmp_path):
    p = tmp_path / "locked.css"
    p.write_text(".a { display: block }", encoding="utf-8")
    os.chmod(p, 0)
    try:
        r = run("--root", tmp_path, "--json")
        d = json.loads(r.stdout)
        assert d["census"]["unreadable"] == 1
        assert d["census"]["files_scanned"] == 1
    finally:
        os.chmod(p, 0o644)


def test_node_dirs_skipped(tmp_path):
    css(tmp_path, """
        @media (max-width: 599px) { .g { display: block } }
        @media (min-width: 900px) { .g { display: flex } }
    """, name="node_modules/x/bad.css")
    r = run("--root", tmp_path)
    # every candidate skipped -> vacuous scope must NOT read clean
    assert r.returncode == 2
    assert "no CSS/HTML files" in r.stderr


# ---------------------------------------------------------------------------
# shipped fixture
# ---------------------------------------------------------------------------
def test_fixture_law_counts_exact():
    assert FIXTURE.exists()
    r = run("--root", FIXTURE.parent, "--file", FIXTURE.name, "--json")
    assert r.returncode == 2
    d = json.loads(r.stdout)
    assert d["summary"]["law_counts"] == {
        "B1:component_band_gap": 1,
        "B2:component_boundary_collision": 1,
        "B3:sub_threshold_seam": 1,
        "B4:solo_off_ladder_breakpoint": 1,
        "B5:opaque_scope": 2,
    }
    targets = {f.get("target") for f in d["findings"] if f.get("target")}
    assert "||panel-wide" not in targets  # GOOD components silent
    assert "||sidebar" not in targets
    assert "||footer" not in targets
    assert "||chip" not in targets


def test_cli_file_compiles():
    r = subprocess.run([sys.executable, "-m", "py_compile", str(CLI)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
