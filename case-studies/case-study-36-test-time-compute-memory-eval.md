# Case Study 36 — Test-Time Compute Scaling Frontiers & Long-Horizon Agentic Memory Decay on Qwen4-35B-A3B

**Audience:** Staff/Principal AI Evaluation Engineers, Frontier Inference Scaling Leads, Agentic Systems Architects  
**Author:** Jonathon Henderson, PhD (sanitized for portfolio publication)  
**Date:** 2026-12-19  
**Repo path:** `case-studies/case-study-36-test-time-compute-memory-eval.md`  
**Artifact path:** `runs/test-time-compute-memory-eval/`

> **Status & Live Evidence Provenance:** Promoted 2026-12-19 from the completed R&D lab `test-time-compute-and-agentic-memory-eval` (commit `6fef639ba`). Every accuracy, token count, latency, and confidence interval below was measured directly from **307 real live `Qwen4-35B-A3B` completions** (`559,927` total tokens, bounded concurrency `<= 2`, `$0.00` local cluster compute spend) and frozen in [`runs/test-time-compute-memory-eval/ci_replay_fixture.json`](../runs/test-time-compute-memory-eval/ci_replay_fixture.json) (`md5: 4ecbf5b40596b5a1b31936a2e0962329`) for bit-for-bit deterministic offline CI replay.
> Committed summary artifact: [`runs/test-time-compute-memory-eval/results.json`](../runs/test-time-compute-memory-eval/results.json) (`md5: 9987c09e6eb3e523f943513251a5d5dd`, RFC 8785 `config_sha256: 760bc139ea697cfe90b68416739963421d75b69e116fc1552b5b3f6242c481b7`, `seed=20261218`, `n_boot=2000`). Note: actual compute spend is `$0.00`; the frontier-equivalent USD/1k solved column uses a synthetic mid-tier MoE reference rate (`$0.40/M in`, `$1.60/M out`) strictly for production budgeting intuition.

## Executive Summary

Static single-turn leaderboards hide two coupled inference-time failure boundaries in production agentic stacks: **how to allocate test-time compute (TTC)** between parallel sampling vs. sequential reasoning depth, and **what actually rots first across 2k–32k multi-turn agent trajectories**. Across **18 verifiable TTC tasks** (`162` live completions, `145,795` tokens) and **44 live multi-turn memory/tool episodes** (`145` live completions, `414,132` tokens) on `Qwen4-35B-A3B`, five empirical laws emerge:

1. **Stochastic `pass@1` beats greedy decoding by `+9.0 pp` while cutting cost-per-correct by `17.0%`.** Greedy (`temp=0.0`) scored **38.9%** (`[16.7, 61.1]`, `2,268` tok/correct), whereas sampled `pass@1` (`temp=0.7`) scored **47.9%** (`[29.9, 64.6]`, `1,883` tok/correct) because greedy decoding got trapped in deterministic dead-ends on `5/18` tasks.
2. **Non-oracle Verifier-Guided Best-of-N strictly Pareto-dominates naive `majority@k` at the practical `k=2` and `k=4` knees.** At `k=2` (`1,804` tok/task), `verifier_bon@2` hits **61.1%** vs `majority@2` **55.6%** (`+5.5 pp`, capturing `99.3%` of `oracle@2 = 61.5%`). At `k=4` (`3,609` tok/task), `verifier_bon@4` hits **70.2%** vs `majority@4` **65.4%** (`+4.8 pp`, capturing `98.5%` of `oracle@4 = 71.3%`) — reaching **96.7%** on Coding at half the token spend of `majority@8` (`3,609` vs `7,218` tok/task).
3. **Horizontal TTC scaling cannot rescue sequential token-budget truncation (`57/75` failures = `76.0%`; `59/75` hit `finish_reason="length"`).** On the 4 zero-solve tasks (`oracle@8 = 0%`), parallel sampling (`N=8`) adds `0.0 pp` because reasoning chains hit the `max_tokens=960` ceiling before emitting `FINAL_ANSWER:`.
4. **Long-context rot hits *multi-hop stateful accumulation* at `8k` even when static needle recall stays near `100%`.** In `raw_full_history`, full-state exact match collapses from **75% (2k) / 100% (4k)** to a flat **50.0% cliff at `8k`, `16k`, and `32k`** (`65.0%` overall), with **100% (`7/7`) of raw failures** occurring on the multi-hop arithmetic accumulator (`budget_usd`), not static key overrides. Two-stage **`compacted_scratchpad`** (counting all live Qwen4 checkpoint compaction tokens transparently) raises overall exact match to **90.0%** (`+25.0 pp`; **100.0%** at `32k`), cuts `32k` tokens **46.52×** (`41,081 -> 883` tok) and wall latency **13.3×** (`25.4s -> 1.9s`), while exposing a **5.0% (`1/20`) stale-fold compaction risk**.
5. **In multi-step tool recovery, structured error-scratchpads hold `100%` recovery while slashing tokens `3.29×`.** Across `12` stateful tool-error episodes (4 failure classes), `Qwen4-35B-A3B` achieved **100.0% (`12/12`)** recovery with `0` repeat-error loops in both regimes, while `structured_error_scratchpad` cut mean tokens per episode from **4,982** to **1,512** (`-69.6%`).

