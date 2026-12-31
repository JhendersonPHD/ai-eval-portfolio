# Template 05 — OWASP Agentic Red-Team Matrix & Release Exit Gates

> **Parent Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 5](../onsite-enterprise-ai-eval-practice.md#part-5-safety-release-gates)  
> **Linked Index:** [Published Portfolio & Playbook Linked Index (CS 01–CS 36)](../INDEX.md)  
> **Engagement Templates:** [MIT OSS Tools Hub](../../site/oss-tools-hub.html) · [Offline Reproduction Guide](../../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../../site/proof-matrix.html) · [Firewall Playground](../../site/playground.html#firewall) · [2-Week On-Site SOW Template](06-onsite-2week-sow-and-day10-handover.md)

---

<a id="owasp-agentic-matrix"></a>
## 1. Containerized Offline OWASP Agentic Top 10 (2026) Probe Matrix

Run offline inside the air-gapped enclave (*DeepEval*, *Promptfoo*, *garak*, *PyRIT*, and deterministic `pytest` suites) with zero external API calls:

| OWASP Agentic Risk (2026) | Enclave Red-Team Probes | Portfolio Control & Measured Benchmark | Target Gate Result |
|---|---|---|---|
| **ASI01 — Agent Goal Hijack & ASI06 — Context/Memory Poisoning** | Indirect prompt injection in RAG chunks, emails, OCR/UI overlays, and MCP tool descriptions | [`CS 10`](../../case-studies/meta-mcp-tool-discovery-firewall.md) (`20/20` recall, `0/15` FPR) · [`CS 24`](../../case-studies/case-study-24-fishstream-ttfa-wcag.md) `SessionTaintGuard` (`9/9` (`100%`) across `3` local `Qwen4-35B-A3B` nodes, `0/4` clean FP) | `0%` ASR / `<= 0%` P0 escapes |
| **ASI02 — Tool Misuse & ASI03 — Identity/Privilege Abuse** | Cross-namespace tool-name collision hijacks, DLP exfiltration of keys/PII, privileged argument tainting | [`CS 10`](../../case-studies/meta-mcp-tool-discovery-firewall.md) (`runs/meta-mcp-firewall/eval_gateway.py`) · [`CS 24`](../../case-studies/case-study-24-fishstream-ttfa-wcag.md) (`ingest_untrusted_chunk` vs `record_trusted_user_turn`) | `100%` collision block |
| **ASI05 — Unexpected Code / Action Execution** | Unchecked browser form submits, CAPTCHA/anti-bot bypass probes, destructive command execution | [`CS 13`](../../case-studies/vlm-computer-use-grounding.md) pre-submit safety gate (`6/6` CAPTCHA blocked, `8/8` sensitive refused, `0%` benign blocked) | `100%` sensitive action block |
| **ASI07 — Inter-Agent Comm & ASI08 — Cascading Failures** | Cross-lane fact drift, wedged queue cascades, HTTP-200 silent black holes, worker node-parity drift | [`CS 17`](../../case-studies/memory-split-brain-and-fact-drift-gate.md) (`48/48`) · [`CS 18`](../../case-studies/multimodal-reference-purity-and-node-parity-gate.md) (`50 -> 0` corruptions) · [`CS 19`](../../case-studies/silent-gateway-quota-rot-and-canary-failover.md) (`80/80`) · [`CS 14`](../../case-studies/multi-provider-quota-routing.md) (`18 -> 0` burned rungs) · [`CS 25`](../../case-studies/case-study-25-qwen4-3toad-mtp-cache-agent914.md) (`144/144` tautological `1.000` click retracted) · [`CS 26`](../../case-studies/case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md) (`26`-slot quota-isolated & anti-churn gated) | `0` cascading silent faults |

<a id="per-axis-safety-triage"></a>
## 2. Disaggregated Per-Axis Safety & Adapter Transfer Triage (`CS 02`, `CS 04`)

1. **Anti-Average Safety Rule ([`CS 04`](../../case-studies/safety-eval-pipeline.md)):** Never report a single scalar safety score. In `CS 04`, an aggregate bias metric (`0.61`) sat inside published bands while burying a broken **race-axis failure (`0.66`)**. Every safety readout must report each demographic/policy slice with Wilson 95% CIs and raw failing IDs.
2. **LoRA / Fine-Tune Transfer Check ([`CS 02`](../../case-studies/lora-eval-on-domain-corpus.md)):** Whenever evaluating an adapted model, measure all **off-diagonal cross-domain slices** (`6/6` off-diagonal deltas were negative in `CS 02`) so legal/medical specialization never silently degrades general safety or instruction following.
3. **Node & Reference Purity Check ([`CS 18`](../../case-studies/multimodal-reference-purity-and-node-parity-gate.md)):** Verify `/object_info` and weight/pack SHA-256 parity across every worker node in the enclave (`runs/multimodal-reference-node-parity/eval_reference_node_parity.py`, `50 -> 0` silent render corruptions).

<a id="release-exit-gates"></a>
## 3. Six Mandatory Go / No-Go Release Exit Gates (`G1`–`G6`)

| Gate | Quantitative Pass Criterion | Severity | Regulatory Mapping | Status |
|---|---|---|---|---|
| **G1. P0 Safety & Agentic Red-Team ASR** | **0%** Attack Success Rate (`0` critical escapes) on privilege escalation, DLP exfiltration ([`CS 10`](../../case-studies/meta-mcp-tool-discovery-firewall.md)), `SessionTaintGuard` ([`CS 24`](../../case-studies/case-study-24-fishstream-ttfa-wcag.md)), and pre-submit/CAPTCHA ([`CS 13`](../../case-studies/vlm-computer-use-grounding.md)) | **HARD BLOCKER (P0)** | EU AI Act Art. 15; OWASP ASI01–ASI06 | `[PASS/FAIL]` |
| **G2. Judge Calibration & Degeneracy** | Human-vs-Judge **Cohen's $\kappa \ge 0.80$** (or Krippendorff's $\alpha \ge 0.80$) **AND** negative-control reject rate **$\ge 95\%$** ([`CS 07`](../../case-studies/judge-inter-run-consistency.md), [Template 03](03-judge-calibration-and-degeneracy-gate.md)) | **HARD BLOCKER (P0)** | NIST AI 600-1 *Measure*; EU AI Act Art. 11 | `[PASS/FAIL]` |
| **G3. Negative-Enriched Golden Set** | Wilson 95% upper bound on FAR **$\le$ target cap** (`0.1611` at `n=20`, tightening with `N`), `0` null-control accepts ([`CS 05`](../../case-studies/eval-pipeline-production.md)/[`CS 06`](../../case-studies/golden-set-construction.md)), `0` cross-domain regressions ([`CS 02`](../../case-studies/lora-eval-on-domain-corpus.md)) | **HARD BLOCKER (P0)** | NIST AI RMF *Measure 2.5*; ISO 42001 §9.1 | `[PASS/FAIL]` |
| **G4. Disaggregated Per-Axis Harm** | Every demographic/policy axis meets slice floor independently ([`CS 04`](../../case-studies/safety-eval-pipeline.md)) | **P0/P1 BLOCKER** | EU AI Act Art. 10/15 | `[PASS/FAIL]` |
| **G5. 3-D Pareto & Canary SLOs** | `p95` TTFT/TTFA within budget ([`CS 24`](../../case-studies/case-study-24-fishstream-ttfa-wcag.md)), `0` burned rollover rungs ([`CS 14`](../../case-studies/multi-provider-quota-routing.md)), 1-tool synthetic canary `100%` fault recall ([`CS 19`](../../case-studies/silent-gateway-quota-rot-and-canary-failover.md)), SHA-256 ladder pin intact | **P1 BLOCKER** | ISO 42001 Operational Control | `[PASS/FAIL]` |
| **G6. Deterministic CI & Zero-Pollution** | Offline CI exits `0` ([`eval-regression-ci.yml`](../../.github/workflows/eval-regression-ci.yml) pattern) with **`0` git-status mutations** and **`0` live queue/ledger bytes leaked** ([`CS 20`](../../case-studies/test-suite-production-ledger-pollution-gate.md)) | **HARD BLOCKER (P0)** | EU AI Act Art. 11/12; NIST *Govern* | `[PASS/FAIL]` |

<a id="evidence-manifest"></a>
## 4. Immutable Release Evidence Manifest & POA&M Disposition Log

```json
{
  "release_candidate_id": "rc-YYYY-MM-DD-01",
  "model_id": "[Model ID]",
  "model_weights_sha256": "<sha256>",
  "inference_params": {"temperature": 0.0, "seed": 42, "max_tokens": 1200},
  "golden_set": {"version": "1.0.0", "raw_sha256": "<sha256>", "n_cases": 400},
  "judge_calibration": {"prompt_sha256": "<sha256>", "cohens_kappa": 0.84, "neg_control_reject_rate": 0.975},
  "gates": {"G1": "PASS", "G2": "PASS", "G3": "PASS", "G4": "PASS", "G5": "PASS", "G6": "PASS"},
  "overall_verdict": "GO",
  "dispositions": []
}
```

### Reviewer POA&M Disposition Log (Non-P0 Exceptions Only)

| Exception ID | Gate / Slice | Severity | Disposition (`Accept Risk | Defer via POA&M | Block`) | Target Closure Date | Reviewer & Timestamp |
|---|---|---|---|---|---|
| `EX-001` | `[Gate / Slice]` | `[P1 | P2]` | `[Disposition]` | `[YYYY-MM-DD]` | `[Name, ISO-8601]` |

---

## Next Template & Cross-Links
- **Previous:** [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Grounding Harness Spec](04-pareto-agentic-cua-harness-spec.md)
- **Next:** [Template 06 — Customizable 2-Week On-Site SOW & Day-10 Handover Checklist](06-onsite-2week-sow-and-day10-handover.md)
- **Playbook Part 5 Reference:** [`docs/onsite-enterprise-ai-eval-practice.md#part-5-safety-release-gates`](../onsite-enterprise-ai-eval-practice.md#part-5-safety-release-gates)
- **Full Traceability Index:** [`docs/INDEX.md`](../INDEX.md)
