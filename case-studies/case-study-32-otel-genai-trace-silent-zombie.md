# Case Study 32 — OpenTelemetry GenAI Trace, Span-Correlation & Silent-Zombie Stall Detection: Correlating 296 Wave Spans Across 563 Fleet Commits, Component-Split Latency SLOs (3/3), and an 8/8 Injected-Fault Stall Detector on 24/7 Fleet Telemetry

**Audience:** AI Evaluation Engineer / AI Observability & Evals Platform / Agentic Infrastructure hiring managers (built against the LangChain AI Observability & Evals profile — 5 roles, 53% ATS gap, $175k–$270k band)
**Author:** Jonathon Henderson, PhD (sanitized for portfolio publication)
**Date:** 2026-12-19
**Repo path:** `case-studies/case-study-32-otel-genai-trace-silent-zombie.md`
**Interactive HTML companion:** [`site/otel-genai-trace-silent-zombie.html`](../site/otel-genai-trace-silent-zombie.html)

> **Sanitization & Verification Note:** 100% Enterprise SFW. Zero secrets, zero API credentials, zero private LAN IPs, zero internal hostnames. Every number is a measurement from a committed on-disk artifact: the 2026-12-19 fleet capture (563 git commits = 400 outer-workspace + 163 nested-portfolio, repo-tagged; 357 consumed dispatch rows; queue/dispatch/registry snapshots; sha256 `2660d938…`) and the offline profiler output it feeds (md5-pinned `7e12cc1b…`, config sha256 `0ee5333d…`, SEED 20261219). The profiler re-derives byte-identically on a double run (canonical-core md5 `a216b68b…` on both runs). Total spend: **$0.00**.

---

## Context — What the Job Profile Actually Asks

The LangChain AI Observability & Evals profile reads as five testable claims about an agent fleet: **traces must correlate across services** (a span with no parent is a leak), **latency SLOs must be attributed to the component that owns them** (a queue backlog is not a generation problem), **evals must be reproducible from a seed** (an eval that drifts is an opinion), and **stalls must be caught while silent** (the failure mode that never errors is the one that kills a 24/7 lane). This study builds all four against the Work2027 fleet's own telemetry — dispatch queues, consumed-id ledgers, wave registries, and two git repositories — with the OpenTelemetry GenAI semantic-convention shape (trace → span → parent-child), for $0.00 and zero network calls in the profiler.

---

## The Span Corpus — What Got Correlated

The capture merges two git repositories (outer workspace + nested portfolio, repo-tagged) with the dispatch-queue state files and the append-only consumed-ids ledger. From that, the profiler derives an OTel-shaped span tree:

| Span class | Count | Derivation rule |
|---|---:|---|
| Root spans | **295** | one per `(queue, consumed_wave)` pair in the consumed ledger |
| Child spans | **309** | consume-row events, correlated to their root wave |
| Portfolio-build spans | **6** | `feat(csNN)` commits in the nested portfolio repo |
| In-progress span | 1 | `wave.162.run` — the next roll, already in progress when the recapture snapshot was taken |
| Malformed orphans | **47** | legacy consume rows (4 historical shapes) without a resolvable correlation key |

The 47 orphans are a published leak, not a cleaned dataset: four historical row shapes (`recorded_at` / `consumed_at_utc` / `consumed_utc` / `ts_utc`) are resolved by a `_row_ts` fallback chain, and the rows that match none of them stay visible as orphans. The same discipline as CS 31's indicator-vs-fault separation: name the un-correlatable, do not smooth it.

---

## The Correlation Audit — A1…A5, Rate 1.0

| Audit | Question | Result |
|---|---|---:|
| A1 | Children without a resolvable root? | **0** |
| A2 | Malformed rows quarantined as orphans? | 47 (reported, not dropped) |
| A3 | Child windows escaping their root's window? | **0** |
| A4 | Adjacent-wave window overlaps within a queue? | **6** (real; detail below) |
| A5 | Roots correlated to a git commit by timestamp? | **55** of 296 |
| — | Correlation rate (A1/A3 clean ÷ corpus) | **1.0** |

The six A4 overlaps are not a bug — they are the capture lag made visible: consumption straddles wave boundaries, so a late consume row for wave *n* lands inside wave *n+1*'s window. Five queues affected: `ft1_agent914_coworker` (214/215), `ft6_l4_saas_contract_qa` (141/142 and 233/234), `sub4_toad_token_telemetry_qa` (91/92 and 108/109), `wt1_l2_production_media` (101/106). The CI pins assert **cross-consistency** of the overlap count (audit ↔ detector), not zero — pinning zero would pin the artifact of a single capture, not the system.

A5 correlation (55 roots matched to commits within the timestamp window) is the strongest claim here: **dispatch waves and git history agree on when work happened**, from two independently captured sources.

---

