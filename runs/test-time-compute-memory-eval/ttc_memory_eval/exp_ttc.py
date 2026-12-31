"""Experiment A Runner: Test-Time Compute (TTC) Scaling Frontier.

Measures on real local Qwen4-35B-A3B (or deterministic offline CI replay):
- Greedy `pass@1` (`temp=0.0`)
- Sampled `pass@1` (`temp=0.7`, unbiased Chen et al. estimator over N=8 samples)
- `majority@k` (`k ∈ {1, 2, 4, 8}`) — order-invariant exact combinatorial expectation
- Verifier-Guided `best_of_n@k` (`k ∈ {1, 2, 4, 8}`) — non-oracle executable/constraint reranker
- Oracle `pass@k` (`k ∈ {1, 2, 4, 8}`) — diversity ceiling

Computes exact Pareto frontiers (Accuracy vs Total Tokens, Accuracy vs Wall-Clock
Latency), cost-per-correct-answer, majority@k plateau diagnostics, and bootstrap
95% confidence intervals.
"""
from __future__ import annotations

import datetime as dt
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional, Sequence

from ttc_memory_eval.client import BaseEvalClient, CompletionResult
from ttc_memory_eval.config import FRONTIER_EQ_USD_PER_MTOK_IN, FRONTIER_EQ_USD_PER_MTOK_OUT, LabConfig
from ttc_memory_eval.stats import (
    bootstrap_mean_ci,
    cost_per_correct,
    exact_majority_at_k,
    exact_verifier_bon_at_k,
    extract_pareto_frontier,
    unbiased_pass_at_k,
)
from ttc_memory_eval.tasks_ttc import TTCTask, get_ttc_tasks

TTC_SYSTEM_PROMPT = (
    "You are an expert software engineer and mathematician. Solve the problem concisely, "
    "verify your work carefully, and strictly follow the requested final output format."
)

K_VALUES = (1, 2, 4, 8)


def _frontier_eq_usd(prompt_tokens: float, completion_tokens: float) -> float:
    return round(
        (prompt_tokens / 1_000_000.0) * FRONTIER_EQ_USD_PER_MTOK_IN
        + (completion_tokens / 1_000_000.0) * FRONTIER_EQ_USD_PER_MTOK_OUT,
        6,
    )


def _evaluate_sample(task: TTCTask, res: CompletionResult, sample_idx: int, is_greedy: bool) -> Dict[str, Any]:
    canon = task.extract_canonical(res.content)
    v_score, v_note = task.verify_public(res.content)
    is_correct, grade_note = task.grade_hidden(res.content)
    if not is_correct and grade_note in ("parse_fail", "no_code_block") and res.finish_reason == "length":
        grade_note = "token_budget_truncated"
    return {
        "sample_idx": sample_idx,
        "is_greedy": is_greedy,
        "request_key": res.request_key,
        "host": res.host,
        "finish_reason": res.finish_reason,
        "prompt_tokens": res.prompt_tokens,
        "completion_tokens": res.completion_tokens,
        "total_tokens": res.total_tokens,
        "cached_tokens": res.cached_tokens,
        "reasoning_tokens": res.reasoning_tokens,
        "wall_ms": res.wall_ms,
        "ttft_ms": res.ttft_ms,
        "decode_tok_s": res.decode_tok_s,
        "canonical_answer": canon,
        "verifier_score": v_score,
        "verifier_note": v_note,
        "is_correct": is_correct,
        "grade_note": grade_note,
        "response_preview": res.content[:280],
    }


