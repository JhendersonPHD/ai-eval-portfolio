# CS 31 — Live 3-Node Sparse-MoE Distributed KV-Cache: TTFT/TPOT SLOs & Long-Context Profiler

Wave 160 (2026-12-18). Reproducible, offline-after-capture profiler over the
live 3-Toad `Qwen4-35B-A3B` radiance fleet, built for the Cohere FDE
Inference job profile (prefill compute-bound vs decode memory-bound,
distributed KV caching, SLOs/observability). Cost: **$0.00** (SSH scrape of
already-running engines + committed on-disk artifacts; no API calls).

## Files

| File | Role |
|---|---|
| `capture_live_telemetry.py` | SSH + `curl :8082/metrics` × 3 toads → `telemetry/live-capture-<date>.json` (the ONLY network step). |
| `moe_kv_slo_profiler.py` | Offline: snapshot + 5 committed `state/reports` artifacts + embedded CS 25 live-gauge constants → `results.json` + 4 charts (SVG+PNG). Deterministic: re-run is byte-identical (md5-pinned in tests). |
| `results.json` | MTP acceptance (fixed/gauge/lifetime), KV & prefix cache, latency percentiles, concurrency curve, long-context scaling, masked-fault density, 6 SLOs, fleet rollup. |
| `charts/` | `chart_latency_percentiles`, `chart_concurrency_curve`, `chart_long_context_scaling`, `chart_mtp_acceptance`. |
| `tests/test_moe_kv_slo_eval.py` | 10 offline pins (schema, determinism, percentile monotonicity/units, MTP cross-artifact, concurrency monotonicity, long-context accuracy, SLO consistency, fault/indicator separation, sanitization, charts+snapshot surface). |

## Run

```bash
/usr/bin/python3 capture_live_telemetry.py 2026-12-18   # network: fleet scrape
/usr/bin/python3 moe_kv_slo_profiler.py                 # offline: results + charts
```

## Measurement notes (the honest ones)

1. **Units.** All radiance/vLLM latency histograms export **seconds**;
   `percentiles()` converts to milliseconds. A sub-ms TTFT p50 would mean
   the conversion regressed (pinned in tests).
2. **TPOT == ITL by construction.** Radiance exports *identical* histograms
   for `time_per_output_token_seconds` and `inter_token_latency_seconds`
   (single-token decode steps). Equal percentiles are an engine property,
   not a measurement error.
3. **SLO-1 (TTFT p95) is evaluated on the chat-path contention curve**
   (max over c=1..12, `2626.0 ms ≤ 3000 ms`). The *lifetime* histogram p95
   (Node-A `7327.5 ms`) is dominated by 148k long-context benchmark prefill
   and is reported separately per node as `ttft_p95_ms_lifetime` — folding
   it into the chat SLO would punish the pool for serving the ladder.
4. **Faults vs indicators.** `engine_prefill_chunks_capped_total` and
   `prefix_hit_cuts_total` are scheduling/cache-masking *indicators*, not
   faults; SLO-6 counts only client disconnects, preemptions, seed
   failures, stale checkpoints and fleet-load failures.
5. **Histogram quantiles** interpolate linearly inside the bracketing
   bucket; a target in the +Inf bucket returns the largest finite boundary
   (conservative lower bound).
6. **Node identity** follows the CS 25 rule: rank by fixed-harness
   single-stream decode (370.6 / 346.6 / 278.7 tok/s → Node-A/B/C).

## Headline results (capture 2026-12-18)

- SLO attainment: **Node-A 6/6 · Node-B 5/6 · Node-C 6/6** (fleet 17/18).
  Node-B misses SLO-2 only: TPOT p95 `42.8 ms > 30 ms` — the slowest node
  (p50 `17.5 ms` vs `7.4 ms` on A/C) is the binding constraint.
- KV usage 62–71% of a 983,040-token/card budget; prefix hit ratio
  91.4–94.1%; lifetime attention-cache coverage 92.3% (Node-A).
- Concurrency: aggregate decode `146.4 → 761.2 tok/s` (5.2×) from c=1→12
  while TTFT p95 grows `251.4 → 2626.0 ms` (10.4×); zero errors at every
  level; per-stream throughput decays 146.4 → 63.4 tok/s.
- Long context: 148k multi-needle ladder 4/4 needles correct, TTFT
  `21.0 → 58.7 s` (cold prefill 8,320–8,688 tok/s); warm-prefix 154k
  ceiling proof TTFT `222–293 ms`; turn-2 cache speedup 10.7×; host RAM
  never dropped below 7,460 MiB available.
- MTP acceptance: fixed-harness ceiling 80.8/74.9/72.2% vs live operating
  point 43.2/45.4/42.3% — the CS 25 correction holds on a third window.
- Masked faults: 2,003/35/37 (density 15.0/3.1/2.0 per Mtok, all ≤ 100);
  chunks-capped indicator 61,185/3,588/4,843 marks where long-context
  chunked prefill did the masking.
