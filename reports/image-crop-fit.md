# Image aspect-ratio & crop audit

- schema: `l3-portfolio/image-crop-fit/v1`
- root: `site` · glob `*.html`
- viewport: 1280px · max crop 20.0% · tolerance 0.01
- pages 54 · images judged 39 · skipped 0
- findings 6 {'C3': 6} · advisories 17 {'A3': 12, 'A1': 5}

## Findings

| law | page | src | box | intrinsic | note |
|---|---|---|---|---|---|
| C3 | index.html | `media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg` | 1.7273 | 2.5027 | 30.98% of the box left empty |
| C3 | index.html | `media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg` | 1.7273 | 2.278 | 24.18% of the box left empty |
| C3 | index.html | `media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.sv…` | 1.7273 | 2.443 | 29.3% of the box left empty |
| C3 | index.html | `media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_r…` | 1.7273 | 2.443 | 29.3% of the box left empty |
| C3 | index.html | `media/charts/guardrail-injection-precision-recall/roc_pr_chart.svg` | 1.7273 | 2.3927 | 27.81% of the box left empty |
| C3 | index.html | `media/charts/citation-entailment-pareto/citation_pareto_chart.svg` | 1.7273 | 2.4203 | 28.63% of the box left empty |

## Advisories

| law | page | src | box | intrinsic | note |
|---|---|---|---|---|---|
| A3 | index.html | `media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |
| A3 | index.html | `media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |
| A3 | index.html | `media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |
| A1 | index.html | `media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg` | 1.7273 | 1.8173 | 4.95% of box empty |
| A3 | index.html | `media/charts/jepa-world-model-eval/chart_jepa_vs_recon.svg` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |
| A1 | index.html | `media/charts/jepa-world-model-eval/chart_jepa_vs_recon.svg` | 1.7273 | 1.4644 | 15.22% of box empty |
| A3 | index.html | `media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.svg` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |
| A1 | index.html | `media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.svg` | 1.7273 | 1.6 | 7.37% of box empty |
| A3 | index.html | `media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.svg` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |
| A1 | index.html | `media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.svg` | 1.7273 | 1.8 | 4.04% of box empty |
| A3 | index.html | `media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.sv…` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |
| A3 | index.html | `media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_r…` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |
| A3 | index.html | `media/charts/otel-genai-trace-eval/charts/chart_stall_detector.svg` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |
| A3 | index.html | `media/charts/guardrail-injection-precision-recall/roc_pr_chart.svg` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |
| A3 | index.html | `media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |
| A1 | index.html | `media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg` | 1.7273 | 1.4881 | 13.84% of box empty |
| A3 | index.html | `media/charts/citation-entailment-pareto/citation_pareto_chart.svg` | None | None | width/height attributes overridden by CSS on both axes; the UA aspect-ratio reservation is defeated |

## Images

