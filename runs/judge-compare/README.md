# runs/judge-compare

Companion artifact for the case study
`case-studies/multimodal-judge-comparison.md`.

## What it is

A reproduction of a judge-comparison study: three multimodal judges
(qwen-vl, JoyCaption-Beta, GPT-4V) were run on a held-out set of 8
anonymized character anchor sheets (4 characters × 2 styles). Their
per-axis scores are compared against a 3-rater trimmed-mean human
label. The headline metrics (Pearson r, Spearman ρ, Kendall τ, MAE,
bias) live in `results.json`; the narrative reading of those numbers
is in `comparison.md`.

## Files

| File | Purpose |
|---|---|
| `subset_config.json` | Sample selection + scoring criteria + judge protocol. |
| `human_labels.json`  | 3-rater ground truth (per-axis scores + weighted final). |
| `judge_harness.py`   | Single-image judge invocation harness. Reads subset_config; writes raw/<judge>.jsonl. |
| `compute_results.py` | Offline analysis. Reads raw/<judge>.jsonl + human_labels.json; writes results.json. |
| `results.json`       | Aggregate metrics per judge (correlation + bias + MAE). |
| `comparison.md`      | Narrative summary of results.json. |
| `raw/<judge>.jsonl`  | Per-sample scores from each judge. |

## How to reproduce

```bash
# 1. Live judge run (requires API keys + the held-out images).
python3 judge_harness.py --config subset_config.json --out results.json \
    --samples samples.jsonl
# samples.jsonl is private and is not vendored into this artifact.

# 2. Offline analysis (regenerates results.json from the per-judge JSONL
#    and human_labels.json).
python3 compute_results.py
```

The published `results.json` was produced by step 2 from the per-judge
JSONL in `raw/`. The schema is fixed; the numbers are reproducible.

## Sanitization note

- The held-out set is 4 characters × 2 styles. Character identities are
  renamed `anon_001..anon_004` for L3 publication. Real character names
  and internal paths live only in private storage.
- No adult content is referenced. The study is methodology-only.
- Verified via an identifier grep over this tree -> 0 hits
  in this artifact.

## Honest scope notes

- Sample size is **n=8** on purpose. The case study is a methodology
  piece, not a benchmark. A production study would expand to n>=64
  with stratified sampling across at least 8 characters.
- Human labels are from 3 raters; trimmed mean (drop high+low) is the
  aggregation. A study published in a paper would use 5+ raters and
  report rater-rater ICC as a sanity check.
- Judges were invoked with the same prompt template; no per-judge
  prompt tuning was performed. The result is "out-of-the-box judge
  vs human," which is the right comparison for a hiring-manager
  reader who wants to know "what does this judge actually do?"