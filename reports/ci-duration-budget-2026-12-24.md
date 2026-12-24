# CI duration budget — `(jobs)`

Verdict: **PASS** · steps 22 · budgets 15 · findings 0 · advisories 0

## Job: `Offline Benchmark & Regression Gate`

| step | seconds | budget (pattern) | verdict |
|---|---|---|---|
| Install offline eval dependencies | 22.0 | 300s (`*/Install offline eval dependencies`) | ok |
| Run full offline pytest regression suite | 21.0 | 1200s (`*/Run full offline pytest regression suite`) | ok |
| Checkout repository | 9.0 | 60s (`*/Checkout*`) | ok |
| Recompute offline benchmarks against committed artifacts | 2.0 | 600s (`*/Recompute offline benchmarks*`) | ok |
| Set up job | 2.0 | 60s (`*/Set up job`) | ok |
| Post Checkout repository | 1.0 | 120s (`*/Post *`) | ok |
| Set up Python 3.12 | 1.0 | 120s (`*/Set up Python*`) | ok |
| Assert zero mutation of committed artifacts | 0.0 | 120s (`*/Assert zero mutation*`) | ok |
| Complete job | 0.0 | 30s (`*/Complete job`) | ok |
| Post Set up Python 3.12 | 0.0 | 120s (`*/Post *`) | ok |
| Run standalone matcher-bench unit suite | 0.0 | 300s (`*/Run standalone matcher-bench unit suite`) | ok |
| Verify case-study JSON-LD + canonical URL contract | 0.0 | 300s (`*/Verify *`) | ok |
| Verify every benchmark reproduces at its recorded seed | 0.0 | 300s (`*/Verify *`) | ok |
| Verify prompt-cache artifact reproducibility | 0.0 | 300s (`*/Verify *`) | ok |
| Verify video meta parity (og:video + video sitemap) | 0.0 | 300s (`*/Verify *`) | ok |

## Job: `deploy`

| step | seconds | budget (pattern) | verdict |
|---|---|---|---|
| Deploy to GitHub Pages | 6.0 | 120s (`deploy/*`) | ok |
| Checkout | 3.0 | 60s (`*/Checkout*`) | ok |
| Set up job | 2.0 | 60s (`*/Set up job`) | ok |
| Upload GitHub Pages artifact | 2.0 | 120s (`deploy/*`) | ok |
| Post Checkout | 1.0 | 120s (`*/Post *`) | ok |
| Complete job | 0.0 | 30s (`*/Complete job`) | ok |
| Configure GitHub Pages | 0.0 | 120s (`deploy/*`) | ok |

## Findings

| law | kind | target | detail |
|---|---|---|---|
| — | clean | | every step and job inside budget |

## Advisories

| law | kind | target | detail |
|---|---|---|---|
| — | none | | |
