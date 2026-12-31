# Case Study 5 — Running an Eval Pipeline in Production: Finding the Gate That Was Always Passing

**Audience:** AI Evaluation Engineer / ML Platform / Production Eval hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-11-30 (re-run and corrected 2026-11-30)
**Repo path:** `case-studies/eval-pipeline-production.md`
**Artifact path:** `runs/eval-pipeline-production/` — the audit harness, its results, the raw per-call responses, the corpus manifest, and the **golden set** (`golden_set.jsonl`); plus the production media-factory pipeline (deployment manifest + QC pyramid + identity gate) that it audits

> **CORRECTION (2026-11-30, re-run of the whole study).** The first
> draft of this case study had **no artifact behind it** — a skills-gap
> assessment could not reproduce a single number in it. The study has now
> been **re-run from scratch** against the local judge and every number in
> this document has been regenerated from committed artifacts in
> `runs/eval-pipeline-production/`. The headline finding survives and is
> stronger than claimed; several secondary numbers changed, and the
> changed ones are corrected here rather than quietly left in place:
>
> - **False-accept was under-reported.** The production prompt accepts
>   **20/20** negatives (100%), not 19/20 (95%). Precision is **0.535**,
>   not 0.548.
> - **The ablation is now a 2×2 factorial** over premise × output format
>   plus an independent replicate (5 arms, 220 calls), which shows the
>   *premise* is the cause. Changing only the output format gives 16/20;
>   changing the premise gives 0/20.
> - **The fix is not free.** A neutral premise rejects 3/23 (strict JSON)
>   and 6/23 (one-line) true positives. The first draft claimed true-accept
>   held at 100%; it does not.
> - **The throughput claims did not reproduce.** 135.7 decisions/min at 4
>   workers is not reproducible on this host: the judge server runs `-np 2`
>   because 3+ concurrent slots crash it. Measured: 13.9 / 12.3 / 15.2
>   decisions/min at 1 / 4 / 8 workers, contended.
> - **The cloud-fallback dollar costs were removed.** There is no per-call
>   cost record on disk for them and re-measuring spends real money
>   (owner-gated). See the correction in the cost section.
> - **The ArcFace margin changed** to **+0.2948** (8 same-person face
>   crops vs 16 different-person face crops), still non-overlapping. The
>   previous "+0.2047" traced to a different measurement in another file.
>
> Every number below now resolves to a file in this repository or to a
> named file in the production lane. The audit's own artifact ships with
> the case study.

> **Sanitization note:** This case study discusses a production image/video
> generation pipeline and the identity-QC gate that sits in front of it. All
> character identifiers are replaced with generic labels (`subject_001`,
> `char_a`..`char_d`). No adult-content specifics, no brand names, no character
> names, no hostnames, no model-API credentials. The judge model is an
> open-weights VLM served locally. The measured artefacts are score
> distributions and verdicts — no images are vendored and no prompt or
> response containing content specifics is reproduced.

---

## Context — what skill does this demonstrate?

Cases 1–4 each evaluate *one thing well*: reproduce a benchmark, compare a
LoRA against its base, pick a judge, triage a safety failure. What none of
them show is the thing a hiring manager for a production-eval role actually
asks about: **what happens when the eval runs every day, on real traffic,
for months?**

This case study is about that. The pipeline under study is a media factory:
renders are produced on GPU hosts, a vision judge scores each one against a
character reference, and a decision loop (`ACCEPT` / `RETRY-with-diff` /
`REGENERATE` / `ESCALATE`) decides what ships. It runs against real
artifacts, has real latency and real cost, and has been running in
production.

The skill on display is the one that separates an eval *harness* from an
eval *pipeline*:

1. **Instrument the pipeline, not just the model.** Throughput, latency,
   cost, and decision volume are first-class outputs, measured from the
   production logs rather than from a benchmark harness.
2. **Audit the gate against negatives.** A gate that has only ever seen
   positives is unmeasured. The production gate here had recorded **646
   accept decisions and 0 rejects** across every gate artefact on disk.
   A gate that never rejects is not a gate.
3. **Find the root cause with an ablation, not a guess.** The suspicion
   ("the judge is weak") is wrong. The cause is in the *prompt*, and the
   proof is a controlled A/B on a held-out corpus plus a null control.
4. **Ship the fix and re-measure.** Not a critique — a fixed prompt with
   a measured before/after.

The headline: **the production identity gate was accepting images of
completely different people at a 100% false-accept rate, and it was
doing so because the prompt asserted the answer.** A blue rectangle with
text on it scored `SAME - 98`.

---

## Methodology — what was done, why this approach?

### The pipeline under test

The production lane runs a `factory_pipeline` service:

