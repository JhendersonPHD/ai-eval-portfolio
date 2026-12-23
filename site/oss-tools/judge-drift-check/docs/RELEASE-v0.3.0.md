# Draft GitHub Release Notes — `judge-drift-check` `v0.3.0`

> **Release status:** Draft staged locally (`0` git pushes, `0` public PyPI uploads). Ready for owner publish to `github.com/JhendersonPHD/judge-drift-check`.

## Highlights (`v0.3.0`)

- **Pairwise agreement** — Cohen's kappa (each rater's own marginals) and pairwise Krippendorff alpha (pooled marginals) for every rater pair sharing ≥ 2 items (`pairwise_agreement()`, `PairwiseAgreement`).
- **Bootstrap confidence intervals** — seeded, deterministic item-level percentile CIs for alpha and kappa (`--bootstrap N`, `--seed`, default seed `20261223`); `BOOT-001` warn when the alpha CI straddles the tentative band (0.667).
- **Rubric-swap sensitivity** — alpha under four canonical-label policies (AB-order default, BA-order, file-order, drop ties) with Δ vs default; `RUB-001` block on band shift or |Δalpha| ≥ 0.25, `RUB-002` warn ≥ 0.10 (`rubric_sensitivity()`, `RubricRow`).
- **Second bundled fixture** — `fixtures/tutor_panel.json`: the kids-tutors panel (two LLM judges in both orders + one single-order human parent), 6 items, 3 raters.
- **Report + CLI** — the HTML report gains pairwise-agreement and rubric-swap tables and the alpha CI on its card; stdout gains `alpha 95% CI [...]`, `mean kappa X.XXX`, `rubric max-delta X.XXX`; negative `--bootstrap` exits 64.
- **63 tests** (44 metrics/report/CLI + 19 agreement), ruff-clean, zero dependencies, same rc contract (`0` pass / `1` warn / `2` block / `64` usage).

## Verified Command Receipts

```text
$ judge-drift-check --version
judge-drift-check 0.3.0

$ judge-drift-check --fixture --out report.html
BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 204 | report report.html
# exit code: 2

$ python3 -m pytest -q
63 passed
```

## Owner Pre-Publish Checklist

- [ ] Push `v0.3.0` tag to the public repository (owner-gated; the `v0.2.0` publish is still pending).
- [ ] Configure PyPI Trusted Publishing (OIDC) and verify `pip install judge-drift-check==0.3.0` in a clean venv.
