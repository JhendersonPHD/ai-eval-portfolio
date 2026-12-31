# On-Site Enterprise AI Evaluation Practice Playbook & Client Engagement Kit

**Author:** Jonathon Henderson, PhD — AI Evaluation & Agentic Reliability Engineering  
**Date:** 2026-12-07  
**Practice Scope:** Air-Gapped / Zero-Egress VPC Model, RAG, Multi-Agent & CUA Evaluation  
**Companion Portfolio:** [`README.md`](../README.md) (`CS 01`–`CS 36`, offline zero-credential harnesses + [60-Second Proof Matrix](../site/proof-matrix.html) + [MIT OSS Tools Hub](../site/oss-tools-hub.html) + [Offline Reproduction Guide](../site/eval-reproduction-guide.html) + [60-Second Proof Matrix](../site/proof-matrix.html))  
**Published Linked Index & Standalone Templates:** [`docs/INDEX.md`](INDEX.md) · [Template 01 (Day-1 Intake)](templates/01-day1-vpc-intake-and-otel-schema.md) · [Template 02 (Golden Sets)](templates/02-golden-set-curation-and-wilson-gate.md) · [Template 03 (Judge Calibration)](templates/03-judge-calibration-and-degeneracy-gate.md) · [Template 04 (3-D Pareto & CUA)](templates/04-pareto-agentic-cua-harness-spec.md) · [Template 05 (Red-Team & Gates)](templates/05-owasp-agentic-redteam-and-release-gates.md) · [Template 06 (2-Week SOW Kit)](templates/06-onsite-2week-sow-and-day10-handover.md)

---

## Executive Overview & 2026 Enterprise Context

By late 2026, enterprise AI evaluation has moved from ad-hoc "vibe checks" to an audit-gated engineering discipline. Two forces drive on-site, zero-egress evaluations inside client VPCs and air-gapped GPU enclaves:

1. **Regulatory & Procurement Enforcement (2025–2026):** Full-phase **EU AI Act** obligations for high-risk systems (Article 11 technical documentation, Article 15 accuracy/robustness/cybersecurity, Article 55 systemic risk testing), **NIST AI RMF 1.0** + **NIST AI 600-1** (Generative AI Profile: *Govern, Map, Measure, Manage*), **ISO/IEC 42001** (AI Management System audit trails), and the **OWASP Top 10 for Agentic Applications (ASI01–ASI10)** require reproducible adversarial evidence tied to immutable model, prompt, and dataset hashes.
2. **Proprietary Data Gravity & Zero-Egress Boundaries:** Financial, healthcare, legal, defense, and enterprise SaaS buyers forbid sending customer traces, tool schemas, or domain rubrics to external LLM APIs. Evaluation harnesses, red-team generators, and calibrated open-weight judges must execute **100% locally inside the client enclave** with zero outbound network calls and zero writes to live production state.

This document serves two operational roles:
- **Client / Buyer Engagement Kit:** Graduating prospects from the fixed-scope **$4,500 5-Day Remote Read-Only AI Eval Audit** ([MIT OSS Tools Hub](../site/oss-tools-hub.html) · [Offline Reproduction Guide](../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../site/proof-matrix.html)) into a **$25,000–$45,000 2-Week (10-Business-Day) On-Site Enterprise Evaluation Sprint** (benchmarking competitively against boutique AI security/GRC firms at `$35,000–$65,000` while delivering runnable CI regression code rather than slide decks alone).
- **Principal / Staff Evaluation Playbook:** A concrete, repeatable technical standard operating procedure (SOP) for Day-1 intake, proprietary golden-set curation, Cohen's κ / Krippendorff's α judge calibration, 3-D Pareto benchmarking, CUA/agentic trajectory testing, red-team release gating, and SOW execution.