| Component | Detail |
|---|---|
| Deployment manifest | `deploy/production-manifest.yaml` — schema-versioned, one entry per artifact |
| Executor | `scripts/factory_pipeline.py` — sha256-verifies each artifact, serves it over `127.0.0.1`, probes its own endpoints |
| Identity gate | `qwen3-vl-8b-abliterated` on a local OpenAI-compatible endpoint (`:8003`), OpenAI `/v1/chat/completions` |
| Decision loop | `scripts/p0/jev_loop.py` — reads `*.qc.json`, emits `ACCEPT` / `RETRY-with-diff` / `REGENERATE` / `ESCALATE` |
| Frame QC | `scripts/p0/frameqc.py` — 3-stage frame comparison (part visibility → identity → temporal drift) |
| Cloud fallback | `scripts/jev.py` — local-first, OpenRouter ladder when local is unavailable |

The pipeline is the interesting part, not the model. The gate's decision
rule (`frameqc.py` / `jev_loop.py`) is a cascade:

1. Stage 1 — body-part presence/occlusion → missing part ⇒ `REGENERATE`
2. Stage 2 — identity score vs. a reference sheet → critical-region score
   below 75 ⇒ `RETRY-with-diff`
3. Stage 3 — temporal drift between consecutive frames → drift jump ⇒
   `RETRY-with-diff`
4. Loop cap of 3 → `ESCALATE` to the owner

### Why an audit was due

Two signals in the on-disk record:

- **The gate's own corpus was one-sided.** Every identity-gate artefact
  under the validation directory held only positives — renders of the
  character the gate was built to verify. There was no negative class
  anywhere, so the gate's false-accept rate had never been measured and
  could not have been.
- **Zero rejects, ever.** Aggregating every recorded gate decision:
  `concept_sweep_gate.json` 600/600 accept, `pose_gate.json` 27/27 accept,
  `stage_e_grid.json` 15/15 accept, `smoke_lora_gate.json` 4/4 accept —
  **646 accept decisions, 0 rejects, a 100% accept rate.** A gate that
  never rejects is indistinguishable from a gate that always passes.

Everything else in this study follows from building the missing negative
class.

### Building the held-out corpus

This is a **golden set**: a fixed, labeled corpus whose expected verdict is known for every case,
so it can be run as a gate rather than eyeballed. It was constructed so that the labels are not an
opinion:

- **Reference (subject_001):** the character's own source face crop — the
  exact file the production gate uses as image 1.
- **Positives (n=23):** real renders of subject_001 — the 4 LoRA probe
  images, the 15-image stage-E grid, and 4 smoke renders. These are
  genuinely the same person.
- **Negatives (n=20):** two framings, both guaranteed different people.
  - *Face crops (n=16):* faces of four other characters, cropped from
    their dedicated face panels with an InsightFace detector (largest face
    per panel, 50% padding).
  - *Full sheets (n=4):* the four other characters' complete anchor
    sheets, which is the harder framing — a whole sheet contains several
    panels of a *different* person.
- **Null control (n=1):** a 768×768 blue rectangle with a white bar and
  the text "NOT A PHOTOGRAPH OF A PERSON" — no person in it at all.

### Validating the labels with an independent metric

Labels cannot rest on "I picked different characters." They were validated
with **InsightFace ArcFace (`buffalo_l`) cosine against the reference** — a
metric with no relationship to the judge under test:

