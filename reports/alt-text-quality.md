# Alt-text quality & image path audit

- site: `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site`
- pages audited: 60
- images audited: 39 (38 non-decorative, 1 decorative)
- bounds: alt 15–125 chars · dimension tolerance 2px · upscale 1.5x
- findings: 31

| law | count |
|---|---|
| `D1` | 1 |
| `M1` | 4 |
| `M2` | 12 |
| `Q3` | 14 |

## Findings

- `Q3` — **adversarial-guardrail-rag-eval.html** img[0] src=media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.png: alt is 288 chars > 125: 'Four-panel chart showing CS 35 offline guardrail P/R/F1/FPR/bypass-ASR metrics, '…
- `Q3` — **adversarial-prompt-multimodal-injection-guardrail-precision-recall.html** img[0] src=media/charts/guardrail-injection-precision-recall/roc_pr_chart.png: alt is 210 chars > 125: 'ROC and precision-recall curves for the lexical regex, weighted feature and chan'…
- `Q3` — **citation-entailment-pareto.html** img[0] src=media/charts/citation-entailment-pareto/citation_pareto_chart.png: alt is 223 chars > 125: 'Pareto scatter of graded accuracy versus assumed latency with bubble sizes propo'…
- `Q3` — **coding-rl-verifiable-rewards-eval.html** img[0] src=media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.png: alt is 261 chars > 125: 'Chart comparing reward-hacking pass rate and discrimination (ROC-AUC, F1) across'…
- `Q3` — **coding-rl-verifiable-rewards-eval.html** img[1] src=media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.png: alt is 192 chars > 125: 'Heatmap of mutation kill rates by task and AST operator class for weak public te'…
- `D1` — **index.html** img[12] src=data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='76: alt="" without role=presentation|none or aria-hidden=true — decorative intent is legal but undeclared
- `M2` — **index.html** img[0] src=media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg: declared 760x440 != intrinsic 936x374 (tolerance 2px)
- `M2` — **index.html** img[10] src=media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg: declared 760x440 != intrinsic 878x590 (tolerance 2px)
- `M2` — **index.html** img[11] src=media/charts/citation-entailment-pareto/citation_pareto_chart.svg: declared 760x440 != intrinsic 835x345 (tolerance 2px)
- `M2` — **index.html** img[1] src=media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg: declared 760x440 != intrinsic 975x428 (tolerance 2px)
- `M2` — **index.html** img[2] src=media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.s: declared 760x440 != intrinsic 1074x591 (tolerance 2px)
- `M2` — **index.html** img[3] src=media/charts/jepa-world-model-eval/chart_jepa_vs_recon.svg: declared 760x440 != intrinsic 864x590 (tolerance 2px)
- `M2` — **index.html** img[4] src=media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.svg: declared 760x440 != intrinsic 576x360 (tolerance 2px)
- `M2` — **index.html** img[5] src=media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.svg: declared 760x440 != intrinsic 648x360 (tolerance 2px)
- `M2` — **index.html** img[6] src=media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.: declared 760x440 != intrinsic 943x386 (tolerance 2px)
- `M2` — **index.html** img[7] src=media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool: declared 760x440 != intrinsic 943x386 (tolerance 2px)
- `M2` — **index.html** img[8] src=media/charts/otel-genai-trace-eval/charts/chart_stall_detector.svg: declared 760x440 != intrinsic 518x302 (tolerance 2px)
- `M2` — **index.html** img[9] src=media/charts/guardrail-injection-precision-recall/roc_pr_chart.svg: declared 760x440 != intrinsic 792x331 (tolerance 2px)
- `M1` — **jepa-vs-llm-eval-translation-matrix.html** img[0] src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD//gAQTGF2YzYwLjMxLjE: width=None height=None and no inline aspect-ratio reserve
- `M1` — **jepa-vs-llm-eval-translation-matrix.html** img[1] src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD//gAQTGF2YzYwLjMxLjE: width=None height=None and no inline aspect-ratio reserve
- `M1` — **jepa-vs-llm-eval-translation-matrix.html** img[2] src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD//gAQTGF2YzYwLjMxLjE: width=None height=None and no inline aspect-ratio reserve
- `M1` — **jepa-vs-llm-eval-translation-matrix.html** img[3] src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAsHCAoIBwsKCQo: width=None height=None and no inline aspect-ratio reserve
- `Q3` — **jepa-vs-llm-eval-translation-matrix.html** img[5] src=media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.p: alt is 146 chars > 125: 'RankME anisotropy and top-1 instance retrieval under occlusion across four Works'…
- `Q3` — **jepa-world-model-latent-prediction-eval.html** img[0] src=media/charts/jepa-world-model-eval/chart_jepa_vs_recon.png: alt is 194 chars > 125: '4-panel benchmark chart comparing JEPA variants and pixel reconstruction across '…
- `Q3` — **jepa-world-model-latent-prediction-eval.html** img[1] src=media/charts/jepa-world-model-eval/chart_occlusion_and_flops.png: alt is 133 chars > 125: '2-panel benchmark chart showing linear-probe accuracy under spatial block occlus'…
- `Q3` — **pass-at-k-confidence-bands.html** img[0] src=media/charts/pass-at-k-confidence/pass_at_k_confidence.svg: alt is 144 chars > 125: 'Mean pass@k curve from k=1 to k=20 with a 95% confidence band, rising from 58.3%'…
- `Q3` — **test-time-compute-memory-eval.html** img[0] src=media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.: alt is 180 chars > 125: 'Experiment A TTC accuracy versus mean total tokens Pareto frontier comparing gre'…
- `Q3` — **test-time-compute-memory-eval.html** img[1] src=media/charts/test-time-compute-memory-eval/charts/ttc_domain_breakdown: alt is 164 chars > 125: 'Experiment A domain scaling breakdown across coding, math, and reasoning plus st'…
- `Q3` — **test-time-compute-memory-eval.html** img[2] src=media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool: alt is 208 chars > 125: 'Experiment B context-rot exact match across 2k to 32k tokens comparing raw full '…
- `Q3` — **test-time-compute-verifier-eval.html** img[0] src=media/charts/test-time-compute-eval/chart_ttc_scaling.png: alt is 244 chars > 125: '4-panel benchmark chart comparing pass@1, majority-vote self-consistency, oracle'…
- `Q3` — **test-time-compute-verifier-eval.html** img[1] src=media/charts/test-time-compute-eval/chart_verifier_economics.png: alt is 136 chars > 125: '2-panel benchmark chart showing the iso-compute accuracy frontier across equal c'…
