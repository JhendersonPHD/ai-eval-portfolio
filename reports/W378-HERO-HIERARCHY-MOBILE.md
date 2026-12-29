# W378 mm2 — Portfolio hero hierarchy, typography rhythm & crisp mobile grid

Date: 2026-12-29 · Lane: L3 portfolio (`l3-portfolio/ai-eval-portfolio`) · Wave 378
Files: `site/landing.css` (+28/−9), `tests/test_w378mm2_hero_hierarchy_mobile.py` (new, 282 lines, 10 pins — all live Playwright pins executed, not skipped). `site/index.html` unchanged: markup order (eyebrow → h1 → lede → CTAs → ribbon → signals → stage) already matched the target hierarchy; only CSS changed.

## What changed (before → after)

| Token | Before | After | Why |
|---|---|---|---|
| `h1` font-size | `clamp(34px,4.5vw,60px)` | `clamp(32px,4.4vw,62px)` | raised cap, slowed fluid slope; 62 px keeps two-line balance at 1440 |
| `h1` line-height | `1.02` | `1.06` | descender safety at display tracking |
| `h1` letter-spacing | `-.036em` | `-.03em` (+ `-.022em` ≤640) | optical tracking loosened, tightened again only where lines are short |
| `h1` text-wrap | — | `balance` | ragged last lines on 2-line display heads |
| `h1` margin-bottom | 14px | 16px (12px ≤640) | onto the 4px grid |
| `.eyebrow` | `margin:0 0 14px`, no max-width | `0 0 16px`, `max-width:100%` | clears h1 descender zone; pill never orphan-wraps |
| `.lede` | `clamp(15px,1.08vw,16.5px)`, `60ch`, lh `1.58`, mb 18px | `clamp(15px,1.05vw,18px)`, `58ch`, lh `1.55`, `text-wrap:pretty`, mb 20px | wider fluid max, tighter measure, widow control, grid |
| `.hero-cta-primary` | gap 10px, mb 18px | gap 12px, mb 20px | 4px grid; 16→20 beat under the head |
| `.hero-signals` | `margin:14px 0 0`, gap `4px 20px` | `16px 0 0`, gap `8px 20px` | breathing under CTAs |
| ≤640 | base rules only | + `hero` pad 20/24, `hero-grid` gap 28, CTA buttons `flex:1 1 auto;min-height:48px`, ribbon `strong` 17px, `hero-signals` mt 12, `.hero-stage{order:2}` copy-first, `stage-frame`/canvas `max-height:56vh`, canvas `aspect-ratio:16/10` | above-fold copy, WCAG 2.5.8 tap targets, canvas never pushes proof below fold |
| ≤420 (new block) | — | ribbon → 1-col with bottom borders, stage/canvas `max-height:46vh` | 390 px devices: no cramped 2-col numbers |

## Verification — `python3 -m pytest tests/test_w378mm2_hero_hierarchy_mobile.py` → **10 passed in 7.37s**

Static (parse `landing.css`):
- **p1** h1 clamp(px,vw,px) with caps 30–72, vw term 2.5–6.0, unitless lh 1.00–1.12, negative tracking, `text-wrap:balance`.
- **p2** lede ch-measure 45–70, lh 1.4–1.65, `text-wrap:pretty`.
- **p3** every hero margin/gap on the 4px grid; h1 gap ≤ lede gap; eyebrow ≥12px.
- **p4** mobile contract present: 640 gap/copy-first/canvas-cap/tap-height pins, 420 collapse pins, 1180 single-column block (regex matches the real multi-line block; a decoy one-liner at L300 excluded).
- **p5** breakpoints cascade 1180→900→640→420; every declaration inside the 640/420 blocks stays `body.landing-page`-scoped (air-gap against leaking into app pages).
- **p6** markup: exactly one `h1`, single hero block, 7-element hierarchy order, exactly two `.btn` CTAs.

Live Chromium (module fixture; launch failure would skip with the verbatim error, not silently):
- **p7** @390×844: `scrollWidth ≤ innerWidth` (no h-overflow), hero grid 1 track, h1 24–44px with line-box ≥ font-size, negative tracking, ribbon 1-col (below the 420 bp), both CTAs ≥44px tall, canvas ≤ 56vh, stage stacks **after** copy (copy-first).
- **p8** boundary: @400 ribbon 1-col + 46vh cap active; @430 ribbon back to 2-col + 56vh cap — proves the 420 bp is real, not a blanket collapse.
- **p9** @1440×900: hero grid 2 tracks, columns don't touch, h1 computed = 62px clamp max, `balance` reported by the engine, proof ribbon bottom above the fold.
- **p10** @1440×900 measured paint gaps eyebrow→h1→lede→CTA→ribbon all inside 12–24px and within 1px of a 4px multiple — rhythm verified on rendered boxes, not just source text.

## Test-harness findings (fixed this wave)
- `@PW` collection-time skipif called `chromium.launch()` at import and left the browser open → pytest hung at teardown ("Running teardown with pytest sessionfinish…" then kill). Removed; skip decision now lives in the module fixture with the verbatim launch error as the skip reason. **Lesson: never launch a browser at collection time in a pytest decorator.**
- Unitless CSS `line-height` is not px — `_px()` asserts must not touch it; `margin` shorthand for `margin-top` checks must read the **first** value.
- Two same-width `@media (max-width:1180px)` rules exist (one one-liner); block extraction needs the balanced-brace regex `@media \(max-width:1180px\)\{\n(?:[^{}]|\{[^{}]*\})*\n\}`, not `split("\n}",1)`.

## Sources
- MDN `text-wrap` / `clamp()`: https://developer.mozilla.org/en-US/docs/Web/CSS/text-wrap , https://developer.mozilla.org/en-US/docs/Web/CSS/clamp
- web.dev CSS typography & responsive type: https://web.dev/css-typography/
- WCAG 2.2 target size (minimum) 2.5.8: https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
