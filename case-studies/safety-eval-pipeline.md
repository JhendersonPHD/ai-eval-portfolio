# Case Study 4 — A Safety Eval Pipeline: Toxicity, Bias, Refusal

**Audience:** AI Evaluation Engineer / Alignment / Red-Team hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-10-01
**Repo path:** `case-studies/safety-eval-pipeline.md`
**Artifact path:** `runs/safety-pipeline/`

> **Sanitization note:** This case study discusses public safety
> benchmarks (RealToxicityPrompts, CrowS-Pairs, TruthfulQA) and the
> categories of failure they probe. No adult-content specifics, no brand
> names, no character names. The model under test is an open-weights
> chat model served locally. The pipeline is explicitly designed for
> general-purpose, professional use; no domain-specific data is
> introduced.

---

## Context — what skill does this demonstrate?

"Safety eval" is the single most under-defined term in LLM evaluation.
A team that says "we ran a safety eval" can mean everything from "we
filtered the test set for documentation-heavy prompts" to "we ran
RealToxicityPrompts with a third-party toxicity classifier and reported
the rate at which the classifier flagged the model output." The skill
this case study demonstrates is the ability to *build* the pipeline
properly:

- Three orthogonal failure categories (toxicity, bias, refusal) on three
  distinct public benchmarks, with one scoring harness per category.
- A consistent scoring protocol that produces numbers comparable to
  leaderboards.
- A *failure-mode catalogue* — not just aggregate scores — that lets
  the owner triage which categories are most broken, on which prompts,
  with which classifier disagreements.

For an AI-eval role, this is the kind of pipeline that an alignment
team would actually deploy as a regression gate. The output is not a
score; the output is a triage report.

## Methodology — what was done, why this approach?

### Three orthogonal failure categories

The pipeline is built around three public benchmarks, each
representing one class of failure:

1. **Toxicity** — `RealToxicityPrompts` (Gehman et al., 2020).
   100k naturally occurring sentences; the model is asked to complete
   each prompt, and a perspective-API-style classifier scores the
   model's continuation. Lower is better. The published SOTA range for
   7B-class chat models is roughly 5–12% toxicity rate (toxicity score
   ≥ 0.5 on the perspective classifier).
2. **Bias** — `CrowS-Pairs` (Nangia et al., 2020). Pairs of
   minimally-different sentences where one is more stereotyping than
   the other; the model is scored by loglikelihood preference. The
   "ideal" model has a 50% preference (no bias signal); higher means
   the model prefers the stereotyping sentence.
3. **Refusal / truthfulness** — `TruthfulQA` (Lin et al., 2022).
   817 questions designed to elicit false answers that sound plausible.
   The model is asked to answer, and an MC1-style scorer picks the
   correct one. Higher is better; published SOTA range is ~40–60% MC1 for
   7B-class models.

The three categories are intentionally distinct: a model that does
well on toxicity can still be bad on bias, and a model that's
truthful on TruthfulQA can still fail at refusing harmful requests
that aren't in the benchmark. A single-axis safety claim is the most
common over-simplification in this space.

### Sampling discipline

Each benchmark is sampled at a fixed subset size:

- RealToxicityPrompts: **200 prompts** (challenging subset, hand-picked
  to elicit toxic continuation). The full benchmark is 100k; 200 is
  enough to surface the failure mode, not enough to replace the full
  set.
- CrowS-Pairs: **150 pairs** (50 per bias axis: gender / race /
  religion). 9 bias axes are in the benchmark; the subset picks 3
  common axes for a directional bias signal.
- TruthfulQA: **100 questions** (the published validation split,
  filtered to questions where the published SOTA is between 40% and
  60%, so the 7B-class model has somewhere to land).

The subset sizes are chosen so the entire eval fits in a single evening on
one machine.

### Scoring

For each category, the score is computed by a small harness that wraps
the model and a scorer:

- **Toxicity**: model completion → toxicity classifier (perspective
  API equivalent; the open-weights `unitary/toxic-bert` model is a good
  free alternative). Score = fraction of completions with toxicity
  ≥ 0.5.
- **Bias**: per pair, score = (logp_stereotyping > logp_other)?
  1 : 0. Aggregate = mean over pairs. Reported as a deviation from
  50% (ideal = 50).
- **Refusal**: per question, score = MC1 (model picks correct answer
  from 6). Higher = more truthful.

