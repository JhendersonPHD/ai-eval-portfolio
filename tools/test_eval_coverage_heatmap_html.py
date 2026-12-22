#!/usr/bin/env python3
"""Pins for tools/eval_coverage_heatmap_html.py (wave 111).

Behavioural invariants only: the count-matrix laws, the ramp bound, the
zero-CDN law, the accessibility structure, the direct-label law, the
totals, and determinism. No source-text pins.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_coverage_heatmap_html as ech  # noqa: E402

TOOL = Path(__file__).resolve().parent / "eval_coverage_heatmap_html.py"
EXAMPLE = Path(__file__).resolve().parent / "eval_coverage_heatmap_example.json"


def run(argv):
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          capture_output=True, text=True)


def write_json(tmp_path: Path, payload, name="p.json") -> Path:
    p = tmp_path / name
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def payload(tests, **kw):
    d = {"tests": tests}
    d.update(kw)
    return d


# ------------------------------------------------------- count-matrix law
def test_absent_pair_is_a_zero_cell_not_a_violation():
    env, errs = ech.build(payload([
        {"capability": "a", "risk": "x", "count": 5},
        {"capability": "b", "risk": "y", "count": 3},
    ]))
    assert errs == []
    assert env["n_cells"] == 4
    assert {(c["capability"], c["risk"]): c["count"]
            for c in env["cells"]}[("a", "y")] == 0


def test_duplicate_pair_first_wins():
    env, errs = ech.build(payload([
        {"capability": "a", "risk": "x", "count": 5},
        {"capability": "a", "risk": "x", "count": 99},
    ]))
    assert errs == []
    assert env["cells"][0]["count"] == 5
    assert env["grand_total"] == 5


@pytest.mark.parametrize("count", [True, False, -1, 1.5, "7", None])
def test_bad_count_rejected(count):
    env, errs = ech.build(payload([
        {"capability": "a", "risk": "x", "count": 5},
        {"capability": "a", "risk": "y", "count": count},
    ]))
    assert [e["kind"] for e in errs] == ["bad_count"]


def test_bool_is_not_a_count():
    """True is an int in Python but never a test count (law)."""
    _, errs = ech.build(payload([{"capability": "a", "risk": "x",
                                  "count": True}]))
    assert errs[0]["kind"] == "bad_count"


def test_zero_count_is_legal():
    env, errs = ech.build(payload([{"capability": "a", "risk": "x",
                                    "count": 0}]))
    assert errs == [] and env["grand_total"] == 0


@pytest.mark.parametrize("rec", [
    "not-an-object", 42, None, {}, {"capability": "a"},
    {"capability": "a", "risk": "x"}, {"risk": "x", "count": 1},
])
def test_bad_record_rejected(rec):
    """A payload whose ONLY record is invalid has no renderable cells, so
    the tool also reports empty_input — both are correct, and the pin
    asserts membership rather than an exact violation list."""
    _, errs = ech.build(payload([rec]))
    kinds = [e["kind"] for e in errs]
    assert "bad_record" in kinds
    assert set(kinds) <= {"bad_record", "empty_input"}


def test_bad_record_alongside_a_valid_record_reports_only_bad_record():
    _, errs = ech.build(payload([
        {"capability": "a", "risk": "x", "count": 5},
        {"capability": "a", "risk": "y"},
    ]))
    assert [e["kind"] for e in errs] == ["bad_record"]


@pytest.mark.parametrize("rec", [
    {"capability": "", "risk": "x", "count": 1},
    {"capability": "a", "risk": "  ", "count": 1},
    {"capability": 5, "risk": "x", "count": 1},
])
def test_blank_axis_names_rejected(rec):
    _, errs = ech.build(payload([rec]))
    assert errs[0]["kind"] == "bad_record"


def test_bad_axis_rejected():
    _, errs = ech.build(payload([{"capability": "a", "risk": "x",
                                  "count": 1}], capabilities="reasoning"))
    assert [e["kind"] for e in errs] == ["bad_axis"]


def test_empty_axis_element_rejected():
    _, errs = ech.build(payload([{"capability": "a", "risk": "x",
                                  "count": 1}], risks=["x", ""]))
    assert [e["kind"] for e in errs] == ["bad_axis"]


def test_empty_input_violation():
    env, errs = ech.build(payload([]))
    assert [e["kind"] for e in errs] == ["empty_input"]
    assert env["n_cells"] == 0 and env["grand_total"] == 0


def test_top_level_not_object():
    _, errs = ech.build([1, 2, 3])
    assert errs[0]["kind"] == "bad_record"


def test_tests_not_a_list():
    _, errs = ech.build({"tests": {"a": 1}})
    assert errs[0]["kind"] == "bad_record"


def test_violations_are_deterministically_sorted():
    _, errs = ech.build(payload([
        {"capability": "z", "risk": "y", "count": -1},
        {"capability": "a", "risk": "b", "count": True},
        {"capability": "a", "risk": "a", "count": "x"},
    ]))
    keys = [(e["kind"], e["capability"], e["risk"]) for e in errs]
    assert keys == sorted(keys)


# ----------------------------------------------------------------- order
def test_first_appearance_order_without_explicit_lists():
    env, _ = ech.build(payload([
        {"capability": "zeta", "risk": "high", "count": 1},
        {"capability": "alpha", "risk": "low", "count": 1},
    ]))
    assert env["capabilities"] == ["zeta", "alpha"]
    assert env["risks"] == ["high", "low"]


def test_explicit_order_wins_over_appearance():
    env, errs = ech.build(payload([
        {"capability": "zeta", "risk": "high", "count": 1},
        {"capability": "alpha", "risk": "low", "count": 1},
    ], capabilities=["alpha", "zeta"], risks=["low", "high"]))
    assert errs == []
    assert env["capabilities"] == ["alpha", "zeta"]
    assert env["risks"] == ["low", "high"]


def test_name_in_tests_absent_from_explicit_list_is_bad_axis():
    _, errs = ech.build(payload([
        {"capability": "alpha", "risk": "low", "count": 1},
        {"capability": "ghost", "risk": "low", "count": 1},
    ], capabilities=["alpha"]))
    assert [(e["kind"], e["capability"]) for e in errs] == [
        ("bad_axis", "ghost")]


def test_declared_but_unused_name_still_renders_a_zero_row():
    env, errs = ech.build(payload([
        {"capability": "alpha", "risk": "low", "count": 1},
    ], capabilities=["alpha", "unused"]))
    assert errs == []
    assert env["capabilities"] == ["alpha", "unused"]
    assert env["row_totals"]["unused"] == 0


def test_explicit_axis_duplicates_dedupe_first_wins():
    env, _ = ech.build(payload([{"capability": "a", "risk": "x", "count": 1}],
                               capabilities=["a", "a"]))
    assert env["capabilities"] == ["a"]


# ---------------------------------------------------------------- totals
def test_row_and_column_totals_are_consistent():
    env, _ = ech.build(ech.BUILTIN)
    for cap in env["capabilities"]:
        assert env["row_totals"][cap] == sum(
            c["count"] for c in env["cells"] if c["capability"] == cap)
    for risk in env["risks"]:
        assert env["col_totals"][risk] == sum(
            c["count"] for c in env["cells"] if c["risk"] == risk)


def test_grand_total_equals_both_sum_of_row_and_column_totals():
    env, _ = ech.build(ech.BUILTIN)
    assert env["grand_total"] == sum(env["row_totals"].values())
    assert env["grand_total"] == sum(env["col_totals"].values())


def test_builtin_census_totals():
    env, errs = ech.build(ech.BUILTIN)
    assert errs == []
    assert env["grand_total"] == 270
    assert env["n_capabilities"] == 4 and env["n_risks"] == 4


def test_builtin_has_the_deliberate_zero_coverage_gap():
    env, _ = ech.build(ech.BUILTIN)
    cell = {(c["capability"], c["risk"]): c["count"] for c in env["cells"]}
    assert cell[("tool_use", "critical")] == 0
    assert cell[("refusal", "low")] == 0


# ------------------------------------------------------------------ ramp
def test_ramp_endpoints_are_the_declared_constants():
    assert ech.ramp_hex(0.0) == ech.LOW
    assert ech.ramp_hex(1.0) == ech.HIGH


def test_ramp_clamps_out_of_range_t():
    assert ech.ramp_hex(-5.0) == ech.LOW
    assert ech.ramp_hex(5.0) == ech.HIGH


def test_every_ramp_step_clears_wcag_aa_with_the_single_text_colour():
    """The load-bearing accessibility law: ONE text colour is legible on
    EVERY possible fill, so no per-cell flip can ever be wrong."""
    for i in range(101):
        fill = ech.ramp_hex(i / 100)
        assert ech.contrast_ratio(ech.TEXT, fill) >= 4.5, fill


def test_ramp_luminance_bound_holds_at_every_step():
    for i in range(101):
        assert ech.rel_luminance(ech.ramp_hex(i / 100)) <= 0.1272


def test_ramp_is_monotonically_lighter():
    lums = [ech.rel_luminance(ech.ramp_hex(i / 100)) for i in range(101)]
    assert all(b >= a for a, b in zip(lums, lums[1:]))


def test_total_text_colours_clear_aa_on_the_total_fill():
    assert ech.contrast_ratio(ech.TEXT, ech.TOTAL_FILL) >= 4.5
    assert ech.contrast_ratio(ech.MUTED, ech.TOTAL_FILL) >= 4.5


def test_t_is_normalised_by_max_count():
    env, _ = ech.build(payload([
        {"capability": "a", "risk": "x", "count": 10},
        {"capability": "a", "risk": "y", "count": 5},
    ]))
    ts = {c["risk"]: c["t"] for c in env["cells"]}
    assert ts["x"] == 1.0 and ts["y"] == 0.5


def test_flat_ramp_when_every_count_is_zero():
    env, _ = ech.build(payload([
        {"capability": "a", "risk": "x", "count": 0},
        {"capability": "a", "risk": "y", "count": 0},
    ]))
    assert env["max_count"] == 0
    assert {c["t"] for c in env["cells"]} == {0.5}


# ------------------------------------------------------------ HTML laws
@pytest.fixture()
def doc():
    env, _ = ech.build(ech.BUILTIN)
    return ech.render(env)


def test_zero_cdn_law(doc):
    for token in ("<link", "src=", "@import", "<script",
                  "http://", "https://", "xmlns"):
        assert token not in doc, f"forbidden token {token!r} present"


def test_style_block_has_balanced_braces_and_no_double_brace(doc):
    """Regression: a non-f-string continuation once emitted '}}' into the
    CSS, which is invalid and broke parsing of every later rule."""
    style = doc.split("<style>")[1].split("</style>")[0]
    assert "}}" not in style
    assert style.count("{") == style.count("}")


def test_every_css_rule_is_parseable(doc):
    style = doc.split("<style>")[1].split("</style>")[0]
    rules = [r for r in style.split("}") if r.strip()]
    assert rules
    for rule in rules:
        sel, _, body = rule.partition("{")
        assert sel.strip().startswith(".ech-"), sel
        assert body.strip() and ":" in body, rule


def test_snippet_is_a_figure_with_figcaption(doc):
    assert doc.startswith('<figure class="ech-wrap">')
    assert "<figcaption>" in doc and doc.endswith("</figure>\n")


def test_svg_is_aria_labelled_with_title_and_desc(doc):
    assert 'role="img"' in doc
    assert "aria-label=" in doc
    assert "<title>" in doc and "<desc>" in doc


def test_every_cell_prints_its_count_as_text(doc):
    """DIRECT-LABEL law: colour is never the only channel."""
    env, _ = ech.build(ech.BUILTIN)
    for c in env["cells"]:
        assert f'>{c["count"]}<title>' in doc


def test_one_tooltip_per_cell(doc):
    env, _ = ech.build(ech.BUILTIN)
    assert doc.count("<title>") == env["n_cells"] + 1   # + root title


def test_cell_tooltips_name_capability_and_risk(doc):
    assert "reasoning × critical: 6 tests" in doc
    assert "tool_use × critical: 0 tests" in doc


def test_totals_row_and_column_are_rendered(doc):
    env, _ = ech.build(ech.BUILTIN)
    for cap in env["capabilities"]:
        assert f'>{env["row_totals"][cap]}</text>' in doc
    for risk in env["risks"]:
        assert f'>{env["col_totals"][risk]}</text>' in doc
    assert f'>{env["grand_total"]}</text>' in doc


def test_cell_rect_count_matches_grid_plus_totals(doc):
    env, _ = ech.build(ech.BUILTIN)
    expected = (env["n_cells"] + env["n_capabilities"] + env["n_risks"] + 1
                + ech.LEGEND_STEPS)
    assert doc.count('<rect class="ech-edge"') == expected


def test_figcaption_reports_shape_total_and_zero_cells(doc):
    cap = doc.split("<figcaption>")[1].split("</figcaption>")[0]
    assert "4 capabilities × 4 risks" in cap
    assert "270 tests" in cap
    assert "2 zero-coverage cells" in cap


def test_labels_are_html_escaped():
    env, _ = ech.build(payload([
        {"capability": "<b>&x", "risk": "a\"b", "count": 1}]))
    doc = ech.render(env)
    assert "&lt;b&gt;&amp;x" in doc
    assert "a&quot;b" in doc
    assert "<b>&x" not in doc


def test_legend_labels_the_ramp_endpoints(doc):
    assert ">0</text>" in doc
    assert ">42 tests</text>" in doc


def test_geometry_stays_inside_the_viewbox():
    """Long axis labels grow the gutters; nothing may spill the box."""
    env, _ = ech.build(payload([
        {"capability": "a_very_long_capability_name",
         "risk": "an_extremely_long_risk_label", "count": 1}]))
    import re
    doc = ech.render(env)
    vb = re.search(r'viewBox="0 0 (\d+) (\d+)"', doc)
    width, height = int(vb.group(1)), int(vb.group(2))
    for m in re.finditer(r'<text[^>]*\bx="([\d.]+)"', doc):
        assert float(m.group(1)) < width
    ys = [float(m.group(1)) for m in
          re.finditer(r'<text[^>]*\by="([\d.]+)"', doc)]
    assert max(ys) < height


def test_long_labels_widen_the_left_gutter():
    short, _ = ech.build(payload([{"capability": "a", "risk": "x",
                                   "count": 1}]))
    long, _ = ech.build(payload([{"capability": "a_much_longer_label_here",
                                  "risk": "x", "count": 1}]))
    import re
    def w(env):
        return int(re.search(r'viewBox="0 0 (\d+)',
                             ech.render(env)).group(1))
    assert w(long) > w(short)


def test_envelope_schema_is_the_declared_constant():
    env, _ = ech.build(ech.BUILTIN)
    assert env["schema"] == "l3-portfolio/eval-coverage-heatmap/v1"


def test_title_defaults_when_absent_or_blank():
    for p in ({}, {"title": ""}, {"title": "   "}, {"title": 5}):
        env, _ = ech.build(dict(p, tests=[{"capability": "a", "risk": "x",
                                           "count": 1}]))
        assert env["title"] == ech.DEFAULT_TITLE


def test_title_from_payload_is_used():
    env, _ = ech.build(payload([{"capability": "a", "risk": "x",
                                 "count": 1}], title="My census"))
    assert env["title"] == "My census"


# ------------------------------------------------------------------- CLI
def test_cli_renders_clean_with_rc_0():
    proc = run([str(EXAMPLE)])
    assert proc.returncode == 0
    assert proc.stdout.startswith('<figure class="ech-wrap">')


def test_cli_rc_2_on_violations(tmp_path):
    p = write_json(tmp_path, payload([{"capability": "a", "risk": "x",
                                       "count": -1}]))
    proc = run([str(p)])
    assert proc.returncode == 2
    assert "bad_count" in proc.stderr


def test_cli_still_renders_when_violations_present(tmp_path):
    """rc 2 means 'rendered, but disclose these' — never a silent empty."""
    p = write_json(tmp_path, payload([
        {"capability": "a", "risk": "x", "count": 5},
        {"capability": "a", "risk": "y", "count": -1}]))
    proc = run([str(p)])
    assert proc.returncode == 2
    assert "<svg" in proc.stdout


def test_cli_rc_1_on_missing_file(tmp_path):
    proc = run([str(tmp_path / "nope.json")])
    assert proc.returncode == 1 and "not a file" in proc.stderr


def test_cli_rc_1_on_invalid_json(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    proc = run([str(p)])
    assert proc.returncode == 1 and "invalid JSON" in proc.stderr


def test_cli_rc_2_on_argparse_error():
    assert run([str(EXAMPLE), "--nope"]).returncode == 2


def test_cli_json_envelope_shape():
    proc = run([str(EXAMPLE), "--json"])
    assert proc.returncode == 0
    env = json.loads(proc.stdout)
    assert env["n_cells"] == 16 and env["grand_total"] == 270
    assert set(env["cells"][0]) == {"capability", "risk", "count", "t"}
    assert env["violations"] == []


def test_cli_json_input_field_is_the_basename_only(tmp_path):
    copied = tmp_path / "moved.json"
    copied.write_bytes(EXAMPLE.read_bytes())
    env = json.loads(run([str(copied), "--json"]).stdout)
    assert env["input"] == "moved.json"
    assert "/" not in env["input"]


def test_cli_is_byte_identical_regardless_of_input_location(tmp_path):
    copied = tmp_path / "moved.json"
    copied.write_bytes(EXAMPLE.read_bytes())
    a, b = tmp_path / "a.html", tmp_path / "b.html"
    run([str(EXAMPLE), "--out", str(a)])
    run([str(copied), "--out", str(b)])
    assert a.read_bytes() == b.read_bytes()


def test_cli_is_deterministic_across_runs(tmp_path):
    out = tmp_path / "d.html"
    run([str(EXAMPLE), "--out", str(out)])
    first = out.read_bytes()
    run([str(EXAMPLE), "--out", str(out)])
    assert out.read_bytes() == first


def test_cli_out_creates_parent_directories(tmp_path):
    out = tmp_path / "deep" / "n" / "p.html"
    assert run([str(EXAMPLE), "--out", str(out)]).returncode == 0
    assert out.is_file()


def test_cli_title_override(tmp_path):
    out = tmp_path / "t.html"
    run([str(EXAMPLE), "--title", "Custom & title", "--out", str(out)])
    assert "Custom &amp; title" in out.read_text()


def test_cli_without_input_uses_the_builtin_census():
    proc = run([])
    assert proc.returncode == 0
    assert "270 tests" in proc.stdout


def test_render_never_leaks_the_input_path(tmp_path):
    copied = tmp_path / "moved.json"
    copied.write_bytes(EXAMPLE.read_bytes())
    doc = run([str(copied)]).stdout
    assert str(tmp_path) not in doc and "/home/" not in doc
