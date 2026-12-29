# Eval config seed + determinism field audit

- Schema: `l3-portfolio/eval-seed-determinism/v1`
- Tool: `scripts/eval_seed_determinism_cli.py`
- Root: `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/runs`
- Files scanned: **246** (243 JSON, 1 YAML)
- Documents with at least one seed claim: **44**
- Verdict: **FINDINGS** — 5 ERROR, 31 advisory

## Why a fifth seed tool is warranted

Four seed checkers already exist in this repo. All four are `*.json`-only, all four grade a document in isolation, and none read `temperature`. `tools/check_benchmark_seed_fields.py` answers "is the field declared"; `scripts/check_benchmark_seed_repro.py` answers "does re-running reproduce". Nothing answered "do the seed claims this artifact already makes **agree with each other and with its prose**", and nothing read the one YAML training config that carries a seed plus a published machine contract about how its seed line must be written.

## Law table

| law | severity | statement | hits |
|---|---|---|---|
| A1 | advisory | null seed claim (advisory; policy string disclosed when present) | 13 |
| A2 | advisory | seed above numpy's legacy 2**32-1 window | 0 |
| A3 | advisory | seed is a calendar-date literal (YYYYMMDD) | 13 |
| A4 | advisory | no canonical `seed` key — alias drift | 2 |
| A5 | advisory | YAML construct not interpreted by the line scanner | 0 |
| A6 | advisory | top_k opened with no seed claim (retrieval/display k) | 3 |
| A7 | advisory | one document legitimately carries several distinct seeds (per-sub-experiment) — disclose, do not fail | 0 |
| A8 | advisory | integer seed recorded while the policy asserts non-determinism — the seed replays the RNG, not the reported numbers | 0 |
| S1 | ERROR | seed claim is not a non-negative integer (bool/float/str/seq/negative) | 0 |
| S2 | ERROR | seed outside [0, 2**64-1] — no named RNG can honour it | 0 |
| S3 | ERROR | seed claims inside ONE document contradict: minority outlier against a >=90% majority, or null mixed with an integer seed | 1 |
| S4 | ERROR | seed claims across files in one run directory disagree | 0 |
| S5 | ERROR | open sampling knob with no seed claim and no policy string | 4 |
| S6 | ERROR | policy asserts determinism while the document opens a knob | 0 |
| S7 | ERROR | YAML seed line breaks `^\s*seed:\s*(0|[1-9][0-9]*)\s*$` | 0 |

Seed values seen across the tree: `42`×151, `20261218`×7, `20261221`×4, `20261219`×2, `1234`×1, `2024`×1, `777`×1

## Errors

| law | file | location | detail |
|---|---|---|---|
| S3 | `coding-rl-eval/results.json` | `/meta/fuzz/seed` | 3 of 124 seed claims in one document break from the majority seed 42 (held by 121, 97.6%) — one sub-experiment ran off the pinned stream and its numbers are not reproducible with the documented seed |
| S5 | `text-judge-consistency/results.json` | `/temperature` | 1 open sampling knob(s) and NO seed claim and NO policy string — the run is stochastic and unpinned |
| S5 | `text-judge-consistency/results_hosted_loose.json` | `/temperature` | 1 open sampling knob(s) and NO seed claim and NO policy string — the run is stochastic and unpinned |
| S5 | `text-judge-consistency/results_hosted_strict.json` | `/temperature` | 1 open sampling knob(s) and NO seed claim and NO policy string — the run is stochastic and unpinned |
| S5 | `text-judge-consistency/results_loose.json` | `/temperature` | 1 open sampling knob(s) and NO seed claim and NO policy string — the run is stochastic and unpinned |

## Advisories

