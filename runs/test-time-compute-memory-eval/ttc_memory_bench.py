#!/usr/bin/env python3
"""CS 36 — Test-Time Compute Scaling Frontiers & Long-Horizon Agentic Memory Decay.

Promoted from rd-labs/test-time-compute-and-agentic-memory-eval (commit 6fef639ba).
Replays 307 real live Qwen4-35B-A3B completions (559,927 total tokens, bounded
concurrency <= 2, $0.00 local cluster spend) from committed ci_replay_fixture.json
bit-for-bit deterministically with zero network calls.

Experiments:
  A. Test-Time Compute (TTC) Scaling Frontier (18 verifiable tasks across coding,
     math, reasoning; 1 greedy + N=8 stochastic rollouts = 162 completions;
     non-oracle executable/constraint verifiers + 2 weak-sanity controls; exact
     combinatorial majority@k, verifier_bon@k, oracle@k; seeded bootstrap 95% CIs;
     2D accuracy-vs-token Pareto frontier).
  B. Long-Horizon Agentic Memory & Tool-Error Recovery Decay (145 completions):
     B1. Context-rot across 2k -> 4k -> 8k -> 16k -> 32k tokens (20 episodes,
         raw_full_history vs two-stage compacted_scratchpad with live LLM folding).
     B2. Multi-step stateful tool-error recovery (12 episodes x 2 regimes across
         4 error classes: schema_drift_validation, optimistic_lock_etag,
         rate_limit_pagination, transactional_rollback).

Reproduce offline:
    python3 ttc_memory_bench.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

RUN_DIR = Path(__file__).resolve().parent
STUDY = "test-time-compute-memory-eval"
SCHEMA_VERSION = "test-time-compute-memory-eval/1"
SOURCE_SCHEMA = "ttc_memory_eval.summary.v1"
SEED = 20261218
N_BOOT = 2000

# Prompt-cache gate provenance API (consumed by verify_prompt_cache_repro.py):
# SEED, SEED_POLICY, ARTIFACT_METADATA_FIELDS, benchmark_config(), config_sha256().
SEED_POLICY = (
    "fixed seed=20261218 for deterministic replay scoring; bootstrap CIs use "
    "seeded percentile resampling (n_boot=2000, seed=42+k in stats.py); live "
    "Qwen4-35B-A3B completions frozen in ci_replay_fixture.json; no wall-clock "
    "fields in committed results.json"
)
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")

MODEL = "Qwen4-35B-A3B"
HOSTS = ("node-a", "node-b")
MAX_CONCURRENCY = 2
N_TTC_TASKS = 18
N_SAMPLES_PER_TASK = 8
MAX_TOKENS_TTC = 960
CONTEXT_ROT_BUCKETS = (2048, 4096, 8192, 16384, 32768)
N_CONTEXT_ROT_EPISODES = 20
N_TOOL_RECOVERY_EPISODES = 12


# ---------------------------------------------------------------------------
# RFC 8785 canonical config hash (provenance API, stdlib-only)
# ---------------------------------------------------------------------------

def _canonical_order(value: Any) -> Any:
    if isinstance(value, dict):
        ordered = sorted(value.items(), key=lambda kv: kv[0].encode("utf-16-be"))
        return {k: _canonical_order(v) for k, v in ordered}
    if isinstance(value, list):
        return [_canonical_order(item) for item in value]
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _canonical_json(value: Any) -> str:
    return json.dumps(
        _canonical_order(value),
        sort_keys=False,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def benchmark_config() -> dict[str, Any]:
    return {
        "study": STUDY,
        "schema_version": SCHEMA_VERSION,
        "source_schema": SOURCE_SCHEMA,
        "model": MODEL,
        "hosts": list(HOSTS),
        "max_concurrency": MAX_CONCURRENCY,
        "seed": SEED,
        "n_boot": N_BOOT,
        "experiment_a": {
            "n_tasks": N_TTC_TASKS,
            "n_samples_per_task": N_SAMPLES_PER_TASK,
            "max_tokens": MAX_TOKENS_TTC,
            "domains": ["coding", "math", "reasoning"],
        },
        "experiment_b": {
            "context_rot_buckets": list(CONTEXT_ROT_BUCKETS),
            "n_context_rot_episodes": N_CONTEXT_ROT_EPISODES,
            "n_tool_recovery_episodes": N_TOOL_RECOVERY_EPISODES,
        },
        "actual_cost_usd": 0,
    }


def config_sha256() -> str:
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Deterministic offline replay runner
# ---------------------------------------------------------------------------

def _ensure_pkg_on_path() -> None:
    s = str(RUN_DIR)
    if s not in sys.path:
        sys.path.insert(0, s)


def _strip_wall_clock(d: dict[str, Any], recorded_utc: str) -> dict[str, Any]:
    """Normalize non-deterministic replay-run wall timestamps for byte-identical builds."""
    out = dict(d)
    out["generated_at_utc"] = recorded_utc
    out.pop("elapsed_wall_s", None)
    return out


def run_replay_experiments(fixture_path: Path | None = None) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    _ensure_pkg_on_path()
    from ttc_memory_eval.client import OfflineReplayClient
    from ttc_memory_eval.config import LabConfig
    from ttc_memory_eval.exp_memory import run_memory_experiment
    from ttc_memory_eval.exp_ttc import run_ttc_experiment

    fp = fixture_path or (RUN_DIR / "ci_replay_fixture.json")
    raw_fixture = json.loads(fp.read_text(encoding="utf-8"))
    recorded_utc = raw_fixture.get("meta", {}).get("generated_at_utc", "2026-12-18T00:00:00+00:00")

    cfg = LabConfig(
        hosts=HOSTS,
        model=MODEL,
        max_concurrency=MAX_CONCURRENCY,
        seed=SEED,
        mode="replay",
        replay_fixture_path=fp,
        results_dir=RUN_DIR,
        charts_dir=RUN_DIR / "charts",
    )
    client = OfflineReplayClient(fp)
    ttc = _strip_wall_clock(run_ttc_experiment(client, cfg, n_samples=N_SAMPLES_PER_TASK), recorded_utc)
    mem = _strip_wall_clock(run_memory_experiment(client, cfg), recorded_utc)
    return ttc, mem, raw_fixture


def build_results(fixture_path: Path | None = None) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    ttc, mem, raw_fixture = run_replay_experiments(fixture_path)
    by_strat = {s["strategy"]: s for s in ttc["strategies"]}
    cr_b = mem["context_rot"]["by_bucket"]
    tr_s = mem["tool_recovery"]["summary"]
    recorded_utc = raw_fixture.get("meta", {}).get("generated_at_utc", "2026-12-18T00:00:00+00:00")
    records = raw_fixture.get("records", {})
    total_cached_tokens = sum(int(r.get("cached_tokens", 0)) for r in records.values())

    # Count TTC truncation failures cleanly from replayed task samples
    stochastic_failures = 0
    truncation_failures = 0
    length_finish_failures = 0
    for task in ttc["tasks"]:
        for s in task["samples"]:
            if not s["is_correct"]:
                stochastic_failures += 1
                if s.get("grade_note") == "token_budget_truncated":
                    truncation_failures += 1
                if s.get("finish_reason") == "length":
                    length_finish_failures += 1

    results = {
        "study": STUDY,
        "schema_version": SCHEMA_VERSION,
        "source_schema": SOURCE_SCHEMA,
        "seed": SEED,
        "seed_policy": SEED_POLICY,
        "n_boot": N_BOOT,
        "config": benchmark_config(),
        "config_sha256": config_sha256(),
        "model": MODEL,
        "mode": "offline_replay_of_live_cluster",
        "hosts": list(HOSTS),
        "recorded_utc": recorded_utc,
        "actual_cost_usd": 0.0,
        "replay_cache_summary": {
            "fixture_file": "ci_replay_fixture.json",
            "n_live_completions": len(records),
            "total_cached_tokens": total_cached_tokens,
            "total_tokens": ttc["total_tokens_consumed"] + mem["total_tokens_consumed"],
        },
        "experiment_a_ttc": {
            "n_tasks": ttc["n_tasks"],
            "n_samples_per_task": ttc["n_samples_per_task"],
            "total_completions": ttc["total_completions"],
            "total_tokens": ttc["total_tokens_consumed"],
            "greedy_pass_at_1": by_strat["greedy_pass@1"]["accuracy"],
            "sampled_pass_at_1": by_strat["sampled_pass@1"]["accuracy"],
            "majority_at_2": by_strat["majority@2"]["accuracy"],
            "verifier_bon_at_2": by_strat["verifier_bon@2"]["accuracy"],
            "majority_at_4": by_strat["majority@4"]["accuracy"],
            "verifier_bon_at_4": by_strat["verifier_bon@4"]["accuracy"],
            "majority_at_8": by_strat["majority@8"]["accuracy"],
            "verifier_bon_at_8": by_strat["verifier_bon@8"]["accuracy"],
            "oracle_pass_at_2": by_strat["oracle@2"]["accuracy"],
            "oracle_pass_at_4": by_strat["oracle@4"]["accuracy"],
            "oracle_pass_at_8": by_strat["oracle@8"]["accuracy"],
            "bon8_minus_maj8_pp": round(
                (by_strat["verifier_bon@8"]["accuracy"] - by_strat["majority@8"]["accuracy"]) * 100.0, 2
            ),
            "stochastic_failures": stochastic_failures,
            "token_budget_truncation_failures": truncation_failures,
            "finish_reason_length_failures": length_finish_failures,
            "pareto_frontier_tokens": ttc["pareto_frontier_tokens"],
            "majority_plateau_task_count": len(ttc["majority_plateau_cases"]),
            "strategies": ttc["strategies"],
            "domain_summary": ttc["domain_summary"],
            "verifier_tier_summary": ttc["verifier_tier_summary"],
        },
        "experiment_b_memory": {
            "total_tokens": mem["total_tokens_consumed"],
            "context_rot_overall": mem["context_rot"]["overall"],
            "context_rot_by_bucket": cr_b,
            "context_rot_2k_raw_exact": cr_b["2048"]["raw_full_history"]["full_exact_match"],
            "context_rot_32k_raw_exact": cr_b["32768"]["raw_full_history"]["full_exact_match"],
            "context_rot_32k_compact_exact": cr_b["32768"]["compacted_scratchpad"]["full_exact_match"],
            "context_rot_32k_token_compression": round(
                cr_b["32768"]["raw_full_history"]["mean_total_tokens"]
                / max(1.0, cr_b["32768"]["compacted_scratchpad"]["mean_total_tokens"]),
                2,
            ),
            "tool_recovery_summary": tr_s,
            "tool_recovery_raw_rate": tr_s["raw_unstructured"]["recovery_rate"],
            "tool_recovery_scratchpad_rate": tr_s["structured_error_scratchpad"]["recovery_rate"],
            "tool_recovery_raw_repeat_errors": tr_s["raw_unstructured"]["total_repeat_errors"],
            "tool_recovery_scratchpad_repeat_errors": tr_s["structured_error_scratchpad"]["total_repeat_errors"],
            "tool_recovery_token_savings_x": round(
                tr_s["raw_unstructured"]["mean_tokens_per_episode"]
                / max(1.0, tr_s["structured_error_scratchpad"]["mean_tokens_per_episode"]),
                2,
            ),
        },
        "artifacts": {
            "results_json": "results.json",
            "ci_replay_fixture": "ci_replay_fixture.json",
            "charts": [
                "charts/ttc_pareto_frontier.svg",
                "charts/ttc_pareto_frontier.png",
                "charts/context_rot_and_tool_recovery.svg",
                "charts/context_rot_and_tool_recovery.png",
                "charts/ttc_domain_breakdown.svg",
                "charts/ttc_domain_breakdown.png",
            ],
        },
    }
    return results, ttc, mem


def write_charts(ttc: dict[str, Any], mem: dict[str, Any], charts_dir: Path | None = None) -> dict[str, Any]:
    _ensure_pkg_on_path()
    from ttc_memory_eval.charts import generate_all_charts

    return generate_all_charts(ttc, mem, charts_dir or (RUN_DIR / "charts"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="CS 36 TTC Scaling & Long-Horizon Agentic Memory Eval Bench")
    ap.add_argument("--no-charts", action="store_true", help="Skip chart rendering")
    args = ap.parse_args(argv)

    results, ttc, mem = build_results()
    if not args.no_charts:
        write_charts(ttc, mem)
    out_path = RUN_DIR / "results.json"
    out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "study": STUDY,
        "config_sha256": results["config_sha256"],
        "ttc_pass1_greedy": results["experiment_a_ttc"]["greedy_pass_at_1"],
        "ttc_pass1_sampled": results["experiment_a_ttc"]["sampled_pass_at_1"],
        "ttc_bon4": results["experiment_a_ttc"]["verifier_bon_at_4"],
        "ttc_maj4": results["experiment_a_ttc"]["majority_at_4"],
        "ctx_rot_32k_raw": results["experiment_b_memory"]["context_rot_32k_raw_exact"],
        "ctx_rot_32k_compact": results["experiment_b_memory"]["context_rot_32k_compact_exact"],
        "ctx_rot_32k_compression_x": results["experiment_b_memory"]["context_rot_32k_token_compression"],
        "tool_recovery_savings_x": results["experiment_b_memory"]["tool_recovery_token_savings_x"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
