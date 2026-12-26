# Eval Delta Summary — hosted judge: loose vs strict

- Baseline: `runs/text-judge-consistency/results_hosted_loose.json`
- Candidate: `runs/text-judge-consistency/results_hosted_strict.json`
- Thresholds: regression ±5% | improve ±5% | noise ±0.5% | abs-swing 1

**Verdict: FINDINGS** — 46 paired metrics, 6 regressions (G1), 31 improvements (A1), 7 inside noise (A2), 0 unpaired keys (G2).

## Metric deltas

| metric | baseline | candidate | Δ | Δ% | better | status |
|---|---:|---:|---:|---:|---|---|
| `usage.truncated` | 15 | 1 | -14 | -93.33% | higher | REGRESSION |
| `usage.reasoning_tokens` | 99237 | 44243 | -54994 | -55.42% | higher | REGRESSION |
| `usage.completion_tokens` | 115829 | 57521 | -58308 | -50.34% | higher | REGRESSION |
| `usage.http_429` | 17 | 14 | -3 | -17.65% | higher | REGRESSION |
| `usage.prompt_tokens` | 31427 | 27522 | -3905 | -12.43% | higher | REGRESSION |
| `usage.calls` | 165 | 151 | -14 | -8.48% | higher | REGRESSION |
| `per_question.q2.exact_match_3runs_rate` | 0.12 | 0.56 | 0.44 | +366.67% | higher | IMPROVED |
| `per_question.q2.exact_match_3runs_rate_complete` | 0.12 | 0.56 | 0.44 | +366.67% | higher | IMPROVED |
| `per_question.q4.exact_match_3runs_rate` | 0.14 | 0.34 | 0.2 | +142.86% | higher | IMPROVED |
| `per_question.q4.exact_match_3runs_rate_complete` | 0.14 | 0.34 | 0.2 | +142.86% | higher | IMPROVED |
| `usage.parse_errors` | 15 | 1 | -14 | -93.33% | lower | IMPROVED |
| `per_question.q3.exact_match_3runs_rate` | 0.44 | 0.82 | 0.38 | +86.36% | higher | IMPROVED |
| `per_question.q3.exact_match_3runs_rate_complete` | 0.44 | 0.82 | 0.38 | +86.36% | higher | IMPROVED |
| `per_question.q3.drift_count` | 28 | 9 | -19 | -67.86% | lower | IMPROVED |
| `per_question.q3.drift_count_complete` | 28 | 9 | -19 | -67.86% | lower | IMPROVED |
| `per_question.q1.drift_count` | 21 | 7 | -14 | -66.67% | lower | IMPROVED |
| `per_question.q1.drift_count_complete` | 21 | 7 | -14 | -66.67% | lower | IMPROVED |
| `per_question.q5_same.drift_count` | 24 | 10 | -14 | -58.33% | lower | IMPROVED |
| `per_question.q5_same.drift_count_complete` | 24 | 10 | -14 | -58.33% | lower | IMPROVED |
| `per_question.q5_same.exact_match_3runs_rate` | 0.52 | 0.8 | 0.28 | +53.85% | higher | IMPROVED |
| `per_question.q5_same.exact_match_3runs_rate_complete` | 0.52 | 0.8 | 0.28 | +53.85% | higher | IMPROVED |
| `per_question.q2.mean_jaccard_run1_vs_run2` | 0.541 | 0.812 | 0.271 | +50.09% | higher | IMPROVED |
| `per_question.q2.mean_jaccard_run1_vs_run2_complete` | 0.541 | 0.812 | 0.271 | +50.09% | higher | IMPROVED |
| `per_question.q2.drift_count` | 44 | 22 | -22 | -50.00% | lower | IMPROVED |
| `per_question.q2.drift_count_complete` | 44 | 22 | -22 | -50.00% | lower | IMPROVED |
| `per_question.q1.exact_match_3runs_rate` | 0.58 | 0.86 | 0.28 | +48.28% | higher | IMPROVED |
| `per_question.q1.exact_match_3runs_rate_complete` | 0.58 | 0.86 | 0.28 | +48.28% | higher | IMPROVED |
| `per_question.q5_same.po_overall_pairs` | 0.68 | 0.867 | 0.187 | +27.50% | higher | IMPROVED |
| `per_question.q5_same.po_overall_pairs_complete` | 0.68 | 0.867 | 0.187 | +27.50% | higher | IMPROVED |
| `per_question.q4.mean_jaccard_run1_vs_run2` | 0.687 | 0.86 | 0.173 | +25.18% | higher | IMPROVED |
| `per_question.q4.mean_jaccard_run1_vs_run2_complete` | 0.687 | 0.86 | 0.173 | +25.18% | higher | IMPROVED |
| `per_question.q4.drift_count` | 43 | 33 | -10 | -23.26% | lower | IMPROVED |
| `per_question.q4.drift_count_complete` | 43 | 33 | -10 | -23.26% | lower | IMPROVED |
| `per_question.q3.mean_jaccard_run1_vs_run2` | 0.781 | 0.937 | 0.156 | +19.97% | higher | IMPROVED |
| `per_question.q3.mean_jaccard_run1_vs_run2_complete` | 0.781 | 0.937 | 0.156 | +19.97% | higher | IMPROVED |
| `per_question.q5_same.kappa_overall_pairs` | 0.317 | 0.373 | 0.056 | +17.67% | higher | IMPROVED |
| `per_question.q5_same.kappa_overall_pairs_complete` | 0.317 | 0.373 | 0.056 | +17.67% | higher | IMPROVED |
| `per_question.q1.mean_jaccard_run1_vs_run2` | 0.912 | 0.903 | -0.009 | -0.99% | higher | MOVED |
| `per_question.q1.mean_jaccard_run1_vs_run2_complete` | 0.912 | 0.903 | -0.009 | -0.99% | higher | MOVED |
| `failed_items` | 0 | 0 | 0 | n/a (0→0) | lower | EQUAL |
| `usage.http_errors` | 0 | 0 | 0 | n/a (0→0) | lower | EQUAL |
| `complete_case_items` | 50 | 50 | 0 | +0.00% | higher | EQUAL |
| `max_tokens` | 1200 | 1200 | 0 | +0.00% | higher | EQUAL |
| `n_items` | 50 | 50 | 0 | +0.00% | higher | EQUAL |
| `runs` | 3 | 3 | 0 | +0.00% | higher | EQUAL |
| `temperature` | 0.2 | 0.2 | 0 | +0.00% | higher | EQUAL |

