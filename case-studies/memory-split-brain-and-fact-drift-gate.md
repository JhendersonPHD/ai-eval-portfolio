# Case Study 17 — Multi-Agent Memory Split-Brain & Cross-Lane Fact-Drift Gate

**Audience:** AI Evaluation Engineer / Multi-Agent Infrastructure / Platform Reliability hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-04
**Repo path:** `case-studies/memory-split-brain-and-fact-drift-gate.md`
**Artifact path:** `runs/memory-split-brain-fact-drift/` — `eval_memory_drift.py`, `results.json`, `raw/split_brain_queries.jsonl`, `raw/fact_drift_handoffs.jsonl`, 5 pytest tests

> **Sanitization note:** 100% SFW, stdlib-only, deterministic (`seed=42`). All agent roles and bank namespaces are anonymized (`legacy_bank`, `v2_bank`, `lane_1..lane_4`); zero private IPs, hostnames, or credentials appear anywhere in the artifact.

---

## Context — two silent failure modes in multi-agent memory and handoffs

When a multi-agent fleet runs across parallel lanes over weeks, two silent failure modes corrupt downstream decisions without ever raising an exception:

1. **Memory namespace split-brain during bank migration:** When a fleet introduces a cleaner memory namespace (`v2_bank`) while historical decisions still live in `legacy_bank`, naive single-bank retrieval (`v2_only_naive`) returns HTTP `200` with an empty or partial context. The agent has no idea it missed `58%` of relevant history and confidently re-proposes already-rejected plans.
2. **Cross-lane numeric & policy fact-drift:** When Lane A hands off a status summary to a Coordinator or Lane B, prose-only review checks whether the summary "sounds clean" — missing stale study/test counts, inverted owner-approval policy flags, omitted schema fields, or ungrounded artifact SHAs.

---

## Methodology — deterministic dual-experiment harness

`eval_memory_drift.py` runs two controlled offline experiments (`seed=42`, stdlib only, `<0.5 s` on any fresh `git clone`):

| Experiment | Corpus | Policies / Gates Compared |
|---|---|---|
| **A. Memory Namespace Split-Brain** | `120` retrieval queries across `3` provenance strata (`50` `recent_v2`, `46` `historical_legacy`, `24` `cross_lane_split`) | `v2_only_naive` vs `legacy_only` vs `dual_recall_canonical` (parallel dual-bank recall + canonical write routing) |
| **B. Cross-Lane Fact-Drift Gate** | `96` inter-agent handoff packets (`48` clean + `48` drifted across `stale_metric_count`, `policy_gate_inversion`, `ungrounded_status_claim`, `schema_field_omission`) | `prose_only_review` vs `deterministic_invariant_gate` (schema + canonical numeric cross-check + policy invariant assertions) |

---

## Results — measured numbers from committed artifacts

### 1. Memory Namespace Split-Brain (`120` retrieval queries)

| Retrieval Policy | `recall@5` | 95% Wilson CI | Silent Misses | Silent Loss Rate |
|---|---:|---|---:|---:|
| **`v2_only_naive`** (new bank only) | **41.67%** (`50/120`) | `[0.3324, 0.5061]` | **70** | `58.33%` |
| **`legacy_only`** (old bank only) | **38.33%** (`46/120`) | `[0.3012, 0.4727]` | **74** | `61.67%` |
| **`dual_recall_canonical`** (dual-bank + canonical write) | **100.00%** (`120/120`) | `[0.9690, 1.0000]` | **0** | **`0.00%`** |

- **Measured delta:** **`41.67% → 100.00%`** (**`+58.33 pp`**), eliminating **`70/70`** silent split-brain misses across historical and cross-lane queries.

### 2. Cross-Lane Fact-Drift Gate (`96` handoff packets)

| Verification Gate | Drift Recall (`48` drifted) | Clean FPR (`48` clean) | Overall Accuracy (`96` total) | 95% Wilson CI |
|---|---:|---:|---:|---|
| **`prose_only_review`** | **16.67%** (`8/48`) | `0.00%` (`0/48`) | **58.33%** (`56/96`) | `[0.4834, 0.6769]` |
| **`deterministic_invariant_gate`** | **100.00%** (`48/48`) | **`0.00%`** (`0/48`) | **100.00%** (`96/96`) | `[0.9615, 1.0000]` |

- **Measured delta:** **`16.67% → 100.00%`** drift recall (**`+83.33 pp`**) with **`0/48`** false positives on clean handoffs — catching `12/12` stale metric counts, `12/12` policy gate inversions, `12/12` ungrounded status claims, and `12/12` schema omissions.

---

## Artifact — paths and reproduction

```
runs/memory-split-brain-fact-drift/
├── README.md
├── eval_memory_drift.py              # stdlib-only deterministic harness (<0.5s)
├── results.json                      # split-brain + fact-drift tables & CIs
├── test_memory_drift.py              # 5 offline pytest tests
└── raw/
    ├── split_brain_queries.jsonl     # 120 retrieval queries across 3 strata
    └── fact_drift_handoffs.jsonl     # 96 handoff packets (48 clean + 48 drifted)
```

Reproduce offline (no key, no network, no GPU, `< 0.5 s`):

```bash
python3 runs/memory-split-brain-fact-drift/eval_memory_drift.py
pytest runs/memory-split-brain-fact-drift/test_memory_drift.py -v
```

`raw_sha256: 64ff121394b4`

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 4 — 3-D Pareto & Agentic/CUA Evals](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
