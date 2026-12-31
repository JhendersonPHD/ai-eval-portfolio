# Case Study 8 — Strict vs Loose: What Kind of Judge Prompt Actually Makes a Stable Judgment?

**Audience:** AI Evaluation Engineer / LLM-as-Judge / ML Platform hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-01
**Repo path:** `case-studies/judge-prompt-variant-comparison.md`
**Artifact path:** `runs/text-judge-consistency/` — `judge_run.py`, `judge_run_loose.py`, `results.json`, `results_loose.json`, `REPORT.md`, `DEEPENING.md`, `HIRING-MANAGER-WRITEUP.md`

> **Sanitization note:** the judge is a local open-weights model (`Qwen3.8`, served over an
> OpenAI-compatible endpoint). The 50 inputs are **synthetic text identity descriptions** — short
> paragraphs about fictional characters, mixed so that some are identity-conflict pairs and some are
> paraphrases of each other. No real media, no hostnames, no absolute paths, and no identifying
> content of any kind is published.

---

## Context — what skill does this demonstrate?

Case Study 7 measured one judge, one prompt, and found the free-text fields unreliable. The
obvious follow-up is the question every eval team actually has to answer:

> **"I can pick a judge. But what should I write in the prompt?"**

Choosing a prompt is usually a matter of taste, and the failure mode is to pick one, see a number,
and move on. This study runs the **same model on the same 50 inputs, three times each, under two
prompt variants** — and the two variants disagree about *which fields to trust*, by margins that
would flip a production decision.

The skills on display:

- **Designing a controlled comparison.** Same model, same data, same seed policy, same parser —
  one variable changed.
- **Reading a rubric effect rather than a model effect**, and not attributing a stability problem to
  the model when the prompt is the cause.
- **Producing an actionable rule**, not a ranking.
- **Distinguishing "the prompt shape caused this" from "the input caused this."**

---

## Methodology — what was done, why this approach?

| Component | Detail |
|-----------|--------|
| Judge | `Qwen3.8` — a local open-weights model on an OpenAI-compatible endpoint |
| Inputs | **50 synthetic text identity descriptions** — deterministic, no real media, no real people |
| Runs per input | 3 (so "stable" means *all three* runs agree, not that one pair did) |
| Judge calls | **300** (50 inputs × 3 runs × 2 prompt variants) |
| Variant A — **STRICT** | A structured JSON rubric with canonical keys (`hair_color`, `hair_length`, `build`, `skin_and_marks`) and one phrase per tag |
| Variant B — **LOOSE** | The same questions as natural language ("tell me about their hair"), no schema, free-form prose |
| Parser | Identical for both variants — only the prompt differs |

**Why synthetic text descriptions.** A text-only counterpart to the vision study isolates the
variable that matters: the judge is the same, the data is the same, and only the *prompt shape*
changes. It also means the study is **reproducible with no media at all** — anyone can run it.

**Why three runs and a both-variants design.** One run per input measures nothing about stability.
Three runs measure it properly, and running both variants on the same items turns the result into a
comparison rather than a single data point.

---

## Artifact — paths to data, code, weights, output

| File | Bytes | Purpose |
|------|------:|---------|
| `runs/text-judge-consistency/judge_run.py` | ~16.6 KB | The STRICT-rubric harness: input generation, the call, the parser, the aggregation |
| `runs/text-judge-consistency/judge_run_loose.py` | ~16.8 KB | The LOOSE-rubric harness — identical except the prompt and the output file |
| `runs/text-judge-consistency/results.json` | ~51.8 KB | The strict run: per-question metrics **and all 150 raw answers** |
| `runs/text-judge-consistency/results_loose.json` | ~52.5 KB | The loose run, same shape |
| `runs/text-judge-consistency/REPORT.md` | ~3.8 KB | The run report |
| `runs/text-judge-consistency/DEEPENING.md` | ~3.2 KB | The comparison writeup and the production rule it produced |
| `runs/text-judge-consistency/HIRING-MANAGER-WRITEUP.md` | ~1.8 KB | The 270-word version written for an interview |

Every figure below is recomputed from the two `results.json` files — **all 10 match the reported
values exactly** (verified independently from the 150 raw answers per variant).

---

## Results — table of metrics, raw numbers

