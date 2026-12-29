# Benchmark score pivot — `ops/evals/action_cost_pareto_example.csv` (l3-portfolio/bench-score-pivot/v1)

Rows: `config` · Columns: `task_id` · Score: `success` · Aggregation: `none (P1 on duplicates)` · rc: 0

| config | t01 | t02 | t03 | t04 | t05 | t06 | n | mean | coverage |
|---|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 1 | 0 | 1 | 1 | 1 | 6 | 0.833 | 6/6 |
| plan-first | 1 | 1 | 1 | 1 | 1 | 1 | 6 | 1 | 6/6 |
| retry-cheap | 1 | 0 | 1 | 1 | 0 | 1 | 6 | 0.667 | 6/6 |
| verify-heavy | 1 | 1 | 1 | 0 | 1 | 1 | 6 | 0.833 | 6/6 |

`—` = no row for that (model, task); it is NOT a zero. `mean` is over the model's PRESENT cells only, so compare the `coverage` column before comparing means.

|census|value|
|---|---:|
| blank_keys | 0 |
| cells_ambiguous | 0 |
| cells_filled | 24 |
| cells_missing | 0 |
| dup_cells | 0 |
| dup_rows_extra | 0 |
| models | 4 |
| non_numeric_scores | 0 |
| ragged_rows | 0 |
| rows_total | 24 |
| rows_used | 24 |
| tasks | 6 |

## Errors (0)

|line|law|detail|
|---|---|---|
| — | — | none |

## Advisories (0)

|line|law|detail|
|---|---|---|
| — | — | none |

Laws: P1 duplicate_cell · P2 missing_cell · P3 non_numeric_score · P4 ragged_row · P5 blank_key.
