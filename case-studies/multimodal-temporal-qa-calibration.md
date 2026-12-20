# Case Study 12 — Identity Consistency & Temporal Drift Evaluation for Generative Video Pipelines

**Audience:** Staff / Principal AI Evaluation Engineer, Multimodal Eval & Computer Vision QA hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-03
**Repo path:** `case-studies/multimodal-temporal-qa-calibration.md`
**Artifact path:** `runs/multimodal-temporal-qa/` — `eval_video_qa.py`, `results.json`, `raw/clips.jsonl`, `test_multimodal_temporal_qa.py`, `README.md`

> **Sanitization note:** All production failure measurements (`+50`-point identical-clip score swing, `0.34` ArcFace median passing a 3-frame VLM check, `5.17 s` short-clip EOF bug, `1 px` vs `2 px` stereo parallax disparity) are framed in domain-agnostic generative-video QA terms (`subject_a`, `decoy_1`–`decoy_3`). No private media, internal hostnames, or LAN addresses are included.

---

## Context — what skill does this demonstrate?

Evaluating generative video pipelines is fundamentally harder than single-image QA because **the evaluator itself can fail silently** in four distinct ways observed in production:

1. **Non-Deterministic Score Corruption (`+50`-Point Identical-Clip Swing):** In our live video QA pipeline, the exact same rendered clip scored **`identity = 50`** at `04:08` and **`identity = 100`** at `04:27` — a **50-point swing on unchanged bytes**. Root cause: a module-global scratch directory (`TMP`) where concurrent QA runs overwrote each other's extracted `roster/f%02d.jpg` frames mid-evaluation.
2. **Sparse-Frame VLM Blindness:** A legacy 3-frame VLM identity check passed clips whose identity drifted across the timeline (`4/8` frames missing a detectable face; ArcFace median cosine `0.34` against a `0.55` threshold), as well as frozen stills and magenta color-shifted frames.
3. **Uncalibrated VLM Judges:** Without a built-in negative control, an always-pass VLM judge silently rubber-stamps broken renders.
4. **Stereo Geometry Gate Aliasing & Short-Clip Crashes:** A stereoscopic side-by-side (SBS) parallax verifier stepped by `2 px` over `±20 px`, skipping odd-pixel disparities (`3 px`) and falsely flagging genuine stereo renders as flat (`gain = 0.000`), while a hardcoded `6.0 s` probe timestamp crashed on `5.17 s` (`124`-frame @ 24 fps) clips.

This case study turns all four evaluator failures into a **measurable, offline-reproducible calibration harness** (`seed = 42`, zero GPU/API spend) with dual negative controls and explicit sensitivity/specificity bounds.

---

## Methodology — what was done, why this approach?

### 1. Seven-dimension weighted rubric + dual negative controls

Production video QA scores seven weighted dimensions (`identity 25`, `consistency 15`, `motion 15`, `anatomy 15`, `color 10`, `framing 10`, `technical 10`; `>= 80` & no dimension `FAIL` → `ACCEPT`; `60–79` → `RETRY`; `< 60` → `REGENERATE`; `< 40` or identity `FAIL` → `ESCALATE`), anchored by two mandatory negative controls:

- **3-Decoy Identity Roster Control:** Every clip's 8 extracted frames are embedded and compared against the target reference (`subject_a`) **and** three orthogonal decoys (`decoy_1`–`decoy_3`). Passing requires `median_cos >= 0.55`, `pass_ratio >= 0.60`, and `roster_margin (target − max_decoy) > 0.15`.
- **Hue-Shift Magenta Calibration Control:** Every run injects a synthetic `+75°` magenta-shifted frame and requires the color VLM judge to reject it. If a degenerate judge passes the broken control frame, the entire VLM verdict is **voided** (*"a judge that cannot fail a broken frame cannot pass a good one"*).

### 2. Offline 40-clip defect benchmark + concurrency & stereo geometry controls

- **Concurrency Isolation Benchmark:** Reproduces interleaved frame writes to a shared `TMP` directory (`50.0`-point swing on identical clip) vs per-run isolated `tempfile.mkdtemp()` across 5 trials (`0.0` variance).
- **40-Clip Temporal QA Suite (`5` classes × `8` clips × `8` frames):** Compares the legacy 3-frame VLM gate against the calibrated multi-frame embedding + motion + color gate across `clean_pass`, `temporal_drift` (first 3 frames match, last 5 drift), `wrong_subject_decoy`, `frozen_still` (`motion_delta < 8.0`), and `color_artifact`.
- **Stereo Parallax Geometry Gate (`256×256` textured stereo pairs):** Compares `2 px` step (`±20 px`) vs `1 px` step (`±30 px`) horizontal MAE shift search (`PASS` iff `best_shift != 0` and `gain > 0.02`) across `0 px` mono, `3 px` odd stereo, and `6 px` even stereo frames, plus duration clamping (`min(T, 0.9 × duration)`).

---

## Results — table of metrics, raw numbers

### 1. Temporal QA Sensitivity & Specificity by Defect Type (`n = 40` clips, `raw_sha256: fa93579c3512`)

