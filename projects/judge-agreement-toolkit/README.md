# judge-agreement-toolkit

Standalone, **stdlib-only** Python toolkit for LLM-judge reliability:
Cohen's kappa, Krippendorff's alpha, percentile bootstrap confidence
intervals, and dark-mode SVG reliability charts generated from synthetic
eval logs. No numpy/scipy, no plotting library — charts are pure string
SVG (GitHub-dark palette).

Deterministic: same seed -> byte-identical logs, statistics and charts.

## Quickstart

```bash
cd /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/projects/judge-agreement-toolkit

# generate artifacts (defaults: 200 units x 3 judges, 4 categories,
# agreement 0.75, seed 42) into ./artifacts/
python3 -m judge_agreement

# targeted test suite (pytest only; no repo-wide sweep)
python3 -m pytest tests/ -q
```

## What it computes

| statistic | notes |
|---|---|
| observed / expected agreement (`po`, `pe`) | judge 0 vs judge 1 |
| Cohen's kappa | pairwise (j0 vs j1) **and** mean over all rater pairs |
| Krippendorff's alpha | coincidence-matrix formulation; `nominal` + `interval` metrics; `None` = missing allowed |
| bootstrap CIs | percentile method, unit-level resampling, seeded |
| interpretation | Landis & Koch (1977) bands for kappa |

## Conventions pinned by tests

- `pe == 1` (both raters constant): kappa = 1.0 when `po == 1`, else 0.0.
- Alpha with a single category present: 1.0.
- Alpha normalization: `alpha = 1 - (n - 1) * Do_raw / De_raw`, where
  `Do_raw = sum_{c!=k} o_ck * delta^2(c,k)` and
  `De_raw = sum_{c!=k} n_c * n_k * delta^2(c,k)`; `o` is the coincidence
  matrix (every ordered within-unit POSITION pair contributes weight
  `1/(m_u - 1)`), `n = sum(o)` is the total pairable-value count and
  `n_c` the row sums. This is the Wikipedia/Krippendorff form
  `alpha = 1 - (n-1) * D_o / D_e`.
- Units with < 2 non-missing values drop out (unpairable); at least one
  unit must have >= 2 values, else ValueError.
- CIs use the nearest-rank percentile method.

## Reproducibility

`artifacts/` holds the committed output of the default run (200 units,
3 judges, 4 categories, agreement 0.75, seed 42):
`synthetic_eval_logs.json`, `reliability_summary.svg`,
`confusion_matrix.svg`, `bootstrap_ci.svg`. Re-running
`python3 -m judge_agreement` reproduces them byte-identically (pinned by
`tests/test_pipeline.py::test_pipeline_reproducible`). No timestamps are
written on purpose.

## Layout

```
judge_agreement/
  stats.py       # kappa / alpha / bootstrap CI / Landis-Koch bands
  synthetic.py   # seeded synthetic eval-log generation
  charts.py      # dark-mode SVG chart templates
  cli.py         # run_pipeline + argparse CLI
  __main__.py    # python3 -m judge_agreement
tests/           # targeted pytest suite (stats, synthetic, charts, pipeline)
artifacts/       # committed default-run output
```
