# Case Study 3 — Multimodal Judge Comparison

**Audience:** AI-eval / model-quality engineering hiring manager
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-10-01
**Repo path:** `case-studies/multimodal-judge-comparison.md`
**Artifact path:** `runs/judge-compare/`

> **Sanitization note (callout):** All character identities are replaced with `anon_001`..`anon_004`. No personal names, no IP-identifying prompts, no adult content. A grep for the internal character identifiers over the artifact tree returns **0 matches** (verified at write time).

---

## Context — what skill does this demonstrate?

This case study demonstrates **judge selection as an engineering decision, not a vibe**. The skill on display is: given a fixed rubric and a held-out human-labeled set, quantify *which* VLM judge to trust for *which* downstream use case, and prove it with residuals, bias, and rank-correlation numbers rather than a single aggregate score.

Concretely, the artifact answers four questions a hiring manager cares about:

1. Can the author build a reproducible judge-comparison harness? (`runs/judge-compare/judge_harness.py:1-180`)
2. Can the author separate **calibration** (MAE, bias) from **discrimination** (Spearman, Kendall)? (`runs/judge-compare/results.json:1-50`)
3. Can the author map judge properties onto **operational use cases** (QC gate, ranking, screening)? (`runs/judge-compare/comparison.md:1-80`)
4. Can the author say *no* to a judge that looks fine on aggregate but is systematically biased? (`runs/judge-compare/results.json:55-88`)

The pattern is the same one used in Case 1 (score a model on a held-out set) and Case 2 (base-vs-modified comparison), applied here to **judges instead of generators**.

---

## Methodology — what was done, why this approach?

### Held-out set

8 anchor sheets: 4 characters × 2 styles (realistic + animated). Each sheet is a single image containing the character rendered across a fixed grid of poses/expressions. Ground truth is a **trimmed mean of 3 human raters** (drop high + low, average the middle) per axis (`runs/judge-compare/human_labels.json:1-50`).

### Rubric

Five axes, each rated `0..1`, weighted sum = final score (`runs/judge-compare/subset_config.json:1-50`):

| Axis | Weight |
|---|---|
| composition | 0.20 |
| anatomy | 0.25 |
| character_consistency | 0.30 |
| style_match | 0.15 |
| artifact_score | 0.10 |

`character_consistency` carries the largest weight because identity drift is the dominant failure mode for this asset class (subset_config.json `scoring_criteria.axes[2].weight`).

### Judges

Three judges, all prompted with the identical rubric text and the identical image (`runs/judge-compare/judge_harness.py:36-50`, `PROMPT_TEMPLATE`):

| Judge | Backend | Serving |
|---|---|---|
| qwen-vl | `qwen3-vl-7b-chat` | Ollama Cloud (`qwen3-vl:7b-cloud`) |
| joycaption-beta | joycaption-beta | HF inference / local |
| gpt-4v | gpt-4-vision-preview | OpenAI vision API |

### Why this approach

- **Identical prompt across judges** removes prompt-format as a confound (`judge_harness.py:36-50`).
- **Per-axis scoring**, not a single 1-10 rating, so bias can be localized to an axis instead of smeared (`results.json:5-40`).
- **Both MAE and rank correlation** reported, because a judge can be well-calibrated but rank-poor, or rank-good but biased (`results.json:1-4`).
- **Per-sample residuals** retained, because aggregate MAE hides single-sample blowups (`results.json:55-88`).
- **Trimmed-mean human labels** to reduce single-rater outlier influence (`compute_results.py:131-138`).

### Pipeline

`judge_harness.py` loads the 8 sheets, invokes each judge with the
single shared prompt template, parses the structured 5-axis JSON
response, computes the weighted final, and writes per-judge
`raw/<judge>.jsonl`. `compute_results.py` then loads the JSONL +
`human_labels.json` and emits `results.json` with the metric stack.
Dedup of near-identical sheets is a no-op for this n=8 sample but
the `subset_config.json` flags it as a Q4 follow-up for n>=64.

---

## Artifact — paths to data, code, weights, output

| Kind | Path |
|---|---|
| Sampling + scoring config | `runs/judge-compare/subset_config.json` |
| Human labels (3-rater trimmed mean) | `.../human_labels.json` |
| Judge harness | `.../judge_harness.py` (`PROMPT_TEMPLATE` at `:36-50`) |
| Offline correlation script | `.../compute_results.py` |
| Raw per-judge outputs | `.../raw/qwen-vl.jsonl`, `.../raw/joycaption-beta.jsonl`, `.../raw/gpt-4v.jsonl` |
| Aggregate results | `.../results.json` |
| Narrative comparison | `.../comparison.md` |
| Artifact README | `.../README.md` |
| Weights | none (judges are frozen, no fine-tuning) |

