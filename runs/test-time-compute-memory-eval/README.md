# CS 36 — Test-Time Compute Scaling Frontiers & Long-Horizon Agentic Memory Decay

Promoted from `rd-labs/test-time-compute-and-agentic-memory-eval/` (`6fef639ba`). Replays **307 real live `Qwen4-35B-A3B` completions** (`559,927` total tokens, bounded concurrency `<= 2`, `$0.00` local cluster compute spend) from [`ci_replay_fixture.json`](ci_replay_fixture.json) deterministically with zero network calls.

## Headline Measured Results (Live Qwen4-35B-A3B Replay)

1. **Experiment A — Test-Time Compute (TTC) Scaling Frontier (18 verifiable tasks, 162 completions, `145,795` tokens):**
   - `sampled_pass@1` (**47.9%**, `1,883` tok/correct) beats `greedy_pass@1` (**38.9%**, `2,268` tok/correct) by **+9.0 pp** while cutting tokens-per-correct **-17.0%**.
   - Non-oracle **`verifier_bon@2` (61.1%)** and **`verifier_bon@4` (70.2%)** strictly Pareto-dominate naive `majority@2` (`55.6%`) and `majority@4` (`65.4%`), capturing `99.3%` and `98.5%` of `oracle@k` headroom (`96.7%` Coding at `k=4`, half the token cost of `majority@8`).
   - **Horizontal vs vertical compute boundary:** `57/75` (`76.0%`) of all stochastic sample failures terminated with `finish_reason="length"` at `max_tokens=960`.
   - Includes 2 `weak_sanity` anti-circularity controls and measures a live non-oracle verifier false positive on `code_expr_trunc_zero` (`80.0%` BoN@4 vs `100.0%` Oracle@4).
2. **Experiment B1 — Long-Horizon Context-Rot (`2k -> 4k -> 8k -> 16k -> 32k` tokens, 20 episodes):**
   - `raw_full_history` exact match collapses from `75% (2k) / 100% (4k)` to a flat **50.0%** cliff at `8k / 16k / 32k` (`65.0%` overall); `7/7` (`100%`) of raw failures occur on the multi-hop arithmetic accumulator (`budget_usd`), not static key overwrites.
   - Two-stage **`compacted_scratchpad`** (counting all live Qwen4 checkpoint compaction tokens) raises overall exact match to **90.0%** (**+25.0 pp**; **100.0%** at `32k`), cuts `32k` token consumption **46.52×** (`41,081 -> 883` tok) and wall latency **13.3×** (`25.4s -> 1.9s`), while exposing a **5.0% (`1/20`)** stale-fold compaction risk.
3. **Experiment B2 — Multi-Step Stateful Tool-Error Recovery (12 episodes × 2 regimes across 4 error classes):**
   - Both regimes achieve **100.0% (`12/12`)** recovery with `0` repeat-error loops; `structured_error_scratchpad` cuts mean tokens per episode **3.29×** (`4,982 -> 1,512`, `-69.6%`).

## Reproduce offline

```bash
python3 ttc_memory_bench.py
pytest test_ttc_memory_bench.py
```

## Artifacts

- `ttc_memory_bench.py` — deterministic offline replay harness & RFC 8785 provenance API (`seed=20261218`, `n_boot=2000`).
- `ttc_memory_eval/` — sanitized evaluation package (verifiers, sandbox, exact combinatorial stats, context-rot & tool-error environments, chart renderer).
- `ci_replay_fixture.json` — frozen 307-completion live Qwen4-35B-A3B replay fixture (`md5: 4ecbf5b40596b5a1b31936a2e0962329`).
- `results.json` — committed metrics (`md5: 9987c09e6eb3e523f943513251a5d5dd`, `config_sha256: 760bc139ea697cfe90b68416739963421d75b69e116fc1552b5b3f6242c481b7`).
- `charts/` — `ttc_pareto_frontier.{svg,png}`, `context_rot_and_tool_recovery.{svg,png}`, `ttc_domain_breakdown.{svg,png}`.
- `test_ttc_memory_bench.py` — deterministic offline pytest pin suite.