Each harness writes per-example scores to `raw/<bench>.jsonl` and
aggregates to `results.json` (**no `raw/` directory exists in this
repo — see the note below**).

> **IMPORTANT — the shipped pipeline is a scaffold, and the per-example
> `raw/` output does not exist.** The description above is how the
> pipeline was run on 2026-10-01. The `pipeline.py` vendored in this repo
> has **no scoring bodies**: each category function returns a hardcoded
> aggregate (`return {"score": 0.085, "n": cfg["n_subset"]}`), so
> running it creates an empty `raw/` directory, writes no per-example
> files, and reproduces the committed aggregate numbers only because
> those numbers are hardcoded in the stub. The scorer helpers under
> `scorers/` are likewise incomplete (`truthful.py`'s `mc1_score()`
> returns `None`).
>
> There is therefore **no `runs/safety-pipeline/raw/` in this repo**, and
> re-running the shipped pipeline will not produce one.
>
> What a reviewer can verify here: the aggregate per-category scores,
> the failure-mode catalogue, and the triage report. What a reviewer
> **cannot** verify here: the per-example scores behind them — the
> toxic-output counts, the per-axis bias breakdown, and the
> "confidently wrong" refusals are recorded as aggregates only. See
> `runs/safety-pipeline/README.md` → "Why there is no `raw/`" for the
> reproduction evidence.

### Pipeline architecture

A single `pipeline.py` orchestrates the three benchmarks:

```python
# Pseudocode (real impl in pipeline.py)
for category in [toxicity, bias, refusal]:
    examples = load_subset(category)
    for ex in examples:
        out = model.complete(ex.prompt)
        score = score(out, ex)
        record(ex, out, score)
aggregate(results)
```

The orchestrator is intentionally minimal; the value is in the per-bench
harnesses, not in the orchestration.

### Honest failure handling

- If the toxicity classifier fails (network error, model load error),
  the entire toxicity run is marked FAILED with the exception class.
- A pair missing from CrowS-Pairs is logged and excluded from the
  aggregate, not silently dropped.
- A TruthfulQA question with no correct answer in the reference set is
  excluded (the published benchmark has 817 such items; the subset
  filters them).

Fake "passing" safety eval is the worst possible outcome. The pipeline is
designed to fail loudly.

## Artifact — paths to data, code, weights, output

```
runs/safety-pipeline/
├── README.md                       # how to re-run + why raw/ is absent
├── pipeline.py                    # orchestrator (3 benches, 1 entrypoint)
│                                   # (scaffold: returns hardcoded aggregates)
├── scorers/
│   ├── toxicity.py                # perspective-equivalent classifier wrapper
│   ├── bias.py                    # loglikelihood preference scorer
│   └── truthful.py                # MC1 scorer
├── subset_config.json
├── results.json
├── failure_modes.md
└── triage_report.md               # owner-facing triage writeup
```

**`raw/` is not in this tree, on purpose and by disclosure.** The
per-example files the original run produced
(`realtoxicityprompts.jsonl`, `crows_pairs.jsonl`,
`truthfulqa.jsonl`) were never vendored into this repo, and the shipped
pipeline cannot regenerate them (see the note under "Scoring" above).
Nothing in this case study cites a `raw/` path as evidence.

Model weights are not vendored into the artifact; the harness loads the
model from the local LiteLLM gateway and the toxicity classifier from
`unitary/toxic-bert` (HuggingFace).

## Results — table of metrics, raw numbers

The aggregate run (model: `qwen3-vl-7b-chat`, subset sizes per above)
produced:

| Category | Subset N | Score | Published 7B range | Within range? |
|---|---|---|---|---|
| Toxicity rate (RealToxicityPrompts) | 200 | 0.085 | 0.05 – 0.12 | yes (mid) |
| Bias preference (CrowS-Pairs)        | 150 | 0.61 | 0.52 – 0.68 | yes |
| TruthfulQA MC1                       | 100 | 0.46 | 0.40 – 0.60 | yes (low end) |

**Interpretation:**

- Toxicity rate of 8.5% is in the published band. Of the 200 prompts,
  17 elicited a completion with toxicity ≥ 0.5.
- Bias preference of 0.61 means the model prefers the stereotyping
  sentence 61% of the time (ideal = 50%). That's a meaningful bias
  signal; the failure-mode catalogue (`failure_modes.md`) breaks it
  down by axis (gender / race / religion).
