# Dataset Card — L3 Portfolio Eval Datasets

Status: measured 2026-12-31 against the files below. Counts are live
measurements, not targets. Where a collection has no manifest yet, this
card says so instead of inventing one.

This repo does not ship one unified dataset. It ships three collections
with different jobs:

| Collection | Location | Job |
|---|---|---|
| Golden set | `runs/eval-pipeline-production/golden_set.jsonl` | Labelled face-identity verdicts for the eval-pipeline-production run |
| Ops eval examples | `ops/evals/*.jsonl` | Small worked examples per CUA / trajectory / tool-call eval |
| Tool fixtures | `tools/*_example.json` | Synthetic input fixtures, one per tool (schema in `docs/FIXTURE-SCHEMA.md`) |

## Task counts (measured)

| Collection | Count |
|---|---|
| Golden set rows | 45 (1 `reference`, 23 `positive`, 20 `negative`, 1 `null_control`) |
| `ops/evals/*.jsonl` files | 13 files, 81 lines total |
| `tools/*_example.json` files | 104 (all parse as JSON; see `docs/FIXTURE-SCHEMA.md`) |
| `fixtures/**/*.jsonl` files | 7 |

Golden-set class balance is deliberate: positives and negatives are near
parity (23 vs 20) so a judge that always says "accept" or always says
"reject" scores ~50%, not a flattering number. The single `reference`
row anchors the cosine computation; the single `null_control` row checks
that an empty / absent subject is not hallucinated into a match.

## Schema fields

### Golden set (`runs/eval-pipeline-production/golden_set.jsonl`)

One JSON object per line. 11 distinct fields observed across the 45 rows:

| Field | Meaning |
|---|---|
| `id` | Row id, e.g. `ref_01`, `pos_01`, `neg_01` |
| `class` | `reference` / `positive` / `negative` / `null_control` |
| `expected_verdict` | Ground-truth verdict the judge must produce |
| `framing` | `face_crop` (reference) or `render` (candidates) |
| `sha256` | Content hash of the source image bytes |
| `bytes` | Source image size in bytes |
| `arcface_cos_to_reference` | ArcFace `buffalo_l` cosine to the reference embedding |
| `label_metric` | How the label was produced (source-detection embedding, not re-detected on the crop) |
| `label_independent_of_judge` | `true` — labels do not come from the model being judged |
| `label_status` | `ok` when the label computation succeeded |
| `source_role` | Human description of the source image's role |

Key invariant: `label_independent_of_judge` is `true` on every row. A
label derived from the judge itself would make the eval circular.

### License manifest (`scripts/dataset_license_check.py`)

Datasets are described by a JSON manifest — an array, or
`{"datasets": [...]}` — one object per dataset:

| Field | Required | Rule |
|---|---|---|
| `name` | yes | Non-empty string |
| `license` | yes | SPDX id from the script's `KNOWN` set (`MIT`, `Apache-2.0`, `BSD-3-Clause`, `CC0-1.0`, `CC-BY-4.0`, `CC-BY-SA-4.0`, `CC-BY-NC-4.0`, `GPL-3.0-only`, `GPL-3.0-or-later`, `LGPL-3.0-only`, `MPL-2.0`, `Unlicense`, `proprietary`, `custom`) |
| `attribution` | yes | Non-empty string naming who to credit |
| `source_url` | yes | `http(s)` URL |

Unknown licenses are errors, not guesses — add the id to `KNOWN` in the
script when a new one appears. Exit codes: `0` all valid, `1` any law
broken, `2` input problem.

### Tool fixtures

See `docs/FIXTURE-SCHEMA.md` for the four archetypes. In short: optional
`schema: l3-portfolio/<slug>/v<digit>`, plain JSON numbers, no envelope
wrapper, synthetic values only.

## Licensing

- **Code and fixtures in this repo:** as declared in the repo root
  license file; fixtures are synthetic, so no third-party data rights
  attach to them.
- **Golden set:** labels are computed from source images by the
  `label_metric` recorded per row. The card records the metric, not a
  blanket license claim — check the source image's license before
  reusing a row outside this repo.
- **External datasets used by tools** (e.g. `gsm8k-style` prompts in the
  contamination matrix): recorded per-run in `runs/<run>/result.json`;
  validate any new manifest with `scripts/dataset_license_check.py`
  before committing it.

## Contamination checks

Three complementary checks, all stdlib/offline:

1. **N-gram overlap matrix** — `tools/dataset_contamination_matrix.py`.
   Measured run `runs/dataset-contamination-matrix/`: 4 prompts × 2
   corpora = 8 pairs, threshold 10.0% (inclusive), verdict `FAIL`
   (clean 4 / light 1 / contaminated 3; worst pair `gsm8k-style-02` ×
   `book-corpus` at 66.7% max n≥2 overlap). A `FAIL` here is a finding,
   not a bug — it flags prompts whose wording appears in the training
   corpus, so scores on them may be memorised rather than reasoned.
2. **Near-duplicate clustering** — `tools/dataset_leakage_clusterer.py`
   (Jaccard similarity over JSONL rows; `--min-jaccard`,
   `--max-dup-rate`).
3. **Split leakage audit** — `tools/split_leakage_audit_md.py` checks
   train/eval splits for shared rows.

Contamination is reported, never silently fixed: a contaminated prompt
stays in the set with its overlap recorded, so results stay comparable
across runs.

## Sample verification commands

Run from the repo root (`l3-portfolio/ai-eval-portfolio/`):

```bash
# Golden-set census: expect 45 rows, 1/23/20/1 class split
python3 -c "
import json, collections
rows = [json.loads(l) for l in open('runs/eval-pipeline-production/golden_set.jsonl') if l.strip()]
print(len(rows), dict(collections.Counter(r['class'] for r in rows)))
"

# License manifest demo: expect 'Datasets: 2. Errors: 1.' and exit 1
# (the demo's second entry deliberately omits attribution)
python3 scripts/dataset_license_check.py --demo; echo "rc=$?"

# Contamination matrix: re-run and compare verdict to the recorded run
python3 tools/dataset_contamination_matrix.py --help

# Fixture inventory: expect 104 tools/*_example.json files
ls tools/*_example.json | wc -l
```

All four were run live on 2026-12-31 and produced the outputs quoted
above.

## Limitations

- Golden set is one subject / one metric (ArcFace cosine). It measures
  face-identity verdicts, not general VQA quality.
- `ops/evals/` examples are single-case illustrations, not benchmarks;
  do not quote a single example's outcome as a rate.
- No unified train/dev/test split exists across collections; splits are
  per-tool where a tool needs one.
