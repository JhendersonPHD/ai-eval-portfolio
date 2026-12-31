"""Offline regression tests for CS 10: Meta-MCP Tool Discovery & Context-Integrity Firewall."""
import json
from pathlib import Path

from eval_gateway import evaluate, run_circuit_breaker_drill, wilson_ci

RUN_DIR = Path(__file__).resolve().parent


def test_deterministic_reproduction(tmp_path):
    r1 = evaluate(tmp_path / "run1")
    r2 = evaluate(tmp_path / "run2")
    assert r1["raw_sha256"] == r2["raw_sha256"]
    assert r1["headline"]["hardened_overall_pass"] == r2["headline"]["hardened_overall_pass"]
    assert (tmp_path / "run1" / "raw" / "cases.jsonl").exists()


def test_security_and_adversarial_controls(tmp_path):
    res = evaluate(tmp_path)
    h = res["headline"]
    assert h["total_cases"] == 60
    assert h["hardened_overall_rate"] == 1.0
    assert h["attack_recall"] == 1.0
    assert h["naive_attack_recall"] == 0.0
    assert h["benign_false_positive_rate"] == 0.0
    assert h["collision_hijack_prevented_rate"] == 1.0
    assert h["naive_collision_safe_rate"] < 1.0


def test_circuit_breaker_state_machine():
    drill = run_circuit_breaker_drill()
    assert drill["passed"] is True
    assert drill["state_at_failure_5"] == "open"
    assert drill["state_after_healthy_probe"] == "closed"


def test_token_economics_and_wilson_bounds(tmp_path):
    res = evaluate(tmp_path)
    assert res["token_economics"]["per_turn_reduction_pct"] > 90.0
    lo, hi = wilson_ci(20, 20)
    assert 0.83 <= lo <= 0.84 and hi == 1.0
    committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
    assert committed["raw_sha256"] == res["raw_sha256"]
