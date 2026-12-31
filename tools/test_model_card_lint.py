import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "mcl", pathlib.Path(__file__).parent / "model_card_lint.py")
MCL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MCL)

COMPLETE = """# Example Model

## Benchmark Results
Accuracy 0.91 on the held-out set.

## Limitations
Fails on long inputs.

## Datasets
Trained on the public eval corpus.
"""


def test_complete_card_is_clean():
    assert MCL.lint_text(COMPLETE) == []


def test_missing_and_empty_sections():
    text = "# Model\n\n## Benchmarks\n\n## Datasets\nCorpus.\n"
    issues = MCL.lint_text(text)
    assert "missing section matching 'limitation'" in issues
    assert any("section 'Benchmarks'" in i and "0 content line(s)" in i
               for i in issues)


def test_keyword_matching_is_case_insensitive_and_substring():
    text = ("# M\n\n## BENCHMARK RESULTS\nx\n\n## Known Limitations\nx\n\n"
            "## Training Data & Datasets\nx\n")
    assert MCL.lint_text(text) == []


def test_fenced_example_headings_do_not_count():
    text = ("# M\n\n```md\n## Benchmarks\n## Limitations\n## Datasets\n```\n")
    assert MCL.lint_text(text) == [
        "missing section matching 'benchmark'",
        "missing section matching 'limitation'",
        "missing section matching 'dataset'",
    ]


def test_duplicate_heading_and_min_content_lines():
    text = COMPLETE + "\n## Benchmark Results\nMore.\n"
    assert any("duplicate heading" in i for i in MCL.lint_text(text))
    short = ("# M\n\n## Benchmarks\none line\n\n## Limitations\none line\n\n"
             "## Datasets\none line\n")
    assert len(MCL.lint_text(short, min_content_lines=2)) == 3


def test_extra_require_keyword(tmp_path):
    card = tmp_path / "card.md"
    card.write_text(COMPLETE)
    assert MCL.lint_file(card) == []
    assert MCL.lint_file(card, required=MCL.DEFAULT_REQUIRED + ("license",)) == [
        "missing section matching 'license'"]


def test_main_root_scan_and_exit_codes(tmp_path, capsys):
    (tmp_path / "good.md").write_text(COMPLETE)
    (tmp_path / "bad.md").write_text("# Bad\n")
    assert MCL.main([str(tmp_path)]) == 1
    assert "missing section matching 'benchmark'" in capsys.readouterr().out
    assert MCL.main([str(tmp_path / "good.md")]) == 0
    assert MCL.main([str(tmp_path / "missing.md")]) == 2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
