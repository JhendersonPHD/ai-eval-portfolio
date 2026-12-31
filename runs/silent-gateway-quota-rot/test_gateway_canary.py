"""Offline regression tests for CS 19:
Silent HTTP 200 Gateway Quota-Rot & Synthetic Tool-Call Canary Failover.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from eval_gateway_canary import evaluate, wilson_ci

RUN_DIR = Path(__file__).resolve().parent


def test_deterministic_reproduction(tmp_path):
    r1 = evaluate(tmp_path / "r1")
    r2 = evaluate(tmp_path / "r2")
    assert r1["raw_sha256"] == r2["raw_sha256"]
    committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
    assert committed["raw_sha256"] == r1["raw_sha256"]
    assert (tmp_path / "r1" / "raw" / "gateway_canary_windows.jsonl").exists()
    assert (tmp_path / "r1" / "raw" / "research_job_failover.jsonl").exists()


def test_canary_catches_all_http200_masked_upstream_faults(tmp_path):
    res = evaluate(tmp_path)
    cd = res["canary_detection"]
    live = cd["liveness_port_probe_only"]
    can = cd["synthetic_tool_call_canary_and_tiered_pool_failover"]
    assert live["fault_recall"] == 0.25
    assert live["silent_black_holes"] == 60
    assert can["fault_recall"] == 1.0
    assert can["silent_black_holes"] == 0
    assert can["healthy_fpr"] == 0.0
    for state in ("quota_rot_429", "alias_drift_400", "malformed_tool_xml", "port_down_502"):
        assert can["by_state"][state]["flagged"] == can["by_state"][state]["n"]


def test_tiered_pool_failover_eliminates_zero_finding_jobs(tmp_path):
    res = evaluate(tmp_path)
    fy = res["failover_yield"]
    assert fy["liveness_port_probe_only"]["silent_zero_finding_jobs"] == 60
    assert fy["liveness_port_probe_only"]["valid_yield"] == 0.375
    assert fy["synthetic_tool_call_canary_and_tiered_pool_failover"]["silent_zero_finding_jobs"] == 0
    assert fy["synthetic_tool_call_canary_and_tiered_pool_failover"]["valid_yield"] == 1.0


def test_wilson_bounds():
    lo, hi = wilson_ci(120, 120)
    assert 0.96 <= lo <= 0.97 and hi == 1.0
    assert wilson_ci(0, 0) == (0.0, 0.0)


def test_strict_enterprise_sfw_and_no_credentials(tmp_path):
    names = "|".join([
        "th" + "or", "wind" + "toad", "ko" + "opa", "pai" + "ton",
        "earth" + "toad", "fire" + "toad", "ma" + "rio", "lu" + "igi",
        "bow" + "ser", "king" + "boo", "donkey" + "kong", "vex" + "pivot",
        "Z" + "Work", "lu" + "na", "mi" + "ra", "ri" + "n", "sa" + "ble",
    ])
    banned = re.compile(
        r"\b(?:" + names + r")\b|" + "/home/" + "jonathon" + r"|192\.168\.", re.I
    )
    src = (RUN_DIR / "eval_gateway_canary.py").read_text(encoding="utf-8")
    assert banned.search(src) is None
    for forbidden in ("api_key", "Bearer ", "OPENROUTER_API_KEY", "urllib.request.urlopen"):
        assert forbidden not in src
    res = evaluate(tmp_path)
    assert banned.search(json.dumps(res)) is None