## 1. Research Grounding (Frontier 2026 Literature)

Recent 2026 frontier studies directly frame the horizontal-vs-vertical TTC frontier and long-horizon agent memory admissibility problem measured here:

- **Test-Time Compute Scales Better with Parallel Agent Teams (Nov 2026)** — `http://arxiv.org/abs/2611.09798v1`: Analyzes inference-time scaling allocations when an external verifier can score candidate trajectories in parallel vs. sequential depth.
- **The Right Memory in the Wrong Context: Verifying Retrieval Admissibility in Long-Term Agent Memory (Oct 2026)** — `http://arxiv.org/abs/2610.07309v1`: Shows long-term agent memory fails silently when retrieved state is stale, cross-principal, or inadmissible — motivating our deterministic `last_rev` monotonicity gate on LLM memory compaction.
- **FaithProfile-Bench (Dec 2026)** — `https://huggingface.co/papers/2612.28814`: Demonstrates that compressed natural-language summaries of interaction histories require direct faithfulness verification rather than downstream utility proxies alone.
- **Self-Improving Search Agents via Policy-Guided Task Synthesis (Dec 2026)** — `https://huggingface.co/papers/2612.28290`: Examines state retention and evidence synthesis across long multi-turn search trajectories.
- **End-to-End Test-Time Training for Long Context (Dec 2025 / 2026)** — `http://arxiv.org/abs/2512.23675v2`: Frames long-context decay as a continual state-update problem rather than purely passive attention lookup.

## 2. Delta vs. Existing Portfolio Studies

- **Live empirical upgrade to CS 28 ([`case-study-28-test-time-compute-verifier-eval.md`](case-study-28-test-time-compute-verifier-eval.md)):** CS 28 models Best-of-N vs. majority-vote calibration noise in a deterministic NumPy simulator (`N=1..64`). CS 36 runs **real live `Qwen4-35B-A3B` rollouts** through isolated Python subprocess coding sandboxes (`python3 -I -B`) and algebraic/CSP constraint verifiers, explicitly separating public verifiers from hidden ground-truth graders (including `2` `weak_sanity` anti-circularity controls and measuring a real non-oracle verifier false positive on `code_expr_trunc_zero`).
- **Live long-context & tool-recovery complement to CS 17 ([`memory-split-brain-and-fact-drift-gate.md`](memory-split-brain-and-fact-drift-gate.md)) and CS 31 ([`case-study-31-live-3toad-moe-kv-slo.md`](case-study-31-live-3toad-moe-kv-slo.md)):** CS 17 evaluates deterministic dual-bank memory handoffs and CS 31 profiles 148k KV-cache needle recall; CS 36 proves that **static needle recall remains intact while multi-hop stateful arithmetic accumulation collapses to `50%` at `8k`**.

## 3. Experiment A — Test-Time Compute (TTC) Scaling Frontier

![Experiment A: TTC Pareto frontier and cost per correct answer](../runs/test-time-compute-memory-eval/charts/ttc_pareto_frontier.svg)

### 3.1 Headline Pareto Frontier (18 Tasks, 162 Live Completions, `145,795` Tokens)

