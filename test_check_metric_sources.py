import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "cms", pathlib.Path(__file__).parent / "scripts" / "check_metric_sources.py")
CMS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CMS)

GOOD = """# Case Study X — A Real Title

**Repo path:** `case-studies/good.md`
**Artifact path:** `runs/good/`

## Executive Summary

Measured 42.1% accuracy against a 10.0% baseline across 3 runs.

| Model | Accuracy |
|---|---|
| baseline | 10.0% |
| ours | 42.1% |
"""


def _write(tmp_path, name, text, make_artifact=True):
    d = tmp_path / "case-studies"
    d.mkdir(exist_ok=True)
    if make_artifact:
        (tmp_path / "runs" / "good").mkdir(parents=True, exist_ok=True)
    p = d / name
    p.write_text(text, encoding="utf-8")
    return p


def test_grounded_case_study_passes(tmp_path):
    failures, stats = CMS.check_case_study(_write(tmp_path, "good.md", GOOD))
    assert failures == []
    assert stats["metric_claims"] >= 3 and stats["numeric_tables"] == 1


def test_missing_artifact_and_table(tmp_path):
    text = ("# Case Study X\n\n## Executive Summary\n\n"
            "Measured 42.1% accuracy.\n")
    failures, _ = CMS.check_case_study(
        _write(tmp_path, "bare.md", text, make_artifact=False))
    assert {f for f, _ in failures} == {"artifact", "table"}


def test_no_metric_claims(tmp_path):
    text = ("# Case Study X\n\n**Artifact path:** `runs/good/`\n\n"
            "## Executive Summary\n\nNo numbers here at all.\n\n"
            "| A | B |\n|---|---|\n| x | y |\n")
    failures, stats = CMS.check_case_study(_write(tmp_path, "plain.md", text))
    assert stats["metric_claims"] == 0
    assert ("claims", "no metric-like numeric claims found") in failures


def test_fenced_numbers_ignored(tmp_path):
    text = GOOD + "\n```\n99.9% fake number in a fence\n```\n"
    _, stats = CMS.check_case_study(_write(tmp_path, "good.md", text))
    assert stats["metric_claims"] < 10  # fence content not counted


def test_check_dir_and_main(tmp_path, capsys):
    _write(tmp_path, "good.md", GOOD)
    _write(tmp_path, "bare.md", "# X\n\n## Executive Summary\n\n42.1%.\n",
           make_artifact=False)
    results = CMS.check_dir(tmp_path / "case-studies")
    assert len(results) == 2
    assert CMS.main([str(tmp_path / "case-studies")]) == 1
    assert "case studies checked: 2" in capsys.readouterr().out


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
