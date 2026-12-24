# Icon / manifest parity audit

- schema: `l3-portfolio/icon-manifest-parity/v1`
- root: `site`
- pages: 89 | manifests: 0 | manifest icons: 0
- errors: 0 | advisories: 25

| code | law | page | ref | detail |
|---|---|---|---|---|
| A1 | no_apple_touch_icon | `<site>` | `` | no apple-touch-icon in 89 pages |
| A2 | no_manifest_link | `<site>` | `` | no <link rel=manifest> in 89 pages |
| A5 | icon_set_mismatch | `agent-zombie-trace-waterfall-demo.html` | `` | 23/89 pages use a different icon set; missing [('icon', 'favicon.svg')] |
| A5 | icon_set_mismatch | `cua-dpr-sticky-explorer.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `dom-action-replay-validator.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `eval-tier-cards.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `grounding-pareto-frontier.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `h3-clip-showcase.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `h3-seam-lipsync-explorer.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `h3-social-gallery.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `jepa-collapse-curve-demo.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `jepa-vs-llm-eval-translation-matrix.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `judge-drift-kappa-demo.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `judge-drift-rubric-tiebreak-explorer.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `kv-slo-cliff-explorer.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `kv-slo-envelope-demo.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `oss-tools/rag-injection-fuzz/rag-attack-matrix.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `oss-tools/status.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `page.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `phd-grant-eval-crosswalk.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `print-checklist.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `publication-impact-timeline.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `rag-fuzz-payload-matrix-explorer.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `viewport-hitbox-margin-card.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |
| A5 | icon_set_mismatch | `ztb-flame.html` | `` | same minority icon set as agent-zombie-trace-waterfall-demo.html |

## Icon sets

- 66 page(s): icon=favicon.svg
- 23 page(s): (none)
