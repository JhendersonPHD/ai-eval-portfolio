# Contrast audit summary — interactive lab buttons, badges, and dark-mode charts

WCAG 2.2 AA contrast status of the three surface families this portfolio ships most of: the
interactive lab controls, the generated SVG badge strips, and the dark-mode chart marks.

Every number below was measured live against the committed corpus on 2026-12-31 with the tools
named in each section, then **independently recomputed** from source with the WCAG formula. No
browser, no network, no image decoding.

**Headline: most of the lane's contrast findings are not page defects.** Five contrast auditors
run over 147 pages report **66 findings**. **41 of the 66 are artifacts of three defects in the
auditors themselves** (§5) — an alpha-blind `color-mix`, an assumed white chart backdrop, and a
cascade that lets the `@media print` block answer for the screen. **25 reproduce** when
re-measured by hand; of those, **17 are WCAG violations** and 8 are advisory-grade.

| accounting | n | detail |
|---|---|---|
| reported | **66** | `state_token_contrast_cli` 3 · `check_color_contrast` 27 · `check_css_contrast_pairs` 19 · `check_sparkline_contrast` 15 · `svg_legend_contrast_audit` 2 |
| artifacts | **41** | 25 alpha-blind `color-mix` · 9 assumed-`#ffffff` backdrop · 7 print-plane pairs |
| reproduce | **25** | 17 WCAG violations (3 state + 2 gradient + 12 light accent) + 8 advisory-grade (6 sparkline series pairs, 2 legend swatches) |

`check_color_contrast.py` additionally emits 21 `pair_below_aaa` rows. AAA (7:1) is not the
contract graded here, so they are excluded from the 66.

The single most useful fact in this document: **12 of the 17 real violations trace to one token**
— the light-theme `--l-em` green in `site/landing.css`. The dark theme of the same file is clean.

---

## 1. The measurement standard

| Rule | Floor | Applies to | Source |
|---|---|---|---|
| SC 1.4.3 Contrast (Minimum), AA | 4.5:1 | normal text, incl. placeholder, hover and focus text | [Understanding SC 1.4.3](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) |
| SC 1.4.3 large-scale allowance | 3:1 | ≥18pt (24px), or ≥14pt bold (18.5px); `1pt = 1.333px` | same |
| SC 1.4.11 Non-text Contrast | 3:1 | marks, borders, swatches, focus indicators | [Understanding SC 1.4.11](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html) |
| SC 1.4.3 incidental exemption | none | inactive UI components, pure decoration, logotypes | SC 1.4.3 |
| SC 1.4.6 Contrast (Enhanced), AAA | 7:1 | advisory only | SC 1.4.6 |

