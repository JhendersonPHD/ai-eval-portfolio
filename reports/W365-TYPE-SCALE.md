# type scale heading ladder audit (l3-portfolio/type-scale-heading-ladder/v1)

| census | value |
|---|---|
| calc_skipped | 0 |
| clamp_sizes | 140 |
| css_files | 280 |
| css_rules | 13998 |
| files_scanned | 418 |
| json_alias_unresolved | 0 |
| json_aliases_resolved | 0 |
| json_files | 138 |
| json_leaves | 0 |
| keyword_sizes | 0 |
| kw_relative_skipped | 0 |
| ladders_graded | 485 |
| levels_declared | 1, 2, 3, 4 |
| lineheight_no_own_size | 0 |
| lineheight_normal | 0 |
| lineheight_unparsed | 0 |
| other_below_floor | 907 |
| role_body | 874 |
| role_heading | 523 |
| role_microcopy | 25 |
| role_other | 4348 |
| root_default_16 | 297 |
| root_from_theme | 0 |
| size_unparsed | 75 |
| unresolved_sizes | 75 |
| var_fallback_used | 0 |
| var_unresolved | 0 |
| vw_only | 0 |

errors: 181 · advisories: 41

## scope

- A ladder is one (theme, media band, ancestor context, file): levels in different components or bands are never compared.
- Media bands come from the shared W343 parser: `dark` / `light` / `other`; a band with no band-specific body base inherits the base band's. Every non-colour-scheme query collapses into ONE `other` band, so two width breakpoints that both restyle a level surface as an H5 fork.
- Cascade specificity is NOT modelled: within one ladder the last declaration of a level wins, and H5 reports the distinct sizes it saw.
- Fluid `clamp()` sizes are graded at the MINIMUM bound.
- `--min-body-px` is a house convention; WCAG 2.2 SC 1.4.4 sets no px floor and no heading-scale rule.

