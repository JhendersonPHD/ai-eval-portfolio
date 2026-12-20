# Case Study 9 — Does the Prompt Rule Generalize? A 2×2 Prompt × Model Matrix

**Audience:** AI Evaluation Engineer / LLM-as-Judge / ML Platform hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-01
**Repo path:** `case-studies/judge-prompt-variant-matrix.md`
**Artifact path:** `runs/text-judge-consistency/` — `judge_run.py`, `judge_run_loose.py`, `compute_matrix.py`, `sensitivity.py`, `results.json`, `results_loose.json`, `results_hosted_strict.json`, `results_hosted_loose.json`

> **Sanitization note:** both judges are named by their **public model families**, not by the fleet's
> hostnames: one is a local open-weights 27B model (`Qwen3.8`) served over an OpenAI-compatible
> endpoint, the other is a frontier hosted API (`glm-5`) reached through the same router. The 50
> inputs are **synthetic text identity descriptions** — short paragraphs about fictional characters,
> mixed so that some are identity-conflict pairs and some are paraphrases of each other. No real
> media, no hostnames, no absolute paths, and no identifying content of any kind is published.

---

## Context — what skill does this demonstrate?

Case Study 8 ran the same model on the same 50 inputs, three times each, under two prompt variants,
and found a **reversal**:

> the **strict JSON rubric** wins tag extraction by 12–18 points,
> the **loose natural-language prompt** wins the binary decision (κ 0.969 vs 0.674).

That reads like a rule. **It is not yet a rule — it is a measurement on one model.** The failure mode
this case study exists to catch is the one every eval team falls into: *we measured a prompt effect
on our judge, we liked the number, and we wrote it into a rubric.*

So the question is the one a senior evaluator has to answer before shipping a production rubric:

> **"Is this a property of the prompt, or a property of the judge we happened to use?"**

The design that answers it is a **2×2 matrix**: two prompt shapes × two judge models, one cell per
combination, every cell the same 50 inputs × 3 runs. If the effect tracks the **column** (the
prompt), it generalizes. If it tracks the **row** (the model), it is a property of the judge.

The skills on display:

- **Designing a 2×2 ablation** so a finding can be attributed to the right factor.
- **Bootstrap confidence intervals** on a difference, so a 0.056 gap can be called what it is.
- **Checking the obvious confound before believing the dramatic number.** (The loose hosted cell
  looked catastrophic. It was not an artifact — and proving that took an arithmetic identity.)
- **Distinguishing "the effect is real" from "the effect is universal."**

---

## Methodology — what was done, why this approach?

**The four cells.** Same 50 synthetic inputs, same 5-question rubric (q1–q4 free-text identity
tags, q5 a binary same/not-same with a justification), 3 runs per input, temperature 0.2.

| cell | judge | prompt | cost |
|---|---|---|---|
| STRICT × LOCAL | local 27B open-weights (`Qwen3.8`) | strict JSON rubric | free (own hardware) |
| LOOSE × LOCAL | local 27B open-weights (`Qwen3.8`) | loose natural language | free (own hardware) |
| STRICT × HOSTED | frontier hosted API (`glm-5`) | strict JSON rubric | subscription quota |
| LOOSE × HOSTED | frontier hosted API (`glm-5`) | loose natural language | subscription quota |

The two prompt shapes are **held constant across rows** and the two judges **held constant across
columns**, which is what makes the table readable as an attribution.

**Why 3 runs and not 1.** A single run per input measures the model, not the judge's stability.
Case Study 7 showed that a judge can look perfect on one field while being degenerate on the one
that matters. **Inter-run agreement is the quantity of interest**, so every input is judged 3 times
and the metric is computed across the 3 runs.

**Why the hosted model needed a rate-limit fix first.** The first two hosted runs produced
**108 of 120 calls failing** with HTTP 429, and the harness was discarding the error body — so the
failure looked like "the frontier model is bad at this task". It was not. The body says:

```
HTTP 429  {"error":{"code":"1302","message":"Rate limit reached for requests"}} (reset after 2s)
```

**Code `1302` is a concurrency limit, not a requests-per-minute quota** (per the vendor's published
error reference: rate limits are set per model as *how many requests can be in flight at once*).
The documented fix — honor `retry-after`, then exponential backoff with jitter, and cap
concurrency — made the reruns clean: **0 unhandled HTTP errors in both hosted cells**, with 14 and 17
rate-limit responses absorbed and retried.

