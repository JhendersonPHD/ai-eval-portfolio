# Case Study 6 — Building a Negative-Enriched Golden Set and Wiring It Into a Runnable Eval Gate

**Audience:** AI Evaluation Engineer / LLM eval pipeline hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-11-30
**Repo path:** `case-studies/golden-set-construction.md`
**Artifact path:** `runs/eval-pipeline-production/` — `golden_set.jsonl`,
`build_golden_set.py`, `test_golden_set.py`, `metrics.py`,
`test_gate_golden_set.py`, `requirements-eval.txt`

> **Sanitization note:** Same standard as Case Study 5, whose corpus this
> golden set is. Character identities appear only as `subject_001` and
> `char_a`–`char_d`; no absolute paths, no hostnames, no image bytes are
> published. Every case is identified by the sha256 of the exact bytes sent
> to the judge.

---

## Context — what skill does this demonstrate?

The 2026 job-market description of the applied evals-engineer seat names one
artifact above all others: **a golden set of 50–200 labeled cases, wired into
CI, with the pass threshold derived from measured variance rather than a
round number.** Most portfolios that claim "I built eval sets" fail it on two
points: the labels are the judge's own opinion (so the set measures
agreement with yesterday's model, not correctness), and the gate threshold is
typed in as `0.9` or `0.0` because it looked reasonable.

This study demonstrates the whole loop on a real production gate:

- **Construct** a 45-case golden set from files the judge actually received
  (byte-hashable, seed-declared, no invented cases).
- **Label it independently of the judge** — face-embedding cosine, not model
  agreement — so the set can contradict the judge.
- **Prove the labels are separable**: same-person and different-person score
  distributions must not overlap, or the labels are noise.
- **Derive the gate threshold from measured variance** (a Wilson bound), not
  a round number.
- **Ship a harness a stranger can run** — offline, no API key, no GPU — and
  pin every property above with regression tests so the set cannot quietly
  drift back into an unnamed JSON blob.

The prior study (`case-studies/eval-pipeline-production.md`) showed the
gate's false-accept failure and its fix. This study is the artifact that
made that audit possible: the labeled set itself, given its canonical name,
made countable, and wired into a runnable gate.

## Methodology — what was done, why this approach?

### The corpus: what a golden set line must carry

`build_golden_set.py` promotes the audited corpus (`corpus_manifest.json`,
`n_items: 45`, seed 42) into `golden_set.jsonl` — one JSON object per line,
so the set is countable with `wc -l` and loadable with one line of Python.
Each line carries:

| Field | Why it is there |
|---|---|
| `id` | opaque case id (`ref_01`, `pos_01`…`pos_23`, `neg_01_01`…`neg_04_sheet`, `null_control`) |
| `class` + `expected_verdict` | the set exists to be RUN; a case with no expected verdict cannot gate |
| `framing` + `source_role` | how the image was produced, so the label's provenance is auditable |
| `sha256` + `bytes` | the hash of the exact bytes sent to the judge — the run is checkable without publishing the corpus |
| `label_metric`, `label_independent_of_judge`, `arcface_cos_to_reference`, `label_status` | the judge-free label check, per case |

The builder does not invent, re-decide, or inflate anything: it is a view
over the manifest plus `label_validation.json`, and it emits exactly what
was sent to the judge. Rebuilding is byte-identical (pinned by test).

### Composition — negative-enriched by construction

| Class | n | Framing | Expected verdict |
|---|---|---|---|
| reference | 1 | face crop of `subject_001`'s source panel | (reference image, not judged) |
| positive | 23 | renders of `subject_001` (4 LoRA probe + 15 stage-E grid + 4 smoke) | accept |
| negative — face crops | 16 | largest detected face from four other characters' face panels (4 each) | reject |
| negative — full sheets | 4 | the same four characters' complete anchor sheets | reject |
| null control | 1 | a 768×768 blue rectangle, no person in it | reject |

44 judged cases: 23 positives, 21 rejects. **Nearly half the set is
negative**, because a gate that has only ever seen positives is unmeasured —
the production gate in Case Study 5 had accepted 646 of 646 positives and no
negative had ever been offered to it. The null control exists so the gate
cannot pass by hallucinating a person in a colour field.

### Label independence: the property that makes it a golden set

Labels come from `label_validation.json`, computed with insightface **ArcFace
buffalo_l** cosine similarity to the reference embedding — taken from the
SOURCE detection, not a re-detection on the crop — with no judge model in
the loop. The separation check is **like-for-like face crops only** (a crop
against a full render is not a comparable pairing):

| Population | n scored | min | mean | max |
|---|---|---|---|---|
| same-person crops (`subject_001`) | 8 | 0.5406 | 0.5819 | 0.6146 |
| different-person crops (`char_a`–`char_d`) | 16 | −0.0283 | 0.1131 | 0.2458 |

**Separation margin 0.2948; the distributions do not overlap**
(`same_min > different_max`). Positives that are full renders are reported
separately (21 of 23 detectable, cos 0.0495–0.6869) and are deliberately
excluded from the margin. Three cases carry `label_status:
no_face_detected` — honestly recorded, not hidden (2 renders and the blue
rectangle).

