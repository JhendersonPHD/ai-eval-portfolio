# tool-call argument violation drift

26 tool calls across 5 families x 2 versions; 9 violations (overall rate 34.6%); worst family beacon at 66.7%.

**VERDICT: FAIL** — worsened: beacon; worst 66.7% > 25%.

## Per-family census

| family | calls v1 | viol v1 | rate v1 | calls v2 | viol v2 | rate v2 | delta | state |
|---|---|---|---|---|---|---|---|---|
| atlas | 3 | 2 | 66.7% | 3 | 1 | 33.3% | -33.4pp | improved |
| beacon | 3 | 1 | 33.3% | 3 | 2 | 66.7% | +33.4pp | worsened |
| cordex | 3 | 1 | 33.3% | 3 | 1 | 33.3% | +0.0pp | flat |
| dahlia | 3 | 0 | 0.0% | 3 | 0 | 0.0% | +0.0pp | flat |
| egret | 2 | 1 | 50.0% | — | — | — | n/a | n/a |

## Kind census

| kind | v1 | v2 | delta |
|---|---|---|---|
| extra_arg | 1 | 1 | 0 |
| missing_key | 2 | 1 | -1 |
| wrong_type | 2 | 2 | 0 |

## Drift

- **atlas**: improved — 66.7% -> 33.3% (delta -33.4pp).
- **beacon**: worsened — 33.3% -> 66.7% (delta +33.4pp).
- **cordex**: flat — 33.3% -> 33.3% (delta +0.0pp).
- **dahlia**: flat — 0.0% -> 0.0% (delta +0.0pp).
- **egret**: n/a — single-version family (v1), no drift measurable.

## Worst-family detail

Family **beacon** (worst last-version rate 66.7%):

| call_id | version | tool | kind | arg | expected -> found |
|---|---|---|---|---|---|
| beacon-v2-c1 | v2 | browser_click | extra_arg | y | — |
| beacon-v2-c2 | v2 | browser_click | wrong_type | timeout | number -> string |

## Laws

* **ORDER** — families alphabetical, kinds in KIND_ORDER (extra_arg, missing_key, wrong_type), versions string-sorted; line order never matters.
* **RATE** — violations / calls rounded 3dp; n/a on zero-call family-versions.
* **DRIFT** — delta = last - first version rate; worsened iff delta > 0; single-version families are n/a and never worsen.
* **VERDICT** — PASS iff no family worsened AND worst last-version rate <= 0.25.
* **VALIDATION** — unknown kind, ok/violation disagreement, negative counts, empty family/version -> rc 3.
* **GATE** — --fail-on-worst-family N -> rc 4 when the worst last-version rate > N; N < 0 is rc 3; an all-n/a census never fires.
* **DETERMINISM** — same input bytes -> byte-identical MD; --json exports the envelope.
* **ZERO-HTTP** — citations are scheme-less text; the MD carries no URL scheme.

## Provenance

* fixture: `ops/evals/tool_call_violation_drift_example.jsonl` (26 records)
* schema: `l3-portfolio/tool-call-violation-drift/v1`
* citations: jsonic.io/guides/json-llm-output; arxiv.org/html/2403.12196; futureagi.com/blog/what-is-llm-evaluator-2026; shahidmalla.com/blog/llm-function-calling
