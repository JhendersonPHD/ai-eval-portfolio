"""Offline deterministic pin suite for CS 36 Test-Time Compute Scaling & Agentic Memory Decay.

Zero network calls, zero RFC1918 IP literals, zero internal hostnames.
Replays 307 real live Qwen4-35B-A3B completions from ci_replay_fixture.json
and verifies parity with committed results.json, sandboxed coding verifiers,
exact combinatorial statistics, context-rot/tool-recovery invariants, and charts.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results.json"
FIXTURE = HERE / "ci_replay_fixture.json"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))


def _load_bench():
    spec = importlib.util.spec_from_file_location("cs36_ttc_memory_bench", HERE / "ttc_memory_bench.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["cs36_ttc_memory_bench"] = mod
    spec.loader.exec_module(mod)
    return mod


B = _load_bench()

from ttc_memory_eval.client import OfflineReplayClient
from ttc_memory_eval.config import LabConfig
from ttc_memory_eval.stats import (
    bootstrap_mean_ci,
    cost_per_correct,
    exact_majority_at_k,
    exact_verifier_bon_at_k,
    extract_pareto_frontier,
    unbiased_pass_at_k,
    wilson_ci,
)
from ttc_memory_eval.exp_memory import parse_tool_call_json
from ttc_memory_eval.tasks_memory import (
    ToolSandboxEnv,
    build_context_rot_scenarios,
    build_tool_recovery_episodes,
    grade_state_retention,
)
from ttc_memory_eval.tasks_ttc import extract_python_code, get_ttc_tasks, run_code_in_sandbox


def _results() -> dict:
    return json.loads(RESULTS.read_text(encoding="utf-8"))


# --- Provenance, schema & replay fixture -----------------------------------

def test_provenance_schema_and_config_sha256_on_results_and_fixture() -> None:
    r = _results()
    fx = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for doc in (r, fx):
        assert doc["seed"] == B.SEED == 20261218
        assert doc["seed_policy"] == B.SEED_POLICY
        assert doc["config"] == B.benchmark_config()
        assert doc["config_sha256"] == B.config_sha256()
        assert len(doc["config_sha256"]) == 64
    assert r["study"] == "test-time-compute-memory-eval"
    assert r["schema_version"] == "test-time-compute-memory-eval/1"
    assert r["source_schema"] == "ttc_memory_eval.summary.v1"
    assert r["actual_cost_usd"] == 0.0
    assert len(fx["records"]) == 307


def test_lab_config_enforces_bounded_concurrency_and_modes() -> None:
    cfg = LabConfig(max_concurrency=2, mode="replay")
    assert cfg.endpoint_url("node-a") == "http://node-a:8082/v1/chat/completions"
    with pytest.raises(ValueError):
        LabConfig(max_concurrency=3)
    with pytest.raises(ValueError):
        LabConfig(max_concurrency=0)
    with pytest.raises(ValueError):
        LabConfig(mode="invalid")


def test_offline_replay_client_loads_all_live_records() -> None:
    client = OfflineReplayClient(FIXTURE)
    assert len(client.export_replay_records()) == 307


def test_committed_results_match_in_process_deterministic_replay() -> None:
    rebuilt, _, _ = B.build_results()
    committed = _results()
    assert rebuilt == committed
    a = hashlib.sha256(json.dumps(rebuilt, sort_keys=True).encode("utf-8")).hexdigest()
    b = hashlib.sha256(json.dumps(committed, sort_keys=True).encode("utf-8")).hexdigest()
    assert a == b


# --- Headline empirical findings pinned against committed results ----------

def test_headline_ttc_metrics_pinned() -> None:
    a = _results()["experiment_a_ttc"]
    assert a["n_tasks"] == 18
    assert a["n_samples_per_task"] == 8
    assert a["total_completions"] == 162
    assert a["total_tokens"] == 145795
    assert a["greedy_pass_at_1"] == 0.3889
    assert a["sampled_pass_at_1"] == 0.4792
    assert a["majority_at_2"] == 0.5556
    assert a["verifier_bon_at_2"] == 0.6111
    assert a["majority_at_4"] == 0.654
    assert a["verifier_bon_at_4"] == 0.7024
    assert a["majority_at_8"] == 0.7667
    assert a["verifier_bon_at_8"] == 0.7667
    assert a["oracle_pass_at_8"] == 0.7778
    assert a["stochastic_failures"] == 75
    assert a["token_budget_truncation_failures"] == 57
    assert a["finish_reason_length_failures"] == 59
    assert a["pareto_frontier_tokens"] == [
        "greedy_pass@1",
        "sampled_pass@1",
        "verifier_bon@2",
        "verifier_bon@4",
        "majority@8",
    ]


def test_headline_memory_and_tool_recovery_metrics_pinned() -> None:
    b = _results()["experiment_b_memory"]
    assert b["total_tokens"] == 414132
    assert b["context_rot_overall"]["raw_full_history"]["full_exact_match"] == 0.65
    assert b["context_rot_overall"]["compacted_scratchpad"]["full_exact_match"] == 0.9
    assert b["context_rot_overall"]["compacted_scratchpad"]["stale_fact_rate"] == 0.05
    assert b["context_rot_2k_raw_exact"] == 0.75
    assert b["context_rot_32k_raw_exact"] == 0.5
    assert b["context_rot_32k_compact_exact"] == 1.0
    assert b["context_rot_32k_token_compression"] == 46.52
    assert b["tool_recovery_raw_rate"] == 1.0
    assert b["tool_recovery_scratchpad_rate"] == 1.0
    assert b["tool_recovery_raw_repeat_errors"] == 0
    assert b["tool_recovery_scratchpad_repeat_errors"] == 0
    assert b["tool_recovery_token_savings_x"] == 3.29


# --- Statistics & Pareto frontier unit invariants --------------------------

def test_unbiased_pass_at_k_and_exact_subset_estimators() -> None:
    assert unbiased_pass_at_k(8, 0, 4) == 0.0
    assert unbiased_pass_at_k(8, 8, 1) == 1.0
    assert abs(unbiased_pass_at_k(8, 2, 1) - 0.25) < 1e-9
    # When wrong answer is modal (5/8) and verifier picks the 3/8 correct answers:
    answers = ["wrong"] * 5 + ["right"] * 3
    flags = [False] * 5 + [True] * 3
    scores = [0.1] * 5 + [1.0] * 3
    assert exact_majority_at_k(answers, flags, 3) < exact_verifier_bon_at_k(scores, flags, 3)


def test_bootstrap_wilson_cost_and_pareto() -> None:
    ci1 = bootstrap_mean_ci([1.0, 0.0, 1.0, 1.0], seed=42)
    ci2 = bootstrap_mean_ci([1.0, 0.0, 1.0, 1.0], seed=42)
    assert ci1 == ci2 and ci1["ci_low"] <= ci1["mean"] <= ci1["ci_high"]
    lo, hi = wilson_ci(12, 12)
    assert 0.7 < lo < hi == 1.0
    assert cost_per_correct(1000.0, 0.5) == 2000.0
    pts = [
        {"strategy": "a", "cost": 100.0, "accuracy": 0.4},
        {"strategy": "b_dom", "cost": 200.0, "accuracy": 0.35},
        {"strategy": "c", "cost": 200.0, "accuracy": 0.7},
    ]
    frontier = [p["strategy"] for p in extract_pareto_frontier(pts, cost_key="cost", acc_key="accuracy")]
    assert frontier == ["a", "c"]


# --- Non-oracle TTC verifiers, sandbox & anti-circularity ------------------

def test_ttc_task_catalog_balance_and_weak_controls() -> None:
    tasks = get_ttc_tasks()
    assert len(tasks) == 18
    assert sum(1 for t in tasks if t.domain == "coding") == 6
    assert sum(1 for t in tasks if t.domain == "math") == 6
    assert sum(1 for t in tasks if t.domain == "reasoning") == 6
    assert sum(1 for t in tasks if t.verifier_strength == "weak_sanity") == 2


def test_sandbox_blocks_unsafe_imports_and_extracts_code() -> None:
    code = extract_python_code("```python\ndef f(x):\n    return x + 1\n```")
    assert "def f(x):" in code
    res = run_code_in_sandbox("def f(x): return eval(str(x))", "f", [[1]], forbid_eval=True)
    assert res["forbidden_ast"] is True


def test_non_oracle_verifier_false_positive_on_subtle_hidden_edge_case() -> None:
    tasks = {t.task_id: t for t in get_ttc_tasks()}
    t = tasks["code_interval_subtract"]
    buggy_keeps_degenerate = (
        "```python\n"
        "def subtract_intervals(allowed, forbidden):\n"
        "    def merge(ivs):\n"
        "        pts = sorted([a, b] for a, b in ivs)\n"
        "        res = []\n"
        "        for a, b in pts:\n"
        "            if res and a <= res[-1][1]: res[-1][1] = max(res[-1][1], b)\n"
        "            else: res.append([a, b])\n"
        "        return res\n"
        "    cur = merge(allowed)\n"
        "    for fa, fb in merge(forbidden):\n"
        "        nxt = []\n"
        "        for a, b in cur:\n"
        "            if fb <= a or fa >= b: nxt.append([a, b])\n"
        "            else:\n"
        "                if a < fa: nxt.append([a, fa])\n"
        "                if fb < b: nxt.append([fb, b])\n"
        "        cur = nxt\n"
        "    return cur\n"
        "```"
    )
    v_score, _ = t.verify_public(buggy_keeps_degenerate)
    h_ok, note = t.grade_hidden(buggy_keeps_degenerate)
    assert v_score == 1.0 and h_ok is False and note == "passed_public_failed_hidden_edge_case"


# --- Context-rot & stateful tool-recovery sandbox --------------------------

def test_context_rot_and_tool_recovery_episodes() -> None:
    cr_eps = build_context_rot_scenarios()
    assert len(cr_eps) == 20
    assert sorted({e.target_tokens for e in cr_eps}) == [2048, 4096, 8192, 16384, 32768]
    ep0 = cr_eps[0]
    g = grade_state_retention(json.dumps(ep0.expected_state), ep0)
    assert g["full_exact_match"] is True and g["field_accuracy"] == 1.0

    tr_eps = build_tool_recovery_episodes()
    assert len(tr_eps) == 12
    assert parse_tool_call_json('{"tool": "ping", "args": {"x": 1}}') == ("ping", {"x": 1})
    env = ToolSandboxEnv(tr_eps[0])
    bad = env.execute("update_service_quota", {"wrong": True})
    assert bad["ok"] is False


# --- Charts & sanitization hygiene -----------------------------------------

def test_charts_exist_with_valid_svg_and_png_headers() -> None:
    for stem in ("ttc_pareto_frontier", "context_rot_and_tool_recovery", "ttc_domain_breakdown"):
        svg = (HERE / "charts" / f"{stem}.svg").read_text(encoding="utf-8")
        assert "<svg" in svg and "</svg>" in svg
        png_head = (HERE / "charts" / f"{stem}.png").read_bytes()[:8]
        assert png_head == b"\x89PNG\r\n\x1a\n"


def test_zero_rfc1918_and_zero_internal_hostnames_in_run_dir() -> None:
    rfc1918 = re.compile(
        r"(?<!\d)(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
        r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})"
    )
    internal_hosts = re.compile(r"\b(?:" + "|".join(("wind" + "toad", "earth" + "toad", "fire" + "toad")) + r")\b", re.IGNORECASE)
    for path in sorted(HERE.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix.lower() in (".png", ".pyc"):
            continue
        if path.name == Path(__file__).name:
            continue
        txt = path.read_text(encoding="utf-8", errors="ignore")
        assert not rfc1918.search(txt), f"RFC1918 literal in {path.relative_to(HERE)}"
        assert not internal_hosts.search(txt), f"internal hostname in {path.relative_to(HERE)}"
