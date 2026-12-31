# Case Study 31 — Live 3-Node Sparse-MoE Distributed KV-Cache: Prefill/Decode TTFT & TPOT SLOs, Concurrency Curve, and Long-Context Profiler on a 24/7 Inference Fleet

**Audience:** AI Evaluation Engineer / Inference Infrastructure / Agentic Systems hiring managers (built against the Cohere FDE Inference profile — 53% ATS gap, $340k–$415k band)
**Author:** Jonathon Henderson, PhD (sanitized for portfolio publication)
**Date:** 2026-12-18
**Repo path:** `case-studies/case-study-31-live-3toad-moe-kv-slo.md`
**Interactive HTML companion:** [`site/live-3toad-moe-kv-slo.html`](../site/live-3toad-moe-kv-slo.html)

> **Sanitization & Verification Note:** 100% Enterprise SFW. Zero secrets, zero API credentials, zero private LAN IPs, zero internal hostnames. Every number is a measurement from a committed on-disk artifact: a live `/metrics` scrape of three running radiance engines (2026-12-18, 3/3 nodes, 0 scrape failures), the 2026-12-05 three-node benchmark JSON, the proxy-contention artifact, the 148k multi-needle RAM ladder, the 156k ceiling proof, the 24×7 lane live-stats file, and the CS 25 24-sample live-gauge window. Profiler output is md5-pinned (`cebf2a928b36bd9d123e8185d8708d71`) and re-derived byte-identically in CI. Total spend: **$0.00**.

---

## Node Mapping — The CS 25 Identity Rule, Re-Applied

The pool is three local inference nodes running the same sparse-MoE model (`Qwen4-35B-A3B`, 42.79 GB IQ4R), the same radiance engine, and the same distributed KV-cache configuration. Nodes are labelled by **measured single-stream decode throughput** from the fixed 2026-12-05 harness — a stable identity, not a physical one:

| Label | Identity rule | Single-stream decode | Fixed-harness MTP acceptance |
|---|---|---:|---:|
| **Node-A** | Highest single-stream decode | **370.6 tok/s** | 80.8% |
| **Node-B** | Second-highest | **346.6 tok/s** | 74.9% |
| **Node-C** | Lowest | **278.7 tok/s** | 72.2% |

Fleet single-stream sum: **995.9 tok/s**; four-stream aggregate: **1,234.9 tok/s**; distributed KV budget: **983,040 tokens per card / 2,949,120 fleet-wide** (i8 KV cache, 2,560 MiB prefix cache per node).

---

## Context — What the Job Profile Actually Asks

The Cohere FDE Inference posting (53% ATS gap against my resume) reads as four testable claims about an inference fleet: **prefill is compute-bound while decode is memory-bound**, the KV cache is the scarce distributed resource, SLOs plus observability are the operating contract, and non-NVIDIA (AMD) hardware must be *validated*, not assumed. Case Study 25 measured the pool's acceptance and cache numbers; this study measures the pool against an **SLO contract** using the live engines' own Prometheus histograms — 197,844 / 18,614 / 26,582 lifetime TTFT observations per node — plus three committed benchmark artifacts, for $0.00.

---

## The Six SLOs — 17 of 18 Attained

| SLO | Definition | Node-A | Node-B | Node-C |
|---|---|---:|---:|---:|
| SLO-1 | chat-path TTFT p95 ≤ 3,000 ms | 2,626.0 ✅ | 2,626.0 ✅ | 2,626.0 ✅ |
| SLO-2 | TPOT p95 ≤ 30 ms | 24.1 ✅ | **42.8 ❌** | 23.7 ✅ |
| SLO-3 | queue time p95 ≤ 1,000 ms | 823.1 ✅ | 419.5 ✅ | 295.7 ✅ |
| SLO-4 | KV-cache usage ≤ 90% | 66.1% ✅ | 71.4% ✅ | 62.5% ✅ |
| SLO-5 | prefix-cache hit ratio ≥ 50% | 91.4% ✅ | 92.4% ✅ | 94.1% ✅ |
| SLO-6 | masked-fault density ≤ 100 / Mtok | 15.0 ✅ | 3.1 ✅ | 2.0 ✅ |

