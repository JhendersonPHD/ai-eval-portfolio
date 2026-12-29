# W379 mm2 — Portfolio navigation, skip-link focus & dark/light contrast polish

Date: 2026-12-29 · Lane: L3 portfolio (`l3-portfolio/ai-eval-portfolio`) · Wave 379
Files (my hunks): `site/style.css` (+6/−2), `site/architecture.html` (+1/−1 nav line),
`site/landing.js` (+8/−1 scroll-spy), `tests/test_w379mm2_nav_contrast_polish.py`
(new, 216 lines, 20 pins — all live Playwright pins executed, not skipped).
`site/index.html` / `site/audit.html` markup unchanged (audit already carried
`aria-current="page"` but had **no style** for it — the gap this wave closed).

## Bundling disclosure (defect found after commit)

Commit `4b9253d` diffed **59(+)/2(−)** on `site/style.css`, not my +6/−2: `git add site/style.css`
swept ~53 lines of **mm4 lane's uncommitted W529 `.fo-*` fault-to-drain timeline CSS** (two blocks,
`@@459` and `@@1300` regions) that was sitting dirty in the shared working tree. Nothing was lost —
their content ships intact inside my commit — but attribution is wrong and their wave can no longer
claim those hunks from a clean file. `architecture.html` (word-diff) and `landing.js` verified 100%
mine. No history rewrite: ft7's `3ac40f6` already stacks on `4b9253d`, recorded SHAs must not churn.
**Discipline fix going forward:** before `git add <file>`, run `git diff HEAD -- <file>` and reject
any hunk that isn't this wave's; foreign-dirty files get committed via `hash-object`+`update-index`
from the HEAD blob plus the surgical edits, never whole-file `git add`. Queued as W379d (hygiene
gate) below.

## What changed (before → after)

| Surface | Before | After | Why |
|---|---|---|---|
| global focus ring (`style.css` L22) | `outline:2px accent + offset 2` only | same outline **plus** `box-shadow:0 0 0 5px color-mix(accent 30%)` halo | WCAG 2.4.13 Focus Appearance (W3C): indicator needs sufficient area; the halo raises the perceptible ring area ~3× and survives the translucent sticky nav at any z-layer |
| `.nav nav a[aria-current="page"]` (new L82–85) | unstyled — audit.html marked its own page for AT but showed nothing visually | accent colour + `font-weight:650` in both themes | self-locating navigation; parity with the existing `.cs-crumb[aria-current]` treatment |
| `architecture.html` nav | 4 links, no way to tell you were on Architecture | 5 links with `<a href="architecture.html" aria-current="page">Architecture</a>` | nav never linked to the page you were reading |
| `landing.js` scroll-spy | `classList.toggle('is-current')` (visual underline only) | also sets `aria-current="true"` / removes it | sighted users got a scroll-position cue; screen-reader users got nothing |
| `.skip-link` | `min-height:46px` | `min-height:48px` | WCAG 2.5.8 target-size floor used site-wide elsewhere (wave 315) |

## Findings the live pins caught

- **`color-mix()` resolves to `color(srgb 1 1 1 / 0.86)`** in Chromium 149 — a
  contrast harness that parses only 0–255 `rgb()` triplets mis-measures the
  sticky `.nav` background (reported 2.75:1 for nav links vs the true 7.59:1).
  The test's luminance parser now normalises both notations and treats
  comma-form `rgba(0,0,0,0)` as transparent (the earlier slash-only check let
  transparent ancestor backgrounds through, reporting 1.18:1 for `h1`).
- Light-theme nav links (`--muted #475569` on the 86 %-white sticky bar):
  **7.59:1** — clears 4.5 with headroom. Active link on `--accent #1d4ed8`:
  7.01:1. Dark: nav link 6.86:1, active 5.59:1, `h1` 17.2:1.

## Verification

```
tests/test_w379mm2_nav_contrast_polish.py  20 passed in 6.78s   (live Chromium, no skips)
  p1  skip-link unique → #main, target exists          x3 pages
  p2  focus rule: 2px outline + 5px halo present
  p3  .nav nav a[aria-current="page"] accent+650 rule
  p4  skip-link min-height:48px
  p5  architecture.html self-link with aria-current
  p6  audit.html aria-current="page" preserved
  p7  landing.js sets/removes aria-current
  p8  every nav file-link resolves                     x2 pages
  p9  first Tab reveals skip-link in viewport, outline>=2px, h>=44   x3
  p10 active nav link == rgb(91,157,255) dark / rgb(29,78,216) light x2
  p11 h1 / nav / active / skip-link contrast >= 4.5 both themes      x8
  p12 theme button click flips data-theme dark→light   x2
  p13 landing h1 + nav-link contrast floor (dark)
regression: wave358 focus-ring CLI + wave65 semantic/CSP + wave89 srcset/fieldset
  → 97 passed in 0.40s
```

`python3 ops/auth/precommit_secret_gate.py` clean on all four touched paths.

## Residual

- `audit-scope-estimator.html`, `proof-matrix.html`, `playground.html`,
  `interview-mode.html` still render `.nav nav a[aria-current]`-less navs —
  the CSS now exists; adding the markers per page is W379a.
- Landing nav has no `aria-current="page"` analogue for the file links
  (`oss-tools-hub.html`, `videos.html`) — scroll-spy covers hash links only.
