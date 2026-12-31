# OG:image dimension regression (W303)

Schema `l3-portfolio/og-dims-regression/v1` · root `site` · read-only, stdlib, deterministic, strictly SFW. Deltas vs the baseline inventory (`l3-portfolio/og-image-dimension-report/v1`); absolute laws stay with W101/W105/W326/W283 — this tool only reports ROT.

## Delta summary

| metric | baseline | current |
|---|---|---|
| pages scanned | 137 | 146 |
| pages with og:image | 136 | 146 |
| pages with a hint mismatch | 0 | 2 |
| findings | — | 2 error(s), 1 advisory(ies) |

- pages added (og): `benchmark-seed-delta-h3-lra-pacing-lab.html`, `datalist-dialog-time-output-contrast-lab.html`, `eval-pareto-ci-tiebreak-h3-telemetry-lab.html`, `img-policy-budget-canonical-csp-videoobject-lab.html`, `landmark-font-og-print-anchor-governance-lab.html`, `link-social-css-jsonld-og-inventory-lab.html`, `og-jsonld-webvitals-rel-heading-css-lab.html`, `oss-rag-cua-h3-showcase-lab.html`, `picture-svg-srcset-figcaption-a11y-lab.html`, `table-wrap-grid-lazy-button-type-lab.html`

## Findings

| law | severity | page | detail |
|---|---|---|---|
| R3 | error | `index.html` | declared-vs-pixels hint regressed match -> mismatch |
| R3 | error | `mcp-firewall-scan-walkthrough.html` | declared-vs-pixels hint regressed match -> mismatch |
| R4 | advisory | `mcp-firewall-scan-walkthrough.html` | max resolved og:image area 756000 -> 399360 px^2 (card downgraded to a lower-res source) |

## Laws

- R1 page_added_without_og [error] — new page shipped cardless.
- R2 page_removed_with_og [error] — card/page silently gone.
- R3 hint_match_regresses [error] — declared-vs-pixels hint went true/unknown -> lie (includes og:image swapped to a misdeclared asset).
- R4 og_asset_resolution_drops [advisory] — page's max resolved card area shrank or stopped decoding.
- R5 coverage_delta [advisory] — og coverage ratio dropped.

## Ownership (no law duplication)

- absolute dims vs FB floors: `scripts/check_og_image_dims.py` (G1-G9).
- the current inventory itself: `scripts/og_image_dimension_report_cli.py`.
- per-asset cross-page census: `scripts/og_card_dimension_census_cli.py` (C1-C4).
- declared-hint truth PASS/FAIL: `scripts/social_card_declaration_integrity_cli.py` (E1).

## Sources

- https://ogp.me/ — og:image:width/:height declared surfaces.
- https://developers.facebook.com/documentation/sharing/webmasters/images/ — 1200x630 / 600x314 / 200x200.
- https://www.opengraph.to/articles/missing-image-dimensions — stale-declaration harm.
