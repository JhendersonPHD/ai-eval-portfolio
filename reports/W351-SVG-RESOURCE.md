# svg_resource_intrinsic_size_cli — standalone-SVG resource sizing (W351)

schema `l3-portfolio/svg-resource-intrinsic-size/v1` v1.0.0  |  tol **0.02**, strict **False**

- files: HTML **307**, CSS **83**, SVG **78** (27 referenced); refs by context: img **26**, object **0**, embed **0**, CSS **0**, favicon **146**, unresolved **4**
- asset declarations: viewBox **78**, absolute size **43**, title **72**
- **errors 11**, advisories **12** → rc **1**

| law | code | severity | count |
|---|---|---|---|
| R1 | `undefined_intrinsic_size` | error | 12 |
| R2 | `img_box_ratio_conflict` | error | 11 |
| R3 | `dead_promise_in_static_ctx` | error | 0 |
| R4 | `nameless_resource` | error | 0 |
| R5 | `css_bg_no_ratio` | advisory | 0 |

| law | sev | context | page:line | target | detail |
|---|---|---|---|---|---|
| R1 | advi | img | case-study-md-html/case-study-27-jepa-world-model-latent-prediction-eval.html:32 | jepa-world-model-eval/chart_jepa_vs_recon.svg | img reserves no box and jepa-world-model-eval/chart_jepa_vs_recon.svg has ratio only (viewBox 864x590.4, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R1 | advi | img | case-study-md-html/case-study-27-jepa-world-model-latent-prediction-eval.html:40 | jepa-world-model-eval/chart_occlusion_and_flops.svg | img reserves no box and jepa-world-model-eval/chart_occlusion_and_flops.svg has ratio only (viewBox 806.4x302.4, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R1 | advi | img | case-study-md-html/case-study-28-test-time-compute-verifier-eval.html:32 | test-time-compute-eval/chart_ttc_scaling.svg | img reserves no box and test-time-compute-eval/chart_ttc_scaling.svg has ratio only (viewBox 892.8x604.8, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R1 | advi | img | case-study-md-html/case-study-28-test-time-compute-verifier-eval.html:36 | test-time-compute-eval/chart_verifier_economics.svg | img reserves no box and test-time-compute-eval/chart_verifier_economics.svg has ratio only (viewBox 835.2x331.2, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R1 | advi | img | case-study-md-html/case-study-30-coding-rl-verifiable-rewards-eval.html:41 | coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg | img reserves no box and coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg has ratio only (viewBox 936x374.4, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R1 | advi | img | case-study-md-html/case-study-30-coding-rl-verifiable-rewards-eval.html:55 | coding-rl-eval/charts/mutation_kill_map_heatmap.svg | img reserves no box and coding-rl-eval/charts/mutation_kill_map_heatmap.svg has ratio only (viewBox 975.909x428.972, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R1 | advi | img | case-study-md-html/case-study-33-guardrail-injection-precision-recall.html:30 | guardrail-injection-precision-recall/roc_pr_chart.svg | img reserves no box and guardrail-injection-precision-recall/roc_pr_chart.svg has ratio only (viewBox 792x331.2, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R1 | advi | img | case-study-md-html/case-study-34-citation-entailment-pareto.html:31 | citation-entailment-pareto/citation_pareto_chart.svg | img reserves no box and citation-entailment-pareto/citation_pareto_chart.svg has ratio only (viewBox 835.2x345.6, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R1 | advi | img | case-study-md-html/case-study-35-adversarial-guardrail-rag-eval.html:20 | adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | img reserves no box and adversarial-guardrail-rag-eval/guardrail_rag_summary.svg has ratio only (viewBox 878.4x590.4, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R1 | advi | img | case-study-md-html/case-study-36-test-time-compute-memory-eval.html:26 | test-time-compute-memory-eval/charts/ttc_pareto_frontier.svg | img reserves no box and test-time-compute-memory-eval/charts/ttc_pareto_frontier.svg has ratio only (viewBox 943.694x386.029, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R1 | advi | img | case-study-md-html/case-study-36-test-time-compute-memory-eval.html:31 | test-time-compute-memory-eval/charts/ttc_domain_breakdown.svg | img reserves no box and test-time-compute-memory-eval/charts/ttc_domain_breakdown.svg has ratio only (viewBox 972.966x363.997, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R1 | advi | img | case-study-md-html/case-study-36-test-time-compute-memory-eval.html:35 | test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.svg | img reserves no box and test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.svg has ratio only (viewBox 943.694x386.029, no absolute attrs): intrinsic sizing is engine-divergent (W3C Intrinsic Sizing) |
| R2 | erro | img | index.html:834 | media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg | img box ratio 1.727 vs file ratio 2.500 — off by 30.9%: image mode letterboxed (meet: dead-space bars around art) |
| R2 | erro | img | index.html:841 | media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg | img box ratio 1.727 vs file ratio 2.275 — off by 24.1%: image mode letterboxed (meet: dead-space bars around art) |
| R2 | erro | img | index.html:848 | media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg | img box ratio 1.727 vs file ratio 1.816 — off by 4.9%: image mode letterboxed (meet: dead-space bars around art) |
| R2 | erro | img | index.html:855 | media/charts/jepa-world-model-eval/chart_jepa_vs_recon.svg | img box ratio 1.727 vs file ratio 1.463 — off by 15.3%: image mode letterboxed (meet: dead-space bars around art) |
| R2 | erro | img | index.html:862 | media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.svg | img box ratio 1.727 vs file ratio 1.600 — off by 7.4%: image mode letterboxed (meet: dead-space bars around art) |
| R2 | erro | img | index.html:869 | media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.svg | img box ratio 1.727 vs file ratio 1.800 — off by 4.0%: image mode letterboxed (meet: dead-space bars around art) |
| R2 | erro | img | index.html:876 | media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.svg | img box ratio 1.727 vs file ratio 2.445 — off by 29.3%: image mode letterboxed (meet: dead-space bars around art) |
| R2 | erro | img | index.html:883 | media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.svg | img box ratio 1.727 vs file ratio 2.445 — off by 29.3%: image mode letterboxed (meet: dead-space bars around art) |
| R2 | erro | img | index.html:897 | media/charts/guardrail-injection-precision-recall/roc_pr_chart.svg | img box ratio 1.727 vs file ratio 2.391 — off by 27.8%: image mode letterboxed (meet: dead-space bars around art) |
| R2 | erro | img | index.html:904 | media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | img box ratio 1.727 vs file ratio 1.488 — off by 13.9%: image mode letterboxed (meet: dead-space bars around art) |
| R2 | erro | img | index.html:911 | media/charts/citation-entailment-pareto/citation_pareto_chart.svg | img box ratio 1.727 vs file ratio 2.417 — off by 28.5%: image mode letterboxed (meet: dead-space bars around art) |

Laws: R1 undefined_intrinsic_size (img/object/embed with no reserved box on a file with no absolute size — error when no ratio either), R2 img_box_ratio_conflict, R3 dead_promise_in_static_ctx (script/a/foreignObject/external refs in secure-static image mode), R4 nameless_resource (no title inside AND no alt decision outside), R5 css_bg_no_ratio. Counted-not-gated: viewBox presence (W103), dangling refs (W481), inline <svg> (W339/W213).
