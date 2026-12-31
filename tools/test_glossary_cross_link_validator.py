import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from glossary_cross_link_validator import (  # noqa: E402
    heading_slugs, load_glossary, main, slugify, validate_file)


def _fixture(tmp_path):
    glossary = tmp_path / "glossary.json"
    glossary.write_text(json.dumps({"terms": [
        {"term": "Cohen's kappa", "aliases": ["kappa"]},
        {"term": "Wilson CI", "aliases": ["wilson interval"]},
    ]}))
    target = tmp_path / "glossary.md"
    target.write_text("# Cohen's kappa\n\nDefinition.\n\n## Wilson CI\n\nDefinition.\n")
    doc = tmp_path / "case.md"
    doc.write_text(
        "[kappa](glossary.md#cohens-kappa)\n"
        "[Wilson interval](glossary.md#wilson-interval)\n"
        "[gone](glossary.md#no-such-term)\n"
        "[missing](nope.md#cohens-kappa)\n"
        "[self](#cohens-kappa)\n"
        "[other](glossary.md#wilson-ci)\n"
        "```\n[ignored](glossary.md#nope)\n```\n")
    return glossary, target, doc


def test_slugify_github_style():
    assert slugify("Cohen's kappa") == "cohens-kappa"
    assert slugify("Wilson CI") == "wilson-ci"
    assert slugify("Part 4 — 3-D Pareto") == "part-4--3-d-pareto"


def test_load_glossary_and_heading_slugs(tmp_path):
    glossary, target, _ = _fixture(tmp_path)
    terms, aliases = load_glossary(glossary)
    assert terms == {"cohens-kappa", "wilson-ci"}
    assert aliases == {"kappa", "wilson-interval"}
    assert heading_slugs(target.read_text()) == {"cohens-kappa", "wilson-ci"}


def test_validate_file_statuses(tmp_path):
    glossary, _, doc = _fixture(tmp_path)
    terms, aliases = load_glossary(glossary)
    rows = validate_file(doc, terms, aliases)
    assert [(r["status"], r["kind"]) for r in rows] == [
        ("ok", "glossary"), ("missing_anchor", "glossary"), ("missing_anchor", "other"),
        ("missing_file", "glossary"), ("missing_anchor", "glossary"), ("ok", "glossary")]


def test_main_exit_codes_and_json(tmp_path, capsys):
    glossary, _, doc = _fixture(tmp_path)
    assert main([str(doc), "--glossary", str(glossary), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["summary"] == {"links": 6, "glossary": 5, "missing_file": 1, "missing_anchor": 3}
    assert main([str(doc), "--glossary", str(tmp_path / "nope.json")]) == 2
