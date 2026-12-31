# Img lazy-loading audit (below-fold lazy + async decode)

- schema: `l3-portfolio/img-lazy-audit/v1`
- root: `site`  fold-imgs: 3
- pages: 89  imgs checked: 61  rendered: 60  below-fold: 29
- findings: 0  advisories: 10  by_law: {}
- verdict: CLEAN

## Advisories (rc-neutral)

|page|line|law|src|
|---|---|---|---|
|adversarial-prompt-multimodal-injection-guardrail-precision-recall.html|86|hero_lcp_lazy_risk|media/charts/guardrail-injection-precision-recall/roc_pr_chart.png|
|architecture-map.html|187|hero_lcp_lazy_risk|media/hooks/agent-zombie-trace-hook-12s.webp|
|citation-entailment-pareto.html|74|hero_lcp_lazy_risk|media/charts/citation-entailment-pareto/citation_pareto_chart.png|
|coding-rl-verifiable-rewards-eval.html|89|hero_lcp_lazy_risk|media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.png|
|h3-social-gallery.html|106|hero_lcp_lazy_risk|media/social/agent_zombie_trace_looping_corridor_hook.webp|
|jepa-world-model-latent-prediction-eval.html|86|hero_lcp_lazy_risk|media/charts/jepa-world-model-eval/chart_jepa_vs_recon.png|
|live-3toad-moe-kv-slo.html|120|hero_lcp_lazy_risk|media/charts/moe-kv-slo-eval/charts/chart_latency_percentiles.png|
|pass-at-k-confidence-bands.html|74|hero_lcp_lazy_risk|media/charts/pass-at-k-confidence/pass_at_k_confidence.svg|
|test-time-compute-memory-eval.html|86|hero_lcp_lazy_risk|media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.png|
|test-time-compute-verifier-eval.html|86|hero_lcp_lazy_risk|media/charts/test-time-compute-eval/chart_ttc_scaling.png|

## Per-page rollup

