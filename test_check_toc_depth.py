#!/usr/bin/env python3
"""test_check_toc_depth.py — pins for tools/check_toc_depth.py.

Loaded by path with importlib, like ``test_estimate_reading_time.py`` and
``test_check_robots_crawl_traps.py``, so the suite runs with no installed
package and no conftest on ``sys.path``.

Pins assert what WCAG 1.3.1 / the axe-core heading-order rule require of an
outline, not what the implementation happens to do. Fixtures are strings and
``tmp_path`` files only: no dogfood path, no live site, no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_toc_depth.py"
EXAMPLES = HERE / "tools" / "toc_depth_examples"


def _load():
    spec = importlib.util.spec_from_file_location("tcd", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


TCD = _load()

CLEAN = "# Title\n\n## Method\n\n### Setup\n\n## Results\n"


def _audit(text, name="draft.md", **kwargs):
    return TCD.analyze_files({name: text}, **kwargs)


def _doc(report, name="draft.md"):
    return [d for d in report["documents"] if d["name"] == name][0]


def _laws(report):
    return sorted({f["law"] for f in report["findings"]})


def _adv(report):
    return sorted({a["advisory"] for a in report["advisories"]})


def _kinds(report):
    return sorted({f["kind"] for f in report["findings"]})


# ------------------------------------------------------------------ contract

def test_schema_and_exit_constants_are_stable():
    assert TCD.SCHEMA == "l3-portfolio/toc-depth/v1"
    assert (TCD.EXIT_CLEAN, TCD.EXIT_USAGE, TCD.EXIT_FINDINGS) == (0, 1, 2)


def test_every_declared_law_and_advisory_is_documented():
    for law in TCD.LAWS:
        assert law in TCD.__doc__
    for advisory in TCD.ADVISORIES:
        assert advisory in TCD.__doc__


def test_a_clean_outline_reports_nothing():
    report = _audit(CLEAN)
    assert report["findings"] == []
    assert report["exit_code"] == TCD.EXIT_CLEAN


# ---------------------------------------------------------------- extraction

def test_atx_levels_are_read():
    text = "# a\n\n## b\n\n### c\n\n#### d\n"
    headings = TCD.extract_headings(text)
    assert [h["level"] for h in headings] == [1, 2, 3, 4]


def test_setext_headings_are_read():
    headings = TCD.extract_headings("Title\n=====\n\nSection\n-------\n")
    assert [(h["level"], h["title"]) for h in headings] == [(1, "Title"),
                                                           (2, "Section")]


def test_headings_inside_a_fenced_block_are_not_headings():
    text = "# Real\n\n```bash\n# not a heading\necho hi\n```\n\n## Also real\n"
    headings = TCD.extract_headings(text)
    assert [h["title"] for h in headings] == ["Real", "Also real"]


def test_headings_inside_a_tilde_fence_are_not_headings():
    text = "# Real\n\n~~~\n# not a heading\n~~~\n"
    assert len(TCD.extract_headings(text)) == 1


def test_front_matter_is_not_headings():
    text = "---\ntitle: Draft\n# not a heading\n---\n\n# Real\n"
    headings = TCD.extract_headings(text)
    assert [h["title"] for h in headings] == ["Real"]


def test_closing_atx_hashes_are_stripped_from_the_title():
    # CommonMark: a closing sequence of #s after the title is decoration.
    headings = TCD.extract_headings("## Results ##\n")
    assert headings[0]["title"] == "Results"
    assert headings[0]["level"] == 2


def test_a_bare_hash_line_is_an_empty_heading_not_a_title():
    headings = TCD.extract_headings("#\n")
    assert headings[0]["title"] == ""


def test_seven_hashes_is_not_a_heading():
    # ATX stops at six; "#######" is paragraph text.
    assert TCD.extract_headings("####### nope\n") == []


def test_a_hash_without_space_in_the_middle_of_prose_is_not_a_heading():
    assert TCD.extract_headings("the issue #12 was fixed\n") == []


# ------------------------------------------------------------ rendered title

def test_inline_markup_is_reduced_to_visible_text():
    assert TCD.render_title("**Bold** and _em_ and `code`") == "Bold and em and code"


def test_link_title_keeps_its_text_not_its_url():
    assert TCD.render_title("See [the note](https://example.com/a)") == \
        "See the note"


def test_image_alt_text_survives_into_the_title():
    assert TCD.render_title("Chart ![p95 curve](c.svg)") == "Chart p95 curve"


def test_html_in_a_title_is_dropped():
    assert TCD.render_title("Results <span class=\"x\">now</span>") == \
        "Results now"


def test_whitespace_runs_collapse():
    assert TCD.render_title("  a   b  ") == "a b"


def test_normalize_is_case_and_whitespace_insensitive():
    assert TCD.normalize("  Results   Table ") == TCD.normalize("results table")


# ----------------------------------------------------------------- D1 / D3

def test_skipped_level_is_a_law():
    report = _audit("# Title\n\n### Deep\n")
    assert "D1" in _laws(report)
    assert "heading_level_skipped" in _kinds(report)
    assert report["exit_code"] == TCD.EXIT_FINDINGS


def test_a_rise_is_legal():
    report = _audit("# Title\n\n## A\n\n### B\n\n## C\n")
    assert "D1" not in _laws(report)


def test_a_same_level_step_is_legal():
    report = _audit("# Title\n\n## A\n\n## B\n")
    assert "D1" not in _laws(report)


def test_a_one_level_step_is_legal():
    report = _audit("# Title\n\n## A\n\n### B\n")
    assert "D1" not in _laws(report)


def test_skip_is_judged_against_the_previous_heading_not_the_root():
    # h2 -> h4 is a skip even though h4 is only 3 below the h1.
    report = _audit("# Title\n\n## A\n\n#### D\n")
    assert "D1" in _laws(report)


def test_missing_h1_is_a_law():
    report = _audit("## Method\n\n### Setup\n")
    assert "D3" in _laws(report)
    assert report["exit_code"] == TCD.EXIT_FINDINGS


def test_a_document_with_no_headings_is_missing_its_h1():
    report = _audit("just prose\n")
    assert _laws(report) == ["D3"]


def test_skip_law_defers_to_h1_missing_without_double_flagging():
    # With no h1 the outline root is unresolvable, so D1 must not also fire.
    report = _audit("## A\n\n#### D\n")
    assert "D1" not in _laws(report)
    assert "D3" in _laws(report)


# ---------------------------------------------------------------------- D2

def test_duplicate_title_is_a_law():
    report = _audit("# Title\n\n## Results\n\n## Method\n\n## Results\n")
    assert "D2" in _laws(report)
    assert "duplicate_title" in _kinds(report)


def test_duplicate_detection_ignores_case():
    report = _audit("# Title\n\n## Results\n\n## results\n")
    assert "D2" in _laws(report)


def test_duplicate_detection_ignores_whitespace_runs():
    report = _audit("# Title\n\n## Results Table\n\n## Results   Table\n")
    assert "D2" in _laws(report)


def test_duplicate_detection_uses_rendered_text():
    # Different markup, same visible title: still a collision.
    report = _audit("# Title\n\n## **Results**\n\n## Results\n")
    assert "D2" in _laws(report)


def test_distinct_titles_are_not_duplicates():
    report = _audit(CLEAN)
    assert "D2" not in _laws(report)


def test_the_duplicate_detail_names_the_first_line():
    report = _audit("# Title\n\n## Results\n\n## Results\n")
    detail = [f for f in report["findings"] if f["law"] == "D2"][0]["detail"]
    assert "line 3" in detail


def test_an_empty_heading_is_not_a_duplicate():
    report = _audit("# Title\n\n##\n\n##\n")
    assert "D2" not in _laws(report)
    assert "D5" in _laws(report)


# ----------------------------------------------------------------- D4 / D5

def test_multiple_h1_is_a_law():
    report = _audit("# One\n\n## A\n\n# Two\n")
    assert "D4" in _laws(report)
    assert "h1_multiple" in _kinds(report)


def test_empty_heading_is_a_law():
    report = _audit("# Title\n\n##\n")
    assert "D5" in _laws(report)
    assert "empty_heading" in _kinds(report)


def test_empty_heading_still_occupies_a_toc_row():
    report = _audit("# Title\n\n##\n")
    assert _doc(report)["headings"] == 2


# ---------------------------------------------------------------------- D6

def test_heading_deeper_than_max_depth_is_a_law():
    report = _audit("# Title\n\n## A\n\n### B\n\n#### C\n")
    assert "D6" in _laws(report)
    assert "toc_depth_exceeded" in _kinds(report)


def test_max_depth_override_moves_the_boundary():
    text = "# Title\n\n## A\n\n### B\n\n#### C\n"
    assert "D6" in _audit(text, max_depth=4)["findings"] or \
        "D6" not in _laws(_audit(text, max_depth=4))
    assert "D6" not in _laws(_audit(text, max_depth=4))


def test_the_default_depth_is_three():
    assert TCD.DEFAULT_MAX_DEPTH == 3


def test_the_outline_stops_at_max_depth():
    headings = TCD.extract_headings("# T\n\n## A\n\n### B\n\n#### C\n")
    outline = TCD.render_outline(headings, 3)
    assert outline == ["- T", "  - A", "    - B"]
    assert not any("C" in row for row in outline)


# --------------------------------------------------------------- advisories

def test_long_title_is_advisory_only():
    long = "x" * 80
    report = _audit(f"# Title\n\n## {long}\n")
    assert "A1" in _adv(report)
    assert report["exit_code"] == TCD.EXIT_CLEAN


def test_trailing_punctuation_is_advisory_only():
    report = _audit("# Title\n\n## Method:\n")
    assert "A2" in _adv(report)
    assert report["exit_code"] == TCD.EXIT_CLEAN


def test_inconsistent_case_is_advisory_only():
    report = _audit("# Title\n\n## The Method Section\n\n## results\n")
    assert "A3" in _adv(report)
    assert report["findings"] == []


def test_consistent_title_case_raises_no_case_advisory():
    report = _audit("# The Title\n\n## The Method\n\n## The Results\n")
    assert "A3" not in _adv(report)


def test_flat_outline_is_advisory_only():
    report = _audit("# One\n\n# Two\n")
    assert "A4" in _adv(report)


def test_an_advisory_never_changes_the_exit_code():
    report = _audit("# Title\n\n## Method:\n\n## " + "y" * 80 + "\n")
    assert report["advisories"]
    assert report["findings"] == []
    assert report["exit_code"] == TCD.EXIT_CLEAN


# -------------------------------------------------------------------- reports

def test_documents_are_sorted_by_name():
    report = TCD.analyze_files({"b.md": CLEAN, "a.md": CLEAN})
    assert [d["name"] for d in report["documents"]] == ["a.md", "b.md"]


def test_analysis_is_deterministic_across_runs():
    text = "# T\n\n### Skip\n\n## Dup\n\n## Dup\n"
    a = _audit(text)
    b = _audit(text)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_findings_are_sorted_by_file_law_and_line():
    text = "# One\n\n# Two\n\n## Dup\n\n## Dup\n\n#### Deep\n"
    findings = _audit(text)["findings"]
    keys = [(f["file"], f["law"], f["line"]) for f in findings]
    assert keys == sorted(keys)


def test_markdown_report_lists_every_document_and_law():
    rendered = TCD.render_markdown(_audit("# T\n\n### Skip\n"), None)
    assert rendered.startswith("# ")
    assert "draft.md" in rendered
    assert "D1" in rendered
    assert TCD.SCHEMA in rendered


def test_json_report_round_trips():
    report = _audit("# T\n\n### Skip\n")
    assert json.loads(TCD.render_json(report, None)) == report


def test_title_override_reaches_both_renderers():
    report = _audit(CLEAN)
    assert "Custom" in TCD.render_markdown(report, "Custom")
    assert json.loads(TCD.render_json(report, "Custom"))["title"] == "Custom"


def test_example_fixtures_report_every_law_they_plant():
    documents = {p.name: p.read_text(encoding="utf-8")
                 for p in sorted(EXAMPLES.glob("*.md"))}
    assert len(documents) == 3
    report = TCD.analyze_files(documents)
    assert set(_laws(report)) == set(TCD.LAWS)
    assert report["exit_code"] == TCD.EXIT_FINDINGS


def test_the_defective_fixture_plants_every_law_but_d3():
    # D3 needs an absent h1, which the defective fixture deliberately has.
    report = TCD.analyze_files(
        {"defective.md": (EXAMPLES / "defective.md").read_text(encoding="utf-8")})
    assert set(_laws(report)) == set(TCD.LAWS) - {"D3"}


def test_the_no_h1_fixture_reports_d3_and_defers_d1():
    report = TCD.analyze_files(
        {"no_h1.md": (EXAMPLES / "no_h1.md").read_text(encoding="utf-8")})
    assert _laws(report) == ["D3"]


def test_the_clean_fixture_reports_nothing():
    report = TCD.analyze_files(
        {"clean.md": (EXAMPLES / "clean.md").read_text(encoding="utf-8")})
    assert report["findings"] == []
    assert report["exit_code"] == TCD.EXIT_CLEAN


# ----------------------------------------------------------------------- CLI

def test_cli_writes_markdown_and_returns_findings_exit_code(tmp_path, capsys):
    src = tmp_path / "draft.md"
    src.write_text("# T\n\n### Skip\n", encoding="utf-8")
    out = tmp_path / "report.md"
    rc = TCD.main([str(src), "--out", str(out), "--quiet"])
    assert rc == TCD.EXIT_FINDINGS
    assert capsys.readouterr().out == ""
    assert "D1" in out.read_text(encoding="utf-8")


def test_cli_on_a_clean_draft_returns_zero(tmp_path):
    src = tmp_path / "draft.md"
    src.write_text(CLEAN, encoding="utf-8")
    assert TCD.main([str(src), "--quiet"]) == TCD.EXIT_CLEAN


def test_cli_json_flag_writes_json(tmp_path):
    src = tmp_path / "draft.md"
    src.write_text(CLEAN, encoding="utf-8")
    out = tmp_path / "report.json"
    assert TCD.main([str(src), "--json", "--out", str(out), "--quiet"]) \
        == TCD.EXIT_CLEAN
    assert json.loads(out.read_text(encoding="utf-8"))["schema"] == TCD.SCHEMA


def test_cli_max_depth_is_threaded_through(tmp_path):
    src = tmp_path / "draft.md"
    src.write_text("# T\n\n## A\n\n### B\n\n#### C\n", encoding="utf-8")
    assert TCD.main([str(src), "--quiet"]) == TCD.EXIT_FINDINGS
    assert TCD.main([str(src), "--max-depth", "4", "--quiet"]) == TCD.EXIT_CLEAN


def test_cli_rejects_a_non_positive_max_depth(tmp_path):
    src = tmp_path / "draft.md"
    src.write_text(CLEAN, encoding="utf-8")
    assert TCD.main([str(src), "--max-depth", "0", "--quiet"]) == TCD.EXIT_USAGE


def test_cli_missing_file_is_a_usage_error(tmp_path, capsys):
    assert TCD.main([str(tmp_path / "nope.md"), "--quiet"]) == TCD.EXIT_USAGE
    assert "cannot read" in capsys.readouterr().err


def test_cli_with_no_arguments_is_a_usage_error():
    assert TCD.main([]) == TCD.EXIT_USAGE
