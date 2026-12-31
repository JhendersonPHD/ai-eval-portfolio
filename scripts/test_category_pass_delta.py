import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import category_pass_delta as cli  # noqa: E402


def rec(category, passed, **kw):
    return {"category": category, "passed": passed, **kw}


def test_regression_improvement_and_overall():
    base = [rec("math", True), rec("math", True), rec("code", False)]
    cand = [rec("math", True), rec("math", False), rec("code", True)]
    rows = {r["category"]: r for r in cli.compare(base, cand)["rows"]}
    assert rows["math"]["delta"] == pytest.approx(-0.5)
    assert rows["math"]["flag"] == "regression"
    assert rows["code"]["delta"] == pytest.approx(1.0)
    assert rows["code"]["flag"] == "improvement"
    assert rows["OVERALL"]["baseline_pass_rate"] == pytest.approx(2 / 3)
    assert rows["OVERALL"]["candidate_pass_rate"] == pytest.approx(2 / 3)


def test_one_sided_and_min_n():
    base = [rec("math", True), rec("legacy", True)]
    cand = [rec("math", False), rec("new", True)]
    rows = {r["category"]: r for r in cli.compare(base, cand)["rows"]}
    assert rows["legacy"]["flag"] == "only-baseline" and rows["legacy"]["delta"] is None
    assert rows["new"]["flag"] == "only-candidate"
    # min_n=2 suppresses flags for single-item categories
    assert rows["math"]["flag"] == "regression"
    rows2 = {r["category"]: r for r in cli.compare(base, cand, min_n=2)["rows"]}
    assert rows2["math"]["flag"] == "stable"


def test_aliases_and_markdown_render():
    base = [{"task": "math", "status": "pass"}, {"task": "math", "correct": 0}]
    cand = [{"task": "math", "status": "fail"}, {"task": "math", "ok": True}]
    result = cli.compare(base, cand)
    md = cli.render_markdown(result)
    assert "| math | 2 | 2 | 0.5000 | 0.5000 | +0.0% | stable |" in md
    assert "| OVERALL |" in md


def _write(tmp_path, name, records):
    p = tmp_path / name
    p.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    return p


def test_cli_json_markdown_missing_and_fail_on_regression(tmp_path):
    base = _write(tmp_path, "base.jsonl", [rec("math", True), rec("math", True)])
    cand = _write(tmp_path, "cand.jsonl", [rec("math", True), rec("math", False)])
    script = str(Path(cli.__file__))
    j = subprocess.run([sys.executable, script, "--baseline", str(base),
                        "--candidate", str(cand), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0, j.stderr
    assert json.loads(j.stdout)["schema"] == "continuous/category-pass-delta/v1"
    md = subprocess.run([sys.executable, script, "--baseline", str(base),
                         "--candidate", str(cand)], capture_output=True, text=True)
    assert md.returncode == 0 and "| math | 2 | 2 | 1.0000 | 0.5000 | -50.0% | regression |" in md.stdout
    flagged = subprocess.run([sys.executable, script, "--baseline", str(base),
                              "--candidate", str(cand), "--fail-on-regression"],
                             capture_output=True, text=True)
    assert flagged.returncode == 2
    missing = subprocess.run([sys.executable, script, "--baseline",
                              str(tmp_path / "nope.jsonl"), "--candidate", str(cand)],
                             capture_output=True, text=True)
    assert missing.returncode == 1
