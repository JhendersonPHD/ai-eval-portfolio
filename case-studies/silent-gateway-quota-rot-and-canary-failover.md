# Case Study 19 — Silent HTTP 200 Gateway Quota-Rot & Synthetic Tool-Call Canary Failover

**Audience:** AI Evaluation Engineer / Agentic Infrastructure / LLM Platform Reliability hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-04
**Repo path:** `case-studies/silent-gateway-quota-rot-and-canary-failover.md`
**Artifact path:** `runs/silent-gateway-quota-rot/` — `eval_gateway_canary.py`, `results.json`, `raw/gateway_canary_windows.jsonl`, `raw/research_job_failover.jsonl`, 5 pytest tests

> **Sanitization note:** 100% Enterprise SFW, stdlib-only, deterministic (`seed=42`). Modeled on an anonymized 4-pool multi-agent research gateway (`Pool A..D`, `model-v2.5 -> model-v2.6`); zero private account names, internal hostnames, or credentials appear anywhere in the repository.

---

## Context — why `/health == HTTP 200` hides multi-agent research black holes

In autonomous multi-agent research pipelines, a reverse-proxy or LLM gateway can return **`HTTP 200 OK` on `/health`** while its default upstream model is completely unusable:

1. **Upstream `HTTP 429` quota rot:** The gateway process is alive and responds `200` on `/health`, but every upstream completion hits a 5-hour or daily quota cap (`429`), causing unattended research workers to silently emit `0` findings for an hour.
2. **Upstream `HTTP 400` deprecated model-alias drift (`model-v2.5 -> model-v2.6`):** When a provider retires or renames a model alias, the gateway stays healthy on port checks while every downstream call fails with `400`.
3. **Malformed tool-call XML / unparsed JSON:** Upstream returns `HTTP 200` with raw XML or prose instead of a structured JSON tool call, silently dropping tool invocations.

---

## Methodology — two controlled offline experiments

`eval_gateway_canary.py` executes both experiments deterministically (`seed=42`, stdlib only, `<0.5 s` on any fresh `git clone`):

| Experiment | Corpus | Baseline vs Shipped Policy |
|---|---|---|
| **A. Gateway Fault Detection** | `120` health-check windows (`40` `healthy`, `20` `quota_rot_429`, `20` `alias_drift_400`, `20` `malformed_tool_xml`, `20` `port_down_502`) | `liveness_port_probe_only` (`GET /health == 200`) vs `synthetic_tool_call_canary_and_tiered_pool_failover` (1-tool synthetic `echo_ping` canary validating HTTP 200 + structured JSON tool-call schema) |
| **B. Autonomous Research Job Yield** | `96` autonomous research jobs across `Pool A..D` (`36` `Pool A` healthy, `36` `Pool A` `429` quota rot, `24` `Pool B` `400` alias drift) | `liveness_port_probe_only` vs `synthetic_tool_call_canary_and_tiered_pool_failover` (pre-dispatch canary + deterministic failover to `Pool C`/`Pool D`) |

---

## Results — measured numbers from committed artifacts

### 1. Gateway Fault Detection (`120` health-check windows)

| Probe Policy | Fault Recall (`80` faulted) | Healthy FPR (`40` healthy) | Silent Black Holes | Overall Accuracy (`120`) | 95% Wilson CI |
|---|---:|---:|---:|---:|---|
| **`liveness_port_probe_only`** | **25.00%** (`20/80`) | `0.00%` (`0/40`) | **60** | **50.00%** (`60/120`) | `[0.4119, 0.5881]` |
| **`synthetic_tool_call_canary_and_tiered_pool_failover`** | **100.00%** (`80/80`) | **`0.00%`** (`0/40`) | **0** | **100.00%** (`120/120`) | `[0.9690, 1.0000]` |

- **Measured delta:** **`25.00% → 100.00%`** fault recall (**`+75.00 pp`**), eliminating **`60/60`** `HTTP 200 /health`-masked silent black-hole windows (`20/20` quota rot, `20/20` alias drift, `20/20` malformed tool XML).

### 2. Autonomous Research Job Yield (`96` jobs across `Pool A..D`)

| Routing Policy | Valid Research Yield | 95% Wilson CI | Silent Zero-Finding Jobs | Silent Loss Rate |
|---|---:|---|---:|---:|
| **`liveness_port_probe_only`** | **37.50%** (`36/96`) | `[0.2847, 0.4749]` | **60** | `62.50%` |
| **`synthetic_tool_call_canary_and_tiered_pool_failover`** | **100.00%** (`96/96`) | `[0.9615, 1.0000]` | **0** | **`0.00%`** |

- **Measured delta:** **`60 → 0`** silent zero-finding research jobs (**`+62.50 pp`** valid yield) by triggering deterministic tiered failover to healthy `Pool C` and `Pool D` before dispatching jobs.

---

## Artifact — paths and reproduction

```
runs/silent-gateway-quota-rot/
├── README.md
├── eval_gateway_canary.py            # stdlib-only deterministic harness (<0.5s)
├── results.json                      # canary detection + failover yield tables
├── test_gateway_canary.py            # 5 offline pytest tests
└── raw/
    ├── gateway_canary_windows.jsonl  # 120 health-check windows across 5 states
    └── research_job_failover.jsonl   # 96 autonomous research job dispatches
```

Reproduce offline (no key, no network, no GPU, `< 0.5 s`):

```bash
python3 runs/silent-gateway-quota-rot/eval_gateway_canary.py
pytest runs/silent-gateway-quota-rot/test_gateway_canary.py -v
```

`raw_sha256: 4a7d49a477c9`

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 01 — Day-1 VPC Intake & OTel Schema](../docs/templates/01-day1-vpc-intake-and-otel-schema.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 1 — Day-1 Security, Access & Telemetry Intake](../docs/onsite-enterprise-ai-eval-practice.md#part-1-intake)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
