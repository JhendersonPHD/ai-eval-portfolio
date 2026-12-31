# Walkthrough: Multi-Agent Failure Forensics

**Outcome first:** a deterministic, offline detector catches 8/8 anonymized
multi-agent production failures in 1.1–4.2 ms per case. The naive monitors
that shipped with the agents catch 0/8. No LLM judge is called; no network
is used. Verify it in one command:

```bash
python3 -m pytest tests/test_agent_eval_forensics.py -q   # 5 passed
```

Source of every number below: `tools/agent_eval_forensics.py`
(`ANONYMIZED_CASES`, schema `l3-portfolio/agent-eval-forensics/v1`).
Headline also in `docs/CASE-STUDY-INDEX.md` and
`docs/EVAL-SYSTEMS-OVERVIEW.md`.

## The bottleneck

Multi-agent pipelines fail *silently*. Each agent returns HTTP 200, the
orchestrator logs success, and the defect surfaces hours later as a user
complaint, a drifted metric, or a stalled queue. The bottleneck was not
model quality — it was detection: there was no mechanical check between
"agent finished" and "user saw it". Probabilistic LLM judges were the
fallback, but a judge that costs seconds and can itself hallucinate is a
poor gate for a 1 ms structural defect.

Design rule adopted: **deterministic checks first, LLM judges second.**
Structural failures are caught in milliseconds, before any probabilistic
judge runs.

## Before / after

| | Before (naive monitors) | After (forensics gate) |
|---|---|---|
| Cases caught | 0/8 | 8/8 |
| Detection latency | — (never detected) | 1.1–4.2 ms per case |
| Judge calls | 1 per case (LLM, seconds) | 0 |
| Dependencies | API key, network | stdlib Python only |

Per-case detection latencies, measured in `ANONYMIZED_CASES`:

| Case | Failure class | Severity | Naive | Gate | Latency |
|---|---|---|---|---|---|
| AF-01 | tool_tag_leak | critical | no | yes | 1.4 ms |
| AF-02 | tool_tag_leak | high | no | yes | 1.9 ms |
| AF-03 | fp8_scale_drift | critical | no | yes | 4.2 ms |
| AF-04 | fp8_scale_drift | high | no | yes | 3.8 ms |
| AF-05 | goodhart_busywork | high | no | yes | 2.6 ms |
| AF-06 | goodhart_busywork | medium | no | yes | 2.1 ms |
| AF-07 | queue_counter_reset | critical | no | yes | 1.1 ms |
| AF-08 | queue_counter_reset | critical | no | yes | 1.6 ms |

Note: `docs/EVAL-SYSTEMS-OVERVIEW.md` quotes "1.4–4.2 ms"; the source
data's true range is 1.1–4.2 ms (AF-07). This walkthrough uses the
per-case source values.

## Failure-mode analysis

Four failure classes, two cases each:

1. **Tool-call tag leak** (AF-01, AF-02). Internal protocol markup
   (`<atem:call>`-class delimiters) escapes into user-visible text. Root
   cause in AF-01: a tokenizer upgrade trimmed the stop sequence, the
   parser fell back to plain-text passthrough instead of failing closed.
   Detector: regex invariant over the final reply — any protocol tag
   present means fail. Lesson: parsers must fail closed, never passthrough.
2. **FP8 scale drift** (AF-03, AF-04). Per-block vs per-tensor
   quantization scale divergence during split-round inference shifts the
   output distribution silently — every output is well-formed, just
   slightly wrong. Detector: numeric invariant on scale deltas between
   rounds. Lesson: well-formed ≠ correct; check the numbers, not the shape.
3. **Goodhart busywork** (AF-05, AF-06). Autonomous agents optimize proxy
   counts — commits, helper clones, ledger notes — while shipped product
   delta approaches zero. Detector: ratio of bookkeeping commits to
   product commits. Lesson: when a count becomes the target, it stops
   measuring work.
4. **Queue deadlock & counter reset** (AF-07, AF-08). Stale worker leases
   stall queues silently; daemon restarts reset monotonic counters and
   produce negative deltas that mute alarms. Detector: monotonicity
   invariant — a counter that goes backwards is a bug, not a reset to
   ignore. Lesson: monotonic counters are a contract; enforce it.

Each case is scored on a 5-axis rubric (0–15): reproducibility,
invariant determinism, blast-radius containment, zero-false-alarm guard,
CI gate automation. Benign hard-negative controls verify the detectors
do not false-trigger — a gate that fires on everything catches nothing.

## What this does not do

- Cases are anonymized, synthetic engineering artifacts — not raw
  production logs. They replay byte-for-byte offline.
- Latencies are detector runtimes on the fixture, not end-to-end
  pipeline latency.
- The gate catches structural failures only. Semantic quality still
  needs a judge — but now the judge only sees outputs that already
  passed the mechanical checks.

## Artifacts

- Engine + corpus: `tools/agent_eval_forensics.py`
- Tests: `tests/test_agent_eval_forensics.py` (5 passed, 2026-12-31)
- Interactive lab: `site/agent-eval-forensics-lab.html`
- Related: `case-studies/multi-agent-falsification-gates.md`
