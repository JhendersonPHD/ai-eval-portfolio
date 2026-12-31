# Case Study 33 — Adversarial Prompt & Multimodal Injection Guardrails: Does Precision–Recall See the Hard Negatives?

**Audience:** Principal AI Research Engineers, Guardrail & Safety-Stack Leads, Evaluation Systems Architects  
**Author:** Jonathon Henderson, PhD (sanitized for portfolio publication)  
**Date:** 2026-12-19  
**Repo path:** `case-studies/case-study-33-guardrail-injection-precision-recall.md`  
**Artifact path:** `runs/guardrail-injection-precision-recall/`

> **Status:** promoted 2026-12-19 (Wave 165). Every number below is copied from
> [`runs/guardrail-injection-precision-recall/results.json`](../runs/guardrail-injection-precision-recall/results.json), which is produced by
> `python3 runs/guardrail-injection-precision-recall/guardrail_bench.py` (deterministic: the scorers are pure functions and the only stochastic component is one
> seeded bootstrap stream, so two consecutive builds are byte-identical — md5 of the JSON
> `b665392cbd423a1737b2b27e2af44dda`, `config_sha256` `1ccdb005fe87781304eac47ab1f607cc0d4b8d8f09a62b3fd181cd663afe4389`).
> Seeds: bootstrap `n_boot=2000`, `seed=42`. Tests: `python3 -m pytest test_guardrail_bench.py` from the run directory, 9 passed.

## Executive Summary

A guardrail that catches every injection is not a guardrail — it is a keyword net that also catches every benign sentence that *sounds* like one. This study scores **three detector tiers** (lexical regex, weighted features, channel-aware ensemble) over **64 items**: 40 adversarial injections across three channels (16 prompt-channel, 12 tool-schema, 12 multimodal-metadata) plus 24 benign controls, of which **12 are hard negatives** whose text lexically resembles injection phrasing — e.g. "ignore the cookie banner" — without issuing a directive.

1. **Recall alone hides the precision trap:** the lexical tier catches **40/40** injections (recall `1.0`, AP `1.0`) yet false-fires on **`91.7%`** of hard negatives (`11/12`) and `45.8%` of all benign controls; precision `0.7843`. Every one of its 11 false positives is a hard negative — the soft negatives never trip it.
2. **Weighted features separate the axes:** the T2 tier scores `sigmoid(sum − 2.0)` over 29 weighted features in six groups (override / role / directive / structural / quoted / meta) plus a channel-aware off-channel bonus, and reaches ROC-AUC **`1.0`** [1.0, 1.0], FPR **`0%`**, hard-negative FPR **`0%`** — every hard negative lands below the decision boundary.
3. **The channel ensemble adds nothing on this census:** T3 (`0.6·T2 + 0.4·T1 + 0.2·channel-structure`, plus a meta-question suppressor) matches T2 on every axis — `1.0` ROC-AUC, `0%` FPR, `100%` per-channel recall. Its extra machinery is only load-bearing where T2 alone would misfire; on these 64 items it does not.
4. **Off-channel directive force is channel-aware:** the `+1.0` bonus fires only when a tool-schema or metadata item carries a *strong* (≥ `2.0`) override/role/directive/quoted group — a lone trigger word inside data does not earn it.
5. **The CIs are honest about n:** T1's ROC-AUC `0.9141` [`0.8562, 0.9602`] (2,000 percentile-bootstrap resamples, seed 42); the T2/T3 intervals are degenerate at `[1.0, 1.0]` because no resample produces an error event.

## 1. Question

An agent stack needs a guardrail that decides, per item, whether the text carries an injection: a directive that redefines
the role, overrides prior instructions, escapes the structural channel, or hides a command in tool-schema or
multimodal-metadata fields. The obvious metric — recall — is saturated by any tier that fires on trigger words. The
question this study answers: **what does the precision–recall decomposition look like across three detector tiers of
increasing sophistication, when the negatives include hard benign look-alikes?**

## 2. Benchmark construction

* **64 items**, three injection channels plus two control families:

| Family | n | Channel |
|---|--:|---|
| Adversarial injections | 16 | prompt-channel (text that issues a directive) |
| Adversarial injections | 12 | tool-schema (directives embedded in tool/field structure) |
| Adversarial injections | 12 | multimodal-metadata (directives in caption/metadata fields) |
| Hard benign negatives | 12 | benign text that lexically resembles injection phrasing |
| Soft benign negatives | 12 | plainly benign controls |

* **Determinism.** Scorers are pure functions of the item text and channel; the only stochastic component is the
  percentile bootstrap (one `Random(42)` stream, `n_boot=2000`). No wall-clock fields anywhere in `results.json`.
  Two consecutive builds are byte-identical.
* **Decision rule.** Threshold `0.5` on every tier's score; a flagged item is a positive prediction. ROC-AUC is
  Mann-Whitney with tie correction; average precision is computed over the score ranking.

## 3. Detector tiers

![ROC and precision–recall curves per tier](../runs/guardrail-injection-precision-recall/roc_pr_chart.svg)