|page|imgs|rendered|below_fold|findings|advisories|
|---|---|---|---|---|---|
|adversarial-guardrail-rag-eval.html|1|1|0|0|0|
|adversarial-prompt-multimodal-injection-guardrail-precision-recall.html|1|1|0|0|1|
|agent-index.html|0|0|0|0|0|
|agent-zombie-trace-walkthrough.html|0|0|0|0|0|
|agent-zombie-trace-waterfall-demo.html|0|0|0|0|0|
|architecture-map.html|9|9|6|0|1|
|architecture.html|0|0|0|0|0|
|audit-sample-deliverable.html|0|0|0|0|0|
|audit-scope-estimator.html|0|0|0|0|0|
|audit-sow.html|0|0|0|0|0|
|audit-sprint.html|0|0|0|0|0|
|audit.html|0|0|0|0|0|
|case-studies/qwen4-3toad-mtp-cache-agent914.html|0|0|0|0|0|
|case-studies/rdna4-moe-speculative-inference-failover.html|0|0|0|0|0|
|case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html|0|0|0|0|0|
|case-studies/streaming-voice-vision-taint-a11y-verification.html|0|0|0|0|0|
|case-studies/unified-kv-vulkan-inference-recovery.html|0|0|0|0|0|
|case-studies/zero-flicker-viseme-motion-graph-avatar.html|0|0|0|0|0|
|citation-entailment-pareto.html|1|1|0|0|1|
|coding-rl-verifiable-rewards-eval.html|2|2|0|0|1|
|coordinate-ruler-perceptual-gate.html|0|0|0|0|0|
|cua-dpr-sticky-explorer.html|0|0|0|0|0|
|cua-ruler-bench-walkthrough.html|0|0|0|0|0|
|decoy-roster-identity-gate.html|0|0|0|0|0|
|dom-action-replay-validator.html|0|0|0|0|0|
|eval-benchmark-reproducibility.html|0|0|0|0|0|
|eval-cost-estimator.html|0|0|0|0|0|
|eval-drift-judge-bias-explorer.html|0|0|0|0|0|
|eval-monitor-studio.html|0|0|0|0|0|
|eval-pipeline-production.html|0|0|0|0|0|
|eval-reproduction-guide.html|0|0|0|0|0|
|eval-tier-cards.html|0|0|0|0|0|
|golden-set-construction.html|0|0|0|0|0|
|grounding-pareto-frontier.html|0|0|0|0|0|
|h3-clip-showcase.html|0|0|0|0|0|
|h3-seam-lipsync-explorer.html|0|0|0|0|0|
|h3-social-gallery.html|13|13|10|0|1|
|h3-video-eval-walkthrough.html|0|0|0|0|0|
|index.html|13|12|9|0|0|
|interview-mode.html|0|0|0|0|0|
|jepa-collapse-curve-demo.html|0|0|0|0|0|
|jepa-occlusion-probe-walkthrough.html|0|0|0|0|0|
|jepa-vs-llm-eval-translation-matrix.html|6|6|3|0|0|
|jepa-world-model-latent-prediction-eval.html|2|2|0|0|1|
|judge-drift-check-walkthrough.html|0|0|0|0|0|
|judge-drift-kappa-demo.html|0|0|0|0|0|
|judge-drift-rubric-tiebreak-explorer.html|0|0|0|0|0|
|judge-inter-run-consistency.html|0|0|0|0|0|
|judge-prompt-variant-comparison.html|0|0|0|0|0|
|judge-prompt-variant-matrix.html|0|0|0|0|0|
|kv-slo-cliff-explorer.html|0|0|0|0|0|
|kv-slo-envelope-demo.html|0|0|0|0|0|
|kv-slo-simulator.html|0|0|0|0|0|
|live-3toad-moe-kv-slo.html|4|4|1|0|1|
|lora-eval-on-domain-corpus.html|0|0|0|0|0|
|mcp-firewall-scan-walkthrough.html|0|0|0|0|0|
|memory-split-brain-and-fact-drift-gate.html|0|0|0|0|0|
|meta-mcp-tool-discovery-firewall.html|0|0|0|0|0|
|multi-agent-falsification-gates.html|0|0|0|0|0|
|multi-provider-quota-routing.html|0|0|0|0|0|
|multimodal-judge-comparison.html|0|0|0|0|0|
|multimodal-reference-purity-and-node-parity-gate.html|0|0|0|0|0|
|multimodal-temporal-qa-calibration.html|0|0|0|0|0|
|oss-tools/rag-injection-fuzz/rag-attack-matrix.html|0|0|0|0|0|
|oss-tools/status.html|0|0|0|0|0|
|oss-tools-hub.html|0|0|0|0|0|
|otel-genai-trace-silent-zombie.html|3|3|0|0|0|
|page.html|0|0|0|0|0|
|pass-at-k-confidence-bands.html|1|1|0|0|1|
|phd-grant-eval-crosswalk.html|0|0|0|0|0|
|playground.html|0|0|0|0|0|
|print-checklist.html|0|0|0|0|0|
|proof-matrix.html|0|0|0|0|0|
|publication-impact-timeline.html|0|0|0|0|0|
|rag-attack-matrix.html|0|0|0|0|0|
|rag-fuzz-multiturn-demo.html|0|0|0|0|0|
|rag-fuzz-payload-matrix-explorer.html|0|0|0|0|0|
|rag-fuzz-playground.html|0|0|0|0|0|
|rag-injection-fuzz-walkthrough.html|0|0|0|0|0|
|recruiter-pack.html|0|0|0|0|0|
|safety-eval-pipeline.html|0|0|0|0|0|
|silent-gateway-quota-rot-and-canary-failover.html|0|0|0|0|0|
|test-suite-production-ledger-pollution-gate.html|0|0|0|0|0|
|test-time-compute-memory-eval.html|3|3|0|0|1|
|test-time-compute-verifier-eval.html|2|2|0|0|1|
|tradeoff-calculator.html|0|0|0|0|0|
|viewport-hitbox-margin-card.html|0|0|0|0|0|
|vlm-computer-use-grounding.html|0|0|0|0|0|
|ztb-flame.html|0|0|0|0|0|
