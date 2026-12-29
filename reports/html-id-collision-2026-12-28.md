# HTML id collision & IDREF contract report

schema `l3-portfolio/html-id-collision/v1` · root `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site`

| metric | value |
|---|---|
| html_files | 147 |
| pages_scanned | 147 |
| js_files | 156 |
| css_files | 83 |
| ids_total | 4699 |
| ids_unique_corpus | 4306 |
| duplicate_id_pages | 0 |
| idref_tokens | 1161 |
| js_id_consumers | 1952 |
| js_id_unbacked | 7 |
| css_id_selectors | 21 |
| css_id_unbacked | 4 |
| case_variant_families | 0 |

## Laws

| law | kind | count |
|---|---|---|
|I1|duplicate_id|0|
|I2|idref_ambiguous|0|
|I3|idref_missing|62|
|I4|js_id_unbacked|7|
|I5|css_id_unbacked|4|
|I6|case_variant_family|0|

## Findings (73)

| law | severity | page | id | line | detail |
|---|---|---|---|---|---|
|I3|ADVISORY|a11y-landmark-motion-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|agent-safety-lab.html|site-search-dialog|43|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|agent-trajectory-lab.html|site-search-dialog|43|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|asset-budget-citation-lab.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|audit.html|site-search-dialog|215|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|benchmark-playgrounds.html|site-search-dialog|42|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|benchmark-promptdiff-telemetry-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|benchmark-repro-oss-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|benchmark-seed-delta-h3-lra-pacing-lab.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|calibration-pareto-safety-eval-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|canonical-csp-keyboard-lab.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|case-study-readability-lab.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|case-study-taxonomy-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|casestudy-jsonld-atom-syndication-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|cli-mobile-telemetry-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|client-kit.html|site-search-dialog|43|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|crawl-canonical-jsonld-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|cua-grounding-lab.html|site-search-dialog|45|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|cwv-csp-print-hygiene-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|datalist-dialog-time-output-contrast-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|eval-pareto-ci-tiebreak-h3-telemetry-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|eval-reliability-lab.html|site-search-dialog|47|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|eval-schema-transcript-lab.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|exec-brief-grant-evidence-budget-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|grounding-overlay-lab.html|site-search-dialog|43|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|hallucination-frontier-lab.html|site-search-dialog|43|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|img-policy-budget-canonical-csp-videoobject-lab.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|index.html|deep-title|1543|aria-labelledby="deep-title" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (landing.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|index.html|site-search-dialog|67|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|index.html|site-search-dialog|1245|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|inference-economics-lab.html|site-search-dialog|45|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|jsonld-sitemap-readability-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|jsonld-social-schema-lab.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|judge-drift-lab.html|site-search-dialog|44|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|landmark-font-og-print-anchor-governance-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|link-social-css-jsonld-og-inventory-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|media-font-budget-lab.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|media-video-qa-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|mobile-cls-weight-a11y-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|og-cue-sheet-js-budget-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|og-jsonld-webvitals-rel-heading-css-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|oss-rag-cua-h3-showcase-lab.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|picture-svg-srcset-figcaption-a11y-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|playground.html|site-search-dialog|8|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|print-viewport-iframe-nav-a11y-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|rag-grounding-lab.html|site-search-dialog|43|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|recruiter-pack.html|site-search-dialog|133|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|release-gate-sim.html|site-search-dialog|42|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|responsive-srcset-fieldset-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|security-redaction-lab.html|site-search-dialog|46|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|semantic-html-csp-lab.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|seo-route-budget-observatory.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|static-site-observatory.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|svg-css-print-a11y-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|svg-picture-zindex-a11y-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|svg-table-lang-form-details-canonical-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|table-wrap-grid-lazy-button-type-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|video-og-link-aspect-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|video-storyboard-pareto-glossary-lab.html|site-search-dialog|62|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|videos.html|site-search-dialog|43|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|visual-qa-viewport-lab.html|site-search-dialog|43|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I3|ADVISORY|web-governance-eval-lab.html|site-search-dialog|63|aria-controls="site-search-dialog" points at an id that does not exist on this page — the reference is dropped by the accessibility tree; a script reads or creates this id (site-search.js), so it may exist at runtime — verify in a browser|
|I4|ADVISORY||app|0|JS names id "app" (ztb-flame.html#script) but no scanned page carries it — dynamic concatenation or a dead consumer|
|I4|ADVISORY||avatar-check-btn|0|JS names id "avatar-check-btn" (app.js) but no scanned page carries it — dynamic concatenation or a dead consumer|
|I4|ADVISORY||avatar-qa|0|JS names id "avatar-qa" (app.js) but no scanned page carries it — dynamic concatenation or a dead consumer|
|I4|ADVISORY||avatar-qa-msg|0|JS names id "avatar-qa-msg" (app.js) but no scanned page carries it — dynamic concatenation or a dead consumer|
|I4|ADVISORY||avatar-status-badge|0|JS names id "avatar-status-badge" (app.js) but no scanned page carries it — dynamic concatenation or a dead consumer|
|I4|ADVISORY||site-search-dialog|0|JS names id "site-search-dialog" (site-search.js) but no scanned page carries it — dynamic concatenation or a dead consumer|
|I4|ADVISORY||stage-frame-el|0|JS names id "stage-frame-el" (landing.js) but no scanned page carries it — dynamic concatenation or a dead consumer|
|I5|ADVISORY||intro-audio-note|0|CSS selector "#intro-audio-note" (landing.css) matches no id on any scanned page|
|I5|ADVISORY||intro-hook-cue|0|CSS selector "#intro-hook-cue" (landing.css) matches no id on any scanned page|
|I5|ADVISORY||intro-scenes-wrap|0|CSS selector "#intro-scenes-wrap" (landing.css) matches no id on any scanned page|
|I5|ADVISORY||intro-storyboard-svg|0|CSS selector "#intro-storyboard-svg" (landing.css, style.css) matches no id on any scanned page|

## Pages by duplicate-id density (top 10)

| page | ids | unique | duplicates | templated | idref tokens |
|---|---|---|---|---|---|
| playground.html | 119 | 119 | 0 | 0 | 44 |
| release-gate-sim.html | 69 | 69 | 0 | 0 | 29 |
| landmark-font-og-print-anchor-governance-lab.html | 89 | 89 | 0 | 0 | 27 |
| benchmark-seed-delta-h3-lra-pacing-lab.html | 75 | 75 | 0 | 0 | 25 |
| img-policy-budget-canonical-csp-videoobject-lab.html | 75 | 75 | 0 | 0 | 25 |
| datalist-dialog-time-output-contrast-lab.html | 54 | 54 | 0 | 0 | 22 |
| eval-pareto-ci-tiebreak-h3-telemetry-lab.html | 54 | 54 | 0 | 0 | 22 |
| link-social-css-jsonld-og-inventory-lab.html | 54 | 54 | 0 | 0 | 22 |
| og-jsonld-webvitals-rel-heading-css-lab.html | 54 | 54 | 0 | 0 | 22 |
| oss-rag-cua-h3-showcase-lab.html | 53 | 53 | 0 | 0 | 22 |

## Hedges

- Only literal JS ids are collected; a consumer built by concatenation is invisible, so I4 can report a legitimately dynamic id.
- I5 reads selector positions only; a `#id` inside a declaration body or a colour literal never counts.
- Template duplicates are ADVISORY: they are inert until the template is cloned, and cloning may legitimately reuse an id once.
