"""W354 offline tests for spacing_scale_audit_cli (grid/scale/outlier laws)."""
import json
import sys
import subprocess

import pytest

from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import spacing_scale_audit_cli as cli  # noqa: E402


def css(tmp_path, text, name="t.css"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def run(args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "spacing_scale_audit_cli.py"),
                           *args], capture_output=True, text=True)


def audit(tmp_path, text, *extra):
    f = css(tmp_path, text)
    rc = cli.main([f, "--json", *extra])
    return rc


def payload(tmp_path, text, *extra):
    out = tmp_path / "o.json"
    f = css(tmp_path, text)
    rc = cli.main([f, "--json", "--json-out", str(out), *extra])
    return rc, json.loads(out.read_text(encoding="utf-8"))


def laws(doc):
    return [f["law"] for f in doc["findings"]]


def by(doc, law):
    return [f for f in doc["findings"] if f["law"] == law]


# ---------------------------------------------------------------- units

def test_grid_steps_exact_multiple():
    assert cli.grid_steps(8.0, 4.0) == (0.0, 8.0)


def test_grid_steps_negative_rounds_to_negative_step():
    d, s = cli.grid_steps(-13.0, 4.0)
    assert (d, s) == pytest.approx((1.0, -12.0))


def test_grid_steps_halfway_picks_even():
    assert cli.grid_steps(6.0, 4.0)[0] == pytest.approx(2.0)


def test_nearest_picks_closest_step():
    assert cli.nearest(10.0, [4.0, 8.0, 16.0]) == pytest.approx((2.0, 8.0))


def test_measure_px_passthrough():
    assert cli.measure("12px", 16.0, {}) == (12.0, "ok")


def test_measure_rem_multiplies_root():
    assert cli.measure("1.5rem", 16.0, {}) == (24.0, "ok")


def test_measure_em_uses_root_px_too():
    assert cli.measure("2em", 10.0, {}) == (20.0, "ok")


def test_measure_negative_px_absolute_in_audit():
    p = cli.measure("-8px", 16.0, {})
    assert p == (-8.0, "ok")


def test_measure_zero_is_ok():
    assert cli.measure("0", 16.0, {}) == (0.0, "ok")


def test_measure_percent_is_contextual():
    _, kind = cli.measure("50%", 16.0, {})
    assert kind == "contextual"


def test_measure_auto_is_skip():
    assert cli.measure("auto", 16.0, {})[1] == "skip"


def test_measure_inherit_is_skip():
    assert cli.measure("inherit", 16.0, {})[1] == "skip"


def test_measure_unknown_unit_unresolved():
    assert cli.measure("3ch", 16.0, {})[1] == "unresolved"


def test_measure_dot_number_parses():
    assert cli.measure(".5rem", 16.0, {}) == (8.0, "ok")


def test_split_slots_simple():
    assert cli.split_slots("1px 2px") == ["1px", "2px"]


def test_split_slots_keeps_calc_together():
    assert cli.split_slots("calc(1px + 2px) 4px") == ["calc(1px + 2px)", "4px"]


def test_split_slots_var_with_comma_fallback():
    assert cli.split_slots("var(--x, 4px) 8px") == ["var(--x, 4px)", "8px"]


def test_strip_comments_keeps_lines():
    t = cli.strip_comments("a{}\n/* x\ny */\nb{}\n")
    assert t.count("\n") == 4  # newlines inside comments survive, count stable


def test_measure_var_resolves_token():
    assert cli.measure("var(--s)", 16.0, {"--s": "12px"}) == (12.0, "ok")


def test_measure_var_fallback_when_token_missing():
    assert cli.measure("var(--zz, 6px)", 16.0, {}) == (6.0, "ok")


def test_measure_var_unresolved_without_value():
    assert cli.measure("var(--zz)", 16.0, {})[1] == "unresolved"


def test_measure_var_cycle_is_unresolved_not_crash():
    toks = {"--a": "var(--b)", "--b": "var(--a)"}
    assert cli.measure("var(--a)", 16.0, toks)[1] == "unresolved"


def test_measure_calc_addition():
    assert cli.measure("calc(1rem + 4px)", 16.0, {}) == (20.0, "ok")


def test_measure_calc_subtraction():
    assert cli.measure("calc(16px - 4px)", 16.0, {}) == (12.0, "ok")


def test_measure_calc_unary_minus():
    assert cli.measure("calc(-8px)", 16.0, {}) == (-8.0, "ok")


def test_measure_calc_percent_unresolved():
    assert cli.measure("calc(100% - 8px)", 16.0, {})[1] == "unresolved"