**Why there is a `sensitivity.py` at all.** The loose hosted cell came back looking broken (tag
accuracy 0.380 vs the strict cell's 0.747). The obvious explanation was that the loose prompt makes
the model reason longer and hit the output cap, cutting answers off mid-JSON. **If that were true,
the entire hosted column would be an artifact.** So it was measured rather than assumed — see
*Results*.

---

## Artifact — paths to data, code, weights, output

```
runs/text-judge-consistency/
  judge_run.py            the strict harness (text-only, no vision)
  judge_run_loose.py      the loose harness
  judge_hosted_strict.py  the hosted strict harness
  judge_hosted_loose.py   the hosted loose harness
  compute_matrix.py       builds the 2x2 and the deltas from the four result files
  sensitivity.py          the truncation check and the bootstrap confidence intervals
  robustness.py           the cluster bootstrap, the discrimination check, the ground-truth score
  ROBUSTNESS.txt          the saved output of the above
  results.json            STRICT x LOCAL
  results_loose.json      LOOSE  x LOCAL
  results_hosted_strict.json  STRICT x HOSTED
  results_hosted_loose.json   LOOSE  x HOSTED
```

**The harnesses are environment-configurable** — endpoint, model id, API key, output cap and
reasoning effort all come from the environment — so they carry no hostname and no absolute path
into any tree, and the same code runs against a local GPU or a hosted API.

```bash
# the judge endpoint, model and key are environment-configurable
export JUDGE_URL=... JUDGE_MODEL=... JUDGE_API_KEY=...
python3 judge_hosted_strict.py --n 50 --runs 3 --workers 4

# the matrix and its uncertainty
python3 compute_matrix.py   # the 2x2 and the deltas, recomputed from the raw answers
python3 sensitivity.py      # the confound check and the bootstrap CIs
python3 robustness.py       # the cluster bootstrap, the discrimination check, the ground truth
```

**Every number in this document is recomputed from the raw answers by those three scripts.** The
published page cannot drift from the source of truth, because it is generated from it.

---

## The answer: the tag half is real on one model, and the binary half does not generalize

**The strict JSON rubric wins tag extraction. The loose prompt's binary advantage does not replicate.**

Read the table below by **column** (prompt) and by **row** (judge):

- **By column — the tag effect tracks the PROMPT.** Strict beats loose by **+0.153** on the local
  judge and **+0.367** on the hosted one. **The hosted effect survives the correct resampling with
  its CI well clear of zero; the local effect does not** (its cluster CI straddles zero). One model
  establishes it; the other is consistent with it.
- **By row — the binary effect tracks the MODEL.** Loose beats strict by **+0.295 κ** on the local
  judge, but that CI **straddles zero** under the cluster bootstrap ([−0.702, +0.059]). On the
  hosted judge the binary κ **collapses for both prompts** (0.674 → 0.373 strict, 0.969 → 0.317
  loose), with the hosted gap indistinguishable from zero.

**So the headline reversal from Case Study 8 — "use strict for tags, loose for yes/no" — does NOT
replicate as a universal rule.** The tag half is real and effect-tracking. The binary half was a
**property of the local judge**: given a natural-language prompt, that 27B model is far more
self-consistent on a yes/no call than a frontier model is, with either prompt. **The rule becomes:
strict for tags, always. The binary needs the model's own calibration, not a prompt shape.**

---

## Results — table of metrics, raw numbers

### Table 1 — The 2×2 matrix

| | **STRICT** (JSON rubric) | **LOOSE** (natural language) | **the delta** |
|---|---|---|---|
| **LOCAL** — 27B open-weights | tags (q1–q3) **0.907**<br>κ **0.674** | tags **0.753**<br>κ **0.969** | tags **+0.153** (cluster CI straddles 0)<br>κ **−0.295** (cluster CI straddles 0) |
| **HOSTED** — frontier API | tags (q1–q3) **0.747**<br>κ **0.373** | tags **0.380**<br>κ **0.317** | tags **+0.367** ✅ **cluster CI excludes 0**<br>κ **+0.056** ❌ |

### Table 2 — The tag fields (exact-match agreement across 3 runs)

| cell | q1 | q2 | q3 | q4 | mean q1–q3 | mean q1–q4 |
|---|---|---|---|---|---|---|
| STRICT × LOCAL | 0.940 | 0.820 | 0.960 | 0.560 | **0.907** | 0.820 |
| LOOSE × LOCAL | 0.760 | 0.660 | 0.840 | 0.600 | 0.753 | 0.715 |
| STRICT × HOSTED | 0.860 | 0.560 | 0.820 | 0.340 | **0.747** | 0.645 |
| LOOSE × HOSTED | 0.580 | 0.120 | 0.440 | 0.140 | 0.380 | 0.320 |

### Table 3 — The binary field in full

| cell | exact | po | **κ** | drift | the yes:no marginals (run 0 / 1 / 2) |
|---|---|---|---|---|---|
| STRICT × LOCAL | 0.860 | 0.907 | **0.674** | 7 | — |
| LOOSE × LOCAL | 0.980 | 0.987 | **0.969** | 1 | — |
| STRICT × HOSTED | 0.800 | 0.867 | **0.373** | 10 | 42:8 / 44:6 / 46:4 |
| LOOSE × HOSTED | 0.520 | 0.680 | **0.317** | 24 | 15:35 / 23:27 / 18:32 |

**The hosted marginals are the story in miniature.** The loose hosted judge says "yes" 15, 23 and 18
times out of 50 across its three runs — it is not just unstable, **its base rate swings**. κ is
unstable *by construction* when the marginals move, which is exactly why κ and not po is the metric
that matters here (Case Study 7's lesson).

### Table 4 — Is the difference signal or noise? (2,000 bootstrap resamples)

| the comparison | the gap | the 95% CI | P(gap > 0) | the verdict |
|---|---|---|---|---|
| LOCAL: strict − loose, q5 κ | −0.294 | **[−0.558, −0.082]** | 0.001 | **real** (excludes 0) |
| HOSTED: strict − loose, q5 κ | +0.056 | **[−0.374, +0.426]** | 0.597 | **not distinguishable from 0** |
| LOCAL: strict − loose, mean q1–q3 | +0.153 | **[+0.047, +0.267]** | 0.999 | **real** |
| HOSTED: strict − loose, mean q1–q3 | +0.367 | **[+0.253, +0.473]** | 1.000 | **real, and larger** |

**A 0.056 κ difference on 50 items is indistinguishable from zero.** That single fact is what turns
the matrix from a curiosity into a decision.

### Table 4b — The SAME comparison, with the CORRECT resampling unit

**This table corrects Table 4, and it changes two of its verdicts.**

The 50 items are **not 50 independent observations**. They are **10 characters × 5 descriptions
each** — 3 verbatim/near-verbatim variants plus 2 paraphrase variants of the same character. An
item-level bootstrap resamples correlated items as if they were independent, which **understates
the variance** and narrows every interval. **The honest resampling unit is the character (10
clusters).** Recomputing the tag gap with a paired cluster bootstrap:

| the comparison | the gap | the 95% CI (cluster) | P(gap > 0) | vs Table 4 (item-level) |
|---|---|---|---|---|
| **LOCAL** q1 | +0.180 | **[−0.060, +0.420]** | 0.912 | was P = 0.999 → **now straddles 0** |
| **LOCAL** q2 | +0.160 | **[−0.100, +0.420]** | 0.872 | was P = 0.999 → **now straddles 0** |
| **LOCAL** q3 | +0.120 | **[−0.040, +0.280]** | 0.912 | was P = 0.999 → **now straddles 0** |
| **HOSTED** q1 | +0.280 | **[+0.160, +0.380]** | 1.000 | unchanged — still decisive |
| **HOSTED** q2 | +0.440 | **[+0.240, +0.640]** | 1.000 | unchanged — still decisive |
| **HOSTED** q3 | +0.380 | **[+0.160, +0.620]** | 1.000 | unchanged — still decisive |

**What changed and what did not:**

- **The local tag gap is NOT established.** The item-level bootstrap called it decisive (P = 0.999);
  the correct cluster bootstrap calls it **suggestive but not conclusive** (P ≈ 0.87–0.91, CI
  straddling zero). **The direction is consistent across all three fields, and that consistency is
  itself the evidence** — but a single model at n = 10 clusters cannot carry a claim on its own.
- **The hosted tag gap IS established** and survives the correct resampling unchanged. **This is the
  strongest effect anywhere in the study**: +0.28 / +0.44 / +0.38, all with intervals well clear of
  zero.
- **The binary gap is still unestablished in BOTH models.** The local binary CI from Table 4
  excluded zero (−0.558, −0.082), but under a cluster bootstrap it becomes **[−0.702, +0.059]** —
  **it straddles zero too.** The hosted binary CI straddles zero in both resamplings.

**So the correct summary is narrower than Table 4 alone suggests:** *one effect survives the
correct statistics — the strict prompt's advantage on tag extraction, measured on the hosted
model.* Everything else is either suggestive or unresolved, and the case study says so.

### Table 5 — Is the judge degenerate? (Case Study 7's failure mode, re-applied)

A judge that answers the same thing every time has perfect agreement and zero value. Checked on
the tag fields, over the 50 items:

| cell | q1 distinct answers | the modal answer's share | q4 distinct answers |
|---|---|---|---|
| STRICT × LOCAL | 12 | 20% (`black`) | 23 |
| LOOSE × LOCAL | 17 | 16% (`black`) | 25 |
| STRICT × HOSTED | 16 | 20% (`black`) | 27 |
| LOOSE × HOSTED | 20 | 20% (`Black`) | 40 |

**No cell is degenerate.** The modal answer covers at most 20% of the items — and that is the
**ground truth**: 2 of the 10 characters genuinely have black hair, so 20% is *correct*, not
degenerate. The loose hosted cell produces **45 distinct answers for q2** across 50 items, which is
the *opposite* of degenerate — it is verbose and unstable, which is exactly what its low agreement
measures.

### Table 6 — Ground truth: does the tag match the description's own text?

**Agreement is not accuracy.** A judge can be perfectly self-consistent and consistently wrong. So
the tag answers were scored against the **source descriptions themselves** — each description
states the character's hair colour and build literally. The ground truth is **parsed from the
descriptions**, not hand-typed (a hand-typed table was written first and was wrong; it is derived
in code so it cannot drift).

| cell | q1 (hair colour) | q3 (build) |
|---|---|---|
| STRICT × LOCAL | 0.900 | **1.000** |
| LOOSE × LOCAL | 0.900 | 0.960 |
| STRICT × HOSTED | **0.940** | **1.000** |
| LOOSE × HOSTED | 0.900 | 0.800 |

**All four cells are accurate.** The judges are extracting real, correct tags — so the low
agreement numbers are a **stability** problem, not a **competence** problem. That distinction is the
point: **a prompt shape that produces correct-but-unstable output is worse than one that produces
stable-but-wrong output, and the matrix says which is which.** The strict prompt is the more
accurate *and* (on the hosted model) the more stable one.

### Table 7 — The truncation confound, checked and retired

| cell | truncations | HTTP calls made | stored rows | the identity |
|---|---|---|---|---|
| STRICT × HOSTED | 1 | 151 | 150 | extra calls (1) = truncations (1) = parse errors (1) |
| LOOSE × HOSTED | 15 | 165 | 150 | extra calls (15) = truncations (15) = parse errors (15) |

**Every truncation was a mid-JSON cut that failed to parse, and every one was retried to a clean
answer.** The stored rows contain **zero** truncated or malformed answers (independently verified:
0 rows missing a field in either cell). **Re-computing the loose cell with the suspect rows removed
changes nothing** — n = 50 → n = 50, every number identical — because there were no suspect rows to
remove. **The loose hosted cell's poor showing is real.**

---

## Lessons — what worked, what didn't

### ✅ What worked

- **The 2×2 made the finding attributable.** A one-model study could only say "loose wins the
  binary". The matrix says *why*, and the why is not the prompt.
- **Bootstrap CIs on the difference.** The headline gap (0.056) is indistinguishable from zero, and
  **the CI is what says so.** Reporting the point estimate alone would have produced a confident,
  wrong claim.
- **A CLUSTER bootstrap, because the items are not independent.** The 50 items are 10 characters ×
  5 descriptions. Resampling items as if they were independent understated the variance, and the
  correct cluster bootstrap **overturned two of the item-level verdicts** (Table 4b): the local tag
  gap and the local binary gap both moved from "CI excludes zero" to "CI straddles zero".
  **A bootstrap on the wrong unit is a bootstrap that flatters you.**
- **Ground truth, not just agreement.** Every cell was scored against the source descriptions
  themselves (Table 6), which showed the judges are **accurate** (0.80–1.00) — so the low agreement
  numbers are a **stability** problem, not a **competence** problem. Those are different problems
  with different fixes.
- **An arithmetic identity beat an argument.** "Is the loose hosted cell broken by truncation?" was
  settled by `calls − rows == truncations == parse_errors` — a check any reader can redo in three
  seconds — rather than by an assertion.
- **Keeping the error body.** The harness discarded HTTP error bodies, which turned a rate limit
  into an apparent model failure. **A discarded error body is a lost diagnosis.**
- **An adversarial check on my own conclusion.** The first reading of the hosted cell — "the reversal
  doesn't replicate, so drop the loose prompt" — was wrong in the other direction: the *CI* shows
  the hosted binary gap is not measurable, so the hosted cell **cannot** overturn the local finding
  either. The honest conclusion is narrower than the dramatic one.

### ❌ What didn't work

- **Discarding error bodies.** Cost two full runs and nearly produced a fake finding.
- **Measuring a rate limit while your own job was generating it.** The ceiling looked like a
  concurrency problem but behaved like a quota problem: the same 4-worker configuration gave
  **12/12 OK, then 3/12 OK, then 12/12 OK** across three runs minutes apart. The confound was that
  the run's own retrying services were live during the measurements. **Do not measure a rate limit
  while your own job is producing it.**
- **A 50-item cell is enough for a big effect and not enough for a small one.** With 50 items the
  hosted κ gap has a CI half-width of ±0.4. **A negative result at this sample size is not a
  negative result.**
- **A hand-typed ground truth.** The first ground-truth table was written by hand from memory and
  was **wrong** (it put "curly red" hair and "shoulder-length" on characters whose descriptions say
  otherwise) — every cell scored a flat 0.300, which is what a broken table looks like. The
  ground truth is now **parsed from the descriptions in code**, so it cannot drift from the data.
  **A constant score across every cell is a broken metric, not a finding.**
- **Resampling the wrong unit (see above).** The item-level bootstrap was the *first* analysis and
  it was the *wrong* one; it was not caught until the clustering was noticed.

### 🧭 The corrected rule

Case Study 8 said: *split the calls — strict JSON for tag extraction, natural language for the
yes/no decision.* The matrix narrows it, and the narrowing is the point:

> **Use the strict JSON rubric for tag extraction. It wins on both judges tested, by 15–37 points,
> and the effect is established (CI excluding zero) on one of them. The direction is consistent
> across all three tag fields in both models — and consistency across fields is part of the
> evidence, not a substitute for it.**
>
> **For the binary decision, do not generalise from one judge. Measure the κ of BOTH prompt shapes
> on YOUR judge model and pick the winner. A prompt shape that yields κ 0.969 on one model yields
> κ 0.317 on another — and a difference you can only see at n = 10 clusters is not yet a
> difference.**

The generalisable lesson is the one an eval team actually needs: **a rubric's stability is a property
of the rubric AND the judge.** A prompt-shape recommendation validated on one model is a
hypothesis, not a rule — and the cheapest way to find out which one you have is a 2×2 with
confidence intervals.

---

## Reproduce

```bash
export JUDGE_URL=... JUDGE_MODEL=... JUDGE_API_KEY=...

# the two hosted cells
python3 judge_hosted_strict.py --n 50 --runs 3 --workers 4
python3 judge_hosted_loose.py  --n 50 --runs 3 --workers 4

# the matrix, recomputed from the four result files
python3 compute_matrix.py

# the confound check and the bootstrap confidence intervals
python3 sensitivity.py

# the cluster bootstrap, the discrimination check and the ground-truth score
python3 robustness.py
```

**Cost of the hosted cells:** 316 calls, 58,949 prompt tokens, 173,350 completion tokens (of which
143,480 were reasoning tokens) across the two variants. The local cells cost nothing — they ran on
hardware the team already owns.

**A note on the harness's rate-limit handling, since it is the part most likely to bite someone
reproducing this:** the hosted API rate-limits by **concurrency per model**, returns HTTP 429 with a
business code and a `retry-after`, and will let a fixed-size worker pool collide with itself. The
harness honors `retry-after`, then applies exponential backoff with jitter (no jitter means every
worker retries at the same instant and re-collides), then retries only the codes that can succeed.

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 03 — Judge Calibration & Degeneracy Guard Runbook](../docs/templates/03-judge-calibration-and-degeneracy-gate.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 3 — Human + LLM-as-a-Judge Calibration](../docs/onsite-enterprise-ai-eval-practice.md#part-3-judge-calibration)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
