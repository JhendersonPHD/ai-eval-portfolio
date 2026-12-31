# CSS custom-property typo pairing (W328)

Root: `site` — schema `l3-portfolio/css-var-typo-pair/v1` v1.0.0

- files: **386** (css 83, html 147, htm 0, js 156)
- declaration sites: **2133** | reference sites: **14443**
- distinct declared **1407**, referenced **1430**, exact-live **1401**
- dead declarations **6**, undefined references **29**, case-variant deferred **0** (W269 L4 owns those)

## N3 — undefined_near_live_token (3)

- **`--bg-surface`** — --bg-surface is a misspelling of the live token --ss-surface
  - correct spelling used at site-search.css:83, site-search.css:165, site-search.css:247; typo used 1x at svg-css-print-a11y-lab-data.js:44
- **`--fg-2`** — --fg-2 is a misspelling of the live token --fg2
  - correct spelling used at app.js:593, app.js:610, architecture.js:151; typo used 1x at index.html:118
- **`--print-in`** — --print-in is a misspelling of the live token --print-ink
  - correct spelling used at case-studies/qwen4-3toad-mtp-cache-agent914.html:50, eval-schema-transcript-lab-data.js:947, semantic-html-csp-lab-data.js:6; typo used 1x at eval-schema-transcript-lab-data.js:955

## N2 — declaration_unused (6)

- **`--acc2`** — --acc2 is declared and never referenced
  - declared at cua-dpr-sticky-explorer.html:27 (style_block)
- **`--dpr1`** — --dpr1 is declared and never referenced
  - declared at cua-dpr-sticky-explorer.html:27 (style_block)
- **`--dpr15`** — --dpr15 is declared and never referenced
  - declared at cua-dpr-sticky-explorer.html:27 (style_block)
- **`--dpr2`** — --dpr2 is declared and never referenced
  - declared at cua-dpr-sticky-explorer.html:27 (style_block)
- **`--dpr3`** — --dpr3 is declared and never referenced
  - declared at cua-dpr-sticky-explorer.html:27 (style_block)
- **`--l-glow-em`** — --l-glow-em is declared and never referenced
  - declared at landing.css:39, landing.css:63 (css)

## A1 — undefined_unresolved (26)

- **`--bg-page`** — referenced but never declared and nothing is near it
  - 2 reference site(s): svg-css-print-a11y-lab-data.js:39, svg-css-print-a11y-lab-data.js:56
- **`--em`** — undefined and 11 candidates tie at distance 2: --ac/--bg/--dim/--fg — never a guessed rename
  - 4 reference site(s): coordinate-ruler-perceptual-gate.html:109, coordinate-ruler-perceptual-gate.html:110, multi-provider-quota-routing.html:79, multi-provider-quota-routing.html:80
- **`--ems-stage-delay`** — referenced but never declared and nothing is near it
  - 1 reference site(s): eval-monitor-studio.css:1208
- **`--ems-stage-w`** — referenced but never declared and nothing is near it
  - 1 reference site(s): eval-monitor-studio.css:1202
- **`--fg-dim`** — undefined and 2 candidates tie at distance 2: --l-dim/--tc-dim — never a guessed rename
  - 1 reference site(s): svg-css-print-a11y-lab-data.js:39
- **`--fg-ghost`** — referenced but never declared and nothing is near it
  - 1 reference site(s): svg-css-print-a11y-lab-data.js:49
- **`--fg-muted`** — undefined and 3 candidates tie at distance 2: --l-muted/--s-muted/--ss-muted — never a guessed rename
  - 1 reference site(s): svg-css-print-a11y-lab-data.js:44
- **`--fg-primary`** — referenced but never declared and nothing is near it
  - 1 reference site(s): svg-css-print-a11y-lab-data.js:56
- **`--jcc-accent`** — referenced but never declared and nothing is near it
  - 16 reference site(s): jepa-collapse-curve-demo.html:38, jepa-collapse-curve-demo.html:39, jepa-collapse-curve-demo.html:41, jepa-collapse-curve-demo.html:57, jepa-collapse-curve-demo.html:66, jepa-collapse-curve-demo.html:68
- **`--jcc-bg`** — undefined and 15 candidates tie at distance 2: --abc-bg/--ccj-bg/--cck-bg/--ccp-bg — never a guessed rename
  - 2 reference site(s): jepa-collapse-curve-demo.html:25, oss-tools-hub.html:541
- **`--jcc-fg`** — undefined and 15 candidates tie at distance 2: --abc-fg/--ccj-fg/--cck-fg/--ccp-fg — never a guessed rename
  - 2 reference site(s): jepa-collapse-curve-demo.html:25, oss-tools-hub.html:541
