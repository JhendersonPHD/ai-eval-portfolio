# JSON-LD required-fields audit

- schema: `l3-portfolio/jsonld-required-fields/v1`
- root: `site`
- pages: 89  ld+json blocks: 91  nodes audited: 405
- findings: 11  by_law: {"name_missing": 10, "type_missing": 1}
- verdict: FINDINGS
- exempt types (no name/headline carrier): BreadcrumbList, FAQPage, ListItem, QuantitativeValue, UnitPriceSpecification

## Findings

|page|block|law|type|path|detail|
|---|---|---|---|---|---|
|audit-sample-deliverable.html|0|name_missing|Offer|$.offers|no name/headline/text carrier|
|audit-sow.html|0|name_missing|Offer|$.offers|no name/headline/text carrier|
|audit-sprint.html|0|type_missing|-|$.@graph[0].hasOfferCatalog|node-ness keys without @type|
|audit.html|0|name_missing|Offer|$.offers|no name/headline/text carrier|
|audit.html|0|name_missing|Offer|$.hasOfferCatalog.itemListElement[0]|no name/headline/text carrier|
|audit.html|0|name_missing|Offer|$.hasOfferCatalog.itemListElement[1]|no name/headline/text carrier|
|audit.html|0|name_missing|Offer|$.hasOfferCatalog.itemListElement[2]|no name/headline/text carrier|
|audit.html|0|name_missing|Offer|$.hasOfferCatalog.itemListElement[3]|no name/headline/text carrier|
|audit.html|0|name_missing|Offer|$.hasOfferCatalog.itemListElement[4]|no name/headline/text carrier|
|eval-drift-judge-bias-explorer.html|0|name_missing|Offer|$.@graph[0].offers|no name/headline/text carrier|
|tradeoff-calculator.html|0|name_missing|Offer|$.@graph[0].offers|no name/headline/text carrier|

## Per-page rollup

|page|blocks|nodes|findings|
|---|---|---|---|
|adversarial-guardrail-rag-eval.html|1|2|0|
|adversarial-prompt-multimodal-injection-guardrail-precision-recall.html|1|2|0|
|agent-index.html|1|29|0|
|agent-zombie-trace-walkthrough.html|1|2|0|
|agent-zombie-trace-waterfall-demo.html|1|1|0|
|architecture-map.html|1|4|0|
|architecture.html|1|2|0|
|audit-sample-deliverable.html|1|3|1|
|audit-scope-estimator.html|1|1|0|
|audit-sow.html|1|3|1|
|audit-sprint.html|1|13|1|
|audit.html|1|14|6|
|case-studies/qwen4-3toad-mtp-cache-agent914.html|1|3|0|
|case-studies/rdna4-moe-speculative-inference-failover.html|1|2|0|
|case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html|1|3|0|
|case-studies/streaming-voice-vision-taint-a11y-verification.html|1|3|0|
|case-studies/unified-kv-vulkan-inference-recovery.html|1|3|0|
|case-studies/zero-flicker-viseme-motion-graph-avatar.html|1|2|0|
|citation-entailment-pareto.html|1|2|0|
|coding-rl-verifiable-rewards-eval.html|1|2|0|
|coordinate-ruler-perceptual-gate.html|2|4|0|
|cua-dpr-sticky-explorer.html|0|0|0|
|cua-ruler-bench-walkthrough.html|1|2|0|
|decoy-roster-identity-gate.html|1|3|0|
|dom-action-replay-validator.html|1|1|0|
|eval-benchmark-reproducibility.html|1|3|0|
|eval-cost-estimator.html|1|1|0|
|eval-drift-judge-bias-explorer.html|1|3|1|
|eval-monitor-studio.html|1|2|0|
|eval-pipeline-production.html|1|3|0|
|eval-reproduction-guide.html|1|3|0|
|eval-tier-cards.html|1|7|0|
|golden-set-construction.html|1|3|0|
|grounding-pareto-frontier.html|1|1|0|
|h3-clip-showcase.html|1|1|0|
|h3-seam-lipsync-explorer.html|0|0|0|
|h3-social-gallery.html|2|11|0|
|h3-video-eval-walkthrough.html|1|2|0|
|index.html|6|154|0|
|interview-mode.html|1|2|0|
|jepa-collapse-curve-demo.html|0|0|0|
|jepa-occlusion-probe-walkthrough.html|3|5|0|
|jepa-vs-llm-eval-translation-matrix.html|1|3|0|
|jepa-world-model-latent-prediction-eval.html|1|2|0|
|judge-drift-check-walkthrough.html|3|5|0|
|judge-drift-kappa-demo.html|1|1|0|
|judge-drift-rubric-tiebreak-explorer.html|0|0|0|
|judge-inter-run-consistency.html|1|3|0|
|judge-prompt-variant-comparison.html|1|3|0|
|judge-prompt-variant-matrix.html|1|3|0|
|kv-slo-cliff-explorer.html|0|0|0|
|kv-slo-envelope-demo.html|0|0|0|
|kv-slo-simulator.html|2|1|0|
|live-3toad-moe-kv-slo.html|1|2|0|
|lora-eval-on-domain-corpus.html|1|3|0|
|mcp-firewall-scan-walkthrough.html|1|2|0|
|memory-split-brain-and-fact-drift-gate.html|1|3|0|
|meta-mcp-tool-discovery-firewall.html|1|3|0|
|multi-agent-falsification-gates.html|1|3|0|
|multi-provider-quota-routing.html|1|3|0|
|multimodal-judge-comparison.html|1|3|0|
|multimodal-reference-purity-and-node-parity-gate.html|1|3|0|
|multimodal-temporal-qa-calibration.html|1|3|0|
|oss-tools/rag-injection-fuzz/rag-attack-matrix.html|0|0|0|
|oss-tools/status.html|0|0|0|
|oss-tools-hub.html|2|3|0|
|otel-genai-trace-silent-zombie.html|2|3|0|
|page.html|0|0|0|
|pass-at-k-confidence-bands.html|1|2|0|
|phd-grant-eval-crosswalk.html|1|3|0|
|playground.html|1|2|0|
|print-checklist.html|0|0|0|
|proof-matrix.html|1|2|0|
|publication-impact-timeline.html|1|3|0|
|rag-attack-matrix.html|2|4|0|
|rag-fuzz-multiturn-demo.html|1|3|0|
|rag-fuzz-payload-matrix-explorer.html|0|0|0|
|rag-fuzz-playground.html|0|0|0|
|rag-injection-fuzz-walkthrough.html|1|2|0|
|recruiter-pack.html|1|2|0|
|safety-eval-pipeline.html|1|3|0|
|silent-gateway-quota-rot-and-canary-failover.html|1|3|0|
|test-suite-production-ledger-pollution-gate.html|1|3|0|
|test-time-compute-memory-eval.html|1|2|0|
|test-time-compute-verifier-eval.html|1|2|0|
|tradeoff-calculator.html|1|3|1|
|viewport-hitbox-margin-card.html|1|1|0|
|vlm-computer-use-grounding.html|1|3|0|
|ztb-flame.html|0|0|0|