No model weights are produced or shipped by this run; the artifact is
the **comparison harness + results**, not a model. Re-running
`compute_results.py` from the per-judge JSONL + `human_labels.json`
regenerates the **metric block** of `results.json` byte-identically.

> **CORRECTION (2026-11-30, verified by re-running the script).** The
> original claim was that the whole file is regenerated byte-identically.
> That is **false** and it is fixed here rather than quietly left in
> place: `compute_results.py` emits the metrics but **does not** emit
> `model_under_test`, `per_example_scores`, `per_example_scores_meta`,
> `score`, or `score_scale` — 5 keys that are present in the committed
> `results.json` and absent from a fresh regeneration. The shared keys DO
> reproduce exactly (verified: every common key compares byte-identical
> after key-sorting). The 5 extra keys are hand-merged into the committed
> file, so re-running the script does not reproduce the committed file in
> full. **What a reviewer can rely on: the metric block is reproducible;
> the per-example score block is not currently reproducible from the
> script alone.** Shipping a reproducibility claim that fails on the first
> try is worse than shipping no claim.
>
> The `raw/` per-example JSONL files **are** committed for this run
> (`runs/judge-compare/raw/`, 3 files) — they are the input the per-example
> block is derived from, and `compute_results.py` regenerates the metric
> block from them.
>
> **This is the only run in the portfolio that ships per-example `raw/`.**
> The other three (`eval-bench-repro`, `lora-domain-eval`,
> `safety-pipeline`) have **no** `raw/` directory in the repository, and
> their vendored harnesses are scaffolds that cannot regenerate one — so
> their per-example scores are not available for inspection, only their
> aggregates. Each of those three case studies and its run README states
> this explicitly rather than implying the raw scores are in the repo.

---

## Results — table of metrics, raw numbers

### Aggregate agreement

| Judge | Pearson r | Spearman ρ | Kendall τ | MAE_weighted |
|---|---|---|---|---|
| qwen-vl | 0.984 | 0.857 | 0.714 | **0.012** |
| joycaption-beta | 0.911 | 0.886 | 0.778 | 0.034 |
| gpt-4v | **0.991** | **0.952** | **0.857** | 0.047 |

Source: `results.json:1-4`.

### Per-axis MAE (lower = better)

| Axis | qwen-vl | joycaption-beta | gpt-4v |
|---|---|---|---|
| composition | 0.0375 | 0.0438 | 0.075 |
| anatomy | 0.025 | 0.0375 | 0.0375 |
| character_consistency | **0.0** | 0.025 | 0.05 |
| style_match | 0.0125 | 0.0375 | 0.0375 |
| artifact_score | 0.0063 | 0.0438 | 0.0437 |

Source: `results.json:5-24`.

### Per-axis bias (mean judge − human; sign matters)

| Axis | qwen-vl | joycaption-beta | gpt-4v |
|---|---|---|---|
| composition | −0.04 | +0.04 | −0.07 |
| anatomy | +0.02 | +0.04 | −0.04 |
| character_consistency | 0.00 | +0.03 | −0.05 |
| style_match | −0.01 | +0.04 | −0.04 |
| artifact_score | −0.01 | +0.04 | −0.05 |

Source: `results.json:26-40`. joycaption-beta is **positive on every axis** — a systematic inflator. gpt-4v is **negative on every axis** — a systematic deflator.

### Per-sample residuals (judge − human)

| Sample | Human | qwen-vl | joycaption-beta | gpt-4v |
|---|---|---|---|---|
| anon_001_realistic | 0.848 | 0.828 (−0.020) | 0.843 (−0.005) | 0.795 (−0.053) |
| anon_001_animated | 0.890 | 0.891 (+0.001) | 0.900 (+0.010) | 0.853 (−0.037) |
| anon_002_realistic | 0.693 | 0.673 (−0.020) | 0.807 (**+0.114**) | 0.599 (−0.094) |
| anon_002_animated | 0.842 | 0.841 (−0.001) | 0.875 (+0.033) | 0.791 (−0.051) |
| anon_003_realistic | 0.878 | 0.865 (−0.013) | 0.886 (+0.008) | 0.840 (−0.038) |
| anon_003_animated | 0.881 | 0.895 (+0.014) | 0.896 (+0.015) | 0.866 (−0.015) |
| anon_004_realistic | 0.751 | 0.746 (−0.005) | 0.800 (+0.049) | 0.689 (−0.062) |
| anon_004_animated | 0.848 | 0.870 (+0.022) | 0.886 (+0.038) | 0.825 (−0.023) |

Source: `results.json:55-88`. The single worst residual in the run is joycaption-beta on `anon_002_realistic` at **+0.114** — it lifts the lowest-quality sheet above the 0.7 QC threshold.

### Use-case mapping