### The threshold: derived from measured variance, never typed

`metrics.py::compute_thresholds()` computes the gate's pass bar at run time
from the recording of the arm expected to pass (`neutral_strictjson`: 0 false
accepts on 20 negatives, 20 true accepts on 23 positives):

- **max false-accept rate = 0.1611** — the Wilson 95% **upper** bound of a
  measured 0/20. Not 0.0: a 0/20 sample does not prove a zero rate, and a
  threshold of 0.0 is exactly the round number the rule forbids — it would
  fail an honest re-run that allowed one false accept in twenty, which is
  inside sampling noise.
- **min true-accept rate = 0.6787** — the Wilson 95% **lower** bound of a
  measured 20/23, so a gate cannot pass by rejecting everything.

Both bounds recompute identically on every run (pinned by test), and the
suite errors out rather than skipping if the golden set, the recorded judge
output, and the thresholds disagree. A gate that skips is not a gate.

### The harness: DeepEval, offline, stranger-runnable

`test_gate_golden_set.py` is a **DeepEval** (pytest-native) suite over the
golden set that replays the five recorded judge arms from
`raw/<arm>.jsonl` — 220 real judge calls (5 arms × 44 cases), parsed verdicts,
scores, latency and per-call image hashes. DeepEval's built-in metrics score
LLM *answers* against references; the thing under test here is a **binary
gate**, so the suite ships a custom metric (`BinaryGateAccuracyMetric`) that
per-restores the framework's role: metric protocol, test-case structure, the
pytest-native runner, and uniform aggregation. It makes **no model calls** —
no API key, no GPU, no fleet — so a reviewer can clone the repo and run the
whole gate in seconds:

```
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-eval.txt          # DeepEval 4.3.6, ~22 s clean install
python3 -m pytest test_gate_golden_set.py -v  # 11 passed in ~0.03 s
python3 -m pytest test_golden_set.py -v       # 11 passed in ~0.02 s (stdlib-only guard suite)
```

If DeepEval is absent the suite SKIPS with the install line rather than
exploding at collection — measured, because a stranger's first `pytest` run
returning a module-not-found error reads as "the suite is broken".

The set is deliberately **countable, hashable and re-runnable**; the CI gate
shape it feeds is `pytest -q` in any runner, exit code as the verdict.

## Results — table of metrics, raw numbers

### The artifact, measured

| Property | Value |
|---|---|
| `golden_set.jsonl` | 45 lines (44 judged + 1 reference), sha256 `6234316b…c7fb8d` of the file as committed |
| Image payload covered | 57,617,233 bytes across 45 cases, every one sha256-identified |
| Expected verdicts | accept 23 · reject 21 · reference 1 |
| Label independence | ArcFace cosine, judge-free; margin 0.2948, overlap = False |
| Manifest agreement | ids and sha256s match `corpus_manifest.json` 1:1, order preserved |
| Determinism | rebuild is byte-identical (pinned by test) |
| Builder self-audit | `python3 build_golden_set.py --check` → `OK 45 items … labels independent of the judge` |

### The gate, replayed against the set

From `results.json` (the same recording the DeepEval suite replays):

| Arm (prompt × output format) | false-accept / 20 negatives | true-accept / 23 positives | precision | vs derived bar (FA ≤ 0.1611, TA ≥ 0.6787) |
|---|---|---|---|---|
| production prompt × one-line | 20 (100%) | 23 (100%) | 0.535 | **FAILS** — the suite says so by name |
| production prompt × strict JSON | 16 (80%) | 23 (100%) | 0.590 | **FAILS** |
| production prompt × replicate | 17 (85%) | 23 (100%) | 0.575 | **FAILS** |
| neutral premise × one-line | 0 (0%) | 17 (73.9%) | 1.0 | passes the FA bar; TA 0.739 ≥ 0.679 |
| neutral premise × strict JSON | 0 (0%) | 20 (87.0%) | 1.0 | **passes both bars — the working gate** |

### What the suite locks down (22 tests total, 11 + 11)

- The production prompt **must fail** the derived threshold; a future edit
  that hard-codes `0.0` or any round number fails `test_the_thresholds_are_derived_not_typed`
  (verified by injecting the round number and watching the suite fail).
- Every one of the 44 golden cases is scored per arm; a case missing from
  the recording errors the suite instead of shrinking the denominator.
- The null control is rejected by the passing arm and (with the production
  premise) accepted by it — the premise bug stays pinned in CI shape.
- `test_golden_set.py` (stdlib-only) pins countability, uniqueness of ids
  and sha256s, manifest agreement, label independence, negative enrichment,
  class separability, determinism, and — as a discoverability regression —
  that the published prose actually names the golden set.

### Honest position against the market band

The market's advice says 50–200 cases; this set has **44 judged cases**.
It is reported as 44, not rounded up to the band. The property that makes it
worth more than a padded 200 is the composition: 21/44 are negatives, every
label is validated independently of the judge, and every case carries the
hash of the exact bytes a real judge saw.

## Lessons — what worked, what didn't