### Table 1 — The comparison row

`exact_match_3runs_rate` = the share of the 50 inputs where **all three runs returned the same
answer**. `drift` = the inputs where the runs disagreed.

| Question | Field | STRICT | LOOSE | Δ (loose − strict) | drift strict / loose |
|---------:|-------|-------:|------:|------------------:|--------------------:|
| q1 | hair_color | **0.94** | 0.76 | **−0.18** | 3 / 12 |
| q2 | hair_length | **0.82** | 0.66 | **−0.16** | 9 / 17 |
| q3 | build | **0.96** | 0.84 | **−0.12** | 2 / 8 |
| q4 | skin_and_marks | 0.56 | **0.60** | +0.04 | 22 / 20 |
| q5 | same-identity (binary) | 0.86 | **0.98** | **+0.12** | 7 / 1 |

### Table 2 — The binary field in full

| | STRICT | LOOSE |
|---|---|---|
| 3-run exact match | 0.86 | **0.98** |
| observed agreement (`po`, over all run-pairs) | 0.907 | **0.987** |
| Cohen's kappa | 0.674 | **0.969** |
| drift inputs | 7 | **1** |

### Table 3 — Jaccard between two runs (how close the wording is)

| Question | STRICT | LOOSE |
|---|---:|---:|
| q1 | 0.990 | 0.933 |
| q2 | 0.944 | 0.884 |
| q3 | 0.987 | 0.955 |
| q4 | 0.916 | 0.859 |

---

## Lessons — what worked, what didn't

**1. The prompt shape changes *which fields you can trust* — by 12 to 18 points.**
On tag extraction the strict rubric wins on q1, q2 and q3 (0.94 / 0.82 / 0.96 against
0.76 / 0.66 / 0.84). The structured keys and the one-phrase-per-tag instruction keep the judge on
schema. When the rubric reads as a free-form ask, the model adds adjectives and drifts.

**2. On the binary decision the ranking REVERSES — and the loose prompt wins by a lot.**
Loose: 0.98 three-run exact match, `po` 0.987, **kappa 0.969** against strict's 0.86 / 0.907 /
0.674, with 1 drifting input against 7. The natural-language prompt lets the model reason out
loud, and that appears to *stabilize* a yes/no decision that does not depend on canonical phrasing.

**3. The production rule: split the calls.** A pipeline that does both tag extraction *and* binary
gating should **not** use one prompt for both**:
- **STRICT** (structured JSON) for any tag-extraction pass.
- **LOOSE** (natural language) for any single-question yes/no decision.
- **Do not mix them.** One prompt for both jobs is worse than either prompt used correctly.

**4. q4 is low under *both* prompts — so the cause is the input, not the rubric.**
`skin_and_marks` is a compound field ("fair skin with a small scar above the left eyebrow") and it
sits at 0.56 strict / 0.60 loose, with 22 and 20 drifting inputs. **No prompt shape fixes it**,
because the drift is in the paraphrase of the description itself. **This is the control that keeps
the finding honest:** if the loose prompt had also rescued q4, the rule would have been "use loose
everywhere"; it did not, so the rule is about *which job the prompt is doing*.

**5. Agreement and accuracy are different questions.**
This study measures stability under a prompt change. It does not measure whether the judge's
answers are *correct* — and Case Study 7 shows why that distinction has to be made explicitly:
a judge can be perfectly stable and completely uninformative. **Run the discrimination check before
trusting any stability number.**

---

## Reproduce

```bash
cd runs/text-judge-consistency

# the judge endpoint and model are environment-configurable
export JUDGE_URL="http://<your-judge-host>:8082/v1/chat/completions"
export JUDGE_MODEL="<your-model-id>"

python3 judge_run.py          # the STRICT rubric -> results.json
python3 judge_run_loose.py    # the LOOSE rubric  -> results_loose.json
```

Both harnesses generate their 50 inputs deterministically (seeded), so the input set is identical
between variants without being checked in.

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 03 — Judge Calibration & Degeneracy Guard Runbook](../docs/templates/03-judge-calibration-and-degeneracy-gate.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 3 — Human + LLM-as-a-Judge Calibration](../docs/onsite-enterprise-ai-eval-practice.md#part-3-judge-calibration)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
