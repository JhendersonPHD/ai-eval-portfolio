# Template 06 — Customizable 2-Week On-Site SOW & Day-10 Handover Checklist

> **Parent Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 6](../onsite-enterprise-ai-eval-practice.md#part-6-sow-kit)  
> **Linked Index:** [Published Portfolio & Playbook Linked Index (CS 01–CS 36)](../INDEX.md)  
> **Commercial Sibling Templates:** [MIT OSS Tools Hub](../../site/oss-tools-hub.html) · [Offline Reproduction Guide](../../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../../site/proof-matrix.html) · [60-Second Proof Matrix](../../site/proof-matrix.html)

---

<a id="engagement-ladder"></a>
## 1. Graduated Engagement Ladder

| Tier | Format & Duration | Fixed Fee | Primary Artifacts & Portfolio Foundation |
|---|---|---|---|
| **Tier 1 — Rapid Remote Audit** *(Live Offer)* | Remote · 5 Business Days · 100% Read-Only | **$4,500** (`50%` kickoff / `50%` Day-5) | 60-case adversarial + negative-control proof matrix & offline `pytest` reproducers ([MIT OSS Tools Hub](../../site/oss-tools-hub.html) · [Offline Reproduction Guide](../../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../../site/proof-matrix.html)) |
| **Tier 2 — On-Site Enterprise Practice Sprint** *(This Template)* | **On-Site / VPC Enclave · 2 Weeks (10 Business Days)** | **$25,000 – $45,000** (`50%` Day-1 / `50%` Day-10) | Full 4-bucket golden set (`300–500` cases), SME + local judge $\kappa$ calibration, 3-D Pareto harness, OWASP Agentic red-team gates, CI workflow, NIST/EU AI Act evidence bundle |
| **Tier 3 — Monthly Gate Retainer** *(Optional Follow-On)* | Quarterly recalibration & incident-to-golden-set mining | **$6,000 – $10,000 / mo** | Continuous regret mining, new model cutover 2×2 matrices ([`CS 09`](../../case-studies/judge-prompt-variant-matrix.md)), drift monitoring |

<a id="day1-10-milestones"></a>
## 2. Ten-Business-Day Execution Schedule & Template Links

- **Days 1–2:** Zero-egress bastion/VPC intake, OTel `gen_ai.*` trace normalization, injective DLP scrubbing, and 4-bucket golden-set sampling (`300–500` cases, [`CS 05`](../../case-studies/eval-pipeline-production.md)/[`CS 06`](../../case-studies/golden-set-construction.md)) + blind SME labeling -> [Template 01](01-day1-vpc-intake-and-otel-schema.md) · [Template 02](02-golden-set-curation-and-wilson-gate.md).
- **Days 3–4:** Dual-SME adjudication, rubric decomposition, local judge $\kappa \ge 0.80$ calibration ([`CS 07`](../../case-studies/judge-inter-run-consistency.md)/[`CS 08`](../../case-studies/judge-prompt-variant-comparison.md)/[`CS 09`](../../case-studies/judge-prompt-variant-matrix.md)/[`CS 03`](../../case-studies/multimodal-judge-comparison.md) guards), and OWASP Agentic ASI01–ASI10 + CUA threat modeling -> [Template 03](03-judge-calibration-and-degeneracy-gate.md).
- **Day 5 (Mid-Point Executive Check-In):** Present calibrated baseline scorecard and silent-pass findings uncovered (`HTTP 200` black holes, truncated fallbacks, degenerate metrics) -> confirm Week 2 remediation priorities.
- **Days 6–7:** Build 3-D Latency/Cost/Concurrency Pareto harness ([`CS 14`](../../case-studies/multi-provider-quota-routing.md) 9-pool routing & SHA-256 ladder pin / [`CS 19`](../../case-studies/silent-gateway-quota-rot-and-canary-failover.md)/[`CS 21`](../../site/case-studies/unified-kv-vulkan-inference-recovery.html)/[`CS 22`](../../site/case-studies/rdna4-moe-speculative-inference-failover.html)/[`CS 25`](../../case-studies/case-study-25-qwen4-3toad-mtp-cache-agent914.md)/[`CS 26`](../../case-studies/case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md)) and execute containerized offline adversarial red-teaming & CUA spatial gating ([`CS 10`](../../case-studies/meta-mcp-tool-discovery-firewall.md)/[`CS 13`](../../case-studies/vlm-computer-use-grounding.md)/[`CS 16`](../../case-studies/coordinate-ruler-perceptual-gate.md) CUA coordinate-ruler + ROI perceptual gate/[`CS 17`](../../case-studies/memory-split-brain-and-fact-drift-gate.md)/[`CS 18`](../../case-studies/multimodal-reference-purity-and-node-parity-gate.md)/[`CS 24`](../../case-studies/case-study-24-fishstream-ttfa-wcag.md)) -> [Template 04](04-pareto-agentic-cua-harness-spec.md) · [Template 05](05-owasp-agentic-redteam-and-release-gates.md).
- **Days 8–9:** Wire deterministic offline CI regression gate ([`eval-regression-ci.yml`](../../.github/workflows/eval-regression-ci.yml) + [`CS 20`](../../case-studies/test-suite-production-ledger-pollution-gate.md) zero-pollution isolation), build NIST AI 600-1 / ISO 42001 / EU AI Act Art. 11 & 15 evidence bundle, and verify clean-clone execution inside client CI.
- **Day 10 (Executive Readout & Handover):** Deliver Artifacts 1–6, review Go/No-Go exit gates `G1`–`G6`, schedule 7-day scratch wipe, and execute acceptance sign-off.

<a id="customizable-mutual-sow"></a>
## 3. Customizable Mutual Statement of Work (SOW)

```markdown
# STATEMENT OF WORK — 2-Week On-Site Enterprise AI Evaluation & Release-Gate Practice

**Date:** [YYYY-MM-DD]
**Consultant:** Jonathon Henderson, PhD (jhendersonphd@gmail.com)
**Client:** [Client Legal Entity Name]
**Engagement Type:** On-Site / Air-Gapped VPC AI Evaluation Engineering Sprint (10 Business Days)
**Location:** Client On-Site ([City, State]) + Client Air-Gapped / Private VPC Enclave
**Fixed Fee:** $[25,000–45,000] USD fixed ([50%] upon SOW execution & Day-1 kickoff · [50%] upon Day-10 delivery acceptance)
*(Approved travel/lodging billed at actual receipts or capped at $[Travel Cap] if outside local metro.)*

## 1. Scope & Zero-Egress Security Boundaries
Consultant will execute an end-to-end evaluation engineering engagement inside Client's isolated VPC or on-site GPU enclave covering [Model Gateway / RAG / Multi-Agent / CUA Surfaces]:
1. **Zero-Egress Guarantee:** Zero Client prompts, traces, model weights, or proprietary documents leave Client's authorized enclave or connect to external LLM APIs.
2. **Strict Non-Mutation of Production:** All harnesses operate against read-only snapshots, dedicated eval endpoints, and isolated scratch directories (`0` production database/queue writes).
3. **IP Ownership & Deletion SLA:** Client owns 100% of delivered code, golden datasets, rubrics, and audit artifacts. Any temporary consultant scratch workspace is cryptographically wiped within 7 days of Day-10 sign-off.

## 2. Six Concrete Deliverables (Day 10)
1. **Versioned Four-Bucket Golden Dataset (`300–500` cases)** — Stratified (40% happy path / 25% edge / 20% adversarial & null controls / 15% production regrets), injectively sanitized, SME-adjudicated (`label_independent_of_judge: true`), and SHA-256 manifest-pinned.
2. **Calibrated Judge & Reliability Report** — Decomposed scoring rubrics + local judge calibration proving Cohen's κ >= 0.80 (or Krippendorff's α >= 0.80) vs SME gold labels, plus negative-control discrimination and order-swap invariance proofs.
3. **Latency / Cost / Quality 3-D Pareto Harness** — Reproducible benchmark matrix across candidate models/quantizations/routers with Wilson 95% CIs, SHA-256 ladder pins, and OTel `gen_ai.*` TTFT/token telemetry.
4. **Adversarial Red-Team & Agentic Safety Gate Suite** — Containerized offline test suite mapped to OWASP Top 10 for Agentic Applications (ASI01–ASI10), per-axis harm disaggregation, and CUA/vision taint gates where applicable.
5. **Deterministic CI Release Gate & Runbook** — Pull-request / release workflow (`pytest` + zero-mutation check) running offline inside Client CI in < 60 seconds with zero production writes.
6. **Compliance Evidence Pack & Executive Readout** — NIST AI 600-1 / ISO 42001 / EU AI Act Art. 11 & 15 traceability matrix, P0–P2 remediation roadmap, POA&M disposition template, and 60-minute leadership readout.

## 3. Client Day-1 Prerequisites
- Read-only code & CI access + dedicated enclave inference endpoint (`HTTP` OpenAI-compatible)
- `200–1,000` recent anonymized traces + MCP/tool schema inventory
- `2` domain SMEs allocated `2–4` hours total across Days 2–4 for blind gold-label calibration
- Single Engineering & Security/GRC point of contact for Day-1, Day-5, and Day-10 reviews

## 4. Acceptance & Mutual Authorization
Delivery is complete upon Day-10 executive readout and verified execution of Deliverables 1–6 inside Client's CI/enclave environment with zero production-state mutations.

| Party | Printed Name & Title | Signature | Date |
|---|---|---|---|
| **Client** | ___________________________ | ___________________________ | ____ / ____ / 2026 |
| **Consultant** | Jonathon Henderson, PhD | ___________________________ | ____ / ____ / 2026 |
```

<a id="day10-handover-checklist"></a>
## 4. Day-10 Acceptance & Cryptographic Wipe Handover Checklist

| Check | Acceptance Verification Requirement | Evidence File | Status |
|---|---|---|---|
| **H01** | Versioned 4-bucket golden JSONL + `raw_sha256` manifest passes schema & `label_independent_of_judge: true` audit | `<enclave>/golden_set.jsonl` | `[ ]` |
| **H02** | Judge calibration report confirms $\kappa \ge 0.80$ (or $\alpha \ge 0.80$) + $\ge 95\%$ negative-control rejection ([`CS 07`](../../case-studies/judge-inter-run-consistency.md)) | `<enclave>/judge_calibration.json` | `[ ]` |
| **H03** | Offline regression CI passes in `< 60 s` inside client repo with `0` git-status mutations & `0 B` production writes ([`CS 20`](../../case-studies/test-suite-production-ledger-pollution-gate.md)) | `<enclave>/.github/workflows/` | `[ ]` |
| **H04** | Release evidence manifest (`G1`–`G6`) + NIST/ISO/EU AI Act POA&M log reviewed and signed by Risk Owner | `<enclave>/release_manifest.json` | `[ ]` |
| **H05** | Temporary consultant scratch buffers scheduled/confirmed wiped within 7 days of sign-off | SecOps wipe confirmation | `[ ]` |

---

## Navigation & Cross-Links
- **Previous:** [Template 05 — OWASP Agentic Red-Team Matrix & Release Exit Gates](05-owasp-agentic-redteam-and-release-gates.md)
- **Playbook Part 6 Reference:** [`docs/onsite-enterprise-ai-eval-practice.md#part-6-sow-kit`](../onsite-enterprise-ai-eval-practice.md#part-6-sow-kit)
- **Full 36-Study Traceability Map:** [`docs/onsite-enterprise-ai-eval-practice.md#traceability-map`](../onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Published Linked Index:** [`docs/INDEX.md`](../INDEX.md)
