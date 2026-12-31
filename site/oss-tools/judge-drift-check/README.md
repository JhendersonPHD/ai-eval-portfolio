# judge-drift-check

[![Version](https://img.shields.io/badge/version-v0.4.0-0ea5e9.svg)](pyproject.toml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-10b981.svg)](LICENSE)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0%20%28stdlib%29-10b981.svg)](pyproject.toml)
[![Tests: 91 passing](https://img.shields.io/badge/tests-91%20passing-10b981.svg)](tests/)

Measure whether your LLM-judge panel actually agrees with itself. Six
metrics, one command, one self-contained HTML report:

- **A/B swap flips** — the same rater judges the same pair in both
  presentation orders; a *flip* is a different preference. High flip rate =
  the judge's opinion depends on which answer it saw first.
- **Verbosity bias** — per-rater longer-win rate: how often the longer
  response won a non-tie judgment.
- **Krippendorff's alpha** — nominal inter-rater reliability across the whole
  panel, with missing-data support (items judged by one rater are skipped).
- **Checkpoint calibration drift (`v0.2.0`)** — compares judge agreement across
  named checkpoints against the baseline checkpoint (`CAL-001` / `CAL-002`).
- **Pairwise agreement (`v0.3.0`)** — Cohen's kappa (each rater's own
  marginals) and pairwise Krippendorff alpha (pooled marginals) for every
  rater pair, with seeded bootstrap 95% confidence intervals.
- **Rubric-swap sensitivity (`v0.3.0`)** — re-scores the panel under four
  canonical-label policies (AB order, BA order, file order, drop ties) and
  flags when agreement moves enough to change the reliability band.
- **Agreement summary chart (`v0.4.0`)** — `--summary-out` /
  `render_summary_html()` writes a compact static HTML: an inline-SVG
  forest plot of panel + pairwise alpha/kappa point estimates with
  bootstrap CI whiskers, plus the rater-pair table. No scripts, no CDN.

Zero dependencies. Deterministic: same JSON in, same report out. No CDN, no
web fonts, no analytics — the report opens from disk with the network
unplugged.

```text
# Verified output (`judge-drift-check --fixture --out report.html`, exit code 2):
BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 204 | report report.html
# With bootstrap CIs (`--bootstrap 200`; adds the alpha CI, score 214):
BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, alpha 95% CI [-0.250, 1.000], mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 214 | report report.html
```

## Install

From a local checkout (works today, zero external dependencies):

```bash
pip install .                          # or: pip install -e .
python3 -m pytest -q                   # 91 passed
```

Or run directly from the checkout without installing:

```bash
PYTHONPATH=src python3 -m judge_drift_check.cli --fixture --out report.html
```

Once published to PyPI (`v0.3.0`):

```bash
pip install judge-drift-check          # or: uv tool install judge-drift-check
```

## Quickstart

```bash
# 1. Check installed version (`judge-drift-check 0.4.0`)
judge-drift-check --version
```

## Expected output — step 2 (fixture, rc=2)

```bash
# 2. Run the bundled demo fixture (no setup, proves the install works; rc=2)
judge-drift-check --fixture --out report.html
```

```text
BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 204 | report report.html
```

## Expected output — step 3 (bootstrap, rc=2)

```bash
# 3. Add deterministic bootstrap 95% CIs for alpha and kappa (rc=2)
judge-drift-check --fixture --out report.html --bootstrap 200
```

```text
BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, alpha 95% CI [-0.250, 1.000], mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 214 | report report.html
```

```bash
# 3b. Compact zero-CDN agreement summary chart (forest plot + CI whiskers, rc=2)
judge-drift-check --fixture --summary-out summary.html --bootstrap 200

# 4. Score your own judgments file with machine-readable JSON export
judge-drift-check judgments.json --out report.html --json-out summary.json

# 5. Pipe from a capture script
cat judgments.json | judge-drift-check - --out report.html
```

Exit codes are CI-friendly: `0` = pass, `1` = warn, `2` = block, `64` = usage
or schema error.

## Input schema

`judge-drift-check/judgments-1` — every judgment names its **canonical**
responses, so swap comparison is a plain equality check:

```json
{
  "items": [
    {"id": "q01", "prompt": "...", "response_a": "...", "response_b": "..."}
  ],
  "judgments": [
    {"item_id": "q01", "rater": "judge-v1", "presented_first": "response_a", "choice": "response_b"},
    {"item_id": "q01", "rater": "judge-v1", "presented_first": "response_b", "choice": "response_a"}
  ]
}
```

`presented_first` and `choice` are both `response_a` / `response_b`
(`choice` may also be `tie`). Raters can be LLM judges, humans, or repeated
runs of the same judge — anything that assigns a category.

## What it computes

| Metric | Law | Signal |
|---|---|---|
| Position bias | flip rate over all (rater, item) pairs judged in **both** orders; a flip is any canonical-choice difference, tie transitions included | `POS-001` block > 25%, `POS-002` warn > 10% |
| Verbosity bias | per rater: longer-win rate over non-tie judgments; verdict bands ≥ 0.65 longer-favoring, ≤ 0.35 shorter-favoring | `VERB-001` block ≥ 0.80 with ≥ 5 judgments, `VERB-002` warn ≥ 0.65 with ≥ 3 |
| Reliability | Krippendorff's alpha (nominal, coincidence matrix) over one canonical label per (rater, item) — the AB-order judgment wins the tie-break so the swap is not double-counted | `REL-001` block < 0.667, `REL-002` warn < 0.80 |
| Calibration drift | per-checkpoint agreement drop vs baseline checkpoint (`BASELINE_CHECKPOINT`) | `CAL-001` block, `CAL-002` warn |
| Pairwise agreement | Cohen's kappa (own marginals) + pairwise Krippendorff alpha (pooled marginals) per rater pair sharing ≥ 1 item | reported, no signal |
| Bootstrap CI | seeded percentile bootstrap 95% CI over item resamples for alpha and kappa (`--bootstrap N`, `--seed`) | `BOOT-001` warn when the alpha CI straddles 0.667 |
| Rubric-swap sensitivity | alpha under four canonical-label policies (AB-order default, BA-order, file-order, drop-ties) with Δ vs default | `RUB-001` block on band shift or \|Δalpha\| ≥ 0.25, `RUB-002` warn ≥ 0.10 |

Decision: any block signal → **block**; else any warn → **warn**; else
**pass**. Score = 40·blocks + 10·warns + flips.

Determinism rules pinned by tests: duplicate presentation orders resolve
first-occurrence-wins; items with fewer than two raters are excluded from
alpha; single-category data yields alpha 1.0.

Bootstrap intervals are seeded: `--bootstrap N --seed S` (default seed
`20261223`) resamples items with replacement under `random.Random(seed)`,
so the same judgments and seed always reproduce the same interval.

## Python API

```python
from judge_drift_check import load_fixture_parsed, evaluate, render_html, render_json

items, judgments = load_fixture_parsed()
report = evaluate(items, judgments)
print(report.decision, report.score, report.counts)
open("report.html", "w").write(render_html(report))
for signal in report.signals:
    print(signal.code, signal.severity, signal.message)
for row in report.position.rows:      # every swap pair, flipped or stable
    print(row.rater, row.item_id, row.flipped)
```

Pairwise agreement and bootstrap CIs are first-class too:

```python
from judge_drift_check import (
    alpha_bootstrap_ci, canonical_labels, load_tutor_fixture_parsed,
    pairwise_agreement,
)

items, judgments = load_tutor_fixture_parsed()  # bundled 3-rater panel
labels = canonical_labels(judgments)
for pair in pairwise_agreement(labels):
    print(pair.rater_a, pair.rater_b, pair.shared_items, pair.alpha, pair.kappa)
ci = alpha_bootstrap_ci(labels, iterations=1000)  # seeded → deterministic
print(ci.point, ci.low, ci.high, ci.valid)
```

Or build documents yourself:

```python
from judge_drift_check import parse_judgment_set, krippendorff_alpha

items, judgments = parse_judgment_set(my_doc)   # raises JudgmentSetError
alpha = krippendorff_alpha({("judge-v1", "q01"): "response_b",
                            ("human-1",  "q01"): "response_a"})
```

## The report

`--out report.html` writes a single file: a decision banner with counts,
metric cards (flip rate, alpha + band + 95% CI, verbosity signals), a
signals list, a per-rater verbosity table, a pairwise-agreement table, a
rubric-swap sensitivity table, and a swap-pair detail table with
**All/Flips/Stable filter chips** and a live text filter. No `<link>`, no
remote `src`/`href` — the test suite asserts it.

`--summary-out summary.html` writes the compact companion: a decision
banner with the alpha CI note, an inline-SVG forest plot (panel alpha,
panel kappa, and every rater pair's alpha/kappa as point estimates; CI
whiskers wherever a bootstrap ran), and the rater-pair table. Static —
no `<script>`, no remote refs; the test suite asserts it.

## Repository layout

```
pyproject.toml                      # setuptools, src layout, zero runtime deps
src/judge_drift_check/
  model.py                          # Item / Judgment / metric results / DriftReport
  metrics.py                        # parsing, swap flips, verbosity, Krippendorff alpha, decision
  agreement.py                      # Cohen's kappa, pairwise alpha, bootstrap CIs, rubric variants
  report.py                         # zero-CDN HTML + JSON renderers + agreement summary chart
  fixtures.py                       # bundled demo fixture loaders
  cli.py                            # argparse entry point
  fixtures/judgments.json           # demo: 6 items, 3 raters, 4 flips, negative alpha
  fixtures/tutor_panel.json         # demo: 6 kids-tutor items, 3 raters, 2 flips, low alpha
tests/test_metrics.py               # 55 tests: schema, every metric, drift, report, CLI
tests/test_agreement.py             # 30 tests: kappa, pairwise, bootstrap CI pins, rubrics
tests/test_summary_chart.py         # 6 tests: zero-CDN summary chart + CLI --summary-out
TUTORIAL.md                         # end-to-end walkthrough & checkpoint drift guide
docs/H3_CLIP_STORYBOARD.md          # 10-15s SFW courtroom scale-swap clip concept
docs/CI.md                          # GitHub Actions CI guide (rc contract, workflow, drift watch)
docs/RELEASE-v0.2.0.md              # draft GitHub release notes (owner-gated publish)
docs/RELEASE-v0.3.0.md              # draft GitHub release notes for v0.3.0 (owner-gated publish)
docs/RELEASE-v0.4.0.md              # draft GitHub release notes for v0.4.0 (owner-gated publish)
```

## Where the metrics come from

Verified against live sources on 2026-12-23:

- **Position and verbosity bias in LLM judges** — the MT-Bench /
  LLM-as-a-judge study documents position bias, verbosity bias, and
  self-enhancement as the core judge failures, and uses order swapping as the
  consistency check this package automates.
  <https://arxiv.org/abs/2306.05685>,
  <https://befailproof.ai/learn/llm-judge-bias/>,
  <https://samaustinai.com/llm-judge-bias-position-verbosity-self-preference>
- **Krippendorff's alpha** — the standard chance-corrected agreement
  coefficient for any number of raters, categories, and missing data; the
  ≥ 0.80 reliable / ≥ 0.667 tentative bands are the published conventions.
  <https://encord.com/blog/interrater-reliability-krippendorffs-alpha/>
- **Pairwise agreement, kappa, and bootstrap CIs** — the rater-agreement
  library is the reference stdlib-only Python implementation of Cohen's
  kappa and Krippendorff's alpha with bootstrap intervals; the IAA kit and
  the inter-annotator agreement guide document the same conventions.
  <https://github.com/joanna-ciesielski/rater-agreement>,
  <https://pypi.org/project/rater-agreement/>,
  <https://auraone.ai/open/iaa-kit>,
  <https://mbrenndoerfer.com/writing/inter-annotator-agreement-kappa-alpha-reliability>

## Notes

- MIT licensed. Python ≥ 3.9, standard library only.
- No hostnames, credentials, or internal paths in the package: it is air-gap
  clean and can be extracted to `github.com/JhendersonPHD/judge-drift-check`
  as-is.

## License

MIT — see [LICENSE](LICENSE).
