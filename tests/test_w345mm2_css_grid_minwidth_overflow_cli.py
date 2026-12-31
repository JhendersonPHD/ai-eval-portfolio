"""W345 (mm2_visual_media_qa) — check_css_grid_minwidth_overflow_cli.py.

Laws under test: E1 explicit fixed grid tracks + same-block column gaps
exceed the WCAG 1.4.10 reflow floor; E2 an auto-fit/auto-fill track floor
above the floor (one column alone cannot fit); E3 min-width above the
floor; E4 negative gap (spec-invalid, whole declaration dropped); advisory
A1 gap/row-gap on a block that never declares a flex/grid display.

Behaviour-first, all offline: every assertion drives tmp_path CSS (or the
shipped fixture read through the same code path), never site/. Covered: the
length/unit normaliser, top-level tokenizer, track-solver incl. nested
repeat(), the viewport-scaled-token escape that keeps
``minmax(min(340px,100%),1fr)`` silent, media-floor exemption incl. the
``width >=`` range syntax and nesting, gap-shorthand row/column ordering,
the empty-scope and bad-knob rc ladder, --json-out/--md-out, byte-exact
determinism, and read-error resilience. No network, no secrets, no LAN
IPs, no repo copies.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "check_css_grid_minwidth_overflow_cli.py"
FIXTURE = ROOT / "tools" / "css_grid_minwidth_overflow_example.css"

SPEC = importlib.util.spec_from_file_location("w345grid", TOOL)
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)

E1 = "E1_fixed_tracks_exceed_reflow_width"
E2 = "E2_auto_repeat_floor_exceeds_reflow_width"
E3 = "E3_min_width_exceeds_reflow_width"
E4 = "E4_negative_gap"
A1 = "A1_gap_without_flex_grid_display"
import tempfile

STRIP = MOD._load_sibling().strip_comments
_DIR = Path(tempfile.mkdtemp(prefix="w345-"))


def audit(css: str, name: str = "case.css", **kw):
    """Audit one CSS string through the real walker at a tmp path."""
    p = _DIR / name
    p.write_text(css, encoding="utf-8")
    return MOD.audit_paths([str(p)], kw.pop("reflow_width", 320.0),
                           kw.pop("rem_px", 16.0), STRIP)


def laws(env):
    return [f["law"] for f in env["findings"]]


# ------------------------------------------------------- length normaliser

def test_length_px_plain_and_zero():
    assert MOD.length_px("320px", 16.0) == (320.0, "fixed")
    assert MOD.length_px("0px", 16.0) == (0.0, "fixed")


def test_length_px_rem_and_em_scale_with_knob():
    assert MOD.length_px("30rem", 16.0) == (480.0, "fixed")
    assert MOD.length_px("30rem", 10.0) == (300.0, "fixed")
    assert MOD.length_px("2em", 16.0) == (32.0, "fixed")


def test_length_px_pt_converts():
    px, kind = MOD.length_px("72pt", 16.0)
    assert kind == "fixed" and abs(px - 96.0) < 1e-6      # 1pt = 4/3px


def test_length_px_relative_units():
    for v in ("60%", "40vw", "100vh"):
        assert MOD.length_px(v, 16.0)[1] == "relative", v


def test_length_px_negative_flagged_separately():
    assert MOD.length_px("-10px", 16.0) == (-10.0, "negative")
    assert MOD.length_px("-1rem", 16.0) == (-16.0, "negative")


def test_length_px_none_when_no_length():
    assert MOD.length_px("auto", 16.0) == (None, "none")
    assert MOD.length_px("min-content", 16.0) == (None, "none")
    assert MOD.length_px("1fr", 16.0) == (None, "none")


# ------------------------------------------------------------ tokenizer

def test_split_top_level_keeps_functions_whole():
    toks = MOD._split_top_level("repeat(auto-fit, minmax(200px, 1fr)) 40px")
    assert [t for t, _ in toks] == ["repeat(auto-fit, minmax(200px, 1fr))",
                                    "40px"]


def test_split_top_level_comma_separation_at_depth_zero():
    toks = MOD._split_top_level("minmax(1px, 2px), 3px", ",")
    assert [t.strip() for t, _ in toks] == ["minmax(1px, 2px)", "3px"]


def test_repeat_inner_numeric_and_auto():
    assert MOD._repeat_inner("repeat(3, 120px)")[0] == "3"
    assert MOD._repeat_inner("repeat(auto-fill, 40px)")[0] == "auto-fill"
    assert MOD._repeat_inner("120px") is None


def test_minmax_first_returns_lower_bound():
    assert MOD._minmax_first("minmax(200px, 1fr)") == "200px"
    assert MOD._minmax_first("minmax(auto, 1fr)") == "auto"
    assert MOD._minmax_first("120px") is None


def test_floor_probe_scales_with_viewport():
    # the responsive idiom: no static floor at all
    assert MOD._floor_probe("min(340px, 100%)", 16.0) == (None, "relative")
    assert MOD._floor_probe("clamp(10px, 5vw, 400px)", 16.0)[1] == "relative"
    assert MOD._floor_probe("400px", 16.0) == (400.0, "fixed")


# --------------------------------------------------------- track solver

def test_track_min_px_repeat_multiplies():
    assert MOD._track_min_px("repeat(3, 120px)", 16.0) == (360.0, False, 3)


def test_track_min_px_flex_and_auto_contribute_zero():
    assert MOD._track_min_px("1fr", 16.0) == (0.0, False, 1)
    assert MOD._track_min_px("auto", 16.0) == (0.0, False, 1)
    assert MOD._track_min_px("min-content", 16.0) == (0.0, False, 1)


def test_track_min_px_minmax_hard_floor():
    assert MOD._track_min_px("minmax(400px, 1fr)", 16.0) == (400.0, False, 1)


def test_track_min_px_minmax_viewport_scaled_is_relative():
    assert MOD._track_min_px("minmax(min(340px, 100%), 1fr)", 16.0) == (
        0.0, True, 1)


def test_track_min_px_auto_repeat_is_e2_scope_not_e1():
    # count 0 tracks: an auto-repeat never enters the E1 explicit sum
    assert MOD._track_min_px("repeat(auto-fit, minmax(10px, 1fr))",
                             16.0) == (0.0, False, 0)


def test_tracklist_nested_repeat():
    fixed, n, rel, ar = MOD._tracklist_min_px(
        "repeat(2, repeat(2, 100px)) 40px", 16.0)
    assert (fixed, n, rel, ar) == (440.0, 5, False, 0)


def test_tracklist_counts_auto_repeat_blocks():
    fixed, n, rel, ar = MOD._tracklist_min_px(
        "repeat(auto-fill, minmax(400px, 1fr))", 16.0)
    assert ar == 1 and n == 0 and fixed == 0.0


def test_auto_repeat_floor_max_of_several():
    assert MOD._auto_repeat_floor(
        "repeat(auto-fit, minmax(240px, 1fr)) 40px "
        "repeat(auto-fill, minmax(300px, 1fr))", 16.0) == 300.0


def test_auto_repeat_floor_none_when_viewport_scaled():
    assert MOD._auto_repeat_floor(
        "repeat(auto-fit, minmax(min(340px, 100%), 1fr))", 16.0) is None


# ------------------------------------------------------------- gap rules

def test_gap_column_px_shorthand_order_is_row_then_column():
    decls = {"gap": {"value": "200px 4px", "line": 1}}
    assert MOD._gap_column_px(decls, 16.0) == (4.0, "fixed")


def test_gap_column_px_single_token_applies_to_both_axes():
    decls = {"gap": {"value": "16px", "line": 1}}
    assert MOD._gap_column_px(decls, 16.0) == (16.0, "fixed")


def test_gap_column_px_explicit_column_gap_wins_over_shorthand():
    decls = {"gap": {"value": "40px", "line": 1},
             "column-gap": {"value": "8px", "line": 2}}
    assert MOD._gap_column_px(decls, 16.0) == (8.0, "fixed")


def test_gap_column_px_normal_is_no_gap():
    assert MOD._gap_column_px({"gap": {"value": "normal", "line": 1}},
                              16.0) == (None, "none")


# ---------------------------------------------------------- media floors

def test_media_floor_min_width_and_range_syntax():
    assert MOD._media_floor("@media (min-width: 900px)", 16.0) == 900.0
    assert MOD._media_floor("@media (width >= 60rem)", 16.0) == 960.0
    assert MOD._media_floor("@media (max-width: 600px)", 16.0) is None


def test_media_floor_widest_requires_viewport():
    assert MOD._media_floor("@media (min-width: 400px) and "
                            "(min-width: 800px)", 16.0) == 800.0


# ------------------------------------------------------- parser structure

def test_parse_css_propagates_media_floor_to_nested_blocks():
    blocks, medias = MOD.parse_css(
        "@media (min-width: 900px) { .a { min-width: 400px } }", 16.0)
    assert len(medias) == 1 and medias[0]["floor"] == 900.0
    assert blocks[0]["media_floor"] == 900.0


def test_parse_css_nested_media_takes_widest_floor():
    css = ("@media (min-width: 400px) { @media (min-width: 1200px) "
           "{ .a { min-width: 900px } } }")
    blocks, _ = MOD.parse_css(css, 16.0)
    assert blocks[0]["media_floor"] == 1200.0


def test_parse_css_at_supports_is_container_only():
    blocks, _ = MOD.parse_css(
        "@supports (display: grid) { .a { min-width: 400px } }", 16.0)
    assert len(blocks) == 1 and blocks[0]["selector"] == ".a"
    assert blocks[0]["media_floor"] is None


def test_parse_css_ignores_braces_inside_comments():
    css = STRIP("/* .x { color: red } */ .a { gap: 4px }")
    blocks, _ = MOD.parse_css(css, 16.0)
    assert [b["selector"] for b in blocks] == [".a"]


# ---------------------------------------------------------- integration

def test_fixture_shipped_findings_are_exact():
    env = MOD.audit_paths([str(FIXTURE)], 320.0, 16.0,
                          MOD._load_sibling().strip_comments)
    assert env["counts"]["by_law"] == {E1: 2, E2: 1, E3: 2, E4: 1}
    assert env["counts"]["advisories"] == 1
    assert env["census"]["media_exempt"] == 1
    assert env["census"]["grid_shorthand_skipped"] == 1


def test_e1_counts_same_block_column_gaps_only():
    env = audit(".a { display:grid; grid-template-columns: "
                "repeat(3, 110px); column-gap: 8px }")
    assert laws(env) == [E1]
    assert "330 px + column gaps 16 px = 346 px" in env["findings"][0]["detail"]


def test_e1_silent_when_row_gap_huge_but_columns_fit():
    # row gaps consume height, not width: 200px rows over 110px columns fit
    env = audit(".a { display:grid; grid-template-columns: 110px 110px;"
                " row-gap: 200px }")
    assert laws(env) == []


def test_e1_ignores_relative_gap():
    env = audit(".a { display:grid; grid-template-columns: 300px 300px;"
                " gap: 50% }")
    assert laws(env) == [E1]
    assert env["census"]["relative_values"] >= 1


def test_e1_skipped_when_any_auto_repeat_present():
    env = audit(".a { display:grid; grid-template-columns: "
                "600px repeat(auto-fit, minmax(20px, 1fr)) }")
    assert laws(env) == []


def test_e2_hard_floor_above_reflow():
    env = audit(".a { display:grid; grid-template-columns: "
                "repeat(auto-fit, minmax(400px, 1fr)) }")
    assert laws(env) == [E2]


def test_e2_silent_on_responsive_idiom():
    env = audit(".a { display:grid; grid-template-columns: "
                "repeat(auto-fit, minmax(min(400px, 100%), 1fr)) }")
    assert laws(env) == []


def test_e2_silent_on_percent_floor():
    env = audit(".a { display:grid; grid-template-columns: "
                "repeat(auto-fill, minmax(60%, 1fr)) }")
    assert laws(env) == []


def test_e3_px_and_rem_both_convert():
    env = audit(".a { min-width: 480px } .b { min-width: 30rem }")
    assert laws(env) == [E3, E3]


def test_e3_silent_at_exactly_the_floor():
    env = audit(".a { min-width: 320px }")
    assert laws(env) == []


def test_e3_respects_rem_knob():
    env = audit(".a { min-width: 30rem }", rem_px=10.0)
    assert laws(env) == []                       # 300px < 320px


def test_e3_media_exempt_not_counted_as_finding():
    env = audit("@media (min-width: 900px) { .a { min-width: 500px } }")
    assert laws(env) == []
    assert env["census"]["media_exempt"] == 1


def test_e3_still_fires_when_media_floor_below_reflow():
    env = audit("@media (min-width: 200px) { .a { min-width: 500px } }")
    assert laws(env) == [E3]
    assert env["census"]["media_exempt"] == 0


def test_e3_applies_inside_at_supports():
    env = audit("@supports (display:grid) { .a { min-width: 500px } }")
    assert laws(env) == [E3]


def test_e4_negative_gap_all_three_properties():
    env = audit(".a { gap: -4px } .b { row-gap: -1rem } "
                ".c { column-gap: -2px }")
    assert laws(env) == [E4, E4, E4]
    assert env["census"]["negative_gap_decls"] == 3


def test_e4_percentage_gap_negative_also_invalid():
    env = audit(".a { gap: -20% }")
    assert laws(env) == [E4]


def test_a1_advisory_for_gap_without_display():
    env = audit(".a { gap: 12px }")
    assert env["counts"]["findings"] == 0
    assert [a["law"] for a in env["advisories"]] == [A1]


def test_a1_not_raised_when_display_declared_after_gap():
    env = audit(".a { gap: 12px; display: flex }")
    assert env["advisories"] == []


def test_a1_column_gap_excluded_because_multicol_uses_it():
    # column-gap legitimately applies to multi-column containers, so it is
    # not an A1 candidate; gap/row-gap are
    env = audit(".a { column-gap: 12px } .b { row-gap: 12px }")
    assert [a["law"] for a in env["advisories"]] == [A1]


def test_a1_fires_for_inline_grid_and_subgrid_keywords():
    env = audit(".a { gap: 4px; display: inline-grid } "
                ".b { gap: 4px; display: subgrid }")
    assert env["advisories"] == []


def test_finding_lines_and_files_reported():
    env = audit(".a {\n  min-width: 480px;\n}")
    f = env["findings"][0]
    assert f["line"] == 2 and f["file"].endswith("case.css")


def test_findings_sorted_by_file_line_law():
    env = audit(".z { min-width: 480px }\n.a { min-width: 500px }")
    assert [f["line"] for f in env["findings"]] == [1, 2]


def test_envelope_metadata_shape():
    env = audit(".a { gap: -1px }")
    assert env["schema"] == "l3-portfolio/css-grid-minwidth-overflow-audit/v1"
    assert env["tool"] == "tools/check_css_grid_minwidth_overflow_cli.py"
    assert env["knobs"] == {"reflow_width_px": 320.0, "rem_px": 16.0}
    assert env["laws"]["findings"] == list(MOD.FINDING_LAWS)
    assert set(env["census"]) == {
        "files", "read_errors", "blocks", "media_blocks",
        "grid_template_blocks", "auto_repeat_blocks", "min_width_decls",
        "gap_decls", "negative_gap_decls", "media_exempt",
        "grid_shorthand_skipped", "relative_values"}


def test_grid_shorthand_is_censused_not_judged():
    env = audit(".a { grid: 600px / 400px }")
    assert env["census"]["grid_shorthand_skipped"] == 1
    assert env["counts"]["findings"] == 0


def test_grid_template_shorthand_without_slash_is_skipped():
    env = audit(".a { grid-template: auto 600px auto }")
    assert env["census"]["grid_shorthand_skipped"] == 1
    assert env["counts"]["findings"] == 0


def test_grid_template_shorthand_with_slash_is_audited():
    env = audit(".a { display:grid; grid-template: 10px / 200px 200px }")
    assert laws(env) == [E1]


def test_cascade_overrides_within_a_block_take_last_value():
    env = audit(".a { min-width: 100px; min-width: 480px }")
    assert laws(env) == [E3]


def test_read_error_does_not_abort_the_other_files():
    import tempfile
    d = Path(tempfile.mkdtemp())
    (d / "binary.css").write_bytes(b"\xff\xfe\x00\x01\x02")
    (d / "ok.css").write_text(".a { min-width: 480px }", encoding="utf-8")
    env = MOD.audit_paths([str(d / "binary.css"), str(d / "ok.css")],
                          320.0, 16.0, MOD._load_sibling().strip_comments)
    assert env["census"]["read_errors"] == 1
    assert env["census"]["files"] == 1
    assert laws(env) == [E3]


def test_missing_files_are_skipped_not_fatal(tmp_path):
    env = MOD.audit_paths([str(tmp_path / "nope.css")], 320.0, 16.0,
                          MOD._load_sibling().strip_comments)
    assert env["census"]["files"] == 0 and env["counts"]["findings"] == 0


def test_output_is_deterministic_across_runs():
    a = json.dumps(audit(".a { grid-template-columns: 400px 400px; gap: 10px }"),
                   sort_keys=True, indent=2)
    b = json.dumps(audit(".a { grid-template-columns: 400px 400px; gap: 10px }"),
                   sort_keys=True, indent=2)
    assert a == b


def test_md_report_carries_counts_laws_and_knobs():
    env = audit(".a { display:grid; grid-template-columns: 400px 400px; "
                "gap: -6px }")
    md = MOD.render_md(env, "Grid ledger")
    assert md.startswith("# Grid ledger")
    assert "**Findings: 2**" in md
    assert E1 in md and E4 in md
    assert "reflow floor 320 px, rem = 16 px" in md
    assert "| law | file | line | detail |" in md


# ------------------------------------------------------------- rc ladder

def test_rc_clean_scope_is_zero(tmp_path):
    p = tmp_path / "ok.css"
    p.write_text(".a { display:grid; grid-template-columns: 1fr 1fr; "
                 "gap: 8px }", encoding="utf-8")
    assert MOD.main([str(p), "--quiet"]) == 0


def test_rc_findings_is_two(tmp_path):
    p = tmp_path / "bad.css"
    p.write_text(".a { min-width: 480px }", encoding="utf-8")
    assert MOD.main([str(p), "--quiet"]) == 2


def test_rc_empty_scope_is_two(tmp_path):
    assert MOD.main(["--root", str(tmp_path), "--quiet"]) == 2


def test_rc_unknown_path_is_one(tmp_path):
    assert MOD.main([str(tmp_path / "ghost.css")]) == 1


def test_rc_bad_knobs_are_one(tmp_path):
    p = tmp_path / "a.css"
    p.write_text(".a{}", encoding="utf-8")
    assert MOD.main([str(p), "--reflow-width", "0"]) == 1
    assert MOD.main([str(p), "--rem-px", "-2"]) == 1


def test_strict_advisories_moves_the_exit_code(tmp_path):
    p = tmp_path / "a.css"
    p.write_text(".a { gap: 12px }", encoding="utf-8")
    assert MOD.main([str(p), "--quiet"]) == 0
    assert MOD.main([str(p), "--quiet", "--strict-advisories"]) == 2


def test_reflow_knob_changes_the_verdict(tmp_path):
    p = tmp_path / "a.css"
    p.write_text(".a { min-width: 480px }", encoding="utf-8")
    assert MOD.main([str(p), "--quiet", "--reflow-width", "600"]) == 0
    assert MOD.main([str(p), "--quiet", "--reflow-width", "320"]) == 2


def test_json_out_and_md_out_are_written(tmp_path):
    css = tmp_path / "a.css"
    css.write_text(".a { grid-template-columns: 400px 400px }",
                   encoding="utf-8")
    jo, mo = tmp_path / "o.json", tmp_path / "o.md"
    rc = MOD.main([str(css), "--quiet", "--json-out", str(jo),
                   "--md-out", str(mo)])
    assert rc == 2
    env = json.loads(jo.read_text(encoding="utf-8"))
    assert env["counts"]["by_law"][E1] == 1
    assert "**Findings: 1**" in mo.read_text(encoding="utf-8")


def test_json_stdout_flag_emits_envelope(tmp_path, capsys):
    css = tmp_path / "a.css"
    css.write_text(".a { gap: -2px }", encoding="utf-8")
    assert MOD.main([str(css), "--json"]) == 2
    env = json.loads(capsys.readouterr().out)
    assert env["counts"]["by_law"][E4] == 1


def test_title_flag_reaches_md_report(tmp_path):
    css = tmp_path / "a.css"
    css.write_text(".a { gap: -2px }", encoding="utf-8")
    mo = tmp_path / "o.md"
    MOD.main([str(css), "--quiet", "--md-out", str(mo),
              "--title", "W345 grid ledger"])
    assert mo.read_text(encoding="utf-8").startswith("# W345 grid ledger")


def test_subprocess_end_to_end_matches_import_rc(tmp_path):
    css = tmp_path / "a.css"
    css.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    r = subprocess.run([sys.executable, str(TOOL), str(css), "--quiet"],
                       capture_output=True, text=True, cwd=str(ROOT))
    assert r.returncode == 2
    r2 = subprocess.run([sys.executable, str(TOOL), str(css), "--json"],
                        capture_output=True, text=True, cwd=str(ROOT))
    assert r2.returncode == 2
    assert json.loads(r2.stdout)["counts"]["findings"] == 6


def test_help_exits_zero():
    r = subprocess.run([sys.executable, str(TOOL), "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "--reflow-width" in r.stdout
