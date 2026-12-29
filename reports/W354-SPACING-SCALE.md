# CSS spacing-scale audit

Schema `l3-portfolio/spacing-scale-audit/v1` · tool spacing_scale_audit_cli 1.0.0 · deterministic (no clock).

Grid **4.0px** · root 16.0px · tol ±1.0px · outlier 8.0px · magic-count 3

**124 files · 4295 errors · 255 advisories** · by_law `{"A1": 0, "A2": 1, "A3": 14, "A4": 0, "A5": 0, "A6": 240, "E1": 4295, "E2": 0}`

## Files

| file | slots | on-grid | contextual/unresolved | worst dist |
| --- | --- | --- | --- | --- |
| `site/a11y-landmark-motion-lab.css` | 184 | 120 | 0/63 | 2.0 |
| `site/agent-safety-lab.css` | 124 | 79 | 0/44 | 2.0 |
| `site/agent-trajectory-lab.css` | 167 | 117 | 0/48 | 2.0 |
| `site/agent-zombie-trace-walkthrough.html` | 71 | 56 | 0/14 | 2.0 |
| `site/agent-zombie-trace-waterfall-demo.html` | 103 | 68 | 0/32 | 2.0 |
| `site/architecture-map.html` | 90 | 59 | 0/29 | 2.0 |
| `site/asset-budget-citation-lab.css` | 174 | 116 | 0/57 | 2.0 |
| `site/audit-sample-deliverable.html` | 132 | 81 | 0/51 | 2.0 |
| `site/audit-scope-estimator.html` | 129 | 90 | 0/38 | 2.0 |
| `site/audit-sow.html` | 194 | 122 | 0/72 | 2.0 |
| `site/audit-sprint.html` | 55 | 40 | 0/15 | 2.0 |
| `site/audit.html` | 86 | 43 | 0/42 | 2.0 |
| `site/azt-card.css` | 32 | 14 | 0/18 | 2.0 |
| `site/benchmark-playgrounds.css` | 124 | 76 | 0/47 | 2.0 |
| `site/benchmark-promptdiff-telemetry-lab.css` | 144 | 108 | 0/35 | 2.0 |
| `site/benchmark-repro-oss-lab.css` | 146 | 106 | 0/39 | 2.0 |
| `site/benchmark-seed-delta-h3-lra-pacing-lab.css` | 145 | 111 | 0/33 | 2.0 |
| `site/calibration-pareto-lab.css` | 161 | 113 | 0/47 | 2.0 |
| `site/calibration-pareto-safety-eval-lab.css` | 146 | 106 | 0/39 | 2.0 |
| `site/canonical-csp-keyboard-lab.css` | 138 | 87 | 0/50 | 2.0 |
| `site/case-study-readability-lab.css` | 140 | 91 | 0/47 | 2.0 |
| `site/case-study-taxonomy-lab.css` | 183 | 111 | 0/71 | 2.0 |
| `site/casestudy-jsonld-atom-syndication-lab.css` | 144 | 108 | 0/35 | 2.0 |
| `site/cli-mobile-telemetry-lab.css` | 141 | 89 | 0/51 | 2.0 |
| `site/client-kit.css` | 220 | 128 | 0/88 | 2.0 |
| `site/crawl-canonical-jsonld-lab.css` | 142 | 92 | 0/49 | 2.0 |
| `site/csr-tier.css` | 43 | 27 | 0/16 | 2.0 |
| `site/cua-dpr-sticky-explorer.html` | 131 | 98 | 0/32 | 2.0 |
| `site/cua-grounding-lab.css` | 141 | 95 | 0/45 | 2.0 |
| `site/cua-ruler-bench-walkthrough.html` | 58 | 47 | 0/10 | 2.0 |
| `site/cwv-csp-print-hygiene-lab.css` | 146 | 106 | 0/39 | 2.0 |
| `site/datalist-dialog-time-output-contrast-lab.css` | 145 | 109 | 0/35 | 2.0 |
| `site/dom-action-replay-validator.html` | 25 | 19 | 0/6 | 2.0 |
| `site/edb.css` | 73 | 54 | 0/18 | 2.0 |
| `site/eval-cost-estimator.html` | 60 | 46 | 0/13 | 2.0 |
| `site/eval-monitor-studio.css` | 215 | 132 | 0/81 | 2.0 |
| `site/eval-pareto-ci-tiebreak-h3-telemetry-lab.css` | 145 | 109 | 0/35 | 2.0 |
| `site/eval-reliability-lab.css` | 142 | 95 | 0/46 | 2.0 |
| `site/eval-schema-transcript-lab.css` | 146 | 106 | 0/39 | 2.0 |
| `site/eval-tier-cards.html` | 63 | 41 | 0/21 | 2.0 |
| `site/exec-brief-grant-evidence-budget-lab.css` | 144 | 108 | 0/35 | 2.0 |
| `site/gf-atk.css` | 53 | 36 | 0/17 | 2.0 |
| `site/grounding-overlay-lab.css` | 143 | 92 | 0/50 | 2.0 |
| `site/grounding-pareto-frontier.html` | 23 | 16 | 0/6 | 2.0 |
| `site/h3-clip-showcase.css` | 91 | 64 | 0/25 | 2.0 |
| `site/h3-seam-lipsync-explorer.html` | 35 | 22 | 0/13 | 2.0 |
| `site/h3-social-gallery.html` | 46 | 29 | 0/16 | 2.0 |
| `site/h3-video-eval-walkthrough.html` | 58 | 47 | 0/10 | 2.0 |
| `site/h3t.css` | 53 | 37 | 0/16 | 2.0 |
| `site/hallucination-frontier-lab.css` | 187 | 125 | 0/60 | 2.0 |
| `site/hglt.css` | 46 | 34 | 0/12 | 2.0 |
| `site/hook12.css` | 10 | 9 | 0/1 | 2.0 |
| `site/img-policy-budget-canonical-csp-videoobject-lab.css` | 145 | 111 | 0/33 | 2.0 |
| `site/index.html` | 10 | 7 | 0/3 | 2.0 |
| `site/inference-economics-lab.css` | 147 | 88 | 0/58 | 2.0 |
| `site/jdc-card.css` | 30 | 22 | 0/8 | 2.0 |
| `site/jepa-collapse-curve-demo.html` | 53 | 30 | 0/22 | 2.0 |
| `site/jepa-occlusion-probe-walkthrough.html` | 69 | 55 | 0/13 | 2.0 |
| `site/jepa-vs-llm-eval-translation-matrix.html` | 129 | 82 | 0/44 | 2.0 |
| `site/joc.css` | 30 | 19 | 0/11 | 2.0 |
| `site/jsonld-sitemap-readability-lab.css` | 146 | 106 | 0/39 | 2.0 |
| `site/jsonld-social-schema-lab.css` | 140 | 91 | 0/47 | 2.0 |
| `site/judge-drift-check-walkthrough.html` | 69 | 55 | 0/13 | 2.0 |
| `site/judge-drift-kappa-demo.html` | 50 | 35 | 0/14 | 2.0 |
| `site/judge-drift-lab.css` | 132 | 79 | 0/52 | 2.0 |
| `site/judge-drift-rubric-tiebreak-explorer.html` | 41 | 24 | 0/16 | 2.0 |
| `site/kappa-calculator.css` | 127 | 89 | 0/37 | 2.0 |
| `site/kv-slo-cliff-explorer.html` | 44 | 27 | 0/16 | 2.0 |
| `site/kv-slo-cliff.css` | 48 | 37 | 0/11 | 2.0 |
| `site/kv-slo-envelope-demo.html` | 45 | 29 | 0/15 | 2.0 |
| `site/kv-slo-sim.css` | 80 | 55 | 0/24 | 2.0 |
| `site/kvsb-card.css` | 35 | 19 | 0/16 | 2.0 |
| `site/landing.css` | 769 | 565 | 0/190 | 2.0 |
| `site/landmark-font-og-print-anchor-governance-lab.css` | 145 | 111 | 0/33 | 2.0 |
| `site/link-social-css-jsonld-og-inventory-lab.css` | 145 | 109 | 0/35 | 2.0 |
| `site/live-3toad-moe-kv-slo.html` | 17 | 11 | 0/6 | 2.0 |
| `site/maf-gates.css` | 67 | 46 | 0/20 | 1.92 |
| `site/mcp-firewall-scan-walkthrough.html` | 72 | 57 | 0/14 | 2.0 |
| `site/media-font-budget-lab.css` | 138 | 89 | 0/48 | 2.0 |
| `site/media-video-qa-lab.css` | 182 | 118 | 0/63 | 2.0 |
| `site/meta-mcp-firewall-hook.css` | 9 | 5 | 0/4 | 1.6 |
| `site/meta-mcp-firewall-sim.css` | 85 | 59 | 0/25 | 2.0 |
| `site/mobile-cls-weight-a11y-lab.css` | 141 | 95 | 0/44 | 2.0 |
| `site/og-cue-sheet-js-budget-lab.css` | 150 | 104 | 0/45 | 2.0 |
| `site/og-jsonld-webvitals-rel-heading-css-lab.css` | 145 | 109 | 0/35 | 2.0 |
| `site/oss-rag-cua-h3-showcase-lab.css` | 145 | 109 | 0/35 | 2.0 |
| `site/oss-suite-launcher.css` | 52 | 42 | 0/10 | 2.0 |
| `site/oss-tools-hub.html` | 328 | 200 | 0/122 | 2.0 |
| `site/ot-span.css` | 99 | 69 | 0/30 | 2.0 |
| `site/otel-genai-trace-silent-zombie.html` | 17 | 11 | 0/6 | 2.0 |
| `site/phd-grant-eval-crosswalk.html` | 57 | 38 | 0/18 | 2.0 |
| `site/picture-svg-srcset-figcaption-a11y-lab.css` | 145 | 109 | 0/35 | 2.0 |
| `site/playground.css` | 134 | 94 | 0/38 | 2.0 |
| `site/print-checklist.html` | 51 | 34 | 0/16 | 2.0 |
| `site/print-viewport-iframe-nav-a11y-lab.css` | 146 | 106 | 0/39 | 2.0 |
| `site/publication-impact-timeline.html` | 56 | 35 | 0/20 | 2.0 |
| `site/rag-attack-matrix.html` | 35 | 27 | 0/7 | 2.0 |
| `site/rag-fuzz-multiturn-demo.html` | 60 | 37 | 0/22 | 2.0 |
| `site/rag-fuzz-payload-matrix-explorer.html` | 36 | 21 | 0/14 | 2.0 |
| `site/rag-fuzz-playground.css` | 85 | 57 | 0/27 | 2.0 |
| `site/rag-grounding-lab.css` | 140 | 89 | 0/50 | 2.0 |
| `site/rag-injection-fuzz-walkthrough.html` | 69 | 56 | 0/12 | 2.0 |
| `site/recruiter-pack.html` | 128 | 66 | 0/62 | 2.0 |
| `site/release-gate-sim.css` | 154 | 106 | 0/47 | 2.0 |
| `site/responsive-srcset-fieldset-lab.css` | 146 | 106 | 0/39 | 2.0 |
| `site/security-redaction-lab.css` | 141 | 95 | 0/45 | 2.0 |
| `site/semantic-html-csp-lab.css` | 183 | 117 | 0/64 | 2.0 |
| `site/seo-route-budget-observatory.css` | 167 | 109 | 0/57 | 2.0 |
| `site/site-search.css` | 67 | 45 | 0/22 | 2.0 |
| `site/static-site-observatory.css` | 177 | 119 | 0/56 | 2.0 |
| `site/style.css` | 1004 | 690 | 0/305 | 2.0 |
| `site/svg-css-print-a11y-lab.css` | 155 | 107 | 0/47 | 2.0 |
| `site/svg-picture-zindex-a11y-lab.css` | 146 | 106 | 0/39 | 2.0 |
| `site/svg-table-lang-form-details-canonical-lab.css` | 144 | 108 | 0/35 | 2.0 |
| `site/table-wrap-grid-lazy-button-type-lab.css` | 145 | 109 | 0/35 | 2.0 |
| `site/tradeoff-calculator.html` | 43 | 27 | 0/16 | 2.0 |
| `site/video-og-link-aspect-lab.css` | 138 | 93 | 0/44 | 2.0 |
| `site/video-storyboard-pareto-glossary-lab.css` | 144 | 108 | 0/35 | 2.0 |
| `site/videos-hub.css` | 125 | 84 | 0/39 | 2.0 |
| `site/viewport-hitbox-margin-card.html` | 21 | 17 | 0/4 | 2.0 |
| `site/visual-qa-viewport-lab.css` | 132 | 84 | 0/47 | 2.0 |
| `site/web-governance-eval-lab.css` | 191 | 132 | 0/57 | 2.0 |
| `site/ztb-flame.html` | 66 | 48 | 0/17 | 2.0 |
| `site/ztb.css` | 51 | 33 | 0/17 | 2.0 |