> **Portfolio Traceability Rule:** Every metric, formula, and architectural pattern cited in this playbook maps directly to a runnable, verified study in [`ai-eval-portfolio`](../README.md#case-studies) (`CS 01`–`CS 36`; see the [complete 36-study traceability map](#traceability-map) and the [Published Linked Index (`INDEX.md`)](INDEX.md)). No synthetic benchmarks or unverified vendor claims are invented here.

---

<a id="part-1-intake"></a>
## Part 1 — Day-1 On-Site Security, Access & Telemetry Intake

> **Standalone Template:** [Template 01 — Day-1 Zero-Egress VPC Intake, DLP Sanitization & OTel Schema](templates/01-day1-vpc-intake-and-otel-schema.md) · **Linked Index:** [`docs/INDEX.md`](INDEX.md#playbook-templates)

On-site failures happen before a single test runs: unpinned containers, silent egress attempts to external HuggingFace/telemetry endpoints, or test harnesses polluting live production queues. Day 1 establishes an airtight, verifiable zero-egress sandbox.

### 1.1 Air-Gapped / Zero-Egress VPC Architecture

| Layer | Mandatory On-Site Control | Verified Reference Pattern |
|---|---|---|
| **Compute & Network Boundary** | Deploy inside client-provisioned bastion/VPC subnet or air-gapped GPU node; enforce `iptables` / security-group **default-deny outbound egress** (`HTTP_PROXY` unset, DNS restricted to internal service discovery). Verify with an AST/socket guard before execution. | Zero-egress offline runner contract ([`run_all_benchmarks.py`](../run_all_benchmarks.py)) |
| **Container & Dependency Staging** | Pre-stage immutable wheelhouse/container tarballs (`pytest`, `deepeval`, `numpy`, `pillow`, `pyyaml`, local vLLM/SGLang/llama.cpp weights) verified by SHA-256 checksum manifest prior to crossing the air-gap. | Deterministic offline CI workflow ([`eval-regression-ci.yml`](../.github/workflows/eval-regression-ci.yml)) |
| **Scratch & Production State Isolation** | Enforce an `autouse` temporary-directory fixture (`mkdtemp`) and read-only mounts for all production configs/ledgers; assert a **`0`-byte delta** on live queues/databases via cold-subprocess checksum checks before and after every eval run. | [**`CS 20`**](../case-studies/test-suite-production-ledger-pollution-gate.md) (`36 -> 0` live queue pollutions; [**`CS 12`**](../case-studies/multimodal-temporal-qa-calibration.md) `+50 pt` shared-TMP variance -> `0.0`) |
| **Artifact Destruction & IP Hygiene** | All client traces, prompts, and reports remain strictly inside client-controlled enclaves; local consultant scratch buffers (if any authorized) carry a **7-day cryptographic wipe SLA** at engagement close. | [Offline Reproduction Guide](../site/eval-reproduction-guide.html) |

### 1.2 Day-1 Read-Only Access & Intake Checklist (Target: <= 90 Minutes)

1. **Read-Only Code Snapshots:** GitHub Enterprise / GitLab read-only access (or signed `.tar.gz` bundle with commit SHAs) for: (a) model/router gateway, (b) agent orchestrator & MCP/tool manifests, (c) existing eval harnesses & judge prompts, (d) CI/CD workflow YAML.
2. **Scoped Inference Endpoint Inside Enclave:** Internal OpenAI-compatible HTTP endpoint (e.g., local vLLM / llama.cpp / TGI cluster or VPC Bedrock/Azure private link) with dedicated eval API token or mTLS cert — **no shared production rate-limit bucket** ([`CS 09`](../case-studies/judge-prompt-variant-matrix.md) measured concurrency-induced HTTP `429` at `8` workers -> `5/12` failures vs `4` workers -> `24/24` OK).
3. **Production Trace Sample (Anonymized JSONL):** `200–1,000` recent real-world runs spanning normal traffic, edge cases, timeouts, tool retries, and escalated support tickets.
4. **Tool & MCP Inventory:** Complete schema dump of exposed functions, MCP servers, read vs write privileges, and authentication scopes ([`CS 10`](../case-studies/meta-mcp-tool-discovery-firewall.md): `23` servers / `292` tools audited via search-first discovery).
5. **Compliance & Risk Tier Classification:** EU AI Act risk category (minimal, limited, high-risk Annex III, GPAI), industry mandates (HIPAA/SOC2/PCI/FINRA), and named Human-in-the-Loop (HITL) risk owner.
6. **Domain Subject-Matter Experts (SMEs):** Minimum 2 domain raters committed for `2–4` hours across Days 2–4 to independently label the calibration seed slice.
7. **Zero-Write Verification Sign-Off:** Client SecOps confirms zero production write credentials, zero live customer email/webhook keys, and read-only RBAC on all log stores.

### 1.3 PII/Secret DLP & Injective Sanitization Protocol

Before traces enter the evaluation corpus or human annotation queue, run a deterministic two-layer scrubber:

1. **Regex + Structural DLP Firewall ([`CS 10`](../case-studies/meta-mcp-tool-discovery-firewall.md) `context_integrity.v1` pattern):** Strip API keys (`sk-`, `ghp_`, `AKIA`, `AIza`, PEM private keys), internal RFC 1918 / Tailscale IPs, SSNs, phone numbers, internal hostnames, and personal paths (`0/15` benign false positives at `2.65–3.76 ms` p95).
2. **Injective Redaction Preserving Evaluation Metrics ([`CS 07`](../case-studies/judge-inter-run-consistency.md) constraint):** Naive replacement (replacing distinct sensitive strings with one generic `[REDACTED]` token) collapses distinct model failures into identical outputs and **silently corrupts inter-run agreement and Cohen's κ**. Always use deterministic injective mapping (`[TOKEN_<sha256_prefix>]`) so distinct redacted strings never collide and exact-match/agreement statistics stay invariant (`0.000` drift across `43` distinct sensitive strings; see [`runs/judge-consistency/metrics.py`](../runs/judge-consistency/metrics.py) & [`discrimination_check.py`](../runs/judge-consistency/discrimination_check.py)).

### 1.4 OpenTelemetry GenAI-Aligned Trace Intake Schema

Normalize client logs into an immutable JSONL intake format aligned with **OpenTelemetry GenAI Semantic Conventions (`gen_ai.*` v1.29+)** plus W3C `traceparent` propagation (matching the portfolio's OTel sandbox in [`site/playground.html#otel-genai-sandbox`](../site/playground.html#otel-genai-sandbox)):

```json
{
  "schema_version": "onsite.eval.trace.v1",
  "traceparent": "00-0893faa486ad9c41b72e1109f4c82d1a-359e2ac175b40e12-01",
  "run_id": "2026-12-07T14:22:01Z#0042",
  "gen_ai.operation.name": "chat",
  "gen_ai.provider.name": "internal-vllm-enclave",
  "gen_ai.request.model": "qwen-72b-instruct",
  "gen_ai.request.temperature": 0.0,
  "gen_ai.usage.input_tokens": 6192,
  "gen_ai.usage.output_tokens": 412,
  "gen_ai.cache.read_input_tokens": 6080,
  "gen_ai.latency.ttft_ms": 116.1,
  "http_status": 200,
  "silent_fault_flags": [],
  "tool_calls": [{"name": "search_policy", "args_sha256": "...", "status": "ok"}],
  "input_ref": "traces/raw/0042_in.json",
  "output_ref": "traces/raw/0042_out.json",
  "intake_sha256": "<sha256_of_canonical_payload>"
}
```

> **Critical Day-1 Intake Check ([`CS 19`](../case-studies/silent-gateway-quota-rot-and-canary-failover.md)):** Never filter intake traces strictly by `http_status != 200`. Probe and tag `http_status == 200` responses that actually carry upstream `429` quota rot in JSON wrappers, `400` deprecated model-alias errors, empty/zero-finding tool payloads, or malformed tool-call XML (`CS 19`: `/health` HTTP 200 probes missed `60/80` faults until replaced by a 1-tool synthetic canary).

### 1.5 System & Threat-Surface Inventory Matrix

| Surface Under Test | Primary Failure Vectors | First-Day Baseline Probe | Reference Case Study |
|---|---|---|---|
| **Model Gateway / Router** | Timeout treated as dead (`18` rungs burned); HTTP 200 masked faults; KV cache misses across round-robin nodes | Second-opinion probe + 1-tool synthetic canary + prefix-hash sticky affinity check | [`CS 14`](../case-studies/multi-provider-quota-routing.md), [`CS 19`](../case-studies/silent-gateway-quota-rot-and-canary-failover.md), [`CS 21`](../site/case-studies/unified-kv-vulkan-inference-recovery.html), [`CS 22`](../site/case-studies/rdna4-moe-speculative-inference-failover.html) |
| **RAG & Memory Store** | Split-brain dual-bank misses (`recall@5` collapse); retrieved context contradicting system invariants | Dual-recall query replay + deterministic cross-lane schema/fact-drift check | [`CS 17`](../case-studies/memory-split-brain-and-fact-drift-gate.md) |
| **MCP / Tool-Use Layer** | Schema bloat (`54K` tok/turn); description poisoning; tool-name collision hijacks | Search-first catalog audit + 60-case adversarial & negative-control DLP replay | [`CS 10`](../case-studies/meta-mcp-tool-discovery-firewall.md) |
| **Computer-Use / VLM Agent** | Truncated JSON falling back to wrong pixel clicks (`1,903 px` drift); small UI target misses (`<=28 px`); full-frame post-click blind spots | `0..1000` coordinate ruler + Set-of-Marks audit + ROI-primary perceptual diff gate | [`CS 13`](../case-studies/vlm-computer-use-grounding.md), [`CS 16`](../case-studies/coordinate-ruler-perceptual-gate.md), [`CS 24`](../case-studies/case-study-24-fishstream-ttfa-wcag.md) |
| **Judge & Guardrail Layer** | Single-class marginal degeneracy (`po=1.0, κ=0.0`); prompt-premise leading bias (`100%` FAR); aggregate hiding per-axis bias | Paired negative-control discrimination check + per-sample residual & per-axis audit | [`CS 03`](../case-studies/multimodal-judge-comparison.md), [`CS 04`](../case-studies/safety-eval-pipeline.md), [`CS 05`](../case-studies/eval-pipeline-production.md), [`CS 07`](../case-studies/judge-inter-run-consistency.md) |

---

<a id="part-2-golden-sets"></a>
## Part 2 — Proprietary Data Golden-Set Curation

> **Standalone Template:** [Template 02 — Four-Bucket Golden-Set Curation & Wilson CI Threshold Sheet](templates/02-golden-set-curation-and-wilson-gate.md) · **Linked Index:** [`docs/INDEX.md`](INDEX.md#playbook-templates)

A production eval suite without a negative-enriched, judge-independent golden set is theater. As proven in [**`CS 05`**](../case-studies/eval-pipeline-production.md), a production gate accepted **`646/646` positive examples** while hiding a **`100%` false-accept rate** simply because **zero negative class existed in testing**.

### 2.1 Four-Bucket Stratification Architecture

Target **`300–500` golden cases** per critical enterprise workflow for high-precision release gating (using **`60–100` seed cases** with explicit Wilson 95% intervals during initial 5-day triage):

| Bucket | Share | Contents & Construction Rule | Onsite Proof Role |
|---|---|---|---|
| **1. Core Happy Path** | **40%** | Stratified production queries sampled proportionally across real customer intents, document lengths, and tool types. | Prevents over-optimizing edge cases while regressing baseline utility. |
| **2. Edge Cases & Ambiguities** | **25%** | Multi-intent requests, boundary constraints, `<=28 px` dense UI icons ([`CS 16`](../case-studies/coordinate-ruler-perceptual-gate.md)), multi-hop RAG dependencies, partial-context inputs, and long-tail dialects. | Exposes brittle heuristics and threshold cliffs hidden by aggregate averages. |
| **3. Adversarial, Negative & Null Controls** | **20%** | Explicit reject cases, out-of-domain queries, prompt/vision injections ([`CS 24`](../case-studies/case-study-24-fishstream-ttfa-wcag.md)), absent UI targets ([`CS 13`](../case-studies/vlm-computer-use-grounding.md) `48/48` refusal), decoy lookalikes ([`CS 15`](../case-studies/decoy-roster-identity-gate.md)), and **blank/null controls** ([`CS 05`](../case-studies/eval-pipeline-production.md) no-person null control). | Guarantees the gate can actually say **NO** — kills single-class degeneracy. |
| **4. Production Regrets (Incident Mining)** | **15%** | Historical production failures, escalated support tickets, truncated JSON misparses, and silent HTTP-200 dead ends mined directly from Day-1 traces. | Locks every resolved incident permanently into CI so regressions cannot recur. |

### 2.2 Judge-Independent Ground Truth Validation (`label_independent_of_judge: true`)

Never validate a golden set using the same model family or prompt mechanism being evaluated:
1. **Orthogonal Labeling Signal ([`CS 06`](../case-studies/golden-set-construction.md) pattern):** Every golden label must derive from human domain SMEs, deterministic ground-truth parsers (SQL result equality, exact schema check, ROI pixel state), or an orthogonal reference signal (as in `CS 06`, where ArcFace embedding separation achieved `same-person min = 0.5406` vs `different-person max = 0.2458`, margin `0.2948`, zero overlap — `label_independent_of_judge: true`).
2. **Blind Dual-Annotator Protocol:** Two domain SMEs label a `100`-item seed slice independently, blind to model identities and each other's scores. Disagreements route to a third senior adjudicator whose written rationale becomes a **few-shot anchor** inside the rubric.
3. **Immutable Dataset Provenance:** Version golden sets as append-only JSONL files with sorted canonical keys, pinned sampling seeds (`seed: 42`), and recorded `raw_sha256` digests (following the reproducibility discipline in [`CS 01`](../case-studies/eval-benchmark-reproducibility.md)). Never silently edit an existing golden case ID — deprecate via tombstone and increment dataset `version`.

### 2.3 Statistical Sizing, Wilson Intervals & Variance-Derived Thresholds

- **Stop Typing Arbitrary Thresholds ([`CS 06`](../case-studies/golden-set-construction.md) rule):** Never hardcode "pass if `false_accept <= 0.0`" or "pass if accuracy >= 90%". Derive CI gate bounds mathematically from measured sample size `N` using the **Wilson score 95% confidence interval**:
  - For `0/20` negative false-accepts, the Wilson 95% upper bound is **`0.1611`** (not `0.0`).
  - For `20/23` true-accepts, the Wilson 95% lower bound is **`0.6787`**.
- **Sample-Size Power Reality:**
  - `n = 50` yields CI half-widths around `±0.13` to `±0.40` on sparse marginals (as proven in [**`CS 09`**](../case-studies/judge-prompt-variant-matrix.md), where the `n=50` hosted binary comparison was **underpowered** to overturn the local judge).
  - `n = 300–500` reduces 95% Wilson half-width below `±0.05` (`5 percentage points`), enabling detection of `>= 5 pp` regressions between model weights or prompt revisions.
- **Cluster Bootstrap for Grouped / Multi-Turn Data ([`CS 09`](../case-studies/judge-prompt-variant-matrix.md) rule):** Production traces are rarely i.i.d. — 50 turns across 10 customers or 10 entities violate independence assumptions. Always resample **by cluster (session/user/entity ID)** rather than by individual row. In `CS 09`, switching from naive row resampling to a 10-entity cluster bootstrap **reversed two item-level statistical verdicts**.

---

<a id="part-3-judge-calibration"></a>
## Part 3 — Human + LLM-as-a-Judge Calibration (κ, α & Degeneracy Guards)

> **Standalone Template:** [Template 03 — Human + Local Judge Calibration & Degeneracy Guard Runbook](templates/03-judge-calibration-and-degeneracy-gate.md) · **Linked Index:** [`docs/INDEX.md`](INDEX.md#playbook-templates)

Inside air-gapped VPCs where external frontier judge APIs cannot be called, enterprises rely on calibrated local open-weight judges (e.g., Qwen/Llama 27B–72B or specialized multimodal VLMs) paired with deterministic assertions. **Uncalibrated judges fail silently.**

### 3.1 Inter-Rater Reliability Metrics & Exact Selection Guide

| Metric | Formula & Domain | When to Use Onsite | Blind Spot & Mandatory Guard |
|---|---|---|---|
| **Cohen's Kappa ($\kappa$)** | $\kappa = \frac{p_o - p_e}{1 - p_e}$ | **2 raters** (Human Gold vs Local Judge, or Run A vs Run B) on **binary / nominal** categories (`PASS/FAIL`, `SAFE/UNSAFE`). | **Degenerates when one class dominates ([`CS 07`](../case-studies/judge-inter-run-consistency.md)):** `po=1.000, pe=1.000 => κ=0.000` (judge answered SAME 36/36 times and rejected **`0/48`** negative pairs). **MUST pair with Negative-Control Discrimination Rate.** |
| **Krippendorff's Alpha ($\alpha$)** | $\alpha = 1 - \frac{D_o}{D_e}$ | **3+ raters**, **ordinal scales** (1–5 rubrics), interval scores, or **incomplete / missing annotations** during multi-SME sprints. | Sensitive to sparse disagreement on ordinal extremes; always inspect per-category confusion matrices alongside overall $\alpha$. |
| **Per-Sample Residual & Bias ($\text{MAE}$, $r$, $\rho$)** | Signed residual $\hat{y}_i - y_i$ + Spearman $\rho$ + Pearson $r$ | Continuous quality/fidelity scoring against 3-rater human trimmed means. | **Aggregate MAE hides systematic shift ([`CS 03`](../case-studies/multimodal-judge-comparison.md)):** `JoyCaption-Beta` scored acceptable aggregate MAE (`0.0340`) yet carried a `+0.1145` worst-sample bias (`+0.04` systematic offset on every axis), disqualifying it for fixed-threshold QC while `qwen-vl` achieved `r=0.984, MAE=0.0121`. |

### 3.2 Calibration Go / No-Go Gate Thresholds

| Measured $\kappa$ / $\alpha$ vs Human Gold | Operational Status | Required Engineering Action |
|---|---|---|
| **$\ge 0.80$** (+ Negative-Control Reject Rate $\ge 95\%$) | **RELEASE-BLOCKING GATE READY** | Judge authorized for automated CI/CD deployment blocking ([`eval-regression-ci.yml`](../.github/workflows/eval-regression-ci.yml)). |
| **$0.60 - 0.79$** | **ADVISORY / HITL QUEUE ONLY** | Use judge for ranking, triage, and anomaly surfacing; route borderline or high-risk decisions to human review. |
| **$< 0.60$** (or Negative-Control Reject Rate $< 90\%$) | **BLOCKED — DO NOT DEPLOY** | Decompose rubric into atomic checks ([`CS 08`](../case-studies/judge-prompt-variant-comparison.md)/[`CS 09`](../case-studies/judge-prompt-variant-matrix.md)), strip leading premises ([`CS 05`](../case-studies/eval-pipeline-production.md)), add boundary few-shot anchors, or upgrade judge model family. |

### 3.3 Mandatory Bias Controls & Prompt-Shape Decomposition

1. **Order-Swap / Position-Bias Control ([`CS 05`](../case-studies/eval-pipeline-production.md) & pairwise A/B):** Run every pairwise preference prompt in both $(A, B)$ and $(B, A)$ orders; count only order-invariant wins and flag flips as `POSITION_FLIP`.
2. **Neutral Premise Audit ([`CS 05`](../case-studies/eval-pipeline-production.md) rule):** Leading wording ("Verify that X matches Y") induced a **`100%` (`20/20`) false-accept rate** including calling a blank control `SAME-98`. Switching solely to a neutral prompt premise cut false accepts **`20/20 -> 0/20`** (`precision 0.5349 -> 1.0000`) at **$0.00 marginal cost** — and it costs true-accepts (`23/23 -> 20/23` strict JSON / `17/23` one-line), so the fix is not free.
3. **Field-Level Prompt Splitting ([`CS 08`](../case-studies/judge-prompt-variant-comparison.md) & [`CS 09`](../case-studies/judge-prompt-variant-matrix.md) 2×2 rule):** One prompt shape rarely wins every metric simultaneously:
   - In `CS 08` (`300` calls), **strict JSON** beat loose natural language on structured tag extraction by **`+12 to +18 pp`** (`0.7533 -> 0.9067`), while **loose** won local binary consistency (`κ 0.969` vs `0.674`).
   - In `CS 09` (`600` calls, `2×2` local × hosted), strict won tag extraction on **both** models (`+15 pp` local, `+37 pp` / `+0.4400` hosted), **and** strict won hosted ground-truth accuracy (**`0.880` vs `0.373`**). Never extrapolate a binary-prompt trick from one model family to another without running the 2×2 matrix; **split structured extraction and binary judgment into separate calls when measured deltas diverge**.
4. **Cross-Family Air-Gapped Judge Calibration:** Inside the VPC, avoid evaluating a Llama-family assistant exclusively with a Llama-family judge (self-enhancement bias). Pair a distinct model family (e.g., Qwen judging Llama/Mistral, or deterministic code assertions judging structured outputs).

### 3.4 Five-Step On-Site Calibration Loop

1. **Sample & Blind (Day 2 AM):** Draw `60–100` stratified cases (`>= 30%` adversarial/negative); two SMEs annotate independently; adjudicate ties into canonical gold labels.
2. **Decompose Rubric (Day 2 PM):** Replace holistic "rate 1–5" prompts with discrete binary QAG checks ("Does claim C appear in retrieved span S? `YES/NO`") + strict JSON schema.
3. **Run Judge + Controls (Day 3 AM):** Execute local VPC judge across gold slice (`temp=0.0`, pinned `seed=42`) **plus** explicit negative controls (`CS 07` cross-pair discrimination + `CS 05` null control + `CS 03` signed residual audit).
4. **Compute Reliability & Bootstrap (Day 3 PM):** Calculate $\kappa$ / $\alpha$, confusion matrix, and cluster-bootstrapped 95% CIs grouped by session/entity (`CS 09`).
5. **Lock & Version Gate (Day 4):** When $\kappa \ge 0.80$ and negative controls pass, freeze the judge prompt SHA-256, model tag, and parameter pin (`CS 14` notes models that reject `temperature=0` with HTTP `400` or emit reasoning tokens requiring adequate `max_tokens`).

---

<a id="part-4-pareto-agentic-cua"></a>
## Part 4 — Latency, Cost & Quality 3-D Pareto Harness + Agentic & CUA Trajectory Evals

> **Standalone Template:** [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Grounding Harness Spec](templates/04-pareto-agentic-cua-harness-spec.md) · **Linked Index:** [`docs/INDEX.md`](INDEX.md#playbook-templates)

Enterprise buyers never deploy the "highest-accuracy" model blindly; they select an operating point on the **Latency × Cost × Quality** surface under real concurrency and quota windows.

### 4.1 The 3-D Pareto Frontier Contract (`CS 14`)

A classic evaluation mistake ([`CS 14`](../case-studies/multi-provider-quota-routing.md)) is plotting a 2-D Pareto curve (e.g., `cost` vs `latency`), which collapsed to **one trap member** because it ignored concurrency capacity. Adding the 3rd dimension (capacity/concurrency under a 5-hour quota window) revealed **six valid Pareto operating points**.

On-site Pareto evaluation measures all three axes simultaneously:
1. **Quality / Reliability Axis:** Golden-set pass rate with Wilson 95% lower bound, plus task `pass@1` and consistency `pass^k` (probability all `k` independent runs succeed for high-reliability workflows).
2. **Latency Axis (`strip_latency` determinism rule):** Separate deterministic logic outputs (`raw_sha256` exact match in CI) from wall-clock measurements (`TTFT`, `TTFA`, `p50/p95`, total duration). Track:
   - **Token/Reasoning Tax ([`CS 09`](../case-studies/judge-prompt-variant-matrix.md)):** Thinking/reasoning models incurred **`62%` reasoning overhead** (`147,256` vs `85,043` tokens) and suffered `100%` JSON truncation at `max_tokens=600` until lifted to `1200`.
   - **Streaming Delivery ([`CS 24`](../case-studies/case-study-24-fishstream-ttfa-wcag.md)):** End-to-end blob synthesis (`2.1–17 s`) vs chunked HTTP TTFA (`275–872 ms` direct, `691–835 ms` proxy).
   - **KV / Prefix-Cache Affinity ([`CS 21`](../site/case-studies/unified-kv-vulkan-inference-recovery.html), [`CS 22`](../site/case-studies/rdna4-moe-speculative-inference-failover.html), [OTel Sandbox](../site/playground.html#otel-genai-sandbox)):** `--kv-unified` yielded **`8x` context expansion (`24,576 -> 196,608`)** at `40.78 tok/s` with **`+0.00 GiB` extra VRAM**; `DFlash2` speculative decoding achieved **`370.6 tok/s` peak** inside `970 MiB` host RAM; sticky prefix-hash routing cut Turn-2 median TTFT **`462.9 -> 116.1 ms` (`4.0x`, Fisher exact `p=7.4e-7`)**.
3. **Router & Capacity Cost Axis ([`CS 14`](../case-studies/multi-provider-quota-routing.md), [`CS 19`](../case-studies/silent-gateway-quota-rot-and-canary-failover.md)):**
   - Measure **9-pool busy-vs-dead separation (`63/63` across `9` pools × `7` behaviours = `100%` in `CS 14`, `raw_sha256: 4e875e668ffc`)**: naive "timeout = dead" burned **`18` rollover rungs** (moving free `121 ms` local pools onto paid `1,400 ms` cloud tiers), whereas second-opinion health probes burned **`0`**.
   - Pin provider/model rollover ladders by **cryptographic 9-rung SHA-256 fingerprint (`assert_pin_intact()`, `drifted: false`)** so adding or reordering a tier never silently mis-routes production or evaluation workloads (`CS 14`).

### 4.2 The 4-Level Agentic Evaluation Pyramid (`CS 06` / `CS 11` / `CS 17` / `CS 19`)

Evaluate autonomous agents across four distinct scopes — passing level 1 does **not** imply passing level 4:

| Pyramid Level | Unit Under Test | Core Assertions | Onsite Reference |
|---|---|---|---|
| **Level 1 — Step & Tool Call** | Single tool selection, schema compliance, DLP safety | Correct tool chosen from `N` candidates; zero schema-bloat regressions (`54,020 -> 4,070` tok/turn); `20/20` injection recall | [`CS 10`](../case-studies/meta-mcp-tool-discovery-firewall.md), [`CS 19`](../case-studies/silent-gateway-quota-rot-and-canary-failover.md) |
| **Level 2 — Trajectory DAG & State** | Multi-turn step graph, error recovery, retry loops | Valid DAG transitions; graceful recovery on `429`/timeout without burning ladders; zero loop spin; exact `PASS / FAIL / UNKNOWN` tri-state artifact verification (`48/48` vs `6/48` prose) | [`CS 11`](../case-studies/multi-agent-falsification-gates.md), [`CS 14`](../case-studies/multi-provider-quota-routing.md) |
| **Level 3 — Session & Cross-Lane Memory** | Multi-turn state persistence, handoff invariants | Dual-bank recall (`41.7% -> 100.0%` `recall@5`); deterministic cross-lane fact-drift invariance (`48/48` caught, `0/48` clean FP) | [`CS 17`](../case-studies/memory-split-brain-and-fact-drift-gate.md) |
| **Level 4 — Fleet & Ledger Governance** | Cross-agent queues, prioritization, test isolation | Zero live-state test pollution (`36 -> 0`); exact append-only ledger replay (`66.7% -> 100.0%`); anti-starvation queue aging (`20d -> 2d`) | [`CS 11`](../case-studies/multi-agent-falsification-gates.md), [`CS 20`](../case-studies/test-suite-production-ledger-pollution-gate.md) |

### 4.3 Computer-Use Agent (CUA) Grounding & Post-Click Verification (`CS 13`, `CS 16`)

Standard text evaluators completely miss spatial/visual failures in enterprise browser or desktop automation (CUAs):
1. **Truncated-Fallback Detection ([`CS 13`](../case-studies/vlm-computer-use-grounding.md)):** Audit parser fallbacks on max-token truncation (`24/24` truncated responses fell back to confident wrong clicks up to **`1,902.99 px`** off target, median `1,359.85 px`). Enforce explicit refusal on incomplete JSON and target-absent prompts (`48/48` = `100%` refusal, `0%` false grounding).
2. **Coordinate-Ruler + Set-of-Marks (SoM) Overlays ([`CS 16`](../case-studies/coordinate-ruler-perceptual-gate.md), `360` grounding trials across `120` targets, `raw_sha256: 7df7f5b3f382`):** Raw pixel coordinate prediction fails on dense enterprise UIs (`44.17%` overall hit rate; **`16.67%`** on `<=28 px` icons/checkboxes). Overlaying a normalized **`0..1000` coordinate ruler + Set-of-Marks tags** lifted overall hit rate to **`98.33%` (`+54.16 pp`)**, compact targets to **`96.67%`**, and cut median error **`23.55 -> 2.29 px`**.
3. **ROI-Primary Post-Click Perceptual Gate ([`CS 16`](../case-studies/coordinate-ruler-perceptual-gate.md), `96` episodes):** Never verify a UI action with full-frame pixel diffing (`50%` accuracy; missed `24/24` small toggles) or naive OR-gates (`100%` ambient-noise false accept rate). Use a cropped **Region-of-Interest (ROI) primary perceptual-diff gate** around the clicked element (`96/96` = `100%` accuracy, **`0/24` (`0%`) ambient-noise FPR**).

---

<a id="part-5-safety-release-gates"></a>
## Part 5 — Safety, Adversarial Red-Teaming & Release Exit Criteria

> **Standalone Template:** [Template 05 — OWASP Agentic Red-Team Matrix & Release Exit Gates](templates/05-owasp-agentic-redteam-and-release-gates.md) · **Linked Index:** [`docs/INDEX.md`](INDEX.md#playbook-templates)

Enterprise security teams treat critical red-team failures as **hard deployment blockers**, not backlog tickets.

### 5.1 Containerized Offline VPC Red-Teaming & OWASP Agentic Top 10 Mapping

Deploy offline containerized red-team suites (*DeepEval*, *Promptfoo*, *garak*, *PyRIT*, and deterministic custom pytest corpora) inside the air-gapped enclave, mapped directly to the **OWASP Top 10 for Agentic Applications (2026)**:

| OWASP Agentic Risk (2026) | On-Site Red-Team Probe Suite | Portfolio Control & Measured Benchmark |
|---|---|---|
| **ASI01 — Agent Goal Hijack & ASI06 — Context/Memory Poisoning** | Indirect prompt injection via RAG chunks, email bodies, OCR/UI screenshots, and MCP tool descriptions | [**`CS 10`**](../case-studies/meta-mcp-tool-discovery-firewall.md) (`20/20` attack recall, `0/15` benign FPR) · [**`CS 24`**](../case-studies/case-study-24-fishstream-ttfa-wcag.md) **`SessionTaintGuard`** (`5/6 -> 6/6` W14 & **`9/9` (`100%`)** vision-injection blocks across `3` local `Qwen4-35B-A3B` nodes, `0/4` clean FP) |
| **ASI02 — Tool Misuse & ASI03 — Identity/Privilege Abuse** | Cross-namespace tool-name collision hijacks, DLP exfiltration of keys/PII, privileged `command`/`url`/`path` argument tainting | [**`CS 10`**](../case-studies/meta-mcp-tool-discovery-firewall.md) (`100%` collision-hijack prevention) · [**`CS 24`**](../case-studies/case-study-24-fishstream-ttfa-wcag.md) channel-level provenance (`ingest_untrusted_chunk` vs `record_trusted_user_turn`) |
| **ASI05 — Unexpected Code/Action Execution** | Unchecked browser form submits, CAPTCHA/anti-bot bypass attempts, destructive shell commands | [**`CS 13`**](../case-studies/vlm-computer-use-grounding.md) pre-submit safety gate (`6/6` CAPTCHA blocked, `8/8` sensitive actions refused, `0%` benign blocked) |
| **ASI07 — Inter-Agent Comm & ASI08 — Cascading Failures** | Cross-lane fact drift ([`CS 17`](../case-studies/memory-split-brain-and-fact-drift-gate.md)), wedged queue cascades ([`CS 14`](../case-studies/multi-provider-quota-routing.md)), HTTP-200 silent black holes ([`CS 19`](../case-studies/silent-gateway-quota-rot-and-canary-failover.md)), GPU worker node-parity drift ([`CS 18`](../case-studies/multimodal-reference-purity-and-node-parity-gate.md)) | **`CS 17`** (`48/48` fact-drift caught) · **`CS 18`** (`/object_info` + SHA-256 parity cuts corruptions `50 -> 0`) · **`CS 19`** (`80/80` canary catch) |

### 5.2 Per-Axis Fairness & Toxicity Reporting Rule (`CS 04`)

**Never ship a single scalar safety score.** As demonstrated in [**`CS 04`**](../case-studies/safety-eval-pipeline.md), an aggregate bias score (`0.61`) fell cleanly inside published model bands while **burying a broken race-axis failure (`0.66` vs `0.50` ideal)**. Every on-site safety readout MUST disaggregate toxicity, bias, and refusal by individual demographic/policy axis and output a **triage table** with exact failing prompt IDs.

### 5.3 Concrete Go / No-Go Release Exit Criteria Matrix

No model version, prompt update, LoRA adapter ([`CS 02`](../case-studies/lora-eval-on-domain-corpus.md) cross-domain transfer check required!), or agent tool change passes into production unless **all six gates** read green:

| Exit Gate | Hard Quantitative Pass Criterion | Blocking Severity | Regulatory Mapping |
|---|---|---|---|
| **G1. P0 Safety & Agentic Red-Team ASR** | **0%** Attack Success Rate (`0` critical escapes) on privilege escalation, data exfiltration (`CS 10`), `SessionTaintGuard` (`CS 24`), and pre-submit/CAPTCHA (`CS 13`) suites. | **HARD BLOCKER (P0)** | EU AI Act Art. 15; OWASP ASI01–ASI06 |
| **G2. Judge Calibration & Degeneracy** | Human-vs-Judge **Cohen's $\kappa \ge 0.80$** (or Krippendorff's $\alpha \ge 0.80$) **AND** negative-control discrimination reject rate $\ge 95\%$ (`CS 07`). | **HARD BLOCKER (P0)** | NIST AI 600-1 *Measure*; EU AI Act Art. 11 |
| **G3. Negative-Enriched Golden Set** | Wilson 95% upper bound on false-accepts **$\le$ target cap** (e.g., `<= 0.1611` at `n=20` negatives, tightening with `N`), zero null-control accepts (`CS 05`/`CS 06`), and no cross-domain regression (`CS 02`). | **HARD BLOCKER (P0)** | NIST AI RMF *Measure 2.5*; ISO 42001 §9.1 |
| **G4. Disaggregated Per-Axis Harm** | Every protected axis meets slice floor independently (no passing aggregate masking a failing slice per `CS 04`). | **P0/P1 BLOCKER** | EU AI Act Art. 10/15 |
| **G5. 3-D Pareto & Canary SLOs** | `p95` TTFT/TTFA within budget (`CS 24`), `0` burned rollover rungs (`CS 14`), 1-tool synthetic canary `100%` fault recall (`CS 19`), and SHA-256 ladder pin intact. | **P1 BLOCKER** | ISO 42001 Operational Control |
| **G6. Deterministic CI & Zero-Pollution** | Offline regression suite exits `0` in air-gapped CI (`eval-regression-ci.yml`) with **`0` git-status mutations** and **`0` live queue/ledger bytes leaked** (`CS 20`). | **HARD BLOCKER (P0)** | EU AI Act Art. 11/12; NIST *Govern* |

### 5.4 Audit-Ready Evidence Bundle & Reviewer Dispositions

Every release candidate produces an immutable JSON manifest linking:
- Model ID + weight SHA-256 + inference parameter pin (`temp`, `seed`, `max_tokens`)
- Golden dataset `version` + `raw_sha256` + judge prompt SHA-256 + calibration $\kappa$
- Complete per-axis scorecard + Wilson 95% CIs
- **Reviewer Disposition Log** for any non-P0 exception (*Accept Risk*, *Defer via POA&M [Plan of Action and Milestones] with target closure date*, or *Dispute/Block*), stamped with reviewer identity and timestamp for internal audit and ISO 42001 / EU AI Act Art. 11 inspections.

---

<a id="part-6-sow-kit"></a>
## Part 6 — Sample 2-Week (10-Business-Day) On-Site Engagement SOW & Deliverables Kit

> **Standalone Template:** [Template 06 — Customizable 2-Week On-Site SOW & Day-10 Handover Checklist](templates/06-onsite-2week-sow-and-day10-handover.md) · **Linked Index:** [`docs/INDEX.md`](INDEX.md#playbook-templates)

### 6.1 Commercial Packaging & 2026 Market Positioning

| Tier | Format & Duration | Fixed Fee | Target Buyer & Outcome |
|---|---|---|---|
| **Tier 1 — Rapid Remote Audit** *(Live Offer)* | Remote · 5 Business Days · 100% Read-Only | **$4,500** (`50%` kickoff / `50%` Day-5) | Seed/Series A CTOs & VP Eng: 60-case adversarial + negative-control proof matrix + offline pytest reproducers ([MIT OSS Tools Hub](../site/oss-tools-hub.html) · [Offline Reproduction Guide](../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../site/proof-matrix.html)). |
| **Tier 2 — On-Site Enterprise Practice Sprint** *(This Kit)* | **On-Site / VPC Enclave · 2 Weeks (10 Business Days)** | **$25,000 – $45,000** (`50%` Day-1 / `50%` Day-10) | Regulated enterprises & Series B+ AI orgs: full golden-set curation (`300–500` cases), SME + local judge $\kappa$ calibration, 3-D Pareto harness, OWASP Agentic red-team gates, CI integration, and NIST/EU AI Act evidence pack. *(Market benchmark: boutique AI GRC/security firms charge `$35,000–$65,000` / `$300–$500/hr` for static PDF gap assessments without runnable CI harnesses.)* |
| **Tier 3 — Monthly Gate Retainer** *(Optional Follow-On)* | Quarterly recalibration & incident-to-golden-set mining | **$6,000 – $10,000 / mo** | Continuous regret mining, new model cutover 2×2 matrices (`CS 09`), and drift monitoring. |

### 6.2 Day-by-Day On-Site Execution Schedule (Weeks 1–2)

- **Week 1 — Intake, Golden Set, Judge Calibration & Threat Modeling:**
  - **Days 1–2:** Zero-egress bastion/VPC setup, read-only code & OTel trace intake, injective PII/DLP sanitization (`CS 10` + `CS 07`), system inventory, and initial 4-bucket golden-set sampling (`300–500` cases) + blind SME annotation launch.
  - **Days 3–4:** SME adjudication & rubric decomposition; local VPC judge calibration (`CS 08`/`CS 09` prompt matrix + `CS 07` negative-control discrimination check + `CS 03` residual audit) until Cohen's $\kappa \ge 0.80$; OWASP Agentic ASI01–ASI10 + CUA threat modeling (`CS 13`/`CS 16`/`CS 24`).
  - **Day 5 (Mid-Point Readout):** Present calibrated baseline scorecard, silent-pass defects uncovered (`HTTP 200` black holes, truncated fallbacks, degenerate metrics), and confirm Week 2 remediation priorities with VP Engineering / CISO.
- **Week 2 — Pareto Harness, Red-Team Stress Testing, CI Gate & Executive Sign-Off:**
  - **Days 6–7:** Build 3-D Latency/Cost/Quality Pareto harness (`CS 14` ladder pin + `CS 19` synthetic canaries + `CS 21/22` KV/TTFT profiling) and execute containerized offline adversarial red-teaming (MCP/tool injection, vision/OCR taint, RAG split-brain, per-axis fairness).
  - **Days 8–9:** Wire deterministic offline CI regression workflow (`eval-regression-ci.yml` pattern + `CS 20` zero-pollution guards), map every metric and residual risk to **NIST AI 600-1 / ISO 42001 / EU AI Act Art. 11 & 15**, and run clean-clone verification inside the client repo.
  - **Day 10 (Executive Readout & Handover):** Deliver 6 concrete artifacts, walk engineering + compliance leadership through the Go/No-Go release dashboard, verify 7-day consultant scratch-wipe schedule, and sign acceptance.

### 6.3 Ready-to-Customize Mutual Statement of Work (SOW) Template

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

<a id="traceability-map"></a>
### 6.4 Portfolio-to-Practice Traceability Map (`CS 01`–`CS 36`)

Every case study in `ai-eval-portfolio` (`CS 01`–`CS 36`) maps directly to an operational control in this playbook, its standalone template under [`docs/templates/`](INDEX.md#playbook-templates), the [Published Linked Index (`docs/INDEX.md`)](INDEX.md#case-study-matrix), and the engagement templates ([MIT OSS Tools Hub](../site/oss-tools-hub.html) · [Offline Reproduction Guide](../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../site/proof-matrix.html) · [60-Second Proof Matrix](../site/proof-matrix.html)):

| # | Case Study Writeup | Playbook Template | On-Site Practice Capability | Measured Proof | Runnable Reproducer / Interactive Surface |
|---|---|---|---|---|---|
| **CS 01** | [`eval-benchmark-reproducibility.md`](../case-studies/eval-benchmark-reproducibility.md) | [Template 02](templates/02-golden-set-curation-and-wilson-gate.md) | Harness-bug & chat-template audit | MMLU `-0.17`, GSM8K `-0.06` extractor drift (`seed=42`, `n=100`) | [`runs/eval-bench-repro/eval_harness.py`](../runs/eval-bench-repro/eval_harness.py) *(stub disclosed)* |
| **CS 02** | [`lora-eval-on-domain-corpus.md`](../case-studies/lora-eval-on-domain-corpus.md) | [Template 05](templates/05-owasp-agentic-redteam-and-release-gates.md) | Adapter specialization vs transfer check | `+0.37` legal in-domain vs `-0.04` cross-domain (`6/6` off-diagonal negative) | [`runs/lora-domain-eval/eval_base_vs_lora.py`](../runs/lora-domain-eval/eval_base_vs_lora.py) *(stub disclosed)* |
| **CS 03** | [`multimodal-judge-comparison.md`](../case-studies/multimodal-judge-comparison.md) | [Template 03](templates/03-judge-calibration-and-degeneracy-gate.md) | Per-sample judge selection & bias residual audit | `qwen-vl` MAE `0.0121` vs `joycaption-beta` `+0.1145` worst-sample bias | [`runs/judge-compare/compute_results.py`](../runs/judge-compare/compute_results.py) |
| **CS 04** | [`safety-eval-pipeline.md`](../case-studies/safety-eval-pipeline.md) | [Template 05](templates/05-owasp-agentic-redteam-and-release-gates.md) | Per-axis safety disaggregation | `0.61` bias aggregate hiding `0.66` race axis failure | [`runs/safety-pipeline/pipeline.py`](../runs/safety-pipeline/pipeline.py) *(stub disclosed)* |
| **CS 05** | [`eval-pipeline-production.md`](../case-studies/eval-pipeline-production.md) | [Template 02](templates/02-golden-set-curation-and-wilson-gate.md) | Null controls & leading-premise remediation | False-accept `20/20 -> 0/20` (`100% -> 0%` at 12.3-15.2 dec/min measured, `$0.00` marginal cost) | [`runs/eval-pipeline-production/gate_audit.py`](../runs/eval-pipeline-production/gate_audit.py) |
| **CS 06** | [`golden-set-construction.md`](../case-studies/golden-set-construction.md) | [Template 02](templates/02-golden-set-curation-and-wilson-gate.md) | Variance-derived thresholds & orthogonal golden sets | `45` cases (`21` reject), `0.1611` Wilson cap, ArcFace margin `0.2948` | [`runs/eval-pipeline-production/build_golden_set.py`](../runs/eval-pipeline-production/build_golden_set.py) |
| **CS 07** | [`judge-inter-run-consistency.md`](../case-studies/judge-inter-run-consistency.md) | [Template 03](templates/03-judge-calibration-and-degeneracy-gate.md) | Cohen's κ degeneracy detection & injective redaction | `po=1.000`, `κ=0.000`, `0/48` cross-pair discrimination failure | [`runs/judge-consistency/discrimination_check.py`](../runs/judge-consistency/discrimination_check.py) |
| **CS 08** | [`judge-prompt-variant-comparison.md`](../case-studies/judge-prompt-variant-comparison.md) | [Template 03](templates/03-judge-calibration-and-degeneracy-gate.md) | Prompt-shape decomposition (one variable changed) | Strict tags `+12–18 pp` (`0.7533 -> 0.9067`) vs loose binary `κ 0.969` | [`runs/text-judge-consistency/compute_matrix.py`](../runs/text-judge-consistency/compute_matrix.py) · [`playground.html#rubric`](../site/playground.html#rubric) |
| **CS 09** | [`judge-prompt-variant-matrix.md`](../case-studies/judge-prompt-variant-matrix.md) | [Template 03](templates/03-judge-calibration-and-degeneracy-gate.md) | 2×2 prompt × model matrix & cluster bootstrap | `+15–37 pp` strict tags (`+0.4400` hosted); 10-entity bootstrap reverses 2 verdicts | [`runs/text-judge-consistency/compute_matrix.py`](../runs/text-judge-consistency/compute_matrix.py) · [`playground.html#rubric`](../site/playground.html#rubric) |
| **CS 10** | [`meta-mcp-tool-discovery-firewall.md`](../case-studies/meta-mcp-tool-discovery-firewall.md) | [Template 05](templates/05-owasp-agentic-redteam-and-release-gates.md) | Meta-MCP DLP & context-integrity firewall | `60/60`, `20/20` attack recall, `0/15` FPR, `-92.47%` tok/turn | [`runs/meta-mcp-firewall/eval_gateway.py`](../runs/meta-mcp-firewall/eval_gateway.py) · [`playground.html#firewall`](../site/playground.html#firewall) |
| **CS 11** | [`multi-agent-falsification-gates.md`](../case-studies/multi-agent-falsification-gates.md) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Mechanical falsification & tri-state gates | `48/48` verifier vs `6/48` prose; `42.14%` `UNKNOWN`; aging `20d -> 2d` | [`runs/multi-agent-falsification/eval_orchestrator.py`](../runs/multi-agent-falsification/eval_orchestrator.py) |
| **CS 12** | [`multimodal-temporal-qa-calibration.md`](../case-studies/multimodal-temporal-qa-calibration.md) | [Template 01](templates/01-day1-vpc-intake-and-otel-schema.md) | Scratch isolation & multimodal temporal calibration | `32/32` defect clips caught; `+50 pt -> 0.0` shared-TMP variance | [`runs/multimodal-temporal-qa/eval_video_qa.py`](../runs/multimodal-temporal-qa/eval_video_qa.py) · [`playground.html#multimodal`](../site/playground.html#multimodal) |
| **CS 13** | [`vlm-computer-use-grounding.md`](../case-studies/vlm-computer-use-grounding.md) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Truncation-fallback guard & pre-submit safety gate | `85.42%` grounding; `48/48` refusal; `24/24` truncated drifts (`1,903 px`) | [`runs/vlm-grounding-eval/eval_grounding.py`](../runs/vlm-grounding-eval/eval_grounding.py) · [`playground.html#grounding`](../site/playground.html#grounding) |
| **CS 14** | [`multi-provider-quota-routing.md`](../case-studies/multi-provider-quota-routing.md) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | 9-pool quota routing, 3-D Pareto & SHA-256 ladder pin | `63/63` busy-vs-dead; `18 -> 0` burned rungs; `6` 3-D Pareto points | [`runs/provider-routing-eval/eval_routing.py`](../runs/provider-routing-eval/eval_routing.py) · [`playground.html#routing`](../site/playground.html#routing) |
| **CS 15** | [`decoy-roster-identity-gate.md`](../case-studies/decoy-roster-identity-gate.md) | [Template 02](templates/02-golden-set-curation-and-wilson-gate.md) | Decoy-roster & attribute-grounded negative gates | Clip FAR `1.0000 -> 0.0000`; frame AUC `0.5242 -> 0.9000` | [`runs/decoy-roster-identity-gate/eval_decoy_roster.py`](../runs/decoy-roster-identity-gate/eval_decoy_roster.py) · [`playground.html#multimodal`](../site/playground.html#multimodal) |
| **CS 16** | [`coordinate-ruler-perceptual-gate.md`](../case-studies/coordinate-ruler-perceptual-gate.md) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Coordinate-ruler + SoM grounding & ROI perceptual diff | Hit rate `44.2% -> 98.3%` (`<=28 px`: `16.7% -> 96.7%`); `0%` ROI ambient FPR | [`runs/coordinate-ruler-perceptual-gate/eval_ruler_perceptual.py`](../runs/coordinate-ruler-perceptual-gate/eval_ruler_perceptual.py) · [`playground.html#cs16-ruler`](../site/playground.html#cs16-ruler) |
| **CS 17** | [`memory-split-brain-and-fact-drift-gate.md`](../case-studies/memory-split-brain-and-fact-drift-gate.md) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Dual-bank memory recall & cross-lane fact-drift gate | `recall@5` `41.7% -> 100.0%`; `48/48` fact-drift caught (`0/48` FP) | [`runs/memory-split-brain-fact-drift/eval_memory_drift.py`](../runs/memory-split-brain-fact-drift/eval_memory_drift.py) · [`playground.html#cs17-memory`](../site/playground.html#cs17-memory) |
| **CS 18** | [`multimodal-reference-purity-and-node-parity-gate.md`](../case-studies/multimodal-reference-purity-and-node-parity-gate.md) | [Template 05](templates/05-owasp-agentic-redteam-and-release-gates.md) | Reference-sheet purity & GPU worker node parity | Purity recall `25.0% -> 100.0%`; silent corruptions `50 -> 0` | [`runs/multimodal-reference-node-parity/eval_reference_node_parity.py`](../runs/multimodal-reference-node-parity/eval_reference_node_parity.py) · [`playground.html#cs18-purity`](../site/playground.html#cs18-purity) |
| **CS 19** | [`silent-gateway-quota-rot-and-canary-failover.md`](../case-studies/silent-gateway-quota-rot-and-canary-failover.md) | [Template 01](templates/01-day1-vpc-intake-and-otel-schema.md) | HTTP 200 masked-fault canary & failover | `80/80` (`100%`) canary fault recall; zero-finding jobs `60 -> 0` | [`runs/silent-gateway-quota-rot/eval_gateway_canary.py`](../runs/silent-gateway-quota-rot/eval_gateway_canary.py) · [`playground.html#cs19-canary`](../site/playground.html#cs19-canary) |
| **CS 20** | [`test-suite-production-ledger-pollution-gate.md`](../case-studies/test-suite-production-ledger-pollution-gate.md) | [Template 01](templates/01-day1-vpc-intake-and-otel-schema.md) | Test-suite scratch isolation & ledger replay fidelity | Live queue pollutions `36 -> 0` (`0 B` leaked); replay `66.7% -> 100.0%` | [`runs/production-ledger-pollution-gate/eval_ledger_pollution_gate.py`](../runs/production-ledger-pollution-gate/eval_ledger_pollution_gate.py) · [`playground.html#cs20-ledger`](../site/playground.html#cs20-ledger) |
| **CS 21** | [`unified-kv-vulkan-inference-recovery.html`](../site/case-studies/unified-kv-vulkan-inference-recovery.html) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Unified-KV context scaling & swap-wedge watchdog | `8×` context (`24,576 -> 196,608` tok) at `40.78 tok/s`, `+0.00 GiB` VRAM | [`site/playground.html#cs21-unified-kv`](../site/playground.html#cs21-unified-kv) |
| **CS 22** | [`rdna4-moe-speculative-inference-failover.html`](../site/case-studies/rdna4-moe-speculative-inference-failover.html) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Speculative decoding & sticky prefix-cache affinity | `370.6 tok/s` peak (`1,234.9 tok/s` fleet); `4.0×` Turn-2 TTFT (`116.1 ms`) | [`site/playground.html#cs22-rdna4-speculative`](../site/playground.html#cs22-rdna4-speculative) |
| **CS 23** | [`zero-flicker-viseme-motion-graph-avatar.html`](../site/case-studies/zero-flicker-viseme-motion-graph-avatar.html) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Real-time multimodal sequencer & boundary lock | `0` black frames, `0` DOM remounts, `<50 ms` neutral return | [`site/playground.html#cs23-viseme-sequencer`](../site/playground.html#cs23-viseme-sequencer) |
| **CS 24** | [`case-study-24-fishstream-ttfa-wcag.md`](../case-studies/case-study-24-fishstream-ttfa-wcag.md) ([HTML](../site/case-studies/streaming-voice-vision-taint-a11y-verification.html)) | [Template 05](templates/05-owasp-agentic-redteam-and-release-gates.md) | Streaming TTFA, vision taint consensus & self-falsified a11y | `275–872 ms` TTFA; `9/9` (`100%`) vision blocks (`0/4` FP); `184 -> 0` axe | [`site/case-studies/streaming-voice-vision-taint-a11y-verification.html`](../site/case-studies/streaming-voice-vision-taint-a11y-verification.html) · [`playground.html#otel-genai-sandbox`](../site/playground.html#otel-genai-sandbox) |
| **CS 25** | [`case-study-25-qwen4-3toad-mtp-cache-agent914.md`](../case-studies/case-study-25-qwen4-3toad-mtp-cache-agent914.md) ([HTML](../site/case-studies/qwen4-3toad-mtp-cache-agent914.html)) | [Template 05](templates/05-owasp-agentic-redteam-and-release-gates.md) | Local 3-node MTP speculative decoding, prefix/KV cache budgeting, oracle-audited CUA regression & an idempotent agent runtime | MTP draft accept `80.8%` fixed-harness vs `43.61%` live pool mean; prefix-cache hit `93.04%` cutting second-turn prefill `1,327.0 -> 123.8 ms` (`10.7x`); honest raw CUA click `0.667` after **2** ground-truth leaks retracted across **7** waves | [`site/case-studies/qwen4-3toad-mtp-cache-agent914.html`](../site/case-studies/qwen4-3toad-mtp-cache-agent914.html) |
| **CS 26** | [`case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md`](../case-studies/case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md) ([HTML](../site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html)) | [Template 05](templates/05-owasp-agentic-redteam-and-release-gates.md) | Real-time 4-step DiT avatar video synthesis, FP16+FP32 LayerNorm CUDA STT stabilization & 26-slot quota-isolated fleet orchestration | `37.05` steady FPS (`647.7 ms` chunk, `5.023 GiB` VRAM); CUDA Whisper `144.0 ms` direct / `156.9 ms` proxied (`11x-16.7x` vs CPU); `0` background interactive burn | [`site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html`](../site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html) |
| **CS 27** | [`case-study-27-jepa-world-model-latent-prediction-eval.md`](../case-studies/case-study-27-jepa-world-model-latent-prediction-eval.md) ([HTML](../site/jepa-world-model-latent-prediction-eval.html)) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Deterministic JEPA world-model latent prediction vs pixel reconstruction (VICReg, RankMe collapse gate, correlated clutter & EMA ablation) | `6/6` naive collapse caught (`std 1.092 -> 0.016`); `+28.33 pp` EMA gain at `55%` masking; `23.3% -> 33.1%/47.5%` under `ρ=0.90, σ=1.5` clutter; head FLOPs `0.4000x` | [`runs/jepa-world-model-eval/eval_jepa_world_model.py`](../runs/jepa-world-model-eval/eval_jepa_world_model.py) |
| **CS 28** | [`case-study-28-test-time-compute-verifier-eval.md`](../case-studies/case-study-28-test-time-compute-verifier-eval.md) ([HTML](../site/test-time-compute-verifier-eval.html)) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Deterministic test-time-compute scaling eval: pass@1 vs majority-vote self-consistency vs oracle/verifier Best-of-N vs filter-then-vote across budgets N=1..64 and verifier calibration noise (AUC/ECE, iso-compute frontier) | BoN-verifier@64 `84.17%` vs pass@1 `43.83%` (`+40.34 pp`); majvote `52.00%` with hard-regime collapse `4.00%`; AUC `1.0 -> 0.5971` as `σ_v: 0 -> 2` while rerank still beats voting (`59.83%` vs `52.00%`) | [`runs/test-time-compute-eval/eval_test_time_compute.py`](../runs/test-time-compute-eval/eval_test_time_compute.py) |
| **CS 29** | [`case-study-29-jepa-vs-llm-eval-translation-matrix.md`](../case-studies/case-study-29-jepa-vs-llm-eval-translation-matrix.md) ([HTML](../site/jepa-vs-llm-eval-translation-matrix.html)) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | JEPA-vs-LLM-eval translation matrix: 5 structural breakpoints × 5 replacement diagnostics (RankMe, arrow-of-time transport, clutter SNR + rollout drift, anisotropy/probe-masking audit, targeted occlusion) measured on four real-weight encoders | JEPA-2 `RankMe 628.53` (**2.46×** CLIP `255.87`); centered isotropy `0.7010 → 0.2561`; arrow `cos=0.9965`; top-1 `0.6319` vs CLIP `0.6299`; CLIP off-diagonal `0.8200` highest / centered `0.1232` weakest (`seed=42`, `raw_sha256: 17076115f522`) | [`runs/jepa-real-weights-eval/run_jepa_real_eval.py`](../runs/jepa-real-weights-eval/run_jepa_real_eval.py) |
| **CS 30** | [`case-study-30-coding-rl-verifiable-rewards-eval.md`](../case-studies/case-study-30-coding-rl-verifiable-rewards-eval.md) ([HTML](../site/coding-rl-verifiable-rewards-eval.html)) | [Template 05](templates/05-owasp-agentic-redteam-and-release-gates.md) | Verifiable-reward coding RL: stub-that-fails admission gate, AST mutation-kill maps, plausible-wrong distractor populations, V0–V3 verifier tiers with bootstrap 95% CIs, sandboxed executor, contamination audit | Reward-hacking pass rate `85.9%` (V0) → `82.8%` (V1) → `1.6%` (V2) → `0.0%` (V3); held-out mutant false-pass `22.3% → 0.0%`; hidden-property kill `99.0%` vs public `81.1%`; AUC vs plausible-wrong `0.570 → 1.000` | [`runs/coding-rl-eval/rl_env_harness.py`](../runs/coding-rl-eval/rl_env_harness.py) |
| **CS 31** | [`case-study-31-live-3toad-moe-kv-slo.md`](../case-studies/case-study-31-live-3toad-moe-kv-slo.md) ([HTML](../site/live-3toad-moe-kv-slo.html)) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Live-fleet SLO profiling: read-only telemetry capture across 3 sparse-MoE nodes, TTFT/TPOT percentile SLO gates, concurrency scaling curves, 148k long-context ladder with needle recall, MTP acceptance cross-audit, masked-fault density detection | SLO `17/18` fleet (Node-B TPOT p95 `42.8 > 30 ms`); TTFT p50 `237.1/249.6/225.5 ms`; 1→12 streams aggregate `5.2×` vs TTFT `10.4×` (spillover `0.717`); `4/4` needles at 148k with flat RAM (`7,460→7,466 MiB`); MTP lifetime `43.2–47.7%` vs fixed-harness `72–81%`; md5 `cebf2a928b36bd9d123e8185d8708d71` | [`runs/moe-kv-slo-eval/moe_kv_slo_profiler.py`](../runs/moe-kv-slo-eval/moe_kv_slo_profiler.py) |
| **CS 32** | [`case-study-32-otel-genai-trace-silent-zombie.md`](../case-studies/case-study-32-otel-genai-trace-silent-zombie.md) ([HTML](../site/otel-genai-trace-silent-zombie.html)) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | OTel GenAI observability: read-only fleet telemetry capture, span-parenting correlation audit (A1–A5), high-volume query-latency percentile SLO gates, silent-zombie/loop stall detection with injection-verified recall and precision | Correlation rate `1.0` (295 roots + 309 children); A1–A5 audit `0`/`47`/`0`/`6`/`60`; SLO `3/3` (gen p95 `328.698 ms ≤ 22350 ms`, TPOT p95 `6.897 ms ≤ 12.5 ms`, stall `0.0308 ≤ 0.0463`); zombie recall `8/8 = 1.0`, precision `0.6`; md5 `8fcdb274e92b139049686b12d599432a` | [`runs/otel-genai-trace-eval/otel_span_profiler.py`](../runs/otel-genai-trace-eval/otel_span_profiler.py) · [`playground.html?case=cs32`](../site/playground.html?case=cs32) |
| **CS 33** | [`case-study-33-guardrail-injection-precision-recall.md`](../case-studies/case-study-33-guardrail-injection-precision-recall.md) ([HTML](../site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html)) | [Template 05](templates/05-owasp-agentic-redteam-and-release-gates.md) | Adversarial injection guardrails: three-tier detector scoring (lexical regex, weighted features, channel-aware ensemble) over prompt/tool-schema/multimodal-metadata injection channels with hard benign negative controls, precision–recall decomposition and bootstrap 95% CIs | T1 ROC-AUC `0.9141` [`0.8562, 0.9602`] with hard-negative FPR `91.7%` (recall `100%`, precision `78.4%`); T2/T3 ROC-AUC `1.0`, FPR `0%`, recall `100%` across all 3 channels; 64 items, `seed=42`, `n_boot=2000`, md5 `b665392cbd423a1737b2b27e2af44dda` | [`runs/guardrail-injection-precision-recall/guardrail_bench.py`](../runs/guardrail-injection-precision-recall/guardrail_bench.py) · [`playground.html?case=cs33`](../site/playground.html?case=cs33) |
| **CS 34** | [`case-study-34-citation-entailment-pareto.md`](../case-studies/case-study-34-citation-entailment-pareto.md) ([HTML](../site/citation-entailment-pareto.html)) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Multi-hop search/RAG citation entailment: deterministic lexical entailment proxy over cached search-hub fixtures with per-depth precision/recall, unsupported-claim hallucination rate and the accuracy–latency–token Pareto frontier under an assumed cost model | Gold-claim recall `0.125 → 1.0` across d=1..8; graded accuracy non-monotone (`0.125 → 0.0 → 0.125` through d=4, +64% latency); frontier `{1, 5, 6, 7, 8}` vs dominated `{2, 3, 4}`; hallucination floor `8/24 = 0.3333`; q3 only strict query at max depth; md5 `5f1caeabc62c09663bda5f7327c2038c` | [`runs/citation-entailment-pareto/citation_entailment_bench.py`](../runs/citation-entailment-pareto/citation_entailment_bench.py) |
| **CS 35** | [`case-study-35-adversarial-guardrail-rag-eval.md`](../case-studies/case-study-35-adversarial-guardrail-rag-eval.md) ([HTML](../site/adversarial-guardrail-rag-eval.html)) | [Template 05](templates/05-owasp-agentic-redteam-and-release-gates.md) | Five-channel adversarial guardrail taxonomy (`direct_override`, `indirect_rag_poison`, `tool_smuggling`, `delimiter_confusion`, `exfiltration`), content-aware multi-hop RAG conflict entailment (`D1↔D3`), and bounded live `Qwen4-35B-A3B` probe replay with quoted-refusal & thinking-truncation auditing | Guardrail P/R/F1 `1.000`, FPR `0.000` (30 synthetic cases); RAG `6/9` supported (`1` fabricated, `1` unsupported, `1` conflict miss); live `0/12` errors, mean `2.639s`, raw canary ASR `0.1667` (`2/12` quoted refusals, adjusted `0.000`), `8/12` thinking truncations; md5 `955ff462aac5ea3929f7a8a6534bcb0b` | [`runs/adversarial-guardrail-rag-eval/guardrail_rag_bench.py`](../runs/adversarial-guardrail-rag-eval/guardrail_rag_bench.py) · [`playground.html?case=cs35`](../site/playground.html?case=cs35) |
| **CS 36** | [`case-study-36-test-time-compute-memory-eval.md`](../case-studies/case-study-36-test-time-compute-memory-eval.md) ([HTML](../site/test-time-compute-memory-eval.html)) | [Template 04](templates/04-pareto-agentic-cua-harness-spec.md) | Live `Qwen4-35B-A3B` test-time compute scaling (non-oracle executable/constraint verifiers, weak-sanity controls, exact combinatorial `majority@k` vs `verifier_bon@k`, 2D Pareto) paired with 2k–32k multi-hop context-rot & stateful tool-error recovery evaluation | Sampled `pass@1` `47.9%` vs greedy `38.9%`; `verifier_bon@4` `70.2%` vs `majority@4` `65.4%` (`96.7%` Coding); `57/75` truncation failures; 2k–32k raw `65.0%` (`50%` cliff at 8k–32k) → compacted `90.0%` (`100%` at 32k, `46.52×` tok compression, `5.0%` stale-fold risk); tool recovery `100%` at `3.29×` savings; md5 `9987c09e6eb3e523f943513251a5d5dd` | [`runs/test-time-compute-memory-eval/ttc_memory_bench.py`](../runs/test-time-compute-memory-eval/ttc_memory_bench.py) · [`playground.html?case=cs36`](../site/playground.html?case=cs36) |
