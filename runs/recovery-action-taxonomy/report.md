# Browser-Agent Recovery Action Taxonomy

Trace: synthetic-recovery-taxonomy-001 · schema: recovery-action-taxonomy-report/v1 · sessions: 6 · events: 19

## Recovery kind census

| kind | sessions with | occurrences | eventual success | success rate |
|---|---:|---:|---:|---:|
| retry | 2 | 2 | 1 | 50.0% |
| scroll | 1 | 1 | 1 | 100.0% |
| re_click | 1 | 2 | 1 | 100.0% |
| back | 1 | 1 | 1 | 100.0% |
| wait | 1 | 1 | 1 | 100.0% |
| other | 6 | 12 | 5 | 83.3% |

## Recovery sequences (consecutive same-kind runs)

| kind | sequences | max length | mean length |
|---|---:|---:|---:|
| retry | 2 | 1 | 1.00 |
| scroll | 1 | 1 | 1.00 |
| re_click | 1 | 2 | 2.00 |
| back | 1 | 1 | 1.00 |
| wait | 1 | 1 | 1.00 |

## Laws

- **TAXONOMY** — `kind = action_type` when it is one of `retry`, `scroll`, `re_click`, `back`, `wait`, else `other`. Unknown action types never crash the report.
- **ORDER** — census and sequence rows render in fixed taxonomy order (`other` last), independent of fixture row order.
- **RATE** — success rate = eventual-success sessions containing the kind / sessions containing the kind; 0.0% when the denominator is zero.
- **SEQUENCE** — a sequence is a run of consecutive same-kind recovery events; `other` never joins or extends a run.
- **GATE** — `--fail-on-min-recovery-rate N` exits rc 4 when the worst non-empty kind rate is below N; N < 0 is rc 3.
- **TOP-N** — `--top-n N` renders only the N sequence-table kinds with the most sequences (ties by taxonomy order); N < 0 is rc 3; the envelope records top_n, top_kinds and lengths_by_kind per-length histograms.

## Provenance

- fixture: `ops/evals/recovery_action_taxonomy_example.jsonl`
- schema: `recovery-action-taxonomy-report/v1`
- sessions: 6 · events: 19 · worst kind rate: retry 50.0%
- generator: recovery_action_taxonomy_report.py (wave 275, extended wave 278, wt4_cua_grounding_v2)
- deterministic: same input bytes -> same output bytes (no timestamps, no randomness).
- definition source: agentmode.ai/glossary/error-recovery (failure -> safe state -> next useful step).
- taxonomy reference: agentsuse.com/guides/agent-error-recovery (failure taxonomy and recovery patterns).
