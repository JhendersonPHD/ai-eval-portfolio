# runs/eval-pipeline-production

Companion artifact for the case study
`case-studies/eval-pipeline-production.md`.

## What it is

A reproduction of the **production identity-gate audit**: the gate that had
recorded 646 accepts and 0 rejects on disk was measured against a corpus it
had never been tested on — images of a *different* person — plus a null
control (an image with no person in it).

The headline result: **the gate's prompt asserted the answer.** With the
production prompt the gate accepts **20/20 negatives** and calls a blue
rectangle `SAME - 98`. With a neutral premise it accepts **0/20** and calls
the same blue rectangle `DIFFERENT`. Only the prompt changed.

This directory holds the artifact for that measurement: the aggregate
`results.json`, the raw per-call responses for every arm, the corpus
manifest, the independent label validation, and the config that pins the
exact prompts and the decision rule.

## Files

| File | Purpose |
|---|---|
| `subset_config.json` | Corpus sizes, the seed, all five prompt texts, the decision rule, the judge protocol. |
| `results.json` | The aggregate: per-arm false-accept / true-accept / precision, the label validation, the order-swap control, the throughput benchmark, and the judge-call accounting. |
| `corpus_manifest.json` | Every file sent to the judge, by opaque id + sha256 of the exact bytes sent. No paths, no names, no image bytes. |
| `golden_set.jsonl` | **The golden set, one line per case**: id, class, expected verdict, framing, source role, the sha256 of the exact bytes sent, and the independent ArcFace label. 45 lines (44 judged + 1 reference). Rebuild with `python3 build_golden_set.py`; verify with `--check`. |
| `label_validation.json` | The independent ArcFace label check: per-item cosine to the reference, and the class separation margin. |
| `raw/<arm_id>.jsonl` | One JSONL line per judge call: the prompt, the raw response, the parsed verdict and score, the decision, the latency, the token counts, and the image sha256. |
| `arm_summaries.json` | Per-arm wall time, throughput, latency percentiles and token means. |
| `order_swap.json` | The order-swap control: the verdict with the two images in each order. |
| `throughput_benchmark.json` | The worker-scaling benchmark (1 / 4 / 8 workers). |
| `path_index.json` | Every path the case study cites, by role path, with the lane it lives in and the sha256 of the file it resolves to. |
| `gate_audit.py` | The harness: builds the corpus, validates the labels, runs the arms, writes the artifacts. |
| `build_golden_set.py` | Emits `golden_set.jsonl` from `corpus_manifest.json` + `label_validation.json`. `--summary` prints the counts, `--check` asserts the manifest agrees and that the labels are independent of the judge. It derives nothing and invents nothing: every label comes from the judge-independent ArcFace check. |
| `test_gate_golden_set.py` | **The eval suite** (DeepEval, pytest-native): runs the golden set against the recorded judge output and judges each arm against a **threshold derived from the measured variance**, not a round number. Offline: no model calls, no API key, no GPU. |
| `metrics.py` | The DeepEval custom metric (`BinaryGateAccuracyMetric`) plus the Wilson-variance threshold computation. |
| `requirements-eval.txt` | `pip install -r requirements-eval.txt` — DeepEval 4.3.6 (installs in ~22s in a clean venv) + pytest. |
| `test_golden_set.py` | 11 deterministic tests pinning the golden set's own properties (valid JSON, unique ids/sha256s, manifest agreement, judge-independent labels, negative-enriched, no class overlap, byte-identical rebuild). |

## The arms

A 2×2 factorial over **premise** (leading vs neutral) × **output format**
(one-line vs strict JSON), plus one independent replicate. The factorial is
the point: it separates "the prompt asserts the answer" from "the output
format made the model stricter", which a bare A/B cannot do.

| Arm | Premise | Format | False-accept | True-accept | Null control |
|---|---|---|---|---|---|
| `production_oneline` | leading | one-line | **20/20** | 23/23 | `SAME - 98` |
| `production_strictjson` | leading | strict JSON | 16/20 | 23/23 | `SAME - 100` |
| `production_replicate` | leading | strict JSON | 17/20 | 23/23 | `SAME - 100` |
| `neutral_strictjson` | neutral | strict JSON | **0/20** | 20/23 | `DIFFERENT` |
| `neutral_oneline` | neutral | one-line | **0/20** | 17/23 | `DIFFERENT` |

Changing only the output format moves the false-accept rate from 20/20 to
16/20. Changing the premise moves it to 0/20. **The premise is the cause.**

Two honest caveats the artifact records rather than hides:

- **The neutral premise costs true-accepts.** 23/23 → 20/23 (strict JSON)
  and → 17/23 (one-line). A neutral prompt makes the judge reject some
  genuine positives. The fix is not free; it trades a false-accept problem
  for a false-reject problem.
- **The judge is not deterministic.** The two leading-premise strict-JSON
  runs differ (16/20 vs 17/20) at temperature 0. Treat single-arm numbers
  as ±1 item.

## Run the eval suite (no judge, no corpus, no API key)

