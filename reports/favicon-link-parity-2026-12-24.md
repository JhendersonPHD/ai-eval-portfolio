# Favicon link parity report

Schema: `l3-portfolio/favicon-link-parity/v1`  
Root: `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site`  
Pages scanned: 89  
Icon links found: 66 (local 66, remote 0, inline 0, empty 0)

## Summary

|measure|value|
|---|---|
|errors (F1-F3)|23|
|advisories (F4-F5)|0|
|pages with at least one icon link|66|
|pages with no icon link at all|23|
|served-root `favicon.ico`|absent|
|advisories treated as errors|no|

## What this gate owns

`F1` a local icon reference that is not a usable image on disk
(`missing` / `empty` / `not_image`); `F2` a page with no icon relation
when the served root has no `favicon.ico` to answer the browser's
automatic request; `F3` a local reference that escapes the deploy
root. `F4` duplicate declaration on one page and `F5` an unlinked
root `favicon.ico` are advisory. Manifest parsing, `type`/`sizes`
syntax and site-level set agreement belong to
`check_icon_manifest_parity.py` (W106) and are not re-derived here.

## Findings by law

|law|code|findings|
|---|---|---|
|`iconless_page_no_fallback`|`F2`|23|

## Relations declared

|rel|count|
|---|---|
|`icon`|66|

## Errors

|code|page|line|reference|detail|
|---|---|---|---|---|
|`F2`|`agent-zombie-trace-waterfall-demo.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`cua-dpr-sticky-explorer.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`dom-action-replay-validator.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`eval-tier-cards.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`grounding-pareto-frontier.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`h3-clip-showcase.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`h3-seam-lipsync-explorer.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`h3-social-gallery.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`jepa-collapse-curve-demo.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`jepa-vs-llm-eval-translation-matrix.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`judge-drift-kappa-demo.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`judge-drift-rubric-tiebreak-explorer.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`kv-slo-cliff-explorer.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`kv-slo-envelope-demo.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`oss-tools/rag-injection-fuzz/rag-attack-matrix.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`oss-tools/status.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`page.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`phd-grant-eval-crosswalk.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`print-checklist.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`publication-impact-timeline.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`rag-fuzz-payload-matrix-explorer.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`viewport-hitbox-margin-card.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|
|`F2`|`ztb-flame.html`|-|`-`|no icon relation declared and no favicon.ico at the served root, so the automatic /favicon.ico request 404s|

## Pages by finding count

|page|findings|
|---|---|
|`agent-zombie-trace-waterfall-demo.html`|1|
|`cua-dpr-sticky-explorer.html`|1|
|`dom-action-replay-validator.html`|1|
|`eval-tier-cards.html`|1|
|`grounding-pareto-frontier.html`|1|
|`h3-clip-showcase.html`|1|
|`h3-seam-lipsync-explorer.html`|1|
|`h3-social-gallery.html`|1|
|`jepa-collapse-curve-demo.html`|1|
|`jepa-vs-llm-eval-translation-matrix.html`|1|
|`judge-drift-kappa-demo.html`|1|
|`judge-drift-rubric-tiebreak-explorer.html`|1|
|`kv-slo-cliff-explorer.html`|1|
|`kv-slo-envelope-demo.html`|1|
|`oss-tools/rag-injection-fuzz/rag-attack-matrix.html`|1|
|`oss-tools/status.html`|1|
|`page.html`|1|
|`phd-grant-eval-crosswalk.html`|1|
|`print-checklist.html`|1|
|`publication-impact-timeline.html`|1|
|`rag-fuzz-payload-matrix-explorer.html`|1|
|`viewport-hitbox-margin-card.html`|1|
|`ztb-flame.html`|1|

## Verdict

23 error finding(s) across 23 page(s).
