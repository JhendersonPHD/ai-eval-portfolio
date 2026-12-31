import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from metric_grounding_lint import check_text, main  # noqa: E402


def test_bare_percent_flagged():
    assert check_text("Accuracy improved by 42% on the eval set.\n") == [
        {"line": 1, "claim": "42%", "missing": ["source/baseline"]}]


def test_source_tag_grounds_claim():
    assert check_text("Accuracy improved by 42% [source: runs/eval.json].\n") == []
    assert check_text("Accuracy improved by 42% (Smith, 2024).\n") == []
    assert check_text("Accuracy improved by 42% [see](https://example.com).\n") == []


def test_baseline_tag_grounds_claim():
    assert check_text("Accuracy improved by 42% vs baseline.\n") == []
    assert check_text("Latency fell 30% compared to the old pipeline.\n") == []
    assert check_text("Error rate dropped 12% [baseline: v1].\n") == []


def test_tag_in_other_sentence_does_not_ground():
    text = ("We improved accuracy by 42%. The baseline was measured in 2024.\n")
    assert len(check_text(text)) == 1


def test_require_both_demands_source_and_baseline():
    text = "Accuracy improved by 42% vs baseline.\n"
    assert check_text(text) == []
    assert check_text(text, require_both=True) == [
        {"line": 1, "claim": "42%", "missing": ["source"]}]


def test_percent_word_form_and_allow_regex():
    assert check_text("Failure rate was 12 percent.\n")[0]["claim"] == "12 percent"
    assert check_text("Failure rate was 12 percent.\n", allow=["failure"]) == []


def test_code_frontmatter_headings_skipped():
    text = ("---\ncoverage: 99%\n---\n# 100% coverage goal\n"
            "```\n42% in code\n```\nInline `42%` only.\n")
    assert check_text(text) == []


def test_cli_exit_codes_and_json(tmp_path, capsys):
    bad = tmp_path / "draft.md"
    bad.write_text("Accuracy improved by 42%.\n")
    assert main([str(bad)]) == 1
    assert "42%" in capsys.readouterr().out
    assert main([str(bad), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)[0]["missing"] == ["source/baseline"]
    assert main([str(tmp_path / "missing.md")]) == 2
