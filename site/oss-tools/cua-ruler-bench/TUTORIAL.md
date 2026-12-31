# cua-ruler-bench — tutorial

A step-by-step walkthrough: first run, session format, tuning, reading the
report, the Python API, and troubleshooting. The laws table lives in
`README.md`; this file teaches you to use them.

## 0. What you are scoring

Computer-use agents ground on a screen two ways:

- **`som`** — Set-of-Marks: the harness overlays letter marks on candidate
  regions; the agent picks a **label**.
- **`ruler`** — coordinate grounding: the agent emits a **pixel `[x, y]`**
  click.

`cua-ruler-bench` scores both against the same element targets with one
margin law, and renders a zero-CDN HTML report (SoM overlay + click-miss
heatmap). One session JSON in, one self-contained HTML file out.

## 1. Install

```bash
pip install cua-ruler-bench        # or: uv tool install cua-ruler-bench
```

From a checkout:

```bash
pip install .                      # or: pip install -e .
python3 -m pytest -q               # 26-test suite, single file, no network
```

Verify the entry point:

```bash
cua-ruler-bench --version          # prints the package version, exit 0
```

## 2. First evaluation (no setup)

The bundled demo fixture is a 12-trial synthetic checkout page (6 elements,
shuffled input order, 8 hits):

```bash
cua-ruler-bench --fixture --out report.html
```

The stdout line is the decision banner, verbatim:

```
BLOCK: checkout-page-demo | 8/12 hits (66.67%) | som 66.67% (4/6) ruler 66.67% (4/6) | tolerance 10px
```

Read it field by field:

| Field | Meaning |
|---|---|
| `BLOCK` | decision: `PASS` (hit rate ≥ pass threshold, default 90) / `WARN` (≥ warn, default 70) / `BLOCK` (else) |
| `checkout-page-demo` | the session's `suite` name |
| `8/12 hits (66.67%)` | total hits / trials and the overall rate (Decimal, 0.01, ROUND_HALF_UP) |
| `som 66.67% (4/6) ruler 66.67% (4/6)` | per-strategy rate and hit/trial counts |
| `tolerance 10px` | the hit margin tolerance actually used |

Exit codes are CI-friendly: **0** = pass, **1** = warn, **2** = block,
**64** = usage/data error. A `BLOCK` decision on the demo fixture is the
expected result — the fixture is deliberately imperfect so the report has
misses to show.

## 3. The session format

```json
{
  "suite": "checkout-page-demo",
  "viewport": { "width": 1280, "height": 800 },
  "elements": [
    { "id": "el-cart", "mark": "C", "label": "Add to cart", "bbox": [880, 620, 240, 48] }
  ],
  "trials": [
    { "trial_id": "t-som-02", "strategy": "som",   "target": "el-cart", "prediction": "C" },
    { "trial_id": "t-rul-01", "strategy": "ruler", "target": "el-cart", "prediction": [900, 630] }
  ]
}
```

- `elements[].id` — unique element id; `trials[].target` references it.
- `elements[].mark` — the SoM label; unique and **case-sensitive**
  (`"b"` vs `"B"` is a miss, not a typo forgiveness).
- `elements[].bbox` — `[x, y, w, h]` integers in viewport pixels;
  `x, y >= 0`, `w, h > 0`; booleans rejected.
- `trials[].prediction` — `som` → a mark string; `ruler` → a `[x, y]`
  number pair. The type must match the strategy.
- Extras (`agent`, per-trial `screenshot`, …) are tolerated, never scored.
- Input order never matters: elements sort by id, trials by
  `(strategy, trial_id)`. No timestamps → the same JSON always produces
  byte-identical output.

## 4. The margin law (the whole scoring model)

Margin = Euclidean distance from the scored point to the target bbox, with
two special cases:

- **Inside the bbox → margin 0** (a hit at any tolerance ≥ 0).
- **`som` label hit → margin 0**; `som` wrong mark → distance from the
  *selected element's* center; unknown mark → **orphan** (no distance,
  always a miss; excluded from mean/median/worst stats).

Hit iff `margin <= tolerance` (**inclusive**; default 10 px). Every
boundary is a test pin: `margin == tolerance` hits, `tolerance + 1`
misses.

## 5. Tuning

