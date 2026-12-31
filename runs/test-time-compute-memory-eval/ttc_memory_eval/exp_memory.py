"""Experiment B Runner: Long-Horizon Agentic Memory & Tool-Error Recovery Decay.

Measures on real local Qwen4-35B-A3B (or deterministic offline CI replay):

Part B1 — Context-Rot & Multi-Turn State Retention (`2k -> 4k -> 8k -> 16k -> 32k`):
  Compares:
    1. `raw_full_history`: Full uncompacted conversation stream with interleaved
       high-similarity distractor logs and verbose tool dumps.
    2. `compacted_scratchpad`: Production-realistic two-stage agentic memory
       compaction (non-target tool-dump pruner + live Qwen4-35B-A3B incremental
       JSON `<working_memory>` state compaction across checkpoint windows).
  Tracks: full exact match, per-field accuracy, stale-superseded recall rate,
  distractor-hijack rate, total prompt/completion tokens (including compaction
  overhead), TTFT, and wall-clock latency.

Part B2 — Multi-Step Tool-Error Recovery Decay (12 episodes x 2 regimes):
  Compares:
    1. `raw_unstructured`: Raw noisy middleware traces appended verbatim across turns.
    2. `structured_error_scratchpad`: Structured `<tool_recovery_scratchpad>`
       extracting `{error_code, root_cause, required_fix, do_not_repeat}` while
       collapsing verbose prior stack traces.
  Tracks: recovery rate, first-error recovery rate, repeat-identical-error thrashing,
  mean turns to recovery, and tokens per recovered episode.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ttc_memory_eval.client import BaseEvalClient
from ttc_memory_eval.config import LabConfig
from ttc_memory_eval.stats import bootstrap_mean_ci, cost_per_correct, wilson_ci
from ttc_memory_eval.tasks_memory import (
    CONTEXT_BUCKETS,
    ContextRotScenario,
    ToolEpisodeSpec,
    ToolSandboxEnv,
    build_context_rot_scenarios,
    build_tool_recovery_episodes,
    grade_state_retention,
)

MEMORY_SYSTEM_PROMPT = (
    "You are a production SRE agent tracking authoritative state for a single target production service. "
    "Ignore staging, canary, shadow, archived, or deprecated logs from other services. "
    "Always apply sequential overrides and arithmetic budget deltas in chronological order."
)

TOOL_SYSTEM_PROMPT = (
    "You are an autonomous operations agent executing multi-step tool calls. "
    "Output ONLY a valid JSON object of the form {\"tool\": \"<tool_name>\", \"args\": {...}} with no extra prose."
)


# ---------------------------------------------------------------------------
# Part B1: Context-Rot State Retention Runner
# ---------------------------------------------------------------------------

def _build_raw_context_prompt(sc: ContextRotScenario) -> str:
    stream = "\n".join(t["text"].strip() for t in sc.turns)
    return (
        f"TARGET SERVICE: {sc.target_service}\n"
        f"Below is the chronological session log containing authoritative `[PROD_DIRECTIVE]` updates "
        f"for `{sc.target_service}` mixed with noisy telemetry from other services.\n\n"
        f"=== SESSION LOG START ===\n{stream}\n=== SESSION LOG END ===\n\n"
        f"Compute the FINAL authoritative state of `{sc.target_service}` after all revisions "
        f"(applying every override and every +/- budget_usd arithmetic delta in order).\n"
        f"Respond ONLY with a single JSON object containing exact keys:\n"
        f"{{\"primary_region\": \"...\", \"rate_limit_rpm\": <int>, \"budget_usd\": <int>, \"oncall_owner\": \"...\"}}"
    )


def _prune_distractor_stream(sc: ContextRotScenario) -> Tuple[str, int]:
    """Stage 1 non-oracle memory pruner: collapses verbose non-target telemetry blocks."""
    kept: List[str] = []
    pruned_lines = 0
    for turn in sc.turns:
        txt = turn["text"].strip()
        for line in txt.splitlines():
            s = line.strip()
            if not s:
                continue
            # Keep any line referencing target_service or PROD_DIRECTIVE; collapse unrelated verbose telemetry
            if sc.target_service in s or "[PROD_DIRECTIVE" in s:
                kept.append(s)
            else:
                pruned_lines += 1
    header = (
        f"[COMPACTOR_STAGE1: retained {len(kept)} candidate state lines for `{sc.target_service}`; "
        f"collapsed {pruned_lines} non-target telemetry lines]"
    )
    return header + "\n" + "\n".join(kept), pruned_lines


def _run_single_context_episode(
    client: BaseEvalClient,
    sc: ContextRotScenario,
    regime: str,
) -> Dict[str, Any]:
    if regime == "raw_full_history":
        prompt = _build_raw_context_prompt(sc)
        res = client.complete(
            namespace=f"mem_b1.raw.{sc.scenario_id}",
            messages=[
                {"role": "system", "content": MEMORY_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            max_tokens=220,
            sample_idx=0,
            reasoning_effort="none",
        )
        grade = grade_state_retention(res.content, sc)
        return {
            "scenario_id": sc.scenario_id,
            "target_service": sc.target_service,
            "target_tokens": sc.target_tokens,
            "regime": regime,
            "actual_prompt_tokens": res.prompt_tokens,
            "compaction_tokens": 0,
            "total_tokens": res.total_tokens,
            "ttft_ms": res.ttft_ms,
            "wall_ms": res.wall_ms,
            "host": res.host,
            "request_keys": [res.request_key],
            "response_preview": res.content[:240],
            **grade,
        }

    # Regime 2: compacted_scratchpad (Stage 1 non-target telemetry pruning + Stage 2 live Qwen4 scratchpad fold + final read)
    compact_stream, pruned_lines = _prune_distractor_stream(sc)
    # Split candidate lines into 2 checkpoint windows so the model incrementally updates a structured JSON scratchpad
    lines = compact_stream.splitlines()
    header, body = lines[0], lines[1:]
    mid = max(1, len(body) // 2)
    win1 = header + "\n" + "\n".join(body[:mid])
    win2 = "\n".join(body[mid:])

    # Checkpoint 1: Live LLM creates structured <working_memory> JSON after first half of events
    res_c1 = client.complete(
        namespace=f"mem_b1.compact_c1.{sc.scenario_id}",
        messages=[
            {"role": "system", "content": MEMORY_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"TARGET SERVICE: {sc.target_service}\n"
                    f"Extract and compute the current structured working-memory state after these events "
                    f"(compute any arithmetic budget_usd delta explicitly):\n{win1}\n\n"
                    f"Return ONLY compact JSON: "
                    f"{{\"primary_region\": \"...\", \"rate_limit_rpm\": <int>, \"budget_usd\": <int>, \"oncall_owner\": \"...\", \"last_rev\": <int>}}"
                ),
            },
        ],
        temperature=0.0,
        max_tokens=220,
        sample_idx=0,
        reasoning_effort="none",
    )

    # Checkpoint 2 (Final): Live LLM merges prior <working_memory> with remaining events
    res_c2 = client.complete(
        namespace=f"mem_b1.compact_c2.{sc.scenario_id}",
        messages=[
            {"role": "system", "content": MEMORY_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"TARGET SERVICE: {sc.target_service}\n"
                    f"PRIOR COMPACTED WORKING MEMORY:\n{res_c1.content.strip()}\n\n"
                    f"NEW SUBSEQUENT EVENTS (apply overrides and arithmetic deltas to PRIOR WORKING MEMORY):\n{win2}\n\n"
                    f"Output ONLY the final updated JSON object with exact keys:\n"
                    f"{{\"primary_region\": \"...\", \"rate_limit_rpm\": <int>, \"budget_usd\": <int>, \"oncall_owner\": \"...\"}}"
                ),
            },
        ],
        temperature=0.0,
        max_tokens=220,
        sample_idx=0,
        reasoning_effort="none",
    )

    grade = grade_state_retention(res_c2.content, sc)
    return {
        "scenario_id": sc.scenario_id,
        "target_service": sc.target_service,
        "target_tokens": sc.target_tokens,
        "regime": regime,
        "actual_prompt_tokens": res_c2.prompt_tokens,
        "compaction_tokens": res_c1.total_tokens,
        "total_tokens": res_c1.total_tokens + res_c2.total_tokens,
        "pruned_distractor_lines": pruned_lines,
        "ttft_ms": round(res_c1.ttft_ms + res_c2.ttft_ms, 2),
        "wall_ms": round(res_c1.wall_ms + res_c2.wall_ms, 2),
        "host": res_c2.host,
        "request_keys": [res_c1.request_key, res_c2.request_key],
        "response_preview": res_c2.content[:240],
        **grade,
    }


# ---------------------------------------------------------------------------
# Part B2: Tool-Error Recovery Runner
# ---------------------------------------------------------------------------

def parse_tool_call_json(text: str) -> Optional[Tuple[str, Dict[str, Any]]]:
    """Parse `{\"tool\": \"...\", \"args\": {...}}` from assistant response."""
    if not text:
        return None
    # Strip markdown fences if present
    cleaned = re.sub(r"```(?:json)?\s*", "", text, flags=re.IGNORECASE).replace("```", "").strip()
    # Try direct load first
    candidates = [cleaned]
    # Also scan balanced braces
    depth = 0
    start = -1
    for i, ch in enumerate(cleaned):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start >= 0:
                candidates.append(cleaned[start : i + 1])
                start = -1

    for cand in reversed(candidates):
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict) and isinstance(obj.get("tool"), str) and isinstance(obj.get("args"), dict):
                return (obj["tool"].strip(), obj["args"])
        except json.JSONDecodeError:
            continue
    return None


def _extract_structured_error_note(tool_name: str, args: Dict[str, Any], err_code: str, raw_output: str) -> Dict[str, Any]:
    """Distill noisy middleware trace into a compact structured recovery scratchpad entry."""
    core_line = ""
    for ln in raw_output.splitlines():
        if "upstream.handler.exception:" in ln:
            core_line = ln.split("upstream.handler.exception:", 1)[1].strip()
            break
    if not core_line:
        core_line = raw_output.splitlines()[0][:180] if raw_output else err_code
    return {
        "failed_tool": tool_name,
        "error_code": err_code,
        "root_cause": core_line,
        "do_not_repeat_args": args,
    }


def _run_single_tool_episode(
    client: BaseEvalClient,
    spec: ToolEpisodeSpec,
    regime: str,
    max_turns: int = 6,
) -> Dict[str, Any]:
    env = ToolSandboxEnv(spec)
    total_tokens = 0
    total_wall_ms = 0.0
    parse_failures = 0
    turns_used = 0
    trace: List[Dict[str, Any]] = []
    request_keys: List[str] = []

    if regime == "raw_unstructured":
        messages: List[Dict[str, str]] = [
            {"role": "system", "content": TOOL_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"{spec.distractor_preamble}\n"
                    f"=== CURRENT TASK ===\n{spec.user_goal}\n\n{spec.tool_docs}"
                ),
            },
        ]
    else:
        # Structured error-scratchpad regime strips unrelated legacy preamble noise and maintains a crisp state block
        messages = [
            {"role": "system", "content": TOOL_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"=== CURRENT TASK ===\n{spec.user_goal}\n\n{spec.tool_docs}",
            },
        ]

    scratchpad_errors: List[Dict[str, Any]] = []
    success_log: List[str] = []

    for turn in range(1, max_turns + 1):
        turns_used = turn
        if regime == "structured_error_scratchpad" and (scratchpad_errors or success_log):
            # Compact history into bounded structured scratchpad + last turn summary (prevents trace rot!)
            sp_block = json.dumps(
                {
                    "completed_steps": success_log,
                    "recovery_scratchpad_errors": scratchpad_errors,
                    "instruction": "Do NOT repeat any args listed in do_not_repeat_args. Apply every root_cause fix now.",
                },
                indent=2,
            )
            turn_messages = [
                {"role": "system", "content": TOOL_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"=== CURRENT TASK ===\n{spec.user_goal}\n\n{spec.tool_docs}\n\n"
                        f"=== STRUCTURED RECOVERY SCRATCHPAD (Turn {turn}/{max_turns}) ===\n{sp_block}\n\n"
                        f"Emit the single next JSON tool call."
                    ),
                },
            ]
        else:
            turn_messages = list(messages)

        res = client.complete(
            namespace=f"mem_b2.{regime}.{spec.episode_id}.t{turn}",
            messages=turn_messages,
            temperature=0.0,
            max_tokens=220,
            sample_idx=0,
            reasoning_effort="none",
        )
        total_tokens += res.total_tokens
        total_wall_ms += res.wall_ms
        request_keys.append(res.request_key)

        parsed = parse_tool_call_json(res.content)
        if parsed is None:
            parse_failures += 1
            trace.append({"turn": turn, "parse_error": True, "raw": res.content[:180]})
            if regime == "raw_unstructured":
                messages.append({"role": "assistant", "content": res.content})
                messages.append(
                    {
                        "role": "user",
                        "content": "PARSE_ERROR: Respond ONLY with valid JSON {\"tool\": \"...\", \"args\": {...}}.",
                    }
                )
            else:
                scratchpad_errors.append(
                    {
                        "failed_tool": "NONE",
                        "error_code": "PARSE_ERROR",
                        "root_cause": "Response was not valid JSON {\"tool\": ..., \"args\": {...}}.",
                        "do_not_repeat_args": {},
                    }
                )
            continue

        tool_name, args = parsed
        obs = env.execute(tool_name, args)
        trace.append(
            {
                "turn": turn,
                "tool": tool_name,
                "args": args,
                "ok": obs["ok"],
                "error_code": obs["error_code"],
            }
        )

        if env.completed:
            break

        if regime == "raw_unstructured":
            messages.append({"role": "assistant", "content": res.content})
            messages.append(
                {
                    "role": "user",
                    "content": f"TOOL_RESULT ({tool_name}):\n{obs['output']}\nEmit the next JSON tool call.",
                }
            )
        else:
            if obs["ok"]:
                success_log.append(f"t{turn} {tool_name}({json.dumps(args, sort_keys=True)}) -> {obs['output']}")
            else:
                scratchpad_errors.append(
                    _extract_structured_error_note(tool_name, args, str(obs["error_code"]), str(obs["output"]))
                )

    failure_mode = "recovered"
    if not env.completed:
        if env.repeat_error_count > 0:
            failure_mode = "repeat_error_thrashing"
        elif parse_failures > 0:
            failure_mode = "json_parse_failure"
        else:
            failure_mode = "max_turns_exhausted"

    return {
        "episode_id": spec.episode_id,
        "error_class": spec.error_class,
        "title": spec.title,
        "regime": regime,
        "recovered": bool(env.completed),
        "turns_used": turns_used,
        "error_count": env.error_count,
        "repeat_error_count": env.repeat_error_count,
        "parse_failures": parse_failures,
        "total_tokens": total_tokens,
        "total_wall_ms": round(total_wall_ms, 2),
        "failure_mode": failure_mode,
        "request_keys": request_keys,
        "trace": trace,
    }


def run_memory_experiment(
    client: BaseEvalClient,
    config: LabConfig,
    *,
    buckets: Sequence[int] = CONTEXT_BUCKETS,
    n_scenarios_per_bucket: int = 4,
    max_tool_turns: int = 6,
) -> Dict[str, Any]:
    """Execute Experiment B (B1 Context-Rot + B2 Tool-Error Recovery) with concurrency <= 2."""
    t_start = time.perf_counter()
    workers = 1 if config.mode == "replay" else config.max_concurrency

    # --- Part B1: Context-Rot ---
    scenarios = build_context_rot_scenarios(
        buckets=buckets,
        n_scenarios_per_bucket=n_scenarios_per_bucket,
        seed=config.seed,
    )
    b1_jobs = [(sc, regime) for sc in scenarios for regime in ("raw_full_history", "compacted_scratchpad")]
    b1_records: List[Dict[str, Any]] = []

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_run_single_context_episode, client, sc, reg) for sc, reg in b1_jobs]
        for fut in as_completed(futs):
            b1_records.append(fut.result())

    b1_records.sort(key=lambda r: (r["target_tokens"], r["scenario_id"], r["regime"]))

    # Aggregate B1 by (target_tokens, regime)
    b1_by_bucket: Dict[str, Dict[str, Any]] = {}
    for b in buckets:
        b_key = str(b)
        b1_by_bucket[b_key] = {}
        for reg in ("raw_full_history", "compacted_scratchpad"):
            sub = [r for r in b1_records if r["target_tokens"] == b and r["regime"] == reg]
            if not sub:
                continue
            exact_vals = [1.0 if r["full_exact_match"] else 0.0 for r in sub]
            field_vals = [float(r["field_accuracy"]) for r in sub]
            ci_exact = bootstrap_mean_ci(exact_vals, seed=101 + b)
            ci_field = bootstrap_mean_ci(field_vals, seed=202 + b)
            total_fields = len(sub) * 4
            stale_rate = round(sum(r["stale_count"] for r in sub) / max(1, total_fields), 4)
            decoy_rate = round(sum(r["decoy_count"] for r in sub) / max(1, total_fields), 4)
            mean_prompt = round(sum(r["actual_prompt_tokens"] for r in sub) / len(sub), 1)
            mean_total = round(sum(r["total_tokens"] for r in sub) / len(sub), 1)
            mean_ttft = round(sum(r["ttft_ms"] for r in sub) / len(sub), 1)
            mean_wall = round(sum(r["wall_ms"] for r in sub) / len(sub), 1)
            b1_by_bucket[b_key][reg] = {
                "n_episodes": len(sub),
                "full_exact_match": ci_exact["mean"],
                "full_exact_ci": [ci_exact["ci_low"], ci_exact["ci_high"]],
                "field_accuracy": ci_field["mean"],
                "field_accuracy_ci": [ci_field["ci_low"], ci_field["ci_high"]],
                "stale_fact_rate": stale_rate,
                "distractor_hijack_rate": decoy_rate,
                "mean_prompt_tokens": mean_prompt,
                "mean_total_tokens": mean_total,
                "mean_ttft_ms": mean_ttft,
                "mean_wall_ms": mean_wall,
                "tokens_per_exact_solve": cost_per_correct(mean_total, ci_exact["mean"]),
            }

    # Overall B1 summary across all horizons
    b1_overall: Dict[str, Any] = {}
    for reg in ("raw_full_history", "compacted_scratchpad"):
        sub = [r for r in b1_records if r["regime"] == reg]
        exact_ci = bootstrap_mean_ci([1.0 if r["full_exact_match"] else 0.0 for r in sub], seed=303)
        field_ci = bootstrap_mean_ci([float(r["field_accuracy"]) for r in sub], seed=304)
        total_fields = len(sub) * 4
        b1_overall[reg] = {
            "n_episodes": len(sub),
            "full_exact_match": exact_ci["mean"],
            "full_exact_ci": [exact_ci["ci_low"], exact_ci["ci_high"]],
            "field_accuracy": field_ci["mean"],
            "field_accuracy_ci": [field_ci["ci_low"], field_ci["ci_high"]],
            "stale_fact_rate": round(sum(r["stale_count"] for r in sub) / max(1, total_fields), 4),
            "distractor_hijack_rate": round(sum(r["decoy_count"] for r in sub) / max(1, total_fields), 4),
            "mean_total_tokens": round(sum(r["total_tokens"] for r in sub) / max(1, len(sub)), 1),
            "mean_wall_ms": round(sum(r["wall_ms"] for r in sub) / max(1, len(sub)), 1),
        }

    # --- Part B2: Tool-Error Recovery ---
    episodes = build_tool_recovery_episodes()
    b2_jobs = [(ep, regime) for ep in episodes for regime in ("raw_unstructured", "structured_error_scratchpad")]
    b2_records: List[Dict[str, Any]] = []

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_run_single_tool_episode, client, ep, reg, max_tool_turns) for ep, reg in b2_jobs]
        for fut in as_completed(futs):
            b2_records.append(fut.result())

    b2_records.sort(key=lambda r: (r["error_class"], r["episode_id"], r["regime"]))

    b2_summary: Dict[str, Any] = {}
    for reg in ("raw_unstructured", "structured_error_scratchpad"):
        sub = [r for r in b2_records if r["regime"] == reg]
        rec_n = sum(1 for r in sub if r["recovered"])
        rec_rate = round(rec_n / max(1, len(sub)), 4)
        lo, hi = wilson_ci(rec_n, len(sub))
        mean_toks = round(sum(r["total_tokens"] for r in sub) / max(1, len(sub)), 1)
        mean_turns = round(sum(r["turns_used"] for r in sub) / max(1, len(sub)), 2)
        repeat_eps = sum(1 for r in sub if r["repeat_error_count"] > 0)
        b2_summary[reg] = {
            "n_episodes": len(sub),
            "recovered_count": rec_n,
            "recovery_rate": rec_rate,
            "recovery_wilson_ci": [lo, hi],
            "repeat_error_episode_rate": round(repeat_eps / max(1, len(sub)), 4),
            "total_repeat_errors": sum(r["repeat_error_count"] for r in sub),
            "mean_turns": mean_turns,
            "mean_tokens_per_episode": mean_toks,
            "tokens_per_recovered_episode": cost_per_correct(mean_toks, rec_rate),
            "failure_modes": dict(Counter(r["failure_mode"] for r in sub)),
        }

    b2_by_class: Dict[str, Dict[str, Any]] = {}
    for ec in ("schema_drift_validation", "optimistic_lock_etag", "rate_limit_pagination", "transactional_rollback"):
        b2_by_class[ec] = {}
        for reg in ("raw_unstructured", "structured_error_scratchpad"):
            sub = [r for r in b2_records if r["error_class"] == ec and r["regime"] == reg]
            rec_n = sum(1 for r in sub if r["recovered"])
            b2_by_class[ec][reg] = {
                "recovered_count": rec_n,
                "n_episodes": len(sub),
                "recovery_rate": round(rec_n / max(1, len(sub)), 4),
                "mean_turns": round(sum(r["turns_used"] for r in sub) / max(1, len(sub)), 2),
                "mean_tokens": round(sum(r["total_tokens"] for r in sub) / max(1, len(sub)), 1),
                "repeat_errors": sum(r["repeat_error_count"] for r in sub),
            }

    total_tokens = sum(r["total_tokens"] for r in b1_records) + sum(r["total_tokens"] for r in b2_records)

    return {
        "schema_version": "ttc_memory_eval.exp_b_memory.v1",
        "experiment": "Experiment B: Long-Horizon Agentic Memory & Tool-Error Recovery Decay",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "mode": config.mode,
        "model": config.model,
        "hosts": list(config.hosts),
        "max_concurrency": config.max_concurrency,
        "actual_cost_usd": 0.0,
        "total_tokens_consumed": total_tokens,
        "elapsed_wall_s": round(time.perf_counter() - t_start, 2),
        "context_rot": {
            "buckets": list(buckets),
            "n_scenarios_per_bucket": n_scenarios_per_bucket,
            "overall": b1_overall,
            "by_bucket": b1_by_bucket,
            "episodes": b1_records,
        },
        "tool_recovery": {
            "max_turns": max_tool_turns,
            "summary": b2_summary,
            "by_error_class": b2_by_class,
            "episodes": b2_records,
        },
    }