1. **Worked: labels outside the judge.** The single design decision that
   made the audit possible. If the labels had been "what the judge said",
   the 100% false-accept finding in Case Study 5 would have been
   unobservable.
2. **Worked: upper-bound, not point-estimate, thresholds.** 0/20 does not
   mean 0%. The Wilson upper bound (0.1611) is what a re-run has to beat,
   and it is defensible in a design review; a typed 0.0 is indefensible and
   fails on sampling noise.
3. **Worked: the suite caught four of my own bugs** while it was being
   written (DeepEval `context` must be a list of strings; a 4.3.6 builder
   quirk; an arm-id typo that silently matched zero cases; a skip-that-
   should-be-an-error). A harness a stranger can run is also a harness that
   argues back.
4. **Didn't work: 2 renders have no detectable face.** `no_face_detected`
   is recorded per case rather than dropped — but it means 2 of the 23
   "positive" labels are asserted by provenance, not by the embedding
   check. The count that is embedding-validated is 42 of 45.
5. **Crop-to-render pairing is not a like-for-like comparison.** The first
   pass of the label check mixed framings and produced a meaningless
   margin; the split (crops in the margin, renders reported separately) is
   what made the separability claim true.
6. **Naming is part of the artifact.** For weeks this file existed as
   `corpus_manifest.json` — measurable, re-runnable, and invisible to every
   search for "golden set". The fix was not to rename prose to match the
   keyword; it was to promote the corpus to a first-class file and pin it
   with tests, so the name became true. One of the 11 guard tests exists
   solely so the word cannot silently disappear again.

### What this study does NOT claim

- **No human labels.** The independent check is a face-embedding metric, not
  a human identity judgement, and no second judge was run. Agreement with
  humans is unmeasured here (Case Study 3 measured judge-vs-human on n=8;
  this set was not human-labeled).
- **Not the 50–200 band.** 44 judged cases, stated plainly.
- **No CI workflow is wired in this repo yet** — the gate ships as a
  pytest-native suite (the shape a CI gate takes, exit code as verdict);
  the repo's GitHub Actions currently deploy the site only.
- **Thresholds are derived for the measured recording.** Re-running the
  judge on fresh calls re-derives different bounds; that is intended.
- **One gate, one judge.** A binary identity gate on a frozen local VLM; not
  a general-purpose eval platform.

---

## Cross-references

- `case-studies/eval-pipeline-production.md` — the gate audit this set made
  possible; same corpus, same recording.
- `case-studies/multimodal-judge-comparison.md` — judge-vs-human agreement
  at n=8, the comparison this study explicitly does not claim.
- Repo: `runs/eval-pipeline-production/README.md` — exact re-run commands.

## Artifact — paths to data, code, weights, output

```
runs/eval-pipeline-production/
├── golden_set.jsonl           # THE golden set — 45 lines, one per case
├── build_golden_set.py        # promotes the corpus manifest to the set (--summary, --check)
├── test_golden_set.py         # 11 stdlib-only regression tests (countable, hashed, labelled, named)
├── metrics.py                 # DeepEval custom metric + variance-derived threshold computation
├── test_gate_golden_set.py    # 11-test DeepEval suite over the golden set (offline replay)
├── requirements-eval.txt      # DeepEval 4.3.6 + pytest — the whole install is one line
├── corpus_manifest.json       # n_items=45, seed 42, sha256 of exact bytes sent
├── label_validation.json      # the independent ArcFace label check
├── results.json               # the 5-arm recording the suite replays
├── raw/                       # 5 arm JSONL × 44 calls — per-example judge responses
└── README.md                  # re-run commands + what each file is
```

No model weights are produced or required by this study. The judge is the
frozen open-weights VLM documented in Case Study 5; the suite replays its
recorded responses, so **no judge server is needed to run the gate**.

## Sanitization note

- Character identifiers appear only as `subject_001` / `char_a`–`char_d`;
  a grep of this document for internal identifiers returns 0 matches
  (verified at write time).
- No absolute paths, hostnames, IPs, keys or image bytes are published;
  every case is identified by its sha256.
- The only quoted artefacts are counts, scores and hashes.

---

## Footer

| Field | Value |
|---|---|
| Golden set | 45 cases (23 positive / 20 negative / 1 null control / 1 reference), seed 42 |
| Label check | ArcFace buffalo_l cosine, independent of the judge; margin 0.2948, no overlap |
| Derived thresholds | max false-accept 0.1611 (Wilson upper, 0/20) · min true-accept 0.6787 (Wilson lower, 20/23) |
| Gate outcome | production arm fails (20/20 false-accept); neutral × strict-JSON passes (0/20, 20/23) |
| Harness | DeepEval 4.3.6 + pytest; 22 tests; offline, ~0.05 s, no key/GPU/fleet |
| Status | written 2026-11-30; every number regenerable from the committed artifacts listed above |

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 02 — Golden-Set Curation & Wilson CI Threshold Sheet](../docs/templates/02-golden-set-curation-and-wilson-gate.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 2 — Proprietary Data Golden-Set Curation](../docs/onsite-enterprise-ai-eval-practice.md#part-2-golden-sets)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
