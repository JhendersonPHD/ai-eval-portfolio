# AI-Eval Systems — One-Page Overview

**Author:** Jonathon Henderson, PhD — AI Evaluation & Agentic Reliability Engineering
**Status:** Open-source portfolio summary. Every number below is measured in this
repository and re-runnable offline with stdlib Python. No credentials, no network.

## What this is

A set of deterministic, offline evaluation systems for LLM and multi-agent
pipelines: benchmark-depth tiers, statistical gates, a failure-forensics
inspector, and a staged upstream contribution. The design rule throughout:
**deterministic checks first, LLM judges second** — structural failures are
caught in milliseconds, before any probabilistic judge is called.

## Proof receipts (measured, re-runnable)

| Claim | Receipt | Verify |
|---|---|---|
| 8/8 anonymized multi-agent failure cases caught; naive monitors catch 0/8 | Forensics corpus: tool-tag leaks, FP8 scale drift, Goodhart busywork, queue/counter resets; detection 1.4–4.2 ms per case | `python3 -m pytest tests/test_agent_eval_forensics.py -q` |
| 498 pinned tests passed across 14/14 harnesses | Benchmark card lab, Wilson 95% CI and pass@k calculators with Python parity | `python3 -m pytest tests/test_benchmark_card_lab.py -q` |
| 18 MIT-licensed statistical gate CLIs | `site/oss-tools/*_gate.py`: Wilson CI, McNemar, Fisher exact, ECE, Brier, kappa, MCC, F1, AUROC, ROUGE-L, pass@k, and more | `ls site/oss-tools/*_gate.py \| wc -l` |
| 8 deterministic Tier-1 scorers staged for mlflow #20827 | Apache-2.0 prototype: JSON validity, regex, length, numeric bounds, latency, and more; gate mode skips LLM judges on structural failure | `python3 -m pytest ../l3-portfolio/oss-contrib-staging/mlflow-20827/tests/ -q` (22 tests) |

## How the tiers work

| Tier | Sample size | Cadence | What it catches |
|---|---|---|---|
| Tier 1 — Smoke Gate | 20–50 deterministic offline items, under 60 s | Every pull request | Broken schemas, empty or malformed output, degenerate false-accepts |
| Tier 2 — Production CI | 100–500 negative-enriched items, Wilson 95% CIs | Pre-merge / model upgrades | Judge instability (kappa, McNemar), guardrail precision/recall, latency SLOs |
| Tier 3 — Continuous Regression | 1,000+ multi-seed items | Nightly / scheduled | Silent drift, calibration decay (ECE/Brier), tail-latency and contamination canaries |

Sizing follows one law: generation tokens scale as `N x avg_tokens_per_item`,
judge tokens as `N x judge_calls_per_item x judge_tokens_per_call`, and Wilson
95% half-width narrows as `1 / sqrt(N)`. The eval-cost estimator models all
three offline.

## Open-source shelf

- **MIT gate CLIs** — `site/oss-tools/` (18 `*_gate.py` tools, stdlib only,
  exit 0/1/2, zero-leak output: counts and numbers only).
- **Forensics lab** — `site/agent-eval-forensics-lab.html`: filterable case
  inspector, 5-axis rubric scorer, shareable URL state, 1-click pytest export.
- **Tier comparison** — `site/eval-tier-cards.html`: filterable
  Smoke Gate / Production CI / Continuous Regression comparison.
- **Upstream staging** — `../l3-portfolio/oss-contrib-staging/mlflow-20827/`:
  deterministic Tier-1 scorers for mlflow/mlflow #20827 (Apache-2.0, local
  staging only, no PR filed yet).

## How to verify in 60 seconds

```bash
python3 -m pytest tests/test_agent_eval_forensics.py tests/test_benchmark_card_lab.py -q
python3 site/oss-tools/wilson_ci_gate.py --demo
python3 site/oss-tools/benchmark_card_gate.py --demo
```

All three run offline, deterministically, with no API keys.

## Limits, stated plainly

- Forensics traces are anonymized, synthetic engineering artifacts — they
  demonstrate detection mechanics, not a production system's incident rate.
- The mlflow contribution is a local prototype with a patch rationale, not a
  merged upstream PR; the issue also carries a `has-closing-pr` label, so its
  scope is checked before filing.
- Gate CLIs are stdlib-only by design: no tokenizer, so token-count bounds
  are expressed in characters or words, not tokens.
