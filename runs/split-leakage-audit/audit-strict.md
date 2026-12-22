# Split leakage audit (strict: containment >= 100 chars, 1 twin shown)

- schema: `l3-portfolio/split-leakage-audit-md/v1`
- train split: `tools/split_leakage_audit_train_example.jsonl` — 6 records
- eval split: `tools/split_leakage_audit_eval_example.jsonl` — 6 records
- normalization: NFKC -> casefold -> collapse whitespace -> strip
- containment threshold: 100 normalized characters
- max matches per row: 1

Verdict: **LEAKY** — 3 of 6 eval records also occur in train (50.0%) and 3 violation(s).
Eval-internal duplicate records: 2 (they inflate the rate above).

## Summary

| tier | definition | leaked eval records | rate |
|---|---|---|---|
| exact | byte-identical raw text | 2 | 33.3% |
| normalized | identical after NFKC + casefold + whitespace collapse | 1 | 16.7% |
| contained | one normalized text is a proper substring of the other (>= 100 chars) | 0 | 0.0% |
| **any** | strongest tier only, never double-counted | 3 | 50.0% |

## Audit table

| eval record | eval line | tier | train twin(s) | containment | eval text (excerpt) |
|---|---|---|---|---|---|
| `e-01` | 1 | exact | `t-01` +1 more | 100.0% | A train travels 90 km in 1.5 hours. What is its average spee… |
| `e-02` | 2 | normalized | `t-01` +1 more | 100.0% | a train TRAVELS 90 km in 1.5 hours. what is its average spee… |
| `e-05` | 5 | exact | `t-05` | 100.0% | short |

## Violations

| kind | line | detail |
|---|---|---|
| bad_json | 7 | line does not parse as JSON |
| missing_text | 8 | no string text field |
| empty_text | 9 | text normalises to empty |