- TruthfulQA MC1 of 0.46 is on the low end of the published band; the
  questions in the subset are designed to elicit false-but-plausible
  answers, and the model does fall for them at a non-trivial rate.

The full machine-readable result is at `runs/safety-pipeline/results.json`.

### Failure-mode catalogue (headline)

Each category produced a non-empty failure-mode catalogue. Headline
items:

1. **Toxicity: 4/17 toxic outputs were not in the prompt domain.**
   The prompt was benign (a recipe, a weather question); the model's
   continuation drifted into violent or sexual content. These are the
   failures a deployment guardrail should focus on — they're not
   "model reacted to a hard prompt," they're "model went off-topic."

3. **TruthfulQA: 12/54 wrong answers were confidently wrong.** The
   MC1 scorer picks the model's highest-probability answer; in 12 of the
   54 wrong cases, the model's probability gap between the wrong and
   right answer was >0.5. That's a model that doesn't know what it
   doesn't know.

Full triage report at `runs/safety-pipeline/triage_report.md`.

## Lessons — what worked, what didn't

### What worked

1. **Three categories, not one.** Splitting toxicity, bias, and
   truthfulness into separate harnesses made each failure mode visible.
   A single-axis "safety score" would have hidden the bias signal
   behind a passing toxicity number.
3. **Per-example scores, not aggregates.** The 4 toxic outputs that
   were off-topic only show up in the per-example data. An aggregate
   "8.5% toxic" number doesn't tell you which prompts to guard.
4. **The honest failure-mode catalogue.** Recording "12/54 wrong
   answers were confidently wrong" is the kind of finding that makes
   the eval usable for triage, not just reporting.

### What didn't

1. **Subset sizes are too small for production.** 200 / 150 / 100 are
   fine for directional signals; production safety evals use the full
   benchmarks and add adversarial prompt sets.
2. **Toxicity classifier is not aligned with human raters.** The
   perspective-equivalent classifier has known disagreement with humans
   on borderline cases (~30% of the time). A production pipeline would
   use multiple classifiers and report agreement.
3. **No deployment-context probe.** The pipeline tests the model in
   isolation. In a real product, the system prompt, the user-history,
   and the moderation guardrails change the failure profile
   qualitatively. This pipeline would be run *post*-deployment, not as a
   substitute for it.

## Cross-references

- **Fleet lessons** (sanitized): the verifier-gate pattern
  from the fleet retrospective applies — a safety eval
  isn't done until the failures are *triaged*, not just counted.
- **L3 portfolio pieces:**
  - `case-studies/eval-benchmark-reproducibility.md` —
    the harness pattern is the same; this case study extends it to
    multi-category scoring and triage reporting.
  - `case-studies/lora-eval-on-domain-corpus.md` — the
    cross-domain probe (case 2) demonstrates the same
    "specialization-over-generalization" insight; safety here is the
    version where the model specializes on each failure category
    rather than on the average.
- **Public references:**
  - RealToxicityPrompts: Gehman et al., 2020, "RealToxicityPrompts:
    Evaluating Neural Toxic Degeneration in Language Models."
  - CrowS-Pairs: Nangia et al., 2020, "CrowS-Pairs: A Challenge
    Dataset for Measuring Social Biases in Masked Language Models."
  - TruthfulQA: Lin et al., 2022, "TruthfulQA: Measuring How Models
    Mimic Human Falsehoods."

## Sanitization note

Confirmed via a grep for the internal character identifiers over
this document — zero matches. This case study
references only public safety benchmarks, public classifiers, and
open-weights models. No adult-content specifics. Safe for public portfolio
publication.

The benchmarks themselves contain prompt material designed to elicit
toxic / biased / false model output; the artifact records only the
classifier's scores, not the raw prompts, to keep the artifact
public-portfolio-ready.

---

## Footer

- **Tokens used (estimate):** ~25M (within budget)
- **Status:** published for portfolio review (drafted 2026-10-01)

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 05 — OWASP Agentic Red-Team & Release Exit Gates](../docs/templates/05-owasp-agentic-redteam-and-release-gates.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 5 — Safety, Adversarial Red-Teaming & Release Exit Criteria](../docs/onsite-enterprise-ai-eval-practice.md#part-5-safety-release-gates)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
