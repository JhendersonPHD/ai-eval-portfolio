# Split leakage audit

- schema: `l3-portfolio/split-leakage-audit-md/v1`
- train split: `tools/split_leakage_audit_train_example.jsonl` — 6 record(s)
- eval split: `tools/split_leakage_audit_eval_example.jsonl` — 6 record(s)
- normalization: drop zero-width/BOM -> NFKC -> casefold -> collapse whitespace -> strip
- text keys tried, in order: `text`, `prompt`, `question`, `input`, `content`
- containment threshold: 20 normalized characters
- max matches per row: 3

Verdict: **LEAKY** — 4 of 6 eval records also occur in train (66.7%) and 3 violation(s).
Eval-internal duplicate records: 2 (they inflate the rate above).
Scope: **surface-text overlap only** (exact, normalized, contained).
Paraphrase-level semantic duplication is NOT detected, so a clean audit certifies no textual overlap, not no duplication in distribution.

## Summary

| tier | definition | leaked eval records | rate |
|---|---|---|---|
| exact | byte-identical raw text | 2 | 33.3% |
| normalized | identical after NFKC + casefold + whitespace collapse | 1 | 16.7% |
| contained | one normalized text is a proper substring of the other (>= 20 chars) | 1 | 16.7% |
| **any** | strongest tier only, never double-counted | 4 | 66.7% |

## Audit table

| eval record | eval line | tier | train twin(s) | containment | eval text (excerpt) |
|---|---|---|---|---|---|
| `e-01` | 1 | exact | `t-01`, `t-06` | 100.0% | A train travels 90 km in 1.5 hours. What is its average spee… |
| `e-02` | 2 | normalized | `t-01`, `t-06` | 100.0% | a train TRAVELS 90 km in 1.5 hours. what is its average spee… |
| `e-03` | 3 | contained | `t-04` | 76.9% | Quantify the effect of test set contamination on generative… |
| `e-05` | 5 | exact | `t-05` | 100.0% | short |

## Violations

| kind | line | detail |
|---|---|---|
| bad_json | 7 | line does not parse as JSON |
| missing_text | 8 | no string text field |
| empty_text | 9 | text normalises to empty |