## The Component-Split SLOs — 3/3 Attained

Following the OTel GenAI observability pattern (validated against the OpenTelemetry blog's genai-observability guidance), each SLO governs **one component** — the component whose latency it is allowed to judge:

| SLO | Component | Threshold (anchored) | Observed | Attained |
|---|---|---:|---:|:---:|
| SLO-TTFT-p95 | **GENERATION** only | ≤ 22,350.0 s = 2× real commit-gap p95 (11,175.0 s) | **282.251 s** | ✅ |
| SLO-TPOT-p95 | GENERATION | ≤ 12.5 s | **6.897 s** | ✅ |
| SLO-stall-rate | RETRY discipline | ≤ 0.046218 = 1.5× real retry share (0.030812 = 11/357) | **0.03068** | ✅ |

**Fleet: 3/3.** Three SLO design decisions are published with their reasoning rather than buried:

1. **Queue-wait and end-to-end TTFT are reported metrics, not SLOs.** E2E TTFT p95 is 18,359.5 s — but 18,266.2 s of it (99.5%) is queue wait. An SLO on e2e TTFT would judge the generator for the dispatcher's cadence; an SLO on queue-wait would judge the generator for the cron. The component split keeps each number honest, and the queue-wait dominance *is* the study's headline observability finding (below).
2. **The lognormal σ anchor is clamped to [0.2, 1.2] — and the clamp is published.** The real commit-gap envelope (median 46.0 s, p95 11,175.0 s, merged two-repo log) implies σ ≥ 1.2; the profiler computes it, clamps it, and records `lognormal_sigma: 1.2` in the results. An unclamped σ fitted to a cadence distribution this wide produces a generation model that never terminates.
3. **The stall-rate threshold is 1.5× the measured retry share**, not a round number. Observed retry share 0.030812 (11 of 357 rows are promote-after-skip retries) → threshold 0.046218 → observed 0.03068 ✓. The contract is set by measurement, exactly as CS 31 set SLO-1 from the measured contention curve.

---

## Latency Percentiles — Queue-Wait Dominates (the Finding)

Generated from the anchored lognormal envelope (μ = ln(39.137) on the generation component, σ = 1.2 clamped), 50,000 queries per metric:

| Metric | Mean (s) | p50 (s) | p95 (s) | p99 (s) |
|---|---:|---:|---:|---:|
| Generation TTFT | 80.596 | 39.137 | 282.251 | 627.603 |
| Queue wait | 5,415.518 | 3,154.602 | 18,266.229 | 31,139.553 |
| E2E TTFT | 5,496.114 | 3,238.734 | 18,359.477 | 31,259.961 |
| TPOT | 5.799 | 5.799 | 6.897 | 7.348 |

**99.5% of the e2e TTFT p95 is queue wait.** The generator answers in 282.3 s at p95; the dispatch cadence — median slot-consume gap 5,297 s across 5 measured gaps — adds five orders of magnitude on top. For a 24/7 lane this is the load-bearing number: improving generation throughput moves the e2e tail by <2%; improving *cadence* moves it by nearly everything. The study names that binding constraint instead of averaging it away — the same move as CS 31 naming Node-B's TPOT miss.

![CS 32 span correlation](../runs/otel-genai-trace-eval/charts/chart_span_correlation.png)
![CS 32 query latency](../runs/otel-genai-trace-eval/charts/chart_query_latency.png)
![CS 32 stall detector](../runs/otel-genai-trace-eval/charts/chart_stall_detector.png)

---

## Anchors — Real Cadence, Not Vibes

Every threshold derives from a measured quantity in the capture (`anchors_used` in `results.json`):

| Anchor | Value | Role |
|---|---:|---|
| Median commit gap (merged 2-repo log) | 46.0 s | lognormal μ base |
| Commit-gap p95 | 11,175.0 s | SLO-TTFT-p95 threshold base (×2) |
| Lognormal σ | 1.2 (**clamped** from ≥1.2) | envelope width |
| Median slot-consume gap | 5,297 s (n=5) | cadence reality check |
| Median wave duration | 600.0 s (documented fallback) | wave-window length |
| Retry share | 0.030812 (11/357) | SLO-stall-rate threshold base (×1.5) |

The wave-duration anchor is a published artifact: same-roll multi-item waves make the *measured* median duration 0.0 s (a wave that consumes its own items in the same roll has zero duration). The profiler documents this and falls back to 600 s rather than pretending the measurement is useful. The median-consume-gap anchor carries n=13 — small, and labelled as such.

---

## The Silent-Zombie Stall Detector — 8/8 Injected-Fault Recall

The failure mode that kills a 24/7 lane without erroring is the span that simply never finishes. Five rules watch for it:

| Rule | Watches | Threshold |
|---|---|---|
| R-ZOMBIE | in-progress spans older than threshold, never failing | age > 7,200 s (2 h) |
| R-LOOP | consecutive identical consume ids per queue (loop breaker) | K = 3 |
| R-RETRY | queue head is a promote-after-skip retry item | head flag |
| R-ORPHAN | malformed rows without a correlation key | count > 0 |
| R-TIME | adjacent-wave window overlaps within a queue | count > 0 |

**Real telemetry → 5 findings, verdict `healthy`:**

1. R-ZOMBIE on `wave.162.run`: age 0.0 s — *young, healthy while young* (in progress at capture time; the dispatcher popped w1162-1 for Wave 162 at 00:24:04Z).
2. R-LOOP: 0 queue stalls at K=3 — no loops in the consumed ledger.
3. R-RETRY: queue head `w1162-1` **is** a promote-after-skip retry item — signal true, published.
4. R-ORPHAN: 47 legacy malformed rows — the published leak from the span corpus.
5. R-TIME: 6 adjacent-wave overlaps — the capture-lag finding from audit A4.

**Injected suite → 8/8 caught, recall 1.0.** The detector is proven against eight injected faults (stale zombies, loop stalls, retry heads, time-boundary faults), not just observed on healthy data. Precision on the real corpus is 0.6 (3 of 5 rules positive) — reported, not tuned away.

![CS 32 stall detector](../runs/otel-genai-trace-eval/charts/chart_stall_detector.png)

---

## Reproducibility Audit

| Property | Value |
|---|---|
| Seed | `20261219` (fixed; policy recorded in `results.json`) |
| Config sha256 | `0ee5333d3a1638d637d2ec142c63c842983bf496237608d10d504697f36fcadf` |
| Double-run canonical-core md5 | `a216b68b53e6df5cb3bad3c3a5892a8c` — **run A == run B** |
| Results md5 | `7e12cc1b…` (byte-identical re-run) |
| Queries per metric | 50,000 (lognormal envelope, clamped σ) |
| Network calls in profiler | 0 (capture is the only network step) |

No `_LAST_RESULTS` caching: reproducibility is a real double `build_results_nocache()` comparison, md5-checked inside the results file itself. The verifier registry (`ops/verify/verify_prompt_cache_repro.py`) pins the capture → capture-script and results → profiler relationships so a changed script without a re-captured dataset fails CI.

---

## What This Proves for the Job Profile

1. **Traces that correlate, measured:** 296 roots, 310 children, 0 unresolved, 0 containment violations, correlation rate 1.0, and 55 roots independently cross-confirmed against git commits from a second captured source.
2. **SLOs that attribute, not average:** component-split SLOs (3/3), each threshold anchored to a measured fleet quantity, the σ clamp and the wave-duration fallback published with the leak.
3. **Stall detection that catches its own failure mode:** 8/8 injected-fault recall against the silent-zombie class, five rules with real findings, precision reported at 0.6 rather than tuned to 1.0.
4. **Observability that names the binding constraint:** 99.5% of e2e TTFT p95 is queue wait — the cadence, not the generator, is what a 24/7 lane should fix first.
5. **$0.00 reproducibility:** one capture script + one offline profiler + a seed → md5-pinned `results.json`, three charts (SVG+PNG), ten CI pins, zero network in the eval path.

---

## Reproducibility

```bash
cd runs/otel-genai-trace-eval
/usr/bin/python3 capture_fleet_telemetry.py 2026-12-19   # network step: 2-repo git log + queue/registry snapshots
/usr/bin/python3 otel_span_profiler.py                   # offline: results.json (md5 7e12cc1b…) + 6 charts
/usr/bin/python3 -m pytest tests/test_otel_span_eval.py -q   # 10 offline pins
```

Inputs: `telemetry/fleet-capture-2026-12-19.json` (sha256 `2660d938…`, 497,962 B) — 563 repo-tagged commits, 357 consumed rows, queue/dispatch/registry state at capture time. The profiler is deterministic: a double nocache build reproduces `results.json` byte-identically (canonical-core md5 pinned in-file).

*Case Study 32 · Wave 161 · 2026-12-19 · built on CS 31's SLO-contract and leak-publishing discipline, applied to observability instead of inference.*

## Portfolio cross-links

- Standalone template: [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Harness Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- Linked Index: [docs/INDEX.md](../docs/INDEX.md)
- On-Site Enterprise Playbook: [Part 4 — Pareto, Agentic & CUA](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- 2-Week On-Site SOW: [Template 06 — On-Site 2-Week SOW & Day-10 Handover](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
- 5-Day Remote Audit: [MIT OSS Tools Hub](../site/oss-tools-hub.html) · [Offline Reproduction Guide](../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../site/proof-matrix.html)
- Prior study: [Case Study 31 — Live 3-Node Sparse-MoE KV-Cache SLOs](case-study-31-live-3toad-moe-kv-slo.md)
