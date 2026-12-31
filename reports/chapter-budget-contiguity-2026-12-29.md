# Chapter budget + cumulative offset — fixtures/chapter-cue-sheet, tools/chapter_timestamp_examples

- Schema: `l3-portfolio/chapter-budget-contiguity/v1`
- Sources: 4 | manifests: 4 | skipped: 0
- Findings: 23 | advisories: 5 | by law: `{"C1": 1, "D1": 1, "G1": 1, "M1": 1, "N1": 1, "O1": 2, "X1": 16}`
- Class ceilings: showcase 90.000s / explainer 30.000s (tol 0.000s)

| manifest | class | declared_s | measured_sum_s | ceiling_s | chapters | findings | advisories |
|---|---|---|---|---|---|---|---|
| `clean.json` | explainer | 30.000 | 30.000 | 30.000 | 4 | 0 | 1 |
| `defects.json` | explainer | 30.000 | 32.500 | 30.000 | 4 | 7 | 2 |
| `clean.json` | showcase | 96.700 | n/a | 90.000 | 6 | 6 | 1 |
| `defective.json` | showcase | 96.700 | n/a | 90.000 | 10 | 10 | 1 |

## clean.json

- `C4` (chapter -1, budget) no clip_class/kind/class label; ceiling comes from the explainer bucket implied by 30.000s

## defects.json

- `D1` (chapter 3, w183) end 31.000 exceeds clip duration 30.000
- `G1` (chapter 1, w183) 1.500s uncovered after previous end 7.500
- `M1` (chapter 3, w183) start 12.000 precedes previous start 14.000
- `N1` (chapter 2, w183) duration 0.000s is not positive
- `O1` (chapter 2, w183) 1.000s overlaps previous end 15.000
- `O1` (chapter 3, w183) 2.000s overlaps previous end 14.000
- `C1` (chapter -1, budget) measured chapter total 32.500 exceeds the explainer ceiling 30.000
- `A2` (chapter 1, w183) duplicate title 'Hook'
- `C4` (chapter -1, budget) no clip_class/kind/class label; ceiling comes from the explainer bucket implied by 30.000s

## clean.json

- `X1` (chapter 0, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 1, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 2, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 3, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 4, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 5, w183) start_s/end_s missing or not a finite number
- `C3` (chapter -1, budget) budget ledger undefined (6 of 6 chapters carry no usable start_s/end_s); C1 suppressed

## defective.json

- `X1` (chapter 0, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 1, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 2, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 3, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 4, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 5, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 6, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 7, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 8, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 9, w183) start_s/end_s missing or not a finite number
- `C3` (chapter -1, budget) budget ledger undefined (10 of 10 chapters carry no usable start_s/end_s); C1 suppressed