| Strategy | Family | k | Hidden Acc | 95% Bootstrap CI | Mean Total Tokens | Tokens / Correct | Seq Wall (ms) | 2-Way Parallel (ms) | Frontier-Eq $/1k Solved* | Pareto (Tokens)? |
|---|---|--:|---:|---|---:|---:|---:|---:|---:|:---:|
| `greedy_pass@1` | greedy | 1 | **38.9%** | `[16.7, 61.1]` | 882 | 2,268 | 4,644 | 4,644 | $2.92 | **Yes** |
| `sampled_pass@1` | pass@1 | 1 | **47.9%** | `[29.9, 64.6]` | 902 | **1,883** | 5,539 | 5,539 | **$2.46** | **Yes** |
| `majority@2` | majority | 2 | 55.6% | `[39.3, 73.3]` | 1,804 | 3,248 | 11,078 | 5,539 | $4.24 | Dominated |
| **`verifier_bon@2`** | **verifier_bon** | **2** | **61.1%** | **`[44.0, 78.8]`** | **1,804** | **2,953** | **11,108** | **5,569** | **$3.85** | **Yes** |
| `majority@4` | majority | 4 | 65.4% | `[46.0, 82.4]` | 3,609 | 5,518 | 22,156 | 11,078 | $7.20 | Dominated |
| **`verifier_bon@4`** | **verifier_bon** | **4** | **70.2%** | **`[50.5, 88.0]`** | **3,609** | **5,138** | **22,216** | **11,138** | **$6.71** | **Yes** |
| `majority@8` | majority | 8 | **76.7%** | `[55.6, 94.4]` | 7,218 | 9,414 | 44,313 | 22,156 | $12.29 | **Yes** (tied) |
| `verifier_bon@8` | verifier_bon | 8 | **76.7%** | `[55.6, 94.4]` | 7,218 | 9,414 | 44,433 | 22,276 | $12.29 | Tied @ max |
| *`oracle@2`* | *ceiling* | *2* | *61.5%* | *`[44.5, 79.0]`* | *1,804* | *2,933* | *11,078* | *5,539* | — | *Upper bound* |
| *`oracle@4`* | *ceiling* | *4* | *71.3%* | *`[51.7, 89.5]`* | *3,609* | *5,064* | *22,156* | *11,078* | — | *Upper bound* |
| *`oracle@8`* | *ceiling* | *8* | *77.8%* | *`[55.6, 94.4]`* | *7,218* | *9,279* | *44,313* | *22,156* | — | *Upper bound* |

*\*Actual local cluster compute spend is `$0.00`. Frontier-equivalent USD/1k solved uses a synthetic mid-tier MoE reference rate (`$0.40/M in`, `$1.60/M out`) for production budgeting.*

### 3.2 Domain Scaling, Non-Oracle Verifier False Positive & Truncation Anatomy

![Experiment A deep-dive: domain scaling and failure anatomy](../runs/test-time-compute-memory-eval/charts/ttc_domain_breakdown.svg)

| Domain | Greedy pass@1 | Sampled pass@1 | Majority@4 | Verifier BoN@4 | k=4 Lift (BoN − Maj) | Majority@8 | Verifier BoN@8 | Oracle@8 | Verifier FP Tasks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Coding** (6) | 50.0% | 77.1% | 88.7% | **96.7%** | **+8.0 pp** | 96.7% | 96.7% | 100.0% | 1 |
| **Math** (6) | 33.3% | 29.2% | 49.4% | **50.0%** | +0.6 pp | 66.7% | 66.7% | 66.7% | 0 |
| **Reasoning** (6) | 33.3% | 37.5% | 58.1% | **64.1%** | **+6.0 pp** | 66.7% | 66.7% | 66.7% | 0 |

- **Anti-circularity proof:** On `code_expr_trunc_zero`, one stochastic rollout passed all `3` public tests (using Python floor division `//`) while failing the hidden negative-division test, creating the observed `80.0%` `verifier_bon@4` vs `100.0%` `oracle@4` gap.
- **Horizontal vs. vertical serving law:** Never scale parallel rollouts past `N=4` before confirming `finish_reason != "length"` on `N=1..2`; `57/75` (`76.0%`) of stochastic failures were `token_budget_truncated` at `960` tokens.

## 4. Experiment B — Long-Horizon Context-Rot & Tool-Error Recovery

![Experiment B: Context-rot 2k to 32k and tool-error recovery](../runs/test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.svg)

### 4.1 Context-Rot Across `2k -> 32k` Tokens (20 Live Episodes)

