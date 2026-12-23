#!/usr/bin/env python3
"""W196 pins for ``tools/check_md_citation_links.py``.

Loaded by path with importlib, like ``test_csp_directive_lint.py`` and
``test_canonical_host_lint.py``, so the suite runs with no installed package
and no conftest on ``sys.path``.

Every pin is a behaviour a reader of a case-study Markdown file would notice:
a law that fires, a law that stays silent at a boundary, the CommonMark
first-definition-wins rule that decides WHICH copy of a duplicated reference
definition is dead text, the GitHub duplicate-heading ``-1`` suffix that makes
a hand-written second-heading link dead, an advisory that does NOT move the
exit code, and the code-fence / code-span immunity that keeps a documented
example from being reported as a defect.

Input is always synthetic Markdown handed in by the caller (a string here, a
CLI path in production). No pin reads a live site path.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_md_citation_links.py"
EXAMPLE = HERE / "tools" / "check_md_citation_links_example.md"


def _load():
    spec = importlib.util.spec_from_file_location("mcl", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MCL = _load()

#: Markdown no law and no advisory has anything to say about. Every pin that
#: wants a silent baseline starts here and mutates one thing.
CLEAN = """# Case Study: Retrieval Latency

Latency fell 62%[^1] per the [hybrid index note][hybrid].

## Intervention