def test_measure_calc_var_token():
    assert cli.measure("calc(var(--s) + 4px)", 16.0, {"--s": "8px"}) == (12.0, "ok")


def test_measure_multiplication_unresolved():
    assert cli.measure("calc(2 * 4px)", 16.0, {})[1] == "unresolved"


# ------------------------------------------------------------- props

def test_margin_is_spacing():
    assert cli.SPACING_PROP.match("margin")


def test_margin_left_is_spacing():
    assert cli.SPACING_PROP.match("margin-left")


def test_padding_block_end_is_spacing():
    assert cli.SPACING_PROP.match("padding-block-end")


def test_gap_variants_spacing():
    assert cli.SPACING_PROP.match("gap")
    assert cli.SPACING_PROP.match("row-gap")
    assert cli.SPACING_PROP.match("column-gap")


def test_inset_family_spacing():
    assert cli.SPACING_PROP.match("inset")
    assert cli.SPACING_PROP.match("inset-inline-start")


def test_scroll_margin_spacing():
    assert cli.SPACING_PROP.match("scroll-margin-top")


def test_color_is_not_spacing():
    assert not cli.SPACING_PROP.match("color")


def test_border_width_is_not_spacing():
    assert not cli.SPACING_PROP.match("border-width")


def test_line_height_is_not_spacing():
    assert not cli.SPACING_PROP.match("line-height")


def test_font_is_not_spacing():
    assert not cli.SPACING_PROP.match("font-size")


# ---------------------------------------------------------- audit laws

def test_on_grid_single_value_clean(tmp_path):
    rc, doc = payload(tmp_path, ".a{margin:8px}")
    assert rc == 0
    assert doc["totals"]["errors"] == 0


def test_off_grid_small_distance_is_e1(tmp_path):
    rc, doc = payload(tmp_path, ".a{padding:14px}")
    assert rc == 1
    e1 = by(doc, "E1")
    assert len(e1) == 1
    assert e1[0]["detail"]["px"] == 14.0
    assert e1[0]["detail"]["dist"] == pytest.approx(2.0)


def test_far_value_is_e2_outlier(tmp_path):
    # grid 20 -> max dist 10; 30px sits 10 away -> beyond default outlier 8
    rc, doc = payload(tmp_path, ".a{padding:30px}", "--grid", "20")
    assert rc == 1
    assert by(doc, "E2") and not by(doc, "E1")


def test_outlier_threshold_moves_verdict(tmp_path):
    # 50px is 2 from 48: E2 at --outlier-px 1.5, E1 at default 8
    _, doc_big = payload(tmp_path, ".a{padding:50px}", "--outlier-px", "1.5")
    _, doc_small = payload(tmp_path, ".a{padding:50px}")
    assert "E2" in laws(doc_big) and "E2" not in laws(doc_small)


def test_tolerance_absorbs_subpixel(tmp_path):
    rc, _doc = payload(tmp_path, ".a{margin:8.5px}")
    assert rc == 0  # dist 0.5 <= tol 1.0


def test_zero_margin_not_flagged(tmp_path):
    rc, doc = payload(tmp_path, "body{margin:0;padding:0}")
    assert rc == 0
    assert doc["records"][0]["counts"]["ok"] == 2


def test_auto_not_flagged(tmp_path):
    rc, _doc = payload(tmp_path, ".a{margin:auto 8px}")
    assert rc == 0


def test_shorthand_four_slots_all_measured(tmp_path):
    rc, doc = payload(tmp_path, ".a{margin:4px 8px 12px 16px}")
    assert rc == 0
    assert doc["records"][0]["counts"]["decls"] == 4


def test_shorthand_one_bad_slot_flags(tmp_path):
    rc, doc = payload(tmp_path, ".a{margin:4px 10px 12px 16px}")
    assert rc == 1
    assert by(doc, "E1")[0]["detail"]["px"] == 10.0


def test_negative_off_grid_flagged(tmp_path):
    rc, doc = payload(tmp_path, ".a{margin-top:-10px}")
    assert rc == 1
    assert by(doc, "E1")[0]["detail"]["px"] == 10.0


def test_rem_measured_at_root(tmp_path):
    rc, _doc = payload(tmp_path, ".a{padding:1.5rem}")  # 24px on grid
    assert rc == 0


def test_rem_off_at_default_root(tmp_path):
    rc, _doc = payload(tmp_path, ".a{padding:1.4rem}")  # 22.4 dist 1.6
    assert rc == 1