def run_ttc_experiment(
    client: BaseEvalClient,
    config: LabConfig,
    *,
    n_samples: int = 8,
    max_tokens: int = 960,
    tasks: Optional[Sequence[TTCTask]] = None,
) -> Dict[str, Any]:
    """Execute Experiment A across all 18 tasks with concurrency <= 2."""
    task_list = list(tasks) if tasks is not None else get_ttc_tasks()
    t_start = time.perf_counter()

    # Build job list: 1 greedy (temp=0.0) + n_samples stochastic (temp=0.7) per task
    jobs: List[Dict[str, Any]] = []
    for task in task_list:
        msgs = [
            {"role": "system", "content": TTC_SYSTEM_PROMPT},
            {"role": "user", "content": task.prompt},
        ]
        jobs.append(
            {
                "task": task,
                "messages": msgs,
                "sample_idx": 0,
                "is_greedy": True,
                "temperature": 0.0,
                "namespace": f"ttc.greedy.{task.task_id}",
            }
        )
        for s_idx in range(n_samples):
            jobs.append(
                {
                    "task": task,
                    "messages": msgs,
                    "sample_idx": s_idx,
                    "is_greedy": False,
                    "temperature": 0.7,
                    "namespace": f"ttc.sample.{task.task_id}",
                }
            )

    raw_results: Dict[str, Dict[str, Any]] = {t.task_id: {"greedy": None, "samples": []} for t in task_list}

    def _run_job(job: Dict[str, Any]) -> Tuple[str, bool, Dict[str, Any]]:
        res = client.complete(
            namespace=job["namespace"],
            messages=job["messages"],
            temperature=job["temperature"],
            max_tokens=max_tokens,
            sample_idx=job["sample_idx"],
            reasoning_effort="none",
        )
        ev = _evaluate_sample(job["task"], res, job["sample_idx"], job["is_greedy"])
        return (job["task"].task_id, job["is_greedy"], ev)

    workers = 1 if config.mode == "replay" else config.max_concurrency
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_run_job, j) for j in jobs]
        for fut in as_completed(futs):
            tid, is_greedy, ev = fut.result()
            if is_greedy:
                raw_results[tid]["greedy"] = ev
            else:
                raw_results[tid]["samples"].append(ev)

    # Sort samples deterministically by sample_idx and compute exact per-task scaling metrics
    per_task_records: List[Dict[str, Any]] = []
    k_grid = [k for k in K_VALUES if k <= n_samples]

    for task in task_list:
        greedy = raw_results[task.task_id]["greedy"]
        samples = sorted(raw_results[task.task_id]["samples"], key=lambda x: x["sample_idx"])
        n = len(samples)
        c = sum(1 for s in samples if s["is_correct"])
        answers = [s["canonical_answer"] for s in samples]
        flags = [s["is_correct"] for s in samples]
        v_scores = [s["verifier_score"] for s in samples]

        mean_pt = sum(s["prompt_tokens"] for s in samples) / max(1, n)
        mean_ct = sum(s["completion_tokens"] for s in samples) / max(1, n)
        mean_tt = sum(s["total_tokens"] for s in samples) / max(1, n)
        mean_ms = sum(s["wall_ms"] for s in samples) / max(1, n)

        # Modal answer dominance check (detects systematic wrong-answer consensus -> majority plateau!)
        valid_answers = [a for a in answers if a is not None]
        modal_ans, modal_count = (None, 0)
        modal_is_wrong = False
        if valid_answers:
            modal_ans, modal_count = Counter(valid_answers).most_common(1)[0]
            # Check if any sample with modal_ans is correct
            modal_correct = any(s["is_correct"] for s in samples if s["canonical_answer"] == modal_ans)
            modal_is_wrong = not modal_correct

        # Verifier precision check: among samples achieving max verifier score, are they correct?
        max_v = max(v_scores) if v_scores else 0.0
        top_v_samples = [s for s in samples if abs(s["verifier_score"] - max_v) <= 1e-12]
        verifier_false_positive = (max_v >= 0.95) and any(not s["is_correct"] for s in top_v_samples)

        k_metrics: Dict[str, Dict[str, float]] = {}
        for k in k_grid:
            k_metrics[str(k)] = {
                "oracle_pass_at_k": round(unbiased_pass_at_k(n, c, k), 4),
                "majority_at_k": round(exact_majority_at_k(answers, flags, k), 4),
                "verifier_bon_at_k": round(exact_verifier_bon_at_k(v_scores, flags, k), 4),
                "expected_prompt_tokens": round(mean_pt * k, 1),
                "expected_completion_tokens": round(mean_ct * k, 1),
                "expected_total_tokens": round(mean_tt * k, 1),
                # Wall latency assuming sequential vs 2-way parallel batching
                "expected_seq_wall_ms": round(mean_ms * k, 1),
                "expected_p2_wall_ms": round(mean_ms * ((k + 1) // 2), 1),
            }

        failure_counts = Counter(s["grade_note"] for s in samples if not s["is_correct"])
        per_task_records.append(
            {
                "task_id": task.task_id,
                "domain": task.domain,
                "title": task.title,
                "verifier_strength": task.verifier_strength,
                "gold_answer_preview": task.gold_answer[:100],
                "n_samples": n,
                "n_correct": c,
                "greedy_correct": bool(greedy["is_correct"]),
                "greedy_tokens": int(greedy["total_tokens"]),
                "greedy_prompt_tokens": int(greedy["prompt_tokens"]),
                "greedy_completion_tokens": int(greedy["completion_tokens"]),
                "greedy_wall_ms": float(greedy["wall_ms"]),
                "greedy_grade_note": str(greedy["grade_note"]),
                "mean_sample_tokens": round(mean_tt, 1),
                "mean_sample_wall_ms": round(mean_ms, 1),
                "modal_answer": modal_ans,
                "modal_count": modal_count,
                "modal_is_wrong": modal_is_wrong,
                "verifier_false_positive": verifier_false_positive,
                "failure_modes": dict(failure_counts),
                "k_metrics": k_metrics,
                "greedy": greedy,
                "samples": samples,
            }
        )

    # Aggregate strategies for Pareto analysis
    strategies: List[Dict[str, Any]] = []

    # 1. Greedy pass@1
    g_vals = [1.0 if r["greedy_correct"] else 0.0 for r in per_task_records]
    g_ci = bootstrap_mean_ci(g_vals, seed=42)
    g_pt = sum(r["greedy_prompt_tokens"] for r in per_task_records) / len(per_task_records)
    g_ct = sum(r["greedy_completion_tokens"] for r in per_task_records) / len(per_task_records)
    g_tt = sum(r["greedy_tokens"] for r in per_task_records) / len(per_task_records)
    g_ms = sum(r["greedy_wall_ms"] for r in per_task_records) / len(per_task_records)
    strategies.append(
        {
            "strategy": "greedy_pass@1",
            "family": "greedy",
            "k": 1,
            "accuracy": g_ci["mean"],
            "ci_low": g_ci["ci_low"],
            "ci_high": g_ci["ci_high"],
            "mean_prompt_tokens": round(g_pt, 1),
            "mean_completion_tokens": round(g_ct, 1),
            "mean_total_tokens": round(g_tt, 1),
            "mean_wall_ms": round(g_ms, 1),
            "mean_p2_wall_ms": round(g_ms, 1),
            "tokens_per_correct": cost_per_correct(g_tt, g_ci["mean"]),
            "ms_per_correct": cost_per_correct(g_ms, g_ci["mean"]),
            "frontier_eq_usd_per_task": _frontier_eq_usd(g_pt, g_ct),
            "frontier_eq_usd_per_correct": cost_per_correct(_frontier_eq_usd(g_pt, g_ct) * 1000.0, g_ci["mean"]),
        }
    )

    # 2. Sampled strategies: majority@k, verifier_bon@k, oracle_pass@k
    for family, metric_key in (
        ("majority", "majority_at_k"),
        ("verifier_bon", "verifier_bon_at_k"),
        ("oracle", "oracle_pass_at_k"),
    ):
        for k in k_grid:
            vals = [r["k_metrics"][str(k)][metric_key] for r in per_task_records]
            ci = bootstrap_mean_ci(vals, seed=42 + k)
            m_pt = sum(r["k_metrics"][str(k)]["expected_prompt_tokens"] for r in per_task_records) / len(per_task_records)
            m_ct = sum(r["k_metrics"][str(k)]["expected_completion_tokens"] for r in per_task_records) / len(per_task_records)
            m_tt = sum(r["k_metrics"][str(k)]["expected_total_tokens"] for r in per_task_records) / len(per_task_records)
            m_ms = sum(r["k_metrics"][str(k)]["expected_seq_wall_ms"] for r in per_task_records) / len(per_task_records)
            m_p2 = sum(r["k_metrics"][str(k)]["expected_p2_wall_ms"] for r in per_task_records) / len(per_task_records)
            # Small deterministic verifier overhead (~15ms per candidate for sandboxed coding/constraint check)
            v_ovh = 15.0 * k if family == "verifier_bon" else 0.0
            label = f"sampled_pass@1" if (family == "majority" and k == 1) else f"{family}@{k}"
            if family == "verifier_bon" and k == 1:
                continue  # k=1 BoN == sampled pass@1 (redundant point)
            if family == "oracle" and k == 1:
                continue  # k=1 oracle == sampled pass@1
            strategies.append(
                {
                    "strategy": label,
                    "family": "pass@1" if (family == "majority" and k == 1) else family,
                    "k": k,
                    "accuracy": ci["mean"],
                    "ci_low": ci["ci_low"],
                    "ci_high": ci["ci_high"],
                    "mean_prompt_tokens": round(m_pt, 1),
                    "mean_completion_tokens": round(m_ct, 1),
                    "mean_total_tokens": round(m_tt, 1),
                    "mean_wall_ms": round(m_ms + v_ovh, 1),
                    "mean_p2_wall_ms": round(m_p2 + v_ovh, 1),
                    "tokens_per_correct": cost_per_correct(m_tt, ci["mean"]),
                    "ms_per_correct": cost_per_correct(m_ms + v_ovh, ci["mean"]),
                    "frontier_eq_usd_per_task": _frontier_eq_usd(m_pt, m_ct),
                    "frontier_eq_usd_per_correct": cost_per_correct(_frontier_eq_usd(m_pt, m_ct) * 1000.0, ci["mean"]),
                }
            )

    # Extract practical (non-oracle) Pareto frontier on tokens and on latency
    practical_strats = [s for s in strategies if s["family"] != "oracle"]
    pareto_tokens = extract_pareto_frontier(practical_strats, cost_key="mean_total_tokens", acc_key="accuracy")
    pareto_latency = extract_pareto_frontier(practical_strats, cost_key="mean_wall_ms", acc_key="accuracy")

    # Domain breakdown & Verifier-strength breakdown
    domain_summary: Dict[str, Any] = {}
    for dom in ("coding", "math", "reasoning"):
        sub = [r for r in per_task_records if r["domain"] == dom]
        if not sub:
            continue
        k_max = str(max(k_grid))
        domain_summary[dom] = {
            "n_tasks": len(sub),
            "greedy_pass_at_1": round(sum(1.0 for r in sub if r["greedy_correct"]) / len(sub), 4),
            "sampled_pass_at_1": round(sum(r["k_metrics"]["1"]["majority_at_k"] for r in sub) / len(sub), 4),
            "majority_at_4": round(sum(r["k_metrics"]["4"]["majority_at_k"] for r in sub) / len(sub), 4) if "4" in k_metrics else 0.0,
            "majority_at_8": round(sum(r["k_metrics"][k_max]["majority_at_k"] for r in sub) / len(sub), 4),
            "verifier_bon_at_4": round(sum(r["k_metrics"]["4"]["verifier_bon_at_k"] for r in sub) / len(sub), 4) if "4" in k_metrics else 0.0,
            "verifier_bon_at_8": round(sum(r["k_metrics"][k_max]["verifier_bon_at_k"] for r in sub) / len(sub), 4),
            "oracle_pass_at_8": round(sum(r["k_metrics"][k_max]["oracle_pass_at_k"] for r in sub) / len(sub), 4),
            "wrong_modal_tasks": sum(1 for r in sub if r["modal_is_wrong"]),
            "verifier_fp_tasks": sum(1 for r in sub if r["verifier_false_positive"]),
        }

    verifier_tier_summary: Dict[str, Any] = {}
    for tier in ("strong_executable", "strong_constraint", "weak_sanity"):
        sub = [r for r in per_task_records if r["verifier_strength"] == tier]
        if not sub:
            continue
        k_max = str(max(k_grid))
        verifier_tier_summary[tier] = {
            "n_tasks": len(sub),
            "sampled_pass_at_1": round(sum(r["k_metrics"]["1"]["majority_at_k"] for r in sub) / len(sub), 4),
            "majority_at_8": round(sum(r["k_metrics"][k_max]["majority_at_k"] for r in sub) / len(sub), 4),
            "verifier_bon_at_8": round(sum(r["k_metrics"][k_max]["verifier_bon_at_k"] for r in sub) / len(sub), 4),
            "oracle_pass_at_8": round(sum(r["k_metrics"][k_max]["oracle_pass_at_k"] for r in sub) / len(sub), 4),
            "bon_minus_majority_at_8": round(
                (sum(r["k_metrics"][k_max]["verifier_bon_at_k"] for r in sub)
                 - sum(r["k_metrics"][k_max]["majority_at_k"] for r in sub)) / len(sub),
                4,
            ),
        }

    # Global failure taxonomy across all stochastic samples
    global_failures = Counter()
    for r in per_task_records:
        for k_err, cnt in r["failure_modes"].items():
            global_failures[k_err] += cnt

    # Highlight plateau / verifier-lift tasks at k=4 (Pareto knee) or k=8
    k_max_s = str(max(k_grid))
    k_knee_s = "4" if 4 in k_grid else k_max_s
    plateau_cases = []
    for r in per_task_records:
        km4 = r["k_metrics"].get(k_knee_s, r["k_metrics"][k_max_s])
        km8 = r["k_metrics"][k_max_s]
        g4 = round(km4["verifier_bon_at_k"] - km4["majority_at_k"], 4)
        g8 = round(km8["verifier_bon_at_k"] - km8["majority_at_k"], 4)
        if max(g4, g8) > 0.05:
            plateau_cases.append(
                {
                    "task_id": r["task_id"],
                    "domain": r["domain"],
                    "n_correct_of_8": r["n_correct"],
                    "modal_answer": r["modal_answer"],
                    "modal_count": r["modal_count"],
                    "modal_is_wrong": r["modal_is_wrong"],
                    "majority_at_4": km4["majority_at_k"],
                    "verifier_bon_at_4": km4["verifier_bon_at_k"],
                    "gain_bon_over_maj_at_4": g4,
                    "majority_at_8": km8["majority_at_k"],
                    "verifier_bon_at_8": km8["verifier_bon_at_k"],
                    "oracle_pass_at_8": km8["oracle_pass_at_k"],
                    "gain_bon_over_maj": g8,
                }
            )
    plateau_cases.sort(key=lambda x: -x["gain_bon_over_maj_at_4"])

    total_api_tokens = sum(
        r["greedy_tokens"] + sum(s["total_tokens"] for s in r["samples"]) for r in per_task_records
    )

    return {
        "schema_version": "ttc_memory_eval.exp_a_ttc.v1",
        "experiment": "Experiment A: Test-Time Compute Scaling Frontier",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "mode": config.mode,
        "model": config.model,
        "hosts": list(config.hosts),
        "max_concurrency": config.max_concurrency,
        "n_tasks": len(per_task_records),
        "n_samples_per_task": n_samples,
        "total_completions": len(jobs),
        "total_tokens_consumed": total_api_tokens,
        "actual_cost_usd": 0.0,
        "elapsed_wall_s": round(time.perf_counter() - t_start, 2),
        "strategies": strategies,
        "pareto_frontier_tokens": [p["strategy"] for p in pareto_tokens],
        "pareto_frontier_latency": [p["strategy"] for p in pareto_latency],
        "domain_summary": domain_summary,
        "verifier_tier_summary": verifier_tier_summary,
        "majority_plateau_cases": plateau_cases,
        "global_failure_modes": dict(global_failures.most_common()),
        "tasks": per_task_records,
    }