See [the intervention](#intervention).

[^1]: VexPivot CS-14 telemetry, 2026-Q3.

[hybrid]: https://example.com/hybrid "Hybrid index note"
"""


def _audit(text, name="study.md"):
    return MCL.analyze_files({name: text})


def _laws(report):
    return sorted({f["law"] for f in report["findings"]})


def _kinds(report):
    return sorted({f["kind"] for f in report["findings"]})


def _adv(report):
    return sorted({a["advisory"] for a in report["advisories"]})


def _lines(report, law):
    return sorted(f["line"] for f in report["findings"] if f["law"] == law)


# ---------------------------------------------------------------- baseline

def test_clean_markdown_raises_nothing():
    report = _audit(CLEAN)
    assert report["findings"] == []
    assert report["advisories"] == []
    assert report["exit_code"] == MCL.EXIT_CLEAN


def test_schema_and_exit_constants_are_stable():
    report = _audit(CLEAN)
    assert report["schema"] == "l3-portfolio/md-citation-links/v1"
    assert (MCL.EXIT_CLEAN, MCL.EXIT_USAGE, MCL.EXIT_FINDINGS) == (0, 1, 2)


# ------------------------------------------------------- duplicate footnotes

def test_duplicate_footnote_definition_flags_only_the_dead_copy():
    text = ("Claim[^a] and claim[^b].\n\n"
            "[^a]: first note.\n\n"
            "[^a]: second note.\n\n"
            "[^b]: other note.\n")
    report = _audit(text)
    assert _laws(report) == ["F1"]
    assert report["findings"][0]["kind"] == "footnote_defined_twice"
    # line 5 is the second [^a]; the first definition is the live one.
    assert _lines(report, "F1") == [5]


def test_footnote_labels_are_case_folded_before_duplicate_detection():
    text = "Claim[^Note].\n\n[^note]: one.\n\n[^NOTE]: two.\n"
    report = _audit(text)
    assert _laws(report) == ["F1"]


def test_footnote_reference_without_definition_is_a_law():
    report = _audit("Claim[^missing].\n")
    assert _laws(report) == ["F2"]
    assert report["findings"][0]["kind"] == "footnote_undefined"
    assert report["exit_code"] == MCL.EXIT_FINDINGS


def test_unreferenced_footnote_definition_is_advisory_only():
    report = _audit("Claim[^a].\n\n[^a]: note.\n\n[^unused]: orphan.\n")
    assert report["findings"] == []
    assert _adv(report) == ["F3"]
    assert report["exit_code"] == MCL.EXIT_CLEAN


def test_footnote_label_with_whitespace_is_not_a_footnote():
    # pandoc: footnote identifiers may not contain spaces, tabs or newlines.
    report = _audit("Claim[^a b].\n\n[^a b]: not a footnote definition.\n")
    assert report["findings"] == []
    assert report["advisories"] == []


# --------------------------------------------------- reference definitions

def test_duplicate_reference_definition_flags_only_the_dead_copy():
    text = ("See [note][n].\n\n"
            "[n]: https://example.com/one\n"
            "[n]: https://example.com/two\n")
    report = _audit(text)
    assert _laws(report) == ["R1"]
    assert _lines(report, "R1") == [4]


def test_duplicate_reference_definition_with_differing_titles_is_still_duplicate():
    text = ('See [note][n].\n\n'
            '[n]: https://example.com/one "First"\n'
            '[n]: https://example.com/two "Second"\n')
    report = _audit(text)
    assert _laws(report) == ["R1"]


def test_reference_label_normalisation_collapses_whitespace_and_case():
    text = ("See [note][N].\n\n"
            "[n]: https://example.com/one\n"
            "[N   ]: https://example.com/two\n")
    report = _audit(text)
    assert _laws(report) == ["R1"]


def test_full_reference_link_without_definition_is_a_law():
    report = _audit("See [note][missing].\n")
    assert _laws(report) == ["R2"]
    assert report["findings"][0]["kind"] == "reference_undefined"


def test_collapsed_reference_link_without_definition_is_a_law():
    report = _audit("See [note][].\n")
    assert _laws(report) == ["R2"]


def test_shortcut_bracket_text_without_definition_is_not_a_violation():
    # CommonMark: a shortcut reference only resolves when a definition exists,
    # so an unmatched [bracket] is literal text, never a broken link.
    report = _audit("Array index [i] and a [TODO] marker.\n")
    assert report["findings"] == []


def test_shortcut_reference_resolves_against_a_definition():
    report = _audit("See [hybrid].\n\n[hybrid]: https://example.com/h\n")
    assert report["findings"] == []


def test_unused_reference_definition_is_advisory_only():
    report = _audit("Plain text.\n\n[unused]: https://example.com/u\n")
    assert report["findings"] == []
    assert _adv(report) == ["U1"]
    assert report["exit_code"] == MCL.EXIT_CLEAN


# ---------------------------------------------------------- internal anchors

def test_link_to_missing_heading_anchor_is_a_law():
    report = _audit("# Title\n\nSee [gone](#no-such-heading).\n")
    assert _laws(report) == ["A1"]
    assert report["findings"][0]["kind"] == "anchor_unresolved"


def test_link_to_existing_heading_anchor_is_clean():
    report = _audit("# Title\n\n## Intervention\n\nSee [it](#intervention).\n")
    assert report["findings"] == []


def test_heading_slug_drops_punctuation_and_lowercases():
    report = _audit("# This'll be a *Helpful* Section!\n\n"
                    "See [it](#thisll-be-a-helpful-section).\n")
    assert report["findings"] == []


def test_heading_slug_keeps_non_ascii_letters():
    # github-slugger lowercases before stripping, so the anchor is lowercase Θ.
    report = _audit("# The Greek Letter Θ\n\nSee [it](#the-greek-letter-θ).\n")
    assert report["findings"] == []


def test_heading_slug_drops_non_ascii_punctuation():
    report = _audit("# Cost — in €\n\nSee [it](#cost--in-€).\n")
    assert report["findings"] == []


def test_duplicate_heading_gets_the_github_numeric_suffix():
    text = ("# Doc\n\n## Results\n\nSee [first](#results).\n\n"
            "## Results\n\nSee [second](#results-1).\n")
    report = _audit(text)
    assert report["findings"] == []
    # A2 for the duplicated heading, A4 for the unsuffixed #results link.
    assert _adv(report) == ["A2", "A4"]


def test_link_to_a_duplicate_heading_without_suffix_resolves_but_is_ambiguous():
    # #results is NOT dead: GitHub resolves it to the FIRST of the two
    # headings. The defect is that it silently lands on the wrong section.
    text = ("# Doc\n\n## Results\n\nfirst\n\n"
            "## Results\n\nSee [second](#results).\n")
    report = _audit(text)
    assert report["findings"] == []
    assert _adv(report) == ["A2", "A4"]
    a4 = [a for a in report["advisories"] if a["advisory"] == "A4"][0]
    assert a4["line"] == 9
    assert "line 3" in a4["detail"] and "#results-1" in a4["detail"]


def test_suffixed_link_to_a_duplicate_heading_is_clean():
    report = _audit("# Doc\n\n## Results\n\n## Results\n\nSee [2](#results-1).\n")
    assert report["findings"] == []
    assert _adv(report) == ["A2"]


def test_explicit_html_anchor_id_satisfies_a_fragment():
    text = ('# Doc\n\n<a id="deep-dive"></a>\n\nSee [it](#deep-dive).\n')
    report = _audit(text)
    assert report["findings"] == []


def test_percent_encoded_fragment_is_decoded_before_matching():
    # RFC 3986 §3.5: the fragment is percent-decoded, so an explicit id
    # containing a space is reachable as #two%20words.
    report = _audit('# Doc\n\n<a id="two words"></a>\n\nSee [it](#two%20words).\n')
    assert report["findings"] == []


def test_generated_heading_anchor_is_hyphenated_not_percent_encoded():
    # GitHub slugs spaces to hyphens; #two%20words does NOT reach "## Two Words".
    report = _audit("# Doc\n\n## Two Words\n\nSee [it](#two%20words).\n")
    assert _laws(report) == ["A1"]


def test_bare_hash_is_not_an_anchor_violation():
    report = _audit("# Doc\n\nSee [top](#).\n")
    assert report["findings"] == []


def test_external_and_cross_file_fragments_are_advisory_not_laws():
    report = _audit("# Doc\n\n"
                    "See [ext](https://example.com/x#frag) and "
                    "[file](other.md#frag).\n")
    assert report["findings"] == []
    assert _adv(report) == ["A3"]
    assert report["exit_code"] == MCL.EXIT_CLEAN


# -------------------------------------------------------------- code immunity

def test_fenced_code_block_is_not_parsed():
    text = ("# Doc\n\n```markdown\n"
            "Broken[^nope] and [x][gone] and [a](#missing).\n"
            "```\n")
    report = _audit(text)
    assert report["findings"] == []
    assert report["advisories"] == []


def test_tilde_fenced_code_block_is_not_parsed():
    report = _audit("# Doc\n\n~~~\n[^nope]\n~~~\n")
    assert report["findings"] == []


def test_inline_code_span_is_not_parsed():
    report = _audit("# Doc\n\nWrite `[^nope]` and `[x][gone]` literally.\n")
    assert report["findings"] == []


def test_heading_inside_a_fence_does_not_create_an_anchor():
    report = _audit("# Doc\n\n```\n## Ghost\n```\n\nSee [g](#ghost).\n")
    assert _laws(report) == ["A1"]


# ------------------------------------------------------------------- reports

def test_findings_are_sorted_by_file_then_line_then_law():
    report = MCL.analyze_files({
        "b.md": "x[^z]\n",
        "a.md": "# T\n\n[a](#nope)\n\n[b][gone]\n",
    })
    order = [(f["file"], f["line"], f["law"]) for f in report["findings"]]
    assert order == sorted(order)
    assert {f["file"] for f in report["findings"]} == {"a.md", "b.md"}


def test_analysis_is_deterministic_across_runs():
    a = _audit(CLEAN + "\nBad[^x] and [y](#nope).\n")
    b = _audit(CLEAN + "\nBad[^x] and [y](#nope).\n")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_markdown_report_names_every_law_it_fired():
    text = "Bad[^x] and [y][gone] and [z](#nope).\n"
    rendered = MCL.render_markdown(_audit(text), None)
    assert rendered.startswith("# ")
    for law in ("F2", "R2", "A1"):
        assert law in rendered
    assert "md-citation-links/v1" in rendered


def test_json_report_round_trips():
    report = _audit("Bad[^x].\n")
    assert json.loads(MCL.render_json(report, None)) == report


def test_census_counts_definitions_and_references():
    text = CLEAN + "\n[^unused]: orphan.\n\n[unused-ref]: https://e.com/u\n"
    census = _audit(text)["census"]
    assert census["footnote_definitions"] == 2
    assert census["footnote_references"] == 1
    assert census["reference_definitions"] == 2
    assert census["headings"] == 2


def test_example_fixture_has_planted_defects():
    report = MCL.analyze_files({"example.md": EXAMPLE.read_text(encoding="utf-8")})
    assert report["exit_code"] == MCL.EXIT_FINDINGS
    assert set(_laws(report)) >= {"F1", "F2", "R1", "R2", "A1"}


def test_cli_writes_markdown_and_returns_findings_exit_code(tmp_path, capsys):
    src = tmp_path / "study.md"
    src.write_text("# T\n\nBad[^x].\n", encoding="utf-8")
    out = tmp_path / "report.md"
    rc = MCL.main([str(src), "--out", str(out), "--quiet"])
    assert rc == MCL.EXIT_FINDINGS
    assert capsys.readouterr().out == ""
    assert "F2" in out.read_text(encoding="utf-8")


def test_cli_on_clean_input_returns_zero(tmp_path):
    src = tmp_path / "clean.md"
    src.write_text(CLEAN, encoding="utf-8")
    assert MCL.main([str(src), "--quiet"]) == MCL.EXIT_CLEAN


def test_cli_missing_file_is_a_usage_error(tmp_path):
    assert MCL.main([str(tmp_path / "nope.md"), "--quiet"]) == MCL.EXIT_USAGE
