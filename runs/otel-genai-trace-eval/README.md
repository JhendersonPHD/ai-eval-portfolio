# CS 32 — OpenTelemetry GenAI Trace, Span-Correlation & Silent-Zombie Stall Detector

Wave 161 (2026-12-19). Reproducible, offline-after-capture profiler over the
Work2027 24/7 fleet's own dispatch telemetry (queues, consumed-id ledgers,
wave registries, two git repos), built for the LangChain AI Observability &
Evals job profile (trace correlation, component-attributed latency SLOs,
seeded reproducibility, silent-stall detection). Cost: **$0.00** (one
capture step + offline profiler; no API calls).

## Files

| File | Role |
|---|---|
| `capture_fleet_telemetry.py` | Merges the outer-workspace + nested-portfolio git logs (repo-tagged) with queue/dispatch/registry snapshots and the consumed ledger → `telemetry/fleet-capture-<date>.json` (the ONLY network step). |
| `otel_span_profiler.py` | Offline: capture → OTel-shaped span tree (roots = (queue, wave) pairs, children = consume rows, portfolio builds = `feat(csNN)` commits) → correlation audit A1…A5, component-split SLOs, anchored latency envelopes, five-rule stall detector → `results.json` + 3 charts (SVG+PNG). Deterministic: double `build_results_nocache()` md5-compared in-file. |
| `results.json` | Span corpus counts, correlation audit (rate 1.0), SLO attainment 3/3, latency percentiles (generation / queue-wait / e2e / TPOT), anchors, stall-detector findings + injected-suite recall, seed/config/repro pins. |
| `charts/` | `chart_span_correlation`, `chart_query_latency`, `chart_stall_detector`. |
| `tests/test_otel_span_eval.py` | 10 offline pins (schema/artifact metadata, determinism double-run, audit cross-consistency, SLO anchoring, latency monotonicity, queue-wait dominance, stall findings, reproducibility surface, case-study sanitization, chart+snapshot surface). |

## Run

```bash
/usr/bin/python3 capture_fleet_telemetry.py 2026-12-19   # network: 2-repo git log + snapshots
/usr/bin/python3 otel_span_profiler.py                   # offline: results + charts
```

## Measurement notes (the honest ones)

1. **Component-split SLOs.** SLO-TTFT-p95 governs the GENERATION component
   only (threshold = 2× real commit-gap p95, `282.251 s ≤ 22,350.0 s`).
   Queue-wait and e2e TTFT are reported metrics, not SLOs — an e2e SLO
   would judge the generator for the dispatcher's cadence.
2. **Queue-wait dominance is the finding.** 99.5% of e2e TTFT p95
   (`18,266.2 / 18,359.5 s`) is dispatch queue wait. Cadence, not
   generation, is the binding constraint for a 24/7 lane.
3. **σ is clamped and the clamp is published.** The real commit-gap
   envelope implies lognormal σ ≥ 1.2; the profiler clamps to [0.2, 1.2]
   and records `lognormal_sigma: 1.2` in `results.json`.
4. **The wave-duration anchor is an artifact.** Same-roll multi-item waves
   make the measured median duration `0.0 s`; the profiler documents this
   and falls back to 600 s. Median slot-consume gap carries n=5, labelled.
5. **47 malformed orphans are a leak, not dirt.** Four historical
   consume-row shapes are resolved by a `_row_ts` fallback chain; rows
   matching none stay visible (R-ORPHAN) instead of being dropped.
6. **A4 overlaps pin cross-consistency, not zero.** The 6 adjacent-wave
   window overlaps are real capture-lag artifacts (consumption straddles
   wave boundaries); tests assert audit ↔ detector agreement.

## Headline results (capture 2026-12-19)

- Span corpus: **296 roots / 310 children / 7 portfolio builds**,
  correlation audit rate **1.0** (0 unresolved, 0 containment violations),
  **55 roots** git-correlated from a second captured source.
- SLOs: **3/3** — generation TTFT p95 `282.251 s ≤ 22,350.0 s`;
  TPOT p95 `6.897 s ≤ 12.5 s`; stall rate `0.03068 ≤ 0.046218`
  (1.5× real retry share `0.030812` = 11/357).
- Stall detector: **8/8 injected faults caught** (recall 1.0), verdict
  `healthy`; 5 real-telemetry findings published (young in-progress
  zombie, head retry signal true, 47 orphans, 6 overlaps); precision
  0.6 reported, not tuned.
- Repro: SEED `20261219`, config sha256 `0ee5333d…`, double-run
  canonical-core md5 `a216b68b…` equal; results md5 `7e12cc1b…`;
  50,000 queries per metric, zero network in the profiler.
