import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import rubric_balance as cli  # noqa: E402


def rec(difficulty, control, **kw):
    return {"id": "x", "difficulty": difficulty, "control": control, **kw}


def test_balanced_suite():
    records = [rec("easy", "positive"), rec("medium", "positive"),
               rec("hard", "positive"), rec("easy", "negative"),
               rec("medium", "negative"), rec("hard", "negative")]
    r = cli.score(records)
    assert r["difficulty_counts"] == {"easy": 2, "medium": 2, "hard": 2}
    assert r["difficulty_imbalance"] == pytest.approx(0.0)
    assert r["negative_share"] == pytest.approx(0.5)
    assert r["balanced"] is True


def test_skewed_and_missing_negative():
    records = [rec("easy", "positive") for _ in range(4)]
    r = cli.score(records)
    assert r["difficulty_imbalance"] == pytest.approx(1.0)  # 1.0 - 0.0
    assert r["skewed"] is True and r["missing_negative"] is True
    assert r["balanced"] is False
    assert cli.score(records, skew_threshold=1.01)["skewed"] is False
    assert cli.score(records, min_negative=0)["missing_negative"] is False


def test_aliases_and_skips():
    records = [
        {"id": "a", "level": "Hard", "is_negative": True},
        {"id": "b", "difficulty": "medium", "control_type": "neutral"},
        {"id": "c", "difficulty": "extreme", "control": "positive"},
        {"id": "d", "difficulty": "easy"},
        {"id": "e", "control": "negative"},
    ]
    r = cli.score(records)
    assert r["total"] == 5 and r["usable"] == 2 and r["skipped"] == 3
    assert r["control_counts"]["negative"] == 1
    assert r["control_counts"]["neutral"] == 1


def test_empty_input():
    r = cli.score([])
    assert r["usable"] == 0 and r["difficulty_imbalance"] == 0.0
    assert r["balanced"] is False  # no negative controls


def test_cli_json_plain_missing_and_fail_on_issue(tmp_path):
    p = tmp_path / "suite.jsonl"
    p.write_text(json.dumps(rec("easy", "positive")) + "\n", encoding="utf-8")
    script = str(Path(cli.__file__))
    j = subprocess.run([sys.executable, script, "--input", str(p), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0, j.stderr
    assert json.loads(j.stdout)["schema"] == "continuous/rubric-balance/v1"
    plain = subprocess.run([sys.executable, script, "--input", str(p)],
                           capture_output=True, text=True)
    assert plain.returncode == 0 and "balanced: false" in plain.stdout
    issue = subprocess.run([sys.executable, script, "--input", str(p),
                            "--fail-on-issue"], capture_output=True, text=True)
    assert issue.returncode == 2
    missing = subprocess.run([sys.executable, script, "--input",
                              str(tmp_path / "nope.jsonl")], capture_output=True, text=True)
    assert missing.returncode == 1
