# judge-drift-check — tutorial

Measure LLM-judge drift from a judgments file: A/B position-swap flips,
verbosity bias, Krippendorff's alpha, calibration drift across judge
checkpoints, pairwise agreement with bootstrap CIs, and rubric-swap
sensitivity. Zero dependencies (stdlib only), deterministic, and the HTML
report is one self-contained file (no CDN, no network at render time).

Every command below was run and verified in this directory
(Python 3.12, judge-drift-check 0.3.0).

## 1. Run the bundled fixture

```bash
PYTHONPATH=src python3 -m judge_drift_check.cli --fixture
```

Output:

```
BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 204
```

Exit code `2` (block). The demo fixture holds 6 items and 3 raters
(`judge-alpha`, `judge-beta`, `human-marco`): 28 baseline judgments plus
15 `checkpoint: "run-2"` judgments where the panel re-judges q01–q03
after a rubric revision.

## 2. Exit codes

| rc | meaning |
|----|---------|
| 0 | `pass` — no drift signals |
| 1 | `warn` — warn signals, no blocks |
| 2 | `block` — at least one block signal |
| 64 | usage/schema/IO error: missing source, bad JSON, unknown `item_id`, bad enum, blank string, non-string `checkpoint` |

## 3. Write the HTML + JSON reports

```bash
PYTHONPATH=src python3 -m judge_drift_check.cli --fixture \
  --out /tmp/jdc-report.html --json-out /tmp/jdc-summary.json
```

Add deterministic bootstrap 95% CIs (`--bootstrap N`; `--seed` overrides
the default seed `20261223`; a negative N is a usage error, rc 64):

```bash
PYTHONPATH=src python3 -m judge_drift_check.cli --fixture \
  --out /tmp/jdc-report.html --json-out /tmp/jdc-summary.json --bootstrap 200
```

The HTML is interactive and zero-CDN: toolbar filters (All/Flips/Stable)
and live search over the swap-pair table, plus three inline SVG charts —

- **Position bias per rater**: stacked bars, green = stable swap pairs,
  red = flips, hover for exact counts.
- **Verbosity bias per rater**: horizontal bars of the longer-win rate
  with dashed verdict ticks (35% shorter-favoring · 65% warn · 80% block).
- **Calibration drift across judge checkpoints**: alpha per checkpoint as
  a line chart, the baseline alpha as a dashed blue reference line,
  hover tooltips with exact values.

Plus two tables: **pairwise agreement** (Cohen's kappa and pairwise alpha
per rater pair; the alpha card also carries its bootstrap 95% CI) and
**rubric-swap sensitivity** (alpha per canonical-label variant with Δ vs
the default).

The JSON summary is the full report as a dict (`indent=2`, `sort_keys`),
deterministic — safe to diff across runs.

## 4. Your own judgments file

```bash
cat my-judgments.json | PYTHONPATH=src python3 -m judge_drift_check.cli -
```

Schema `judge-drift-check/judgments-1`:

```json
{
  "items": [
    {"id": "q01", "prompt": "...", "response_a": "...", "response_b": "..."}
  ],
  "judgments": [
    {"item_id": "q01", "rater": "judge-alpha",
     "presented_first": "response_a", "choice": "response_b",
     "checkpoint": "run-2"}
  ]
}
```

Laws:

- `choice` ∈ `response_a` | `response_b` | `tie` — always a canonical
  response id, never a display position, so a judgment reads the same
  regardless of order.
- `presented_first` ∈ `response_a` | `response_b`. A *swap pair* is one
  `(rater, item)` judged in BOTH orders; a *flip* is a difference between
  the two canonical choices (tie transitions count). When the same order
  appears twice for one pair, the first occurrence in file order wins.
- `checkpoint` is an optional free-form non-empty string. Judgments
  without it belong to the `baseline` checkpoint. Checkpoints are ordered
  by first appearance; the first checkpoint seen is the drift baseline.

## 5. Reading the calibration-drift section

Per checkpoint the tool computes: judgments, raters, pairable items,
Krippendorff alpha, swap pairs/flips/flip rate, and the mean longer-win
rate across raters with data. `Δ alpha` is that checkpoint's alpha minus
the baseline checkpoint's alpha (`n/a` for the baseline itself, or when
either alpha is missing).

Signals:

- `CAL-001` block / `CAL-002` warn — |Δalpha| ≥ 0.30 / ≥ 0.15: the
  panel's agreement moved; re-baseline before trusting either
  checkpoint's numbers.
- `POS-001` block / `POS-002` warn — swap flip rate > 25% / > 10%.
- `REL-001` block / `REL-002` warn — alpha < 2/3 / < 0.80.
- `VERB-001` block / `VERB-002` warn — a rater picks the longer response
  ≥ 80% of ≥ 5 / ≥ 65% of ≥ 3 non-tie judgments.
- `RUB-001` block / `RUB-002` warn — a rubric-swap variant shifts the
  reliability band or moves alpha by |Δalpha| ≥ 0.25 / ≥ 0.10 vs the
  default labelling.
- `BOOT-001` warn — the bootstrap 95% CI for alpha straddles the
  tentative band (0.667): the interval is too wide to trust the band.

Decision score = 40·blocks + 10·warns + flips.

Demo fixture numbers (verified): baseline alpha −17/107 ≈ −0.159, run-2
alpha 1.0 → Δalpha +1.159 → `CAL-001`; pooled alpha 45/107 ≈ 0.421 →
`REL-001`; 4/11 flips (36.4%) → `POS-001`; `human-marco` 7/7 longer-wins
→ `VERB-001`; rubric drop-ties Δalpha −0.921 → `RUB-001`; mean pairwise
kappa 0.430. Decision `block`, score 204 (5 blocks, 0 warns, 4 flips).

## 6. The tutor panel and rubric variants

A second bundled fixture (`fixtures/tutor_panel.json`, loaded with
`load_tutor_fixture_parsed()`) models the kids-tutors panel: two LLM
judges each coding all six items in both presentation orders plus one
human parent coding single-order. It exercises the pairwise machinery:
3 raters → 3 rater pairs, kappa CIs that need exactly two raters, and a
low-alpha panel (0.296, unreliable) where `--bootstrap 200` widens the
alpha CI to [−0.25, 1.0] and fires `BOOT-001`.

Rubric variants re-derive canonical labels under four policies:
`ab-order` (default), `ba-order`, `file-order`, `drop-ties`. The report's
rubric-swap table shows each variant's alpha, band, and Δ vs the default;
`RUB-001`/`RUB-002` fire when the policy choice moves agreement enough
to matter.

## 7. Version and tests

```bash
PYTHONPATH=src python3 -m judge_drift_check.cli --version  # judge-drift-check 0.3.0, rc 0
PYTHONPATH=src python3 -m pytest -q                        # 91 passed
```

Usage errors print `judge-drift-check: error: ...` on stderr and exit 64.