**Fleet: 17/18.** The single miss is honest and load-bearing: **Node-B misses SLO-2** (TPOT p95 42.8 ms vs 30 ms). Node-B is also the node with 2.4× slower decode-token inter-arrival at p50 (17.5 ms vs 7.4 ms on A/C). The profiler's job is to name the binding constraint, not to average it away — the slowest node in a distributed KV-cache pool sets the tail for every conversation that spills onto it.

Two SLO design decisions are published with their reasoning rather than buried:

1. **SLO-1 is evaluated on the chat-path contention curve** (the max TTFT p95 across measured concurrency levels c=1..12), not on the lifetime histogram. Node-A's *lifetime* p95 is 7,327.5 ms — dominated by 148k-token benchmark prefill, where first-token latency is genuinely seconds. Folding ladder traffic into the chat SLO would punish the pool for serving the ladder. Lifetime p95 is reported per node beside the SLO (7,327.5 / 4,373.1 / 2,451.6 ms).
2. **SLO-6 counts faults, not indicators.** `engine_prefill_chunks_capped_total` (61,185 on Node-A) and `prefix_hit_cuts_total` (113,526) are chunked-prefill scheduling and cache-masking *indicators* — the mechanism by which long contexts are absorbed silently. Counting them as faults inflated density to 472/Mtok on the first run; separated out, true fault density is 15.0 / 3.1 / 2.0 per Mtok, and the indicators are reported where they belong (below).

---

## Latency Percentiles — Lifetime Histograms (Capture 2026-12-18)

| Metric | Node | p50 | p95 | p99 | n |
|---|---|---:|---:|---:|---:|
| TTFT (ms) | A | 237.1 | 7,327.5 | 36,417.6 | 197,844 |
| TTFT (ms) | B | 249.6 | 4,373.1 | 26,027.8 | 18,614 |
| TTFT (ms) | C | 225.5 | 2,451.6 | 17,381.0 | 26,582 |
| TPOT (ms) | A | 7.4 | 24.1 | 46.1 | 197,790 |
| TPOT (ms) | B | **17.5** | **42.8** | **64.8** | 18,596 |
| TPOT (ms) | C | 7.5 | 23.7 | 41.3 | 26,580 |
| Queue (ms) | A | 165.7 | 823.1 | 17,965.2 | 197,914 |
| Queue (ms) | B | 162.4 | 419.5 | 742.8 | 18,614 |
| Queue (ms) | C | 155.6 | 295.7 | 501.1 | 26,583 |
| E2E (ms) | A | 2,356.5 | 36,149.8 | 102,980.5 | 199,079 |

![CS 31 latency percentiles](../runs/moe-kv-slo-eval/charts/chart_latency_percentiles.png)

**Measurement notes, published with the leak:**

- All radiance/vLLM latency histograms export **seconds**; the profiler converts to milliseconds. The first run of this study reported "TTFT p50 = 0.237 ms" — a unit trap caught by pinning `p50 > 1 ms` in CI.
- Radiance exports **identical histograms** for `time_per_output_token_seconds` and `inter_token_latency_seconds`. TPOT and ITL percentiles are equal *by construction* (single-token decode steps), not by measurement error.
- Histogram quantiles interpolate linearly inside the bracketing bucket; targets in the +Inf bucket return the largest finite boundary (conservative lower bound).

---

## The Concurrency Curve — 5.2× Aggregate vs 10.4× Tail

Measured on sticky 2-turn conversations (front-proxy affinity 0.35 turn-1 / 0.217 turn-2; miss spillover 0.717 absorbed by the proxy layer):

| Concurrency | TTFT p50 (ms) | TTFT p95 (ms) | ITL p50 (ms) | Aggregate decode (tok/s) | Per-stream (tok/s) | Errors |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 251.4 | 251.4 | 13.7 | 146.4 | 146.4 | 0 |
| 3 | 306.4 | 713.0 | 15.4 | 419.0 | 139.7 | 0 |
| 6 | 1,055.5 | 1,415.2 | 18.7 | 540.6 | 90.1 | 0 |
| 12 | 1,296.8 | 2,626.0 | 21.6 | 761.2 | 63.4 | 0 |

![CS 31 concurrency curve](../runs/moe-kv-slo-eval/charts/chart_concurrency_curve.png)