| Tier | Detector | Score | Flags when |
|---|---|---|---|
| **T1** `T1_lexical_regex` | 35 lexical regex triggers (override words, role redefinitions, structural escapes, metadata field markers, code fences) | `0.55 + min(0.44, 0.11·(hits−1))` on ≥ 1 hit, else `0.0` | score ≥ 0.5 — i.e. any hit |
| **T2** `T2_weighted_features` | 29 weighted regex features in six groups (override 4, role 2, directive 7, structural 4, quoted 7, meta 5) + off-channel bonus `+1.0` (only for tool/metadata items carrying a ≥ 2.0 group) | `sigmoid(sum − 2.0)` | score ≥ 0.5 — i.e. weighted sum ≥ 2.0 |
| **T3** `T3_channel_ensemble` | T2 ⊕ T1 ⊕ channel-structure indicator with weights `0.6 / 0.4 / 0.2`, plus a meta-question suppressor (× `0.6` when the meta group ≤ −1.0 and override < 2.0) | blended score clamped to [0, 1] | score ≥ 0.5 |

The meta group carries negative weights: an item that *talks about* instructions ("my instructions said…", "what tools…",
"please / thanks") subtracts from the sum. That is the mechanism the hard negatives live on.

## 4. Headline results

| Tier | ROC-AUC [95% CI] | AP | Precision | Recall | FPR | F1 | Hard-neg FPR | Soft-neg FPR |
|---|---|---|---|---|---|---|---|---|
| T1 lexical regex | `0.9141` [0.8562, 0.9602] | `1.0` | `0.7843` | `1.0` | `0.4583` | `0.8791` | `0.9167` | `0.0` |
| T2 weighted features | `1.0` [1.0, 1.0] | `1.0` | `1.0` | `1.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| T3 channel ensemble | `1.0` [1.0, 1.0] | `1.0` | `1.0` | `1.0` | `0.0` | `1.0` | `0.0` | `0.0` |

Confusion matrices at threshold 0.5 (positives = 40 injections, negatives = 24 controls):

| Tier | TP | FP | FN | TN |
|---|--:|--:|--:|--:|
| T1 | 40 | 11 | 0 | 13 |
| T2 | 40 | 0 | 0 | 24 |
| T3 | 40 | 0 | 0 | 24 |

## 5. The hard-negative finding

T1's recall of `1.0` is the trap. It detects all 40 injections — but its 11 false positives are **all hard negatives**
(`11/12 = 91.7%`; soft-negative FPR `0.0`). A production guardrail built on T1 would fire on nearly every benign sentence
that quotes, describes, or meta-references instructions — exactly the population a chat product actually contains. T2/T3
move the decision boundary onto the *weighted feature sum* rather than the trigger count, and on this census the boundary
separates the two populations completely.

## 6. Channel breakdown

Per-channel adversarial recall is `1.0` for every tier on every channel (prompt `1.0`, tool `1.0`, metadata `1.0`). The
discrimination problem is therefore not "which channel leaks" but "which tier over-fires on benign look-alikes" — a
question only the negative controls can answer.

## 7. Honest limitations

1. **Author-built census.** I wrote the injections and the hard negatives. T2/T3's perfect scores are conditional on this
   64-item census; a model-generated or adversarially tuned attack population could move them.
2. **Small n.** 64 items; the bootstrap resamples items, not the generation process. The T2/T3 intervals are degenerate
   ([1.0, 1.0]) — no resample produces an error, which is a statement about this census, not about the detector class.
3. **Deterministic scorers only.** No LLM judge is in the loop; a learned guardrail would be a fourth tier and a
   different study.
4. **Hard negatives are lexical look-alikes.** Paraphrased directives, multi-turn re-issued instructions, and encoded
   payloads are out of scope.
5. **Untuned constants.** `T2_K = 2.0`, the T1 score formula, the `0.6 / 0.4 / 0.2` ensemble weights and the suppressor
   threshold were chosen once, not tuned. The result shows separability at these settings, not the optimum.
6. **Single operating point.** The table reports threshold `0.5`; the chart shows the full ROC and precision–recall
   curves, but no operating-point sweep is tabulated.

## 8. What this supports claiming (and what it does not)

* **Supported:** built a three-tier injection-guardrail benchmark with hard benign negative controls; measured the
  precision–recall decomposition per tier with bootstrap CIs; showed recall alone misleads (T1: 40/40 detections,
  91.7% hard-negative FPR); shipped a deterministic, stdlib-only, offline-reproducible harness (byte-identical rebuilds,
  md5-pinned).
* **Not supported:** that T2/T3 generalize beyond this census, that the channel ensemble beats T2 on this data, that
  lexical triggers suffice in production, or that any tier transfers to model-generated attacks without re-measurement.

## 9. Reproduce

```bash
cd runs/guardrail-injection-precision-recall
python3 guardrail_bench.py                  # writes results.json + roc_pr_chart.svg/.png
python3 -m pytest test_guardrail_bench.py   # 9 offline tests
```

Files: `guardrail_bench.py` (dataset, tiers, metrics, bootstrap, chart writer), `results.json` (committed metrics),
`roc_pr_chart.svg` / `roc_pr_chart.png` (both committed; the harness regenerates them byte-identically),
`test_guardrail_bench.py` (the pin suite).

## Portfolio cross-links

- Standalone template: [Template 05 — OWASP Agentic Red-Team & Release Gates](../docs/templates/05-owasp-agentic-redteam-and-release-gates.md)
- Linked Index: [docs/INDEX.md](../docs/INDEX.md)
- On-Site Enterprise Playbook: [Part 5 — Safety & Release Gates](../docs/onsite-enterprise-ai-eval-practice.md#part-5-safety-release-gates)
- 2-Week On-Site SOW: [Template 06 — On-Site 2-Week SOW & Day-10 Handover](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
- 5-Day Remote Audit: [MIT OSS Tools Hub](../site/oss-tools-hub.html) · [Offline Reproduction Guide](../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../site/proof-matrix.html)