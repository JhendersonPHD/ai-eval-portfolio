# Visual & contrast QA — Playwright harness

Measured summary refreshed live from runner output at Wave 397 (2026-12-23);
the block under "## Measured result" is machine-pinned to the runner by
`test_readme_measured_summary_matches_live_runner`.

Headless-Chromium QA over the portfolio site at a desktop (1440x900) and a
mobile (390x844) viewport. Fifteen pages (W395): `site/index.html`, all
seven `site/case-studies/*.html`, `site/oss-tools-hub.html` and the seven
`site/*-walkthrough.html` player pages — 30 page x viewport cells per run.

## Files

| File | What it is |
|---|---|
| `results.json` | Committed measurement: raw per-cell probe output plus a `summary` (`per_page`, `totals`, `clean`, `engine_codecs` — the browser codec capability matrix avc1/vp9/av01). Deterministic — re-derived byte-for-byte by `--check`. |
| `visual_qa_matrix.svg` | Pass/fail matrix, one cell per page x viewport: defect count, scrollable-figure count and unresolved-contrast count per cell. |
| `test_visual_qa_playwright.py` | 29 pins: 22 over fixture sites in `tmp_path`, two live-site census anchors, one live system-browser H.264 law, three synthetic codec-classify laws, and the W397 README measured-summary law. |

The harness itself lives at `tools/visual_qa_playwright.py`.

## Measured result

```
cells=30 clean=True overflow=0 uncontained=0 contrast=0 unresolved=0 media=0 advisories=0 console=0 reqfail=0
```

Zero page overflow, zero uncontained (clipped) elements, zero WCAG 2.1 AA
contrast failures, zero unresolved contrast, zero broken media, zero console
errors, zero failed subresource requests at both viewports.

Re-derived live at Wave 397 (2026-12-23) by the runner in ~21 s across all
30 cells; the block above is pinned byte-for-byte against a fresh live
audit by `test_readme_measured_summary_matches_live_runner` (W397).

**Engine (W393):** the default audit engine auto-resolves to a codec-capable
vendor Chromium (`/snap/bin/chromium` on this host; `report["engine"]` records
requested/resolved/reason in `results.json`). The bundled Playwright Chromium
ships without the proprietary H.264 codec (playwright#7942) and would demote
every H.264 clip to a `media_advisories` entry; under the vendor engine all 30
cells decode with zero advisories. `--browser-executable` still forces a
specific engine; hosts without a vendor browser fall back to the bundled
engine and its advisory law.

Mobile content cells additionally report `scrollable_info` (12-35 per page;
the hub's architecture SVG scrolls the most, 35): the wide architecture
figures and tables sit inside `overflow-x: auto` containers and scroll
horizontally. The seven walkthrough player pages report 0. That is a layout
choice, not a defect, and the harness reports it as information so a future
regression to real clipping is visible. The 12-35 range is pinned against
the live mobile census by `test_readme_measured_summary_matches_live_runner`.

## The three false positives this harness exists to kill

A naive Playwright audit reports 15 contrast failures, 12 broken images and 24
clipped elements on this site. All three are artifacts:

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
   1.03. The harness resolves the gradient itself. The suite pins both
   directions: dark-on-gradient passes, and light text over a near-white stop is
   still caught.

3. **SVG viewBox clipping.** See the containment law below.

## Contrast law

For each text node the harness walks UP to the first ancestor that actually
paints — gradient, `url()` image, or opaque colour — because the text sits on
the nearest painted layer, not on its own possibly-transparent box.

* **Gradient:** every stop plus 48 interpolated points per stretch, taking the
  minimum ratio. Stop-only sampling is wrong for dark text: browsers blend the
  *stored* sRGB channels, and luminance curves against those stored values, so
  a blend can be darker than either stop. Black text on
  `linear-gradient(90deg, #ff0000, #00c800)` measures 5.25:1 at the red stop and
  9.26:1 at the green stop, and 3.49:1 about 37% across — a failure that
  stop-only sampling reports as a pass. The suite pins this case.
  (Reference: <https://accessibilityscanner.app/guides/resolving-color-contrast-over-css-gradients>;
  axe-core leaves gradient text `incomplete` rather than resolving it —
  [dequelabs/axe-core#4628](https://github.com/dequelabs/axe-core/issues/4628).)
* **Translucent stops:** composited source-over onto the first opaque colour
  below the painted layer, the way the browser paints them, never dropped.
* **`url()` image:** the pixels under the text cannot be derived from CSS, so
  the element is recorded under `unresolved_contrast` — information for a human,
  never a defect, and it does not gate `clean`.

Thresholds are WCAG 2.1 SC 1.4.3: 4.5:1 for normal text, 3:1 for large text
(>= 24px, or >= 18.66px bold).

## Containment law

An element wider than the viewport is a defect only when no ancestor establishes
an `overflow-x: auto|scroll|hidden|clip` context. An `<svg>` root clips its own
descendants to the viewBox by spec — that is viewport geometry, not a layout
defect — so the containment walk skips `<svg>` ancestors and keeps looking for
the real HTML scroll container. Without that skip, every mobile case study
reports its architecture-diagram children as clipped.

## Reproduce

```bash
cd l3-portfolio/ai-eval-portfolio   # from the Work2027 root
python3 tools/visual_qa_playwright.py --out runs/visual-qa-playwright
python3 tools/visual_qa_playwright.py --check runs/visual-qa-playwright/results.json
python3 -m pytest runs/visual-qa-playwright/test_visual_qa_playwright.py -q
```

Exit codes: `0` clean (or `--check` match), `1` defects found (or `--check`
mismatch), `2` usage/environment error. Add `--shots-dir DIR` for per-cell
screenshots and `--json` for the full report on stdout.