## Findings

- **A2** `token --s-card-border-w` — token_off_grid — a spacing-named custom property is off grid · `{"dist": 2.0, "grid": 4.0, "nearest_step": 0.0, "px": 2.0, "value": "2px"}`
- **A3** `site/a11y-landmark-motion-lab.css:128 padding` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/a11y-landmark-motion-lab.css:204 margin", "site/a11y-landmark-motion-lab.css:246 padding", "site/a11y-landmark-motion-lab.css:267 padding"], "count": 1257, "grid": 4.0, "px": 14.0}`
- **A3** `site/a11y-landmark-motion-lab.css:191 padding` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/agent-trajectory-lab.css:180 padding", "site/agent-trajectory-lab.css:180 padding", "site/audit-sample-deliverable.html:45 margin"], "count": 70, "grid": 4.0, "px": 26.0}`
- **A3** `site/a11y-landmark-motion-lab.css:235 margin` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/a11y-landmark-motion-lab.css:334 padding", "site/agent-safety-lab.css:162 margin-bottom", "site/agent-trajectory-lab.css:181 margin-bottom"], "count": 146, "grid": 4.0, "px": 22.0}`
- **A3** `site/a11y-landmark-motion-lab.css:323 margin` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/a11y-landmark-motion-lab.css:593 gap", "site/agent-safety-lab.css:221 margin-top", "site/agent-safety-lab.css:240 gap"], "count": 238, "grid": 4.0, "px": 2.0}`
- **A3** `site/a11y-landmark-motion-lab.css:349 margin` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/a11y-landmark-motion-lab.css:525 padding", "site/a11y-landmark-motion-lab.css:657 margin", "site/a11y-landmark-motion-lab.css:827 margin"], "count": 802, "grid": 4.0, "px": 6.0}`
- **A3** `site/a11y-landmark-motion-lab.css:930 padding-top` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/a11y-landmark-motion-lab.css:1002 padding", "site/agent-safety-lab.css:226 margin", "site/agent-safety-lab.css:304 margin-bottom"], "count": 319, "grid": 4.0, "px": 18.0}`
- **A3** `site/a11y-landmark-motion-lab.css:94 padding` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/a11y-landmark-motion-lab.css:168 gap", "site/a11y-landmark-motion-lab.css:195 margin", "site/a11y-landmark-motion-lab.css:276 gap"], "count": 1363, "grid": 4.0, "px": 10.0}`
- **A3** `site/asset-budget-citation-lab.css:186 padding` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/audit-sample-deliverable.html:2 padding", "site/audit-sprint.html:3 padding", "site/canonical-csp-keyboard-lab.css:173 padding"], "count": 20, "grid": 4.0, "px": 34.0}`
- **A3** `site/benchmark-promptdiff-telemetry-lab.css:844 padding` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/benchmark-seed-delta-h3-lra-pacing-lab.css:891 padding", "site/calibration-pareto-safety-eval-lab.css:848 padding", "site/case-study-taxonomy-lab.css:918 padding"], "count": 22, "grid": 4.0, "px": 2.5}`
- **A3** `site/eval-tier-cards.html:21 margin` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/jepa-vs-llm-eval-translation-matrix.html:240 padding", "site/landing.css:1039 padding", "site/oss-suite-launcher.css:3 margin"], "count": 7, "grid": 4.0, "px": 30.0}`
- **A3** `site/kv-slo-envelope-demo.html:44 margin` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/maf-gates.css:13 gap", "site/maf-gates.css:18 gap", "site/maf-gates.css:24 margin"], "count": 10, "grid": 4.0, "px": 6.4}`
- **A3** `site/kv-slo-envelope-demo.html:5 margin` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/kv-slo-envelope-demo.html:6 padding", "site/kv-slo-envelope-demo.html:10 padding", "site/kv-slo-envelope-demo.html:14 margin"], "count": 10, "grid": 4.0, "px": 9.6}`
- **A3** `site/kv-slo-envelope-demo.html:5 margin` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/kv-slo-envelope-demo.html:46 margin-top", "site/print-checklist.html:4 margin-top"], "count": 3, "grid": 4.0, "px": 25.6}`
- **A3** `site/kv-slo-sim.css:28 padding` — magic_cluster — an off-grid literal repeats across the stylesheet set · `{"also": ["site/maf-gates.css:8 margin", "site/maf-gates.css:14 padding", "site/maf-gates.css:71 gap"], "count": 5, "grid": 4.0, "px": 5.6}`
- **A6** `site/a11y-landmark-motion-lab.css:1033 margin` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "0.45in", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1061 padding` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "8pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1063 margin-bottom` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "8pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1076 margin` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "2pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1076 margin` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "4pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1096 gap` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "6pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1097 margin` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "8pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1102 padding` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "5pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1102 padding` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "6pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1118 margin` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "10pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1118 margin` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "4pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1121 padding-bottom` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "2pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1130 margin-bottom` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "6pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1137 padding` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "2.8pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1137 padding` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "4pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1158 margin-top` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "8pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/a11y-landmark-motion-lab.css:1159 padding-top` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "4pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/agent-trajectory-lab.css:886 margin` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "0.25in", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/asset-budget-citation-lab.css:1023 margin` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "1.2cm", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/asset-budget-citation-lab.css:1054 padding` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "8pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/asset-budget-citation-lab.css:1056 margin-bottom` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "8pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/asset-budget-citation-lab.css:1061 margin-bottom` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "3pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/asset-budget-citation-lab.css:1068 margin-bottom` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "4pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/asset-budget-citation-lab.css:1094 gap` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "8pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- **A6** `site/asset-budget-citation-lab.css:1095 margin-bottom` — unresolved — a value this tool cannot measure; no compliance claimed · `{"kind": "unresolved", "paint": "8pt", "reason": "var()/calc()/unit this tool cannot measure; no compliance claimed"}`
- … 4510 more (totals unchanged)

## Sources

- https://atlassian.design/foundations/spacing
- https://tailwindcss.com/docs/width
- https://www.w3.org/TR/css-values-4/
