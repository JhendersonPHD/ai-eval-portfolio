# CUA Error Cascade Report — cua-error-cascade

- schema: l3-portfolio/cua-error-cascade/v1
- trajectories: 11 across 2 model(s)
- verdict: **PASS** (pooled recovery_rate 0.5000 vs min_recovery 0.5000)

## Pooled summary

| metric | value |
|---|---|
| trajectories | 11 |
| diverged | 8 |
| recovered (of diverged) | 4 |
| divergence_rate | 0.7273 |
| recovery_rate | 0.5000 |
| mean_first_divergence (diverged) | 1.7500 |
| median_first_divergence (diverged) | 1.5000 |
| mean_cascade_length (diverged) | 2.6250 |

## Per-model summary

| model | trajectories | diverged | recovered | divergence_rate | recovery_rate | mean_first_divergence | median_first_divergence | mean_cascade_length |
|---|---|---|---|---|---|---|---|---|
| agent-a | 5 | 4 | 2 | 0.8000 | 0.5000 | 1.7500 | 1.5000 | 3.0000 |
| agent-b | 6 | 4 | 2 | 0.6667 | 0.5000 | 1.7500 | 1.5000 | 2.2500 |

## First-divergence step histogram

| first_divergence | trajectories |
|---|---|
| 0 | 1 |
| 1 | 3 |
| 2 | 2 |
| 3 | 1 |
| 4 | 1 |
| (clean, no divergence) | 3 |

## Divergence kinds

| kind | trajectories |
|---|---|
| substitution | 6 |
| truncation | 1 |
| extension | 1 |
| none | 3 |

## Trajectory detail

| task_id | model | first_divergence | kind | recovered | cascade_length | outcome |
|---|---|---|---|---|---|---|
| a-t01 | agent-a | 2 | substitution | false | 3 | fail |
| a-t02 | agent-a | (clean) | none | false | n/a | pass |
| a-t03 | agent-a | 4 | extension | false | 1 | fail |
| a-t04 | agent-a | 1 | substitution | true | 4 | fail |
| a-t05 | agent-a | 0 | substitution | true | 4 | fail |
| b-t01 | agent-b | (clean) | none | false | n/a | pass |
| b-t02 | agent-b | 2 | truncation | false | 2 | fail |
| b-t03 | agent-b | (clean) | none | false | n/a | pass |
| b-t04 | agent-b | 3 | substitution | false | 1 | fail |
| b-t05 | agent-b | 1 | substitution | true | 3 | fail |
| b-t06 | agent-b | 1 | substitution | true | 3 | fail |

_Legend: first_divergence = 0-based index of the first step where `actual` departs from `expected`; (clean) = identical sequences. kinds: substitution = mismatched step inside the overlap; truncation = actual shorter than expected; extension = actual longer. Recovery counts only diverged trajectories that re-align on a non-empty matching suffix over the overlap window; clean trajectories report `false` and stay out of the recovery denominator. cascade_length = trajectory length from first divergence to the end. mean/median first-divergence and cascade stats are computed over diverged trajectories only (0.0000 when a group has none)._
