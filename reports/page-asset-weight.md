# Per-page asset weight & eager/deferred CWV budget

- schema: `l3-portfolio/page-asset-weight/v1`
- limits: asset 250 KiB · page eager 1024 KiB (strict `>`, equal passes)
- pages: 89 · refs: 373 · distinct assets: 194 · unresolved refs (W247 axis): 0
- site eager bytes: 14418.2 KiB · heaviest page eager: 1140.9 KiB
- **findings: 2** (A1 1 · P1 1) · advisories (rc-neutral): 46

## Per-page ledger (heaviest eager first)

| page | html | eager css | eager js | eager img | eager video | eager total | deferred | total |
|---|---|---|---|---|---|---|---|---|
| `index.html` | 254.1 | 184.6 | 159.7 | 542.5 | 0.0 | **1140.9** | 11860.7 | 13001.6 |
| `otel-genai-trace-silent-zombie.html` | 27.0 | 111.5 | 421.7 | 96.3 | 0.0 | **656.5** | 1152.0 | 1808.5 |
| `oss-tools-hub.html` | 181.7 | 114.7 | 67.9 | 25.5 | 0.0 | **389.8** | 236.6 | 626.4 |
| `adversarial-guardrail-rag-eval.html` | 12.3 | 102.3 | 105.8 | 108.3 | 0.0 | **328.7** | 714.2 | 1042.9 |
| `eval-drift-judge-bias-explorer.html` | 12.1 | 189.7 | 120.4 | 0.0 | 0.0 | **322.3** | 0.0 | 322.3 |
| `eval-monitor-studio.html` | 79.4 | 127.5 | 64.0 | 40.8 | 0.0 | **311.7** | 681.2 | 993.0 |
| `meta-mcp-tool-discovery-firewall.html` | 27.3 | 109.4 | 77.2 | 86.4 | 0.0 | **300.3** | 5574.2 | 5874.4 |
| `tradeoff-calculator.html` | 30.0 | 184.6 | 84.7 | 0.0 | 0.0 | **299.3** | 0.0 | 299.3 |
| `proof-matrix.html` | 115.5 | 97.9 | 84.7 | 0.0 | 0.0 | **298.1** | 0.0 | 298.1 |
| `coding-rl-verifiable-rewards-eval.html` | 13.0 | 102.0 | 129.4 | 42.9 | 0.0 | **287.4** | 896.2 | 1183.6 |
| `jepa-vs-llm-eval-translation-matrix.html` | 145.8 | 0.0 | 84.7 | 42.7 | 0.0 | **273.2** | 974.1 | 1247.3 |
| `audit-sprint.html` | 30.2 | 184.6 | 54.7 | 0.0 | 0.0 | **269.5** | 0.0 | 269.5 |
| `interview-mode.html` | 81.5 | 97.9 | 84.7 | 0.0 | 0.0 | **264.2** | 0.0 | 264.2 |
| `multi-agent-falsification-gates.html` | 27.2 | 105.3 | 67.6 | 50.5 | 0.0 | **250.7** | 890.9 | 1141.5 |
| `adversarial-prompt-multimodal-injection-guardrail-precision-recall.html` | 11.2 | 97.9 | 100.4 | 36.2 | 0.0 | **245.7** | 699.4 | 945.1 |
| `jepa-world-model-latent-prediction-eval.html` | 11.0 | 97.9 | 100.4 | 35.9 | 0.0 | **245.3** | 967.5 | 1212.7 |
| `case-studies/qwen4-3toad-mtp-cache-agent914.html` | 89.2 | 97.9 | 20.2 | 37.3 | 0.0 | **244.6** | 666.1 | 910.7 |
| `case-studies/streaming-voice-vision-taint-a11y-verification.html` | 94.4 | 97.9 | 20.2 | 30.5 | 0.0 | **243.0** | 638.1 | 881.1 |
| `test-time-compute-memory-eval.html` | 12.1 | 97.9 | 100.4 | 31.8 | 0.0 | **242.2** | 816.5 | 1058.7 |
| `test-time-compute-verifier-eval.html` | 11.4 | 97.9 | 100.4 | 32.1 | 0.0 | **241.8** | 802.4 | 1044.2 |
| `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | 89.5 | 97.9 | 20.2 | 24.5 | 0.0 | **232.2** | 637.4 | 869.6 |
| `case-studies/rdna4-moe-speculative-inference-failover.html` | 77.5 | 97.9 | 20.2 | 34.3 | 0.0 | **229.9** | 645.2 | 875.1 |
| `live-3toad-moe-kv-slo.html` | 23.9 | 105.0 | 100.0 | 0.0 | 0.0 | **228.9** | 132.3 | 361.2 |
| `case-studies/unified-kv-vulkan-inference-recovery.html` | 75.4 | 97.9 | 20.2 | 32.1 | 0.0 | **225.7** | 650.1 | 875.8 |
| `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | 54.3 | 97.9 | 20.2 | 36.4 | 0.0 | **208.9** | 654.3 | 863.2 |
| `pass-at-k-confidence-bands.html` | 14.0 | 97.9 | 84.7 | 0.0 | 0.0 | **196.7** | 18.6 | 215.3 |
| `playground.html` | 86.8 | 109.3 | 0.0 | 0.0 | 0.0 | **196.1** | 0.0 | 196.1 |
| `eval-pipeline-production.html` | 44.7 | 97.9 | 15.7 | 34.1 | 0.0 | **192.5** | 658.5 | 851.0 |
| `citation-entailment-pareto.html` | 9.4 | 97.9 | 84.7 | 0.0 | 0.0 | **192.0** | 43.2 | 235.2 |
| `mcp-firewall-scan-walkthrough.html` | 18.1 | 98.9 | 0.0 | 61.7 | 0.0 | **178.7** | 4930.3 | 5109.0 |
| `recruiter-pack.html` | 79.4 | 97.9 | 0.0 | 0.0 | 0.0 | **177.3** | 0.0 | 177.3 |
| `safety-eval-pipeline.html` | 19.5 | 97.9 | 15.7 | 42.2 | 0.0 | **175.3** | 821.1 | 996.4 |
| `coordinate-ruler-perceptual-gate.html` | 33.0 | 98.9 | 0.0 | 35.7 | 0.0 | **167.6** | 232.6 | 400.3 |
| `audit-sample-deliverable.html` | 68.0 | 97.9 | 0.0 | 0.0 | 0.0 | **165.9** | 0.0 | 165.9 |
| `eval-benchmark-reproducibility.html` | 19.5 | 97.9 | 15.7 | 32.8 | 0.0 | **165.9** | 655.2 | 821.1 |
| `audit-sow.html` | 67.6 | 97.9 | 0.0 | 0.0 | 0.0 | **165.5** | 0.0 | 165.5 |
| `lora-eval-on-domain-corpus.html` | 18.3 | 97.9 | 15.7 | 32.5 | 0.0 | **164.4** | 630.4 | 794.8 |
| `h3-video-eval-walkthrough.html` | 18.4 | 98.9 | 0.0 | 45.6 | 0.0 | **162.9** | 270.8 | 433.7 |
| `architecture.html` | 64.9 | 97.9 | 0.0 | 0.0 | 0.0 | **162.8** | 0.0 | 162.8 |
| `judge-drift-check-walkthrough.html` | 21.4 | 98.9 | 0.0 | 42.1 | 0.0 | **162.4** | 283.8 | 446.2 |
| `rag-injection-fuzz-walkthrough.html` | 17.0 | 98.9 | 0.0 | 43.5 | 0.0 | **159.4** | 265.0 | 424.4 |
| `audit.html` | 58.3 | 97.9 | 0.0 | 0.0 | 0.0 | **156.3** | 0.0 | 156.3 |
| `jepa-occlusion-probe-walkthrough.html` | 18.1 | 98.9 | 0.0 | 37.9 | 0.0 | **154.8** | 273.2 | 428.0 |
| `rag-attack-matrix.html` | 9.5 | 98.9 | 0.0 | 43.5 | 0.0 | **151.9** | 265.0 | 417.0 |
| `cua-ruler-bench-walkthrough.html` | 15.5 | 98.9 | 0.0 | 35.7 | 0.0 | **150.1** | 232.6 | 382.8 |
| `agent-zombie-trace-walkthrough.html` | 19.5 | 98.9 | 0.0 | 30.6 | 0.0 | **148.9** | 234.8 | 383.8 |
| `agent-index.html` | 50.1 | 97.9 | 0.0 | 0.0 | 0.0 | **148.1** | 0.0 | 148.1 |
| `decoy-roster-identity-gate.html` | 32.7 | 97.9 | 0.0 | 0.0 | 0.0 | **130.6** | 0.0 | 130.6 |
| `rag-fuzz-playground.html` | 5.0 | 103.3 | 21.6 | 0.0 | 0.0 | **129.9** | 0.0 | 129.9 |
| `multi-provider-quota-routing.html` | 31.7 | 97.9 | 0.0 | 0.0 | 0.0 | **129.6** | 0.0 | 129.6 |
| `judge-prompt-variant-matrix.html` | 30.1 | 97.9 | 0.0 | 0.0 | 0.0 | **128.0** | 0.0 | 128.0 |
| `vlm-computer-use-grounding.html` | 25.1 | 97.9 | 0.0 | 0.0 | 0.0 | **123.0** | 0.0 | 123.0 |
| `golden-set-construction.html` | 23.5 | 97.9 | 0.0 | 0.0 | 0.0 | **121.4** | 0.0 | 121.4 |
| `multimodal-temporal-qa-calibration.html` | 23.1 | 97.9 | 0.0 | 0.0 | 0.0 | **121.0** | 0.0 | 121.0 |
| `judge-inter-run-consistency.html` | 21.1 | 99.9 | 0.0 | 0.0 | 0.0 | **121.0** | 0.0 | 121.0 |
| `phd-grant-eval-crosswalk.html` | 21.2 | 97.9 | 0.0 | 0.0 | 0.0 | **119.1** | 0.0 | 119.1 |
| `multimodal-judge-comparison.html` | 19.2 | 97.9 | 0.0 | 0.0 | 0.0 | **117.1** | 0.0 | 117.1 |
| `eval-reproduction-guide.html` | 18.3 | 97.9 | 0.0 | 0.0 | 0.0 | **116.2** | 0.0 | 116.2 |
| `silent-gateway-quota-rot-and-canary-failover.html` | 18.2 | 97.9 | 0.0 | 0.0 | 0.0 | **116.2** | 0.0 | 116.2 |
| `multimodal-reference-purity-and-node-parity-gate.html` | 18.2 | 97.9 | 0.0 | 0.0 | 0.0 | **116.1** | 0.0 | 116.1 |
| `memory-split-brain-and-fact-drift-gate.html` | 17.8 | 97.9 | 0.0 | 0.0 | 0.0 | **115.7** | 0.0 | 115.7 |
| `test-suite-production-ledger-pollution-gate.html` | 17.6 | 97.9 | 0.0 | 0.0 | 0.0 | **115.5** | 0.0 | 115.5 |
| `judge-prompt-variant-comparison.html` | 15.7 | 97.9 | 0.0 | 0.0 | 0.0 | **113.6** | 0.0 | 113.6 |
| `publication-impact-timeline.html` | 15.3 | 97.9 | 0.0 | 0.0 | 0.0 | **113.2** | 0.0 | 113.2 |
| `eval-tier-cards.html` | 13.2 | 97.9 | 0.0 | 0.0 | 0.0 | **111.2** | 0.0 | 111.2 |
| `kv-slo-simulator.html` | 7.7 | 7.0 | 18.7 | 28.6 | 0.0 | **62.0** | 230.7 | 292.7 |
| `judge-drift-kappa-demo.html` | 17.3 | 1.0 | 0.0 | 42.1 | 0.0 | **60.3** | 283.8 | 344.2 |
| `architecture-map.html` | 45.6 | 0.0 | 0.0 | 0.0 | 0.0 | **45.6** | 2391.5 | 2437.0 |
| `cua-dpr-sticky-explorer.html` | 17.1 | 0.0 | 28.0 | 0.0 | 0.0 | **45.1** | 0.0 | 45.1 |
| `h3-clip-showcase.html` | 6.0 | 7.5 | 30.2 | 0.0 | 0.0 | **43.7** | 0.0 | 43.7 |
| `rag-fuzz-payload-matrix-explorer.html` | 29.4 | 0.0 | 0.0 | 0.0 | 0.0 | **29.4** | 0.0 | 29.4 |
| `h3-social-gallery.html` | 29.4 | 0.0 | 0.0 | 0.0 | 0.0 | **29.4** | 393.4 | 422.8 |
| `rag-fuzz-multiturn-demo.html` | 25.2 | 0.0 | 0.0 | 0.0 | 0.0 | **25.2** | 0.0 | 25.2 |
| `ztb-flame.html` | 15.6 | 0.0 | 9.4 | 0.0 | 0.0 | **24.9** | 0.0 | 24.9 |
| `kv-slo-cliff-explorer.html` | 24.6 | 0.0 | 0.0 | 0.0 | 0.0 | **24.6** | 0.0 | 24.6 |
| `judge-drift-rubric-tiebreak-explorer.html` | 22.3 | 0.0 | 0.0 | 0.0 | 0.0 | **22.3** | 0.0 | 22.3 |
| `jepa-collapse-curve-demo.html` | 21.3 | 0.0 | 0.0 | 0.0 | 0.0 | **21.3** | 0.0 | 21.3 |
| `h3-seam-lipsync-explorer.html` | 20.6 | 0.0 | 0.0 | 0.0 | 0.0 | **20.6** | 0.0 | 20.6 |
| `eval-cost-estimator.html` | 19.6 | 0.0 | 0.0 | 0.0 | 0.0 | **19.6** | 0.0 | 19.6 |
| `kv-slo-envelope-demo.html` | 19.2 | 0.0 | 0.0 | 0.0 | 0.0 | **19.2** | 0.0 | 19.2 |
| `agent-zombie-trace-waterfall-demo.html` | 16.6 | 0.0 | 0.0 | 0.0 | 0.0 | **16.6** | 0.0 | 16.6 |
| `audit-scope-estimator.html` | 16.6 | 0.0 | 0.0 | 0.0 | 0.0 | **16.6** | 0.0 | 16.6 |
| `viewport-hitbox-margin-card.html` | 15.2 | 0.0 | 0.0 | 0.0 | 0.0 | **15.2** | 0.0 | 15.2 |
| `oss-tools/rag-injection-fuzz/rag-attack-matrix.html` | 11.1 | 0.0 | 0.0 | 0.0 | 0.0 | **11.1** | 0.0 | 11.1 |
| `dom-action-replay-validator.html` | 10.9 | 0.0 | 0.0 | 0.0 | 0.0 | **10.9** | 0.0 | 10.9 |
| `grounding-pareto-frontier.html` | 9.0 | 0.0 | 0.0 | 0.0 | 0.0 | **9.0** | 0.0 | 9.0 |
| `oss-tools/status.html` | 6.6 | 0.0 | 0.0 | 0.0 | 0.0 | **6.6** | 0.0 | 6.6 |
| `print-checklist.html` | 4.0 | 0.0 | 0.0 | 0.0 | 0.0 | **4.0** | 0.0 | 4.0 |
| `page.html` | 0.1 | 0.0 | 0.0 | 0.0 | 0.0 | **0.1** | 0.0 | 0.1 |

