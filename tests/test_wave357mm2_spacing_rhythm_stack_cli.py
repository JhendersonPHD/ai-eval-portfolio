#!/usr/bin/env python3
"""Offline tests for spacing_rhythm_stack_cli (W357).

Every fixture is a tmp_path stylesheet. No repo tree, no network, no clock.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "spacing_rhythm_stack_cli.py"
spec = importlib.util.spec_from_file_location("rhythm", SCRIPT)
rhythm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rhythm)


# ---------------------------------------------------------------- fixtures

def write(tmp_path: Path, name: str, body: str) -> str:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return str(p)


def run(tmp_path: Path, body: str, *argv: str, name: str = "a.css"):
    path = write(tmp_path, name, body)
    return rhythm.audit({path: body}, {"unit": 8.0, "root_px": 16.0,
                                       "base_font_px": 16.0, "tol_px": 1.0})


def laws(findings):
    return sorted({f["law"] for f in findings})


def of(findings, law):
    return [f for f in findings if f["law"] == law]


# ---------------------------------------------------------------- measuring

def test_unitless_leading_is_a_ratio_of_own_font_size():
    assert rhythm.resolve_leading("1.5", 16.0, 20.0, {}) == (30.0, "ok")


def test_unitless_leading_uses_inherited_size_when_rule_has_none():
    assert rhythm.resolve_leading("2", 16.0, 16.0, {}) == (32.0, "ok")


def test_px_leading_is_absolute_regardless_of_font_size():
    assert rhythm.resolve_leading("24px", 16.0, 40.0, {}) == (24.0, "ok")


def test_rem_leading_scales_with_root_not_own_size():
    assert rhythm.resolve_leading("1.5rem", 16.0, 40.0, {}) == (24.0, "ok")


def test_em_leading_scales_with_own_size():
    assert rhythm.resolve_leading("1.5em", 16.0, 20.0, {}) == (30.0, "ok")


def test_leading_from_token():
    assert rhythm.resolve_leading("var(--lh)", 16.0, 16.0,
                                  {"--lh": "1.5"}) == (24.0, "ok")


def test_leading_token_unresolvable_is_unresolved():
    assert rhythm.resolve_leading("var(--nope)", 16.0, 16.0, {})[1] == "unresolved"


def test_leading_normal_keyword_is_skip_not_measured():
    assert rhythm.resolve_leading("normal", 16.0, 16.0, {})[1] == "skip"


def test_measure_zero_is_ok_not_unresolved():
    assert rhythm.measure("0", 16.0, 16.0, {}) == (0.0, "ok")


def test_measure_percentage_claims_nothing():
    assert rhythm.measure("50%", 16.0, 16.0, {})[1] == "unresolved"


def test_measure_viewport_unit_claims_nothing():
    assert rhythm.measure("4vw", 16.0, 16.0, {})[1] == "unresolved"


def test_measure_pt_converts_at_four_thirds():
    assert rhythm.measure("12pt", 16.0, 16.0, {})[0] == pytest.approx(16.0)


def test_measure_calc_additive():
    assert rhythm.measure("calc(1rem + 4px)", 16.0, 16.0, {}) == (20.0, "ok")


def test_measure_calc_subtractive():
    assert rhythm.measure("calc(2rem - 8px)", 16.0, 16.0, {}) == (24.0, "ok")


def test_measure_calc_over_percentage_is_unresolved():
    assert rhythm.measure("calc(100% - 8px)", 16.0, 16.0, {})[1] == "unresolved"


def test_measure_var_cycle_terminates_unresolved():
    toks = {"--a": "var(--b)", "--b": "var(--a)"}
    assert rhythm.measure("var(--a)", 16.0, 16.0, toks)[1] == "unresolved"


def test_measure_var_fallback_used_when_token_absent():
    assert rhythm.measure("var(--absent, 8px)", 16.0, 16.0, {}) == (8.0, "ok")


def test_measure_auto_is_skip():
    assert rhythm.measure("auto", 16.0, 16.0, {})[1] == "skip"


# ---------------------------------------------------------------- residual

@pytest.mark.parametrize("value,unit,expect", [
    (24.0, 8.0, 0.0),
    (26.0, 8.0, 2.0),
    (20.0, 8.0, -4.0),
    (22.0, 8.0, -2.0),
    (16.0, 4.0, 0.0),
    (0.0, 8.0, 0.0),
])
def test_residual_signs(value, unit, expect):
    assert rhythm.residual(value, unit) == pytest.approx(expect)


def test_residual_picks_nearest_not_floor():
    assert rhythm.residual(30.0, 8.0) == pytest.approx(-2.0)


def test_residual_is_bounded_by_half_unit():
    for v in range(0, 200):
        assert abs(rhythm.residual(float(v), 8.0)) <= 4.0 + 1e-9


# ---------------------------------------------------------------- walker

def test_walker_reports_rule_selector():
    text = ".a{line-height:24px}"
    out = list(rhythm.walk_rules(text))
    assert out[0][0] == ".a"


def test_walker_keeps_declaration_line_numbers():
    text = "\n\n\n.a{\n  line-height:24px;\n}"
    (_sel, _scope, decls, _line) = list(rhythm.walk_rules(text))[0]
    assert decls[0][2] == 5


def test_walker_reports_selector_line_not_declaration_line():
    text = "\n\n.a{\n  line-height:24px;\n}"
    assert list(rhythm.walk_rules(text))[0][3] == 3


def test_walker_records_at_rule_scope():
    text = "@media (min-width:40em){.a{line-height:24px}}"
    (_sel, scope, _d, _l) = list(rhythm.walk_rules(text))[0]
    assert scope == ("@media (min-width:40em)",)


def test_walker_skips_keyframes_bodies():
    text = "@keyframes k{from{line-height:24px}to{line-height:32px}}"
    assert list(rhythm.walk_rules(text)) == []


def test_walker_still_sees_rules_after_keyframes():
    text = "@keyframes k{from{opacity:0}}.b{line-height:24px}"
    assert [r[0] for r in rhythm.walk_rules(text)] == [".b"]


def test_walker_folds_nested_rule_selector():
    text = ".a{.b{line-height:24px}}"
    assert list(rhythm.walk_rules(text))[0][0] == ".a .b"


def test_walker_ignores_semicolonless_trailing_declaration_gap():
    text = ".a{line-height:24px;color:red}"
    (_s, _sc, decls, _l) = list(rhythm.walk_rules(text))[0]
    assert [d[0] for d in decls] == ["line-height", "color"]


def test_walker_survives_brace_inside_string():
    text = '.a{content:"}";line-height:24px}'
    (_s, _sc, decls, _l) = list(rhythm.walk_rules(text))[0]
    assert "line-height" in [d[0] for d in decls]


def test_strip_comments_preserves_line_count():
    text = "a{}\n/* two\nlines */\nb{}"
    assert rhythm.strip_comments(text).count("\n") == text.count("\n")


def test_comment_content_never_parsed_as_declaration():
    text = "/* line-height:99px */\n.a{color:red}"
    (_s, _sc, decls, _l) = list(rhythm.walk_rules(rhythm.strip_comments(text)))[0]
    assert [d[0] for d in decls] == ["color"]


def test_html_input_contributes_only_style_blocks(tmp_path):
    p = tmp_path / "x.html"
    p.write_text("<p style='x'></p><style>.a{line-height:24px}</style>",
                 encoding="utf-8")
    src = rhythm.css_sources([str(p)])
    assert "line-height" in src[str(p)] and "<p" not in src[str(p)]


# ---------------------------------------------------------------- expansion

def test_padding_shorthand_one_slot_fills_both_block_sides():
    got = rhythm.expand_block({"padding": ("8px", 1)})
    assert got["padding-top"][0] == "8px" and got["padding-bottom"][0] == "8px"


def test_padding_shorthand_two_slot_uses_vertical_slot():
    got = rhythm.expand_block({"padding": ("8px 16px", 1)})
    assert got["padding-top"][0] == "8px" and got["padding-bottom"][0] == "8px"


def test_padding_shorthand_three_slot_uses_first_and_last():
    got = rhythm.expand_block({"padding": ("4px 8px 12px", 1)})
    assert got["padding-top"][0] == "4px" and got["padding-bottom"][0] == "12px"


def test_padding_shorthand_four_slot_uses_top_and_bottom():
    got = rhythm.expand_block({"padding": ("4px 8px 12px 16px", 1)})
    assert got["padding-top"][0] == "4px" and got["padding-bottom"][0] == "12px"


def test_padding_block_two_slot_splits_start_end():
    got = rhythm.expand_block({"padding-block": ("4px 12px", 1)})
    assert got["padding-top"][0] == "4px" and got["padding-bottom"][0] == "12px"


def test_border_width_shorthand_expands_to_block_sides():
    got = rhythm.expand_block({"border-width": ("2px", 1)})
    assert set(got) == {"border-top-width", "border-bottom-width"}


def test_explicit_longhand_beats_earlier_shorthand():
    got = rhythm.expand_block({"padding": ("8px", 1), "padding-top": ("16px", 2)})
    assert got["padding-top"][0] == "16px"


def test_non_block_padding_side_is_ignored():
    assert rhythm.expand_block({"padding-left": ("8px", 1)}) == {}


def test_five_slot_padding_is_not_expanded():
    assert rhythm.expand_block({"padding": ("1px 2px 3px 4px 5px", 1)}) == {}


# ---------------------------------------------------------------- laws

def test_on_unit_stack_is_clean(tmp_path):
    f, c = run(tmp_path, ".a{line-height:24px;padding:8px}")
    assert f == []
    assert c["on_unit_stacks"] == 1


def test_whole_unit_leading_with_zero_padding_is_clean(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:32px}")
    assert f == []


def test_off_unit_leading_raises_R1(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:27px}")
    assert "R1" in laws(f)


def test_leading_exactly_at_tolerance_is_R4_not_R1(tmp_path):
    # 25px is exactly --tol-px (1.0) off an 8px unit: the tolerance band
    # calls that a near miss, not an error.
    f, _ = run(tmp_path, ".a{line-height:25px}")
    assert laws(f) == ["R4"]


def test_half_unit_leading_raises_R2_not_R1(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:28px}")
    assert laws(f) == ["R2"]


def test_half_unit_leading_at_4px_unit_is_on_unit(tmp_path):
    path = write(tmp_path, "a.css", ".a{line-height:28px}")
    f, _ = rhythm.audit({path: ".a{line-height:28px}"},
                        {"unit": 4.0, "root_px": 16.0, "base_font_px": 16.0,
                         "tol_px": 1.0})
    assert f == []


def test_R1_reports_signed_residual(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:26px}")
    assert of(f, "R1")[0]["detail"]["residual_px"] == pytest.approx(2.0)


def test_R1_reports_drift_per_ten_instances(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:26px}")
    assert of(f, "R1")[0]["detail"]["drift_per_10_instances_px"] == pytest.approx(20.0)


def test_stack_off_unit_raises_R3(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:24px;padding:6px}")
    assert "R3" in laws(f)


def test_stack_composition_sums_leading_and_both_block_sides(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:24px;padding-top:2px;padding-bottom:4px}")
    d = of(f, "R3")[0]["detail"]
    assert d["stack_px"] == pytest.approx(30.0)
    assert d["residual_px"] == pytest.approx(-2.0)


def test_border_width_contributes_to_stack(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:24px;border-width:2px}")
    assert of(f, "R3")[0]["detail"]["stack_px"] == pytest.approx(28.0)


def test_individually_on_grid_contributors_can_compose_off_grid(tmp_path):
    # 24 + 4 + 4 = 32 is on 8; 20 + 4 + 4 = 28 is not. Both parts are legal
    # under W354's per-value 4px grid and W343's leading ratio.
    f, _ = run(tmp_path, ".a{line-height:20px;padding:4px}")
    assert "R3" in laws(f)


def test_legal_ratio_leading_can_still_break_the_grid(tmp_path):
    # 1.5 x 15px = 22.5px: SC 1.4.12-clean, off the 8px unit.
    f, _ = run(tmp_path, ".a{font-size:15px;line-height:1.5}")
    assert "R1" in laws(f)


def test_near_miss_stack_raises_R4_not_R3(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:24px;padding:8.5px}")
    assert "R4" in laws(f)
    assert "R3" not in laws(f)


def test_near_miss_leading_raises_R4(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:24.5px}")
    assert "R4" in laws(f)
    assert "R1" not in laws(f)


def test_tolerance_zero_convicts_sub_pixel_miss(tmp_path):
    path = write(tmp_path, "a.css", ".a{line-height:24px;padding:8.5px}")
    f, _ = rhythm.audit({path: ".a{line-height:24px;padding:8.5px}"},
                        {"unit": 8.0, "root_px": 16.0, "base_font_px": 16.0,
                         "tol_px": 0.0})
    assert "R3" in laws(f)


def test_unmeasurable_leading_raises_A1_and_claims_no_stack(tmp_path):
    f, c = run(tmp_path, ".a{line-height:var(--nope)}")
    assert laws(f) == ["A1"]
    assert c["unresolved_rules"] == 1


def test_unmeasurable_contributor_suppresses_stack_verdict(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:24px;padding:calc(100% - 8px)}")
    assert "A1" in laws(f)
    assert "R3" not in laws(f)


def test_auto_padding_does_not_block_the_stack(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:24px;padding-top:auto}")
    assert "A1" not in laws(f)


def test_fractional_contributor_raises_A3(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:24px;padding:8.5px}")
    assert "A3" in laws(f)


def test_inherited_font_size_raises_A2_for_unitless_leading(tmp_path):
    f, c = run(tmp_path, ".a{line-height:1.5}")
    assert "A2" in laws(f)
    assert c["inherited_font_size_rules"] == 1


def test_own_font_size_suppresses_A2(tmp_path):
    f, _ = run(tmp_path, ".a{font-size:16px;line-height:1.5}")
    assert "A2" not in laws(f)


def test_px_leading_never_raises_A2(tmp_path):
    f, _ = run(tmp_path, ".a{line-height:24px}")
    assert "A2" not in laws(f)


def test_rule_without_line_height_is_not_a_text_rule(tmp_path):
    f, c = run(tmp_path, ".a{padding:8px}")
    assert f == []
    assert c["text_rules"] == 0


def test_severity_split_matches_law_sets():
    assert rhythm.ERROR_LAWS == {"R1", "R3"}
    assert rhythm.ADVISORY_LAWS == {"R2", "R4", "A1", "A2", "A3"}


def test_every_law_has_text():
    assert set(rhythm.LAW_TEXT) == rhythm.ERROR_LAWS | rhythm.ADVISORY_LAWS


def test_findings_carry_selector_and_scope(tmp_path):
    f, _ = run(tmp_path, "@media print{.a{line-height:26px}}")
    d = f[0]["detail"]
    assert d["selector"] == ".a" and d["scope"] == ["@media print"]


def test_census_histogram_totals_match_stack_count(tmp_path):
    _f, c = run(tmp_path, ".a{line-height:24px}.b{line-height:26px}"
                         ".c{line-height:24px;padding:6px}")
    assert sum(c["residual_histogram"].values()) == 3


def test_census_max_drift_points_at_worst_rule(tmp_path):
    _f, c = run(tmp_path, ".a{line-height:24px}.b{line-height:26px}")
    assert "b" in c["max_drift_where"]


def test_census_counts_keyframes_blocks(tmp_path):
    _f, c = run(tmp_path, "@keyframes k{from{opacity:0}}.a{line-height:24px}")
    assert c["keyframes_skipped"] == 1


def test_findings_are_sorted_deterministically(tmp_path):
    f, _ = run(tmp_path, ".z{line-height:26px}.a{line-height:26px}")
    assert [x["detail"]["selector"] for x in f] == [".a", ".z"]


# ---------------------------------------------------------------- CLI

def run_cli(paths, *argv):
    return subprocess.run([sys.executable, str(SCRIPT), *paths, *argv],
                          capture_output=True, text=True)


def test_cli_clean_exits_zero(tmp_path):
    p = write(tmp_path, "a.css", ".a{line-height:24px}")
    assert run_cli([p]).returncode == 0


def test_cli_error_exits_one(tmp_path):
    p = write(tmp_path, "a.css", ".a{line-height:26px}")
    assert run_cli([p]).returncode == 1


def test_cli_advisory_only_exits_zero(tmp_path):
    p = write(tmp_path, "a.css", ".a{line-height:28px}")
    assert run_cli([p]).returncode == 0


def test_cli_strict_promotes_advisory(tmp_path):
    p = write(tmp_path, "a.css", ".a{line-height:28px}")
    assert run_cli([p], "--strict").returncode == 1


def test_cli_no_args_is_input_law():
    assert rhythm.main([]) == 2


def test_cli_bad_extension_is_input_law(tmp_path):
    p = write(tmp_path, "a.txt", ".a{line-height:24px}")
    assert run_cli([p]).returncode == 2


def test_cli_missing_file_is_input_law(tmp_path):
    assert run_cli([str(tmp_path / "gone.css")]).returncode == 2


def test_cli_vacuous_run_is_input_law(tmp_path):
    p = write(tmp_path, "a.css", ".a{color:red}")
    assert run_cli([p]).returncode == 2


def test_cli_zero_unit_is_input_law(tmp_path):
    p = write(tmp_path, "a.css", ".a{line-height:24px}")
    assert run_cli([p], "--unit", "0").returncode == 2


def test_cli_negative_tolerance_is_input_law(tmp_path):
    p = write(tmp_path, "a.css", ".a{line-height:24px}")
    assert run_cli([p], "--tol-px", "-1").returncode == 2


def test_cli_protected_path_is_boundary_law():
    assert rhythm.main(["/home/jonathon/ZWork/x.css"]) == 3


def test_cli_lan_literal_is_boundary_law():
    assert rhythm.main(["192.168.1.9/x.css"]) == 3


def test_boundary_law_never_echoes_the_path(capsys):
    rhythm.main(["/home/jonathon/Probate/x.css"])
    err = capsys.readouterr().err
    assert "Probate" not in err


def test_cli_json_payload_schema(tmp_path):
    p = write(tmp_path, "a.css", ".a{line-height:26px}")
    doc = json.loads(run_cli([p], "--json").stdout)
    assert doc["schema"] == "l3-portfolio/spacing-rhythm-stack/v1"


def test_cli_json_out_and_md_out_are_written(tmp_path):
    p = write(tmp_path, "a.css", ".a{line-height:26px}")
    j, m = tmp_path / "o.json", tmp_path / "o.md"
    run_cli([p], "--json-out", str(j), "--md-out", str(m))
    assert json.loads(j.read_text())["totals"]["errors"] == 1
    assert "spacing rhythm stack audit" in m.read_text()


def test_cli_output_is_byte_deterministic(tmp_path):
    p = write(tmp_path, "a.css", ".a{line-height:26px}.b{line-height:24px}")
    first = run_cli([p], "--json").stdout
    assert first == run_cli([p], "--json").stdout


def test_cli_max_findings_caps_payload(tmp_path):
    body = "".join(f".s{i}{{line-height:26px}}" for i in range(10))
    p = write(tmp_path, "a.css", body)
    doc = json.loads(run_cli([p], "--json", "--max-findings", "3").stdout)
    assert len(doc["findings"]) == 3


def test_cli_markdown_lists_sources(tmp_path):
    p = write(tmp_path, "a.css", ".a{line-height:26px}")
    assert "scalecomposer.com" in run_cli([p]).stdout


def test_cli_unit_knob_changes_verdict(tmp_path):
    p = write(tmp_path, "a.css", ".a{line-height:28px}")
    assert run_cli([p], "--unit", "4").returncode == 0
    assert run_cli([p], "--unit", "8").returncode == 0  # advisory only
    assert run_cli([p], "--unit", "8", "--strict").returncode == 1


def test_cli_multiple_files_are_all_audited(tmp_path):
    a = write(tmp_path, "a.css", ".a{line-height:24px}")
    b = write(tmp_path, "b.css", ".b{line-height:26px}")
    doc = json.loads(run_cli([a, b], "--json").stdout)
    assert doc["census"]["files"] == 2
