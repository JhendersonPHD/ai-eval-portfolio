# CSS grid-gap + min-width overflow audit

- files: **83**, blocks: 11188, media blocks: 340
- grid-template blocks: 840, auto-repeat blocks: 51, min-width decls: 465, gap decls: 1914 (negative: 0)
- media-exempt (only apply >= reflow floor): 0; relative (%/vw/calc) values censused: 35; grid/grid-template shorthand skipped: 0; read errors: 0
- knobs: reflow floor 320 px, rem = 16 px

**Findings: 14** | advisories: 87 | by_law: E1_fixed_tracks_exceed_reflow_width=1, E2_auto_repeat_floor_exceeds_reflow_width=0, E3_min_width_exceeds_reflow_width=13, E4_negative_gap=0

| law | file | line | detail |
|---|---|---:|---|
| E3_min_width_exceeds_reflow_width | `a11y-landmark-motion-lab.css` | 840 | min-width: 520px = 520 px > 320 px reflow floor in `.alm-table`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `case-study-taxonomy-lab.css` | 785 | min-width: 560px = 560 px > 320 px reflow floor in `.cst-table`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `case-study-taxonomy-lab.css` | 1015 | min-width: 480px = 480 px > 320 px reflow floor in `.cst-table`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `client-kit.css` | 859 | min-width: 560px = 560 px > 320 px reflow floor in `.ck-table`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `eval-monitor-studio.css` | 631 | min-width: 460px = 460 px > 320 px reflow floor in `.ems-table`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E1_fixed_tracks_exceed_reflow_width | `mobile-cls-weight-a11y-lab.css` | 458 | grid fixed tracks 420 px + column gaps 24 px = 444 px > 320 px reflow floor (3 explicit tracks in `minmax(0, 1.35fr) minmax(200px, 0.9fr) minmax(220px, 0.85fr)`) — fixed tracks cannot collapse; WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `oss-suite-launcher.css` | 12 | min-width: 760px = 760 px > 320 px reflow floor in `.sl-svg`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `rag-fuzz-playground.css` | 42 | min-width: 520px = 520 px > 320 px reflow floor in `.rf-matrix`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `static-site-observatory.css` | 834 | min-width: 520px = 520 px > 320 px reflow floor in `.sso-table`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `static-site-observatory.css` | 983 | min-width: 480px = 480 px > 320 px reflow floor in `.sso-table`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `style.css` | 225 | min-width: 620px = 620 px > 320 px reflow floor in `.arch-box svg`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `style.css` | 505 | min-width: 760px = 760 px > 320 px reflow floor in `#intro-storyboard-svg svg`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `style.css` | 543 | min-width: 900px = 900 px > 320 px reflow floor in `.hb-chart svg`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |
| E3_min_width_exceeds_reflow_width | `style.css` | 934 | min-width: 620px = 620 px > 320 px reflow floor in `.ar-flowmap svg,.ar-chart-wrap svg`; the box cannot shrink to the mobile viewport — WCAG 1.4.10 |

## Advisories