| page | src | intrinsic | box | source | fit | drift |
|---|---|---|---|---|---|---|
| adversarial-guardrail-rag-eval.html | `media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.png` | 1952x1312 | 1.4878 | width_height_attributes | fill(default) | 0.0 |
| adversarial-prompt-multimodal-injection-guardrail-precision-recall.html | `media/charts/guardrail-injection-precision-recall/roc_pr_chart.png` | 1760x736 | 2.3913 | width_height_attributes | fill(default) | 0.0 |
| citation-entailment-pareto.html | `media/charts/citation-entailment-pareto/citation_pareto_chart.png` | 1856x768 | 2.4167 | width_height_attributes | fill(default) | 0.0 |
| coding-rl-verifiable-rewards-eval.html | `media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.png` | 1820x728 | 2.5 | width_height_attributes | fill(default) | 0.0 |
| coding-rl-verifiable-rewards-eval.html | `media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.png` | 1899x834 | 2.277 | width_height_attributes | fill(default) | 0.0 |
| index.html | `media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg` | 936x374 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.3098 |
| index.html | `media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg` | 975x428 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.2418 |
| index.html | `media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg` | 1074x591 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.0495 |
| index.html | `media/charts/jepa-world-model-eval/chart_jepa_vs_recon.svg` | 864x590 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.1795 |
| index.html | `media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.svg` | 576x360 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.0795 |
| index.html | `media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.svg` | 648x360 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.0404 |
| index.html | `media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.sv…` | 943x386 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.293 |
| index.html | `media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_r…` | 943x386 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.293 |
| index.html | `media/charts/otel-genai-trace-eval/charts/chart_stall_detector.svg` | 518x302 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.007 |
| index.html | `media/charts/guardrail-injection-precision-recall/roc_pr_chart.svg` | 792x331 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.2781 |
| index.html | `media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg` | 878x590 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.1607 |
| index.html | `media/charts/citation-entailment-pareto/citation_pareto_chart.svg` | 835x345 | 1.7273 | ancestor_aspect_ratio:button | contain | 0.2863 |
| index.html | `data:image/svg+xml,url-encoded` | 760x440 | 1.7273 | width_height_attributes | fill(default) | 0.0 |
| jepa-vs-llm-eval-translation-matrix.html | `data:image/jpeg,base64` | 320x260 | 1.2308 | css_aspect_ratio | cover | 0.0 |
| jepa-vs-llm-eval-translation-matrix.html | `data:image/jpeg,base64` | 320x260 | 1.2308 | css_aspect_ratio | cover | 0.0 |
| jepa-vs-llm-eval-translation-matrix.html | `data:image/jpeg,base64` | 320x260 | 1.2308 | css_aspect_ratio | cover | 0.0 |
| jepa-vs-llm-eval-translation-matrix.html | `data:image/jpeg,base64` | 320x260 | 1.2308 | css_aspect_ratio | cover | 0.0 |
| jepa-vs-llm-eval-translation-matrix.html | `media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.png` | 2239x1233 | 1.8159 | width_height_attributes | fill(default) | 0.0 |
| jepa-vs-llm-eval-translation-matrix.html | `media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.png` | 2239x1233 | 1.8159 | width_height_attributes | fill(default) | 0.0 |
| jepa-world-model-latent-prediction-eval.html | `media/charts/jepa-world-model-eval/chart_jepa_vs_recon.png` | 2160x1476 | 1.4634 | width_height_attributes | fill(default) | 0.0 |
| jepa-world-model-latent-prediction-eval.html | `media/charts/jepa-world-model-eval/chart_occlusion_and_flops.png` | 2016x756 | 2.6667 | width_height_attributes | fill(default) | 0.0 |
| live-3toad-moe-kv-slo.html | `media/charts/moe-kv-slo-eval/charts/chart_latency_percentiles.png` | 2700x828 | 3.2609 | width_height_attributes | fill(default) | 0.0 |
| live-3toad-moe-kv-slo.html | `media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.png` | 1440x900 | 1.6 | width_height_attributes | fill(default) | 0.0 |
| live-3toad-moe-kv-slo.html | `media/charts/moe-kv-slo-eval/charts/chart_long_context_scaling.png` | 1440x900 | 1.6 | width_height_attributes | fill(default) | 0.0 |
| live-3toad-moe-kv-slo.html | `media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.png` | 1620x900 | 1.8 | width_height_attributes | fill(default) | 0.0 |
| otel-genai-trace-silent-zombie.html | `media/charts/otel-genai-trace-eval/charts/chart_span_correlation.png` | 1296x756 | 1.7143 | width_height_attributes | fill(default) | 0.0 |
| otel-genai-trace-silent-zombie.html | `media/charts/otel-genai-trace-eval/charts/chart_query_latency.png` | 1296x756 | 1.7143 | width_height_attributes | fill(default) | 0.0 |
| otel-genai-trace-silent-zombie.html | `media/charts/otel-genai-trace-eval/charts/chart_stall_detector.png` | 1296x756 | 1.7143 | width_height_attributes | fill(default) | 0.0 |
| pass-at-k-confidence-bands.html | `media/charts/pass-at-k-confidence/pass_at_k_confidence.svg` | 900x560 | 1.6071 | width_height_attributes | fill(default) | 0.0 |
| test-time-compute-memory-eval.html | `media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.pn…` | 2095x857 | 2.4446 | width_height_attributes | fill(default) | 0.0 |
| test-time-compute-memory-eval.html | `media/charts/test-time-compute-memory-eval/charts/ttc_domain_breakdown.p…` | 2147x808 | 2.6572 | width_height_attributes | fill(default) | 0.0 |
| test-time-compute-memory-eval.html | `media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_r…` | 2095x857 | 2.4446 | width_height_attributes | fill(default) | 0.0 |
| test-time-compute-verifier-eval.html | `media/charts/test-time-compute-eval/chart_ttc_scaling.png` | 2232x1512 | 1.4762 | width_height_attributes | fill(default) | 0.0 |
| test-time-compute-verifier-eval.html | `media/charts/test-time-compute-eval/chart_verifier_economics.png` | 2088x828 | 2.5217 | width_height_attributes | fill(default) | 0.0 |

