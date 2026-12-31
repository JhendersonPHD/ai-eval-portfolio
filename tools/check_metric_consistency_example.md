# Case Study 99 — Synthetic Metric Consistency Fixture (example, not dogfood)

## Executive Summary

The study ran `600` synthetic problems across `5` strategies with seed
`20261218`. Verifier rerank reached **`84.17%`** vs pass@1 **`43.83%`**
(**`+40.34 pp`**), capturing **`72.0%`** of the oracle headroom.

Drifted stat (planted S2): the summary also claims **`91.5%`**
easy-regime accuracy, a figure that never appears in the body.

Unit drift (planted U1): the summary states the headroom capture as
**`72.0 pp`** while the body only ever writes it as `72.0%`.

## 1. Method

`600` problems, `5` strategies, pure NumPy, seed `20261218`.

## 2. Results

Rerank reached `84.17%` vs `43.83%` pass@1 (`+40.34 pp`). Headroom
capture measured at `72.0%`.

```text
91.5 72.0 pp 999.99
```