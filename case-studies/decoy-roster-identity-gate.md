# Case Study 15 — Catching Single-Reference Embedding Blind Spots in Generative Video QA via Decoy Rosters & Attribute-Grounded VLM Judges

**Audience:** Staff / Principal AI Evaluation Engineer, Multimodal Eval & generative-media QA hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-03
**Repo path:** `case-studies/decoy-roster-identity-gate.md`
**Artifact path:** `runs/decoy-roster-identity-gate/` — `eval_decoy_roster.py`, `results.json`, `raw/frames.jsonl`, `raw/clips.jsonl`, `test_decoy_roster.py`, `README.md`

> **Sanitization note:** Every identifier in this study is a synthetic role descriptor (`target_ref`, `decoy_1_ref`–`decoy_3_ref`, `subject_e_ref`, `subject_f_ref`). The harness reads **no image, no video and no likeness** — the corpus is synthetic unit vectors with a known ground truth. The production attribute matchers (hair-colour family, the "unknown eyes" tolerance, the exact eye match) are imported from the content-pipeline lane's publish gate when the workspace is reachable, so the comparison rules are the shipped ones rather than a paraphrase of them.

---

## Context — what skill does this demonstrate?

A generative-video QA gate that checks identity with **one** reference embedding answers the wrong question. It asks *"is this frame close to the target reference?"* — which is a statement about the **reference**, not about the **subject**. A clip carrying the wrong identity can score `0.92` against that reference and sail through, because the reference was captured under conditions that resemble the wrong subject.

This is not a hypothetical failure mode. It is what the production lane's own measurements force:

1. **A near-duplicate capture destroys the absolute cosine.** When the target reference and a rival reference were captured under nearly identical conditions, they correlated at **`0.95`**. Two references that correlate at `0.95` carry almost the same information, so a cosine against one of them cannot separate their subjects — but the **rank** between them still can.
2. **On a rendered frame the embedding rank can be noise while the attributes stay readable.** The production lane found rendered frames where the target and a rival reference sat within `0.02` of each other — inside the noise — while the discriminating attributes (hair colour, eye colour) were still legible to a vision judge.

So the fix is not "a better threshold". It is **two more instruments** and an honest account of what each one can and cannot see:

- a **decoy roster** — rank the subject against every roster member instead of scoring it against one;
- an **attribute-grounded VLM judge** — read the discriminating attributes directly and compare them to the target's *verified* attributes.

This study builds both, measures them against the single-reference baseline on a controlled corpus, and reports the residual failure that neither instrument removes.

---

## Methodology — what was done, why this approach?

### 1. A reference factor model with exact cosines

Every subject is a unit vector in a 12-dimensional space. The shared first axis is the **capture lineage**: a reference that loads heavily on it is a near-duplicate capture of the target. Each subject also owns a private axis, so no two subjects share one.

```
target_ref     lineage 1.00      decoy_1_ref    lineage 0.95   <- the near-duplicate
decoy_2_ref    lineage 0.88      decoy_3_ref    lineage 0.84
subject_e_ref  lineage 0.93      subject_f_ref  lineage 0.87
```

The cast Gram matrix is **derived** from these vectors, so every correlation is exact and the matrix is positive definite by construction — a corpus whose cast is not realisable would be fiction, so the harness asserts it.

A frame is its subject's reference plus a **rendering component orthogonal to every reference**. Because that component is orthogonal to the whole cast, the frame's cosine against the target is exactly

$$\text{cos}(\text{frame}, \text{target}) = \frac{G[\text{subject}][\text{target}]}{\sqrt{1 + e^2}}$$

so choosing `rho = target_cosine / G[subject][target]` fixes the target cosine **exactly** and every other cosine follows from the factor model. There is **no sampling noise in the cosines at all**, and `frame_for()` *refuses* an impossible frame rather than faking it.

### 2. The four instruments

| Instrument | Frame accepts when | Production basis |
|---|---|---|
| **Single reference** | `cos(frame, target_ref) >= 0.75` | the naive absolute-cosine gate |
| **Decoy roster** | the target's cosine is the highest of all roster members | the production *video* instrument — "does the subject in the frame match the TARGET better than every other roster character?" |
| **Attribute-grounded VLM judge** | the VLM's hair **and** eye reading matches the target's *verified* attributes | the production attribute rule, imported |
| **Combined** | all three | the recommended gate |

A **clip** is accepted when at least `90%` of its frames are accepted — the production video win-rate bar.

### 3. The corpus: 11 clips, 88 frames, five strata

| Stratum | Clips | Subject | Target cosine | What it isolates |
|---|---:|---|---|---|
| `same_subject_positive` | 5 | `target_ref` | `0.750`–`0.995` | the easy positives |
| `same_subject_hard_render` | 1 | `target_ref` | `0.700`–`0.760` | a correct subject the absolute threshold **rejects** |
| **`wrong_identity_near_duplicate`** | **1** | **`decoy_1_ref`** | **`0.920`** | **the blind spot: the rival IS in the roster and IS a near-duplicate** |
| `wrong_identity_in_roster` | 2 | `decoy_2_ref`, `decoy_3_ref` | `0.770`–`0.840` | a wrong subject the roster can rank |
| `wrong_identity_outside_roster` | 1 | `subject_f_ref` | `0.830`–`0.865` | a wrong subject the roster **cannot rank** |
| `wrong_identity_attribute_collision` | 1 | `subject_e_ref` | `0.885`–`0.920` | a wrong subject carrying the target's **verified** hair *and* eye colour |

