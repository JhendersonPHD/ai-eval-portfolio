"""W259 pins for scripts/ci_workflow_duration_budget_cli.py.

Five tests: T1 within-budget PASS, T2 over-budget + skipped step, B4 stale
budget key, fail-closed rc 2, byte-deterministic output + B5 unparseable.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLI = ROOT / "scripts" / "ci_workflow_duration_budget_cli.py"

T1 = {"workflow_name": "ci", "total_ms": 100000,
      "job_ms": [{"name": "gate", "duration_ms": 100000, "steps_ms": [
          {"step": "checkout", "duration_ms": 4000},
          {"step": "slow", "duration_ms": 60000},
          {"step": "test", "duration_ms": 36000}]}]}

T2 = {"jobs": [{"name": "deploy", "started_at": "2026-12-24T10:00:00Z",
                "completed_at": "2026-12-24T10:02:00Z", "steps": [
                    {"name": "setup", "started_at": "2026-12-24T10:00:00Z",
                     "completed_at": "2026-12-24T10:00:30Z",
                     "conclusion": "success"},
                    {"name": "build", "started_at": "2026-12-24T10:00:30Z",
                     "completed_at": "2026-12-24T10:02:00Z",
                     "conclusion": "success"},
                    {"name": "maybe", "started_at": "", "completed_at": "",
                     "conclusion": "skipped"}]}]}


def run(tmp: Path, timings: dict, budgets: dict, *extra: str):
    (tmp / "t.json").write_text(json.dumps(timings), encoding="utf-8")
    (tmp / "b.json").write_text(json.dumps(budgets), encoding="utf-8")
    md, out = tmp / "r.md", tmp / "r.json"
    proc = subprocess.run(
        [sys.executable, str(CLI), "--timings", str(tmp / "t.json"),
         "--budgets", str(tmp / "b.json"), "--md", str(md),
         "--out-json", str(out), "--quiet", *extra],
        capture_output=True, text=True, check=False)
    return proc, md, out


def test_t1_within_budget_passes(tmp_path):
    proc, md, out = run(tmp_path, T1, {"gate/slow": 90, "gate/test": 60,
                                       "gate/checkout": 10, "gate": 130})
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/ci-duration-budget/v1"
    assert payload["findings"] == []
    assert payload["stats"]["run_total_s"] == 100.0
    text = md.read_text(encoding="utf-8")
    assert "# CI duration budget — `ci`" in text
    assert "slow" in text and "ok" in text


def test_t2_over_budget_and_skipped_step(tmp_path):
    proc, md, out = run(tmp_path, T2, {"deploy/build": {"max_s": 60},
                                       "deploy/setup": 40, "deploy": 200})
    assert proc.returncode == 1
    payload = json.loads(out.read_text(encoding="utf-8"))
    laws = {f["law"]: f["target"] for f in payload["findings"]}
    assert laws == {"B1": "deploy/build"}          # 90s > 60s budget
    alaws = {a["law"] for a in payload["advisories"]}
    assert {"A1", "A4"} <= alaws                   # dominant + skipped
    targets = {a["target"] for a in payload["advisories"] if a["law"] == "A4"}
    assert "deploy/maybe" in targets
    assert "maybe" not in json.dumps(payload["findings"])


def test_stale_budget_key_is_finding(tmp_path):
    proc, _, out = run(tmp_path, T1, {"gate/slow": 90, "gate/test": 90,
                                       "gate/checkout": 90,
                                       "gate/renamed-away": 5})
    assert proc.returncode == 1
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert [f["target"] for f in payload["findings"]] == ["gate/renamed-away"]
    assert payload["findings"][0]["law"] == "B4"


def test_fail_closed_rc2(tmp_path):
    (tmp_path / "t.json").write_text(json.dumps({"jobs": {"nope": 1}}),
                                     encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--timings",
                           str(tmp_path / "t.json")],
                          capture_output=True, text=True, check=False)
    assert proc.returncode == 2 and "neither" in proc.stderr
    proc = subprocess.run([sys.executable, str(CLI), "--timings",
                           str(tmp_path / "missing.json")],
                          capture_output=True, text=True, check=False)
    assert proc.returncode == 2 and "not found" in proc.stderr


def test_deterministic_bytes_and_b5(tmp_path):
    bad = {"jobs": [{"name": "j", "steps": [
        {"name": "x", "started_at": "2026-12-24T10:00:00Z",
         "completed_at": "garbage", "conclusion": "success"}]}]}
    proc, md1, out1 = run(tmp_path, bad, {"j/x": 5})
    assert proc.returncode == 1
    payload = json.loads(out1.read_text(encoding="utf-8"))
    assert {f["law"] for f in payload["findings"]} == {"B5"}
    md2, out2 = tmp_path / "r2.md", tmp_path / "r2.json"
    subprocess.run([sys.executable, str(CLI), "--timings",
                    str(tmp_path / "t.json"), "--budgets",
                    str(tmp_path / "b.json"), "--md", str(md2),
                    "--out-json", str(out2), "--quiet"],
                   capture_output=True, text=True, check=False)
    assert md1.read_bytes() == md2.read_bytes()
    assert out1.read_bytes() == out2.read_bytes()