def test_root_px_knob_changes_verdict(tmp_path):
    # 1rem at root 15 => 15px dist 1 -> tol 1 pass; at 16 => 16 pass too. use 1.4rem
    rc15, _ = payload(tmp_path, ".a{padding:1.4rem}", "--root-px", "15")
    rc16, _ = payload(tmp_path, ".a{padding:1.4rem}", "--root-px", "16")
    assert rc15 == 0 and rc16 == 1  # 21px dist 1.0 tol-inclusive; 22.4 dist 1.6 fails


def test_percent_gives_a6_not_error(tmp_path):
    rc, doc = payload(tmp_path, ".a{width:50%;inset:5%}")
    assert rc == 0
    a6 = by(doc, "A6")
    assert len(a6) == 1 and a6[0]["detail"]["kind"] == "contextual"


def test_var_unresolved_gives_a6(tmp_path):
    rc, doc = payload(tmp_path, ".a{margin:var(--mystery)}")
    assert rc == 0
    assert by(doc, "A6")[0]["detail"]["kind"] == "unresolved"


def test_var_resolved_token_measured(tmp_path):
    rc, doc = payload(tmp_path, ":root{--m:10px}.a{margin:var(--m)}")
    assert rc == 1
    assert by(doc, "E1")[0]["detail"]["px"] == 10.0


def test_calc_measured(tmp_path):
    rc, _doc = payload(tmp_path, ".a{margin:calc(1rem + 1.5px)}")  # 17.5 dist 1.5
    assert rc == 1


def test_calc_percent_unresolved(tmp_path):
    rc, doc = payload(tmp_path, ".a{margin:calc(100% - 2rem)}")
    assert rc == 0
    assert by(doc, "A6")


def test_non_spacing_props_ignored(tmp_path):
    rc, doc = payload(tmp_path, ".a{line-height:13px;color:13px}")
    assert rc == 0
    assert doc["records"] == []


def test_five_slots_shorthand_is_a6(tmp_path):
    _, doc = payload(tmp_path, ".a{margin:1px 2px 3px 4px 5px}")
    assert by(doc, "A6")


# ------------------------------------------------------------ token laws

def test_a2_token_off_grid(tmp_path):
    rc, doc = payload(tmp_path, ":root{--pad-x:14px}.a{padding:var(--pad-x)}")
    assert by(doc, "A2")
    assert by(doc, "A2")[0]["detail"]["px"] == 14.0


def test_a2_token_zero_not_flagged(tmp_path):
    _, doc = payload(tmp_path, ":root{--pad-x:0}.a{padding:var(--pad-x)}")
    assert not by(doc, "A2")


def test_a3_magic_cluster(tmp_path):
    src = (".a{margin:14px}.b{padding:14px}.c{gap:14px}")
    _, doc = payload(tmp_path, src)
    a3 = by(doc, "A3")
    assert len(a3) == 1
    assert a3[0]["detail"]["count"] == 3
    assert a3[0]["detail"]["px"] == 14.0


def test_a3_below_magic_count_quiet(tmp_path):
    _, doc = payload(tmp_path, ".a{margin:14px}.b{padding:14px}")
    assert not by(doc, "A3")


def test_magic_count_knob(tmp_path):
    src = ".a{margin:14px}.b{padding:14px}"
    _, doc2 = payload(tmp_path, src, "--magic-count", "2")
    assert by(doc2, "A3")


def test_a4_token_unused(tmp_path):
    _, doc = payload(tmp_path, ":root{--space-4:16px}.a{margin:8px}")
    a4 = by(doc, "A4")
    assert len(a4) == 1 and "space-4" in a4[0]["where"]


def test_a4_ignores_non_spacing_tokens(tmp_path):
    _, doc = payload(tmp_path, ":root{--bg:#fff}.a{color:var(--bg)}")
    assert not by(doc, "A4")


def test_a4_referenced_token_quiet(tmp_path):
    _, doc = payload(tmp_path, ":root{--space-4:16px}.a{margin:var(--space-4)}")
    assert not by(doc, "A4")


def test_a4_token_used_by_non_spacing_property_quiet(tmp_path):
    # W354 dogfood fix: --s-* design-namespace tokens consumed by background/
    # color/border are in use even though the consuming property is not spacing
    _, doc = payload(tmp_path, ":root{--s-bg:#fff}.a{background:var(--s-bg)}")
    assert not by(doc, "A4")


def test_a4_token_used_by_other_token_quiet(tmp_path):
    _, doc = payload(tmp_path,
                     ":root{--space-2:8px;--space-4:var(--space-2)}"
                     ".a{margin:var(--space-4)}")
    assert not by(doc, "A4")