The attributes are set so that `decoy_1_ref` **shares the target's hair colour** (hair alone cannot separate them) and `subject_e_ref` shares **both** hair and eyes (the attribute judge cannot separate it either). Those two are the honest hard cases.

### 4. Three negative controls, each of which must FAIL to catch the defect

A control that still catches the defect proves nothing. Each control isolates *what* is doing the work:

1. **Degenerate always-accept judge** — accepts `8/8`. Proves the study's judge can fail.
2. **The same ranking algorithm on a roster WITHOUT the rival the clip depicts** — accepts `8/8`. Proves the decoy roster's power comes from **which decoys are in it**, not from the mere existence of several references.
3. **A one-member roster vs the single-reference baseline** — agrees **frame for frame**, `8/8`. Proves the decoys are what change the verdict.

---

## Results — table of metrics, raw numbers

### 1. The headline: the wrong-identity clip the naive gate passes

`wrong_identity_near_duplicate_c06` — 8 frames, every frame carrying **exactly `0.92`** against the single reference.

| Instrument | Frames accepted | Clip verdict |
|---|---:|---|
| **Single reference (`>= 0.75`)** | **8 / 8** | **ACCEPTED** |
| Decoy roster | 0 / 8 | rejected |
| Attribute-grounded VLM judge | 0 / 8 | rejected |
| Combined | 0 / 8 | rejected |

The roster's per-frame diagnosis: the closest other member is `decoy_1_ref` at a **median margin of `-0.048421`** — the target is beaten by the rival on every frame.

### 2. Clip-level confusion (`n = 11` clips: 6 correct, 5 wrong)

| Instrument | True accept | False accept | **False-accept rate** | 95% Wilson CI | Sensitivity | 95% Wilson CI |
|---|---:|---:|---:|---|---:|---|
| Single reference | 5 | 5 | **1.0000** | `[0.5655, 1.0000]` | 0.8333 | `[0.4365, 0.9699]` |
| Decoy roster (shipped) | 6 | 2 | **0.4000** | `[0.1176, 0.7693]` | 1.0000 | `[0.6097, 1.0000]` |
| Decoy roster (extended) | 6 | 0 | **0.0000** | `[0.0000, 0.4345]` | 1.0000 | `[0.6097, 1.0000]` |
| Attribute-grounded VLM judge | 6 | 0 | **0.0000** | `[0.0000, 0.4345]` | 1.0000 | `[0.6097, 1.0000]` |
| **Combined** | 5 | 0 | **0.0000** | `[0.0000, 0.4345]` | 0.8333 | `[0.4365, 0.9699]` |

### 3. Frame-level ROC (`n = 88` frames: 48 correct, 40 wrong)

| Instrument | ROC AUC | True accept | False accept | Sensitivity | False-accept rate |
|---|---:|---:|---:|---:|---:|
| Single reference | **0.5242** | 42 | 40 | 0.8750 | **1.0000** |
| Decoy roster (shipped) | **0.7984** | 48 | 16 | 1.0000 | 0.4000 |
| Decoy roster (extended) | **1.0000** | 48 | 0 | 1.0000 | 0.0000 |
| Attribute-grounded VLM judge | **0.9250** | 48 | 6 | 1.0000 | 0.1500 |
| Combined | **0.9000** | 42 | 6 | 0.8750 | 0.1500 |

The single reference's AUC of `0.5242` is the number that matters: **a coin flip**. A single cosine carries almost no information about which subject a frame depicts when the reference set contains a near-duplicate.

### 4. Per-stratum clip outcomes

| Stratum | Clips | Single ref | Roster (shipped) | Roster (extended) | Attribute | Combined |
|---|---:|---:|---:|---:|---:|---:|
| `same_subject_positive` | 5 | 5 | 5 | 5 | 5 | 5 |
| `same_subject_hard_render` | 1 | **0** | 1 | 1 | 1 | **0** |
| `wrong_identity_near_duplicate` | 1 | **1** | 0 | 0 | 0 | 0 |
| `wrong_identity_in_roster` | 2 | **2** | 0 | 0 | 0 | 0 |
| `wrong_identity_outside_roster` | 1 | **1** | **1** | 0 | 0 | 0 |
| `wrong_identity_attribute_collision` | 1 | **1** | **1** | 0 | **0** | 0 |

### 5. The roster-coverage counterfactual — the load-bearing result

The shipped roster has four members. Two of the wrong-identity subjects are **not in it**, and a ranking algorithm cannot rank a subject it does not contain. So the counterfactual re-runs the **same** roster algorithm with a roster that covers the whole cast:

