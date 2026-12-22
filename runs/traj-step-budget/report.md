# Multi-step CUA trajectory truncation & step-budget report — Synthetic multi-step browser-agent runs

- runs: 8 · completed: 5 · truncated: 3 · budget-exhausted: 3 · steps: 51 · redundant navigations: 4 · worst utilization: 1.0 · mean depth: 6.38 · verdict: FAIL

## Per-run step budget

| run_id | task_id | steps | budget | utilization | exhausted | redundant navs | completed | depth |
|---|---|---|---|---|---|---|---|---|
| r01 | widget-price | 6 | 10 | 0.6 | no | 1 | yes | 6 |
| r02 | deep-browse | 8 | 8 | 1.0 | yes | 0 | no | 8 |
| r03 | login | 5 | 12 | 0.417 | no | 0 | yes | 5 |
| r04 | loop-trap | 4 | 6 | 0.667 | no | 2 | yes | 4 |
| r05 | checkout | 10 | 10 | 1.0 | yes | 1 | no | 10 |
| r06 | doc-read | 3 | 9 | 0.333 | no | 0 | yes | 3 |
| r07 | form-fill | 7 | 7 | 1.0 | yes | 0 | no | 7 |
| r08 | order-confirm | 8 | 11 | 0.727 | no | 0 | yes | 8 |

## Redundant navigation findings

| run_id | task_id | redundant navs | repeated urls |
|---|---|---|---|
| r01 | widget-price | 1 | https://ex.com/search |
| r04 | loop-trap | 2 | https://ex.com/a |
| r05 | checkout | 1 | https://ex.com/p1 |

## Completion depth

- completed (depth = steps until done): r01 6 · r03 5 · r04 4 · r06 3 · r08 8
- truncated (depth = steps reached): r02 8 · r05 10 · r07 7

## Laws

- TRAJ LAW: run = {run_id, task_id, step_budget >= 1, steps[]}; step = {action in closed vocabulary, url}; blank lines skipped; run_id unique.
- COMPLETION LAW: completed iff the last step's action is done; else truncated.
- EXHAUSTION LAW: exhausted = steps_used >= step_budget and not completed.
- UTILIZATION LAW: utilization = round(steps_used / step_budget, 3).
- REDUNDANCY LAW: a navigate step whose url was already visited by an earlier navigate in the same run is redundant; repeated_urls sorted.
- DEPTH LAW: depth = len(steps) (steps-until-done for completed runs).
- RUNS ORDER LAW: per-run rows sorted by run_id; input order irrelevant.
- VERDICT LAW: PASS iff truncated == 0 and exhausted == 0.
- GATE LAW: --fail-on-max-redundant N (int >= 0) exits 4 when any run's redundant_navigations > N; N < 0 exits 3; rc 3 precedes rc 4.
- FINDINGS LAW: runs with redundant_navigations > 0 sorted by run_id with repeated urls.
- MIRROR LAW: per-run/finding rows render verbatim from envelope records.
- DETERMINISM: no clock, no randomness; markdown_sha256 pins the render; provenance path cwd-normalized.

## Provenance

- source JSONL: ops/evals/trajectory_step_budget_example.jsonl
- generator: trajectory_step_budget_report.py (wave 277, wt4_cua_grounding_v2)
- cited: https://banzailabs.fr/en/guides/ai-agent-loop-step-budget — The AI agent loop: step budget, stopping and handing back
- cited: https://www.agentnative.dev/patterns/agent-loop-termination-pattern — Agent Loop Termination Pattern: stop conditions that work (iteration caps, budgets, no-progress detection)