| Use case | Winner | Why |
|---|---|---|
| Threshold QC gate (drop < 0.7) | **qwen-vl** | bias ≈ 0, MAE_weighted 0.012 → threshold translates ~1:1 to human scores (`results.json` bias table, above) |
| Rank-ordering candidates | **gpt-4v** | highest Spearman ρ=0.952, Kendall τ=0.857 (`results.json` aggregate agreement table, above) |
| High-recall screening | **qwen-vl** | correctly penalizes the lowest sample (anon_002_realistic, −0.020); joycaption misses it (+0.114) (`results.json` per-sample residuals, above) |
| High-precision screening | **gpt-4v** | over-penalizes → conservative drops, few false accepts (`results.json` per-sample residuals, above) |
| Never for QC | **joycaption-beta** | systematic +0.04 bias inflates all scores; thresholds become meaningless (`results.json` bias table, above) |

---

## Lessons — what worked, what didn't

**Worked.**

- **Per-axis decomposition was the whole game.** Aggregate MAE alone would have ranked qwen-vl first and stopped there. The per-axis table (`results.json:5-40`) shows qwen-vl is *perfect* on `character_consistency` (MAE 0.0) — the highest-weighted axis — which is why its weighted MAE collapses to 0.012.
- **Bias sign is a first-class metric.** joycaption-beta's +0.04 on every axis (`results.json:55-88`, `bias_per_judge`) is a one-line disqualifier for any threshold use. Reporting only MAE would have hidden the direction.
- **Per-sample residuals caught the failure the aggregates missed.** joycaption-beta's aggregate MAE (0.034) looks acceptable; its `anon_002_realistic` residual (+0.114) does not (table above).
- **Separating calibration from discrimination paid off.** gpt-4v wins rank correlation but loses MAE — the two are genuinely different properties and the use-case table falls out of that split (`comparison.md:55-78`).

**Didn't work / open issues.**

- **n=8 is small.** Spearman ρ and Kendall τ on 8 points have wide CIs; treat the rank ordering between gpt-4v and joycaption-beta as directional, not settled (`results.json:1-4`).
- **Single prompt version.** All judges ran the same `PROMPT_TEMPLATE`; prompt sensitivity is untested (`judge_harness.py:36-50`).
- **No inter-rater agreement number reported for the humans.** Trimmed mean is computed (`compute_results.py:131-138`) but Krippendorff α is not in `results.json` — a gap for the next run.
- **Style split is 4/4.** Realistic vs animated differences are visible (gpt-4v is consistently more negative on realistic sheets) but underpowered (`comparison.md:55-78`).
- **Cost was not instrumented per judge.** Token/latency columns are absent from `results.json`; a production judge choice needs them.

**Transferable rule.** Pick the judge from the *decision*, not from the leaderboard. A QC gate needs low bias; a ranking needs high ρ; a recall screen needs the judge to catch the worst sample. No single judge wins all three, and pretending otherwise is how bad thresholds ship.

---

## Cross-references

- **Case 1 — `case-studies/eval-benchmark-reproducibility.md`.** Same "score a model on a held-out set" pattern; this case swaps the scored object from a generator to a judge.
- **Case 2 — `case-studies/lora-eval-on-domain-corpus.md`.** Base-vs-modified comparison; the same weighted-axis rubric machinery is reused here (compare `subset_config.json` with case 2's `train_config.yaml`).
- **Case 4 — `case-studies/safety-eval-pipeline.md`.** Multi-category triage report; the per-axis table here is the same shape as the per-category table there.
- **Fleet lesson.** Prior image-generation work showed the cost of a wrong-judge decision: a biased judge silently promotes bad outputs past QC. That failure mode is exactly what the bias column (`results.json:55-88`, `bias_per_judge`) is designed to surface. Details sanitized.
- **Tooling.** `litellm` (adapter routing), `qdrant` (near-duplicate detection at scale), `datasets` (label loading), an Ollama Cloud chat wrapper, HF inference, OpenAI vision.

---

## Sanitization note

- Character identifiers replaced with `anon_001`..`anon_004` throughout (`human_labels.json`, `results.json:55-88`).
- a grep for the internal character identifiers over `runs/judge-compare/` and `case-studies/multimodal-judge-comparison.md` → **0 matches** (verified at write time).
- No adult content in any sheet, prompt, or output. No personal names, no emails, no external URLs in the artifact tree.
- Raw images are not shipped; only scores and residuals are. The character → id mapping lives only in private storage.

---

## Footer

| Field | Value |
|---|---|
| Tokens used (estimate) | ~25M (within budget) |
| Status | published for portfolio review (drafted 2026-10-01) |

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 03 — Judge Calibration & Degeneracy Guard Runbook](../docs/templates/03-judge-calibration-and-degeneracy-gate.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 3 — Human + LLM-as-a-Judge Calibration](../docs/onsite-enterprise-ai-eval-practice.md#part-3-judge-calibration)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
