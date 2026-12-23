# Preload & font-budget audit

- root: `site`
- pages: 60
- hero budget: 300 KiB · font budget: 150 KiB
- findings: 0 · advisories: 1

## Findings

_none_

## Advisories

| file | line | kind | detail |
|---|---|---|---|
| `jepa-vs-llm-eval-translation-matrix.html` | 0 | hero_budget_unknown | hero candidate data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD//gAQTGF2YzYwLjMxLjEwMgD/2wBDAAoHCAkIBgoJCAkMCwoMDxoRDw4ODx8WGBMaJS... has unmeasurable bytes |

## Pages

| file | hints | @font-face | hero B | font B |
|---|---|---|---|---|
| `adversarial-guardrail-rag-eval.html` | 0 | 0 | 67404 | 0 |
| `adversarial-prompt-multimodal-injection-guardrail-precision-recall.html` | 0 | 0 | 40727 | 0 |
| `agent-index.html` | 0 | 0 | 0 | 0 |
| `architecture.html` | 0 | 0 | 0 | 0 |
| `audit-sample-deliverable.html` | 0 | 0 | 0 | 0 |
| `audit-scope-estimator.html` | 0 | 0 | 0 | 0 |
| `audit-sow.html` | 0 | 0 | 0 | 0 |
| `audit-sprint.html` | 0 | 0 | 0 | 0 |
| `audit.html` | 0 | 0 | 0 | 0 |
| `citation-entailment-pareto.html` | 0 | 0 | 44242 | 0 |
| `coding-rl-verifiable-rewards-eval.html` | 0 | 0 | 32443 | 0 |
| `coordinate-ruler-perceptual-gate.html` | 0 | 0 | 0 | 0 |
| `decoy-roster-identity-gate.html` | 0 | 0 | 0 | 0 |
| `dom-action-replay-validator.html` | 0 | 0 | 0 | 0 |
| `eval-benchmark-reproducibility.html` | 0 | 0 | 33570 | 0 |
| `eval-cost-estimator.html` | 0 | 0 | 0 | 0 |
| `eval-monitor-studio.html` | 0 | 0 | 0 | 0 |
| `eval-pipeline-production.html` | 0 | 0 | 34954 | 0 |
| `eval-reproduction-guide.html` | 0 | 0 | 0 | 0 |
| `eval-tier-cards.html` | 0 | 0 | 0 | 0 |
| `golden-set-construction.html` | 0 | 0 | 0 | 0 |
| `grounding-pareto-frontier.html` | 0 | 0 | 0 | 0 |
| `index.html` | 0 | 0 | 51893 | 0 |
| `interview-mode.html` | 0 | 0 | 0 | 0 |
| `jepa-vs-llm-eval-translation-matrix.html` | 0 | 0 | 0 | 0 |
| `jepa-world-model-latent-prediction-eval.html` | 0 | 0 | 130663 | 0 |
| `judge-inter-run-consistency.html` | 0 | 0 | 0 | 0 |
| `judge-prompt-variant-comparison.html` | 0 | 0 | 0 | 0 |
| `judge-prompt-variant-matrix.html` | 0 | 0 | 0 | 0 |
| `live-3toad-moe-kv-slo.html` | 0 | 0 | 36916 | 0 |
| `lora-eval-on-domain-corpus.html` | 0 | 0 | 33306 | 0 |
| `memory-split-brain-and-fact-drift-gate.html` | 0 | 0 | 0 | 0 |
| `meta-mcp-tool-discovery-firewall.html` | 0 | 0 | 0 | 0 |
| `multi-agent-falsification-gates.html` | 0 | 0 | 0 | 0 |
| `multi-provider-quota-routing.html` | 0 | 0 | 0 | 0 |
| `multimodal-judge-comparison.html` | 0 | 0 | 0 | 0 |
| `multimodal-reference-purity-and-node-parity-gate.html` | 0 | 0 | 0 | 0 |
| `multimodal-temporal-qa-calibration.html` | 0 | 0 | 0 | 0 |
| `otel-genai-trace-silent-zombie.html` | 0 | 0 | 20467 | 0 |
| `page.html` | 0 | 0 | 0 | 0 |
| `pass-at-k-confidence-bands.html` | 0 | 0 | 19086 | 0 |
| `phd-grant-eval-crosswalk.html` | 0 | 0 | 0 | 0 |
| `playground.html` | 0 | 0 | 0 | 0 |
| `proof-matrix.html` | 0 | 0 | 0 | 0 |
| `publication-impact-timeline.html` | 0 | 0 | 0 | 0 |
| `recruiter-pack.html` | 0 | 0 | 0 | 0 |
| `safety-eval-pipeline.html` | 0 | 0 | 0 | 0 |
| `silent-gateway-quota-rot-and-canary-failover.html` | 0 | 0 | 0 | 0 |
| `test-suite-production-ledger-pollution-gate.html` | 0 | 0 | 0 | 0 |
| `test-time-compute-memory-eval.html` | 0 | 0 | 69604 | 0 |
| `test-time-compute-verifier-eval.html` | 0 | 0 | 106953 | 0 |
| `tradeoff-calculator.html` | 0 | 0 | 0 | 0 |
| `viewport-hitbox-margin-card.html` | 0 | 0 | 0 | 0 |
| `vlm-computer-use-grounding.html` | 0 | 0 | 0 | 0 |
| `case-studies/qwen4-3toad-mtp-cache-agent914.html` | 0 | 0 | 38156 | 0 |
| `case-studies/rdna4-moe-speculative-inference-failover.html` | 0 | 0 | 35140 | 0 |
| `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | 0 | 0 | 37298 | 0 |
| `case-studies/streaming-voice-vision-taint-a11y-verification.html` | 0 | 0 | 31226 | 0 |
| `case-studies/unified-kv-vulkan-inference-recovery.html` | 0 | 0 | 32920 | 0 |
| `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | 0 | 0 | 25130 | 0 |