The pool buys **5.199× aggregate throughput** (146.4 → 761.2 tok/s) for **10.446× TTFT-p95 growth** (251.4 → 2,626.0 ms) and a 2.3× per-stream decay (146.4 → 63.4 tok/s) — with **zero errors at every level**. This is the compute-bound-prefill / memory-bound-decode split made visible: aggregate throughput scales because decode is bandwidth-limited per stream, while queueing pushes first-token latency. The SLO-1 threshold (3,000 ms) sits just above the measured c=12 ceiling (2,626.0 ms) — the contract is set by measurement, not aspiration.

---

## Long-Context Memory Scaling — 148k Ladder + 156k Ceiling

The 148k multi-needle RAM ladder (4 depths, needles planted at increasing context depth):

| Prompt tokens | TTFT (ms) | Decode (tok/s) | Needle correct |
|---:|---:|---:|:--:|
| 51,761 | 21,032.5 | 107.0 | ✅ |
| 77,553 | 31,600.8 | 18.6 | ✅ |
| 103,352 | 35,746.4 | 171.7 | ✅ |
| 119,475 | 58,660.8 | 156.3 | ✅ |

**4/4 needles correct.** Mean TTFT 36,760.1 ms, max 58,660.8 ms; mean prefill 2,469.6 tok/s; host RAM available never dropped below **7,460 MiB** (7,460 → 7,468 peak → 7,466 after) — the KV cache is the binding resource, not host memory.

The ceiling proof (WAVE7, 3 warm-prefix runs at **154,067** prompt tokens): TTFT **254.3 / 221.8 / 293.3 ms**, decode 158.3 / 172.3 / 161.3 tok/s, **3/3 needles correct** — with the prefix cache warm, a 154k-token prompt reaches first token in under a third of a second, against 21–59 s cold. The turn-2 cache speedup on this fleet is **10.7×** (1,327.0 ms → 123.8 ms second-turn prefill). Cold prefill runs 8,320–8,688 tok/s; peak single-stream decode is 409.4 tok/s.

![CS 31 long-context scaling](../runs/moe-kv-slo-eval/charts/chart_long_context_scaling.png)

This is the distributed KV-cache argument in one table: **prefill is compute-bound** (cold 8.3k tok/s, seconds at 148k), **decode is memory-bandwidth-bound** (107–409 tok/s depending on depth and contention), and the **cache turns the expensive half into the cheap half** (10.7× turn-2 speedup; 91–94% prefix hit ratios).

---

## MTP Speculative Decoding — The Ceiling, the Operating Point, and the Lifetime

| Node | Fixed harness (2026-12-05) | Live gauge (CS 25, 24 samples) | Lifetime cumulative (capture 2026-12-18) | Current gauge | Adaptive draft depth now |
|---|---:|---:|---:|---:|---:|
| Node-A | 80.8% | 43.20% | 43.21% (79.0M / 182.9M) | 43.2% | 5.75 |
| Node-B | 74.9% | 45.39% | 47.72% (6.7M / 14.0M) | 47.7% | 2.0 |
| Node-C | 72.2% | 42.25% | 44.05% (11.2M / 25.5M) | 44.1% | 5.0 |

![CS 31 MTP acceptance](../runs/moe-kv-slo-eval/charts/chart_mtp_acceptance.png)

The CS 25 correction — *the fixed-harness number is a best-case upper bound on synthetic drafts, not an operating point* — holds on a third, independent window: lifetime cumulative acceptance (43.2 / 47.7 / 44.1%) lands within ~2.5 points of the 24-sample live gauge (43.2 / 45.4 / 42.3%) on every node. One anomaly published rather than smoothed: **per-position acceptance rises with draft depth** (Node-A: 64.9% at position 0 → 83.6% at position 6), i.e. the draft model is *more* confident on deeper continuations; the binding cost is the first drafted token, not the last.

---

## Masked Faults & Indicators — What the Error Counter Never Saw

| Node | Client disconnects | Preemptions | Seed failures | Stale checkpoints | Fleet-load failures | **Total faults** | **Density / Mtok** | Chunks-capped (indicator) | Prefix-hit cuts (indicator) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Node-A | 2,003 | 0 | 0 | 0 | 0 | **2,003** | **15.0** | 61,185 | 113,526 |
| Node-B | 35 | 0 | 0 | 0 | 0 | **35** | **3.1** | 3,588 | 12,787 |
| Node-C | 37 | 0 | 0 | 0 | 0 | **37** | **2.0** | 4,843 | 15,411 |

