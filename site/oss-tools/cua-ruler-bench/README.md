# cua-ruler-bench

[![Version](https://img.shields.io/badge/version-v0.1.0-0ea5e9.svg)](pyproject.toml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-10b981.svg)](LICENSE)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0%20%28stdlib%29-10b981.svg)](pyproject.toml)
[![Tests: 51 passing](https://img.shields.io/badge/tests-51%20passing-10b981.svg)](tests/)

Score how well a computer-use agent **grounds** on a screen: compare
**Set-of-Marks** label picks against **coordinate-ruler** pixel clicks,
with hit-margin statistics and a **zero-CDN click-miss heatmap HTML report**.

One session JSON in, one self-contained HTML file out: per-strategy hit
rates, miss-margin stats (mean / median / worst), a Set-of-Marks target
overlay, and a heatmap where every miss dot is colored by how far it landed
from its target. No CDN, no web fonts, no analytics — it opens offline from
a USB stick and renders identically on a locked-down CI box.

```
BLOCK: checkout-page-demo | 8/12 hits (66.67%) | som 66.67% (4/6) ruler 66.67% (4/6) | tolerance 10px
```

## Install

```bash
pip install cua-ruler-bench          # or: uv tool install cua-ruler-bench
```

From a checkout:

```bash
pip install .                          # or: pip install -e .
python3 -m pytest -q                   # single-file suite
```

## Quickstart

```bash
# 1. Evaluate the bundled synthetic demo fixture (no setup, proves the install)
cua-ruler-bench --fixture --out report.html

# 2. Evaluate a real session dump
cua-ruler-bench session.json --out report.html --json-out summary.json

# 3. Tighten the hit tolerance (default 10 px)
cua-ruler-bench session.json --tolerance 0 --out report.html

# 4. CI-friendly thresholds
cua-ruler-bench session.json --pass-threshold 80 --warn-threshold 60

# 5. Pipe from a capture harness
cat session.json | cua-ruler-bench - --out report.html
```

Exit codes are CI-friendly: `0` = pass, `1` = warn, `2` = block,
`64` = usage/data error.

## The session format

```json
{
  "suite": "checkout-page-demo",
  "viewport": { "width": 1280, "height": 800 },
  "elements": [
    { "id": "el-cart", "mark": "C", "label": "Add to cart", "bbox": [880, 620, 240, 48] }
  ],
  "trials": [
    { "trial_id": "t-som-02", "strategy": "som", "target": "el-cart", "prediction": "C" },
    { "trial_id": "t-rul-01", "strategy": "ruler", "target": "el-cart", "prediction": [900, 630] }
  ]
}
```

Laws (all strict; any breach is a `64` usage error):

| Law | Rule |
|---|---|
| marks | element `id` and `mark` globally unique; marks are **case-sensitive** (`"b"` vs `"B"` misses) |
| bbox | `[x, y, w, h]` integers, `x,y >= 0`, `w,h > 0`, booleans rejected |
| strategy | whitelist `som` / `ruler`; prediction type must match (`som` → mark string, `ruler` → `[x, y]` numbers) |
| margin | Euclidean distance from the scored point to the target bbox; **0 when inside**; `som` label hit = 0; `som` wrong mark = distance from the selected element's center; unknown mark = **orphan** (no distance, always a miss) |
| hit | `margin <= tolerance` (inclusive), default tolerance 10 px |
| rates | `Decimal` quantize 0.01 `ROUND_HALF_UP`; orphan margins excluded from mean/median/worst |
| decision | overall hit rate `>= pass` (default 90) → pass; `>= warn` (default 70) → warn; else block |
| order | elements sorted by id, trials by `(strategy, trial_id)` — input order never matters; no timestamps, so the same JSON always produces byte-identical output |

Extras (`agent`, per-trial `screenshot`, …) are tolerated and never scored.
Empty `trials` is the zero state: `0.00%`, block, `_(no trials)_` in the report.

## The report

`--out report.html` writes a single file with: a decision banner, hit-rate
cards, per-strategy stats (trials / hits / misses / rate / mean / median /
worst miss margin), a **Set-of-Marks target overlay** (every element with
its mark; trial targets highlighted green), a **click-miss heatmap** (one
dot per trial; miss dots colored green→red by margin relative to 4×
tolerance, dashed target boxes, miss vectors, off-screen dots clamped for
display only), hit/miss filter chips, and the full trial table. The test
suite asserts there is no `<link>` and no remote `src`/`href`.

## Python API

```python
from cua_ruler_bench import evaluate, load_fixture, render_html, render_json

report = evaluate(load_fixture(), tolerance=10, pass_threshold=90.0, warn_threshold=70.0)
print(report.decision, report.hit_rate, report.stats["som"].mean_miss_margin)
open("report.html", "w").write(render_html(report))
for t in report.trials:
    print(t.trial_id, t.strategy, t.status, t.margin)
```

## Docs

- **`TUTORIAL.md`** — step-by-step walkthrough: first run, session format, the margin law, tuning, reading the report, the Python API, and an exit-64 troubleshooting catalog.
- **`docs/H3-PROMO-STORYBOARD.md`** — the 10-15 s SFW promo clip storyboard (base + `minimax_h3_ref2v_turbo_4step` only; zero-CDN / opens-from-a-USB-stick theme).
- **`docs/CI.md`** — GitHub Actions CI usage guide: the rc contract, verified local pytest/CLI commands (51/51, fixture BLOCK rc=2), paste-ready workflow, hit-rate drift watch.
- Upstream contribution specs (inspect_ai + promptfoo wedges): `../../docs/UPSTREAM-OSS-PR-SPECS-2026-12-23.md` (Work2027-internal).

## Repository layout

```
pyproject.toml                          # setuptools, src layout, zero runtime deps
src/cua_ruler_bench/
  model.py                              # session laws, margin math, stats, decision
  report.py                             # zero-CDN HTML renderer (SVG overlay + heatmap)
  fixtures.py                           # importlib.resources demo-fixture loader
  cli.py                                # argparse entry point
  fixtures/demo_session.json            # 12-trial synthetic demo (shuffled input order)
tests/test_cua_ruler_bench.py           # laws: scoring, margins, order, report, CLI
```

## Where the strategy names come from

- **Set-of-Marks** — Cheng et al., *Set-of-Marks Prompting Enables Commercial
  Multi-modal Models to Ground Details in Zero-Shot Image Understanding*,
  <https://arxiv.org/abs/2310.11441>: overlay labeled marks on candidate
  regions and let the model pick a label instead of emitting coordinates.
- **Coordinate grounding** — the SeeClick line of work (LQAI, *SeeClick:
  Harnessing GUI Grounding for Advanced Visual GUI Agents*,
  <https://arxiv.org/abs/2401.10935>) trains agents to emit the pixel
  coordinate directly; this bench scores exactly that against the SoM
  alternative, verified via `search_hub.py --mode web`.

The package itself fetches nothing at evaluation time.

## License

MIT — see [LICENSE](LICENSE).

## Notes

- MIT licensed. Python >= 3.9, standard library only.
- Air-gap clean: no hostnames, credentials, or internal paths; extractable
  to `github.com/JhendersonPHD/cua-ruler-bench` as-is.
- Deterministic by construction: no clock, no randomness, stable ordering —
  the test suite pins byte-identical renders across input permutations.
