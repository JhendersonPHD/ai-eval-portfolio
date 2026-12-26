#!/usr/bin/env python3
"""Behavioural tests for portfolio_heading_lvl_cli (W382, mm4_ci_portfolio).

Two obligations beyond "the code runs":

1. THE OWNERSHIP BOUNDARY IS THE PRODUCT. The directive asked for skipped
   heading levels and duplicate H1 tags; four shipped tools already own both
   (W177, W368, W121, W346/W348). This tool's value is that it does NOT
   re-report them, so every one of those laws has a test asserting silence.
   If someone later "helpfully" adds a level-skip law here, these fail.

2. SILENT TRUNCATION IS THE FAILURE MODE THAT ACTUALLY HAPPENED. During
   development a lost ``__init__`` attribute raised inside ``handle_data``,
   the old ``except Exception: pass`` swallowed it, and 140 of 147 pages
   parsed only as far as their first text node while ``pages_readable`` still
   read 147. The regression tests below pin the census against a truncated
   parse, and ``test_parse_page_propagates_unexpected_exceptions`` pins that
   the blanket catch is gone for good.

Fixtures are inline strings written through ``tmp_path`` only.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import portfolio_heading_lvl_cli as hn  # noqa: E402

TOOL = Path(__file__).resolve().parent / "portfolio_heading_lvl_cli.py"


def laws(rows):
    return [r["law"] for r in rows]


def doc(body: str, title: str = "") -> str:
    head = f"<title>{title}</title>" if title else ""
    return f"<!doctype html><html><head>{head}</head><body>{body}</body></html>"


# --------------------------------------------------------------------------
# F1 — same text, same level, same page, both in the a11y tree
# --------------------------------------------------------------------------

def test_same_level_duplicate_text_is_a_finding():
    page = ("<h1>Overview</h1>\n<h2>Results</h2>\n<h2>Results</h2>")
    report = hn.audit_text("p.html", page)
    assert laws(report["findings"]) == ["F1"]
    row = report["findings"][0]
    assert row["law"] == "F1"
    assert row["file"] == "p.html"
    assert "Results" in row["detail"]
    # The finding points at the SECOND copy, not the first.
    assert row["line"] == 3
    assert report["census"]["duplicate_text_groups"] == 1
    assert hn.compute_rc(report) == 1


def test_three_same_level_copies_report_two_findings():
    page = doc("<h2>Step</h2><h2>Step</h2><h2>Step</h2>")
    report = hn.audit_text("p.html", page)
    assert laws(report["findings"]) == ["F1", "F1"]


def test_duplicate_matching_is_case_and_whitespace_insensitive():
    page = doc("<h2>Release   Notes</h2><h2>release notes</h2>")
    assert laws(hn.audit_text("p.html", page)["findings"]) == ["F1"]


def test_character_references_resolve_before_comparison():
    # &amp; and &eacute; must not make two identical headings look different.
    page = doc("<h2>Caf&eacute; &amp; Bar</h2><h2>Café & Bar</h2>")
    assert laws(hn.audit_text("p.html", page)["findings"]) == ["F1"]


def test_zero_width_characters_do_not_split_a_duplicate_pair():
    page = doc("<h2>Results</h2><h2>Results</h2>")
    assert laws(hn.audit_text("p.html", page)["findings"]) == ["F1"]


def test_identical_text_on_different_pages_is_not_a_finding(tmp_path):
    # The defect is ambiguity WITHIN one announced outline.
    (tmp_path / "a.html").write_text(doc("<h2>Summary</h2>"), encoding="utf-8")
    (tmp_path / "b.html").write_text(doc("<h2>Summary</h2>"), encoding="utf-8")
    report = hn.audit_paths([str(tmp_path)])
    assert report["findings"] == []
    assert report["pages_readable"] == 2


def test_img_alt_contributes_to_the_heading_name():
    # The accessible name resolves to the alt, so it is part of the text.
    page = doc('<h2><img alt="Alpha"> Beta</h2><h2>alpha beta</h2>')
    assert laws(hn.audit_text("p.html", page)["findings"]) == ["F1"]


def test_decorative_img_alt_names_nothing():
    # alt="" is decorative: the two headings must still compare equal.
    page = doc('<h2><img alt="">Beta</h2><h2>Beta</h2>')
    assert laws(hn.audit_text("p.html", page)["findings"]) == ["F1"]


# --------------------------------------------------------------------------
# F1 escape hatches — B1 / B3 / B4
# --------------------------------------------------------------------------

def test_same_text_at_different_levels_is_an_advisory_not_a_finding():
    page = doc("<h1>Findings</h1><h2>Findings</h2>")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert laws(report["advisories"]) == ["B1"]
    assert hn.compute_rc(report) == 0


def test_one_visible_plus_one_hidden_copy_is_clean():
    page = doc("<h2>Panel</h2><div hidden><h2>Panel</h2></div>")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert laws(report["advisories"]) == ["B3"]
    assert report["census"]["headings_hidden"] == 1


def test_two_visible_plus_one_hidden_copy_is_still_a_finding():
    # The hidden member neither creates nor excuses the ambiguity.
    page = doc("<h2>Panel</h2><div hidden><h2>Panel</h2></div><h2>Panel</h2>")
    report = hn.audit_text("p.html", page)
    assert laws(report["findings"]) == ["F1"]
    assert laws(report["advisories"]) == ["B3"]


def test_aria_hidden_and_display_none_also_remove_a_member():
    for marker in ('aria-hidden="true"', 'style="display: none"'):
        page = doc(f"<h2>Panel</h2><div {marker}><h2>Panel</h2></div>")
        report = hn.audit_text("p.html", page)
        assert report["findings"] == [], marker
        assert laws(report["advisories"]) == ["B3"], marker


def test_hidden_false_is_not_hidden():
    # The boolean attribute is only "hidden" when not explicitly false.
    page = doc('<h2>Panel</h2><div hidden="false"><h2>Panel</h2></div>')
    assert laws(hn.audit_text("p.html", page)["findings"]) == ["F1"]


def test_hidden_state_is_scoped_to_the_subtree():
    # The parser keeps an element stack instead of a counter, so the hidden
    # attribute stops at </div>: only the first heading is hidden, and with a
    # single visible copy the pair is clean (B3), not a finding.
    page = doc("<div hidden><h2>A</h2></div><h2>A</h2>")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert laws(report["advisories"]) == ["B3"]
    assert report["census"]["headings_hidden"] == 1
    assert report["census"]["headings_total"] == 2


def test_differing_ids_soften_a_finding_to_an_advisory():
    page = doc('<h2 id="a">Panel</h2><h2 id="b">Panel</h2>')
    report = hn.audit_text("p.html", page)
    assert laws(report["findings"]) == ["F1"]
    assert "B4" in laws(report["advisories"])


def test_matching_ids_do_not_emit_b4():
    page = doc('<h2 id="a">Panel</h2><h2 id="a">Panel</h2>')
    assert "B4" not in laws(hn.audit_text("p.html", page)["advisories"])


# --------------------------------------------------------------------------
# F2 / B2 — document title vs first h1
# --------------------------------------------------------------------------

def test_title_sharing_no_token_with_h1_is_a_finding():
    page = doc("<h1>Latency Budget</h1>", title="Quarterly Revenue Deck")
    report = hn.audit_text("p.html", page)
    assert laws(report["findings"]) == ["F2"]
    assert report["census"]["title_h1_compared"] == 1


def test_title_sharing_one_token_with_h1_is_not_a_finding():
    # One shared token of three h1 tokens: disagreement is off the table
    # (F2 needs ZERO overlap) but coverage is under --partial, so B2 speaks.
    page = doc("<h1>Latency Budget Report</h1>", title="Latency Overview")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert laws(report["advisories"]) == ["B2"]


def test_title_covering_half_the_h1_tokens_is_silent():
    page = doc("<h1>Latency Budget Report</h1>", title="Latency Budget Notes")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert report["advisories"] == []


def test_partial_title_coverage_is_an_advisory():
    # 1 of 4 h1 tokens: some overlap, under the 0.5 threshold.
    page = doc("<h1>Alpha Beta Gamma Delta</h1>", title="Alpha Notes")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert laws(report["advisories"]) == ["B2"]


def test_partial_threshold_is_configurable():
    page = doc("<h1>Alpha Beta Gamma Delta</h1>", title="Alpha Notes")
    assert laws(hn.audit_text("p.html", page, partial=0.2)["advisories"]) == []
    assert laws(hn.audit_text("p.html", page, partial=0.9)["advisories"]) == ["B2"]


def test_inflected_forms_count_as_a_shared_token():
    # "harnesses" vs "harness" is one word. Exact-set matching calls this
    # disjoint and invents an F2 on a page whose title is fine.
    page = doc("<h1>AI Evaluation Harnesses</h1>",
               title="Reproduction Guide — Re-Run Every Harness")
    assert hn.audit_text("p.html", page)["findings"] == []


def test_both_surface_form_and_stem_are_emitted():
    assert {"harness", "harnesses"} <= hn.tokens("harnesses")
    assert hn.lemma("running") == "run"


def test_unrelated_words_are_not_merged():
    # No prefix matching: one token must not swallow another and suppress an
    # F2 on a genuinely disjoint page.
    assert hn.tokens("only") & hn.tokens("one") == frozenset()
    assert hn.tokens("reproduce") & hn.tokens("reproduction") == frozenset()


def test_stopwords_and_short_tokens_do_not_create_false_disjointness():
    # "the" and "of" alone must not be what the title and h1 have in common,
    # and their absence must not read as disagreement either.
    page = doc("<h1>The Art of the Deal</h1>", title="The Art of the Deal")
    assert hn.audit_text("p.html", page)["findings"] == []


def test_title_compares_against_the_first_h1_only():
    page = doc("<h1>Latency Budget</h1><h1>Quarterly Revenue</h1>",
               title="Quarterly Revenue Deck")
    report = hn.audit_text("p.html", page)
    # First h1 disagrees; the second would agree. Judgement uses the first.
    assert laws(report["findings"]) == ["F2"]


def test_svg_title_is_not_the_document_title():
    # An SVG <title> is that graphic's accessible name. Counting it would
    # compare a chart caption against the page heading.
    page = ("<html><head><title>Latency Budget</title></head><body>"
            "<h1>Latency Budget</h1>"
            "<svg><title>Quarterly Revenue</title></svg></body></html>")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert report["census"]["title_elements"] == 1


def test_missing_title_is_counted_but_never_a_finding():
    # A missing <title> belongs to no law here; it must not be invented.
    page = doc("<h1>Latency Budget</h1>")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert report["advisories"] == []
    assert report["census"]["title_h1_compared"] == 0


def test_empty_title_is_counted_but_never_a_finding():
    # doc() omits the element entirely for an empty title, so write it out:
    # a present-but-empty <title> is what title_empty counts.
    page = ("<html><head><title></title></head><body>"
            "<h1>Latency Budget</h1></body></html>")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert report["advisories"] == []
    assert report["census"]["title_elements"] == 1
    assert report["census"]["title_empty"] == 1
    assert report["census"]["title_h1_compared"] == 0


def test_no_h1_means_no_title_comparison():
    report = hn.audit_text("p.html", doc("<h2>Latency Budget</h2>",
                                         title="Quarterly Revenue"))
    assert report["findings"] == []
    assert report["census"]["title_h1_compared"] == 0


def test_empty_h1_is_not_compared():
    report = hn.audit_text("p.html", doc("<h1></h1><h1>Latency Budget</h1>",
                                         title="Quarterly Revenue"))
    # The first h1 has no text, so the first NAMED h1 is the second one.
    assert laws(report["findings"]) == ["F2"]
    assert report["census"]["headings_empty"] == 1


# --------------------------------------------------------------------------
# Ownership boundary — laws owned by W177 / W368 / W121 / W346 / W341
# --------------------------------------------------------------------------

@pytest.mark.parametrize("body", [
    "<h1>A</h1><h3>B</h3>",                          # level skip 1 -> 3
    "<h2>A</h2><h4>B</h4><h6>C</h6>",                # repeated skips
    "<h2>A</h2><h1>B</h1>",                          # h1 after h2
    "<h2>A</h2><h3>B</h3><h5>C</h5>",                # skip at depth
])
def test_skipped_heading_levels_are_never_reported(body):
    report = hn.audit_text("p.html", doc(body, title="A"))
    assert report["findings"] == []
    assert report["advisories"] == []


def test_missing_h1_is_never_reported():
    report = hn.audit_text("p.html", doc("<h2>A</h2><h2>B</h2>", title="A"))
    assert report["findings"] == []
    assert report["advisories"] == []


def test_multiple_h1_elements_are_never_reported():
    # W121 E2 owns element COUNT. Two h1s with distinct text are fine here.
    page = doc("<h1>Alpha</h1><h1>Beta</h1>", title="Alpha")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert report["census"]["h1_count"] == 2


def test_duplicate_h1_text_is_still_reported_as_f1():
    # The directive's "duplicate H1 tags" lands on F1 only when the NAMES
    # collide; the count itself stays W121's.
    page = doc("<h1>Alpha</h1><h1>Alpha</h1>", title="Alpha")
    report = hn.audit_text("p.html", page)
    assert laws(report["findings"]) == ["F1"]


def test_empty_headings_are_never_a_finding():
    report = hn.audit_text("p.html", doc("<h1></h1><h2>   </h2>", title="A"))
    assert report["findings"] == []
    assert report["census"]["headings_empty"] == 2


def test_duplicate_ids_on_distinct_text_are_never_a_finding():
    # W341 owns anchor collisions.
    page = doc('<h2 id="x">Alpha</h2><h2 id="x">Beta</h2>', title="Alpha")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert report["advisories"] == []


def test_aria_level_mismatch_is_never_a_finding():
    # W118 owns aria-level vs tag mismatch.
    page = doc('<h2 aria-level="4">Alpha</h2>', title="Alpha")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert report["census"]["headings_total"] == 1


# --------------------------------------------------------------------------
# Inert subtrees — not part of the announced outline
# --------------------------------------------------------------------------

@pytest.mark.parametrize("wrapper", ["script", "style", "template", "svg",
                                     "noscript"])
def test_headings_in_inert_subtrees_are_ignored(wrapper):
    page = doc(f"<h2>Panel</h2><{wrapper}><h2>Panel</h2></{wrapper}>")
    report = hn.audit_text("p.html", page)
    assert report["findings"] == []
    assert report["advisories"] == []
    assert report["census"]["headings_total"] == 1


def test_comment_containing_a_heading_is_not_parsed():
    page = doc("<h2>Panel</h2><!-- <h2>Panel</h2> -->")
    assert hn.audit_text("p.html", page)["census"]["headings_total"] == 1


def test_nested_heading_flushes_the_outer_one():
    # <h2>a<h2>b</h2> is two headings, and both are named.
    headings, _, _, _ = hn.parse_page("p.html", "<h2>a<h2>b</h2>")
    assert [(h.level, h.text) for h in headings] == [(2, "a"), (2, "b")]


def test_unclosed_heading_at_eof_is_still_judged():
    headings, _, _, _ = hn.parse_page("p.html", "<h2>Alpha")
    assert [(h.level, h.text) for h in headings] == [(2, "Alpha")]


def test_stray_end_tag_does_not_corrupt_later_headings():
    page = doc("</div><h2>A</h2><h2>A</h2>")
    assert laws(hn.audit_text("p.html", page)["findings"]) == ["F1"]


# --------------------------------------------------------------------------
# Truncation regression — the bug that hid for a whole run
# --------------------------------------------------------------------------

def test_parse_page_propagates_unexpected_exceptions(monkeypatch):
    # A blanket except around feed() would turn a module bug into a silently
    # truncated page. Only malformed-markup errors may be absorbed.
    def boom(self, data):
        raise AttributeError("simulated module defect")

    monkeypatch.setattr(hn._Outline, "feed", boom)
    with pytest.raises(AttributeError):
        hn.parse_page("p.html", "<h1>A</h1>")


def test_malformed_declarations_do_not_abort_the_parse():
    # html.parser recovers from all of these, so the absorb path must leave a
    # complete page rather than a truncated one.
    for page in ("<!bad decl><h1>T</h1>",
                 "<![if !IE]><h1>T</h1>",
                 "<!--><!--><h1>T</h1>",
                 "<?php ?><h1>T</h1>"):
        headings, _title, _te, abort = hn.parse_page("p.html", page)
        assert [h.text for h in headings] == ["T"], page
        assert abort == "", page
        assert hn.audit_text("p.html", page)["census"]["pages_parse_aborted"] == 0


def test_every_text_node_reaches_the_heading_name():
    # The truncation bug dropped all text after the first text node. Text is
    # concatenated the way DOM textContent does it — no separator invented at
    # element boundaries, which keeps <h2>Release</h2> and
    # <h2>Rel<b>eas</b>e</h2> equal instead of spuriously distinct.
    headings, _, _, _ = hn.parse_page(
        "p.html", "<h2>one<span>two</span>three<b>four</b></h2>")
    assert [h.text for h in headings] == ["onetwothreefour"]


def test_inline_markup_inside_a_heading_does_not_split_a_duplicate_pair():
    page = doc("<h2>Release</h2><h2>Rel<b>eas</b>e</h2>")
    assert laws(hn.audit_text("p.html", page)["findings"]) == ["F1"]


def test_clean_page_reports_no_aborts():
    report = hn.audit_text("p.html", doc("<h1>A</h1>", title="A"))
    assert report["census"]["pages_parse_aborted"] == 0


# --------------------------------------------------------------------------
# Collection, merge, rc
# --------------------------------------------------------------------------

def test_audit_paths_aggregates_census_across_pages(tmp_path):
    (tmp_path / "a.html").write_text(doc("<h1>A</h1><h2>B</h2><h2>B</h2>",
                                         title="A"), encoding="utf-8")
    (tmp_path / "b.html").write_text(doc("<h1>C</h1>", title="C"),
                                     encoding="utf-8")
    report = hn.audit_paths([str(tmp_path)])
    assert report["pages_collected"] == 2
    assert report["pages_readable"] == 2
    assert report["census"]["headings_total"] == 4
    assert report["census"]["h1_count"] == 2
    assert laws(report["findings"]) == ["F1"]


def test_findings_are_sorted_by_file_then_line(tmp_path):
    (tmp_path / "b.html").write_text(doc("<h2>X</h2><h2>X</h2>"),
                                     encoding="utf-8")
    (tmp_path / "a.html").write_text(doc("<h2>Y</h2><h2>Y</h2>"),
                                     encoding="utf-8")
    report = hn.audit_paths([str(tmp_path)])
    files = [r["file"] for r in report["findings"]]
    assert files == sorted(files)
    assert files[0].endswith("a.html")


def test_missing_path_is_an_input_error_and_rc_2():
    report = hn.audit_paths(["/nonexistent/w382"])
    assert report["input_errors"]
    assert report["pages_readable"] == 0
    assert hn.compute_rc(report) == 2


def test_empty_directory_is_an_input_error_and_rc_2(tmp_path):
    report = hn.audit_paths([str(tmp_path)])
    assert report["input_errors"]
    assert hn.compute_rc(report) == 2


def test_exclude_glob_skips_a_directory(tmp_path):
    (tmp_path / "keep.html").write_text(doc("<h2>X</h2><h2>X</h2>"),
                                        encoding="utf-8")
    skip = tmp_path / "vendor"
    skip.mkdir()
    (skip / "bad.html").write_text(doc("<h2>Y</h2><h2>Y</h2>"),
                                   encoding="utf-8")
    report = hn.audit_paths([str(tmp_path)], excludes=["vendor"])
    assert report["pages_collected"] == 1
    assert laws(report["findings"]) == ["F1"]
    assert all("vendor" not in r["file"] for r in report["findings"])


def test_explicit_file_argument_is_collected(tmp_path):
    page = tmp_path / "one.htm"
    page.write_text(doc("<h2>X</h2><h2>X</h2>"), encoding="utf-8")
    report = hn.audit_paths([str(page)])
    assert report["pages_collected"] == 1
    assert laws(report["findings"]) == ["F1"]


def test_unreadable_file_is_reported_not_fatal(tmp_path, monkeypatch):
    page = tmp_path / "one.html"
    page.write_text(doc("<h2>X</h2>"), encoding="utf-8")

    def deny(self, *a, **k):
        raise OSError(13, "Permission denied")

    monkeypatch.setattr(Path, "read_text", deny)
    report = hn.audit_paths([str(tmp_path)])
    assert report["pages_readable"] == 0
    assert any("unreadable" in e for e in report["input_errors"])
    assert hn.compute_rc(report) == 2


def test_advisories_are_rc_neutral_unless_strict():
    page = doc("<h1>Findings</h1><h2>Findings</h2>")
    report = hn.audit_text("p.html", page)
    assert report["advisories"]
    assert hn.compute_rc(report) == 0
    assert hn.compute_rc(report, strict_advisories=True) == 1


def test_findings_outrank_advisories_for_rc():
    page = doc("<h2>X</h2><h2>X</h2><h1>Y</h1><h2>Y</h2>", title="Zeta")
    report = hn.audit_text("p.html", page)
    assert report["findings"] and report["advisories"]
    assert hn.compute_rc(report) == 1


def test_report_is_json_serialisable_and_schema_stamped():
    report = hn.audit_text("p.html", doc("<h1>A</h1>", title="A"))
    blob = json.loads(json.dumps(report))
    assert blob["schema"] == hn.SCHEMA
    assert blob["tool"] == "portfolio_heading_lvl_cli"
    assert blob["version"] == hn.VERSION
    assert set(blob["law_counts"]) == set(hn.LAW_ORDER)


def test_law_tables_cover_law_order():
    assert set(hn.LAWS) | set(hn.ADVISORIES) == set(hn.LAW_ORDER)
    assert not set(hn.LAWS) & set(hn.ADVISORIES)
    assert set(hn.LAWS) == {"F1", "F2"}


def test_report_contains_no_clock_field():
    # Determinism: a timestamp would make the wave's output unreproducible.
    blob = json.dumps(hn.audit_text("p.html", doc("<h1>A</h1>", title="A")))
    for banned in ("generated_at", "timestamp", "2026-12-26"):
        assert banned not in blob


def test_audit_is_deterministic():
    page = doc("<h2>X</h2><h2>X</h2><h1>Y</h1><h2>Y</h2>", title="Zeta")
    assert json.dumps(hn.audit_text("p.html", page), sort_keys=True) == \
        json.dumps(hn.audit_text("p.html", page), sort_keys=True)


# --------------------------------------------------------------------------
# CLI surface
# --------------------------------------------------------------------------

def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def test_cli_version():
    proc = run("--version")
    assert proc.returncode == 0
    assert proc.stdout.strip() == hn.VERSION


def test_cli_json_out_and_exit_code(tmp_path):
    page = tmp_path / "one.html"
    page.write_text(doc("<h2>X</h2><h2>X</h2>"), encoding="utf-8")
    out = tmp_path / "report.json"
    proc = run(str(page), "--format", "json", "--out", str(out), "--quiet")
    assert proc.returncode == 1
    report = json.loads(out.read_text(encoding="utf-8"))
    assert laws(report["findings"]) == ["F1"]


def test_cli_clean_page_exits_zero(tmp_path):
    page = tmp_path / "one.html"
    page.write_text(doc("<h1>A</h1>", title="A"), encoding="utf-8")
    assert run(str(page), "--quiet").returncode == 0


def test_cli_missing_path_exits_two():
    assert run("/nonexistent/w382", "--quiet").returncode == 2


def test_cli_strict_advisories_turns_advisory_into_failure(tmp_path):
    page = tmp_path / "one.html"
    page.write_text(doc("<h1>Findings</h1><h2>Findings</h2>"), encoding="utf-8")
    assert run(str(page), "--quiet").returncode == 0
    assert run(str(page), "--quiet", "--strict-advisories").returncode == 1


def test_cli_markdown_names_the_verdict_and_census(tmp_path):
    page = tmp_path / "one.html"
    page.write_text(doc("<h2>X</h2><h2>X</h2>"), encoding="utf-8")
    proc = run(str(page))
    assert "FAIL" in proc.stdout
    assert "headings_total" in proc.stdout
    assert "`F1`" in proc.stdout


def test_cli_summary_goes_to_stderr_so_stdout_stays_parseable(tmp_path):
    page = tmp_path / "one.html"
    page.write_text(doc("<h2>X</h2><h2>X</h2>"), encoding="utf-8")
    out = tmp_path / "r.json"
    proc = run(str(page), "--format", "json", "--out", str(out))
    assert proc.stdout == ""
    assert "heading-names:" in proc.stderr
    json.loads(out.read_text(encoding="utf-8"))


def test_cli_min_token_changes_tokenisation(tmp_path):
    # "api" is a content token at the default length 3, so title and h1 share
    # it (advisory only, rc 0). At --min-token 4 it stops counting, the token
    # sets become disjoint, and the same page is an F2 (rc 1).
    page = tmp_path / "one.html"
    page.write_text(doc("<h1>Api Latency Benchmark</h1>",
                        title="Api Throughput"), encoding="utf-8")
    assert run(str(page), "--quiet").returncode == 0
    assert run(str(page), "--quiet", "--min-token", "4").returncode == 1