- **`--jcc-line`** — undefined and 14 candidates tie at distance 2: --abc-line/--ccj-line/--cck-line/--ccp-line — never a guessed rename
  - 20 reference site(s): jepa-collapse-curve-demo.html:27, jepa-collapse-curve-demo.html:28, jepa-collapse-curve-demo.html:34, jepa-collapse-curve-demo.html:37, jepa-collapse-curve-demo.html:44, jepa-collapse-curve-demo.html:48
- **`--jcc-muted`** — referenced but never declared and nothing is near it
  - 16 reference site(s): jepa-collapse-curve-demo.html:32, jepa-collapse-curve-demo.html:35, jepa-collapse-curve-demo.html:45, jepa-collapse-curve-demo.html:47, jepa-collapse-curve-demo.html:49, jepa-collapse-curve-demo.html:60
- **`--jcc-ok`** — referenced but never declared and nothing is near it
  - 2 reference site(s): jepa-collapse-curve-demo.html:31, oss-tools-hub.html:547
- **`--jcc-panel`** — undefined and 14 candidates tie at distance 2: --abc-panel/--ccj-panel/--cck-panel/--ccp-panel — never a guessed rename
  - 6 reference site(s): jepa-collapse-curve-demo.html:44, jepa-collapse-curve-demo.html:48, jepa-collapse-curve-demo.html:65, oss-tools-hub.html:560, oss-tools-hub.html:564, oss-tools-hub.html:581
- **`--jcc-viol`** — referenced but never declared and nothing is near it
  - 2 reference site(s): jepa-collapse-curve-demo.html:29, oss-tools-hub.html:545
- **`--jcc-warn`** — referenced but never declared and nothing is near it
  - 2 reference site(s): jepa-collapse-curve-demo.html:30, oss-tools-hub.html:546
- **`--jdt-accent`** — referenced but never declared and nothing is near it
  - 14 reference site(s): judge-drift-rubric-tiebreak-explorer.html:40, judge-drift-rubric-tiebreak-explorer.html:41, judge-drift-rubric-tiebreak-explorer.html:43, judge-drift-rubric-tiebreak-explorer.html:58, judge-drift-rubric-tiebreak-explorer.html:59, oss-tools-hub.html:838
- **`--jdt-bg`** — undefined and 2 candidates tie at distance 1: --ddt-bg/--jdl-bg — never a guessed rename
  - 2 reference site(s): judge-drift-rubric-tiebreak-explorer.html:25, oss-tools-hub.html:823
- **`--jdt-fg`** — undefined and 2 candidates tie at distance 1: --ddt-fg/--jdl-fg — never a guessed rename
  - 2 reference site(s): judge-drift-rubric-tiebreak-explorer.html:25, oss-tools-hub.html:823
- **`--jdt-line`** — undefined and 2 candidates tie at distance 1: --ddt-line/--jdl-line — never a guessed rename
  - 14 reference site(s): judge-drift-rubric-tiebreak-explorer.html:27, judge-drift-rubric-tiebreak-explorer.html:28, judge-drift-rubric-tiebreak-explorer.html:36, judge-drift-rubric-tiebreak-explorer.html:39, judge-drift-rubric-tiebreak-explorer.html:46, judge-drift-rubric-tiebreak-explorer.html:54
- **`--jdt-muted`** — referenced but never declared and nothing is near it
  - 10 reference site(s): judge-drift-rubric-tiebreak-explorer.html:34, judge-drift-rubric-tiebreak-explorer.html:37, judge-drift-rubric-tiebreak-explorer.html:47, judge-drift-rubric-tiebreak-explorer.html:55, judge-drift-rubric-tiebreak-explorer.html:60, oss-tools-hub.html:832
- **`--jdt-ok`** — referenced but never declared and nothing is near it
  - 2 reference site(s): judge-drift-rubric-tiebreak-explorer.html:31, oss-tools-hub.html:829
- **`--jdt-viol`** — referenced but never declared and nothing is near it
  - 2 reference site(s): judge-drift-rubric-tiebreak-explorer.html:29, oss-tools-hub.html:827
- **`--jdt-warn`** — referenced but never declared and nothing is near it
  - 2 reference site(s): judge-drift-rubric-tiebreak-explorer.html:30, oss-tools-hub.html:828
- **`--x`** — undefined and 3 candidates tie at distance 1: --gx/--mx/--w — never a guessed rename
  - 2 reference site(s): og-jsonld-webvitals-rel-heading-css-lab-data.js:104, og-jsonld-webvitals-rel-heading-css-lab-data.js:384

## Summary

- N1 paired (rename the reference): **0**
- N3 second-spelling bugs: **3**
- N2 truly dead: **6**
- A1 undefined, no candidate: **26**