## Findings (gating)

| page | law | kind | asset | kind | KiB | line |
|---|---|---|---|---|---|---|
| `index.html` | P1 | page_eager_over_budget | `` | html | 1140.9 | 0 |
| `otel-genai-trace-silent-zombie.html` | A1 | eager_asset_over_limit | `ot-span-sim-data.js` | js | 296.4 | 259 |

## Advisories — deferred assets over the ceiling (never gate rc)

| page | asset | kind | KiB | line |
|---|---|---|---|---|
| `adversarial-guardrail-rag-eval.html` | `media/videos/adversarial-guardrail-rag-eval-30s.mp4` | video | 714.2 | 64 |
| `adversarial-prompt-multimodal-injection-guardrail-precision-recall.html` | `media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.mp4` | video | 659.6 | 65 |
| `architecture-map.html` | `media/hooks/h3-promo-w351-preview-12s.mp4` | video | 1331.5 | 195 |
| `architecture-map.html` | `media/hooks/h3-video-eval-hook-12s.mp4` | video | 270.8 | 195 |
| `case-studies/qwen4-3toad-mtp-cache-agent914.html` | `case-studies/../media/videos/qwen4-3toad-mtp-cache-agent914-30s.mp4` | video | 666.1 | 145 |
| `case-studies/rdna4-moe-speculative-inference-failover.html` | `case-studies/../media/videos/rdna4-moe-speculative-inference-failover-30s.mp4` | video | 645.2 | 113 |
| `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | `case-studies/../media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.mp4` | video | 654.3 | 130 |
| `case-studies/streaming-voice-vision-taint-a11y-verification.html` | `case-studies/../media/videos/streaming-voice-vision-taint-a11y-verification-30s.mp4` | video | 638.1 | 134 |
| `case-studies/unified-kv-vulkan-inference-recovery.html` | `case-studies/../media/videos/unified-kv-vulkan-inference-recovery-30s.mp4` | video | 650.1 | 123 |
| `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | `case-studies/../media/videos/zero-flicker-viseme-motion-graph-avatar-30s.mp4` | video | 637.4 | 130 |
| `coding-rl-verifiable-rewards-eval.html` | `media/videos/coding-rl-verifiable-rewards-eval-30s.mp4` | video | 797.7 | 67 |
| `eval-benchmark-reproducibility.html` | `media/videos/eval-benchmark-reproducibility-30s.mp4` | video | 655.2 | 84 |
| `eval-monitor-studio.html` | `media/videos/eval-monitor-studio-30s.mp4` | video | 681.2 | 72 |
| `eval-pipeline-production.html` | `media/videos/eval-pipeline-production-30s.mp4` | video | 658.5 | 84 |
| `h3-video-eval-walkthrough.html` | `media/hooks/h3-video-eval-hook-12s.mp4` | video | 270.8 | 98 |
| `index.html` | `media/dewey-highlight-reel-20261129.mp4` | video | 2151.8 | 125 |
| `index.html` | `media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.mp4` | video | 659.6 | 285 |
| `index.html` | `media/videos/cs16-cua-grounding-30s.mp4` | video | 665.7 | 183 |
| `index.html` | `media/videos/eval-benchmark-reproducibility-30s.mp4` | video | 655.2 | 200 |
| `index.html` | `media/videos/eval-pipeline-production-30s.mp4` | video | 658.5 | 217 |
| `index.html` | `media/videos/hero-project-overview-30s.mp4` | video | 641.7 | 166 |
| `index.html` | `media/videos/lora-eval-on-domain-corpus-30s.mp4` | video | 630.4 | 234 |
| `index.html` | `media/videos/qwen4-3toad-mtp-cache-agent914-30s.mp4` | video | 666.1 | 370 |
| `index.html` | `media/videos/rdna4-moe-speculative-inference-failover-30s.mp4` | video | 645.2 | 319 |
| `index.html` | `media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.mp4` | video | 654.3 | 387 |
| `index.html` | `media/videos/streaming-voice-vision-taint-a11y-verification-30s.mp4` | video | 638.1 | 353 |
| `index.html` | `media/videos/test-time-compute-memory-eval-30s.mp4` | video | 635.0 | 251 |
| `index.html` | `media/videos/test-time-compute-verifier-eval-30s.mp4` | video | 650.7 | 268 |
| `index.html` | `media/videos/unified-kv-vulkan-inference-recovery-30s.mp4` | video | 650.1 | 302 |
| `index.html` | `media/videos/zero-flicker-viseme-motion-graph-avatar-30s.mp4` | video | 637.4 | 336 |
| `jepa-occlusion-probe-walkthrough.html` | `media/hooks/jepa-occlusion-probe-hook-12s.mp4` | video | 273.2 | 122 |
| `jepa-vs-llm-eval-translation-matrix.html` | `media/videos/jepa-vs-llm-eval-translation-matrix-30s.mp4` | video | 816.2 | 835 |
| `jepa-world-model-latent-prediction-eval.html` | `media/videos/jepa-world-model-latent-prediction-eval-30s.mp4` | video | 780.0 | 66 |
| `judge-drift-check-walkthrough.html` | `media/hooks/judge-drift-check-hook-12s.mp4` | video | 283.8 | 126 |
| `judge-drift-kappa-demo.html` | `media/hooks/judge-drift-check-hook-12s.mp4` | video | 283.8 | 89 |
| `lora-eval-on-domain-corpus.html` | `media/videos/lora-eval-on-domain-corpus-30s.mp4` | video | 630.4 | 84 |
| `mcp-firewall-scan-walkthrough.html` | `media/videos/mcp-firewall-scan-h3-hook-12s.mp4` | video | 4693.7 | 203 |
| `meta-mcp-tool-discovery-firewall.html` | `media/videos/mcp-firewall-scan-h3-hook-12s.mp4` | video | 4693.7 | 102 |
| `meta-mcp-tool-discovery-firewall.html` | `media/videos/meta-mcp-tool-discovery-firewall-30s.mp4` | video | 880.5 | 87 |
| `multi-agent-falsification-gates.html` | `media/videos/multi-agent-falsification-gates-30s.mp4` | video | 890.9 | 86 |
| `otel-genai-trace-silent-zombie.html` | `media/videos/otel-genai-trace-silent-zombie-30s.mp4` | video | 878.8 | 105 |
| `rag-attack-matrix.html` | `media/hooks/rag-injection-fuzz-hook-12s.mp4` | video | 265.0 | 80 |
| `rag-injection-fuzz-walkthrough.html` | `media/hooks/rag-injection-fuzz-hook-12s.mp4` | video | 265.0 | 102 |
| `safety-eval-pipeline.html` | `media/videos/safety-eval-pipeline-30s.mp4` | video | 821.1 | 85 |
| `test-time-compute-memory-eval.html` | `media/videos/test-time-compute-memory-eval-30s.mp4` | video | 635.0 | 65 |
| `test-time-compute-verifier-eval.html` | `media/videos/test-time-compute-verifier-eval-30s.mp4` | video | 650.7 | 65 |

