# Visual & contrast QA — Playwright harness (Wave 51)

Headless-Chromium QA over the portfolio site at a desktop (1440x900) and a
mobile (390x844) viewport. Seven pages: `site/index.html` plus all six
`site/case-studies/*.html` — 14 page x viewport cells per run.

## Files

| File | What it is |
|---|---|
| `results.json` | Committed measurement: raw per-cell probe output plus a `summary` (`per_page`, `totals`, `clean`). Deterministic — re-derived byte-for-byte by `--check`. |
| `visual_qa_matrix.svg` | Pass/fail matrix, one cell per page x viewport, defect count and scrollable-figure count per cell. |
| `test_visual_qa_playwright.py` | 20 pins over fixture sites in `tmp_path` plus two live-site census anchors. |

The harness itself lives at `tools/visual_qa_playwright.py`.

## Measured result

```
cells=14 clean=True overflow=0 uncontained=0 contrast=0 media=0 console=0 reqfail=0
```

Zero page overflow, zero uncontained (clipped) elements, zero WCAG 2.1 AA
contrast failures, zero broken media, zero console errors, zero failed
subresource requests at both viewports.

Mobile cells additionally report `scrollable_info` (12-15 per page): the wide
architecture figures and tables sit inside `overflow-x: auto` containers and
scroll horizontally. That is a layout choice, not a defect, and the harness
reports it as information so a future regression to real clipping is visible.

## The two false positives this harness exists to kill

A naive Playwright audit reports 15 contrast failures and 12 broken images on
this site. Both are artifacts:

1. **Lazy images.** The twelve chart `<img loading="lazy">` on `index.html` are
   below the fold at load time, so `complete === false` and
   `naturalWidth === 0` at first paint. The harness forces every lazy image to
   `loading="eager"` and waits for decode before measuring; all twelve then
   report `naturalWidth` 691-1433. The suite pins that a genuinely missing
   asset is still reported *after* that forcing step, so eager-forcing cannot
   launder a real 404 into a pass.

2. **Gradient buttons.** Fifteen CTA buttons are dark text (`rgb(3,32,24)`) on a
   green `linear-gradient` with a transparent `background-color`, so a walk that
   reads only `backgroundColor` compares dark-on-near-black and reports ratio
   1.03. The harness resolves gradient stops and takes the worst stop; the real
   worst-case ratio passes AA. The suite pins both directions: dark-on-gradient
   passes, and light text over a near-white stop is still caught.

## Containment law

An element wider than the viewport is a defect only when no ancestor establishes
an `overflow-x: auto|scroll|hidden|clip` context. An `<svg>` root clips its own
descendants to the viewBox by spec — that is viewport geometry, not a layout
defect — so the containment walk skips `<svg>` ancestors and keeps looking for
the real HTML scroll container. Without that skip, every mobile case study
reports its architecture-diagram children as clipped.

## Reproduce

```bash
cd /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio
python3 tools/visual_qa_playwright.py --out runs/visual-qa-playwright
python3 tools/visual_qa_playwright.py --check runs/visual-qa-playwright/results.json
python3 -m pytest runs/visual-qa-playwright/test_visual_qa_playwright.py -q
```

Exit codes: `0` clean (or `--check` match), `1` defects found (or `--check`
mismatch), `2` usage/environment error. Add `--shots-dir DIR` for per-cell
screenshots and `--json` for the full report on stdout.
