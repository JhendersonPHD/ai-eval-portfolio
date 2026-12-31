# SVG deferred-source parity (l3-portfolio/svg-deferred-src-parity/v1)

roots: `site` · tolerance `0.02` · findings 12 (0 error / 12 advisory)

## Census

| metric | n |
|---|---|
| consumed_attrs | 2 |
| css_rules_applied | 7791 |
| css_rules_skipped | 5976 |
| deferred_refs | 12 |
| pages | 146 |
| placeholders_checked | 12 |
| resolved_refs | 12 |
| scripts | 156 |
| stylesheets | 83 |
| svg_files | 16 |
| svg_swap_sites | 12 |
| swap_sites | 5 |
| targets_asset | 12 |
| targets_fixed | 0 |
| targets_parent | 0 |
| unenumerable_swap_sites | 0 |
| unresolved_refs | 0 |

## Findings by law

| law | code | severity | n |
|---|---|---|---|
| D1 | `deferred_ref_unresolved` | error | 0 |
| D2 | `deferred_box_letterbox` | error | 0 |
| D3 | `placeholder_box_mismatch` | advisory | 11 |
| D4 | `deferred_asset_no_ratio` | error | 0 |
| D5 | `swap_asset_no_intrinsic_size` | error | 0 |
| A1 | `literal_name_fallback` | advisory | 1 |
| A2 | `swap_box_parent_driven` | advisory | 0 |
| A3 | `deferred_never_swapped` | advisory | 0 |
| A4 | `swap_source_unenumerable` | advisory | 0 |

## Findings

| law | severity | file:line | target | detail |
|---|---|---|---|---|
| D3 `placeholder_box_mismatch` | advisory | `index.html:833` | `media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg` | placeholder src of `#vp-lb-img` reserves ratio 1.7273 (width/height); the swapped asset is 2.5000 — 30.9% off, and the box is not fixed by CSS, so the stage reflows on every chart switch |
| D3 `placeholder_box_mismatch` | advisory | `index.html:840` | `media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg` | placeholder src of `#vp-lb-img` reserves ratio 1.7273 (width/height); the swapped asset is 2.2750 — 24.1% off, and the box is not fixed by CSS, so the stage reflows on every chart switch |
| D3 `placeholder_box_mismatch` | advisory | `index.html:847` | `media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg` | placeholder src of `#vp-lb-img` reserves ratio 1.7273 (width/height); the swapped asset is 1.8159 — 4.9% off, and the box is not fixed by CSS, so the stage reflows on every chart switch |
| D3 `placeholder_box_mismatch` | advisory | `index.html:854` | `media/charts/jepa-world-model-eval/chart_jepa_vs_recon.svg` | placeholder src of `#vp-lb-img` reserves ratio 1.7273 (width/height); the swapped asset is 1.4634 — 18.0% off, and the box is not fixed by CSS, so the stage reflows on every chart switch |
| D3 `placeholder_box_mismatch` | advisory | `index.html:861` | `media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.svg` | placeholder src of `#vp-lb-img` reserves ratio 1.7273 (width/height); the swapped asset is 1.6000 — 8.0% off, and the box is not fixed by CSS, so the stage reflows on every chart switch |
| D3 `placeholder_box_mismatch` | advisory | `index.html:868` | `media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.svg` | placeholder src of `#vp-lb-img` reserves ratio 1.7273 (width/height); the swapped asset is 1.8000 — 4.0% off, and the box is not fixed by CSS, so the stage reflows on every chart switch |
| D3 `placeholder_box_mismatch` | advisory | `index.html:875` | `media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.svg` | placeholder src of `#vp-lb-img` reserves ratio 1.7273 (width/height); the swapped asset is 2.4446 — 29.3% off, and the box is not fixed by CSS, so the stage reflows on every chart switch |
| D3 `placeholder_box_mismatch` | advisory | `index.html:882` | `media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.svg` | placeholder src of `#vp-lb-img` reserves ratio 1.7273 (width/height); the swapped asset is 2.4446 — 29.3% off, and the box is not fixed by CSS, so the stage reflows on every chart switch |
| D3 `placeholder_box_mismatch` | advisory | `index.html:896` | `media/charts/guardrail-injection-precision-recall/roc_pr_chart.svg` | placeholder src of `#vp-lb-img` reserves ratio 1.7273 (width/height); the swapped asset is 2.3913 — 27.8% off, and the box is not fixed by CSS, so the stage reflows on every chart switch |
| D3 `placeholder_box_mismatch` | advisory | `index.html:903` | `media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg` | placeholder src of `#vp-lb-img` reserves ratio 1.7273 (width/height); the swapped asset is 1.4878 — 16.1% off, and the box is not fixed by CSS, so the stage reflows on every chart switch |
| D3 `placeholder_box_mismatch` | advisory | `index.html:910` | `media/charts/citation-entailment-pareto/citation_pareto_chart.svg` | placeholder src of `#vp-lb-img` reserves ratio 1.7273 (width/height); the swapped asset is 2.4167 — 28.5% off, and the box is not fixed by CSS, so the stage reflows on every chart switch |
| A1 `literal_name_fallback` | advisory | `landing.js:869` | `data-vp-title` | `data-vp-title` falls back to the literal 'Telemetry chart': a generic name announced for a data chart when the attribute is missing |