def test_a5_name_step_mismatch(tmp_path):
    # --space-3 should be 12 at grid 4; 14 mismatches
    _, doc = payload(tmp_path, ":root{--space-3:14px}.a{padding:var(--space-3)}")
    a5 = by(doc, "A5")
    assert len(a5) == 1
    assert a5[0]["detail"]["expected_px"] == 12.0


def test_a5_matching_name_quiet(tmp_path):
    _, doc = payload(tmp_path, ":root{--space-3:12px}.a{padding:var(--space-3)}")
    assert not by(doc, "A5")


def test_a1_scale_near_miss(tmp_path):
    # 6px on grid(2) but off scale 0,4,8,16,24 -> advisory A1, nearest 4
    _, doc = payload(tmp_path, ".a{margin:6px}", "--grid", "2", "--scale", "0,4,8,16,24")
    a1 = by(doc, "A1")
    assert len(a1) == 1
    assert a1[0]["detail"]["nearest_scale"] == 4.0
    assert not by(doc, "E1")


def test_a1_advisory_does_not_fail(tmp_path):
    rc, _ = payload(tmp_path, ".a{margin:6px}", "--grid", "2", "--scale", "0,4,8,16,24")
    assert rc == 0  # A1 advisory only


def test_no_scale_means_no_a1(tmp_path):
    _, doc = payload(tmp_path, ".a{margin:10px}")
    assert not by(doc, "A1")


# --------------------------------------------------------------- knobs

def test_grid_knob_changes_grid(tmp_path):
    # 30px: grid 4 -> dist 2 (E1); grid 30 -> on grid (clean)
    rc30, _ = payload(tmp_path, ".a{margin:30px}", "--grid", "30")
    assert rc30 == 0


def test_tol_knob_absorbs(tmp_path):
    _, doc = payload(tmp_path, ".a{margin:14px}", "--tol-px", "2")
    assert not by(doc, "E1")


def test_zero_tol_flags_half_px(tmp_path):
    _, doc = payload(tmp_path, ".a{margin:8.5px}", "--tol-px", "0")
    assert by(doc, "E1")


def test_outlier_knob_upgrades(tmp_path):
    _, doc = payload(tmp_path, ".a{margin:14px}", "--outlier-px", "2")
    assert by(doc, "E2") and not by(doc, "E1")


def test_strict_promotes_advisories(tmp_path):
    rc, _ = payload(tmp_path, ".a{margin:var(--nope)}", "--strict")
    assert rc == 1


def test_scale_from_tokens(tmp_path):
    src = ":root{--space-1:4px;--space-2:8px}.a{margin:6px}"
    _, doc = payload(tmp_path, src, "--grid", "2", "--scale-from-tokens")
    # derived scale {4,8}: 6 is on grid(2) but off scale -> A1
    assert by(doc, "A1")


def test_scale_named_values_rejected(tmp_path):
    # the scale knob takes px numbers, not size names
    f = css(tmp_path, ".a{margin:20px}")
    assert run([f, "--scale", "small,medium"]).returncode == 2



def test_no_values_drops_dump_keeps_totals(tmp_path):
    src = ".a{margin:14px}.b{padding:22px}"
    _, full = payload(tmp_path, src)
    _, lean = payload(tmp_path, src, "--no-values")
    assert full["records"][0]["values"] and not any(
        r["values"] for r in lean["records"])
    assert lean["totals"] == full["totals"]
    assert all(r["worst"] >= 0 for r in lean["records"])
    assert not any("worst" not in r for r in lean["records"])

# ------------------------------------------------------------- inputs

def test_html_style_blocks_scanned(tmp_path):
    p = tmp_path / "page.html"
    p.write_text("<html><style>.a{margin:14px}</style><p style='margin:9px'>x</p></html>",
                 encoding="utf-8")
    rc, _ = payload(tmp_path, "", "--file", str(p)) if False else (None, None)
    out = tmp_path / "h.json"
    rc = cli.main([str(p), "--json", "--json-out", str(out)])
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 1
    assert any("page.html" in f["where"] for f in by(doc, "E1"))


def test_inline_style_attr_not_claimed(tmp_path):
    # only <style> blocks count; inline style attrs are markup, not CSS text
    p = tmp_path / "only-inline.html"
    p.write_text("<p style='margin:13px'>x</p>", encoding="utf-8")
    out = tmp_path / "i.json"
    rc = cli.main([str(p), "--json", "--json-out", str(out)])
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 0
    assert doc["records"] == []


def test_missing_file_rc2(tmp_path):
    r = run([str(tmp_path / "nope.css")])
    assert r.returncode == 2
    assert "input law" in r.stderr


def test_bad_grid_rc2(tmp_path):
    f = css(tmp_path, ".a{margin:8px}")
    r = run([f, "--grid", "0"])
    assert r.returncode == 2


