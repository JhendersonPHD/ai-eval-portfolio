# DOM action replay validation — Synthetic DOM action replay

- trace: synthetic-replay-001 · steps: 9 · defects: 9 (missing-target: 1, duplicate-timestamps: 4, unreachable: 4)
- verdict: **FAIL**

## Findings

| order | step_id | timestamp | defect | detail |
|---|---|---|---|---|
| 1 | s3 | 200 | missing_target | targeted action `type` has no target |
| 2 | s3 | 200 | duplicate_timestamp | shares timestamp 200 with s4 |
| 3 | s4 | 200 | duplicate_timestamp | shares timestamp 200 with s3 |

> findings truncated: top 3 of 9 shown, 6 dropped

## Defect census

| defect | count | steps |
|---|---|---|
| missing_target | 1 | s3 |
| duplicate_timestamp | 4 | s3, s4, s7, s8 |
| unreachable | 4 | s5, s6, s7, s8 |
