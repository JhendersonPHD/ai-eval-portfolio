# decoy-roster-identity-gate — CS 15

Offline evaluation of the **identity gate** in generative-video QA: the
single-reference baseline, the decoy roster, and the attribute-grounded
VLM judge.

## What this measures

The GATE — the decision logic that decides "is the subject in this frame the
target?". The frame corpus is synthetic unit vectors built from an explicit
reference factor model, so every cosine is exact by construction.

It does **not** measure a face-embedding model's accuracy, and it reads no
image, no video and no likeness. Every id here is a synthetic role
descriptor (`target_ref`, `decoy_1_ref`, `subject_e_ref`, …).

## Reproduce

```bash
python3 eval_decoy_roster.py                    # writes results.json + raw/
pytest test_decoy_roster.py -v                  # 26 tests, offline
```

No API key, no network, no GPU. Runs in under a second. The output is
byte-for-byte reproducible — `test_the_harness_round_trips_byte_for_byte`
asserts it.

## The finding

A wrong-identity clip that scores **`0.92`** against the single reference is
**accepted by the naive gate** (`8/8` frames, clip ACCEPTED). The same clip
is rejected by all three stronger instruments:

| Instrument | Frames accepted | Clip |
|---|---:|---|
| Single reference (`>= 0.75`) | **8 / 8** | **ACCEPTED** |
| Decoy roster | 0 / 8 | rejected |
| Attribute-grounded VLM judge | 0 / 8 | rejected |
| Combined | 0 / 8 | rejected |

Clip-level false-accept rate across the whole corpus: single reference
**1.0000** (5 of 5 wrong clips accepted), decoy roster **0.4000**, extended
roster **0.0000**, attribute judge **0.0000**, combined **0.0000**.

Frame-level ROC AUC: single reference **0.5242**, decoy roster **0.7984**,
attribute judge **0.9250**, extended roster **1.0000**, combined **0.9000**.

## The honest limits

1. **The shipped roster's residual failure is COVERAGE, not the algorithm.**
   The roster comparison cannot rank a subject the roster does not contain.
   Two of the five wrong clips depict subjects outside the shipped roster;
   an extended roster that covers the whole cast catches **5/5**.
2. **The attribute judge is fragile on a true attribute collision.** The
   colliding subject carries the target's *verified* hair **and** eye colour,
   so a perfect VLM would accept it. It is rejected in this corpus only
   because the VLM misread an attribute in 2 of 8 frames. The extended
   roster rejects it structurally. Roster coverage, not judge accuracy, is
   the load-bearing mitigation.
3. **The combined gate costs one true positive.** A correct subject rendered
   below the absolute threshold (`0.700`) is rejected by the combined gate
   and accepted by the roster and the attribute judge. That trade — one
   false reject for zero false accepts — is stated, not hidden.
4. **The attribute judge is only worth what the VLM is worth.** At a 10%
   misidentification rate the judge stops rejecting the clip. The sweep is
   in `results.json`.

## Negative controls

| Control | Result |
|---|---|
| Degenerate always-accept judge | accepts `8/8` — the study's judge is not trivially permissive |
| **The same ranking algorithm on a roster WITHOUT the rival the clip depicts** | **accepts `8/8`** — the decoy roster's power comes from *which* decoys are in it |
| One-member roster vs the single-reference baseline | agrees frame for frame `8/8` — the decoys are what change the verdict |

## Files

| File | What |
|---|---|
| `eval_decoy_roster.py` | the harness |
| `results.json` | ROC + AUC, clip/frame confusion, coverage counterfactual, VLM sweep, controls |
| `raw/frames.jsonl` | all 88 frames: cosines, attributes, readings, verdicts |
| `raw/clips.jsonl` | all 11 clips: per-instrument verdicts |
| `test_decoy_roster.py` | 26 regression tests |

`raw_sha256: cfb3976427a0` · `clip_sha256: 7984f90427f8`
