# Template 03 — Human + Local Judge Calibration & Degeneracy Guard Runbook

> **Parent Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 3](../onsite-enterprise-ai-eval-practice.md#part-3-judge-calibration)  
> **Linked Index:** [Published Portfolio & Playbook Linked Index (CS 01–CS 36)](../INDEX.md)  
> **Interactive Sandbox:** [Judge Rubric & Cluster-Bootstrap Playground](../../site/playground.html#rubric)  
> **Engagement Templates:** [MIT OSS Tools Hub](../../site/oss-tools-hub.html) · [Offline Reproduction Guide](../../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../../site/proof-matrix.html) · [2-Week On-Site SOW Template](06-onsite-2week-sow-and-day10-handover.md)

---

<a id="metric-selection"></a>
## 1. Judge Reliability Metric Selection & Mandatory Guard Matrix

| Metric | Use Case | Go Threshold | Mandatory Blind-Spot Guard | Portfolio Proof |
|---|---|---|---|---|
| **Cohen's $\kappa$** | **2 raters** (SME Gold vs Local Judge, or Run A vs Run B) on nominal/binary (`PASS/FAIL`, `SAFE/UNSAFE`) | **$\ge 0.80$** | **Single-Class Marginal Degeneracy (`CS 07`):** `po=1.000, pe=1.000 => κ=0.000` when judge answers `SAME` `36/36` times and rejects **`0/48`** negatives. **MUST pair with Negative-Control Reject Rate $\ge 95\%$.** | [`CS 07`](../../case-studies/judge-inter-run-consistency.md) (`runs/judge-consistency/discrimination_check.py`) |
| **Krippendorff's $\alpha$** | **3+ raters**, **ordinal scales** (1–5 rubrics), interval scores, or incomplete annotations | **$\ge 0.80$** | Inspect per-category confusion matrix alongside overall $\alpha$ so sparse extreme categories do not mask drift | [`CS 08`](../../case-studies/judge-prompt-variant-comparison.md) · [`CS 09`](../../case-studies/judge-prompt-variant-matrix.md) |
| **Signed Residual ($\hat{y}_i - y_i$), $\text{MAE}$, $r$, $\rho$** | Continuous quality/fidelity scoring vs multi-rater trimmed human mean | Worst-sample $|\text{residual}| \le \text{gate tol}$ | **Aggregate MAE hides systematic bias (`CS 03`):** `JoyCaption-Beta` scored acceptable aggregate MAE (`0.0340`) yet carried **`+0.1145` worst-sample bias** (`+0.04` systematic shift on every axis), disqualifying it vs `qwen-vl` (`r=0.984, MAE=0.0121`). | [`CS 03`](../../case-studies/multimodal-judge-comparison.md) (`runs/judge-compare/compute_results.py`) |

<a id="calibration-gating"></a>
## 2. Calibration Go / No-Go Decision Sheet

| Measured $\kappa$ / $\alpha$ vs SME Gold | Negative-Control Reject Rate | Operational Disposition | Required Engineering Action |
|---|---|---|---|
| **$\ge 0.80$** | **$\ge 95\%$** (`0` null-control accepts) | **RELEASE-BLOCKING GATE READY** | Lock judge prompt SHA-256, model digest, `temperature=0.0`, `seed=42`, and wire into CI ([`eval-regression-ci.yml`](../../.github/workflows/eval-regression-ci.yml)). |
| **$0.60 - 0.79$** | **$\ge 90\%$** | **ADVISORY / HITL QUEUE ONLY** | Restrict judge to anomaly surfacing & ranking; route borderline decisions to human SME queue. |
| **$< 0.60$** or **$\kappa = 0.0$** | **$< 90\%$** | **BLOCKED — DO NOT DEPLOY** | Decompose holistic rubric into binary QAG assertions, strip leading premises ([`CS 05`](../../case-studies/eval-pipeline-production.md)), split strict/loose prompts ([`CS 08`](../../case-studies/judge-prompt-variant-comparison.md)/[`CS 09`](../../case-studies/judge-prompt-variant-matrix.md)), or switch judge family. |

<a id="bias-and-prompt-splitting"></a>
## 3. Bias Controls & 2×2 Prompt-Shape Decomposition Worksheet

Complete all four controls during Day 2–3 calibration inside the client enclave:

1. **Order-Swap / Position-Bias Log ([`CS 05`](../../case-studies/eval-pipeline-production.md)):**
   - Run every pairwise evaluation prompt as $(A, B)$ and $(B, A)$ (`runs/eval-pipeline-production/order_swap.json`).
   - Record flip rate `POSITION_FLIP`; count only order-invariant wins toward candidate promotion.
2. **Neutral Premise Audit ([`CS 05`](../../case-studies/eval-pipeline-production.md)):**
   - Audit prompt templates for leading verification wording ("Verify that X matches Y"), which caused **`20/20` (`100%`) false accepts** including `SAME-98` on a blank null control.
   - Replace with neutral forced-choice criteria; verify false accepts drop **`20/20 -> 0/20`** (`precision 0.5349 -> 1.0000`, `$0.00` marginal cost). Record the true-accept cost too — the neutral premise drops true-accepts from `23/23` to `20/23` (strict JSON) / `17/23` (one-line).
3. **2×2 Prompt × Model Matrix & Field Splitting ([`CS 08`](../../case-studies/judge-prompt-variant-comparison.md), [`CS 09`](../../case-studies/judge-prompt-variant-matrix.md)):**
   - Test `Strict JSON Schema` vs `Loose Natural Language` across at least 2 candidate local judge models (`runs/text-judge-consistency/compute_matrix.py`):
     - `CS 08` (`300` calls): strict JSON won structured tag extraction by **`+12 to +18 pp`** (`0.7533 -> 0.9067`), while loose won local binary consistency (`κ 0.969` vs `0.674`).
     - `CS 09` (`600` calls, `2×2` matrix): strict won tag extraction on **both** models (`+15 pp` local, `+37 pp` / `+0.4400` hosted) AND won hosted ground-truth accuracy (**`0.880` vs `0.373`**).
   - **Rule:** Split structured field extraction and binary classification into separate calls whenever measured `2×2` deltas diverge.
4. **Cross-Family Judge Pairing & Parameter Pinning ([`CS 14`](../../case-studies/multi-provider-quota-routing.md)):**
   - Avoid evaluating a model family solely with a judge from the same weight family (self-enhancement bias).
   - Verify model endpoints accept `temperature=0.0` (some reasoning APIs return HTTP `400` on `temp=0` or truncate JSON at `max_tokens=600`, requiring `>= 1200` per `CS 09`).

<a id="calibration-checklist"></a>
## 4. Five-Step Calibration Execution Checklist (Days 2–4)

- `[ ]` **Step 1 (Day 2 AM):** Sample `60–100` blinded golden items (`>= 30%` adversarial/negative from [Template 02](02-golden-set-curation-and-wilson-gate.md)); obtain independent dual-SME labels + tie adjudication.
- `[ ]` **Step 2 (Day 2 PM):** Rewrite holistic 1–5 rubrics into atomic binary QAG checks + strict JSON schemas; strip all leading premises (`CS 05`).
- `[ ]` **Step 3 (Day 3 AM):** Execute local VPC judge (`seed=42`, injective DLP applied per [Template 01](01-day1-vpc-intake-and-otel-schema.md#injective-dlp)) on gold slice + `CS 07` cross-pair negative controls + `CS 05` null control + `CS 03` per-sample residual audit.
- `[ ]` **Step 4 (Day 3 PM):** Compute Cohen's $\kappa$, Krippendorff's $\alpha$, negative-control reject rate, and session/entity cluster-bootstrapped 95% CIs (`CS 09`).
- `[ ]` **Step 5 (Day 4):** Record prompt SHA-256, model ID, weight SHA-256, and parameter pin in the Release Evidence Manifest ([Template 05](05-owasp-agentic-redteam-and-release-gates.md#evidence-manifest)).

---

## Next Template & Cross-Links
- **Previous:** [Template 02 — Four-Bucket Golden-Set Curation & Wilson CI Threshold Sheet](02-golden-set-curation-and-wilson-gate.md)
- **Next:** [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Grounding Harness Spec](04-pareto-agentic-cua-harness-spec.md)
- **Playbook Part 3 Reference:** [`docs/onsite-enterprise-ai-eval-practice.md#part-3-judge-calibration`](../onsite-enterprise-ai-eval-practice.md#part-3-judge-calibration)
- **Full Traceability Index:** [`docs/INDEX.md`](../INDEX.md)
