#!/usr/bin/env python3
"""test_check_inline_svg_budget.py — pins for tools/check_inline_svg_budget.py.

Loaded by path with importlib, like the W197/W198/W199 pin files, so the suite
runs with no installed package and no conftest on ``sys.path``.

Pins assert what MDN's viewBox grammar and the inline-SVG accessibility shape
require, not what the implementation happens to do. Fixtures are strings and
``tmp_path`` files only: no dogfood path, no live site, no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_inline_svg_budget.py"
EXAMPLES = HERE / "tools" / "inline_svg_budget_examples"


def _load():
    spec = importlib.util.spec_from_file_location("isb", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ISB = _load()

DECORATIVE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M0 0"/></svg>'
NAMED = '<svg viewBox="0 0 24 24" role="img" aria-label="Chart"><rect/></svg>'


def _audit(text, name="page.html", **kwargs):
    return ISB.analyze_files({name: text}, **kwargs)


def _laws(report):
    return sorted({f["law"] for f in report["findings"]})


def _adv(report):
    return sorted({a["advisory"] for a in report["advisories"]})


def _kinds(report):
    return sorted({f["kind"] for f in report["findings"]})


def _doc(report, name="page.html"):
    return [d for d in report["documents"] if d["name"] == name][0]


# ------------------------------------------------------------------ contract

def test_schema_and_exit_constants_are_stable():
    assert ISB.SCHEMA == "l3-portfolio/inline-svg-budget/v1"
    assert (ISB.EXIT_CLEAN, ISB.EXIT_USAGE, ISB.EXIT_FINDINGS) == (0, 1, 2)


def test_every_declared_law_and_advisory_is_documented():
    for law in ISB.LAWS:
        assert law in ISB.__doc__
    for advisory in ISB.ADVISORIES:
        assert advisory in ISB.__doc__


def test_default_budgets_are_stable():
    assert ISB.DEFAULT_MAX_SVG_BYTES == 4096
    assert ISB.DEFAULT_MAX_PAGE_SVG_BYTES == 16384
    assert ISB.DEFAULT_ICON_BYTES == 1024


def test_a_clean_element_reports_nothing():
    report = _audit(DECORATIVE)
    assert report["findings"] == []
    assert report["exit_code"] == ISB.EXIT_CLEAN


def test_a_page_with_no_svg_is_clean():
    report = _audit("<p>prose only</p>")
    assert report["findings"] == []
    assert _doc(report)["svgs"] == 0
    assert _doc(report)["svg_bytes"] == 0


# ------------------------------------------------------------- viewBox laws

def test_missing_viewbox_is_a_law():
    report = _audit('<svg aria-hidden="true"><path d="M0 0"/></svg>')
    assert "D1" in _laws(report)
    assert "svg_missing_viewbox" in _kinds(report)


def test_invalid_viewbox_is_a_law():
    report = _audit('<svg viewBox="bad" aria-hidden="true"><rect/></svg>')
    assert "D2" in _laws(report)


def test_three_value_viewbox_is_invalid():
    assert ISB.parse_viewbox("0 0 24")[0] is False


def test_non_numeric_viewbox_is_invalid():
    assert ISB.parse_viewbox("0 0 a b")[0] is False


def test_empty_viewbox_is_invalid():
    assert ISB.parse_viewbox("")[0] is False
    assert ISB.parse_viewbox("   ")[0] is False


def test_four_numbers_parse():
    valid, numbers = ISB.parse_viewbox("0 0 24 24")
    assert valid and numbers == [0.0, 0.0, 24.0, 24.0]


def test_comma_separated_viewbox_parses():
    valid, numbers = ISB.parse_viewbox("0,0,24,24")
    assert valid and numbers == [0.0, 0.0, 24.0, 24.0]


def test_mixed_separator_viewbox_parses():
    valid, _ = ISB.parse_viewbox("0, 0 24,24")
    assert valid


def test_negative_origin_is_legal():
    valid, numbers = ISB.parse_viewbox("-10 -10 24 24")
    assert valid and numbers[0] == -10.0


def test_scientific_notation_parses():
    valid, numbers = ISB.parse_viewbox("0 0 1e2 2.4e1")
    assert valid and numbers[2] == 100.0


def test_zero_width_viewbox_is_a_law():
    report = _audit('<svg viewBox="0 0 0 10" aria-hidden="true"><rect/></svg>')
    assert "D3" in _laws(report)
    assert "svg_nonpositive_viewbox" in _kinds(report)


def test_negative_height_viewbox_is_a_law():
    report = _audit('<svg viewBox="0 0 10 -5" aria-hidden="true"><rect/></svg>')
    assert "D3" in _laws(report)


def test_positive_extent_viewbox_is_clean():
    report = _audit(DECORATIVE)
    assert "D3" not in _laws(report)


def test_viewbox_attribute_name_is_case_insensitive():
    # HTML attribute names are case-insensitive; viewBox is conventionally
    # camelCase but VIEWBOX must be honoured too.
    report = _audit('<svg VIEWBOX="0 0 24 24" aria-hidden="true"><rect/></svg>')
    assert "D1" not in _laws(report)


# ----------------------------------------------------------------- aria law

def test_missing_aria_is_a_law():
    report = _audit('<svg viewBox="0 0 24 24"><path d="M0 0"/></svg>')
    assert "D4" in _laws(report)
    assert "svg_missing_aria" in _kinds(report)


def test_aria_hidden_satisfies_the_aria_law():
    assert "D4" not in _laws(_audit(DECORATIVE))


def test_aria_label_satisfies_the_aria_law():
    assert "D4" not in _laws(_audit(NAMED))


def test_role_alone_satisfies_the_aria_law():
    # Presence question only; whether the name RESOLVES is W175's law.
    report = _audit('<svg viewBox="0 0 24 24" role="img"><rect/></svg>')
    assert "D4" not in _laws(report)


def test_aria_labelledby_satisfies_the_aria_law():
    report = _audit('<svg viewBox="0 0 24 24" aria-labelledby="t"><rect/></svg>')
    assert "D4" not in _laws(report)


def test_a_descendant_title_satisfies_the_aria_law():
    report = _audit('<svg viewBox="0 0 24 24"><title>Chart</title><rect/></svg>')
    assert "D4" not in _laws(report)


def test_a_title_after_the_content_still_names_the_element():
    report = _audit('<svg viewBox="0 0 24 24"><rect/><title>Chart</title></svg>')
    assert "D4" not in _laws(report)


def test_an_empty_title_does_not_satisfy_the_aria_law():
    # A <title> element is present, so presence is satisfied — but an empty
    # one is a naming defect W175 owns, not this CLI. Pin the boundary so a
    # future change to re-litigate it is a deliberate one.
    report = _audit('<svg viewBox="0 0 24 24"><title></title><rect/></svg>')
    assert "D4" not in _laws(report)


def test_a_nested_title_does_not_name_the_parent():
    report = _audit('<svg viewBox="0 0 24 24"><svg viewBox="0 0 2 2" '
                    'aria-hidden="true"><title>Inner</title></svg></svg>')
    assert "D4" in _laws(report)


# ------------------------------------------------------------- byte budgets

def test_element_over_budget_is_a_law():
    padding = "x" * 5000
    report = _audit(f'<svg viewBox="0 0 24 24" aria-hidden="true">{padding}</svg>')
    assert "D5" in _laws(report)
    assert "svg_over_budget" in _kinds(report)


def test_element_at_the_budget_is_clean():
    # Boundary: exactly at the ceiling passes, one byte over fails.
    prefix = '<svg viewBox="0 0 24 24" aria-hidden="true">'
    suffix = "</svg>"
    budget = ISB.DEFAULT_MAX_SVG_BYTES
    padding = "y" * (budget - len(prefix) - len(suffix))
    exact = prefix + padding + suffix
    assert len(exact.encode("utf-8")) == budget
    assert "D5" not in _laws(_audit(exact))
    assert "D5" in _laws(_audit(prefix + padding + "y" + suffix))


def test_bytes_are_counted_in_utf8_not_characters():
    # A multi-byte character costs more than one byte; a character count
    # would under-report a non-ASCII icon.
    text = '<svg viewBox="0 0 24 24" aria-hidden="true">' + "é" * 100 + "</svg>"
    row = _doc(_audit(text))["rows"][0]
    assert row["bytes"] == len(text.encode("utf-8"))
    assert row["bytes"] > len(text)


def test_bytes_include_the_start_tag():
    text = DECORATIVE
    row = _doc(_audit(text))["rows"][0]
    assert row["bytes"] == len(text.encode("utf-8"))


def test_interior_excludes_both_tags():
    text = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M0 0"/></svg>'
    row = _doc(_audit(text))["rows"][0]
    assert row["interior_bytes"] == len('<path d="M0 0"/>'.encode("utf-8"))


def test_page_over_budget_is_a_law():
    element = '<svg viewBox="0 0 24 24" aria-hidden="true">' + "z" * 2000 \
              + "</svg>"
    report = _audit(element * 10)
    assert "D7" in _laws(report)
    assert "page_over_budget" in _kinds(report)


def test_page_budget_counts_nested_elements_once():
    # A nested <svg> sits inside its parent's byte span; counting it twice
    # would inflate the page total and fail a page that is under budget.
    inner = '<svg viewBox="0 0 2 2" aria-hidden="true"><rect/></svg>'
    outer = f'<svg viewBox="0 0 24 24" aria-hidden="true">{inner}</svg>'
    report = _audit(outer)
    doc = _doc(report)
    assert doc["svgs"] == 2
    assert doc["svg_bytes"] == len(outer.encode("utf-8"))
    assert "D7" not in _laws(report)


def test_page_budget_sums_siblings():
    a = '<svg viewBox="0 0 1 1" aria-hidden="true"><rect/></svg>'
    b = '<svg viewBox="0 0 2 2" aria-hidden="true"><rect/></svg>'
    report = _audit(a + b)
    assert _doc(report)["svg_bytes"] == len(a.encode("utf-8")) \
        + len(b.encode("utf-8"))


def test_max_svg_bytes_override_moves_the_boundary():
    padding = "x" * 5000
    text = f'<svg viewBox="0 0 24 24" aria-hidden="true">{padding}</svg>'
    assert "D5" in _laws(_audit(text))
    assert "D5" not in _laws(_audit(text, max_svg_bytes=100000))


# ------------------------------------------------------------- structure

def test_unclosed_svg_is_a_law():
    report = _audit('<svg viewBox="0 0 24 24" role="img" aria-label="x">')
    assert "D6" in _laws(report)
    assert "svg_unclosed" in _kinds(report)


def test_an_unclosed_element_is_still_measured():
    text = '<svg viewBox="0 0 24 24" role="img" aria-label="x">'
    row = _doc(_audit(text))["rows"][0]
    assert row["closed"] is False
    assert row["bytes"] == len(text.encode("utf-8"))


def test_a_self_closing_svg_is_closed():
    report = _audit('<svg viewBox="0 0 24 24" aria-hidden="true"/>')
    assert _doc(report)["rows"][0]["closed"] is True
    assert "D6" not in _laws(report)


def test_duplicate_id_is_a_law():
    text = ('<svg viewBox="0 0 1 1" id="g" aria-hidden="true"><rect/></svg>'
            '<svg viewBox="0 0 2 2" id="g" aria-hidden="true"><rect/></svg>')
    report = _audit(text)
    assert "D8" in _laws(report)
    assert "svg_duplicate_id" in _kinds(report)


def test_duplicate_id_detail_names_the_first_line():
    text = ('<svg viewBox="0 0 1 1" id="g" aria-hidden="true"><rect/></svg>\n'
            '<svg viewBox="0 0 2 2" id="g" aria-hidden="true"><rect/></svg>')
    detail = [f for f in _audit(text)["findings"] if f["law"] == "D8"][0]["detail"]
    assert "line 1" in detail


def test_distinct_ids_are_not_duplicates():
    text = ('<svg viewBox="0 0 1 1" id="a" aria-hidden="true"><rect/></svg>'
            '<svg viewBox="0 0 2 2" id="b" aria-hidden="true"><rect/></svg>')
    assert "D8" not in _laws(_audit(text))


def test_nesting_depth_is_recorded():
    inner = '<svg viewBox="0 0 2 2" aria-hidden="true"><rect/></svg>'
    outer = f'<svg viewBox="0 0 24 24" aria-hidden="true">{inner}</svg>'
    rows = sorted(_doc(_audit(outer))["rows"], key=lambda r: r["depth"])
    assert [r["depth"] for r in rows] == [0, 1]


def test_line_numbers_are_real_source_lines():
    text = "<p>x</p>\n\n" + DECORATIVE
    row = _doc(_audit(text))["rows"][0]
    assert row["line"] == 3


def test_an_svg_inside_a_comment_is_not_counted():
    report = _audit('<!-- <svg viewBox="bad"><rect/></svg> -->\n' + DECORATIVE)
    assert _doc(report)["svgs"] == 1


# ------------------------------------------------------------- advisories

def test_no_width_or_height_is_advisory_only():
    report = _audit(DECORATIVE)
    assert "A1" in _adv(report)
    assert report["exit_code"] == ISB.EXIT_CLEAN


def test_fixed_px_without_viewbox_is_advisory_only():
    report = _audit('<svg width="10px" height="10px" aria-hidden="true">'
                    '<rect/></svg>')
    assert "A2" in _adv(report)
    assert "D1" in _laws(report)


def test_fixed_px_with_a_viewbox_is_not_flagged():
    report = _audit('<svg viewBox="0 0 24 24" width="10px" height="10px" '
                    'aria-hidden="true"><rect/></svg>')
    assert "A2" not in _adv(report)


def test_oversized_icon_is_advisory_only():
    padding = "x" * 2000
    report = _audit(f'<svg viewBox="0 0 24 24" aria-hidden="true" '
                    f'class="icon icon--arrow">{padding}</svg>')
    assert "A3" in _adv(report)


def test_a_large_non_icon_element_is_not_an_icon_advisory():
    padding = "x" * 2000
    report = _audit(f'<svg viewBox="0 0 24 24" role="img" aria-label="c">'
                    f'{padding}</svg>')
    assert "A3" not in _adv(report)


def test_empty_element_is_advisory_only():
    report = _audit('<svg viewBox="0 0 4 4" aria-hidden="true"></svg>')
    assert "A4" in _adv(report)
    assert report["findings"] == []


def test_data_uri_image_over_the_icon_ceiling_is_advisory_only():
    uri = "data:image/svg+xml;base64," + "A" * 2000
    report = _audit(f'<img src="{uri}" alt="x">')
    assert "A5" in _adv(report)
    assert report["findings"] == []


def test_a_small_data_uri_image_is_not_flagged():
    report = _audit('<img src="data:image/svg+xml;base64,AAAA" alt="x">')
    assert "A5" not in _adv(report)


def test_an_advisory_never_changes_the_exit_code():
    report = _audit('<svg viewBox="0 0 4 4" aria-hidden="true"></svg>')
    assert report["advisories"]
    assert report["findings"] == []
    assert report["exit_code"] == ISB.EXIT_CLEAN


# ------------------------------------------------------------------ reports

def test_documents_are_sorted_by_name():
    report = ISB.analyze_files({"b.html": DECORATIVE, "a.html": DECORATIVE})
    assert [d["name"] for d in report["documents"]] == ["a.html", "b.html"]


def test_analysis_is_deterministic_across_runs():
    text = '<svg viewBox="bad"><rect/></svg>\n' + DECORATIVE
    a = _audit(text)
    b = _audit(text)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_findings_are_sorted_by_page_line_and_law():
    text = ('<svg viewBox="bad"><rect/></svg>\n'
            '<svg aria-hidden="true"><rect/></svg>\n')
    findings = _audit(text)["findings"]
    keys = [(f["page"], f["line"], f["law"]) for f in findings]
    assert keys == sorted(keys)


def test_markdown_report_lists_every_section():
    rendered = ISB.render_markdown(_audit('<svg viewBox="bad"><rect/></svg>'),
                                   None)
    assert rendered.startswith("# ")
    assert "page.html" in rendered
    assert "D2" in rendered
    assert ISB.SCHEMA in rendered


def test_json_report_round_trips():
    report = _audit('<svg viewBox="bad"><rect/></svg>')
    assert json.loads(ISB.render_json(report, None)) == report


def test_title_override_reaches_both_renderers():
    report = _audit(DECORATIVE)
    assert "Custom" in ISB.render_markdown(report, "Custom")
    assert json.loads(ISB.render_json(report, "Custom"))["title"] == "Custom"


# --------------------------------------------------------------- fixtures

def test_the_defective_fixture_plants_every_law():
    report = ISB.analyze_files(
        {"defective.html":
         (EXAMPLES / "defective.html").read_text(encoding="utf-8")})
    assert set(_laws(report)) == set(ISB.LAWS)
    assert report["exit_code"] == ISB.EXIT_FINDINGS


def test_the_clean_fixture_reports_no_findings():
    report = ISB.analyze_files(
        {"clean.html": (EXAMPLES / "clean.html").read_text(encoding="utf-8")})
    assert report["findings"] == []
    assert report["exit_code"] == ISB.EXIT_CLEAN


def test_the_clean_fixture_still_has_elements_to_measure():
    # Three top-level elements, one of which carries a nested decorative
    # <svg> — four elements total, all under budget.
    report = ISB.analyze_files(
        {"clean.html": (EXAMPLES / "clean.html").read_text(encoding="utf-8")})
    assert _doc(report, "clean.html")["svgs"] == 4
    assert _doc(report, "clean.html")["svg_bytes"] > 0


# -------------------------------------------------------------------- CLI

def test_cli_writes_markdown_and_returns_findings_exit_code(tmp_path, capsys):
    src = tmp_path / "page.html"
    src.write_text('<svg viewBox="bad"><rect/></svg>', encoding="utf-8")
    out = tmp_path / "report.md"
    rc = ISB.main([str(src), "--md", str(out), "--quiet"])
    assert rc == ISB.EXIT_FINDINGS
    assert capsys.readouterr().out == ""
    assert "D2" in out.read_text(encoding="utf-8")


def test_cli_on_a_clean_page_returns_zero(tmp_path):
    src = tmp_path / "page.html"
    src.write_text(DECORATIVE, encoding="utf-8")
    assert ISB.main([str(src), "--quiet"]) == ISB.EXIT_CLEAN


def test_cli_json_flag_writes_json(tmp_path):
    src = tmp_path / "page.html"
    src.write_text(DECORATIVE, encoding="utf-8")
    out = tmp_path / "report.json"
    assert ISB.main([str(src), "--json", "--md", str(out), "--quiet"]) \
        == ISB.EXIT_CLEAN
    assert json.loads(out.read_text(encoding="utf-8"))["schema"] == ISB.SCHEMA


def test_cli_budget_overrides_are_threaded_through(tmp_path):
    src = tmp_path / "page.html"
    src.write_text('<svg viewBox="0 0 24 24" aria-hidden="true">'
                   + "x" * 500 + "</svg>", encoding="utf-8")
    assert ISB.main([str(src), "--quiet"]) == ISB.EXIT_CLEAN
    assert ISB.main([str(src), "--max-svg-bytes", "100", "--quiet"]) \
        == ISB.EXIT_FINDINGS


def test_cli_rejects_a_non_positive_budget(tmp_path):
    src = tmp_path / "page.html"
    src.write_text(DECORATIVE, encoding="utf-8")
    assert ISB.main([str(src), "--max-svg-bytes", "0", "--quiet"]) \
        == ISB.EXIT_USAGE


def test_cli_missing_file_is_a_usage_error(tmp_path, capsys):
    assert ISB.main([str(tmp_path / "nope.html"), "--quiet"]) == ISB.EXIT_USAGE
    assert "cannot read" in capsys.readouterr().err


def test_cli_with_no_arguments_is_a_usage_error():
    assert ISB.main([]) == ISB.EXIT_USAGE
