import pytest

from ft7_stat_chk_r19 import (
    StatChkError, check_claim, check_claims, is_grounded_source,
    render_markdown, source_issues,
)

CLAIMS = [
    {"id": "cs13", "claim": "85.42% grounding", "value": 0.8542,
     "source": "runs/vlm-grounding-eval/results.json"},
    {"id": "cs10", "claim": "60 cases", "value": 60,
     "source_path": "runs/meta-mcp-firewall/raw/cases.jsonl"},
    {"id": "bare", "claim": "no source"},
    {"id": "placeholder", "claim": "TBD source", "source": "runs/TODO.json"},
    {"id": "ext", "claim": "no extension", "source": "runs/results"},
    {"id": "badval", "claim": "string value", "value": "85%",
     "source": "runs/x/results.json"},
]


def test_source_concreteness():
    assert source_issues("runs/vlm-grounding-eval/results.json") == []
    assert source_issues(None) == ["missing_source"]
    assert source_issues("https://example.com/x.json") == ["not_relative_path"]
    assert "placeholder" in source_issues("runs/<name>.json")
    assert "no_known_extension" in source_issues("runs/results")
    assert is_grounded_source("runs/x/results.json") is True
    assert is_grounded_source("runs/x/results.json", artifacts={"runs/x/results.json"})
    assert not is_grounded_source("runs/x/results.json", artifacts={"runs/other.json"})


def test_check_claims_census():
    report = check_claims(CLAIMS)
    assert report["total"] == 6 and report["grounded"] == 2
    assert report["coverage_percent"] == 33.3 and report["ok"] is False
    by_id = {c["id"]: c for c in report["claims"]}
    assert by_id["cs10"]["status"] == "grounded"  # source_path alias
    assert by_id["bare"]["issues"] == ["missing_source"]
    assert by_id["badval"]["issues"] == ["value_not_numeric"]
    assert "cs13" in render_markdown(report)


def test_artifact_membership_and_validation():
    report = check_claims(CLAIMS[:2], artifacts={"runs/vlm-grounding-eval/results.json"})
    assert report["claims"][1]["issues"] == ["missing_artifact"]
    assert check_claim({"id": "x", "artifact": "runs/a.csv"})["status"] == "grounded"
    with pytest.raises(StatChkError):
        check_claims([{"id": "dup", "source": "a.json"}, {"id": "dup", "source": "b.json"}])
    with pytest.raises(StatChkError):
        check_claim({"source": "a.json"})
    with pytest.raises(StatChkError):
        check_claims("not a list")
    with pytest.raises(StatChkError):
        render_markdown({"schema": "nope"})
