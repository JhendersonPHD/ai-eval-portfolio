import importlib.util
import json
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "pdr", pathlib.Path(__file__).parent / "prompt_diff_report.py")
PDR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PDR)


def test_summary_counts_and_similarity():
    before = "Answer the question.\nUse only the context.\nBe brief.\n"
    after = "Answer the question.\nUse only the provided context.\n"
    summary = PDR.diff_summary(before, after)
    assert summary["before_lines"] == 3 and summary["after_lines"] == 2
    assert summary["line_delta"] == -1
    assert summary["word_delta"] == -1  # "Be brief." (2) vs "provided" (1)
    assert summary["identical"] is False
    assert 0 < summary["similarity_ratio"] < 1
    assert summary["hunks"] >= 1
    assert PDR.diff_summary(before, before)["identical"] is True


def test_render_markdown_replace_and_insert():
    before = "Keep this line.\nOld instruction.\n"
    after = "Keep this line.\nNew instruction.\nAdded line.\n"
    report = PDR.render_markdown(before, after, context=0)
    assert "| ~ | 2 | Old instruction. | 2 | New instruction. |" in report
    assert "| ~ |  |  | 3 | Added line. |" in report
    assert "Similarity ratio:" in report


def test_render_markdown_escapes_pipes_and_skip_row():
    before = "\n".join(f"unchanged {i}" for i in range(10)) + "\n"
    after = (before.replace("unchanged 0", "changed | pipe")
                     .replace("unchanged 9", "changed tail"))
    report = PDR.render_markdown(before, after, context=0)
    assert "changed \\| pipe" in report
    assert "unchanged lines" in report  # gap collapsed


def test_render_identical_and_bad_context():
    assert PDR.render_markdown("same\n", "same\n").endswith(
        "No differences.\n")
    with pytest.raises(ValueError):
        PDR.render_markdown("a\n", "b\n", context=-1)


def test_main_md_json_and_missing(tmp_path, capsys):
    before = tmp_path / "base.txt"
    after = tmp_path / "cand.txt"
    before.write_text("Answer.\nBe brief.\n")
    after.write_text("Answer.\nBe concise.\n")
    out = tmp_path / "report.md"
    assert PDR.main(["--before", str(before), "--after", str(after),
                     "--output", str(out)]) == 0
    assert "# Prompt diff report" in out.read_text()
    assert PDR.main(["--before", str(before), "--after", str(after),
                     "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["before_lines"] == 2 and data["after_lines"] == 2
    assert PDR.main(["--before", str(tmp_path / "nope.txt"),
                     "--after", str(after)]) == 2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
