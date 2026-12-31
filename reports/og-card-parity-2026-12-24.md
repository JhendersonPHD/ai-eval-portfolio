# Open Graph / Twitter Card parity — `site`

Verdict: **FAIL** · pages 89 · findings 25 · advisories 128

## Surface coverage (pages declaring each surface)

| surface | pages | coverage |
|---|---|---|
| `og:description` | 79 | 89% |
| `og:image` | 75 | 84% |
| `og:title` | 79 | 89% |
| `og:type` | 77 | 87% |
| `og:url` | 79 | 89% |
| `twitter:card` | 75 | 84% |
| `twitter:description` | 62 | 70% |
| `twitter:image` | 63 | 71% |
| `twitter:title` | 62 | 70% |

## Declared card / type values

| twitter:card | pages |
|---|---|
| `summary` | 2 |
| `summary_large_image` | 73 |

| og:type | pages |
|---|---|
| `article` | 59 |
| `website` | 18 |

## Issues

| law | kind | page | line | detail |
|---|---|---|---|---|
| A1 | large_card_without_alt | `adversarial-guardrail-rag-eval.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `adversarial-guardrail-rag-eval.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `adversarial-guardrail-rag-eval.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `adversarial-prompt-multimodal-injection-guardrail-precision-recall.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `adversarial-prompt-multimodal-injection-guardrail-precision-recall.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `adversarial-prompt-multimodal-injection-guardrail-precision-recall.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `agent-index.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `agent-zombie-trace-walkthrough.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `agent-zombie-trace-waterfall-demo.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `agent-zombie-trace-waterfall-demo.html` | 11 | og:type=article with no article:published_time/modified_time |
| A2 | article_without_dates | `architecture-map.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `architecture.html` | 1 | summary_large_image card carries no alt text on any image surface |
| A1 | large_card_without_alt | `audit-sample-deliverable.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A1 | large_card_without_alt | `audit-sow.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A1 | large_card_without_alt | `audit-sprint.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A1 | large_card_without_alt | `audit.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A1 | large_card_without_alt | `case-studies/qwen4-3toad-mtp-cache-agent914.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `case-studies/qwen4-3toad-mtp-cache-agent914.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `case-studies/qwen4-3toad-mtp-cache-agent914.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `case-studies/rdna4-moe-speculative-inference-failover.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `case-studies/rdna4-moe-speculative-inference-failover.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `case-studies/rdna4-moe-speculative-inference-failover.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `case-studies/streaming-voice-vision-taint-a11y-verification.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `case-studies/streaming-voice-vision-taint-a11y-verification.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `case-studies/streaming-voice-vision-taint-a11y-verification.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `case-studies/unified-kv-vulkan-inference-recovery.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `case-studies/unified-kv-vulkan-inference-recovery.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `case-studies/unified-kv-vulkan-inference-recovery.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `citation-entailment-pareto.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `citation-entailment-pareto.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `coding-rl-verifiable-rewards-eval.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `coding-rl-verifiable-rewards-eval.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `coding-rl-verifiable-rewards-eval.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `coordinate-ruler-perceptual-gate.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `coordinate-ruler-perceptual-gate.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `coordinate-ruler-perceptual-gate.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A2 | article_without_dates | `cua-ruler-bench-walkthrough.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `decoy-roster-identity-gate.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `decoy-roster-identity-gate.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `dom-action-replay-validator.html` | 13 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `dom-action-replay-validator.html` | 10 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `eval-benchmark-reproducibility.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `eval-benchmark-reproducibility.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `eval-benchmark-reproducibility.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `eval-drift-judge-bias-explorer.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A1 | large_card_without_alt | `eval-monitor-studio.html` | 19 | summary_large_image card carries no alt text on any image surface |
| F3 | video_object_type_mismatch | `eval-monitor-studio.html` | 11 | og:video group declared (5 surfaces) while og:type is 'website': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `eval-pipeline-production.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `eval-pipeline-production.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `eval-pipeline-production.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `eval-reproduction-guide.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `eval-reproduction-guide.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `eval-tier-cards.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `eval-tier-cards.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `golden-set-construction.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `golden-set-construction.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `grounding-pareto-frontier.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `grounding-pareto-frontier.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `h3-clip-showcase.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `h3-clip-showcase.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `h3-social-gallery.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `h3-social-gallery.html` | 11 | og:type=article with no article:published_time/modified_time |
| A2 | article_without_dates | `h3-video-eval-walkthrough.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `index.html` | 19 | summary_large_image card carries no alt text on any image surface |
| F3 | video_object_type_mismatch | `index.html` | 11 | og:video group declared (5 surfaces) while og:type is 'website': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `interview-mode.html` | 1 | summary_large_image card carries no alt text on any image surface |
| A2 | og_type_missing | `jepa-collapse-curve-demo.html` | 9 | page declares og:title but no og:type |
| A1 | large_card_without_alt | `jepa-vs-llm-eval-translation-matrix.html` | 18 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `jepa-vs-llm-eval-translation-matrix.html` | 10 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `jepa-vs-llm-eval-translation-matrix.html` | 10 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `jepa-world-model-latent-prediction-eval.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `jepa-world-model-latent-prediction-eval.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `jepa-world-model-latent-prediction-eval.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `judge-drift-kappa-demo.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `judge-drift-kappa-demo.html` | 11 | og:type=article with no article:published_time/modified_time |
| A2 | og_type_missing | `judge-drift-rubric-tiebreak-explorer.html` | 9 | page declares og:title but no og:type |
| A1 | large_card_without_alt | `judge-inter-run-consistency.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `judge-inter-run-consistency.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `judge-prompt-variant-comparison.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `judge-prompt-variant-comparison.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `judge-prompt-variant-matrix.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `judge-prompt-variant-matrix.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `kv-slo-simulator.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `kv-slo-simulator.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `live-3toad-moe-kv-slo.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `live-3toad-moe-kv-slo.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `lora-eval-on-domain-corpus.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `lora-eval-on-domain-corpus.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `lora-eval-on-domain-corpus.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `mcp-firewall-scan-walkthrough.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `mcp-firewall-scan-walkthrough.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `mcp-firewall-scan-walkthrough.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `memory-split-brain-and-fact-drift-gate.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `memory-split-brain-and-fact-drift-gate.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `meta-mcp-tool-discovery-firewall.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `meta-mcp-tool-discovery-firewall.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `meta-mcp-tool-discovery-firewall.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `multi-agent-falsification-gates.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `multi-agent-falsification-gates.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `multi-agent-falsification-gates.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `multi-provider-quota-routing.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `multi-provider-quota-routing.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `multimodal-judge-comparison.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `multimodal-judge-comparison.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `multimodal-reference-purity-and-node-parity-gate.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `multimodal-reference-purity-and-node-parity-gate.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `multimodal-temporal-qa-calibration.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `multimodal-temporal-qa-calibration.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `oss-tools-hub.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `oss-tools-hub.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `otel-genai-trace-silent-zombie.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `otel-genai-trace-silent-zombie.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `otel-genai-trace-silent-zombie.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `pass-at-k-confidence-bands.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `pass-at-k-confidence-bands.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `phd-grant-eval-crosswalk.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `phd-grant-eval-crosswalk.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `playground.html` | 1 | summary_large_image card carries no alt text on any image surface |
| A1 | large_card_without_alt | `proof-matrix.html` | 1 | summary_large_image card carries no alt text on any image surface |
| F3 | video_object_type_mismatch | `proof-matrix.html` | 1 | og:video group declared (5 surfaces) while og:type is 'website': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `publication-impact-timeline.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `publication-impact-timeline.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `rag-attack-matrix.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `rag-attack-matrix.html` | 11 | og:type=article with no article:published_time/modified_time |
| A2 | article_without_dates | `rag-fuzz-multiturn-demo.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `rag-fuzz-playground.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `rag-fuzz-playground.html` | 11 | og:type=article with no article:published_time/modified_time |
| A2 | article_without_dates | `rag-injection-fuzz-walkthrough.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `recruiter-pack.html` | 1 | summary_large_image card carries no alt text on any image surface |
| A1 | large_card_without_alt | `safety-eval-pipeline.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `safety-eval-pipeline.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `safety-eval-pipeline.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `silent-gateway-quota-rot-and-canary-failover.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `silent-gateway-quota-rot-and-canary-failover.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `test-suite-production-ledger-pollution-gate.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `test-suite-production-ledger-pollution-gate.html` | 11 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `test-time-compute-memory-eval.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `test-time-compute-memory-eval.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `test-time-compute-memory-eval.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `test-time-compute-verifier-eval.html` | 19 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `test-time-compute-verifier-eval.html` | 11 | og:type=article with no article:published_time/modified_time |
| F3 | video_object_type_mismatch | `test-time-compute-verifier-eval.html` | 11 | og:video group declared (5 surfaces) while og:type is 'article': the page registers a non-video object, so the video namespace does not define a rich video object |
| A1 | large_card_without_alt | `tradeoff-calculator.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A1 | large_card_without_alt | `viewport-hitbox-margin-card.html` | 13 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `viewport-hitbox-margin-card.html` | 10 | og:type=article with no article:published_time/modified_time |
| A1 | large_card_without_alt | `vlm-computer-use-grounding.html` | 14 | summary_large_image card carries no alt text on any image surface |
| A2 | article_without_dates | `vlm-computer-use-grounding.html` | 11 | og:type=article with no article:published_time/modified_time |
