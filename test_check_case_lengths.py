import importlib.util
import json
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "ccl", pathlib.Path(__file__).parent / "scripts" / "check_case_lengths.py")
CCL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CCL)

GOOD = ("# Case Study X\n\n**Audience:** someone\n\n"
        "Lead summary with a measured 42% improvement and a second "
        "short sentence here. It stays crisp and scannable for readers.\n\n"
        "## Context\n\nBody.\n")


def test_lead_extraction_and_metrics():
    r = CCL.audit_text(GOOD)
    assert r["source"] == "lead"
    assert r["word_count"] > 0
    assert r["has_digit"] is True
    assert r["flags"] == []


def test_executive_summary_preferred_over_lead():
    text = ("# Case Study X\n\nLead prose that should be ignored entirely.\n\n"
            "## Executive Summary\n\n"
            "Summary with 7 measured results and no other sections here.\n\n"
            "## Context\n\nBody.\n")
    r = CCL.audit_text(text)
    assert r["source"] == "executive_summary"
    assert "ignored" not in json.dumps(r)


def test_flags_under_min_over_max_no_digit():
    short = "# X\n\nToo short.\n\n## Context\n\nBody.\n"
    assert "under_min" in CCL.audit_text(short)["flags"]
    long = "# X\n\n" + ("word " * 30) + "\n\n## Context\n\nBody.\n"
    assert "over_max" in CCL.audit_text(long, max_words=10)["flags"]
    assert "no_digit" in CCL.audit_text(long, max_words=100)["flags"]


def test_long_sentence_flag():
    text = ("# X\n\n" + " ".join(["word"] * 60) + ".\n\n"
            "## Context\n\nBody.\n")
    r = CCL.audit_text(text, max_sentence_words=50)
    assert r["longest_sentence_words"] == 60
    assert "long_sentence" in r["flags"]


def test_empty_summary():
    r = CCL.audit_text("# X\n\n## Context\n\nBody.\n")
    assert r["word_count"] == 0
    assert r["flags"] == ["empty"]


def test_main_json_and_strict(tmp_path, capsys):
    p = tmp_path / "cs.md"
    p.write_text(GOOD)
    assert CCL.main([str(p), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["checked"] == 1
    assert report["totals"]["over_max"] == 0
    assert CCL.main([str(p), "--strict"]) == 0
    p.write_text("# X\n\nShort.\n\n## Context\n\nBody.\n")
    assert CCL.main([str(p), "--strict"]) == 1


def test_main_live_case_studies(capsys):
    assert CCL.main(["--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["checked"] == 33
    assert all(15 <= r["word_count"] <= 500 for r in report["files"])


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
