"""Behavior tests for tools/build_glossary.py — the wave-307 glossary builder.

Laws under test (one test per behavior):
  * built-in default glossary renders with zero --json
  * rows sorted case-insensitively by term
  * row id = slug anchor (term-pass@k -> term-pass-k); slug collisions
    between DIFFERENT casefolds get -2 suffixes
  * html escaping of <, &, quotes in every text cell
  * validation issues: empty_term, empty_definition, duplicate_term
    (casefold law, first wins), not_an_object, not_a_string
  * issues never block rendering of the valid rows
  * {"terms": [...]} wrapper accepted; bare array accepted
  * category defaults to "General" and lands in data-category
  * --title / --caption render
  * search controls: input#glossary-search, aria-live count region,
    tbody#glossary-body, embedded vanilla JS filter
  * zero CDN law: no <script src>, no <link>, no @import, no "cdn"
  * see_also (str or list) rendered; source URL as rel="noopener" link
  * rc laws: 0 clean / 2 issues / 1 bad input; --out file; --report JSON
  * th scope="col" header + th scope="row" headwords

Fixtures are tmp_path-only (no live-census pin); the tool is loaded via a
unique importlib spec per the suite's basename-collision law.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "w307_build_glossary", REPO / "tools" / "build_glossary.py")
bg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bg)

slugify = bg.slugify
load_terms = bg.load_terms
validate = bg.validate
render = bg.render
main = bg.main


def _write_json(root: Path, name: str, payload) -> Path:
    p = root / name
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def _kinds(issues, kind):
    return [i for i in issues if i["kind"] == kind]


# ------------------------------------------------------------ default law


def test_default_glossary_renders_without_json(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    assert 'class="glossary-table"' in out
    assert out.count('<th scope="row">') == 6
    assert "pass@k" in out and "ELO rating" in out


# ------------------------------------------------------------- order law


def test_rows_sorted_case_insensitively():
    rows, issues = validate([
        {"term": "zebra", "definition": "d"},
        {"term": "Alpha", "definition": "d"},
        {"term": "monkey", "definition": "d"}])
    assert issues == []
    assert [r["term"] for r in rows] == ["Alpha", "monkey", "zebra"]


# -------------------------------------------------------------- id laws


def test_slug_anchor_ids():
    assert slugify("pass@k") == "pass-k"
    assert slugify("  Hello, World!  ") == "hello-world"
    assert slugify("???") == "term"


def test_row_ids_and_collision_suffix(tmp_path):
    rows, issues = validate([
        {"term": "Foo Bar", "definition": "d"},
        {"term": "foo-bar", "definition": "d"}])
    assert issues == []
    ids = [r["id"] for r in rows]
    assert ids == ["term-foo-bar", "term-foo-bar-2"]


# ---------------------------------------------------------- escape laws


def test_html_escaping():
    rows, _ = validate([{"term": "A<B", "definition": 'x & "y" <z>'}])
    out = render(rows)
    assert "A&lt;B" in out
    assert "x &amp; &quot;y&quot; &lt;z&gt;" in out
    assert "<script>A" not in out


# --------------------------------------------------------- issue laws


def test_empty_term_issue():
    _, issues = validate([{"term": "   ", "definition": "d"}])
    assert len(_kinds(issues, "empty_term")) == 1


def test_empty_and_missing_definition_issues():
    _, issues = validate([
        {"term": "a", "definition": "  "},
        {"term": "b"}])
    assert len(_kinds(issues, "empty_definition")) == 2


def test_duplicate_term_casefold_first_wins():
    rows, issues = validate([
        {"term": "BLEU", "definition": "first"},
        {"term": "bleu", "definition": "second"}])
    dup = _kinds(issues, "duplicate_term")
    assert len(dup) == 1 and dup[0]["term"] == "bleu"
    assert len(rows) == 1 and rows[0]["definition"] == "first"


def test_not_an_object_issue():
    _, issues = validate(["just a string", 42])
    assert len(_kinds(issues, "not_an_object")) == 2


def test_not_a_string_term_issue():
    _, issues = validate([{"term": 42, "definition": "d"}])
    assert len(_kinds(issues, "empty_term")) == 1


def test_issues_do_not_block_valid_rows():
    rows, issues = validate([
        {"term": "ok", "definition": "d"},
        {"term": "", "definition": "d"}])
    assert [r["term"] for r in rows] == ["ok"]
    assert len(issues) == 1


# --------------------------------------------------------- input laws


def test_terms_wrapper_accepted(tmp_path):
    p = _write_json(tmp_path, "g.json",
                    {"terms": [{"term": "T", "definition": "d"}]})
    entries = load_terms(p)
    assert entries == [{"term": "T", "definition": "d"}]


def test_bad_shape_raises(tmp_path):
    p = _write_json(tmp_path, "g.json", {"nope": 1})
    with pytest.raises(ValueError):
        load_terms(p)


# -------------------------------------------------------- render laws


def test_category_default_and_data_attribute():
    rows, _ = validate([{"term": "T", "definition": "d"}])
    out = render(rows)
    assert rows[0]["category"] == "General"
    assert 'data-category="General"' in out
    rows2, _ = validate([{"term": "T", "definition": "d",
                          "category": "Metrics"}])
    assert 'data-category="Metrics"' in render(rows2)


def test_title_and_caption_render():
    rows, _ = validate([{"term": "T", "definition": "d"}])
    out = render(rows, title="Eval A-Z", caption="My caption")
    assert '<h2 class="glossary-title">Eval A-Z</h2>' in out
    assert "<caption>My caption</caption>" in out


def test_search_controls_and_js_filter():
    rows, _ = validate([{"term": "T", "definition": "d"}])
    out = render(rows)
    assert 'id="glossary-search"' in out and 'type="search"' in out
    assert 'aria-live="polite"' in out and 'id="glossary-count"' in out
    assert '<tbody id="glossary-body">' in out
    assert "<script>(function(){" in out
    assert "addEventListener('input'" in out


def test_zero_cdn_law():
    rows, _ = validate([{"term": "T", "definition": "d"}])
    out = render(rows).lower()
    assert "<script src" not in out
    assert "<link" not in out
    assert "@import" not in out
    assert "cdn" not in out


def test_see_also_and_source_links():
    rows, _ = validate([{
        "term": "T", "definition": "d",
        "see_also": ["X", "Y"],
        "source": "https://example.com/t"}])
    out = render(rows)
    assert "X; Y" in out
    assert '<a href="https://example.com/t" rel="noopener">source</a>' in out


def test_th_scopes():
    rows, _ = validate([{"term": "T", "definition": "d"}])
    out = render(rows)
    assert '<th scope="col">Term</th>' in out
    assert '<th scope="row">T</th>' in out


# ------------------------------------------------------------ rc laws


def test_rc_laws_and_out_file(tmp_path, capsys):
    good = _write_json(tmp_path, "g.json",
                       [{"term": "T", "definition": "d"}])
    assert main(["--json", str(good)]) == 0
    capsys.readouterr()
    dirty = _write_json(tmp_path, "bad.json", [{"term": "", "definition": "d"}])
    assert main(["--json", str(dirty)]) == 2
    capsys.readouterr()
    out = tmp_path / "snippet.html"
    assert main(["--json", str(good), "--out", str(out)]) == 0
    assert "glossary-table" in out.read_text(encoding="utf-8")
    assert capsys.readouterr().out == ""
    assert main(["--json", str(tmp_path / "missing.json")]) == 1
    broken = tmp_path / "broken.json"
    broken.write_text("{nope", encoding="utf-8")
    assert main(["--json", str(broken)]) == 1


def test_report_flag_json(tmp_path, capsys):
    dirty = _write_json(tmp_path, "bad.json", [{"term": "", "definition": "d"}])
    assert main(["--json", str(dirty), "--report"]) == 2
    cap = capsys.readouterr()
    payload, _end = json.JSONDecoder().raw_decode(cap.err)
    assert payload["rows"] == 0
    assert payload["issues"][0]["kind"] == "empty_term"