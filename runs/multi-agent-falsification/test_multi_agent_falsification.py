"""Offline regression tests for CS 11: Multi-Agent Verification Gates & Falsification Protocol."""
import json
from pathlib import Path

from eval_orchestrator import evaluate, run_ledger_fault_suite, run_rollover_drill, run_starvation_benchmark

RUN_DIR = Path(__file__).resolve().parent


def test_deterministic_reproduction(tmp_path):
    r1 = evaluate(tmp_path / "r1")
    r2 = evaluate(tmp_path / "r2")
    assert r1["raw_sha256"] == r2["raw_sha256"]
    committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
    assert committed["raw_sha256"] == r1["raw_sha256"]


def test_ledger_fault_controls():
    suite = run_ledger_fault_suite()
    assert len(suite) == 5
    assert all(v["passed"] for v in suite.values())
    assert suite["silent_mutation_tamper"]["tamper_detected"] is True


def test_anti_starvation_eliminates_alphabetical_queue_lockout():
    sb = run_starvation_benchmark()
    assert sb["legacy_alphabetical_sort"]["l4_completion_rate"] < 0.20
    assert sb["legacy_alphabetical_sort"]["l4_first_pick_day"] == 20
    assert sb["anti_starvation_aging_score"]["l4_completion_rate"] == 1.0
    assert sb["anti_starvation_aging_score"]["l4_median_wait_days"] <= 2


def test_mechanical_gate_catches_hallucinations_and_preserves_unknown(tmp_path):
    res = evaluate(tmp_path)
    h = res["headline"]
    assert h["mechanical_verifier_accuracy"] == 1.0
    assert h["mechanical_hallucination_catch_rate"] == 1.0
    assert h["prose_hallucination_catch_rate"] == 0.0
    assert h["prose_false_rejection_rate_on_valid"] == 1.0
    assert h["mechanical_false_rejection_rate_on_valid"] == 0.0
    assert res["verification_by_category"]["semantic_only_unknown"]["mechanical_rate"] == 1.0
    assert run_rollover_drill()["passed"] is True
