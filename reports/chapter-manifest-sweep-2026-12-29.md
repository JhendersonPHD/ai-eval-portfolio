# Chapter manifest sweep — fixtures/chapter-cue-sheet, tools/chapter_timestamp_examples

- Schema: `l3-portfolio/chapter-manifest-sweep/v1`
- Sources: 4 | manifests: 4 | skipped: 0
- Findings: 24 | advisories: 29 | by law: `{"B1": 2, "D1": 1, "G1": 1, "M1": 1, "N1": 1, "O1": 2, "X1": 16}`
- Class ceilings: showcase 90.000s / explainer 30.000s (tol 0.000s)

| manifest | class | duration_s | chapters | findings | advisories |
|---|---|---|---|---|---|
| `clean.json` | explainer | 30.000 | 4 | 0 | 5 |
| `defects.json` | explainer | 30.000 | 4 | 6 | 6 |
| `clean.json` | showcase | 96.700 | 6 | 7 | 7 |
| `defective.json` | showcase | 96.700 | 10 | 11 | 11 |

## clean.json

- `K1` (chapter -1, sweep) no clip_class/kind/class label; bucket 'explainer' inferred from duration 30.000
- `I2` (chapter 0, sweep) chapter carries no non-empty id
- `I2` (chapter 1, sweep) chapter carries no non-empty id
- `I2` (chapter 2, sweep) chapter carries no non-empty id
- `I2` (chapter 3, sweep) chapter carries no non-empty id

## defects.json

- `D1` (chapter 3, w183) end 31.000 exceeds clip duration 30.000
- `G1` (chapter 1, w183) 1.500s uncovered after previous end 7.500
- `M1` (chapter 3, w183) start 12.000 precedes previous start 14.000
- `N1` (chapter 2, w183) duration 0.000s is not positive
- `O1` (chapter 2, w183) 1.000s overlaps previous end 15.000
- `O1` (chapter 3, w183) 2.000s overlaps previous end 14.000
- `A2` (chapter 1, w183) duplicate title 'Hook'
- `K1` (chapter -1, sweep) no clip_class/kind/class label; bucket 'explainer' inferred from duration 30.000
- `I2` (chapter 0, sweep) chapter carries no non-empty id
- `I2` (chapter 1, sweep) chapter carries no non-empty id
- `I2` (chapter 2, sweep) chapter carries no non-empty id
- `I2` (chapter 3, sweep) chapter carries no non-empty id

## clean.json

- `X1` (chapter 0, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 1, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 2, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 3, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 4, w183) start_s/end_s missing or not a finite number
- `X1` (chapter 5, w183) start_s/end_s missing or not a finite number
- `B1` (chapter -1, sweep) duration 96.700 exceeds the showcase ceiling 90.000
- `K1` (chapter -1, sweep) no clip_class/kind/class label; bucket 'showcase' inferred from duration 96.700
- `I2` (chapter 0, sweep) chapter carries no non-empty id
- `I2` (chapter 1, sweep) chapter carries no non-empty id
- `I2` (chapter 2, sweep) chapter carries no non-empty id
- `I2` (chapter 3, sweep) chapter carries no non-empty id
- `I2` (chapter 4, sweep) chapter carries no non-empty id
- `I2` (chapter 5, sweep) chapter carries no non-empty id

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
- `B1` (chapter -1, sweep) duration 96.700 exceeds the showcase ceiling 90.000
- `K1` (chapter -1, sweep) no clip_class/kind/class label; bucket 'showcase' inferred from duration 96.700
- `I2` (chapter 0, sweep) chapter carries no non-empty id
- `I2` (chapter 1, sweep) chapter carries no non-empty id
- `I2` (chapter 2, sweep) chapter carries no non-empty id
- `I2` (chapter 3, sweep) chapter carries no non-empty id
- `I2` (chapter 4, sweep) chapter carries no non-empty id
- `I2` (chapter 5, sweep) chapter carries no non-empty id
- `I2` (chapter 6, sweep) chapter carries no non-empty id
- `I2` (chapter 7, sweep) chapter carries no non-empty id
- `I2` (chapter 8, sweep) chapter carries no non-empty id
- `I2` (chapter 9, sweep) chapter carries no non-empty id

