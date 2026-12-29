# JS/CSS asset byte-weight & unused-export report

schema: `l3-portfolio/js-css-weight-exports/v1` · root: `site`

- assets: 156 .js + 83 .css; consumers scanned: 303
- bytes: 9281025 raw / 1901557 deflate-9 (ratio 0.2049)
- reclaimable (files with >=1 dead export): 219069 raw bytes across 5 files
- low-compressibility files: 0 · ambiguous shared names: 0

## ERROR findings (8)

| law | file | line | name | detail |
|---|---|---|---|---|
| E1 | `architecture.js` | 547 | `__arch_data` | window export '__arch_data' tokenized by no other .js/.html file; file raw_bytes=25185; same-file refs=1 |
| E1 | `h3-clip-showcase.js` | 264 | `H3_SHOWCASE` | window export 'H3_SHOWCASE' tokenized by no other .js/.html file; file raw_bytes=13263; same-file refs=1 |
| E1 | `ot-span.js` | 589 | `__OT_SPAN_UI__` | window export '__OT_SPAN_UI__' tokenized by no other .js/.html file; file raw_bytes=25411; same-file refs=2 |
| E1 | `playground.js` | 1 | `__PG_EXTRA__` | window export '__PG_EXTRA__' tokenized by no other .js/.html file; file raw_bytes=136516; same-file refs=4 |
| E1 | `playground.js` | 6 | `__PG__` | window export '__PG__' tokenized by no other .js/.html file; file raw_bytes=136516; same-file refs=6 |
| E1 | `playground.js` | 1996 | `__pg_scan` | window export '__pg_scan' tokenized by no other .js/.html file; file raw_bytes=136516; same-file refs=1 |
| E1 | `playground.js` | 1997 | `__pg_sweep` | window export '__pg_sweep' tokenized by no other .js/.html file; file raw_bytes=136516; same-file refs=1 |
| E1 | `rag-fuzz-playground.js` | 419 | `__RF_STATE__` | window export '__RF_STATE__' tokenized by no other .js/.html file; file raw_bytes=18694; same-file refs=1 |

## Advisories (40)

| law | file | line | name |
|---|---|---|---|
| A1 | `architecture.js` | 6 | `_esc` |
| A1 | `architecture.js` | 8 | `componentById` |
| A1 | `architecture.js` | 59 | `bindNodes` |
| A1 | `architecture.js` | 69 | `_fit` |
| A1 | `architecture.js` | 76 | `drawFlowmap` |
| A1 | `architecture.js` | 115 | `AR_UID` |
| A1 | `architecture.js` | 116 | `arWrap` |
| A1 | `architecture.js` | 131 | `barChartSvg` |
| A1 | `architecture.js` | 169 | `fleetMode` |
| A1 | `architecture.js` | 170 | `renderFleetChart` |
| A1 | `architecture.js` | 204 | `gatesMode` |
| A1 | `architecture.js` | 205 | `renderGatesChart` |
| A1 | `architecture.js` | 206 | `gHost` |
| A1 | `architecture.js` | 241 | `renderCuaChart` |
| A1 | `architecture.js` | 242 | `cHost` |
| A1 | `architecture.js` | 276 | `matcherMode` |
| A1 | `architecture.js` | 277 | `renderMatcherChart` |
| A1 | `architecture.js` | 278 | `mHost` |
| A1 | `architecture.js` | 310 | `visemeMode` |
| A1 | `architecture.js` | 311 | `renderVisemeChart` |
| A1 | `architecture.js` | 346 | `tabPanes` |
| A1 | `architecture.js` | 398 | `syncArchTabFromUrl` |
| A1 | `architecture.js` | 401 | `rawTab` |
| A1 | `architecture.js` | 430 | `trTabBtns` |
| A1 | `architecture.js` | 431 | `trFilterBtns` |
| A1 | `architecture.js` | 432 | `trStage` |
| A1 | `architecture.js` | 433 | `trKpis` |
| A1 | `architecture.js` | 434 | `trStatus` |
| A1 | `architecture.js` | 435 | `trTbody` |
| A1 | `architecture.js` | 436 | `trDetail` |
| A1 | `architecture.js` | 437 | `trStudy` |
| A1 | `architecture.js` | 438 | `trFilter` |
| A1 | `architecture.js` | 440 | `renderTraceDetail` |
| A1 | `architecture.js` | 446 | `bNaive` |
| A1 | `architecture.js` | 450 | `bHard` |
| A1 | `architecture.js` | 463 | `renderTraceExplorer` |
| A1 | `architecture.js` | 485 | `selectedRow` |
| A1 | `architecture.js` | 489 | `td1` |
| A1 | `architecture.js` | 505 | `td2` |
| A1 | `architecture.js` | 514 | `activateTraceTab` |

## Heaviest assets (top 25 by raw bytes)

| file | kind | raw | deflate | ratio | dead-export carrier |
|---|---|---|---|---|---|
| `seo-route-budget-observatory-data.js` | js | 348889 | 26439 | 0.0758 | - |
| `ot-span-sim-data.js` | js | 303564 | 77182 | 0.2543 | - |
| `jsonld-social-schema-lab-data.js` | js | 280036 | 37401 | 0.1336 | - |
| `a11y-landmark-motion-lab-data.js` | js | 217026 | 16808 | 0.0774 | - |
| `cli-mobile-telemetry-lab-data.js` | js | 164480 | 42889 | 0.2608 | - |
| `semantic-html-csp-lab-data.js` | js | 153445 | 14680 | 0.0957 | - |
| `web-governance-eval-lab-data.js` | js | 139701 | 18626 | 0.1333 | - |
| `playground.js` | js | 136516 | 37788 | 0.2768 | YES |
| `asset-budget-citation-lab-data.js` | js | 107679 | 14406 | 0.1338 | - |
| `visual-qa-viewport-lab-data.js` | js | 107367 | 11032 | 0.1028 | - |
| `media-font-budget-lab-data.js` | js | 104115 | 14654 | 0.1407 | - |
| `style.css` | css | 103244 | 23880 | 0.2313 | - |
| `site-search-index.js` | js | 95086 | 26891 | 0.2828 | - |
| `landing.css` | css | 93447 | 16630 | 0.178 | - |
| `case-study-readability-lab-data.js` | js | 92527 | 15304 | 0.1654 | - |
| `canonical-csp-keyboard-lab-data.js` | js | 91724 | 14727 | 0.1606 | - |
| `rag-grounding-lab-data.js` | js | 90213 | 10037 | 0.1113 | - |
| `app.js` | js | 86770 | 25359 | 0.2923 | - |
| `static-site-observatory-data.js` | js | 84998 | 12321 | 0.145 | - |
| `case-study-taxonomy-lab-data.js` | js | 82646 | 18935 | 0.2291 | - |
| `media-video-qa-lab-data.js` | js | 80810 | 12138 | 0.1502 | - |
| `img-policy-budget-canonical-csp-videoobject-lab-data.js` | js | 76990 | 13231 | 0.1719 | - |
| `case-study-taxonomy-lab.js` | js | 73189 | 16994 | 0.2322 | - |
| `calibration-pareto-lab.js` | js | 73092 | 15824 | 0.2165 | - |
| `judge-drift-lab.js` | js | 72116 | 17884 | 0.248 | - |
