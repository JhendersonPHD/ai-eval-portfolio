# CS 28 — Test-Time Compute Scaling: Best-of-N, Self-Consistency & Verifier Economics

Offline, CPU-only, deterministic NumPy benchmark (`seed=20261218`, `raw_sha256: c794145f341b`)
comparing five inference-time scaling strategies on a controlled synthetic reasoning-problem
testbed (`600` problems: `300` easy `p~U(0.60,0.95)` + `300` hard `p~U(0.05,0.35)`, two
correlated trap answers per problem, nested candidate budgets `N=1..64`):

- `pass_at_1` — single-sample baseline (no extra compute).
- `majority_vote` — plurality self-consistency (Wang et al. 2022, `arXiv:2203.11171v4`).
- `best_of_n_oracle` — compute ceiling: any-correct among N (Brown et al. 2024, `arXiv:2407.21787v3`).
- `best_of_n_verifier` — rerank by noisy verifier score (Lightman et al. 2023, `arXiv:2305.20050v1`).
- `verify_then_vote` — verifier filters to top `ceil(N/2)`, then plurality vote (Snell et al. 2024 family, `arXiv:2408.03314v1`).

Verifier calibration noise `sigma_v in {0, 0.25, 0.5, 1.0, 2.0}` scales a fixed per-candidate
noise stream (`score = 0.75*1[correct] + 0.25*quality + sigma_v*eps`). Compute model:
`C_GEN = 1.00` unit/sample, `C_VER = 0.15` unit/score; iso-compute frontier at
`B in {16, 64, 256}` units.

## Reproduce

```bash
python3 eval_test_time_compute.py
pytest -q test_test_time_compute_eval.py
```

## Artifacts

- `results.json` — deterministic measurements (`raw_sha256: c794145f341b`, wall-clock excluded from digest).
- `chart_ttc_scaling.svg` / `.png` — accuracy-vs-N curves, noise sweep, verifier AUC/ECE, iso-compute regime split.
- `chart_verifier_economics.svg` / `.png` — iso-compute frontier and N=64 cost decomposition.

Case study: [`case-studies/case-study-28-test-time-compute-verifier-eval.md`](../../case-studies/case-study-28-test-time-compute-verifier-eval.md) ·
HTML companion: [`site/test-time-compute-verifier-eval.html`](../../site/test-time-compute-verifier-eval.html)
