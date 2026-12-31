import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import rubric_score_skew as cli  # noqa: E402


def rec(score, **kw):
    return {"id": "x", "score": score, **kw}


def test_symmetric_distribution_zero_skew():
    r = cli.score([rec(x) for x in [0.0, 0.25, 0.5, 0.75, 1.0]])
    assert r["mean"] == pytest.approx(0.5)
    assert r["median"] == pytest.approx(0.5)
    assert r["skewness"] == pytest.approx(0.0, abs=1e-12)
    assert r["ceiling_rate"] == pytest.approx(0.2)
    assert r["floor_rate"] == pytest.approx(0.2)
    assert r["saturation_flag"] is True  # 0.2 >= 0.20 threshold


def test_right_skew_and_ceiling_saturation():
    # Mass at ceiling, one low outlier -> negative (left) skew.
    r = cli.score([rec(1.0) for _ in range(4)] + [rec(0.0)])
    assert r["skewness"] < 0
    assert r["ceiling_rate"] == pytest.approx(0.8)
    assert r["saturation_flag"] is True
    # Mass at floor, one high outlier -> positive skew.
    r2 = cli.score([rec(0.0) for _ in range(4)] + [rec(1.0)])
    assert r2["skewness"] > 0 and r2["floor_rate"] == pytest.approx(0.8)


def test_degenerate_and_skips():
    assert cli.score([rec(0.5), rec(0.5), rec(0.5)])["skewness"] is None  # std 0
    assert cli.score([rec(0.5), rec(0.6)])["skewness"] is None  # n < 3
    r = cli.score([rec(0.5), {"id": "bad", "score": "high"},
                   {"id": "bool", "score": True}, {"id": "none"}])
    assert r["total"] == 4 and r["usable"] == 1 and r["skipped"] == 3
    assert cli.score([])["mean"] is None


def test_per_rubric_breakdown_and_custom_bounds():
    records = [rec(5, rubric="clarity"), rec(5, rubric="clarity"),
               rec(1, rubric="clarity"), rec(3, rubric="tone")]
    r = cli.score(records, lo=1.0, hi=5.0)
    assert r["per_rubric"]["clarity"]["n"] == 3
    assert r["per_rubric"]["clarity"]["ceiling_rate"] == pytest.approx(2 / 3)
    assert r["per_rubric"]["tone"]["n"] == 1
    assert r["ceiling_rate"] == pytest.approx(0.5)


def test_cli_json_plain_missing_and_fail_on_saturation(tmp_path):
    p = tmp_path / "scores.jsonl"
    p.write_text(json.dumps(rec(1.0)) + "\n" + json.dumps(rec(1.0)) + "\n",
                 encoding="utf-8")
    script = str(Path(cli.__file__))
    j = subprocess.run([sys.executable, script, "--input", str(p), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0, j.stderr
    assert json.loads(j.stdout)["schema"] == "continuous/rubric-score-skew/v1"
    plain = subprocess.run([sys.executable, script, "--input", str(p)],
                           capture_output=True, text=True)
    assert plain.returncode == 0 and "ceiling_rate: 1.0000" in plain.stdout
    sat = subprocess.run([sys.executable, script, "--input", str(p),
                          "--fail-on-saturation"], capture_output=True, text=True)
    assert sat.returncode == 2
    missing = subprocess.run([sys.executable, script, "--input",
                              str(tmp_path / "nope.jsonl")], capture_output=True, text=True)
    assert missing.returncode == 1
