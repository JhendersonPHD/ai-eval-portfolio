#!/usr/bin/env python3
"""W593: subprocess output-contract + zero-leak tests for the MIT oss-tools CLIs.

Complements w1547 (in-process stdlib-only static scan) and the per-CLI
feature tests (w1025, w402, w1546): here each CLI is run as a real
subprocess against reproducible synthetic fixtures and held to its
documented contract — stdout carries only aggregate numbers, every
error path exits 2 with a message on stderr and NO traceback, and
task-id/fixture secrets never leak to either stream. All fixtures are
tmp_path-synthesized; nothing real (no traces, no eval outputs) is
read into the assertions. Zero network, zero credentials, stdlib only.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECRET = "SECRET-TASK-593"

COLLECT_FIXTURE = """\
import pytest

@pytest.mark.parametrize("n", range(3))
def test_a(n):
    assert n < 3

def test_b():
    assert True
"""

SCORER_EPISODES = [
    {"task_id": SECRET, "tool": "search",
     "attempts": [{"ok": False, "error_kind": "schema"}, {"ok": True}]},
    {"task_id": f"{SECRET}-b", "tool": "fetch",
     "attempts": [{"ok": False, "error_kind": "timeout"},
                  {"ok": False, "error_kind": "timeout"},
                  {"ok": False, "error_kind": "timeout"}]},
    {"task_id": f"{SECRET}-c", "tool": "search", "attempts": [{"ok": True}]},
]

BUDGET_EPISODES = [
    {"task_id": SECRET, "tool": "search", "attempts": [
        {"ok": False, "error_kind": "timeout", "latency_ms": 300},
        {"ok": True, "latency_ms": 780},
    ]},
    {"task_id": f"{SECRET}-b", "tool": "fetch", "attempts": [
        {"ok": True, "latency_ms": 900},
        {"ok": True, "latency_ms": 1200},
    ]},
]


def run(args, cwd=None):
    return subprocess.run([sys.executable, *args], cwd=cwd,
                          capture_output=True, text=True, timeout=60)


# ---------------- collect-drift: error routing (defect fixed in W593) --------

def test_collect_drift_missing_doc_exits_2_with_clean_stderr(tmp_path):
    (tmp_path / "ok.md").write_text(
        "Suite: 4 in tests/ + 6,819 in test_suite (verified)\n", encoding="utf-8")
    r = run([str(HERE / "collect_drift.py"), "--collect-cmd",
             "echo '4 tests collected in 0.10s'", "--docs", str(tmp_path / "ok.md"),
             str(tmp_path / "nope.md")])
    assert r.returncode == 2, r.stderr
    assert "Traceback" not in r.stderr
    assert "doc unreadable" in r.stderr and "nope.md" in r.stderr
    assert r.stdout == ""  # errors never print the report


def test_collect_drift_unparseable_output_beats_tool_exit_code(tmp_path):
    doc = tmp_path / "d.md"
    doc.write_text("nothing stamped\n", encoding="utf-8")
    r = run([str(HERE / "collect_drift.py"), "--collect-cmd",
             "printf 'no count line here\\n'; exit 2", "--docs", str(doc)], cwd=str(tmp_path))
    assert r.returncode == 2, r.stderr
    # documented contract: unparseable collect == 2, clean message, no report
    assert "unparseable" in r.stderr and "Traceback" not in r.stderr
    assert r.stdout == ""


def test_collect_drift_shell_failure_is_clean_rc2(tmp_path):
    r = run([str(HERE / "collect_drift.py"), "--collect-cmd", "definitely-not-a-cmd-593",
             "--docs", str(tmp_path / "d.md")], cwd=str(tmp_path))
    assert r.returncode == 2
    assert "unparseable" in r.stderr and "Traceback" not in r.stderr


def test_collect_drift_happy_path_zero_leak_and_determinism(tmp_path):
    (tmp_path / "t_dummy.py").write_text(COLLECT_FIXTURE, encoding="utf-8")
    doc = tmp_path / "d.md"
    doc.write_text("Suite: 4 in tests/ + 1 in x\nand 9 in tests/ + 1 in y\n",
                   encoding="utf-8")
    cmd = f"{sys.executable} -m pytest -q --collect-only {tmp_path / 't_dummy.py'}"
    a = run([str(HERE / "collect_drift.py"), "--collect-cmd", cmd,
             "--docs", str(doc), "--json"], cwd=str(tmp_path))
    b = run([str(HERE / "collect_drift.py"), "--collect-cmd", cmd,
             "--docs", str(doc), "--json"], cwd=str(tmp_path))
    assert a.returncode == 1  # one stamp drifts: 9 != live 4
    assert a.stdout == b.stdout  # byte-deterministic
    assert SECRET not in a.stdout + a.stderr
    payload = json.loads(a.stdout)
    assert payload["live"] == 4 and len(payload["rows"]) == 2
    assert payload["rows"][1]["file"].endswith("d.md")  # only the user-given path


# ---------------- mcp-recovery-scorer: stderr routing + zero-leak -----------

def test_scorer_missing_input_file_error_goes_to_stderr_only(tmp_path):
    r = run([str(HERE / "mcp_recovery_scorer.py"), "--input", str(tmp_path / "nope.json")])
    assert r.returncode == 2
    assert r.stdout == ""  # W593 fix: errors never touch stdout
    assert "Traceback" not in r.stderr and "mcp_recovery_scorer:" in r.stderr


def test_scorer_invalid_json_is_clean_rc2(tmp_path):
    f = tmp_path / "bad.json"
    f.write_text("{not json", encoding="utf-8")
    r = run([str(HERE / "mcp_recovery_scorer.py"), "--input", str(f)])
    assert r.returncode == 2 and "Traceback" not in r.stderr
    assert r.stdout == ""


def test_scorer_task_id_never_leaks_and_output_is_deterministic(tmp_path):
    f = tmp_path / "eps.json"
    f.write_text(json.dumps(SCORER_EPISODES), encoding="utf-8")
    args = [str(HERE / "mcp_recovery_scorer.py"), "--input", str(f), "--json"]
    a, b = run(args), run(args)
    assert a.returncode == 0 and a.stdout == b.stdout
    assert SECRET not in a.stdout + a.stderr
    payload = json.loads(a.stdout)
    assert payload["total"] == 3 and payload["eventual_success_rate"] == 0.6667
    assert "input" not in json.dumps(payload)  # no echoed paths either


def test_scorer_help_exits_zero():
    r = run([str(HERE / "mcp_recovery_scorer.py"), "--help"])
    assert r.returncode == 0 and "usage" in r.stdout.lower()


# ---------------- retry-latency-budget: contract pins -----------------------

def test_budget_missing_input_is_clean_rc2(tmp_path):
    r = run([str(HERE / "retry_latency_budget.py"), "--input", str(tmp_path / "nope.json"),
             "--budget-ms", "1000"])
    assert r.returncode == 2 and "Traceback" not in r.stderr
    assert r.stdout == ""


def test_budget_task_id_never_leaks_on_fail_path(tmp_path):
    f = tmp_path / "eps.json"
    f.write_text(json.dumps(BUDGET_EPISODES), encoding="utf-8")
    r = run([str(HERE / "retry_latency_budget.py"), "--input", str(f), "--budget-ms", "1000"])
    assert r.returncode == 1  # fetch p90=1200 > 1000
    assert SECRET not in r.stdout + r.stderr
    assert "fetch" in r.stdout and "search" in r.stdout


def test_budget_usage_error_never_prints_report():
    r = run([str(HERE / "retry_latency_budget.py")])  # no --input
    assert r.returncode == 2 and "Traceback" not in r.stderr
    assert "OVER BUDGET" not in r.stdout and "p90" not in r.stdout
