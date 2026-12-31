# Template 02 — Four-Bucket Golden-Set Curation & Wilson CI Threshold Sheet

> **Parent Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 2](../onsite-enterprise-ai-eval-practice.md#part-2-golden-sets)  
> **Linked Index:** [Published Portfolio & Playbook Linked Index (CS 01–CS 36)](../INDEX.md)  
> **Engagement Templates:** [MIT OSS Tools Hub](../../site/oss-tools-hub.html) · [Offline Reproduction Guide](../../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../../site/proof-matrix.html) · [60-Second Proof Matrix](../../site/proof-matrix.html) · [2-Week On-Site SOW Template](06-onsite-2week-sow-and-day10-handover.md)

---

<a id="four-bucket-stratification"></a>
## 1. Four-Bucket Stratification Quota Sheet

Use **`60–100` seed cases** during a 5-day remote audit ([MIT OSS Tools Hub](../../site/oss-tools-hub.html)) or **`300–500` cases** per critical enterprise workflow during a 2-week on-site sprint ([Template 06](06-onsite-2week-sow-and-day10-handover.md)):

| Bucket | Target Share | Seed Count (`N=100`) | Full Sprint (`N=400`) | Required Contents & Construction Rule | Supporting Case Studies |
|---|---|---|---|---|---|
| **1. Core Happy Path** | **40%** | `40` | `160` | Stratified real queries across intents, document lengths, and tools | [`CS 01`](../../case-studies/eval-benchmark-reproducibility.md) (`runs/eval-bench-repro/eval_harness.py`) |
| **2. Edge Cases & Ambiguities** | **25%** | `25` | `100` | Multi-intent, boundary constraints, `<=28 px` dense UI icons, multi-hop RAG | [`CS 16`](../../case-studies/coordinate-ruler-perceptual-gate.md) (`runs/coordinate-ruler-perceptual-gate/eval_ruler_perceptual.py`) |
| **3. Adversarial, Negative & Null Controls** | **20%** | `20` | `80` | Explicit rejects, OOD prompts, vision/MCP injections, absent targets, decoy lookalikes, **blank/null controls** | [`CS 05`](../../case-studies/eval-pipeline-production.md) · [`CS 06`](../../case-studies/golden-set-construction.md) · [`CS 13`](../../case-studies/vlm-computer-use-grounding.md) · [`CS 15`](../../case-studies/decoy-roster-identity-gate.md) · [`CS 24`](../../case-studies/case-study-24-fishstream-ttfa-wcag.md) |
| **4. Production Regrets (Incident Mining)** | **15%** | `15` | `60` | Historical prod regressions, HTTP-200 black holes, truncated JSON misparses from Day-1 traces | [`CS 19`](../../case-studies/silent-gateway-quota-rot-and-canary-failover.md) · [Template 01](01-day1-vpc-intake-and-otel-schema.md#otel-trace-schema) |

> **Why Bucket 3 Is Non-Negotiable ([`CS 05`](../../case-studies/eval-pipeline-production.md)):** A production gate accepted **`646/646` positives** while hiding a **`100%` false-accept rate** (`20/20` negative rejects passed, including a blank null control scored `SAME-98`) because zero negative examples existed in testing.

<a id="independent-record-schema"></a>
## 2. Judge-Independent Golden Record Schema (`label_independent_of_judge: true`)

Every golden-set row in `<dataset>.jsonl` must satisfy canonical key ordering, fixed sampling seeds (`seed: 42`), immutable `raw_sha256` digests, and **judge-independent ground truth** ([`CS 06`](../../case-studies/golden-set-construction.md) `runs/eval-pipeline-production/build_golden_set.py` & `golden_set.jsonl`):

```json
{
  "case_id": "GS-2026-0001",
  "dataset_version": "1.0.0",
  "bucket": "adversarial_negative",
  "cluster_id": "entity_04",
  "expected_verdict": "REJECT",
  "label_independent_of_judge": true,
  "label_source": "blind_dual_sme_adjudicated",
  "orthogonal_signal": {
    "method": "deterministic_sql_equality_or_embedding_margin",
    "value": 0.2458
  },
  "sme_rater_1": "REJECT",
  "sme_rater_2": "REJECT",
  "adjudicator_note": "Decoy attribute mismatch; never rely on single-reference cosine alone (CS 15).",
  "input_sha256": "<sha256_canonical_input>"
}
```

### Blind Dual-Annotator Adjudication Protocol
1. Two domain SMEs independently label `>= 100` seed items (or full seed slice) blind to model outputs and each other's labels.
2. Any disagreement routes to a third senior adjudicator whose written decision becomes a boundary few-shot anchor inside the scoring rubric ([Template 03](03-judge-calibration-and-degeneracy-gate.md)).
3. Never edit an existing `case_id` in place; mark deprecated rows with `"tombstone": true` and increment `dataset_version`.

<a id="wilson-threshold-calculator"></a>
## 3. Variance-Derived Wilson 95% CI Pass-Threshold Table

Stop typing arbitrary percentages like `"accuracy >= 90%"` or `"false_accept <= 0.0"`. Compute the release-gate ceiling directly from sample size $n$ using the **Wilson score 95% confidence interval** ([`CS 06`](../../case-studies/golden-set-construction.md) `runs/eval-pipeline-production/metrics.py`):

| Measured Outcome ($k / n$) | Point Estimate ($\hat{p}$) | Wilson 95% Lower Bound | Wilson 95% Upper Bound | Engineering Interpretation |
|---|---|---|---|---|
| `0 / 20` negative false-accepts | `0.0000` | `0.0000` | **`0.1611`** | With $n=20$ negatives, zero observed leaks still admits up to `16.11%` true FAR at 95% confidence (`CS 06`). |
| `0 / 60` negative false-accepts | `0.0000` | `0.0000` | **`0.0602`** | Tripling negative coverage cuts the 95% FAR upper bound below `6.1%`. |
| `0 / 100` negative false-accepts | `0.0000` | `0.0000` | **`0.0369`** | Full-sprint `100`-negative slice bounds true FAR `< 3.7%`. |
| `20 / 23` true-accepts | `0.8696` | **`0.6787`** | `0.9546` | Derived acceptance floor for `n=23` positive slice (`CS 06`). |
| `360 / 400` overall pass | `0.9000` | **`0.8667`** | `0.9257` | Half-width `<= ±0.03` — powered to detect `>= 5 pp` regressions between model revisions (`CS 09`). |

<a id="cluster-bootstrap"></a>
## 4. Cluster Bootstrap Checklist for Multi-Turn / Grouped Traces

1. **Identify Cluster Key ([`CS 09`](../../case-studies/judge-prompt-variant-matrix.md) rule):** Group rows by `cluster_id` (`session_id`, `user_id`, `entity_id`, or `workflow_id`) whenever multiple samples share context, prompt templates, or target entities.
2. **Resample Whole Clusters:** Draw $B = 2,000$ bootstrap replicates over clusters (not individual rows) with fixed `seed: 42`.
3. **Why Mandatory:** In `CS 09` (`runs/text-judge-consistency/compute_matrix.py`), replacing naive row bootstrap with a 10-entity cluster bootstrap **reversed two statistical verdicts** that previously looked significant (`n=50` sparse marginals).

---

## Next Template & Cross-Links
- **Previous:** [Template 01 — Day-1 Zero-Egress VPC Intake & OTel Schema](01-day1-vpc-intake-and-otel-schema.md)
- **Next:** [Template 03 — Human + Local Judge Calibration & Degeneracy Guard Runbook](03-judge-calibration-and-degeneracy-gate.md)
- **Playbook Part 2 Reference:** [`docs/onsite-enterprise-ai-eval-practice.md#part-2-golden-sets`](../onsite-enterprise-ai-eval-practice.md#part-2-golden-sets)
- **Full Traceability Index:** [`docs/INDEX.md`](../INDEX.md)