| Clip Defect Class | n | Expected | Legacy 3-Frame VLM | Calibrated Multi-Frame Gate | Calibrated 95% Wilson CI |
|---|---:|---|---:|---:|---|
| `clean_pass` (specificity) | 8 | `ACCEPT` | 8/8 (100.0%) | 8/8 (100.0%) | [0.6756, 1.0000] |
| `temporal_drift` (frames 4–8 drift) | 8 | `REJECT` | 0/8 (0.0%) | 8/8 (100.0%) | [0.6756, 1.0000] |
| `wrong_subject_decoy` (3-decoy roster) | 8 | `REJECT` | 0/8 (0.0%) | 8/8 (100.0%) | [0.6756, 1.0000] |
| `frozen_still` (`motion < 8.0`) | 8 | `REJECT` | 0/8 (0.0%) | 8/8 (100.0%) | [0.6756, 1.0000] |
| `color_artifact` (hue shift) | 8 | `REJECT` | 0/8 (0.0%) | 8/8 (100.0%) | [0.6756, 1.0000] |
| **Combined Defect Sensitivity (`n = 32`)** | **32** | **`REJECT`** | **0/32 (0.0%)** | **32/32 (100.0%)** | **[0.8928, 1.0000]** |

### 2. Concurrency Isolation (`TMP` Race) & Judge Calibration Controls

| Control / Measurement | Legacy Pipeline | Hardened Pipeline | Result |
|---|---:|---:|---|
| Identical-clip identity score (`Run 1` vs `Run 2`) | `50.0` vs `100.0` (**50.0-pt swing**) | `100.0` × 5 trials (**0.0 variance**) | **PASS (race eliminated)** |
| Hue-shift magenta control (`+75°`) | No control | Calibrated rejects; degenerate voided | **PASS** |
| Short-clip probe clamp (`5.17 s` clip, `6.0 s` default) | `6.0 s > 5.17 s` (EOF crash) | `min(6.0, 0.9 × 5.17) = 4.653 s` | **PASS (in bounds)** |

### 3. Stereo Parallax Geometry Gate (`1 px` vs `2 px` Disparity Search)

| Stereo Control | Expected | Legacy `2 px` Step (`±20 px`) | Hardened `1 px` Step (`±30 px`) |
|---|---|---|---|
| Mono (`0 px` shift) | `FAIL` | `shift=0 px, gain=0.000` → `FAIL` | `shift=0 px, gain=0.000` → `FAIL` |
| Odd stereo (`3 px` shift) | `PASS` | `shift=-2 px, gain=0.003` → **`FAIL` (false flat!)** | `shift=3 px, gain=1.000` → **`PASS`** |
| Even stereo (`6 px` shift) | `PASS` | `shift=6 px, gain=1.000` → `PASS` | `shift=6 px, gain=1.000` → `PASS` |

In live production, switching from `2 px` to `1 px` step search recovered a genuine stereo render from `best_shift = 0 px, gain = 0.000 (FAIL)` to `best_shift = 3 px, gain = 0.043 (PASS)` on the exact same frames.

---

## Lessons — what worked, what didn't

### What worked

- **Isolating scratch state per evaluation run:** Replacing a shared module-global `TMP` path with per-run `tempfile.mkdtemp()` (plus serialized GPU execution) eliminated the 50-point non-deterministic identity score swing completely (`var = 0.0`).
- **Objective signals + VLM negative controls:** Pairing per-frame embedding cosines and a 3-decoy roster with a mandatory hue-shift control catches both subtle mid-clip temporal drift (`0/8 -> 8/8`) and degenerate always-pass VLM judges.
- **Testing odd-pixel geometry edge cases:** Stepping a disparity search by `2 px` silently breaks every odd-pixel stereo baseline; `1 px` step search over `±30 px` costs negligible CPU time and eliminates aliasing.

### What this study does NOT claim (explicit limits)

- **Synthetic embeddings vs in-the-wild video occlusions:** The 40-clip offline harness uses deterministic 32-dim unit embeddings and synthetic `256×256` stereo textures so any reviewer can verify the calibration math in `<0.4 s` with zero GPU. Real production video introduces partial face occlusion, motion blur, and lighting shifts that widen the embedding variance.
- **Hue-shift control checks gross VLM degeneracy, not subtle aesthetic drift:** Rejecting a `+75°` magenta frame proves the VLM is not rubber-stamping, but does not measure fine-grained anatomical or lighting sensitivity — which is why per-frame embedding and motion checks remain primary gates.
- **Small per-class denominators (`n = 8` per defect type):** Individual defect-class Wilson lower bounds are `0.6756` (combined defect sensitivity `n = 32` lower bound is `0.8928`); production release monitoring should accumulate `n >= 100` clips per defect stratum.

---

## Artifact — paths to data, code, weights, output

```
runs/multimodal-temporal-qa/
├── README.md                          # Reproduction commands and scope
├── eval_video_qa.py                   # TMP race, 40-clip QA, hue control, stereo parallax
├── results.json                       # Aggregate metrics, Wilson CIs, production figures
├── test_multimodal_temporal_qa.py     # 4 pytest regression tests (0.38s offline)
└── raw/
    └── clips.jsonl                    # All 40 per-clip measurements and verdicts
```

Reproduce offline (no API key, no GPU, `<1s`):

```bash
python3 runs/multimodal-temporal-qa/eval_video_qa.py
pytest runs/multimodal-temporal-qa/test_multimodal_temporal_qa.py -v
```

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 01 — Day-1 VPC Intake & OTel Schema](../docs/templates/01-day1-vpc-intake-and-otel-schema.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 1 — Day-1 Security, Access & Telemetry Intake](../docs/onsite-enterprise-ai-eval-practice.md#part-1-intake)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