| Horizon | Raw Prompt Tok | Raw Exact Match | Raw Field Acc | Raw Wall (ms) | Compact Total Tok* | Compact Exact Match | Compact Field Acc | Compact Wall (ms) | Token Compression | Accuracy Delta |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **2k** | 2,678 | 75.0% | 93.8% | 1,078 | 790 | **100.0%** | **100.0%** | 1,000 | **3.4×** | **+25.0 pp** |
| **4k** | 5,238 | 100.0% | 100.0% | 1,524 | 779 | **100.0%** | **100.0%** | 1,022 | **6.7×** | 0.0 pp |
| **8k** | 10,379 | 50.0% | 87.5% | 3,329 | 882 | **75.0%** | 75.0% | 1,936 | **11.8×** | **+25.0 pp** |
| **16k** | 20,514 | 50.0% | 87.5% | 7,290 | 825 | **75.0%** | **93.8%** | 1,224 | **24.9×** | **+25.0 pp** |
| **32k** | 41,081 | 50.0% | 87.5% | 25,420 | 883 | **100.0%** | **100.0%** | 1,908 | **46.52×** | **+50.0 pp** |
| **Overall (20)** | **15,978** | **65.0%** `[45,85]` | **91.3%** | **7,728** | **832** | **90.0%** `[75,100]` | **93.8%** | **1,418** | **19.2×** | **+25.0 pp** |

*\*Compact Total Tokens includes Stage-2 live `Qwen4-35B-A3B` checkpoint compaction tokens plus final synthesis tokens.*

- **Honest compaction failure mode measured:** In `ctx_8192_1`, live Stage-2 checkpoint folding returned the checkpoint-1 state unchanged (causing `4/4` stale fields and `5.0%` overall stale-fact rate), proving LLM memory compaction requires deterministic `last_rev` monotonicity guards.

### 4.2 Multi-Step Tool-Error Recovery (12 Stateful Episodes × 2 Regimes)

| Regime | Episodes | Recovery Rate (Wilson 95% CI) | Repeat Errors | Mean Turns | Mean Tokens / Episode | Token Savings |
|---|---:|---|---:|---:|---:|---:|
| `raw_unstructured` | 12 | `100.0%` `[75.8, 100.0]` | `0` | `3.50` | `4,982` | `1.00×` |
| `structured_error_scratchpad` | 12 | `100.0%` `[75.8, 100.0]` | `0` | `3.58` | **`1,512`** | **`3.29×` (`-69.6%`)** |

## 5. Honest Limitations & Scope Boundaries

- **Sample size & CI width:** With `18` TTC tasks and `4` scenarios per context-rot horizon (`20` episodes), bootstrap 95% CIs span ~`±17–20 pp`. Paired within-task/within-scenario comparisons reinforce directionality, but larger `N=100+` runs are required for tight cross-model rankings.
- **Fixed `max_tokens=960` TTC ceiling:** Proves the horizontal-vs-vertical compute wall; mapping the exact iso-token crossover requires a 2D `(max_tokens × N)` grid.
- **Stage-1 pruner specificity:** Stage-1 lexical filtering leverages service/directive tags realistic for structured tool telemetry; unstructured conversational logs require semantic/BM25 relevance filters.
- **Ceiling saturation in B2:** Because `Qwen4-35B-A3B` achieved `100%` recovery on 4–6 turn episodes with actionable remediation errors, B2 isolates **token-efficiency scaling (`3.29×`)** rather than an accuracy cliff.

## 6. Reproduce

```bash
cd runs/test-time-compute-memory-eval
python3 ttc_memory_bench.py
pytest test_ttc_memory_bench.py
```

## Portfolio Cross-Links

- Companion studies: [CS 28 — Test-Time Compute Verifier Eval](case-study-28-test-time-compute-verifier-eval.md) · [CS 17 — Memory Split-Brain & Fact-Drift Gate](memory-split-brain-and-fact-drift-gate.md) · [CS 31 — Live 3-Node Sparse-MoE KV-Cache SLOs](case-study-31-live-3toad-moe-kv-slo.md)
- Standalone template: [Template 04 — Pareto & Agentic CUA Harness Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- Linked Index: [docs/INDEX.md](../docs/INDEX.md)
- On-Site Enterprise Playbook: [Part 4 — Latency, Cost & Quality 3-D Pareto](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- 2-Week On-Site SOW: [Template 06 — On-Site 2-Week SOW & Day-10 Handover](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
- 5-Day Remote Audit: [MIT OSS Tools Hub](../site/oss-tools-hub.html) · [Offline Reproduction Guide](../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../site/proof-matrix.html)
