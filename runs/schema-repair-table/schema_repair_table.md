# Schema-repair benchmark table (synthetic census)

Census: 6 schema classes / 822 samples / retry budget 2 per sample. Schema `l3-portfolio/schema-repair-table/v1`. Rates derive from integer counts; sorted by schema name ascending.

| schema | n | first pass | +1 retry | +2 retries | retry gain (pp) | mean retries |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| array-of-objects | 150 | 96/150 (64.0%) | 141/150 (94.0%) | 148/150 (98.7%) | +34.7 | 0.807 |
| enum-constrained | 132 | 84/132 (63.6%) | 118/132 (89.4%) | 127/132 (96.2%) | +32.6 | 1.008 |
| flat-object | 168 | 131/168 (78.0%) | 158/168 (94.0%) | 165/168 (98.2%) | +20.2 | 0.571 |
| nested-object | 144 | 88/144 (61.1%) | 126/144 (87.5%) | 139/144 (96.5%) | +35.4 | 1.097 |
| nullable-fields | 120 | 92/120 (76.7%) | 110/120 (91.7%) | 116/120 (96.7%) | +20.0 | 0.725 |
| union-type | 108 | 57/108 (52.8%) | 89/108 (82.4%) | 101/108 (93.5%) | +40.7 | 1.380 |

## Means

- pooled first pass: **66.7%** (sum pass / sum n); macro first pass: **66.0%** (fmean of per-class rates) — deliberately reported separately.
- pooled after +2 retries: **96.8%**; macro after +2 retries: **96.6%**.
- pooled mean retries/sample: **0.905**; macro mean retries/sample: **0.931** (budget law: 0 <= mean <= 2).

## Callouts

- worst first-pass class: **union-type** (argmin first_pass_rate) — the class where constrained decoding or a schema prompt fix pays first.
- largest retry gain: **union-type** (argmax after_retry2_rate - first_pass_rate) — the class where retry-with-feedback recovers the most.

## Laws

1. first_pass_rate = first_pass / n; after_retry{1,2}_rate = pass_after_retry{1,2} / n (rates DERIVED from integer counts, never literals)
2. retry monotonicity: first_pass_rate <= after_retry1_rate <= after_retry2_rate for every schema class
3. retry-budget law: total_retries <= 2n and 0 <= mean_retries_to_success <= 2
4. mean_retries_to_success = total_retries / n (retries counted per sample, including retries spent on still-failing samples)
5. outputs sorted by schema name ascending (deterministic, no tie-break)
6. macro mean (fmean of per-class rates) and pooled mean (sum pass / sum n) reported separately; NOT equal on this census
7. worst_first_pass_class = argmin first_pass_rate; largest_retry_gain_class = argmax (after_retry2_rate - first_pass_rate)

## Provenance

- https://github.com/ndcorder/outputguard — validate / repair / retry-with-feedback loop; 13 repair strategies (fetched 2026-12-21 via search_hub).
- https://www.apargoinnovations.com/blog/llm-structured-output-reliability — JSON Schema / Pydantic constrained decoding + retry logic that never breaks the pipeline (search result, 2026-07-27).
