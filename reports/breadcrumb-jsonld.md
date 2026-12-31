# BreadcrumbList hierarchy audit

- schema: `l3-portfolio/breadcrumb-jsonld/v1`
- root: `site` (glob `**/*.html`)
- allow hosts: `jonathonhendersonphd.com`, `www.jonathonhendersonphd.com`
- pages: **60** (root 54 + subtree 6; scanned 60, skipped 0)
- pages with a visible breadcrumb nav: **6**
- pages with BreadcrumbList JSON-LD: **0**
- crumbs recorded: 18
- findings: **6** (B1×6)
- advisories: 54 (A3×54)

## Findings

| law | page | node | detail |
| --- | --- | --- | --- |
| `B1` `breadcrumb_jsonld_missing` | `case-studies/qwen4-3toad-mtp-cache-agent914.html` | - | 3 visible crumb(s) (Home, Case Studies, CS 25 — Local 3-Node Qwen4 Inference Pool) but no BreadcrumbList JSON-LD node |
| `B1` `breadcrumb_jsonld_missing` | `case-studies/rdna4-moe-speculative-inference-failover.html` | - | 3 visible crumb(s) (Home, Case Studies, CS 22 — RDNA4 MoE Speculative Inference & Failover) but no BreadcrumbList JSON-LD node |
| `B1` `breadcrumb_jsonld_missing` | `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | - | 3 visible crumb(s) (Home, Case Studies, CS 26 — Real-Time Multimodal Agent Chat) but no BreadcrumbList JSON-LD node |
| `B1` `breadcrumb_jsonld_missing` | `case-studies/streaming-voice-vision-taint-a11y-verification.html` | - | 3 visible crumb(s) (Home, Case Studies, CS 24 — Streaming Voice, Vision Taint & Self-Falsified A11y) but no BreadcrumbList JSON-LD node |
| `B1` `breadcrumb_jsonld_missing` | `case-studies/unified-kv-vulkan-inference-recovery.html` | - | 3 visible crumb(s) (Home, Case Studies, CS 21 — Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery) but no BreadcrumbList JSON-LD node |
| `B1` `breadcrumb_jsonld_missing` | `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | - | 3 visible crumb(s) (Home, Case Studies, CS 23 — Zero-Flicker Viseme Motion-Graph Avatar) but no BreadcrumbList JSON-LD node |

## Advisories (rc-independent)

| law | page | detail |
| --- | --- | --- |
| `A3` `no_breadcrumb_signal` | `adversarial-guardrail-rag-eval.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `adversarial-prompt-multimodal-injection-guardrail-precision-recall.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `agent-index.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `architecture.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `audit-sample-deliverable.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `audit-scope-estimator.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `audit-sow.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `audit-sprint.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `audit.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `citation-entailment-pareto.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `coding-rl-verifiable-rewards-eval.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `coordinate-ruler-perceptual-gate.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `decoy-roster-identity-gate.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `dom-action-replay-validator.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `eval-benchmark-reproducibility.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `eval-cost-estimator.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `eval-monitor-studio.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `eval-pipeline-production.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `eval-reproduction-guide.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `eval-tier-cards.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `golden-set-construction.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `grounding-pareto-frontier.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `index.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `interview-mode.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `jepa-vs-llm-eval-translation-matrix.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `jepa-world-model-latent-prediction-eval.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `judge-inter-run-consistency.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `judge-prompt-variant-comparison.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `judge-prompt-variant-matrix.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `live-3toad-moe-kv-slo.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `lora-eval-on-domain-corpus.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `memory-split-brain-and-fact-drift-gate.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `meta-mcp-tool-discovery-firewall.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `multi-agent-falsification-gates.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `multi-provider-quota-routing.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `multimodal-judge-comparison.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `multimodal-reference-purity-and-node-parity-gate.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `multimodal-temporal-qa-calibration.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `otel-genai-trace-silent-zombie.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `page.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `pass-at-k-confidence-bands.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `phd-grant-eval-crosswalk.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `playground.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `proof-matrix.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `publication-impact-timeline.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `recruiter-pack.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `safety-eval-pipeline.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `silent-gateway-quota-rot-and-canary-failover.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `test-suite-production-ledger-pollution-gate.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `test-time-compute-memory-eval.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `test-time-compute-verifier-eval.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `tradeoff-calculator.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `viewport-hitbox-margin-card.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |
| `A3` `no_breadcrumb_signal` | `vlm-computer-use-grounding.html` | no visible breadcrumb nav and no BreadcrumbList JSON-LD |

## Pages carrying a visible breadcrumb nav

| page | nav crumbs | BreadcrumbList JSON-LD | findings |
| --- | --- | --- | --- |
| `case-studies/qwen4-3toad-mtp-cache-agent914.html` | 3 (Home › Case Studies › CS 25 — Local 3-Node Qwen4 Inference Pool) | 0 | 1 |
| `case-studies/rdna4-moe-speculative-inference-failover.html` | 3 (Home › Case Studies › CS 22 — RDNA4 MoE Speculative Inference & Failover) | 0 | 1 |
| `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | 3 (Home › Case Studies › CS 26 — Real-Time Multimodal Agent Chat) | 0 | 1 |
| `case-studies/streaming-voice-vision-taint-a11y-verification.html` | 3 (Home › Case Studies › CS 24 — Streaming Voice, Vision Taint & Self-Falsified A11y) | 0 | 1 |
| `case-studies/unified-kv-vulkan-inference-recovery.html` | 3 (Home › Case Studies › CS 21 — Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery) | 0 | 1 |
| `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | 3 (Home › Case Studies › CS 23 — Zero-Flicker Viseme Motion-Graph Avatar) | 0 | 1 |

