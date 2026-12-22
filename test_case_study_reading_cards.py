#!/usr/bin/env python3
"""test_case_study_reading_cards.py — W336 pins for the reading-card CLI.

Targeted unit tests ONLY (strict L2/L3 air-gap): importlib-loaded CLI,
tmp_path mini-sites, live census of site/case-studies/, offline, stdlib.
ROOT = the directory holding this file (repo root of the nested repo).
"""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "reading_cards_cli",
        ROOT / "scripts" / "check_case_study_reading_cards.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RC = _load()


def _write_page(d: Path, name: str, body: str) -> None:
    (d / "site" / "case-studies").mkdir(parents=True, exist_ok=True)
    (d / "site" / "case-studies" / name).write_text(body, encoding="utf-8")


WORDS_400 = "alpha beta gamma delta epsilon zeta eta theta iota kappa " * 40


def test_p1_live_census():
    a = RC.audit(ROOT)
    assert a["pages"] == 6, a["pages"]
    exec_true = sum(1 for c in a["cards"] if c["exec_summary"])
    assert exec_true == 4, exec_true
    assert a["law_counts"] == {"R4 exec_summary_missing": 2}, a["law_counts"]
    assert a["findings_total"] == 2
    by_page = {c["page"]: c for c in a["cards"]}
    for pg in ("qwen4-3toad-mtp-cache-agent914.html",
               "realtime-multimodal-agent-chat-and-fleet-orchestration.html"):
        assert by_page[pg]["exec_summary"] is False, pg
        assert by_page[pg]["findings"] == ["R4 exec_summary_missing"], pg
    for c in a["cards"]:
        assert c["reading_minutes"] == math.ceil(c["body_words"] / RC.WPM), c
        assert c["body_words"] > 0, c
        assert c["fk_grade_level"] >= 0.0, c
        if c["h2"] >= 1:
            assert c["words_per_h2"] == round(c["body_words"] / c["h2"], 1), c


def test_p2_negative_control(tmp_path):
    d = tmp_path / "mini"
    _write_page(d, "clean.html",
                "<h1>T</h1><h2>S1</h2><h2>S2</h2><p>Executive Summary</p>"
                "<p>%s</p>" % WORDS_400)
    _write_page(d, "noexec.html",
                "<h1>T</h1><h2>S1</h2><h2>S2</h2><p>%s</p>" % WORDS_400)
    _write_page(d, "thin.html",
                "<h1>T</h1><h2>S1</h2><h2>S2</h2>"
                "<p data-m=\"executive summary\">one two</p>")
    _write_page(d, "nohead.html",
                "<p data-m=\"executive summary\">%s</p>" % WORDS_400)
    _write_page(d, "empty.html",
                "<h1 data-m=\"executive summary\"></h1>"
                "<script>var x = 1;</script>")
    _write_page(d, "boundary.html",
                "<h1>T</h1><h2>S1</h2><h2>S2</h2><p>Executive summary</p>"
                "<p>%s</p>" % ("one two three four five " * 40))
    a = RC.audit(d)
    assert a["pages"] == 6
    assert a["law_counts"] == {
        "R1 page_without_headings": 1,
        "R2 body_words_zero": 1,
        "R3 section_density_thin": 1,
        "R4 exec_summary_missing": 1,
    }, a["law_counts"]
    by_page = {c["page"]: c for c in a["cards"]}
    assert by_page["clean.html"]["findings"] == []
    assert by_page["boundary.html"]["findings"] == []  # density == 100.0 in band
    assert by_page["thin.html"]["findings"] == ["R3 section_density_thin"]
    assert by_page["nohead.html"]["findings"] == ["R1 page_without_headings"]
    assert by_page["empty.html"]["findings"] == ["R2 body_words_zero"]
    assert by_page["noexec.html"]["findings"] == ["R4 exec_summary_missing"]


def test_p3_law_primitives():
    # FK on a 6-word/1-sentence/6-syllable sentence: 0.39*6 + 11.8*1 - 15.59
    # = -1.45 -> clamped to 0.0
    assert RC.fk_grade_level("The cat sat on the mat.") == 0.0
    assert RC.reading_minutes(0) == 0
    assert RC.reading_minutes(230) == 1
    assert RC.reading_minutes(231) == 2
    assert RC.reading_minutes(460) == 2
    body = RC.strip_body("<p>a &amp; b</p><style>.x{y:z}</style>"
                         "<script>var q;</script>")
    assert body == "a & b", body
    assert RC.word_count("") == 0
    assert RC.sentence_count("") == 0
    assert RC.sentence_count("One. Two! Three?") == 3


def test_p4_determinism():
    a1 = RC.audit(ROOT)
    a2 = RC.audit(ROOT)
    assert json.dumps(a1, indent=2, sort_keys=True) == \
        json.dumps(a2, indent=2, sort_keys=True)
    assert RC.render_md(a1) == RC.render_md(a2)


def test_p5_cli_rc_and_reports(tmp_path):
    md = tmp_path / "cards.md"
    js = tmp_path / "cards.json"
    rc = RC.main(["--root", str(ROOT), "--md", str(md),
                  "--json", str(js), "--quiet"])
    assert rc == 2  # live site carries the 2 R4 findings
    assert md.is_file() and js.is_file()
    payload = json.loads(js.read_text())
    assert payload["schema"] == RC.SCHEMA
    assert payload["findings_total"] == 2
    clean = tmp_path / "clean"
    _write_page(clean, "ok.html",
                "<h1>T</h1><h2>S1</h2><h2>S2</h2><p>Exec Summary</p>"
                "<p>%s</p>" % WORDS_400)
    assert RC.main(["--root", str(clean), "--quiet"]) == 0


def test_p6_md_shape():
    a = RC.audit(ROOT)
    md = RC.render_md(a)
    assert md.splitlines()[0] == "# Case-study reading cards"
    assert "- schema: %s" % RC.SCHEMA in md
    assert "- pages: 6" in md
    assert "NOT-CLEAN" in md
    assert md.count("- findings: R4 exec_summary_missing") == 2
    for pg in ("qwen4-3toad-mtp-cache-agent914.html",
               "realtime-multimodal-agent-chat-and-fleet-orchestration.html"):
        assert "## %s" % pg in md
    assert "- reading_minutes:" in md
    assert "- fk_grade_level:" in md
    assert "- words_per_h2:" in md