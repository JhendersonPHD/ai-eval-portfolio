# Image lazy-loading & CLS audit

- schema: `l3-portfolio/img-lazy-cls/v1`
- site: `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site`
- pages scanned: 60
- fragments skipped: 1
- images seen: 39
- findings: 8
- advisories: 11
- clean: false

## By kind

- `cls_size_unreserved`: 4
- `img_lazy_missing`: 4

## Findings

| page | law | kind | line | detail |
|---|---|---|---|---|
| index.html | L1 | img_lazy_missing | 691 | <img src=data:image/svg+xml,%3Csvg xmlns='http://www.w...> below the fold without loading |
| jepa-vs-llm-eval-translation-matrix.html | L1 | img_lazy_missing | 1018 | <img src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQ...> below the fold without loading |
| jepa-vs-llm-eval-translation-matrix.html | L1 | img_lazy_missing | 1026 | <img src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQ...> below the fold without loading |
| jepa-vs-llm-eval-translation-matrix.html | L1 | img_lazy_missing | 1034 | <img src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQ...> below the fold without loading |
| jepa-vs-llm-eval-translation-matrix.html | L2 | cls_size_unreserved | 1010 | <img src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQ...> reserves no box (width and height missing, no aspect-ratio style) |
| jepa-vs-llm-eval-translation-matrix.html | L2 | cls_size_unreserved | 1018 | <img src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQ...> reserves no box (width and height missing, no aspect-ratio style) |
| jepa-vs-llm-eval-translation-matrix.html | L2 | cls_size_unreserved | 1026 | <img src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQ...> reserves no box (width and height missing, no aspect-ratio style) |
| jepa-vs-llm-eval-translation-matrix.html | L2 | cls_size_unreserved | 1034 | <img src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQ...> reserves no box (width and height missing, no aspect-ratio style) |

## Advisories

| page | kind | line | detail |
|---|---|---|---|
| adversarial-guardrail-rag-eval.html | hero_lazy_lcp_risk | 73 | first <img src=media/charts/adversarial-guardrail-rag-eval/g...> is loading=lazy; the LCP candidate usually wants eager |
| adversarial-prompt-multimodal-injection-guardrail-precision-recall.html | hero_lazy_lcp_risk | 86 | first <img src=media/charts/guardrail-injection-precision-re...> is loading=lazy; the LCP candidate usually wants eager |
| citation-entailment-pareto.html | hero_lazy_lcp_risk | 74 | first <img src=media/charts/citation-entailment-pareto/citat...> is loading=lazy; the LCP candidate usually wants eager |
| coding-rl-verifiable-rewards-eval.html | hero_lazy_lcp_risk | 75 | first <img src=media/charts/coding-rl-eval/charts/reward_hac...> is loading=lazy; the LCP candidate usually wants eager |
| index.html | hero_lazy_lcp_risk | 597 | first <img src=media/charts/coding-rl-eval/charts/reward_hac...> is loading=lazy; the LCP candidate usually wants eager |
| jepa-world-model-latent-prediction-eval.html | hero_lazy_lcp_risk | 73 | first <img src=media/charts/jepa-world-model-eval/chart_jepa...> is loading=lazy; the LCP candidate usually wants eager |
| live-3toad-moe-kv-slo.html | hero_lazy_lcp_risk | 118 | first <img src=media/charts/moe-kv-slo-eval/charts/chart_lat...> is loading=lazy; the LCP candidate usually wants eager |
| otel-genai-trace-silent-zombie.html | hero_lazy_lcp_risk | 105 | first <img src=media/charts/otel-genai-trace-eval/charts/cha...> is loading=lazy; the LCP candidate usually wants eager |
| pass-at-k-confidence-bands.html | hero_lazy_lcp_risk | 74 | first <img src=media/charts/pass-at-k-confidence/pass_at_k_c...> is loading=lazy; the LCP candidate usually wants eager |
| test-time-compute-memory-eval.html | hero_lazy_lcp_risk | 86 | first <img src=media/charts/test-time-compute-memory-eval/ch...> is loading=lazy; the LCP candidate usually wants eager |
| test-time-compute-verifier-eval.html | hero_lazy_lcp_risk | 86 | first <img src=media/charts/test-time-compute-eval/chart_ttc...> is loading=lazy; the LCP candidate usually wants eager |
