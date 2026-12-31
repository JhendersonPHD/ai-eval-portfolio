import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from case_study_schema_validator import (  # noqa: E402
    build_report, collect, extract_frontmatter, main, validate_card,
)

GOOD = {"title": "Citation Entailment Pareto", "metric": "recall 0.91 at depth 3",
        "repo": "https://github.com/example/entailment", "license": "MIT"}


def test_validate_card_good_and_aliases():
    assert validate_card(GOOD) == ([], [])
    assert validate_card({"headline": "X", "headline_metric": {"value": "0.91",
                               "source": "runs/x.json"}, "github": "https://x.test/r",
                               "licence": "Apache-2.0"}) == ([], [])


def test_validate_card_missing_and_bad_values():
    missing, errors = validate_card({"title": "Only a title"})
    assert missing == ["metric", "repo", "license"] and errors == []
    _, errors = validate_card({**GOOD, "repo": "github.com/no-scheme"})
    assert errors == ["repo: not an http(s) URL: 'github.com/no-scheme'"]
    _, errors = validate_card({**GOOD, "metric": {"value": "0.91"}})
    assert errors == ["metric: needs a value and a source/url"]
    _, errors = validate_card({**GOOD, "license": "GPL-3.0"}, allowed_licenses={"MIT"})
    assert errors == ["license: 'GPL-3.0' not in allowed set"]


def test_frontmatter_parse():
    text = "---\ntitle: Case B\nmetric: 43.6% live acceptance\n" \
           "repo: https://github.com/example/b\nlicense: MIT\n---\n# B\n"
    assert extract_frontmatter(text)["license"] == "MIT"
    assert extract_frontmatter("# no fence\ntitle: X") == {}


def test_build_report_sorted_counts():
    report = build_report([("zeta", GOOD), ("alpha", {"title": "A"})])
    assert report["card_count"] == 2 and report["valid"] == 1 and report["invalid"] == 1
    assert [r["id"] for r in report["cards"]] == ["alpha", "zeta"]


def test_main_exit_codes_and_json(tmp_path, capsys):
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"studies": [{**GOOD, "slug": "a"}]}))
    assert main([str(good)]) == 0
    assert "1/1 cards valid" in capsys.readouterr().out
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"entries": [{"id": "b", "title": "B"}]}))
    assert main([str(bad), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["cards"][0]["missing"] == [
        "metric", "repo", "license"]
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(good), "--licenses", "MIT"]) == 0


def test_collect_merges_markdown(tmp_path):
    md = tmp_path / "case-c.md"
    md.write_text("---\ntitle: C\nmetric: 99.0% accuracy\n"
                  "repo: https://github.com/example/c\nlicense: MIT\n---\n# C\n")
    cards, error = collect([md])
    assert error is None and cards[0][0] == "case-c"
    assert validate_card(cards[0][1]) == ([], [])