- **B1** site/a11y-landmark-motion-lab.css:858 — .alm-table th resolves to 11.84px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/agent-trajectory-lab.css:772 — .atl-table th resolves to 11.84px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/agent-trajectory-lab.css:893 — body resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/agent-trajectory-lab.css:980 — .atl-panel-head p resolves to 8.80px, below the 12.00px body floor (house convention, not WCAG)
- **B2** site/agent-zombie-trace-waterfall-demo.html:268 — .rowline .meta resolves to 11.00px, below the 12.00px floor — microcopy is often intentional
- **B1** site/asset-budget-citation-lab.css:1111 — .abc-print-box p resolves to 10.40px, below the 12.00px body floor (house convention, not WCAG)
- **X1** site/audit-sample-deliverable.html:126 — heading level h1 (.sr-hero h1) in .sr-hero under @media other has no resolvable font-size — no level claim made
- **X1** site/audit-sow.html:116 — heading level h1 (.sow-hero h1) in .sow-hero under @media other has no resolvable font-size — no level claim made
- **X1** site/audit-sow.html:130 — heading level h2 (.sow-sheet h2) in .sow-sheet under @media other has no resolvable font-size — no level claim made
- **X1** site/audit-sow.html:133 — heading level h3 (.sow-card h3) in .sow-card under @media other has no resolvable font-size — no level claim made
- **B1** site/audit-sprint.html:164 — body.landing-page .sprint-tier-kicker resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/audit-sprint.html:178 — body.landing-page .sprint-timeline b resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/benchmark-promptdiff-telemetry-lab.css:949 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/benchmark-repro-oss-lab.css:610 — h3 (15.36px, .bro-card-head h3) in .bro-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/benchmark-repro-oss-lab.css:913 — body resolves to 11.73px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/benchmark-seed-delta-h3-lra-pacing-lab.css:622 — h3 (15.36px, .bsd-card-head h3) in .bsd-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/benchmark-seed-delta-h3-lra-pacing-lab.css:991 — body resolves to 10.67px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/calibration-pareto-safety-eval-lab.css:618 — h3 (15.36px, .cps-card-head h3) in .cps-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/calibration-pareto-safety-eval-lab.css:925 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/canonical-csp-keyboard-lab.css:588 — h3 (15.36px, .cck-card-head h3) in .cck-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/canonical-csp-keyboard-lab.css:936 — .cck-print-brief p resolves to 11.33px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/case-study-readability-lab.css:580 — h3 (15.36px, .csr-card-head h3) in .csr-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/case-study-readability-lab.css:935 — .csr-print-brief p resolves to 11.33px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/case-study-taxonomy-lab.css:896 — h3 (12.67px, .cst-pb-box h3) in .cst-pb-box renders smaller than this ladder's body base (16.00px)
- **B1** site/case-study-taxonomy-lab.css:902 — .cst-pb-box p resolves to 10.67px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/casestudy-jsonld-atom-syndication-lab.css:949 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/cli-mobile-telemetry-lab.css:742 — h4 (14.08px, .cmt-table-wrap h4) in .cmt-table-wrap renders smaller than this ladder's body base (16.00px)
- **B1** site/client-kit.css:891 — .ck-table th resolves to 11.84px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/crawl-canonical-jsonld-lab.css:998 — .ccj-print-brief p resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/cua-dpr-sticky-explorer.html:63 — h3 (14.00px, .hb-head h3) in .hb-head renders smaller than this ladder's body base (15.00px)
- **H4** site/cua-dpr-sticky-explorer.html:99 — h3 (14.00px, .inspect h3) in .inspect renders smaller than this ladder's body base (15.00px)
- **H4** site/cwv-csp-print-hygiene-lab.css:618 — h3 (15.36px, .ccp-card-head h3) in .ccp-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/cwv-csp-print-hygiene-lab.css:925 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/datalist-dialog-time-output-contrast-lab.css:949 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/eval-monitor-studio.css:644 — .ems-table th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/eval-monitor-studio.css:1262 — .ems-tour-trace-dl dt resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/eval-pareto-ci-tiebreak-h3-telemetry-lab.css:950 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/eval-schema-transcript-lab.css:610 — h3 (15.36px, .est-card-head h3) in .est-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/eval-schema-transcript-lab.css:914 — body resolves to 11.33px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/exec-brief-grant-evidence-budget-lab.css:946 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/h3t.css:44 — .h3t-table thead th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/h3t.css:52 — .h3t-table td resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/h3t.css:52 — .h3t-table th resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/hallucination-frontier-lab.css:784 — .hfl-table th resolves to 11.84px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/hallucination-frontier-lab.css:917 — body resolves to 9.87px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/hallucination-frontier-lab.css:1004 — .hfl-panel-head p resolves to 8.67px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/img-policy-budget-canonical-csp-videoobject-lab.css:622 — h3 (15.36px, .ipb-card-head h3) in .ipb-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/img-policy-budget-canonical-csp-videoobject-lab.css:991 — body resolves to 10.67px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/index.html:1286 — .oc-table thead th resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/inference-economics-lab.css:854 — .iel-table th resolves to 11.84px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/jepa-collapse-curve-demo.html:64 — .jcc-table th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **H2** site/jepa-vs-llm-eval-translation-matrix.html:674 — h3 (10.50px) and h4 (10.50px) in .frame-detail share one rung — the step between them is skipped
- **B1** site/jepa-vs-llm-eval-translation-matrix.html:743 — table.metrics th resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/jepa-vs-llm-eval-translation-matrix.html:751 — table.metrics td code resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/jsonld-sitemap-readability-lab.css:610 — h3 (15.36px, .jsr-card-head h3) in .jsr-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/jsonld-sitemap-readability-lab.css:914 — body resolves to 11.33px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/jsonld-social-schema-lab.css:579 — h3 (15.36px, .jss-card-head h3) in .jss-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/jsonld-social-schema-lab.css:932 — .jss-print-brief p resolves to 11.33px, below the 12.00px body floor (house convention, not WCAG)
- **B2** site/judge-drift-kappa-demo.html:22 — .badge resolves to 11.00px, below the 12.00px floor — microcopy is often intentional
- **B1** site/judge-drift-lab.css:806 — .jdl-table th resolves to 11.84px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/judge-drift-rubric-tiebreak-explorer.html:47 — .jdt-heat th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/judge-drift-rubric-tiebreak-explorer.html:55 — .jdt-table th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/kappa-calculator.css:400 — .kc-matrix-entry th resolves to 11.84px, below the 12.00px body floor (house convention, not WCAG)
- **B2** site/landing.css:217 — body.landing-page .eyebrow resolves to 11.50px, below the 12.00px floor — microcopy is often intentional
- **B1** site/landing.css:276 — body.landing-page .proof-ribbon span resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:286 — body.landing-page .hero-signals li resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:290 — body.landing-page .hero-signals b resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:321 — body.landing-page .hud-title resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:330 — body.landing-page .hud-hint resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:345 — body.landing-page .stage-tip .tip-cs resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:356 — body.landing-page .sec-kicker resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:382 — body.landing-page .reel .bar resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:395 — body.landing-page .intro-kicker resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:402 — body.landing-page .intro-badge resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:455 — body.landing-page .intro-ch resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:457 — body.landing-page .intro-ch .intro-ch-t resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **H5** site/landing.css:459 — h2 in body.landing-page .intro-head resolves to 2 distinct sizes (18.00px, 22.00px) in one ladder — the level is forked
- **B1** site/landing.css:471 — body.landing-page .me-kicker resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:481 — body.landing-page .me-slider-label resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:495 — body.landing-page .me-note resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:564 — body.landing-page .bento-num resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:569 — body.landing-page .bento-kicker resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:583 — body.landing-page .chip .ck resolves to 9.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:584 — body.landing-page .chip .cv resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:618 — body.landing-page .fm-count resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:686 — body.landing-page .card .num resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:695 — body.landing-page .card p resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:725 — body.landing-page .compact-table th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:748 — body.landing-page .sys-tag resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:760 — body.landing-page .sys-metrics li resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:776 — body.landing-page .ss-kicker resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:787 — body.landing-page .ss-chip resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:798 — body.landing-page .ss-meta resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:817 — body.landing-page .ht-title resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:822 — body.landing-page .ht-motion-btn resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:829 — body.landing-page .ht-pill resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:840 — body.landing-page .ht-m .k resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:841 — body.landing-page .ht-sr-note resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:850 — body.landing-page .p-k resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:869 — body.landing-page .tldr-kicker resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:872 — body.landing-page .tldr-meta resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:874 — body.landing-page .tldr-card resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:880 — body.landing-page .tldr-eval-bar resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:935 — body.landing-page .ask-note resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:996 — body.landing-page .d-kicker resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1005 — body.landing-page .d-label resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1035 — body.landing-page .d-diagram .dt resolves to 9.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1040 — body.landing-page .ask-kicker resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1071 — body.landing-page .ask-answer .asrc resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1153 — body.landing-page .vp-cs resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1157 — body.landing-page .vp-badge resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1169 — body.landing-page .vp-bl resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1182 — body.landing-page .vp-bv resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1239 — body.landing-page .vp-tag resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1246 — body.landing-page .vp-chart-card figcaption a resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1322 — body.landing-page .pi-src resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1328 — body.landing-page .bento-plain resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1334 — body.landing-page .bento-plain b resolves to 9.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1342 — body.landing-page .d-plain-box strong resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1369 — body.landing-page .explainer-meta .ex-kicker resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1372 — body.landing-page .explainer-meta .ex-spec resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1413 — body.landing-page .avatar-mode-pill resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1426 — body.landing-page .avatar-live-note resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1469 — body.landing-page .rc-tag resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1476 — body.landing-page .rc-meta resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1480 — body.landing-page .rc-links resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1549 — body.landing-page .explainer-meta .ex-chip resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1568 — body.landing-page .vlab-pill resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1585 — body.landing-page .vlab-btn resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1602 — body.landing-page .vlab-ruler-x resolves to 9.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1602 — body.landing-page .vlab-ruler-y resolves to 9.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1616 — body.landing-page .vlab-hit resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1628 — body.landing-page .vlab-slider-lbl resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1631 — body.landing-page .vlab-tok resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1637 — body.landing-page .vlab-verdict resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1643 — body.landing-page .vlab-stage resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1661 — body.landing-page .vlab-jepa-lbl resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1672 — body.landing-page .vlab-k resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1695 — body.landing-page .vlab-hit resolves to 9.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1760 — body.landing-page .nav-links a resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1761 — body.landing-page .btn.nav-ask resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1762 — body.landing-page .btn.nav-hire resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landing.css:1770 — body.landing-page .owner-pending-tag resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/landmark-font-og-print-anchor-governance-lab.css:952 — body resolves to 10.67px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/link-social-css-jsonld-og-inventory-lab.css:949 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/media-font-budget-lab.css:588 — h3 (15.36px, .mfb-card-head h3) in .mfb-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/media-font-budget-lab.css:936 — .mfb-print-brief p resolves to 11.33px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/media-video-qa-lab.css:881 — h4 (15.04px, .mvq-script-card h4) in .mvq-script-card renders smaller than this ladder's body base (16.00px)
- **B1** site/media-video-qa-lab.css:1157 — .mvq-print-brief p resolves to 10.13px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/meta-mcp-firewall-sim.css:125 — .gw-ledger th resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/og-cue-sheet-js-budget-lab.css:993 — .ocj-print-brief p resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/og-jsonld-webvitals-rel-heading-css-lab.css:950 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/oss-rag-cua-h3-showcase-lab.css:949 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/oss-tools-hub.html:76 — .ocm-t thead th resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/oss-tools-hub.html:365 — .rif-ladder th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/oss-tools-hub.html:580 — .jcc-table th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/oss-tools-hub.html:845 — .jdt-heat th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/oss-tools-hub.html:853 — .jdt-table th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/oss-tools-hub.html:1626 — .rifpm-grid th resolves to 11.52px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/ot-span.css:75 — .ot-insp dt resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/ot-span.css:76 — .ot-insp dd resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/picture-svg-srcset-figcaption-a11y-lab.css:949 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/playground.css:122 — .pg-trace-row td:nth-child(2) resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/print-checklist.html:40 — body resolves to 9.60px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/print-viewport-iframe-nav-a11y-lab.css:619 — h3 (15.36px, .pvi-card-head h3) in .pvi-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/print-viewport-iframe-nav-a11y-lab.css:947 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/rag-fuzz-multiturn-demo.html:67 — .rif-ladder th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/rag-fuzz-payload-matrix-explorer.html:41 — .rifpm-grid th resolves to 11.52px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/rag-fuzz-playground.css:44 — .rf-matrix th resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/recruiter-pack.html:69 — body.rp-page .rp-print-brand span resolves to 9.50px, below the 12.00px body floor (house convention, not WCAG)
- **X1** site/recruiter-pack.html:74 — heading level h1 (body.rp-page h1) in body.rp-page under @media other has no resolvable font-size — no level claim made
- **X1** site/recruiter-pack.html:81 — heading level h2 (body.rp-page h2) in body.rp-page under @media other has no resolvable font-size — no level claim made
- **X1** site/recruiter-pack.html:104 — heading level h2 (body.rp-page .rp-print-flagships h2) in body.rp-page .rp-print-flagships under @media other has no resolvable font-size — no level claim made
- **B1** site/recruiter-pack.html:105 — body.rp-page .rp-print-flagships ol resolves to 8.60px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/recruiter-pack.html:107 — body.rp-page .rp-print-flagships code resolves to 7.80px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/recruiter-pack.html:124 — body.rp-page .rp-print-contact resolves to 8.60px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/responsive-srcset-fieldset-lab.css:611 — h3 (15.36px, .rsf-card-head h3) in .rsf-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/responsive-srcset-fieldset-lab.css:915 — body resolves to 11.47px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/semantic-html-csp-lab.css:1134 — .shc-print-box p resolves to 10.40px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/seo-route-budget-observatory.css:1030 — h3 (12.00px, .srb-print-box h3) in .srb-print-box under @media other renders smaller than this ladder's body base (12.67px)
- **B1** site/seo-route-budget-observatory.css:1036 — .srb-print-box p resolves to 10.40px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/static-site-observatory.css:1010 — body resolves to 11.47px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/static-site-observatory.css:1010 — html resolves to 11.47px, below the 12.00px body floor (house convention, not WCAG)
- **B2** site/style.css:91 — .eyebrow resolves to 11.50px, below the 12.00px floor — microcopy is often intentional
- **B2** site/style.css:206 — .sys-card .badge resolves to 11.50px, below the 12.00px floor — microcopy is often intentional
- **B1** site/style.css:242 — .pm-table th resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:286 — .pm-row td.pm-delta::before resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:372 — .star-dl dt resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **H2** site/style.css:386 — h3 (15.50px) and h4 (15.50px) in .skill share one rung — the step between them is skipped
- **B1** site/style.css:391 — th resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/style.css:420 — h3 (14.00px, .pg-pointer h3) in .pg-pointer renders smaller than this ladder's body base (16.00px)
- **H4** site/style.css:566 — h3 (14.50px, .xref-head h3) in .xref-head renders smaller than this ladder's body base (16.00px)
- **B2** site/style.css:626 — body.landing-page .eyebrow resolves to 10.00px, below the 12.00px floor — microcopy is often intentional
- **B1** site/style.css:628 — body.landing-page .lede resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:630 — body.landing-page .tldr-head resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:631 — body.landing-page .tldr-kicker resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:633 — body.landing-page .tldr-card resolves to 10.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:634 — body.landing-page .tldr-card strong resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:635 — body.landing-page .tldr-card .tldr-m resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:636 — body.landing-page .tldr-eval-bar resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:638 — body.landing-page .tldr-eval-bar code resolves to 9.50px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:640 — body.landing-page .audit-cta-copy resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:643 — body.landing-page .stat .l resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/style.css:644 — body.landing-page .tearsheet-print-foot resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
- **H5** site/style.css:689 — h1 under @media other resolves to 2 distinct sizes (22.00px, 24.00px) in one ladder — the level is forked
- **H4** site/style.css:724 — h3 (15.00px, html.js .im-card:not(.im-focus) .im-card-head h3) in html.js .im-card:not(.im-focus) .im-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/style.css:727 — html.js .im-card:not(.im-focus) .im-num-badge resolves to 11.00px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/svg-css-print-a11y-lab.css:1008 — .scp-print-brief p resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/svg-picture-zindex-a11y-lab.css:611 — h3 (15.36px, .spz-card-head h3) in .spz-card-head renders smaller than this ladder's body base (16.00px)
- **B1** site/svg-picture-zindex-a11y-lab.css:915 — body resolves to 11.33px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/svg-table-lang-form-details-canonical-lab.css:946 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/table-wrap-grid-lazy-button-type-lab.css:950 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/video-storyboard-pareto-glossary-lab.css:946 — body resolves to 10.93px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/visual-qa-viewport-lab.css:842 — .vql-table th resolves to 11.84px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/web-governance-eval-lab.css:963 — body resolves to 9.33px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/web-governance-eval-lab.css:963 — html resolves to 9.33px, below the 12.00px body floor (house convention, not WCAG)
- **B1** site/web-governance-eval-lab.css:1074 — .wgl-panel-head p resolves to 7.87px, below the 12.00px body floor (house convention, not WCAG)
- **H4** site/ztb-flame.html:61 — h3 (13.00px, .chart h3) in .chart renders smaller than this ladder's body base (14.00px)
- **B1** site/ztb-flame.html:74 — th resolves to 11.50px, below the 12.00px body floor (house convention, not WCAG)
- **H4** tools/roi_calculator.html:115 — h2 (13.00px, .panel h2) in .panel renders smaller than this ladder's body base (16.00px)
- **H4** tools/roi_calculator.html:142 — h3 (13.00px, .side h3) in .side renders smaller than this ladder's body base (16.00px)
- **B1** tools/roi_calculator.html:155 — table.spec th resolves to 10.00px, below the 12.00px body floor (house convention, not WCAG)
