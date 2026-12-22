# DOM action replay validation — Wave 225 dogfood

- trace: synthetic-replay-001 · steps: 9 · defects: 9 (missing-target: 1, duplicate-timestamps: 4, unreachable: 4)
- verdict: **FAIL**

## Findings

| order | step_id | timestamp | defect | detail |
|---|---|---|---|---|
| 1 | s3 | 200 | missing_target | targeted action `type` has no target |
| 2 | s3 | 200 | duplicate_timestamp | shares timestamp 200 with s4 |
| 3 | s4 | 200 | duplicate_timestamp | shares timestamp 200 with s3 |
| 4 | s5 | 300 | unreachable | depends on unknown step sX |
| 5 | s6 | 400 | unreachable | depends on unreachable s5 |
| 6 | s7 | 500 | duplicate_timestamp | shares timestamp 500 with s8 |
| 7 | s7 | 500 | unreachable | dependency cycle via s8 |
| 8 | s8 | 500 | duplicate_timestamp | shares timestamp 500 with s7 |
| 9 | s8 | 500 | unreachable | dependency cycle via s7 |

## Defect census

| defect | count | steps |
|---|---|---|
| missing_target | 1 | s3 |
| duplicate_timestamp | 4 | s3, s4, s7, s8 |
| unreachable | 4 | s5, s6, s7, s8 |