## Findings

- **G1** `usage.calls` — higher-is-better moved -8.48% past ±5%
- **G1** `usage.completion_tokens` — higher-is-better moved -50.34% past ±5%
- **G1** `usage.http_429` — higher-is-better moved -17.65% past ±5%
- **G1** `usage.prompt_tokens` — higher-is-better moved -12.43% past ±5%
- **G1** `usage.reasoning_tokens` — higher-is-better moved -55.42% past ±5%
- **G1** `usage.truncated` — higher-is-better moved -93.33% past ±5%

## Advisories

- A1 `per_question.q1.drift_count` — moved -66.67% in the better direction
- A1 `per_question.q1.drift_count_complete` — moved -66.67% in the better direction
- A1 `per_question.q1.exact_match_3runs_rate` — moved +48.28% in the better direction
- A1 `per_question.q1.exact_match_3runs_rate_complete` — moved +48.28% in the better direction
- A1 `per_question.q2.drift_count` — moved -50.00% in the better direction
- A1 `per_question.q2.drift_count_complete` — moved -50.00% in the better direction
- A1 `per_question.q2.exact_match_3runs_rate` — moved +366.67% in the better direction
- A1 `per_question.q2.exact_match_3runs_rate_complete` — moved +366.67% in the better direction
- A1 `per_question.q2.mean_jaccard_run1_vs_run2` — moved +50.09% in the better direction
- A1 `per_question.q2.mean_jaccard_run1_vs_run2_complete` — moved +50.09% in the better direction
- A1 `per_question.q3.drift_count` — moved -67.86% in the better direction
- A1 `per_question.q3.drift_count_complete` — moved -67.86% in the better direction
- A1 `per_question.q3.exact_match_3runs_rate` — moved +86.36% in the better direction
- A1 `per_question.q3.exact_match_3runs_rate_complete` — moved +86.36% in the better direction
- A1 `per_question.q3.mean_jaccard_run1_vs_run2` — moved +19.97% in the better direction
- A1 `per_question.q3.mean_jaccard_run1_vs_run2_complete` — moved +19.97% in the better direction
- A1 `per_question.q4.drift_count` — moved -23.26% in the better direction
- A1 `per_question.q4.drift_count_complete` — moved -23.26% in the better direction
- A1 `per_question.q4.exact_match_3runs_rate` — moved +142.86% in the better direction
- A1 `per_question.q4.exact_match_3runs_rate_complete` — moved +142.86% in the better direction
- A1 `per_question.q4.mean_jaccard_run1_vs_run2` — moved +25.18% in the better direction
- A1 `per_question.q4.mean_jaccard_run1_vs_run2_complete` — moved +25.18% in the better direction
- A1 `per_question.q5_same.drift_count` — moved -58.33% in the better direction
- A1 `per_question.q5_same.drift_count_complete` — moved -58.33% in the better direction
- A1 `per_question.q5_same.exact_match_3runs_rate` — moved +53.85% in the better direction
- A1 `per_question.q5_same.exact_match_3runs_rate_complete` — moved +53.85% in the better direction
- A1 `per_question.q5_same.kappa_overall_pairs` — moved +17.67% in the better direction
- A1 `per_question.q5_same.kappa_overall_pairs_complete` — moved +17.67% in the better direction
- A1 `per_question.q5_same.po_overall_pairs` — moved +27.50% in the better direction
- A1 `per_question.q5_same.po_overall_pairs_complete` — moved +27.50% in the better direction
- A1 `usage.parse_errors` — moved -93.33% in the better direction
- A2 `complete_case_items` — exact equality
- A2 `failed_items` — both files report 0
- A2 `max_tokens` — exact equality
- A2 `n_items` — exact equality
- A2 `runs` — exact equality
- A2 `temperature` — exact equality
- A2 `usage.http_errors` — both files report 0