## Distinct assets over the ceiling

| asset | kind | KiB | loads | pages |
|---|---|---|---|---|
| `media/videos/mcp-firewall-scan-h3-hook-12s.mp4` | video | 4693.7 | deferred | 2 |
| `media/dewey-highlight-reel-20261129.mp4` | video | 2151.8 | deferred | 1 |
| `media/hooks/h3-promo-w351-preview-12s.mp4` | video | 1331.5 | deferred | 1 |
| `media/videos/multi-agent-falsification-gates-30s.mp4` | video | 890.9 | deferred | 1 |
| `media/videos/meta-mcp-tool-discovery-firewall-30s.mp4` | video | 880.5 | deferred | 1 |
| `media/videos/otel-genai-trace-silent-zombie-30s.mp4` | video | 878.8 | deferred | 1 |
| `media/videos/safety-eval-pipeline-30s.mp4` | video | 821.1 | deferred | 1 |
| `media/videos/jepa-vs-llm-eval-translation-matrix-30s.mp4` | video | 816.2 | deferred | 1 |
| `media/videos/coding-rl-verifiable-rewards-eval-30s.mp4` | video | 797.7 | deferred | 1 |
| `media/videos/jepa-world-model-latent-prediction-eval-30s.mp4` | video | 780.0 | deferred | 1 |
| `media/videos/adversarial-guardrail-rag-eval-30s.mp4` | video | 714.2 | deferred | 1 |
| `media/videos/eval-monitor-studio-30s.mp4` | video | 681.2 | deferred | 1 |
| `case-studies/../media/videos/qwen4-3toad-mtp-cache-agent914-30s.mp4` | video | 666.1 | deferred | 1 |
| `media/videos/qwen4-3toad-mtp-cache-agent914-30s.mp4` | video | 666.1 | deferred | 1 |
| `media/videos/cs16-cua-grounding-30s.mp4` | video | 665.7 | deferred | 1 |
| `media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.mp4` | video | 659.6 | deferred | 2 |
| `media/videos/eval-pipeline-production-30s.mp4` | video | 658.5 | deferred | 2 |
| `media/videos/eval-benchmark-reproducibility-30s.mp4` | video | 655.2 | deferred | 2 |
| `case-studies/../media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.mp4` | video | 654.3 | deferred | 1 |
| `media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.mp4` | video | 654.3 | deferred | 1 |
| `media/videos/test-time-compute-verifier-eval-30s.mp4` | video | 650.7 | deferred | 2 |
| `case-studies/../media/videos/unified-kv-vulkan-inference-recovery-30s.mp4` | video | 650.1 | deferred | 1 |
| `media/videos/unified-kv-vulkan-inference-recovery-30s.mp4` | video | 650.1 | deferred | 1 |
| `case-studies/../media/videos/rdna4-moe-speculative-inference-failover-30s.mp4` | video | 645.2 | deferred | 1 |
| `media/videos/rdna4-moe-speculative-inference-failover-30s.mp4` | video | 645.2 | deferred | 1 |
| `media/videos/hero-project-overview-30s.mp4` | video | 641.7 | deferred | 1 |
| `case-studies/../media/videos/streaming-voice-vision-taint-a11y-verification-30s.mp4` | video | 638.1 | deferred | 1 |
| `media/videos/streaming-voice-vision-taint-a11y-verification-30s.mp4` | video | 638.1 | deferred | 1 |
| `case-studies/../media/videos/zero-flicker-viseme-motion-graph-avatar-30s.mp4` | video | 637.4 | deferred | 1 |
| `media/videos/zero-flicker-viseme-motion-graph-avatar-30s.mp4` | video | 637.4 | deferred | 1 |
| `media/videos/test-time-compute-memory-eval-30s.mp4` | video | 635.0 | deferred | 2 |
| `media/videos/lora-eval-on-domain-corpus-30s.mp4` | video | 630.4 | deferred | 2 |
| `ot-span-sim-data.js` | js | 296.4 | eager | 1 |
| `media/hooks/judge-drift-check-hook-12s.mp4` | video | 283.8 | deferred | 2 |
| `media/hooks/jepa-occlusion-probe-hook-12s.mp4` | video | 273.2 | deferred | 1 |
| `media/hooks/h3-video-eval-hook-12s.mp4` | video | 270.8 | deferred | 2 |
| `media/hooks/rag-injection-fuzz-hook-12s.mp4` | video | 265.0 | deferred | 2 |
