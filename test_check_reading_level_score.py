#!/usr/bin/env python3
"""test_check_reading_level_score.py — pins for the reading-level scorer.

Loaded by path with importlib, like the other tool suites here, so pytest runs
with no installed package and no conftest on ``sys.path``.

Pins assert what the federal plain-language targets and the passive/acronym
grammars require, not what the implementation happens to do. Fixtures are
strings and ``tmp_path`` files only: no dogfood path, no live site, no
network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_reading_level_score.py"


def _load():
    spec = importlib.util.spec_from_file_location("rls", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RLS = _load()

SHORT = "We cut latency. The cache stays warm. Users feel the first token."


def _audit(text, name="draft.md", **kwargs):
    return RLS.analyze_files({name: text}, **kwargs)


def _doc(report, name="draft.md"):
    return [d for d in report["documents"] if d["name"] == name][0]


def _kinds(report, law=None):
    return sorted(f["kind"] for f in report["findings"]
                  if law is None or f["law"] == law)


def _advisories(report):
    return sorted(a["kind"] for a in report["advisories"])


# --- prose model -----------------------------------------------------------

def test_a_soft_wrapped_sentence_stays_one_sentence():
    text = "The model was trained on a corpus that\nwas curated by a small team."
    doc = _doc(_audit(text))
    assert doc["sentences"] == 1
    assert doc["words"] == 14


def test_a_blank_line_ends_a_block():
    doc = _doc(_audit("One two three.\n\nFour five six."))
    assert doc["sentences"] == 2


def test_front_matter_is_never_scored():
    text = "---\ntitle: TTFB was written by nobody.\n---\n\nWe ship fast.\n"
    report = _audit(text)
    assert _doc(report)["sentences"] == 1
    assert _kinds(report, "J1") == []


def test_headings_are_labels_not_sentences():
    text = "# The Model Was Trained By A Team. KKK.\n\nWe ship fast.\n"
    report = _audit(text)
    assert _doc(report)["sentences"] == 1
    assert _kinds(report, "J1") == []


def test_setext_heading_text_is_not_scored():
    text = "The Model Was Trained\n========================\n\nWe ship fast.\n"
    assert _doc(_audit(text))["sentences"] == 1


def test_fenced_code_is_never_scored():
    text = "We ship fast.\n\n```\nwas written by nobody. ZZZ\n```\n"
    report = _audit(text)
    assert _doc(report)["sentences"] == 1
    assert _kinds(report, "J1") == []


def test_indented_code_is_never_scored():
    text = "We ship fast.\n\n    was written by nobody. ZZZ\n"
    assert _doc(_audit(text))["sentences"] == 1


def test_table_rows_are_never_scored():
    text = "We ship fast.\n\n| a | was written |\n|---|---|\n"
    assert _doc(_audit(text))["sentences"] == 1


def test_html_comments_are_never_scored():
    text = "We ship fast.\n\n<!-- was written by nobody. ZZZ -->\n"
    assert _doc(_audit(text))["sentences"] == 1


def test_inline_code_spans_are_not_prose():
    doc = _doc(_audit("We set `SLO_NOT_ACRONYM` and shipped."))
    assert "SLO_NOT_ACRONYM" not in doc["undefined_acronyms"]
    assert doc["words"] == 4


def test_link_text_is_prose_and_the_target_is_not():
    doc = _doc(_audit("Read the [latency report](https://x/ABC) today."))
    assert doc["words"] == 5
    assert doc["undefined_acronyms"] == []


def test_image_alt_text_is_not_prose():
    doc = _doc(_audit("![was written by nobody](x.png) We ship."))
    assert doc["sentences"] == 1
    assert doc["words"] == 2


def test_list_items_are_scored_and_markers_stripped():
    doc = _doc(_audit("- The cache stays warm.\n- Users feel it.\n"))
    assert doc["sentences"] == 2
    assert doc["words"] == 7


def test_blockquote_lines_are_scored():
    doc = _doc(_audit("> The first token is the number.\n"))
    assert doc["sentences"] == 1


def test_a_list_item_does_not_merge_into_the_paragraph_above():
    doc = _doc(_audit("We ship fast.\n- The cache stays warm.\n"))
    assert doc["sentences"] == 2


def test_a_definition_split_across_a_wrap_is_still_a_definition():
    text = "Our Service Level Objective\n(SLO) covers the fleet. SLO pages us.\n"
    assert _kinds(_audit(text), "J1") == []


# --- sentence splitting ----------------------------------------------------

def test_decimals_do_not_split():
    assert RLS.split_sentences("The score is 0.984 today.") == [
        "The score is 0.984 today."]


def test_trailing_abbreviations_do_not_split():
    assert len(RLS.split_sentences("We use e.g. caching here.")) == 1


def test_sentence_boundary_before_uppercase_splits():
    assert len(RLS.split_sentences("We ship fast. Users feel it.")) == 2


# --- S1 sentence length ----------------------------------------------------

def test_sentence_at_the_limit_is_clean():
    words = " ".join(["word"] * 25)
    assert _kinds(_audit(f"{words}."), "S1") == []


def test_sentence_one_word_over_the_limit_is_a_finding():
    words = " ".join(["word"] * 26)
    finding = _audit(f"{words}." )["findings"][0]
    assert finding["law"] == "S1"
    assert finding["value"] == 26
    assert finding["limit"] == 25


def test_max_sentence_words_override_is_honoured():
    text = "One two three four five six seven eight nine ten."
    assert _kinds(_audit(text), "S1") == []
    assert _kinds(_audit(text, max_sentence_words=9), "S1") == [
        "sentence_too_long"]


# --- passive voice ---------------------------------------------------------

@pytest.mark.parametrize("sentence,expected", [
    ("The report was written by the team.", "was written"),
    ("The results were reviewed yesterday.", "were reviewed"),
    ("It is done.", "is done"),
    ("The cache has been built.", "been built"),
    ("The job is being run now.", "being run"),
    ("The corpus was carefully curated.", "was carefully curated"),
    ("The gate was not opened.", "was not opened"),
])
def test_passive_cues_are_detected(sentence, expected):
    assert RLS.passive_cue(RLS.tokenize(sentence)) == expected


@pytest.mark.parametrize("sentence", [
    "The team was tired and interested in the result.",
    "We shipped the change on Friday.",
    "The cache stays warm.",
    "The model is a transformer.",
    "The report filed yesterday is gone.",   # reduced clause: out of scope
    "The gate got written up.",              # get-passive: out of scope
])
def test_active_and_adjectival_sentences_are_not_passive(sentence):
    assert RLS.passive_cue(RLS.tokenize(sentence)) is None


def test_a_be_verb_too_far_from_its_participle_is_not_passive():
    sentence = "The report was the only thing the committee reviewed."
    assert RLS.passive_cue(RLS.tokenize(sentence)) is None


def test_passive_ratio_over_cap_is_a_finding_with_the_ratio():
    text = ("The report was written. The gate was opened. We ship fast. "
            "Users smile. The cache stays warm.")
    finding = [f for f in _audit(text)["findings"] if f["law"] == "P1"][0]
    assert finding["value"] == pytest.approx(0.4)
    assert finding["limit"] == pytest.approx(0.10)


def test_passive_ratio_at_the_cap_is_clean():
    text = ("The report was written. We ship fast. Users smile. The cache "
            "stays warm. The p95 is stable. Latency fell. The team rested. "
            "The build passed. The page loads. The test ran.")
    assert _kinds(_audit(text), "P1") == []


def test_individual_passive_sentences_become_advisories_when_ratio_is_clean():
    text = ("The report was written. We ship fast. Users smile. The cache "
            "stays warm. The p95 is stable. Latency fell. The team rested. "
            "The build passed. The page loads. The test ran.")
    assert "passive_sentence" in _advisories(_audit(text))


def test_passive_ratio_defers_below_min_sentences():
    text = "The report was written. The gate was opened."
    report = _audit(text)
    assert _kinds(report, "P1") == []
    assert "ratio_unreliable" in _advisories(report)
    assert _doc(report)["ratio_reliable"] is False


def test_min_sentences_override_is_honoured():
    text = "The report was written. The gate was opened."
    assert _kinds(_audit(text, min_sentences=2), "P1") == [
        "passive_ratio_over_cap"]


# --- acronyms --------------------------------------------------------------

def test_undefined_acronym_is_a_finding_naming_the_term():
    text = ("We watch TTFB closely. TTFB matters. We ship fast. Users smile. "
            "The cache stays warm.")
    finding = [f for f in _audit(text)["findings"] if f["law"] == "J1"][0]
    assert finding["detail"].startswith("TTFB is used 2 time(s)")
    assert finding["value"] == 2


def test_expansion_before_use_defines_an_acronym():
    text = ("Retrieval Augmented Generation (RAG) helps. RAG is fast. We ship. "
            "Users smile. The cache stays warm.")
    report = _audit(text)
    assert _kinds(report, "J1") == []
    assert "acronym_defined_late" not in _advisories(report)


def test_acronym_first_form_also_defines():
    text = ("RAG (Retrieval Augmented Generation) helps. RAG is fast. We ship. "
            "Users smile. The cache stays warm.")
    assert _kinds(_audit(text), "J1") == []


def test_use_before_expansion_is_advised_not_flagged():
    text = ("RAG helps a lot. Retrieval Augmented Generation (RAG) is defined "
            "here. We ship. Users smile. The cache stays warm.")
    report = _audit(text)
    assert _kinds(report, "J1") == []
    assert "acronym_defined_late" in _advisories(report)


def test_allowlisted_acronyms_are_never_flagged():
    text = "The API and the JSON and the HTML are fine. We ship. Users smile."
    assert _kinds(_audit(text), "J1") == []


def test_an_empty_allowlist_gives_a_cold_read():
    text = ("The API is fine. We ship. Users smile. The cache stays warm. "
            "The build passed.")
    assert _kinds(_audit(text, known_acronyms=[""]), "J1") == [
        "undefined_acronym"]


def test_allcaps_stopwords_are_not_acronyms():
    text = "THE AND NOT are not acronyms. We ship fast. Users smile today."
    assert _kinds(_audit(text), "J1") == []


def test_a_possessive_acronym_still_counts_as_a_use():
    # "RAG's" is a use of RAG: the word boundary falls before the apostrophe,
    # so the acronym is read and flagged rather than hidden by the possessive.
    text = ("RAG's pipeline is fast. We ship. Users smile. The cache stays "
            "warm. The build passed.")
    assert _doc(_audit(text))["undefined_acronyms"] == ["RAG"]


def test_jargon_density_counts_undefined_tokens_over_words():
    text = ("We watch TTFB. TTFB matters. We ship fast. Users smile. The "
            "cache stays warm.")
    doc = _doc(_audit(text))
    assert doc["jargon_density"] == pytest.approx(2 / 14, abs=1e-4)


def test_jargon_density_over_cap_is_a_finding():
    text = ("TTFB SLO TTFB SLO matter. We ship fast. Users smile. The cache "
            "stays warm. The build passed.")
    assert _kinds(_audit(text), "J2") == ["jargon_density_over_cap"]


def test_jargon_density_defers_below_min_sentences():
    text = "TTFB SLO TTFB SLO matter."
    report = _audit(text)
    assert _kinds(report, "J2") == []
    assert "ratio_unreliable" in _advisories(report)


def test_j1_and_j2_can_both_fire_on_one_document():
    text = ("TTFB SLO TTFB SLO matter. We ship fast. Users smile. The cache "
            "stays warm. The build passed.")
    laws = {f["law"] for f in _audit(text)["findings"]}
    assert {"J1", "J2"} <= laws


# --- advisories ------------------------------------------------------------

def test_average_sentence_over_target_is_advised():
    text = (" ".join(["word"] * 22) + ". " + " ".join(["word"] * 22) + ". "
            + " ".join(["word"] * 22) + ". " + " ".join(["word"] * 22) + ". "
            + " ".join(["word"] * 22) + ".")
    assert "avg_sentence_over_target" in _advisories(_audit(text))


def test_average_sentence_within_target_is_not_advised():
    assert "avg_sentence_over_target" not in _advisories(_audit(SHORT))


def test_long_word_density_is_advised_when_polysyllables_dominate():
    text = ("Internationalization characterization reproducibility "
            "instrumentation generalization standardization.")
    assert "long_word_density" in _advisories(_audit(text))


def test_advisories_never_change_the_exit_code():
    text = "We ship fast. Users smile. The cache stays warm."
    report = _audit(text)
    assert report["findings"] == []
    assert report["exit_code"] == 0
    assert _advisories(report) == ["ratio_unreliable"]


# --- X1 --------------------------------------------------------------------

def test_a_document_with_no_prose_fails_closed():
    text = "# Heading\n\n```\ncode only\n```\n\n| a | b |\n|---|---|\n"
    report = _audit(text)
    assert _kinds(report) == ["no_prose"]
    assert report["exit_code"] == 2
    assert _doc(report)["sentences"] == 0


def test_an_empty_document_fails_closed():
    assert _kinds(_audit("")) == ["no_prose"]


# --- report shape, determinism --------------------------------------------

def test_findings_sort_by_law_then_line():
    text = ("TTFB matters. " + " ".join(["word"] * 30) + ". The gate was "
            "opened. We ship fast. Users smile. The cache stays warm.")
    keys = [(f["law"], f["line"]) for f in _audit(text)["findings"]]
    assert keys == sorted(keys)


def test_two_runs_on_one_input_are_identical():
    text = "TTFB was written. We ship fast. Users smile."
    assert RLS.render_json(_audit(text)) == RLS.render_json(_audit(text))


def test_markdown_report_states_the_thresholds_it_applied():
    text = "The gate was opened. We ship fast. Users smile. The cache stays " \
           "warm. The build passed."
    rendered = RLS.render_markdown(_audit(text))
    assert "max sentence 25 words" in rendered
    assert "max passive 10%" in rendered
    assert "max jargon 5%" in rendered


def test_markdown_report_of_a_clean_draft_says_none():
    rendered = RLS.render_markdown(_audit(SHORT))
    assert "_None._" in rendered
    assert "Total: 0 finding(s)" in rendered


def test_markdown_escapes_pipes_in_a_detail():
    text = "A | B " + " ".join(["word"] * 30) + "."
    rendered = RLS.render_markdown(_audit(text))
    assert "\\|" in rendered


def test_json_report_carries_the_schema_and_metrics():
    payload = json.loads(RLS.render_json(_audit(SHORT)))
    assert payload["schema"] == RLS.SCHEMA
    assert payload["documents"][0]["sentences"] == 3
    assert payload["documents"][0]["words"] == 12


# --- CLI -------------------------------------------------------------------

def _write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_cli_clean_draft_exits_zero_and_writes_a_report(tmp_path, capsys):
    path = _write(tmp_path, "clean.md", SHORT)
    out = tmp_path / "report.md"
    assert RLS.main([str(path), "--out", str(out), "--quiet"]) == 0
    assert "Total: 0 finding(s)" in out.read_text(encoding="utf-8")
    assert capsys.readouterr().out == ""


def test_cli_findings_exit_two(tmp_path):
    path = _write(tmp_path, "bad.md", "The gate was opened. We ship fast. "
                                     "Users smile. The cache stays warm. "
                                     "The build passed.")
    assert RLS.main([str(path), "--quiet"]) == 2


def test_cli_no_prose_exits_two(tmp_path):
    path = _write(tmp_path, "empty.md", "# Only A Heading\n")
    assert RLS.main([str(path), "--quiet"]) == 2


def test_cli_unreadable_path_exits_one(tmp_path):
    assert RLS.main([str(tmp_path / "missing.md"), "--quiet"]) == 1


def test_cli_json_output_is_machine_readable(tmp_path, capsys):
    path = _write(tmp_path, "clean.md", SHORT)
    assert RLS.main([str(path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["schema"] == RLS.SCHEMA


def test_cli_is_deterministic_byte_for_byte(tmp_path):
    path = _write(tmp_path, "bad.md", "TTFB was written. We ship fast. Users "
                                     "smile. The cache stays warm.")
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    RLS.main([str(path), "--json", "--out", str(first), "--quiet"])
    RLS.main([str(path), "--json", "--out", str(second), "--quiet"])
    assert first.read_bytes() == second.read_bytes()


def test_cli_known_acronyms_flag_is_applied(tmp_path):
    path = _write(tmp_path, "acronyms.md",
                  "The API is fine. We ship. Users smile. The cache stays "
                  "warm. The build passed.")
    assert RLS.main([str(path), "--quiet"]) == 0
    assert RLS.main([str(path), "--known-acronyms", "", "--quiet"]) == 2


@pytest.mark.parametrize("argv", [
    ["--max-sentence-words", "0"],
    ["--min-sentences", "0"],
    ["--target-avg-words", "-1"],
    ["--max-passive-ratio", "-0.1"],
    ["--max-jargon-density", "-0.1"],
])
def test_cli_rejects_out_of_range_bounds(tmp_path, argv):
    path = _write(tmp_path, "clean.md", SHORT)
    assert RLS.main([str(path), *argv, "--quiet"]) == 1


def test_cli_scores_several_files_into_one_report(tmp_path):
    clean = _write(tmp_path, "clean.md", SHORT)
    bad = _write(tmp_path, "bad.md", "TTFB was written. We ship fast. Users "
                                    "smile. The cache stays warm.")
    out = tmp_path / "r.json"
    assert RLS.main([str(clean), str(bad), "--json", "--out", str(out),
                     "--quiet"]) == 2
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert [d["name"] for d in payload["documents"]] == ["bad.md", "clean.md"]
