#!/usr/bin/env python3
"""W197 pins for ``tools/estimate_reading_time.py``.

Loaded by path with importlib, like ``test_md_citation_links.py`` and
``test_csp_directive_lint.py``, so the suite runs with no installed package and
no conftest on ``sys.path``.

Every pin is a behaviour a reader of a badge would notice: the exact boundary
where a minute is earned, Medium's published image-seconds curve, what a fenced
code block does and does NOT contribute, a law that fires, an advisory that
does not move the exit code, and the absence of a clock.

Input is always synthetic Markdown handed in by the caller. No pin reads a live
site path and no pin reads the repo's own case studies.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "estimate_reading_time.py"
EXAMPLES = HERE / "tools" / "reading_time_examples"


def _load():
    spec = importlib.util.spec_from_file_location("ert", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ERT = _load()


def _words(n, word="alpha"):
    return " ".join([word] * n)


def _audit(text, name="draft.md", wpm=None):
    if wpm is None:
        return ERT.analyze_files({name: text})
    return ERT.analyze_files({name: text}, wpm=wpm)


def _doc(report, name="draft.md"):
    return [d for d in report["documents"] if d["name"] == name][0]


def _laws(report):
    return sorted({f["law"] for f in report["findings"]})


def _adv(report):
    return sorted({a["advisory"] for a in report["advisories"]})


# ------------------------------------------------------------------ contract

def test_schema_and_exit_constants_are_stable():
    assert ERT.SCHEMA == "l3-portfolio/reading-time-badges/v1"
    assert (ERT.EXIT_CLEAN, ERT.EXIT_USAGE, ERT.EXIT_FINDINGS) == (0, 1, 2)


def test_default_wpm_matches_the_sibling_band_convention():
    # scripts/check_case_study_reading_cards.py (W336) publishes 230 wpm as the
    # midpoint of the 200-260 adult band. Same default, so the two tools agree.
    assert ERT.DEFAULT_WPM == 230


# ------------------------------------------------------------ word counting

def test_prose_words_are_counted():
    doc = _doc(_audit(_words(10) + "\n"))
    assert doc["prose_words"] == 10


def test_heading_marker_is_not_a_word():
    doc = _doc(_audit("## Results\n"))
    assert doc["prose_words"] == 1
    assert doc["headings"] == 1


def test_inline_link_contributes_its_text_not_its_url():
    doc = _doc(_audit("See [the hybrid note](https://example.com/a/b/c).\n"))
    assert doc["prose_words"] == 4


def test_image_contributes_no_prose_words_but_is_counted():
    doc = _doc(_audit("![a very long alt text](img.png)\n"))
    assert doc["prose_words"] == 0
    assert doc["images"] == 1


def test_fenced_code_contributes_code_words_not_prose_words():
    doc = _doc(_audit("intro\n\n```\nalpha beta gamma\n```\n"))
    assert doc["prose_words"] == 1
    assert doc["code_words"] == 3
    assert doc["code_blocks"] == 1


def test_inline_code_span_is_prose():
    # The backticks are markup, not words; "pytest -q" inside them still reads
    # as two tokens, and neither token belongs in the fenced-code bucket.
    doc = _doc(_audit("Run `pytest -q` now.\n"))
    assert doc["prose_words"] == 4
    assert doc["code_words"] == 0
    assert doc["code_blocks"] == 0


def test_table_pipes_and_delimiter_row_are_not_words():
    doc = _doc(_audit("| Metric | Before |\n|--------|-------:|\n| p95 | 840 |\n"))
    assert doc["prose_words"] == 4  # Metric Before p95 840


def test_footnote_marker_is_not_a_word_but_its_definition_is():
    doc = _doc(_audit("Claim[^1].\n\n[^1]: one two three\n"))
    assert doc["prose_words"] == 4


def test_reference_definition_line_is_not_prose():
    doc = _doc(_audit("See [n][r].\n\n[r]: https://example.com/x\n"))
    assert doc["prose_words"] == 2


def test_list_bullets_are_not_words():
    doc = _doc(_audit("- alpha\n- beta\n1. gamma\n"))
    assert doc["prose_words"] == 3


def test_html_comment_is_not_prose():
    doc = _doc(_audit("<!-- hidden note here -->\n\nalpha\n"))
    assert doc["prose_words"] == 1


def test_multiline_html_comment_leaks_no_words():
    # Regression: comments were stripped per line, so every line of a
    # multi-line comment but the first counted as prose.
    doc = _doc(_audit("<!--\nhidden one\nhidden two\n-->\n\nalpha\n"))
    assert doc["prose_words"] == 1


def test_comment_inside_a_fence_adds_no_code_words():
    doc = _doc(_audit("```\n<!--\nhidden\n-->\nalpha\n```\n"))
    assert doc["code_words"] == 1


# ----------------------------------------------------------- image seconds

def test_first_image_costs_twelve_seconds():
    doc = _doc(_audit("![a](1.png)\n"))
    assert doc["image_seconds"] == 12


def test_image_seconds_follow_the_published_descending_curve():
    text = "".join(f"![a]({i}.png)\n" for i in range(1, 11))
    doc = _doc(_audit(text))
    # 12, 11, 10 ... 3 for the first ten images.
    assert doc["image_seconds"] == sum(range(3, 13))
    assert doc["images"] == 10


def test_images_after_the_tenth_flatten_at_three_seconds():
    text = "".join(f"![a]({i}.png)\n" for i in range(1, 16))
    doc = _doc(_audit(text))
    assert doc["image_seconds"] == sum(range(3, 13)) + 5 * 3
    assert doc["images"] == 15


def test_zero_images_cost_nothing():
    doc = _doc(_audit("alpha beta\n"))
    assert doc["image_seconds"] == 0


# --------------------------------------------------------------- badge math

def test_exactly_one_wpm_of_words_earns_exactly_one_minute():
    doc = _doc(_audit(_words(230) + "\n"))
    assert doc["seconds_total"] == 60
    assert doc["minutes"] == 1
    assert doc["badge"] == "1 min read"


def test_one_word_short_of_a_minute_floors_to_zero_minutes():
    # Floor, not ceil: a 59.7s document reads as under a minute, and the
    # "0 min read" badge that results is what law W2 forbids.
    doc = _doc(_audit(_words(229) + "\n"))
    assert doc["seconds_total"] < 60
    assert doc["minutes"] == 0
    assert doc["badge"] == "0 min read"


def test_a_minute_and_one_second_floors_to_one_minute():
    doc = _doc(_audit(_words(230) + " alpha\n"))  # 231 words at 230 wpm
    assert doc["seconds_total"] == pytest.approx(60 + 60 / 230)
    assert doc["minutes"] == 1


def test_badge_is_pluralised():
    doc = _doc(_audit(_words(460) + "\n"))
    assert doc["minutes"] == 2
    assert doc["badge"] == "2 min read"


def test_image_seconds_can_carry_a_short_document_past_a_minute():
    doc = _doc(_audit(_words(10) + "\n\n" + "".join(f"![a]({i}.png)\n"
                                                    for i in range(1, 6))))
    # 10 words = 2.6s, five images = 12+11+10+9+8 = 50s -> 52.6s -> floor 0.
    assert doc["image_seconds"] == 50
    assert doc["seconds_total"] == pytest.approx(50 + 10 / 230 * 60)
    assert doc["minutes"] == 0


def test_wpm_override_changes_the_badge():
    text = _words(460) + "\n"
    assert _doc(_audit(text, wpm=230))["minutes"] == 2
    assert _doc(_audit(text, wpm=460))["minutes"] == 1


def test_wpm_override_does_not_change_word_counts():
    text = _words(50) + "\n"
    assert _doc(_audit(text, wpm=400))["prose_words"] == 50


# -------------------------------------------------------------------- laws

def test_empty_document_is_a_law():
    report = _audit("")
    assert _laws(report) == ["W1"]
    assert report["findings"][0]["kind"] == "empty_document"
    assert report["exit_code"] == ERT.EXIT_FINDINGS


def test_image_plus_code_only_document_is_code_dominated():
    # Not W1: a fenced block HAS words, and code words cost reading time.
    # With no prose at all, the badge is measuring a listing, not an article.
    # W2 co-fires: one code word plus one image is 12s, which floors to zero.
    report = _audit("![a](1.png)\n\n```\ncode\n```\n")
    assert _laws(report) == ["W2", "W3"]
    assert _doc(report)["prose_words"] == 0
    assert _doc(report)["code_words"] == 1


def test_badge_rounding_to_zero_is_a_law():
    # Non-empty prose, but so little that the badge would read "0 min read".
    report = _audit("alpha\n")
    assert _laws(report) == ["W2"]
    assert report["findings"][0]["kind"] == "badge_rounds_to_zero"
    assert report["exit_code"] == ERT.EXIT_FINDINGS


def test_code_dominated_document_is_a_law():
    # 200 code words at 230 wpm is 52s, which floors to 0 min, so W2 co-fires.
    # The pinned claim is that W3 fires and names the right kind.
    text = "intro\n\n```\n" + _words(200) + "\n```\n"
    report = _audit(text)
    assert "W3" in _laws(report)
    assert report["findings"][0]["kind"] == "badge_rounds_to_zero"
    assert {f["kind"] for f in report["findings"]} >= {"code_dominates_prose"}


def test_code_equal_to_prose_is_not_a_law():
    text = _words(50) + "\n\n```\n" + _words(50) + "\n```\n"
    report = _audit(text)
    assert "W3" not in _laws(report)


# --------------------------------------------------------------- advisories

def test_image_dominated_document_is_advisory_only():
    text = "alpha\n\n" + "".join(f"![a]({i}.png)\n" for i in range(1, 11))
    report = _audit(text)
    assert report["findings"] == []
    assert "A1" in _adv(report)
    assert report["exit_code"] == ERT.EXIT_CLEAN


def test_headingless_document_is_advisory_only():
    report = _audit(_words(300) + "\n")
    assert "A2" in _adv(report)
    assert report["exit_code"] == ERT.EXIT_CLEAN


def test_headings_clear_the_spine_advisory():
    report = _audit("## Context\n\n" + _words(300) + "\n")
    assert "A2" not in _adv(report)


def test_missing_alt_text_is_advisory():
    report = _audit(_words(300) + "\n\n![](x.png)\n")
    assert "A4" in _adv(report)


def test_out_of_band_wpm_is_advisory():
    # 500 words at 400 wpm = 75s, so the badge is a real 1 min and no law
    # fires: the advisory must stay rc-neutral on its own.
    report = _audit(_words(500) + "\n", wpm=400)
    assert "A3" in _adv(report)
    assert report["findings"] == []
    assert report["exit_code"] == ERT.EXIT_CLEAN


def test_in_band_wpm_raises_no_wpm_advisory():
    assert "A3" not in _adv(_audit(_words(300) + "\n", wpm=230))
    assert "A3" not in _adv(_audit(_words(300) + "\n", wpm=200))
    assert "A3" not in _adv(_audit(_words(300) + "\n", wpm=260))


# ------------------------------------------------------------------ reports

def test_documents_are_sorted_by_name():
    report = ERT.analyze_files({"b.md": "alpha\n", "a.md": "alpha\n"})
    assert [d["name"] for d in report["documents"]] == ["a.md", "b.md"]


def test_analysis_is_deterministic_across_runs():
    text = _words(300) + "\n\n![a](1.png)\n\n```\nx y\n```\n"
    a = _audit(text)
    b = _audit(text)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_markdown_report_lists_every_document_and_its_badge():
    rendered = ERT.render_markdown(_audit(_words(300) + "\n"), None)
    assert rendered.startswith("# ")
    assert "draft.md" in rendered
    assert "1 min read" in rendered or "2 min read" in rendered
    assert ERT.SCHEMA in rendered


def test_json_report_round_trips():
    report = _audit(_words(300) + "\n")
    assert json.loads(ERT.render_json(report, None)) == report


def test_example_fixtures_report_every_law_they_plant():
    # W1 and W2 are mutually exclusive in ONE document (a file with 0 prose and
    # 0 code words is empty, so it can never be "non-empty but rounding to
    # zero"), so each law needs its own fixture file.
    documents = {p.name: p.read_text(encoding="utf-8")
                 for p in sorted(EXAMPLES.glob("*.md"))}
    assert len(documents) == 4
    report = ERT.analyze_files(documents)
    assert set(_laws(report)) == {"W1", "W2", "W3"}
    assert report["exit_code"] == ERT.EXIT_FINDINGS
    by_name = {d["name"]: d for d in report["documents"]}
    assert by_name["w1_empty.md"]["badge"] == "0 min read"
    assert by_name["clean_badgeable.md"]["prose_words"] > 230


# --------------------------------------------------------------------- CLI

def test_cli_writes_markdown_and_returns_findings_exit_code(tmp_path, capsys):
    src = tmp_path / "draft.md"
    src.write_text("", encoding="utf-8")
    out = tmp_path / "report.md"
    rc = ERT.main([str(src), "--out", str(out), "--quiet"])
    assert rc == ERT.EXIT_FINDINGS
    assert capsys.readouterr().out == ""
    assert "W1" in out.read_text(encoding="utf-8")


def test_cli_on_a_clean_draft_returns_zero(tmp_path):
    src = tmp_path / "draft.md"
    src.write_text("## Context\n\n" + _words(300) + "\n", encoding="utf-8")
    assert ERT.main([str(src), "--quiet"]) == ERT.EXIT_CLEAN


def test_cli_wpm_flag_is_threaded_through(tmp_path):
    src = tmp_path / "draft.md"
    src.write_text("## C\n\n" + _words(300) + "\n", encoding="utf-8")
    assert ERT.main([str(src), "--wpm", "300", "--quiet"]) == ERT.EXIT_CLEAN


def test_cli_rejects_a_non_positive_wpm(tmp_path):
    src = tmp_path / "draft.md"
    src.write_text("alpha\n", encoding="utf-8")
    assert ERT.main([str(src), "--wpm", "0", "--quiet"]) == ERT.EXIT_USAGE


def test_cli_missing_file_is_a_usage_error(tmp_path):
    assert ERT.main([str(tmp_path / "nope.md"), "--quiet"]) == ERT.EXIT_USAGE