| law | file | line | detail |
|---|---|---:|---|
| A1_gap_without_flex_grid_display | `agent-trajectory-lab.css` | 940 | gap: 4px in block `.atl-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `agent-trajectory-lab.css` | 948 | gap: 5px in block `.atl-stat` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `agent-trajectory-lab.css` | 973 | gap: 4px in block `.atl-panel-head` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `agent-trajectory-lab.css` | 989 | gap: 5px in block `.atl-grid-2` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `agent-trajectory-lab.css` | 993 | gap: 4px in block `.atl-grid-3` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `benchmark-playgrounds.css` | 876 | gap: 6px in block `.bp-nav` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `benchmark-playgrounds.css` | 880 | gap: 2px 4px in block `.bp-nav-links` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `benchmark-promptdiff-telemetry-lab.css` | 990 | gap: 6px in block `.bpt-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `benchmark-repro-oss-lab.css` | 954 | gap: 6px in block `.bro-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `benchmark-seed-delta-h3-lra-pacing-lab.css` | 1032 | gap: 5px in block `.bsd-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `calibration-pareto-safety-eval-lab.css` | 966 | gap: 6px in block `.cps-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `canonical-csp-keyboard-lab.css` | 917 | gap: 8px in block `.cck-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `case-study-readability-lab.css` | 916 | gap: 8px in block `.csr-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `case-study-taxonomy-lab.css` | 1102 | gap: 6px in block `.cst-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `casestudy-jsonld-atom-syndication-lab.css` | 990 | gap: 6px in block `.csa-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `crawl-canonical-jsonld-lab.css` | 979 | gap: 8px in block `.ccj-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `csr-tier.css` | 81 | gap: 3px in block `.csr-matrix` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `cwv-csp-print-hygiene-lab.css` | 966 | gap: 6px in block `.ccp-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `datalist-dialog-time-output-contrast-lab.css` | 990 | gap: 6px in block `.ddt-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `eval-monitor-studio.css` | 1282 | gap: 4px in block `.ems-topbar-inner` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `eval-monitor-studio.css` | 1283 | gap: 2px in block `.ems-nav` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `eval-monitor-studio.css` | 1303 | gap: 2px in block `.ems-stage-foot` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `eval-pareto-ci-tiebreak-h3-telemetry-lab.css` | 991 | gap: 6px in block `.ept-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `eval-schema-transcript-lab.css` | 955 | gap: 6px in block `.est-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `exec-brief-grant-evidence-budget-lab.css` | 987 | gap: 6px in block `.ebg-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `hallucination-frontier-lab.css` | 964 | gap: 4px in block `.hfl-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `hallucination-frontier-lab.css` | 972 | gap: 5px in block `.hfl-stat` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `hallucination-frontier-lab.css` | 997 | gap: 4px in block `.hfl-panel-head` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `hallucination-frontier-lab.css` | 1013 | gap: 5px in block `.hfl-grid-2` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `hallucination-frontier-lab.css` | 1017 | gap: 4px in block `.hfl-grid-3` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `hallucination-frontier-lab.css` | 1021 | gap: 4px in block `.hfl-gallery-grid` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `img-policy-budget-canonical-csp-videoobject-lab.css` | 1032 | gap: 5px in block `.ipb-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `jsonld-sitemap-readability-lab.css` | 955 | gap: 6px in block `.jsr-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `jsonld-social-schema-lab.css` | 913 | gap: 8px in block `.jss-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landing.css` | 445 | gap: 4px in block `body.landing-page .intro-beat` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landing.css` | 452 | gap: 8px in block `body.landing-page .intro-actions` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landing.css` | 454 | gap: 6px in block `body.landing-page .intro-chapters` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landing.css` | 1078 | gap: 38px in block `body.landing-page .hero-grid` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landing.css` | 1088 | gap: 2px in block `body.landing-page .nav-links` with no flex/grid display in the same block (display: none) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landing.css` | 1112 | gap: 10px in block `body.landing-page .ex-toolbar` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landing.css` | 1116 | row-gap: 6px in block `body.landing-page .d-metric` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landing.css` | 1730 | gap: 10px in block `body.landing-page .nav-shell nav` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landing.css` | 1751 | gap: 8px in block `body.landing-page .nav-shell nav` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landing.css` | 1758 | gap: 6px in block `body.landing-page .nav-shell nav` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landing.css` | 1759 | gap: 5px in block `body.landing-page .nav-tools` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `landmark-font-og-print-anchor-governance-lab.css` | 993 | gap: 5px in block `.lfp-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `link-social-css-jsonld-og-inventory-lab.css` | 990 | gap: 6px in block `.lsg-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `media-font-budget-lab.css` | 917 | gap: 8px in block `.mfb-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `mobile-cls-weight-a11y-lab.css` | 954 | gap: 6px in block `.mca-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `og-cue-sheet-js-budget-lab.css` | 974 | gap: 8px in block `.ocj-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `og-jsonld-webvitals-rel-heading-css-lab.css` | 991 | gap: 6px in block `.ovc-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `oss-rag-cua-h3-showcase-lab.css` | 990 | gap: 6px in block `.orc-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `ot-span.css` | 160 | gap: 6px in block `.ot-row` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `picture-svg-srcset-figcaption-a11y-lab.css` | 990 | gap: 6px in block `.pmv-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `playground.css` | 141 | gap: 4px in block `.pg-kv-bar` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `playground.css` | 147 | gap: 12px in block `.pg-cols` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `print-viewport-iframe-nav-a11y-lab.css` | 988 | gap: 6px in block `.pvi-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `responsive-srcset-fieldset-lab.css` | 956 | gap: 6px in block `.rsf-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `static-site-observatory.css` | 1072 | gap: 5px in block `.sso-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 489 | gap: 8px in block `.filters` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 632 | gap: 7px in block `body.landing-page .tldr-grid` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 636 | gap: 4px 8px in block `body.landing-page .tldr-eval-bar` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 641 | gap: 8px in block `body.landing-page .stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 647 | gap: 10px in block `.nav .wrap` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 648 | gap: 2px in block `.nav nav` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 649 | gap: 2px in block `.nav .nav-links` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 676 | gap: 8px in block `.nav .wrap` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 678 | gap: 2px in block `.nav nav` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 686 | gap: 6px in block `.nav .wrap` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 690 | gap: 10px in block `.stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 830 | gap: 6px!important in block `.hm-skim-grid` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 831 | gap: 6px!important in block `.xref-grid` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 842 | gap: 6px!important in block `.audit90-grid` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 1062 | gap: 18px in block `.hero-split` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `style.css` | 1151 | gap: 8px in block `.cs-nav .wrap` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `svg-css-print-a11y-lab.css` | 989 | gap: 8px in block `.scp-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `svg-picture-zindex-a11y-lab.css` | 956 | gap: 6px in block `.spz-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `svg-table-lang-form-details-canonical-lab.css` | 987 | gap: 6px in block `.slf-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `table-wrap-grid-lazy-button-type-lab.css` | 991 | gap: 6px in block `.twg-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `video-og-link-aspect-lab.css` | 914 | gap: 6px in block `.vla-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `video-storyboard-pareto-glossary-lab.css` | 987 | gap: 6px in block `.vpg-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `web-governance-eval-lab.css` | 1026 | gap: 4px in block `.wgl-stats` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `web-governance-eval-lab.css` | 1065 | gap: 4px in block `.wgl-panel-head` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `web-governance-eval-lab.css` | 1090 | gap: 5px in block `.wgl-grid-2` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `web-governance-eval-lab.css` | 1096 | gap: 4px in block `.wgl-parity-grid` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `web-governance-eval-lab.css` | 1107 | gap: 2px in block `.wgl-card,
  .wgl-parity-card` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
| A1_gap_without_flex_grid_display | `web-governance-eval-lab.css` | 1145 | gap: 3px in block `.wgl-kpis` with no flex/grid display in the same block (display: not declared) — gap applies to flex/grid containers only |