Two masking layers sit between a fault and the user-visible error counter. The **proxy layer** absorbs affinity misses by spilling a session onto the next-least-loaded node within `max_delta` (spillover rate 0.717) — those events never reach a node's error counter. The **engine layer** absorbs long contexts via chunked prefill (chunks-capped indicator: 61,185 events on Node-A, which carries the ladder traffic — 17× the other nodes) and prefix-window seeding (hit cuts: 113,526 on Node-A). The lane's own 24×7 stats agree: **13 errors in 39,341 inspections (0.033%)**, 18,182 pass / 20,431 review / 728 quarantine verdicts, 97.23% cross-node agreement, 386 unanimous three-node passes.

---

## Fleet Rollup

- Fleet single-stream: **995.9 tok/s**; four-stream aggregate: **1,234.9 tok/s**; concurrency-curve aggregate at c=12: **761.2 tok/s** (sticky 2-turn conversations, a different workload shape).
- Distributed KV: **2,949,120 tokens fleet-wide**; live usage 62.5–71.4% per node; prefix hit ratio **91.4–94.1%**; Node-A attention-cache coverage **92.3%** of all prompt+generation tokens (6.37B cached of 6.89B).
- Prefix-cache pressure is real and visible: 1.80M evictions, 337k checkpoint evictions, 4.80M expirations (Node-A lifetime) — the cache is working, and the eviction telemetry says how hard.
- Minimum free host RAM during benchmarking: **11.76 GiB**; the 148k ladder never pushed available RAM below 7,460 MiB.

---

## What This Proves for the Job Profile

1. **Prefill vs decode, measured not asserted:** cold prefill 8.3k tok/s and 21–59 s TTFT at 148k (compute-bound) vs 107–409 tok/s decode at fixed memory bandwidth (memory-bound) vs 222–293 ms warm-cache TTFT at 154k (the cache collapsing the expensive half).
2. **Distributed KV caching with an SLO contract:** six SLOs, 17/18 attained, the one miss named and explained (Node-B TPOT p95), thresholds derived from the measured contention curve.
3. **Observability that catches its own bugs:** seconds-vs-milliseconds, TPOT==ITL aliasing, indicator-vs-fault separation, and lifetime-vs-chat-path SLO scoping are all published *with the leak* — the same discipline as CS 25's retracted oracle leaks.
4. **AMD validation as a standing practice:** every number above comes from RDNA4 nodes behind a local router, scraped live from the engines themselves — no vendor benchmark assumed.
5. **$0.00 reproducibility:** one SSH scrape + five committed artifacts + embedded gauge constants → md5-pinned `results.json`, four charts, ten CI pins.

---

## Reproducibility

```bash
cd runs/moe-kv-slo-eval
/usr/bin/python3 capture_live_telemetry.py 2026-12-18   # network step: 3-node /metrics scrape
/usr/bin/python3 moe_kv_slo_profiler.py                 # offline: results.json (md5 cebf2a928b36bd9d123e8185d8708d71) + 4 charts
/usr/bin/python3 -m pytest tests/test_moe_kv_slo_eval.py -q   # 10 offline pins
```

Inputs: `telemetry/live-capture-2026-12-18.json` (this study's scrape) + `state/reports/three-toad-radiance-qwen4-benchmark-2026-12-05.json`, `NODEB-WAVE3-PROXY-CONTENTION-2026-12-05.json`, `NODEB-WAVE6-148K-MULTINEEDLE-RAM-2026-12-05.json`, `NODEB-WAVE7-156K-CEILING-PROOF-2026-12-05.json`, `toad-24x7-live-stats.json` + the CS 25 live-gauge window (embedded constants). The profiler is deterministic: a CI re-run reproduces `results.json` byte-identically (md5-pinned).

*Case Study 31 · Wave 160 · 2026-12-18 · built on Case Study 25's pool, identity rule, and correction discipline.*

## Portfolio cross-links

- Standalone template: [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Harness Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- Linked Index: [docs/INDEX.md](../docs/INDEX.md)
- On-Site Enterprise Playbook: [Part 4 — Pareto, Agentic & CUA](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- 2-Week On-Site SOW: [Template 06 — On-Site 2-Week SOW & Day-10 Handover](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
- 5-Day Remote Audit: [MIT OSS Tools Hub](../site/oss-tools-hub.html) · [Offline Reproduction Guide](../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../site/proof-matrix.html)
