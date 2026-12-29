import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import test_flake_index as cli  # noqa: E402


def rec(name, status, **kw):
    return {"testcase": name, "status": status, **kw}


def test_stable_vs_split_flake_scores():
    records = [rec("stable", "passed") for _ in range(3)] + [
        rec("split", s) for s in ("passed", "failed", "passed", "failed")]
    r = cli.score(records)
    assert r["per_test"]["stable"]["flake_score"] == 0.0
    assert r["per_test"]["stable"]["flaky"] is False
    assert r["per_test"]["split"]["flake_score"] == pytest.approx(1.0)
    assert r["per_test"]["split"]["flips"] == 3
    assert r["per_test"]["split"]["flaky"] is True
    assert r["n_flaky"] == 1 and r["mean_flake_score"] == pytest.approx(0.5)


def test_min_runs_and_skips_and_aliases():
    records = [
        rec("few", "passed"), rec("few", "failed"),  # n=2 < min_runs
        rec("skippy", "skipped"), rec("skippy", "skipped"),
        {"name": "alias", "result": "pass"}, {"name": "alias", "result": "error"},
        {"name": "alias", "result": "fail"},
        {"testcase": "bad", "status": "weird"}, {"status": "passed"},
    ]
    r = cli.score(records)
    assert r["per_test"]["few"]["flaky"] is False
    assert r["per_test"]["skippy"]["pass_rate"] is None
    assert r["per_test"]["skippy"]["flake_score"] is None
    assert r["per_test"]["alias"]["passes"] == 1 and r["per_test"]["alias"]["fails"] == 2
    assert r["total"] == 9 and r["usable"] == 7 and r["skipped"] == 2


def test_empty_input():
    r = cli.score([])
    assert r["unique_tests"] == 0 and r["mean_flake_score"] is None
    assert r["max_flake_score"] is None and r["per_test"] == {}


def test_cli_json_plain_missing_and_fail_on_flaky(tmp_path):
    p = tmp_path / "history.jsonl"
    p.write_text("\n".join(json.dumps(rec("t1", s)) for s in
                           ("passed", "failed", "passed")) + "\n", encoding="utf-8")
    script = str(Path(cli.__file__))
    j = subprocess.run([sys.executable, script, "--input", str(p), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0, j.stderr
    assert json.loads(j.stdout)["schema"] == "continuous/test-flake-index/v1"
    plain = subprocess.run([sys.executable, script, "--input", str(p)],
                           capture_output=True, text=True)
    assert plain.returncode == 0 and "n_flaky: 1" in plain.stdout
    flagged = subprocess.run([sys.executable, script, "--input", str(p),
                              "--fail-on-flaky"], capture_output=True, text=True)
    assert flagged.returncode == 2
    missing = subprocess.run([sys.executable, script, "--input",
                              str(tmp_path / "nope.jsonl")], capture_output=True, text=True)
    assert missing.returncode == 1