| law | file | location | detail |
|---|---|---|---|
| A1 | `context-cache-explorer/results.json` | `/seed` | null seed, disclosed by a policy string |
| A1 | `judge-consistency/results.json` | `/seed` | null seed, disclosed by a policy string |
| A1 | `mobile-390-full-w242/results.json` | `/seed` | null seed, disclosed by a policy string |
| A1 | `mobile-390-playwright-w242/results.json` | `/seed` | null seed, disclosed by a policy string |
| A1 | `mobile-390-playwright/results.json` | `/seed` | null seed, disclosed by a policy string |
| A1 | `moe-kv-slo-eval/results.json` | `/config/seed` | null seed, disclosed by a policy string |
| A1 | `moe-kv-slo-eval/results.json` | `/seed` | null seed, disclosed by a policy string |
| A1 | `moe-kv-slo-eval/telemetry/live-capture-2026-12-18.json` | `/config/seed` | null seed, disclosed by a policy string |
| A1 | `moe-kv-slo-eval/telemetry/live-capture-2026-12-18.json` | `/seed` | null seed, disclosed by a policy string |
| A1 | `visual-qa-error-taxonomy-treemap/results.json` | `/seed` | null seed, disclosed by a policy string |
| A1 | `visual-qa-playwright/results.json` | `/seed` | null seed, disclosed by a policy string |
| A1 | `visual-qa-rag-chunk-curve/results.json` | `/seed` | null seed, disclosed by a policy string |
| A1 | `visual-qa-w377/results.json` | `/seed` | null seed, disclosed by a policy string |
| A3 | `eval-monitor-studio/results.json` | `/config/seed` | seed 20261221 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `eval-monitor-studio/results.json` | `/seed` | seed 20261221 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `eval-monitor-studio/telemetry.json` | `/config/seed` | seed 20261221 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `eval-monitor-studio/telemetry.json` | `/seed` | seed 20261221 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `jepa-world-model-eval/results.json` | `/config/seed` | seed 20261218 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `otel-genai-trace-eval/results.json` | `/config/seed` | seed 20261219 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `otel-genai-trace-eval/results.json` | `/seed` | seed 20261219 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `test-time-compute-eval/results.json` | `/config/seed` | seed 20261218 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `test-time-compute-memory-eval/ci_replay_fixture.json` | `/config/seed` | seed 20261218 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `test-time-compute-memory-eval/ci_replay_fixture.json` | `/meta/seed` | seed 20261218 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `test-time-compute-memory-eval/ci_replay_fixture.json` | `/seed` | seed 20261218 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `test-time-compute-memory-eval/results.json` | `/config/seed` | seed 20261218 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A3 | `test-time-compute-memory-eval/results.json` | `/seed` | seed 20261218 parses as a calendar date — same-day runs collide and the date leaks into the RNG stream |
| A4 | `refusal-seed-flip-dotplot/result.json` | `/n_seeds` | seed-adjacent keys present but no scalar seed claim |
| A4 | `seed-variance-boxplot/results.json` | `/n_seeds_total` | seed-adjacent keys present but no scalar seed claim |
| A6 | `confusion-drilldown-card/metrics.json` | `/top_k` | top_k=3 opened with no seed claim (retrieval/display k here, not necessarily sampling — advisory by design) |
| A6 | `pass-at-k-threshold-card/results.json` | `/top_k` | top_k=16 opened with no seed claim (retrieval/display k here, not necessarily sampling — advisory by design) |
| A6 | `rag-chunk-curve/results.json` | `/top_k` | top_k=5 opened with no seed claim (retrieval/display k here, not necessarily sampling — advisory by design) |

## Unparseable files (counted, not graded — see incumbent E0)

- `eval-failure-trend-explorer/results.json` — JSONDecodeError: Expecting value: line 1 column 1 (char 0)
- `grounding-filter-table/results.json` — JSONDecodeError: Expecting value: line 1 column 1 (char 0)

## Limits of this audit

- The YAML reader is a line scanner, not a parser: anchors, aliases, tags, block scalars and flow collections are DISCLOSED as A5 and never guessed. A seed hidden inside a flow map is therefore invisible here.
- `top_k` is advisory-only: in this corpus every live `top_k` is retrieval-k, display-k or fixture payload (one is a JSON type *string*), so grading it as an unpinned sampling knob would have been a false positive.
- A document can pass every law here and still not be reproducible: this is a declaration-consistency audit, not an execution replay. `scripts/check_benchmark_seed_repro.py` owns the execution half.
- S5 is a static claim about recorded fields; it cannot see a seed that the harness injects from an environment variable or a CLI flag.


