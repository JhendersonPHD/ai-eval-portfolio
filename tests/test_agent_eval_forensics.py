"""Unit tests for tools/agent_eval_forensics.py and site/agent-eval-forensics-lab.html."""

from __future__ import annotations

import ast
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "agent_eval_forensics.py"
SITE_HTML = REPO / "site" / "agent-eval-forensics-lab.html"


def _load_mod():
    spec = importlib.util.spec_from_file_location("agent_eval_forensics_mod", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load_mod()


def test_all_eight_anonymized_cases_caught_deterministically():
    rep = MOD.run_audit()
    assert rep["schema"] == "l3-portfolio/agent-eval-forensics/v1"
    assert rep["total_cases"] == 8
    assert rep["gate_caught"] == 8
    assert rep["naive_caught"] == 0
    assert rep["catch_rate_pct"] == 100.0
    assert set(rep["by_class"].keys()) == {
        "tool_tag_leak",
        "fp8_scale_drift",
        "goodhart_busywork",
        "queue_counter_reset",
    }


def test_hard_negative_benign_controls_do_not_false_trigger():
    # Benign fenced XML documentation
    res_tag = MOD.detect_tool_tag_leak("See docs:\n```xml\n<atem:call name=\"demo\"/>\n```\nDone.", tool_calls_count=0)
    assert res_tag["triggered"] is False

    # Clean FP8 patch within budget
    res_fp8 = MOD.detect_fp8_scale_drift([0.25, 0.50], [0.2505, 0.501], kl_divergence=0.004, cosine_sim=0.999)
    assert res_fp8["triggered"] is False

    # Healthy shipping wave
    res_gh = MOD.detect_goodhart_busywork(
        files_added=3,
        orphan_clones=0,
        wired_callers=2,
        shipping_lines=380,
        bookkeeping_lines=40,
        max_clone_similarity=0.12,
    )
    assert res_gh["triggered"] is False

    # Healthy advancing queue
    res_q = MOD.detect_queue_counter_reset(
        [
            {"ts": 0, "completed": 100, "queue_depth": 5, "active_leases": 2, "expired_leases": 0},
            {"ts": 300, "completed": 115, "queue_depth": 3, "active_leases": 2, "expired_leases": 0},
        ],
        dependencies={"task-A": ["task-B"], "task-B": []},
    )
    assert res_q["triggered"] is False


def test_emitted_pytest_snippets_parse_and_execute_green(tmp_path: Path):
    for case in MOD.ANONYMIZED_CASES:
        code = MOD.emit_pytest_snippet(case["id"])
        ast.parse(code)
    combined = MOD.emit_pytest_snippet("all")
    ast.parse(combined)
    test_file = tmp_path / "test_emitted_forensics_guards.py"
    test_file.write_text(combined, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", str(test_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "4 passed" in proc.stdout


def test_cli_json_and_markdown_deterministic():
    out1 = subprocess.check_output([sys.executable, str(TOOL), "--format", "json"], text=True)
    out2 = subprocess.check_output([sys.executable, str(TOOL), "--format", "json"], text=True)
    assert out1 == out2
    parsed = json.loads(out1)
    assert parsed["gate_caught"] == 8

    md = subprocess.check_output([sys.executable, str(TOOL), "--format", "markdown"], text=True)
    assert "# Multi-Agent Failure Forensics Audit Report" in md
    assert "AF-01" in md
    assert "AF-08" in md


def test_html_forensics_lab_exists_and_zero_cdn():
    assert SITE_HTML.exists()
    text = SITE_HTML.read_text(encoding="utf-8")
    js_text = (REPO / "site" / "agent-eval-forensics-lab.js").read_text(encoding="utf-8")
    assert "https://cdn." not in text
    assert "fonts.googleapis.com" not in text
    assert 'id="af-case-grid"' in text
    assert 'id="af-pytest-out"' in text
    assert 'id="af-rubric-chart"' in text
    assert 'id="af-rubric-svg"' in js_text