Relative luminance uses the WCAG 2.2 definition `L = 0.2126R + 0.7152G + 0.0722B` over linearised
sRGB with the **`0.04045`** breakpoint —
[WCAG 2.2 §relative luminance](https://www.w3.org/TR/WCAG22/#dfn-relative-luminance). Three consequences
that change verdicts:

- **Do not round the result.** 4.499:1 does not meet 4.5:1. Every ratio here is compared unrounded.
- **Measure declared values, not rendered pixels.** Anti-aliasing renders thin glyphs fainter than
  their CSS value; WCAG directs you to the underlying markup and stylesheets.
- **A translucent background is a composite, not a colour.** `color-mix(… N%,transparent)` and
  `rgba(…)` must be source-over composited onto a real surface before the ratio means anything,
  and the surface depends on the theme plane. This is exactly where 34 of the 41 artifacts come from.

---

## 2. Interactive lab buttons

### 2.1 State-aware audit — 3 genuine errors

Tool: `tools/state_token_contrast_cli.py` (W348), schema `l3-portfolio/state-token-contrast/v1`,
run over `tools/state_token_contrast_landing_dark.json` + `…_light.json`.

Scope: **12 components · 34 active states + 2 inactive · 26 text pairs + 12 non-text pairs ·
14 alpha-composited · 18 states carrying a per-state backdrop · 0 unmeasurable ·
2 exemptions correctly applied · 3 errors.**

This is the only tool in the lane that reasons about *state*: it grades default, hover, active and
focus separately, and separates a state that merely differs from the default (legal) from one that
drops below the floor (illegal). The other token auditors are state-blind.

| law | component / state | measured | floor | SC |
|---|---|---|---|---|
| `S1` text_below_sc143 | `lbtn/active` (light) — `#0b8f66` on `#e7f4f0` | **3.6135:1** | 4.5 | 1.4.3 |
| `S2` nontext_below_sc1411 | `ex-search-input/focus` (light) — ring `#91ebce` on `#f7f9fc` | **1.3265:1** | 3.0 | 1.4.11 |
| `S3` state_contrast_regression | `lbtn/active` (light) — default 6.3878:1 complies, active 3.6135:1 does not | — | — | 1.4.11 |

`S2` is the worst ratio anywhere in this audit: a focus ring at 1.33:1 is effectively invisible,
which defeats the purpose of a keyboard focus indicator. `S3` is the finding a state-blind auditor
structurally cannot produce — the default state passes with headroom, so any single-state check
reports the button clean while the interaction fails.

**Deliberately not failures.** 4 `A1` AAA misses and 11 `A2_hover_supplemental` rows (hover/active
treatments below 3:1 against their own default state). SC 1.4.11 asks a state to contrast with what
is *adjacent* to it, not with the state it replaced; the tool records these and stays silent by
design, so the silence is a non-verdict, not a pass. 2 `E1` exemptions:
`owner-link-pending/aria-disabled` at 1.8567:1 (dark) / 2.0098:1 (light) — WCAG exempts text and
indicators that are part of an *inactive user interface component*. A state-blind auditor would
convict both.

### 2.2 Landing stylesheet, measured per theme plane

`site/landing.css` declares its tokens twice — dark `:root` at L11–30, light `[data-theme=light]`
at L42–61. The same pair differs by 3–5× between planes, so a theme-blind reading is meaningless.
Recomputed by hand (source-over for the `rgba()` tints, worst backdrop in the plane):

| pair | dark | light | light verdict (4.5) |
|---|---|---|---|
| `--l-em` `#0b8f66` on `--l-em-soft` `rgba(11,143,102,.10)` | 9.31:1 | **3.21:1** | fail |
| `--l-am` `#9a6408` on `--l-am-soft` `rgba(154,100,8,.10)` | 9.24:1 | **3.91:1** | fail |
| `--l-em` on `--l-panel-2` `#f4f7fb` | 10.34:1 | **3.81:1** | fail |
| `--l-ro` `#c8384c` on `rgba(255,122,138,.12)` | 6.89:1 | **4.09:1** | fail |
| `.vlab-payload mark` `#ffd5dc` on `rgba(255,122,138,.28)` | 9.47:1 | **1.07:1** | fail |

`check_css_contrast_pairs.py` resolves these 12 selectors to exactly these light values, and they
are **genuine**: unlike its `style.css` rows (§5.2), the last token declaration in `landing.css`
*is* the light plane (L55/56/60/61, no later redeclaration), so no cross-plane fabrication occurs.
Ten of the 12 rows share the `--l-em` / `--l-em-soft` pair at 3.216:1 —
`.intro-ch:hover`, `.lbtn.active`, `.fbtn.active`, `.cat-btn.active`, `.ht-pill.active`,
`.vp-badge`, `.vp-fbtn.active`, `.avatar-mode-pill`, `.rc-tag`, `.vlab-verdict.is-allow`.

**The pattern is a light palette tuned by eye, not against the floor.** Every failure has a
dark-theme twin passing with 2–3× headroom.

### 2.3 Opaque gradient buttons — 2 genuine AA failures

`.btn.p` (`landing.css:260`) and `.btn.nav-hire` (`landing.css:1800`), light plane:
`#f2fff9` on `linear-gradient(180deg,#12a87a,#0b8f66)`. Worst stop **2.96:1** (top, `#12a87a`),
bottom stop 3.98:1 — both stops below 4.5:1. The dark-theme twin (`#032018` on
`#4bf0b4`→`#22c78c`) measures 11.79:1 / 7.86:1.

`check_sparkline_contrast.py`'s sibling gradient handling is the reason these reproduce rather than
collapse: they are opaque hex stops, so no compositing assumption enters the measurement.

### 2.4 `style.css` button/badge/pill states — 25 findings, all artifacts

See §5.1: re-measured with correct compositing, **0 of the 25 fall below 4.5:1**. Worst genuine
values, which are the first to break under any palette nudge:

| selector | dark | light | headroom over 4.5 |
|---|---|---|---|
| `.vbtn.active` · `.fbtn.active` · `.im-strip-active` | 4.624:1 | 4.796:1 | 2.8% / 6.6% |
| `.pm-num` · `.im-num-badge` | 4.891:1 | 5.025:1 | 8.7% / 11.7% |
| `.fc-num` | 4.957:1 | 5.113:1 | 10.2% / 13.6% |
| `.eyebrow` | 5.316:1 | 5.453:1 | 18% / 21% |
| `.lbtn.active` | 6.552:1 | 5.472:1 | 46% / 22% |
| `.avatar-status` | 6.883:1 | 5.050:1 | 53% / 12% |
| `.sys-card .badge` · `.pm-badge.ok` · `.sm-badge` · `.intro-badge` | 7.180:1 | 5.842:1 | 60% / 30% |

---

## 3. Badges

Three generators, three palettes, three different levels of self-verification.

### 3.1 `metrics_badge_svg.py` — text verified, border never measured

Declared contrast law covers **painted text only**. Its own `--json` payload exposes those ratios:
`{accent 10.70, neutral 16.56, ok 11.02, warn 10.66}` against `PANEL #0e131c`, label `#b9c5d8`
10.67:1. All four clear 4.5:1 comfortably.

**Real, uncaught defect: the badge border fails SC 1.4.11.** `BORDER #263042` measures
**1.40:1** on the panel and **1.50:1** on the page background `#07090e` — against a 3.0:1 floor.
Because the border is not text, this tool cannot see it by construction, and the repo has no
non-text border auditor for inline SVG. Every gate in the lane passes this badge.

### 3.2 `leaderboard_badge_strip.py` — clean on both floors

| pair | ratio | floor | verdict |
|---|---|---|---|
| label `#e6edf3` on segment `#30363d` | 10.33:1 | 4.5 | pass |
| caption `#8b949e` on canvas `#0d1117` | 6.15:1 | 4.5 | pass |
| value `#0d1117` on `good #3fb950` | 7.45:1 | 4.5 | pass |
| value `#0d1117` on `warn #d29922` | 7.50:1 | 4.5 | pass |
| value `#0d1117` on `bad #f85149` | 5.65:1 | 4.5 | pass |
| value `#0d1117` on `neutral #8b949e` | 6.15:1 | 4.5 | pass |

All four tones clear the text floor *and* the non-text floor as a pill edge against the canvas
(5.65–7.50:1 vs 3.0). The tool's only finding is `unranked_badge` — a data-quality complaint, not
a contrast one.

### 3.3 `benchmark_delta_badge_svg.py` — clean, but unchecked

Measured: title 16.02:1, values 6.15:1, direction badges 7.45 / 5.65 / 6.15:1 both as text on
canvas and as badge text on tone. All pass.

**Gap:** a search of the tool for `contrast`, `ratio`, `4.5`, `3.0`, `1.4.1` returns **zero hits**.
No contrast law, no ratio in its payload, no test pinning one. It is clean by palette discipline
rather than by verification — the palette can drift below AA and nothing in the lane will notice.
This is the same class of hole as §3.1's border, and cheaper to close.

Usage: the spec path is **positional** — `benchmark_delta_badge_svg.py <spec.json> [--json] [--title T]`.
There is no `--spec` flag.

---

## 4. Dark-mode charts

### 4.1 Sparklines — 15 findings, 9 of them an assumed backdrop

`tools/check_sparkline_contrast.py --root site`: 140 files, 163 inline SVGs, **15 findings**,
171 advisories, rc 2.

The tool resolves a chart's backdrop from exactly three sources: a full-cover backdrop `<rect>`,
a `background` inside the root `<svg>` `style` attribute, else **`#ffffff`** with an
`A2_assumed_background` advisory. It does not read the page's `<style>` block or its linked
stylesheets — and this portfolio is dark-first, so the fallback is almost always wrong:

| page | real backdrop (verified in source) | strokes vs assumed `#ffffff` | same strokes vs real backdrop |
|---|---|---|---|
| `site/h3-video-eval-walkthrough.html` | `.wt-svg{background:#0b0d12}` (L74) | 1.74:1, 1.60:1 | **11.17:1, 12.17:1** |
| `site/index.html` — `.vlab-flow` | `.vlab-card{background:var(--l-panel)}` = `#0e131c` (`landing.css:14`, L1601) | 1.69–1.75:1 | **10.1–11.5:1** |

So the **9 `S1_stroke_below_3` findings are false positives** — a bright stroke judged against a
white page that does not exist. The accompanying `A2` advisory is the tool correctly flagging its
own guess; the *finding* built on that guess is not trustworthy.

The remaining **6 are `S2_series_pair_below_3`** (1.00–1.09:1 between two strokes in one SVG).
These are backdrop-independent and reproduce exactly. They are **not a WCAG requirement**:
SC 1.4.11 asks a mark to contrast with its background, not with a sibling series. In
`h3-video-eval-walkthrough.html` the curves additionally differ by `stroke-dasharray`
(`5 3` / `2 2` / solid), so luminance is not the only distinguishing channel. `S2` is a useful
lane heuristic for catching a collapsed palette — read it as advisory. The sibling
`check_chart_palette_contrast.py` grades the same concern properly at palette level
(`C4 duplicate_series_colour`).

### 4.2 Legends — 2 violations, both faithful to their marks

`tools/svg_legend_contrast_audit.py`: 147 pages, 229 SVG blocks, 2 legends, 11 entries,
**2 violations**.

1. **`LEGEND_SWATCH_LOW_CONTRAST` 1.28:1** — `site/media/charts/pass-at-k-confidence/pass_at_k_confidence.svg`,
   swatch `#19293c` on panel `#0d1117`. The markup (L152) is
   `<rect … fill="#58a6ff" fill-opacity="0.16" stroke="#58a6ff" stroke-opacity="0.35">` — the 95% CI
   band. `#19293c` is not a colour anyone typed: it is `#58a6ff` at 16% alpha source-over
   `#0d1117`, which this audit reproduces exactly. The swatch faithfully reproduces the band mark;
   the band is translucent by design (its solid colour measures 7.49:1, and the stroke composite
   1.93:1). The action is on the **band**, not the legend: a 16% fill carrying confidence information
   sits below 3:1 whatever the legend says.
2. **`LEGEND_SWATCH_AMBIGUOUS_ADJ` 1.24:1** — `rag-injection-fuzz-walkthrough.html`, `#ff8fa8` vs
   `#7fd6a5`. Both read clearly against the panel (9.02:1 and 11.17:1); they are close only to each
   other. The tool's own docstring concedes this law is unsatisfiable for ≥3-entry legends —
   pairwise 3:1 needs a 9× luminance span while a dark panel's own 3:1 floor leaves 8.5× — so it is
   deliberately restricted to 2-entry legends.

### 4.3 Dark-theme token parity — 0 errors

`tools/dark_token_parity.py --root site`: 87 stylesheets, **0 errors**, 70 findings all
`alt_scope_missing` (a sheet declares custom properties but no `@media` block reaches dark, so the
alt theme is never applied), 17 advisories `neutral_scope_token`.

No contrast failure here, and it explains §4.1: a sheet with no dark plane is a sheet where
`#ffffff` may be the *right* guess. The two tools disagree because they encode different
assumptions about which files have more than one theme.

### 4.4 Chart palettes

`tools/check_chart_palette_contrast.py` over `tools/chart_palette_examples/`:

- `defective.json` — the intended-failing fixture: `C1` ×3 (1.24–1.57:1 vs background),
  `C3` 1.80:1 text, `C4 duplicate_series_colour` (baseline and ours both `#f7c948`, so the
  categorical encoding carries no information), `X1` unparseable colours including the 5-digit
  `#fffff`. It emits `A6` rather than an error for hue-distinct, luminance-similar pairs, correctly
  noting that contrast is a luminance measure and cannot see hue.
- `legible.json` — advisories only (`A4 large_text_declared`, `A6`).
- `reports/chart-palette-contrast.json` — **`P1 palette_malformed` + `C5 background_missing`,
  0 series.** That file is a report, not a palette; the checker says so and nothing can be graded
  from it. Do not feed reports back as inputs.

---

## 5. Three auditor defects that inflate the finding count

All three are in the *tools*, not the pages. Together they produce 41 of the 66 findings.

### 5.1 `check_color_contrast.py` (W359) — alpha-blind `color-mix`

**25 of its findings, all false positives.** With no alpha and no `color-mix` support (its own
docstring says the alpha channel is ignored), a background of
`color-mix(in srgb,var(--x) N%,transparent)` resolves to the *foreground's own token value*, so the
pair collapses: **19 of the 25 rows report exactly `1.00:1`** (`.eyebrow:102`, `.lbtn.active:200`,
`.vbtn.active:209`, `.fbtn.active:231`, `.sys-card .badge:238`, `.sys-scale:241`, `.pm-num:267`,
`.pm-badge.ok:294`, `.pm-badge.warn:296`, `.sm-badge:359`, `.intro-badge:715`, `.im-strip-active:931`,
`.im-num-badge:962`, `.im-badge.ok:967`, `.im-badge.warn:969`, `.fc-num:1278`, `.fc-tag:1280`,
`.avatar-status:1292`, `.avatar-status.is-ready:1294`). The other 6 report 1.51–2.32:1 from the same
defect.

Recomputed with correct source-over compositing against **every** opaque surface of each theme plane
(worst case wins — the conservative reading): **0 of the 25 fall below 4.5:1 in either plane.**
Full per-selector table in §2.4. True failure count on that file: **0**. The tool's only real
findings are the two opaque gradient buttons in §2.3.

### 5.2 `check_css_contrast_pairs.py` (W219) — `@media print` answers for the screen

`_collect_tokens` (W219, `check_css_contrast_pairs.py:297`) walks `--name: value` declarations in
**source order with later-wins**, deliberately flattened across every rule in the file:

```
301:    name = dm.group(1)
302:    if name.startswith("--"):
303:        out[name] = (dm.group(2).strip(), 0)
```

`site/style.css` declares its tokens three times — `:root` (dark, L2–8), `[data-theme=light]`
(L11–21), and `@media print{ :root,[data-theme=dark],[data-theme=light]{ … } }` (**L815–820**). No
token is redeclared after L819 (`awk 'NR>820 && /--(bg|panel2|ok|accent):/'` → empty), so the
**print block wins every name**: `--bg #ffffff`, `--panel2 #f8fafc`, `--ok #047857`,
`--accent #1d4ed8`.

Its 7 `style.css` `F1_pair_below_aa` findings pair those print values against screen rules —
combinations that render on no screen. Verified per plane:

| selector | reported | dark | light | print | status |
|---|---|---|---|---|---|
| `.skip-link` | 2.900:1 | 7.137 | **6.702** (light override L24 → `#ffffff`) | 2.900 | artifact |
| `.fo-dot` | 2.832:1 | 6.969 | **6.702** (light override L633 → `#ffffff`) | 2.832 | artifact |
| `.lbtn.active` | 4.363:1 | 6.552 | 5.472 | 4.363 | artifact |
| `.ar-badge-ok` | 1.573:1 | 9.453 | **4.791** (override L1215 `#15803d` on `#f0fdf4`) | 1.571 | artifact |
| `.ar-badge-bad` | 1.580:1 | 9.039 | **5.915** (override L1216 `#b91c1c` on `#fef2f2`) | 1.583 | artifact |
| `.avatar-status.is-ready` | 4.418:1 | 6.906 | 5.657 | 4.317 | artifact |
| `.po-disc` | 2.713:1 | 15.638 | 4.219 | 2.718 | artifact — see note |

Two of these are worth naming precisely, because a naive "it's the print block" explanation is
incomplete: the tool **also misses theme-scoped overrides**. `.skip-link`, `.fo-dot`,
`.ar-badge-ok` and `.ar-badge-bad` all have `[data-theme=light]` rules that change the *foreground*,
not just the tokens; the flattened token dict cannot represent a selector-scoped override at all.

`.po-disc` is the interesting one and the reason not to auto-triage these away: the shipped scrim is
`rgba(16,24,40,.62)` (L1452, raised from `.48` by W331 with the reasoning recorded in the comment at
L1444–1451), which measures **4.219:1 over a pure-white frame** — below AA as *text* but above 3.0:1
as the non-text play glyph the W331 comment explicitly classifies it under. The tool measured the
*stale* `.48` alpha (2.718:1). So the finding is stale rather than merely cross-plane, and the real
question — glyph or graphic? — is a scope decision the tool is not allowed to make.

**Its 12 `landing.css` findings are genuine** (§2.2): the last token declaration there is the light
plane, so later-wins happens to pick the right theme. The defect is file-order luck, not correctness.

### 5.3 WCAG breakpoint drift across the lane

**`40` source files still contain the pre-May-2021 `0.03928`; `59` contain the WCAG 2.2 `0.04045`;
`29` contain `0.03928` and never `0.04045` — those 29 are the real drift set** (generated `reports/`,
`runs/`, `node_modules/`, `.git/`, `__pycache__/` excluded). Reproduce:
`grep -rl 0.03928 --exclude-dir=reports --exclude-dir=runs --exclude-dir=node_modules
--exclude-dir=.git --exclude-dir=__pycache__ . | LC_ALL=C sort > /tmp/a.txt`, same for `0.04045` into
`/tmp/b.txt`, then `comm -23 /tmp/a.txt /tmp/b.txt`. Of the 29: 15 are Playwright/wave test pins and 14
are shipped code (`check_color_contrast.py`, `visual_qa_playwright.py`, `scripts/check_portfolio_shots.py`,
four `tools/*_html.py` generators, four `scripts/*_cli.py`, three `site/*.js`). The numerical impact is
cosmetic: no 8-bit integer
channel falls in `(0.03928, 0.04045]` (`10/255 = 0.03922` is below both), and the maximum ratio delta
across a sampled sRGB cube is `2.7e-04`. The cost is maintenance —
`check_color_contrast.py`'s docstring still calls `0.03928` the "WCAG 2.x" breakpoint while
`check_css_contrast_pairs.py` and `check_chart_palette_contrast.py` implement `0.04045`, so the lane
currently reports two different standards from two tools on the same file.

---

## 6. What to fix, in order

| # | item | surface | floor | effort |
|---|---|---|---|---|
| 1 | `ex-search-input/focus` ring `#91ebce` on `#f7f9fc` — worst measured failure in the audit | `landing.css` | 3.0 · 1.4.11 | one token |
| 2 | light `--l-em` `#0b8f66` → clears 3.216:1 on `--l-em-soft` for 10 selectors at once | `landing.css` | 4.5 · 1.4.3 | one token, 12 rows |
| 3 | light `--l-am` on `--l-am-soft` (3.91:1), `--l-ro` on `rgba(255,122,138,.12)` (4.09:1), `--l-em` on `--l-panel-2` (3.81:1) | `landing.css` | 4.5 | 2 tokens |
| 4 | `.vlab-payload mark` `#ffd5dc` on `rgba(255,122,138,.28)` — 1.07:1 in light | `landing.css` | 4.5 | 1 rule |
| 5 | `.btn.p` / `.btn.nav-hire` light gradient — darken the `#12a87a` top stop | `landing.css` | 4.5 | 1 stop |
| 6 | `lbtn/active` light `#0b8f66` on `#e7f4f0` (3.6135:1), also closes the `S3` regression | `landing.css` | 4.5 | covered by #2 |
| 7 | `metrics_badge_svg.py` `BORDER #263042` → 1.40:1 on panel; raise to ≥3:1 and extend the tool's law to non-text | `tools/metrics_badge_svg.py` | 3.0 · 1.4.11 | 1 constant + law |
| 8 | teach `check_css_contrast_pairs.py` to keep theme planes separate and honour selector-scoped overrides | `tools/` | — | −7 artifacts |
| 9 | teach `check_sparkline_contrast.py` to read page `<style>` + linked sheets before the `#ffffff` fallback | `tools/` | — | −9 artifacts |
| 10 | give `check_color_contrast.py` alpha + `color-mix` compositing, or demote unresolved translucent pairs to census | `tools/` | — | −25 artifacts |
| 11 | add a contrast law + tests to `benchmark_delta_badge_svg.py` | `tools/` | 4.5 / 3.0 | new check |
| 12 | unify the sRGB breakpoint on `0.04045`; correct the stale `0.03928` docstrings | 29 drift files (§5.3): 14 shipped + 15 test pins | — | mechanical |

1–7 change what a user sees. 8–12 change what the auditors say — until they land, the lane's
contrast finding count is not a usable signal, because 62% of it is measurement error.

---

## 7. Reproducing this audit

Read-only, offline, deterministic (no clock, no network).

```sh
cd l3-portfolio/ai-eval-portfolio

# §2.1 state-aware button audit (rc 2 = findings)
python3 tools/state_token_contrast_cli.py \
  tools/state_token_contrast_landing_dark.json \
  tools/state_token_contrast_landing_light.json

# §3 badges
python3 tools/metrics_badge_svg.py tools/metrics-badge-example.json --json
python3 tools/leaderboard_badge_strip.py tools/leaderboard_badge_strip_example.json --json
python3 tools/benchmark_delta_badge_svg.py tools/benchmark_delta_badge_example.json --json

# §4 dark-mode charts
python3 tools/check_sparkline_contrast.py --root site
python3 tools/svg_legend_contrast_audit.py --root . --site site --json
python3 tools/dark_token_parity.py --root site --json
python3 tools/check_chart_palette_contrast.py --root tools/chart_palette_examples

# §5 the auditor defects
python3 tools/check_color_contrast.py site/style.css --json      # 19 rows at 1.00:1
python3 tools/check_color_contrast.py site/landing.css --json    # 2 real gradient rows
python3 tools/check_css_contrast_pairs.py --file site/style.css \
  --file site/landing.css --json-out /tmp/pairs.json --quiet     # law_counts.F1_pair_below_aa
```

**Exit codes are NOT uniform across these tools** — measured live, command by command. The
majority follow `0` clean · `2` findings · `1` usage/IO (`state_token_contrast_cli.py`,
`check_sparkline_contrast.py`, `dark_token_parity.py`, `check_chart_palette_contrast.py`,
`metrics_badge_svg.py` where `2` means "zero badges rendered" rather than a finding). Four do not:

| tool | clean | findings | usage/IO |
|---|---|---|---|
| `check_css_contrast_pairs.py` | `0` | **`1`** | `2` |
| `check_color_contrast.py` | `0` | **`1`** | `2` |
| `svg_legend_contrast_audit.py` | `0` | **`1`** | `2` (missing site dir) |
| `leaderboard_badge_strip.py` | `0` | **`1`** (its one finding, `unranked_badge`, is data quality not contrast) | `2` |

`benchmark_delta_badge_svg.py` returns `0` or `2` only — it has no contrast law to fail (§3.3), so
its exit code can never signal a contrast regression. Grep the payloads, not the exit codes, when
comparing tools; a `1` from `check_css_contrast_pairs.py` and a `1` from `check_sparkline_contrast.py`
mean opposite things.

## 8. Scope and limits

- **No browser, no rendering.** All ratios derive from declared CSS/SVG values. A real
  anti-aliasing, subpixel, or opacity-inheritance effect is outside this audit — which is the
  correct trade, since WCAG directs you to measure declared values.
- **`var()` chains resolve within one file.** A token defined in a co-linked stylesheet is
  unresolved unless the tool supports shared tokens (`check_css_contrast_pairs.py` does;
  `check_color_contrast.py` does not).
- **Gradients are measured at their worst stop**, not integrated over the fill.
- **Compositing uses the worst opaque surface in the plane** for `transparent`-base mixes. This is
  deliberately conservative: it can only make the tool's genuine-failure list shorter, never longer.
- **Advisories are not failures at default settings.** `A1`/`A2`/`A4`/`A6` never move an exit code
  unless a strict flag is passed, and only two tools offer one: `check_css_contrast_pairs.py
  --strict` (`:554`, applied at `:618`) and `state_token_contrast_cli.py --strict-advisories`
  (`:639`, applied at `:677`). `check_sparkline_contrast.py` and `check_chart_palette_contrast.py`
  have no strict flag, so their advisories are rc-neutral by construction. Several advisories mark a
  deliberate silence rather than a pass. Every rc quoted in §7 was measured at default settings.
- **The sRGB breakpoint is inconsistent in this repo, not in the standard.** WCAG's own text is
  unambiguous at `0.04045`; the `0.03928` branch is a pre-May-2021 draft value. Confirmed against
  [w3.org/WAI/GL/Relative_luminance](https://www.w3.org/WAI/GL/wiki/Relative_luminance), which states
  the WCAG 2.x threshold is "not per the official IEC standard" and that the correct breakpoint is
  `0.04045` (§5.3).
- **AAA is out of scope.** The 21 `pair_below_aaa` rows are excluded from all counts here.
- **CVD is out of scope.** Contrast is a luminance measure and cannot see hue. `A6
  adjacent_series_low_luminance` is the correct response to a hue-distinct, luminance-similar pair —
  it needs a colour-vision-deficiency simulation to adjudicate, not a higher ratio.

## 9. Sources

- [Understanding SC 1.4.3 Contrast (Minimum), WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) —
  4.5:1 / 3:1 large-scale thresholds, `18pt = 24px`, `14pt bold = 18.5px`, `1pt = 1.333px`,
  inactive-component and logotype exemptions, "computed values should not be rounded
  (4.499:1 would not meet 4.5:1)", applies to placeholder, hover and focus text.
- [Understanding SC 1.4.11 Non-text Contrast, WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html) —
  3:1 for graphical objects and user-interface component states.
- [WCAG 2.2 §relative luminance](https://www.w3.org/TR/WCAG22/#dfn-relative-luminance) —
  the `0.04045` breakpoint and `0.2126 / 0.7152 / 0.0722` coefficients (verified live 2026-12-31;
  this is the definition behind §5.3).
- [WCAG WG wiki: Relative luminance](https://www.w3.org/WAI/GL/wiki/Relative_luminance) — states the
  WCAG 2.x piecewise threshold is "not per the official IEC standard for sRGB" and that the correct
  breakpoint is `0.04045`, i.e. `0.03928` is the superseded draft value. Retrieved live 2026-12-31 via
  `search_hub`/web search; this is the citation behind §5.3 and §8's breakpoint note.