| Roster | Wrong clips caught | Missed | False-accept rate |
|---|---:|---:|---:|
| Shipped (4 members) | 3 / 5 | **2** | 0.4000 |
| Extended (covers the whole cast) | **5 / 5** | **0** | **0.0000** |

**Every** wrong clip the shipped roster misses is caught once the roster covers the subject's own peer group. The residual failure is therefore **roster coverage, not the ranking algorithm** — and that is a different fix with a different cost, because coverage is a roster-maintenance problem, not an algorithm problem.

### 6. The attribute judge is only worth what the VLM is worth

| VLM misidentification rate | Frames rejected | Clip rejected |
|---|---:|---|
| 0.0% | 8 / 8 | yes |
| 1.0% | 8 / 8 | yes |
| 5.0% | 8 / 8 | yes |
| 10.0% | 6 / 8 | **no** |
| 20.0% | 7 / 8 | **no** |

The judge's failure mode that matters is **misidentification** — reading the frame's subject as the *target* rather than as the rival it is. Past roughly `10%`, the attribute judge stops rejecting the wrong clip on its own.

### 7. Negative controls

| Control | Measurement | Result |
|---|---|---|
| Degenerate always-accept judge | accepts `8/8` | **PASS** — the study's judge can fail |
| **Same ranking algorithm, roster WITHOUT the rival the clip depicts** | accepts `8/8` | **PASS** — the decoys' *identity* is what carries the decision |
| One-member roster vs the single-reference baseline | agrees frame for frame, `8/8` | **PASS** — the decoys are what change the verdict |

---

## Lessons — what worked, what didn't

### What worked

- **Asking the question that has an answer.** "Is the subject closer to the target than to every other roster member?" always has an answer; "is the subject's cosine above `0.75`?" does not, when a near-duplicate reference exists. The roster moved the frame-level AUC from `0.5242` to `0.7984` on the shipped roster and to `1.0000` on a covered one.
- **Making the corpus exact instead of sampled.** The factor model removes noise from the cosines entirely, so the reported `0.92` is the number the corpus contains, not a draw from a distribution. A harness that *refuses* an impossible frame is worth more than one that rounds a wrong number.
- **Controls that must fail.** The roster-without-the-rival control is the one that makes the roster claim credible: the same algorithm, the same frames, a different roster membership, and the wrong clip sails through.

### What this study does NOT claim (explicit limits)

- **Synthetic embedding space, not a face encoder.** The frames are unit vectors in a factor model with a known ground truth. This measures the **gate**, not any encoder's accuracy. Real rendered frames carry occlusion, motion blur and lighting shift that widen the embedding variance.
- **The attribute judge's win on the collision stratum is fragile, and it is reported as such.** `subject_e_ref` carries the target's *verified* hair **and** eye colour, so a **perfect** VLM would accept it. It is rejected in this corpus only because the VLM misread an attribute in 2 of 8 frames. The extended roster rejects it **structurally**. Roster coverage — not judge accuracy — is the load-bearing mitigation, and the artifact says so in a `fragility_note` field.
- **The combined gate costs one true positive.** A correct subject rendered at `0.700` is rejected by the combined gate (the absolute threshold) and accepted by the roster and the attribute judge. One false reject in exchange for zero false accepts is a real trade, and it is a decision an operator has to make explicitly, not a free win.
- **Small denominators.** `n = 11` clips, `n = 88` frames. The Wilson intervals are wide and are printed on every rate: the clip-level false-accept-rate CI for the single reference is `[0.5655, 1.0000]`. The **direction** and the **exactness** of the per-frame comparison are the findings; the population-level rate is not.
- **The corpus is synthetic and the VLM is modelled.** The judge's misidentification rate is a parameter swept in §6, not a measurement of any deployed model.

---

## Artifact — paths to data, code, weights, output

```
runs/decoy-roster-identity-gate/
├── README.md                          # Reproduction commands, the finding, the limits
├── eval_decoy_roster.py               # the harness: factor model, 4 instruments, controls
├── results.json                       # ROC + AUC, confusion, coverage counterfactual, sweep, controls
├── test_decoy_roster.py               # 26 pytest regression tests (offline)
└── raw/
    ├── frames.jsonl                   # all 88 frames: cosines, attributes, readings, verdicts
    └── clips.jsonl                    # all 11 clips: per-instrument verdicts
```

Reproduce offline (no API key, no network, no GPU, `<1s`):

```bash
python3 runs/decoy-roster-identity-gate/eval_decoy_roster.py
pytest runs/decoy-roster-identity-gate/test_decoy_roster.py -v
```

`raw_sha256: cfb3976427a0` · `clip_sha256: 7984f90427f8`

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 02 — Golden-Set Curation & Wilson CI Threshold Sheet](../docs/templates/02-golden-set-curation-and-wilson-gate.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 2 — Proprietary Data Golden-Set Curation](../docs/onsite-enterprise-ai-eval-practice.md#part-2-golden-sets)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