def test_negative_grid_rc2(tmp_path):
    f = css(tmp_path, ".a{margin:8px}")
    assert run([f, "--grid", "-4"]).returncode == 2


def test_bad_scale_rc2(tmp_path):
    f = css(tmp_path, ".a{margin:8px}")
    r = run([f, "--scale", "abc"])
    assert r.returncode == 2


def test_empty_scale_rc2(tmp_path):
    f = css(tmp_path, ".a{margin:8px}")
    assert run([f, "--scale", " , "]).returncode == 2


def test_no_files_rc2(tmp_path):
    assert run([]).returncode == 2


def test_clean_repo_rc0(tmp_path):
    f = css(tmp_path, ".a{margin:8px 16px;padding:0}")
    assert run([f]).returncode == 0


def test_repeatable_file_flags(tmp_path):
    a = css(tmp_path, ".a{margin:14px}", "a.css")
    b = css(tmp_path, ".b{padding:22px}", "b.css")
    out = tmp_path / "two.json"
    rc = cli.main(["--file", a, "--file", b, "--json", "--json-out", str(out)])
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 1
    assert len(doc["records"]) == 2


def test_out_writes_markdown(tmp_path):
    f = css(tmp_path, ".a{margin:14px}")
    md = tmp_path / "r.md"
    rc = cli.main([f, "--out", str(md)])
    text = md.read_text(encoding="utf-8")
    assert rc == 1
    assert "# CSS spacing-scale audit" in text
    assert "Sources" in text


def test_top_caps_list_not_totals(tmp_path):
    f = css(tmp_path, ".a{margin:14px}.b{padding:22px}.c{gap:30px}")
    out = tmp_path / "top.json"
    md = tmp_path / "top.md"
    cli.main([f, "--json", "--json-out", str(out), "--out", str(md), "--top", "1"])
    doc = json.loads(out.read_text(encoding="utf-8"))
    # JSON keeps every finding; totals unchanged by --top
    assert len(doc["findings"]) == 3
    assert doc["totals"]["errors"] == 3
    text = md.read_text(encoding="utf-8")
    assert "more (totals unchanged)" in text


def test_max_findings_caps_payload_not_totals(tmp_path):
    f = css(tmp_path, ".a{margin:14px}.b{padding:22px}.c{gap:30px}")
    out = tmp_path / "cap.json"
    md = tmp_path / "cap.md"
    cli.main([f, "--json-out", str(out), "--out", str(md), "--max-findings", "2"])
    d = json.loads(out.read_text(encoding="utf-8"))
    assert len(d["findings"]) == 2
    assert d["totals"]["errors"] == 3 and d["totals"]["findings"] == 3
    assert "more (totals unchanged)" in md.read_text(encoding="utf-8")


def test_help_rc0():
    r = run(["--help"])
    assert r.returncode == 0
    assert "spacing" in r.stdout.lower()


def test_deterministic_double_run(tmp_path):
    f = css(tmp_path, ":root{--pad:14px}.a{margin:var(--pad)}.b{padding:30px}")
    o1, o2 = tmp_path / "1.json", tmp_path / "2.json"
    cli.main([f, "--json", "--json-out", str(o1)])
    cli.main([f, "--json", "--json-out", str(o2)])
    a = json.loads(o1.read_text(encoding="utf-8"))
    b = json.loads(o2.read_text(encoding="utf-8"))
    a.pop("generated", None)
    b.pop("generated", None)
    assert a == b


def test_schema_and_knobs_in_doc(tmp_path):
    f = css(tmp_path, ".a{margin:8px}")
    out = tmp_path / "k.json"
    cli.main([f, "--json", "--json-out", str(out), "--grid", "8", "--tol-px", "0.5"])
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["schema"] == cli.SCHEMA
    assert doc["knobs"]["grid"] == 8.0
    assert doc["knobs"]["tol_px"] == 0.5


def test_empty_css_file_clean(tmp_path):
    f = css(tmp_path, "")
    assert run([f]).returncode == 0


def test_comment_only_no_findings(tmp_path):
    f = css(tmp_path, "/* margin: 13px is inside a comment */")
    out = tmp_path / "c.json"
    cli.main([f, "--json", "--json-out", str(out)])
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["findings"] == []


def test_scss_nested_decls_found(tmp_path):
    f = css(tmp_path, ".a { .b { margin: 14px; } padding: 8px; }", name="t.scss")
    out = tmp_path / "s.json"
    rc = cli.main([f, "--json", "--json-out", str(out)])
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 1
    assert by(doc, "E1")