```bash
# Tighten the hit tolerance (0 px = exact-edge precision)
cua-ruler-bench session.json --tolerance 0 --out report.html

# CI-friendly thresholds (e.g. gate a PR at 80/60 instead of 90/70)
cua-ruler-bench session.json --pass-threshold 80 --warn-threshold 60 --out report.html

# JSON summary instead of / next to HTML
cua-ruler-bench session.json --out report.html --json-out summary.json

# Pipe from a capture harness
cat session.json | cua-ruler-bench - --out report.html
```

Guidance: keep the default 10 px for agent-vs-agent comparisons (it absorbs
sub-pixel jitter without hiding real misses); drop to 0–2 px when auditing
a deterministic tool; raise thresholds only with a written reason — the
ladder is the contract.

## 6. Reading the HTML report

`--out report.html` writes ONE self-contained file (no `<link>`, no remote
`src`/`href` — the suite asserts it):

1. **Decision banner** — the stdout line above, styled.
2. **Hit-rate cards** — overall + per strategy.
3. **Per-strategy stats** — trials / hits / misses / rate / mean / median /
   worst miss margin. Orphan margins excluded from the margin stats.
4. **Set-of-Marks overlay** — every element with its mark; trial targets
   highlighted green.
5. **Click-miss heatmap** — one dot per trial; miss dots colored
   green→red by margin relative to 4× tolerance; dashed target boxes; miss
   vectors; off-screen dots clamped for display only.
6. **Hit/miss filter chips** and the full trial table.

It opens offline from a USB stick and renders identically on a locked-down
CI box — that is the point of the zero-CDN law.

## 7. Python API

```python
from cua_ruler_bench import evaluate, load_fixture, render_html, render_json

report = evaluate(load_fixture(), tolerance=10, pass_threshold=90.0, warn_threshold=70.0)

print(report.decision)                        # 'block' (str attribute, not a method)
print(report.hit_rate)                        # Decimal, e.g. 66.67
print(report.stats["som"].mean_miss_margin)   # per-strategy stats
open("report.html", "w").write(render_html(report))

for t in report.trials:
    print(t.trial_id, t.strategy, t.status, t.margin)   # margin None for orphans
```

`evaluate(raw, ...)` takes the parsed session dict; `render_json(report)`
is the stable JSON summary the CLI writes with `--json-out`.

## 8. Determinism and CI

- No clock, no randomness, stable ordering — byte-identical renders across
  input permutations (pinned by tests).
- Exit codes make the CLI a drop-in CI gate: `set -e` or
  `cua-ruler-bench session.json --pass-threshold 90 || exit $?`.
- The suite runs with `python3 -m pytest -q` from the checkout
  (`testpaths = ["tests"]`, one file, ~0.3 s, zero network).

## 9. Troubleshooting (exit 64 catalog)

| Message (stderr) | Cause | Fix |
|---|---|---|
| `give either --fixture or a session path, not both` | both flags set | drop one |
| `give a session JSON path, '-' for stdin, or --fixture` | no input | add one |
| `cua-ruler-bench: <json error>` | malformed JSON | validate with `python3 -m json.tool` |
| `duplicate id/mark` | elements not unique | ids and marks are globally unique |
| bbox law error | non-int / negative x,y / zero w,h / bool | `[x, y, w, h]` ints, `x,y>=0`, `w,h>0` |
| strategy/type mismatch | `som` with `[x, y]` or `ruler` with a mark | match prediction type to strategy |
| unknown target | trial targets an id not in elements | fix the id |
| `cua-ruler-bench: <OSError>` | unreadable/unwritable path | check paths and permissions |

A `som` prediction of an unknown mark is NOT an error: it is an **orphan**
— a scored miss with no margin.

## 10. Where to go next

- `README.md` — the full laws table, repository layout, upstream citations.
- `docs/H3-PROMO-STORYBOARD.md` — the 10-15 s SFW promo clip storyboard
  (base + `minimax_h3_ref2v_turbo_4step` only; the zero-CDN/offline theme).
- `tests/test_cua_ruler_bench.py` — 26 pins; read it as executable spec.
- Upstream contribution specs (inspect_ai + promptfoo wedges):
  `../../docs/UPSTREAM-OSS-PR-SPECS-2026-12-23.md` (Work2027-internal).