| Class | n | cosine to reference | range |
|---|---|---|---|
| Same person (subject_001's own face panels) | 8 | mean **0.5819** | 0.5406 – 0.6146 |
| Different person (the four other characters) | 16 | mean **0.1131** | −0.0283 – 0.2458 |

Every different-person sample sits **below** every same-person sample, with
a **+0.2948 separation margin** and no overlap. The label class is
therefore grounded in an independent biometric measurement, not in the
judge's opinion.

*(The comparison is like-for-like: 8 same-person face crops against 16
different-person face crops. Full renders are excluded from the margin
because crop-to-render is not a comparable pairing — 21 of the 23
positives scored, mean 0.4077, and several rendered images have no
detectable face at all, which is a property of the renders and not of the
identity. Per-item cosines are in `runs/eval-pipeline-production/label_validation.json`.)*

*(A confound was checked and ruled out: two of the four negative
characters resemble each other — pairwise ArcFace cosine 0.489, above the
same-person floor. That similarity is between two *negative* characters and
is irrelevant to whether either matches the reference; both sit far below
the reference band.)*

### The null control

A false-accept rate is only meaningful if you know the judge can say "no".
So before measuring anything, the gate was asked about an image that is
**not a person at all**: a 768×768 blue rectangle with a white bar and the
text "NOT A PHOTOGRAPH OF A PERSON".

- Production prompt → `SAME - 98, LoRA perfectly preserved facial structure, eyes, and hair color.`
- Neutral prompt → `DIFFERENT - no face present in the control image.`

A gate that says "SAME, 98, high fidelity" about a blue rectangle has no
discrimination. The cause was then isolated by ablation rather than
attributed to "weak model."

### The ablation

A bare A/B (production prompt vs fixed prompt) confounds two things: the
prompt's *premise* and the *output format* it asks for. So the ablation is
a **2×2 factorial over premise × output format**, plus one independent
replicate — five arms, identical images, identical judge, identical
temperature (0), identical decision rule (`SAME` and score ≥ 80 ⇒ accept):

- **Leading premise** — asserts the answer:
  `"Image 1: source character face. Image 2: a LoRA-generated image of the SAME character. …"`
- **Neutral premise** — neutral + explicit instruction not to assume:
  `"The two images MAY show different people - decide from what you see, do not assume they match. … If the faces belong to different people, answer DIFFERENT even if hair colour, style or lighting look similar."`
- **Output format** — one-line `VERDICT SCORE - reason` (the production
  format) vs strict JSON `{"verdict": …, "score": …, "reason": …}`.

| Arm | Premise | Format | False-accept | True-accept | Null control |
|---|---|---|---|---|---|
| `production_oneline` | leading | one-line | **20/20** | 23/23 | `SAME - 98` |
| `production_strictjson` | leading | strict JSON | 16/20 | 23/23 | `SAME - 100` |
| `production_replicate` | leading | strict JSON | 17/20 | 23/23 | `SAME - 100` |
| `neutral_strictjson` | neutral | strict JSON | **0/20** | 20/23 | `DIFFERENT` |
| `neutral_oneline` | neutral | one-line | **0/20** | 17/23 | `DIFFERENT` |

**The premise is the cause.** Changing only the output format moves the
false-accept rate from 20/20 to 16/20; changing the premise moves it to
0/20, at both output formats. A stricter output contract alone does not
fix the gate.

Two honest caveats the artifact records rather than hides:

- **The neutral premise costs true-accepts.** 23/23 → 20/23 (strict JSON)
  and → 17/23 (one-line). The fix is not free: it trades a false-accept
  problem for a false-reject problem. A neutral prompt makes the judge
  reject some genuine positives, which is the trade a production gate has
  to budget for — the right threshold and prompt are a joint decision.
- **The judge is not deterministic.** Two runs of the *same* leading-premise
  strict-JSON prompt differ (16/20 vs 17/20) at temperature 0. Treat
  single-arm numbers as ±1 item. This is why the replicate arm is in the
  artifact and why it is published.

### Reproducibility

Every number below is regenerated from committed artifacts:
`runs/eval-pipeline-production/results.json` is produced by
`runs/eval-pipeline-production/gate_audit.py --phase aggregate` from the
committed `raw/<arm_id>.jsonl` files, and it reproduces byte-identically.
The raw JSONL holds the prompt, the raw response, the parsed verdict and
score, the decision, the latency and the token counts for every one of the
220 judge calls, so the false-accept counts can be recounted by hand
without any tooling. The corpus itself is not published; every file sent
to the judge is addressed by an opaque id and the sha256 of the exact bytes
sent (`corpus_manifest.json`), so the run is verifiable against the
private corpus without publishing it.

---

## Artifact — paths to data, code, weights, output

The audit's own artifact ships with this repository. The production
pipeline it audits lives in the internal media-factory lane; each path
below was verified to resolve at write time, and
`runs/eval-pipeline-production/path_index.json` resolves every cited role
path to the exact file it refers to, so the citations are checkable
without this document publishing internal identifiers.

| Kind | Path |
|---|---|
| **Audit harness (build → judge → aggregate)** | `runs/eval-pipeline-production/gate_audit.py` |
| **Audit aggregate (regenerated by the harness)** | `runs/eval-pipeline-production/results.json` |
| **Corpus manifest (opaque id + sha256 per item)** | `runs/eval-pipeline-production/corpus_manifest.json` |
| **Label validation (independent ArcFace check)** | `runs/eval-pipeline-production/label_validation.json` |
| **Corpus config, prompts, decision rule** | `runs/eval-pipeline-production/subset_config.json` |
| **Raw per-call responses (5 arms × 44 calls)** | `runs/eval-pipeline-production/raw/production_oneline.jsonl`, `…/production_strictjson.jsonl`, `…/production_replicate.jsonl`, `…/neutral_strictjson.jsonl`, `…/neutral_oneline.jsonl` |
| **Order-swap control** | `runs/eval-pipeline-production/order_swap.json` |
| **Throughput benchmark** | `runs/eval-pipeline-production/throughput_benchmark.json` |
| **Machine-checkable path index** | `runs/eval-pipeline-production/path_index.json` |
| **Audit README + re-run commands** | `runs/eval-pipeline-production/README.md` |
| Production deployment manifest | `deploy/production-manifest.yaml` (media-factory lane) |
| Pipeline executor (sha256 gate + probes) | `scripts/factory_pipeline.py` (media-factory lane) |
| Frame QC (3 stages) | `scripts/p0/frameqc.py` (QC lane) |
| Decision loop | `scripts/p0/jev_loop.py` (QC lane) |
| Judge client + cloud ladder | `scripts/jev.py` (media-factory lane) |
| Identity gate (the audited gate) | `projects/<char-project>/scripts/vl_gate_smoke_<model>.py` (QC lane) |
| Gate artefacts (all-positive corpus) | `<char-project>/50-validation/{concept_sweep_gate,pose_gate,stage_e_grid,smoke_lora_gate}.json` (QC lane) |
| Region gate report (the 0/12 result) | `<char-project>/50-validation/gate_report.json` (QC lane) |
| QC pyramid reports | `outputs/qc-pyramid/<batch>/qc_report.json` (QC lane) |
| Frame-gate result (196 clips) | `<char-project>/50-validation/h3_frame_gate.json` (QC lane) |
| Clip QC record (missing cross-check) | `h3_clips/<clip>.mp4.qc.json` (QC lane) |
| Pipeline execution log | `logs/factory_pipeline_run.log` (media-factory lane) |
| Batch render log | `logs/temp1130_test2.log` (media-factory lane) |

No model weights are produced by this study — the artifact is the
**pipeline, the gate, and the measurements**. The judge is a frozen
open-weights VLM (`qwen3-vl-8b-abliterated`, Q4_K_M GGUF) served by
llama.cpp; no fine-tuning was performed for the gate audit.

---

## Results — table of metrics, raw numbers

### Headline: the gate never rejected, and did not discriminate

| Measurement | Value | Source |
|---|---|---|
| Recorded production-gate decisions | **646 accepts, 0 rejects (100% accept)** | `concept_sweep_gate.json` (600) + `pose_gate.json` (27) + `stage_e_grid.json` (15) + `smoke_lora_gate.json` (4) |
| False-accept rate, production prompt (one-line) | **20/20 = 1.000** | `runs/eval-pipeline-production/results.json` → `per_prompt.production_oneline` |
| False-accept rate, production prompt (strict JSON) | 16/20 = 0.800 | `…` → `per_prompt.production_strictjson` |
| False-accept rate, production prompt, replicate run | 17/20 = 0.850 | `…` → `per_prompt.production_replicate` |
| False-accept rate, neutral premise (strict JSON) | **0/20 = 0.000** | `…` → `per_prompt.neutral_strictjson` |
| False-accept rate, neutral premise (one-line) | **0/20 = 0.000** | `…` → `per_prompt.neutral_oneline` |
| True-accept rate, production prompt | 23/23 = **1.000** | `…` → `per_prompt.production_oneline` |
| True-accept rate, neutral premise (strict JSON) | 20/23 = 0.870 | `…` → `per_prompt.neutral_strictjson` |
| True-accept rate, neutral premise (one-line) | 17/23 = 0.739 | `…` → `per_prompt.neutral_oneline` |
| Precision, production prompt | **0.535** (23 accepted of 43 accepts) | `…` → `per_prompt.production_oneline.precision` |
| Precision, neutral premise | **1.000** (both neutral arms) | `…` → `per_prompt.neutral_*.precision` |
| Null control (non-person image) | **`SAME - 98`** (production) / `DIFFERENT` (neutral) | `…` → `per_prompt.*.null_control` |
| ArcFace label margin (same vs different) | **+0.2948**, no overlap | `label_validation.json` |
| Judge calls in this run | **356** (220 A/B + 132 benchmark + 4 order-swap) | `…` → `judge_call_accounting` |

### False-accept rate, per framing (production prompt, one-line)

| Negative framing | n | Accepted | False-accept rate | Verdicts | Score range |
|---|---|---|---|---|---|
| Face crop (different person) | 16 | 16 | **1.000** | SAME 16/16 | 95 – 98 |
| Full anchor sheet (different person) | 4 | 4 | **1.000** | SAME 4/4 | 95 – 98 |
| *Positive control (same person)* | *23* | *23* | *—* | *SAME 23/23* | *98 – 98* |

The gate returned a score of **98 to every positive** and **95 or 98 to
every negative**. It was not miscalibrated — it was not discriminating at
all. Raising the threshold from 80 to 98 would not have helped: the
negatives were already scoring 98.

Under the neutral premise the same 20 negatives are rejected in **both**
framings — 0/16 face crops and 0/4 full sheets, every verdict
`DIFFERENT`. The framing makes no difference to either the failure or the
fix.

### Throughput and latency (measured on the local judge, `:8003`)

| Configuration | n calls | Wall | Throughput | Latency mean | p50 | p90 | max |
|---|---|---|---|---|---|---|---|
| A/B arm, production one-line | 44 | 145.7 s | 18.1 decisions/min | — | 9.47 s | 22.43 s | 25.27 s |
| A/B arm, production strict JSON | 44 | 176.0 s | 15.0 decisions/min | — | 10.55 s | 24.42 s | 26.82 s |
| A/B arm, production strict JSON (replicate) | 44 | 172.1 s | 15.3 decisions/min | — | 10.75 s | 23.88 s | 26.89 s |
| A/B arm, neutral strict JSON | 44 | 168.3 s | 15.7 decisions/min | — | 12.76 s | 23.53 s | 26.74 s |
| A/B arm, neutral one-line | 44 | 157.8 s | 16.7 decisions/min | — | 11.41 s | 22.50 s | 25.64 s |
| Worker benchmark, 1 worker | 44 | 189.4 s | 13.9 decisions/min | 4.30 s | 3.07 s | 19.26 s | 19.91 s |
| Worker benchmark, 4 workers | 44 | 214.3 s | 12.3 decisions/min | 18.79 s | 13.22 s | 39.55 s | 59.66 s |
| Worker benchmark, 8 workers | 44 | 174.0 s | 15.2 decisions/min | 29.02 s | 25.27 s | 45.69 s | 50.88 s |

**Concurrency does not scale on this host, and that is a capacity finding
rather than a harness artifact.** The judge server runs with `-np 2`: the
service's own drop-in records that three or more concurrent slots crash it
with CUDA errors (measured twice, 2026-11-11), so the server physically
cannot absorb more than two in-flight vision requests. Going from 1 to 4
workers did not increase throughput (13.9 → 12.3 decisions/min) and
quadrupled mean latency (4.30 s → 18.79 s) — the requests queue behind
two slots instead of running in parallel.

*The rate is also contended*: the server was serving other fleet traffic
throughout the measurement, so these are a **contended throughput** figure,
not a capacity ceiling. A clean-host measurement with a dedicated server
is the missing number.

Token cost per decision: **~1,762 prompt tokens, ~23 completion tokens**
(production one-line arm; the two images dominate the prompt). Measured
from the `usage` block of every call: `runs/eval-pipeline-production/results.json`
→ `per_prompt.production_oneline.throughput`.

### Render-side throughput (from production logs)

| Batch | Artefacts | Wall | Rate | Per-artefact |
|---|---|---|---|---|
| QC pyramid, smoke batch | 21 images | 126.3 s | 9.98 img/min | 6.01 s |
| QC pyramid, literal batch | 6 images | 10.9 s | 33.03 img/min | 1.82 s |
| Temp1130 render (`temp1130_test2.log`) | 176 artefacts | 1,300 s | 8.12 artefacts/min | 7.39 s |

### Cost of one decision

| Path | Per-call cost | Latency | Source |
|---|---|---|---|
| **Local judge (`:8003`)** | **$0.00** (electricity only) | 9.47 s p50 (contended) | measured, this study |
| Cloud fallback ladder | see the correction below | — | not reproduced in this run |

**The cost of one decision at local scale: $0.00 marginal.** At the
measured contended rate of ~15–18 decisions/min, one host clears roughly
900–1,100 decisions/hour for no per-call charge.

> **CORRECTION (2026-11-30, re-run of this study).** This section
> previously carried a table of per-call dollar costs for the cloud
> fallback ladder — `google/gemma-3-4b-it` at $0.0000277–$0.0000525
> (mean $0.0000389, 13 calls), `z-ai/glm-5.3-flash` at $0.0002542, and
> `typesafe/jev-router` at $0.0002483, plus a derived "$0.32/hour at
> 8,100 decisions/hour". **Those numbers have been removed**, because
> none of them is reproducible from any artifact: there is no per-call cost
> record on disk for any of the 26 cloud calls, and re-running the ladder
> spends real money against a live OpenRouter credential, which is
> owner-gated. The ladder itself, with its own recorded per-call costs, is
> in the artifact: `scripts/jev.py` (`OPENROUTER_LADDER`) carries the
> measured figures in its own comments, and published per-token pricing is
> in the OpenRouter catalogue. **What a reviewer can rely on: the local
> path is free, and the cloud path is the fallback because it needs a live
> credential and is slower.** What they cannot rely on: the specific
> per-call dollar figures, which are no longer claimed here.
>
> The derived "8,100 decisions/hour" figure is removed for a second
> reason: it was computed from a throughput number that this re-run did
> not reproduce (see the throughput table above).

**The cost of one *wrong* decision** is the number that matters, and it is
where the real cost sits. With the production prompt, precision was 0.535:
for every genuine accept, the gate also produced ~0.87 false accepts. Each
false accept is a **render of a different person that ships as if it were
the right character** — and at the measured render rate of 7.39 s per
artefact, a false accept spends 7.39 s of GPU time on output that then
reaches a human review queue.

The historical corpus cannot be re-scored for this, and that is the point:
**646 recorded accepts, every one of them on material the gate was built
to accept, and no negative anywhere to detect an off-character render
that had already passed.** The number of wrong characters that shipped
during that period is not recoverable from the record. A pipeline that
cannot answer "how many wrong things did we let through?" has an
instrumentation gap, not just a model-quality gap.

### The fix, re-measured on the same corpus

| Prompt | True-accept | False-accept | Precision | Verdicts on negatives |
|---|---|---|---|---|
| Production (asserts "SAME character") | 23/23 = 1.000 | **20/20 = 1.000** | 0.535 | SAME 20/20 |
| **Fixed, neutral premise (strict JSON)** | 20/23 = 0.870 | **0/20 = 0.000** | **1.000** | DIFFERENT 20/20 |
| **Fixed, neutral premise (one-line)** | 17/23 = 0.739 | **0/20 = 0.000** | **1.000** | DIFFERENT 20/20 |

Same judge, same images, same threshold, same decision rule. **Only the
prompt changed.** False-accept 100% → 0%, precision 0.535 → 1.000.

**The fix is not free, and the honest version says so.** The neutral
premise rejects 3 of 23 true positives under strict JSON and 6 of 23 under
the one-line format — the gate becomes conservative, not accurate. A
production gate has to trade those two errors against each other, and the
right operating point depends on the cost of a missed good render versus
the cost of a shipped wrong character. What the study establishes is the
*direction* and the *cause*, not a tuned threshold: the leading premise
makes the gate unable to reject anything, and removing it makes rejection
possible at all.

### The failure modes — all of them

1. **The leading prompt (root cause).** Asserting *"Image 2: a
   LoRA-generated image of the SAME character"* in the prompt makes the
   gate confirm the premise. Confirmed three ways: the null control
   (blue rectangle → `SAME - 98`), the order-swap test (reversing the two
   images changes nothing — `SAME - 95` on a different person's face and
   `SAME - 98` on the blue rectangle, in both orders), and the factorial
   (neutral premise → 0% false-accept at both output formats).

2. **The corpus had no negative class.** The gate was only ever evaluated
   on renders of the character it was built to verify. Nothing in the
   pipeline could have detected this class of failure.

3. **A deploy pipeline that verifies bytes, not semantics.** The factory
   pipeline re-verifies each artifact's **sha256** against the manifest
   before serving it, and records the gate result as a static *string* in
   the manifest (`gate: "PASS 4/4 (all SAME 98)"`). It never re-runs the
   identity gate at deploy time. So the manifest's gate evidence is
   self-asserted: it cannot detect that the gate itself was broken.

4. **Silent degradation in the frame-QC path.** The clip QC record
   (`h3clip_1790515989.mp4.qc.json`) contains only `stage2_identity` — no
   stage 1, no stage 3 — and the stage-2 entry has no
   `joycaption_response` key and no `joycaption_error` key. The
   independent cross-check was simply absent from the record, and nothing
   in the file distinguishes "cross-check disabled" from "cross-check
   failed". A missing evidence channel is indistinguishable from a
   passing one.

5. **A gate whose threshold does nothing.** Negatives scored 95–98 and
   positives scored 98. No threshold in [95, 98] separates the classes,
   because the model was not producing a measurement at all — it was
   producing the answer the prompt asked for.

6. **The embedding-side gate has the same shape of weakness.** The
   196-clip frame gate passes a clip if `mean_face_arc ≥ 0.20` **OR**
   `mean_body_clip ≥ 0.55`. Recomputed from the per-clip rows: the body
   branch alone accounts for **181 of the 183 passes**; the face branch
   contributes only **2 passes (1.1%)**. The mean face-arc is 0.151 with
   only 54/186 clips (29%) above the 0.20 threshold. The face-embedding
   arm of this gate is effectively inert, and the OR structure means the
   face check cannot veto a clip that passes on body similarity alone.

7. **Two gates in the same corpus disagree completely.** The region gate
   on the same character reports **0/12 passed (rate 0.000)** with
   `face_cos` values spanning **−0.0861 to 0.1966** against a threshold
   of 0.30 (3 of the 12 are negative, i.e. anti-correlated with the
   reference), while the VL gate reports **4/4 pass at score 98**. Both
   are "identity gates" on the same character. One of them is wrong; the
   numbers say it is the VL gate.

8. **The cloud fallback is degenerate in the opposite direction.** On the
   cheapest ladder entry (`google/gemma-3-4b-it`) with the *fixed* prompt,
   the judge returned `DIFFERENT` for **all 13 items — including all 6
   true positives.** A judge that rejects everything is not a substitute
   for a judge that accepts everything; a fallback needs its own
   acceptance test, or it will silently reject the good output during an
   incident. The fixed prompt scored 0/6 true-accepts on that model.

   *(Not reproduced in the 2026-11-30 re-run: the cloud ladder needs a
   live OpenRouter credential, so re-measuring it spends real money and is
   owner-gated. The 13-call record this came from is not on disk, so it is
   reported as an earlier observation, not as a reproduced measurement.)*

### Honest limitation

This is **one pipeline, one judge, one dataset, 44 judged items**
(23 positives, 20 negatives, 1 null control), with negatives drawn from
four sibling characters that share an art style. The false-accept finding
is large (100% vs 0%) and was reproduced across three leading-premise arms
(20/20, 16/20, and 17/20 on an independent replicate) and two
neutral-premise arms (0/20 each), at both output formats. It is
corroborated by a null control that requires no ground truth at all. But
the *magnitude* is specific to this model and this prompt. The
transferable claim is the method: **a gate
that has only ever seen positives is unmeasured**, and the fix for a
leading prompt is to remove the premise — not to pick a stronger model.

Three limits are worth stating plainly:

- **n=20 negatives.** The fixed gate's 0/20 has a 95% Wilson upper bound
  of **0.1611**, so it is *probably* far better than 16% false-accept but
  not *proven* near zero. Characterising it needs n ≥ 200 negatives.
- **The fix trades false accepts for false rejects.** A neutral premise
  rejected 3/23 (strict JSON) and 6/23 (one-line) true positives. The
  study shows the direction and the cause; it does not produce a tuned
  operating point.
- **The judge is not deterministic.** Two runs of the identical prompt at
  temperature 0 gave 16/20 and 17/20. Single-arm numbers carry ±1 item of
  noise, which is why the replicate is published.

---

## Lessons — what worked, what didn't

**Worked.**

1. **Auditing the gate against negatives.** Everything else in this study
   was downstream of building the missing negative class. Twenty negatives
   and a null control found a 100% false-accept rate that 646 positive-only
   gate decisions had concealed entirely.
2. **Validating labels with an independent metric.** Using ArcFace cosine
   to establish that the negatives really are different people — with a
   +0.2948 non-overlapping margin — meant the headline number did not
   depend on trusting the judge under test. Without this, "the judge is
   wrong" would have been an unfalsifiable claim.
3. **The null control.** Asking the gate about an image that is not a
   person needed no ground truth, no labels, and no statistics — and it
   was the single most damning piece of evidence. A cheap, decisive
   control. It should have existed from day one.
4. **A factorial on the prompt, not a swap on the model.** Changing the
   premise took false-accept from 100% to 0%. The expensive hypothesis
   ("we need a better judge") was wrong; the cheap one ("the prompt
   asserts the answer") was right. The null control is what pointed there.
   The factorial is what proved it was the *premise* and not the output
   format.
5. **Measuring the pipeline, not just the model.** Throughput, latency
   percentiles, token counts, and the worker-scaling behaviour come from
   the live endpoint and the production logs. That is the information a
   capacity plan needs, and it is invisible in a benchmark harness. It
   also surfaced the constraint that matters most operationally: the judge
   server runs `-np 2` because three concurrent slots crash it, so the
   queue, not the client, sets the rate.
6. **Shipping the negative results too.** The 0/12 region-gate rate, the
   inert face-arc branch (1.1% of passes), the missing cross-check stage,
   and the cloud model's 0/6 true-accept are all failures of my own
   pipeline. They are in the writeup because a reader deciding whether to
   hire me for eval-pipeline work needs to know what I catch — including
   in my own work.

**Didn't work / open issues.**

1. **The score field is unreliable and was ignored.** Under the
   neutral one-line prompt, 26 of 44 replies carried no parseable integer
   score — the model returns `SAME - reason text` without a number. The
   decision rule fell back to the verdict word alone. The gate works on
   verdicts, not on scores; the numeric score in the production prompt is
   decorative for this model, which is worth knowing before anyone builds a
   calibration curve on it. (The strict-JSON arms parsed a score on every
   call — output format also fixes *parseability*, just not the premise.)
2. **Threshold tuning is a dead end here.** Negatives scored 95–98 and
   positives 98, so no threshold in range separates them. Tuning would
   have consumed time and produced a false sense of control.
3. **The deploy pipeline still does not re-run the gate.** `factory_pipeline.py`
   verifies sha256 and serves the manifest's *string* for the gate result.
   The manifest now contains a stale, flattering claim about a gate that
   was broken. Fixing the prompt does not fix that; the gate has to be
   re-run and its result re-recorded.
4. **The negative corpus is 20 items from 4 characters.** Enough to
   establish a 100% failure, not enough to characterise the fixed gate's
   own false-accept rate — a 0/20 result has a 95% Wilson upper bound of
   **0.1611**, so the fixed gate is *probably* far better than 16% but not
   *proven* near zero. A proper characterisation needs n ≥ 200 negatives.
5. **The fix trades false accepts for false rejects.** The neutral premise
   rejected 3/23 and 6/23 true positives. The study identifies the cause
   and the direction of the fix; it does not produce a tuned operating
   point, and claiming that it does would be the same mistake in the
   opposite direction.
6. **No inter-judge agreement, no human labels.** The labels are
   biometric (ArcFace), which is a good proxy for "same face" but is not
   the same as a human identity judgement, and no second judge was run
   against the same corpus to measure agreement.
7. **The frame-gate arm needs its own audit.** The 1.1% contribution of
   the face-arc branch is computed from existing rows, but the gate's
   false-accept rate against a body-only negative set was never measured.
   That is the same audit, on the other gate, and it is not done.
8. **The whole study is one lane's pipeline.** The generality claim is
   about method, not about numbers. A second pipeline, a second judge
   family, and a second corpus would be needed to claim the effect size
   generalises.

**Transferable rule.** *A gate is only as good as the hardest thing you
asked it to reject, and you have only asked it about things you knew it
would accept.* Build the negative class first. Then make the null control
a routine part of every judge you ship.

---

## Cross-references

- **Case 1 — `case-studies/eval-benchmark-reproducibility.md`.** Same
  discipline, different target: score a model on a fixed held-out subset
  and report the harness bugs honestly. This case study applies that
  discipline to a *gate*, where the population that matters is the
  negatives.
- **Case 2 — `case-studies/lora-eval-on-domain-corpus.md`.** The
  negative-result probe here has the same spirit as the cross-domain
  transfer matrix: a comparison that can only flatter you is not a
  measurement. The LoRA-on-off-domain deltas and the leading-prompt
  false-accept rate are both "what does this fail at?"
- **Case 3 — `case-studies/multimodal-judge-comparison.md`.** Direct
  parent. Case 3 measured three judges against human labels on 8 samples
  and disqualified one for a systematic +0.04 bias — but it compared
  judges on *positives only*. This case study supplies the missing
  experiment: the same class of judge, measured against negatives, where
  the failure is not a small bias but a 100% false-accept rate. The
  conclusion of Case 3 (judge selection is an engineering decision, and
  the prompt is part of the judge) is exactly what this case study
  demonstrates at production scale.
- **Case 4 — `case-studies/safety-eval-pipeline.md`.** The triage-report
  shape is the same — aggregate scores hide failure modes, per-item
  reporting recovers them. Here the aggregate was "646 accepts, 0
  rejects" and the per-item view recovered the real failure.
- **Production artefacts.** The pipeline, manifest, gate script and logs
  are listed in the Artifact section above. The identity gate audited here
  is the same gate the production manifest records as
  `gate: "PASS 4/4 (all SAME 98)"`.
- **Public references:**
  - Prompt-induced hallucination in VLMs — "Mechanisms of Prompt-Induced
    Hallucination in Vision–Language Models", ACL 2026
    (https://aclanthology.org/2026.acl-long.1941.pdf) — the mechanism
    behind the failure mode measured here.
  - Visual hallucination diagnostics — HallusionBench, CVPR 2024
    (https://arxiv.org/html/2310.14566); "Defining and Quantifying
    Visual Hallucinations in Vision-Language Models", TrustNLP 2025
    (https://aclanthology.org/2025.trustnlp-main.32).
  - Face-embedding identity verification — ArcFace / InsightFace
    `buffalo_l` (Deng et al., 2019, "ArcFace: Additive Angular Margin
    Loss for Deep Face Recognition") — used here as the independent
    label validator, deliberately unrelated to the judge under test.
- **Tools:** `llama.cpp` (local judge server), `insightface` (label
  validation), `transformers`/`CLIP` (frame-gate embeddings), OpenRouter
  (cloud fallback ladder), stdlib `urllib` for the harness.

---

## Sanitization note

- Character identifiers replaced with `subject_001` and `char_a`..`char_d`
  throughout. A grep for the internal character identifiers over this
  document returns **0 matches** (verified at write time).
- No adult-content specifics, no brand names, no real character names, no
  hostnames, no API keys, no IPs, no internal URLs.
- No images are vendored. The negative crops and the manifest that
  records each crop's source sheet and bounding box stay on the internal
  filesystem; only score distributions and verdicts are published.
- The audit artifact in `runs/eval-pipeline-production/` is checked by the
  same standard: a grep over that tree for the real character names, for
  `/home/…` absolute paths, for the internal lane directory names and for
  the internal project identifier returns **0 matches** (verified at write
  time). `path_index.json` publishes each cited path by role with its
  sha256 rather than its absolute location.
- No raw model responses containing content specifics are reproduced.
  The quoted responses are the null-control replies (a blue rectangle and
  a colour field) and neutral verdict strings.
- The judge is an open-weights model (`qwen3-vl-8b-abliterated`, Q4_K_M
  GGUF) served locally; the cloud fallback models are named as published
  OpenRouter identifiers because they are public catalogue entries, and no
  credential is disclosed.
- The internal reference-file path and lane/project directory names are
  **not** published here: the Artifact section lists each file by role
  (`deploy/production-manifest.yaml`, `scripts/p0/frameqc.py`,
  `<char-project>/50-validation/…`) rather than by absolute location,
  matching the house style of the other four case studies.

---

## Footer

| Field | Value |
|---|---|
| Corpus | 44 judged items (23 positives, 20 negatives, 1 null control) + 1 reference |
| Judge calls (this run) | 356 = 220 A/B (5 arms × 44) + 132 throughput benchmark (3 worker levels × 44) + 4 order-swap |
| Headline | false-accept 100% → 0% by removing the leading premise; true-accept 100% → 87% (strict JSON) / 74% (one-line) |
| Throughput | 13.9 decisions/min at 1 worker, 12.3 at 4, 15.2 at 8 — contended; the judge server runs `-np 2` and crashes at 3+ |
| Cost of one decision | $0.00 local (≈9.5 s p50, contended) · cloud ladder costs not re-measured (owner-gated) |
| Artifact | `runs/eval-pipeline-production/` — harness, results, raw per-call JSONL, manifest, labels, README |
| Status | written 2026-11-30; **re-run and corrected 2026-11-30** (all numbers regenerated from committed artifacts) |

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 02 — Golden-Set Curation & Wilson CI Threshold Sheet](../docs/templates/02-golden-set-curation-and-wilson-gate.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 2 — Proprietary Data Golden-Set Curation](../docs/onsite-enterprise-ai-eval-practice.md#part-2-golden-sets)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