The suite below is the **harness someone else can run**. It replays the
recorded judge output in `raw/` against the golden set, using DeepEval
(pytest-native), and judges each arm against a threshold computed from the
measured variance at run time.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-eval.txt          # DeepEval 4.3.6, ~22s
python3 -m pytest test_gate_golden_set.py -v   # 11 passed in ~0.03s
```

No model calls. No API key. No GPU. No private corpus — the judge responses
are already recorded, with the sha256 of the exact image bytes sent, so the
evaluation is reproducible from the published bytes alone.

**What it asserts:**

| assertion | what it proves |
|---|---|
| the golden set and the recorded judge output agree, for every arm | no case was silently skipped |
| the threshold is **derived, not typed** | a hard-coded `0.0` fails the suite (a round number is exactly what the market's rule forbids) |
| the derived threshold is reproducible | the computation is deterministic |
| every golden case is scored by the metric | the metric covers the whole set, not a sample |
| each arm clears the threshold **iff its premise is neutral** | the finding is executable, not a claim in prose |
| the production prompt fails the threshold | the headline finding, as an assertion |
| the null control is rejected by the neutral arm | the gate can say "no" |
| the production premise accepted the null control | the other half of the finding |

**The threshold, derived:** the Wilson 95% **upper** bound of the measured
false-accept rate on the 20 negatives (0/20 → **0.1611**) as the maximum
allowable false-accept rate, and the Wilson 95% **lower** bound of the
measured true-accept rate (20/23 → **0.6787**) as the minimum allowable
true-accept rate. A round number would be `0.0` or `0.05`; `0.1611` is what
the measurement supports.

> **A note on what DeepEval is doing here.** This is a **custom** DeepEval
> metric, not a built-in one. DeepEval's built-ins score an LLM *answer*
> against a reference; the thing under test is a binary gate whose label is
> known for every case, and whose failure mode is a false *accept* of a
> negative. The framework supplies the metric protocol (`score` / `success` /
> `reason`), the pytest-native runner and the uniform aggregation; the Wilson
> variance threshold is our own statistical post-processing, computed in
> `metrics.py`. Neither the custom metric nor the variance threshold is a
> native DeepEval feature.

## How to reproduce

The corpus lives in private lane storage (the images are not published), so
re-running needs the private corpus config. Everything else is in this
directory.

```bash
# 0. the judge must be up: a local llama.cpp server serving
#    qwen3-vl-8b-abliterated on 127.0.0.1:8003
curl -s http://127.0.0.1:8003/v1/models | head -c 200

# 1. rebuild the corpus (crops the negative faces, builds the null control)
#    and validate the labels with the independent ArcFace metric
python3 gate_audit.py --config <private corpus config.json> \
    --out-dir . --phase build

# 2. run all five arms against the live judge -> raw/<arm_id>.jsonl
python3 gate_audit.py --config <private corpus config.json> \
    --out-dir . --phase judge

# 3. recompute results.json from the raw JSONL + the label validation
#    (no judge calls; this is the step a reviewer re-runs)
python3 gate_audit.py --config <private corpus config.json> \
    --out-dir . --phase aggregate
```

**Step 3 is the offline reproducibility claim.** Given the same
`raw/*.jsonl` and `label_validation.json`, it regenerates `results.json`.
Step 2 is the live claim: given the same corpus and the same judge build, it
regenerates `raw/*.jsonl`.

### What a reviewer can rely on

- The **whole of `results.json`** is reproducible offline from the
  committed `raw/` files plus `label_validation.json`,
  `arm_summaries.json`, `throughput_benchmark.json` and `order_swap.json`.
  Verified: running `--phase aggregate` in a clean checkout of this tree
  regenerated `results.json` **byte-identically** to the committed file.
- The **per-call raw responses** are committed (5 arms × 44 calls = 220
  lines), so the false-accept counts can be recounted by hand from the
  JSONL without any tooling.
- The **corpus** can be verified against the private corpus by sha256: every
  item in `corpus_manifest.json` carries the sha256 of the exact bytes that
  were sent to the judge.
- Every path the case study cites is listed in `path_index.json` with its
  sha256, so the citations are checkable without the absolute locations
  being published.

### What a reviewer cannot do here

- **Re-run the judge without the private corpus config.** The images are not
  vendored into this repository.
- **Expect byte-identical raw responses.** The judge is a llama.cpp server
  with continuous batching; token-level output varies with batch
  composition. The verdicts are stable across runs; the exact strings are
  not. This is why the replicate arm exists and why it is published.

## Sanitization note

- Character identities are replaced with `char_a`..`char_d` and
  `subject_001`. The real mapping is held in the private corpus config.
- A grep over this tree for the real character names, for `/home/…` paths,
  and for the internal lane directory names returns **0 matches**
  (verified at write time).
- No image bytes are published. No adult-content specifics appear in any
  prompt or response; the quoted judge responses are verdict strings about
  facial identity.
- The corpus is a mixed set of stylized character renders. Only the face
  crops and identity verdicts are published.

## Honest scope notes

- **n=20 negatives.** Enough to establish a large failure, not enough to
  characterise the fixed gate's own false-accept rate precisely: 0/20 has a
  95% Wilson upper bound of **0.1611**, so the fixed gate is *probably* far
  better than 16% but not *proven* near zero. Characterising it properly
  needs n ≥ 200 negatives.
- **One judge, one prompt family, one corpus.** The transferable claim is
  about method, not about effect size.
- **No human labels.** The labels are biometric (ArcFace), a good proxy for
  "same face" but not the same as a human identity judgement. No second
  judge was run against the same corpus, so there is no inter-judge
  agreement number.
- **The throughput numbers are contended.** The judge server on this host
  runs with `-np 2` (three or more concurrent slots have crashed it with CUDA
  errors), and it was serving other fleet traffic during the measurement, so
  the benchmark reports a contended rate rather than a capacity ceiling.
  See `results.json` → `throughput_benchmark`.
