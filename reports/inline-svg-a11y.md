# Inline-SVG accessibility audit

- schema: `l3-portfolio/inline-svg-a11y/v1`
- root: `site` (glob `**/*.html`)
- pages scanned: **60** (errors 0); pages with inline <svg>: **26**
- inline <svg> elements: **130** — named (role=img + name) **44**, decorative (aria-hidden/presentation) **78**, violations **8**
- findings: **8** (S1×8)
- advisories: 0 (none)

## Findings

| law | page | line | detail |
| --- | --- | --- | --- |
| `S1` `svg_missing_role` | `index.html` | 408 | <svg> at line 408 carries neither role="img" (nor presentation/none) nor aria-hidden="true" — screen-reader behaviour is undefined |
| `S1` `svg_missing_role` | `index.html` | 417 | <svg> at line 417 carries neither role="img" (nor presentation/none) nor aria-hidden="true" — screen-reader behaviour is undefined |
| `S1` `svg_missing_role` | `index.html` | 426 | <svg> at line 426 carries neither role="img" (nor presentation/none) nor aria-hidden="true" — screen-reader behaviour is undefined |
| `S1` `svg_missing_role` | `index.html` | 435 | <svg> at line 435 carries neither role="img" (nor presentation/none) nor aria-hidden="true" — screen-reader behaviour is undefined |
| `S1` `svg_missing_role` | `index.html` | 986 | <svg> at line 986 carries neither role="img" (nor presentation/none) nor aria-hidden="true" — screen-reader behaviour is undefined |
| `S1` `svg_missing_role` | `index.html` | 997 | <svg> at line 997 carries neither role="img" (nor presentation/none) nor aria-hidden="true" — screen-reader behaviour is undefined |
| `S1` `svg_missing_role` | `index.html` | 1008 | <svg> at line 1008 carries neither role="img" (nor presentation/none) nor aria-hidden="true" — screen-reader behaviour is undefined |
| `S1` `svg_missing_role` | `index.html` | 1158 | <svg> at line 1158 carries neither role="img" (nor presentation/none) nor aria-hidden="true" — screen-reader behaviour is undefined |

## Pages carrying inline <svg>

| page | svgs | named | decorative | violations |
| --- | --- | --- | --- | --- |
| `architecture.html` | 2 | 2 | 0 | 0 |
| `case-studies/qwen4-3toad-mtp-cache-agent914.html` | 8 | 5 | 3 | 0 |
| `case-studies/rdna4-moe-speculative-inference-failover.html` | 7 | 4 | 3 | 0 |
| `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | 6 | 3 | 3 | 0 |
| `case-studies/streaming-voice-vision-taint-a11y-verification.html` | 6 | 3 | 3 | 0 |
| `case-studies/unified-kv-vulkan-inference-recovery.html` | 6 | 3 | 3 | 0 |
| `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | 6 | 3 | 3 | 0 |
| `coordinate-ruler-perceptual-gate.html` | 1 | 1 | 0 | 0 |
| `decoy-roster-identity-gate.html` | 1 | 1 | 0 | 0 |
| `eval-reproduction-guide.html` | 1 | 1 | 0 | 0 |
| `grounding-pareto-frontier.html` | 1 | 1 | 0 | 0 |
| `index.html` | 68 | 0 | 60 | 8 |
| `jepa-vs-llm-eval-translation-matrix.html` | 3 | 3 | 0 | 0 |
| `memory-split-brain-and-fact-drift-gate.html` | 1 | 1 | 0 | 0 |
| `meta-mcp-tool-discovery-firewall.html` | 1 | 1 | 0 | 0 |
| `multi-agent-falsification-gates.html` | 1 | 1 | 0 | 0 |
| `multi-provider-quota-routing.html` | 1 | 1 | 0 | 0 |
| `multimodal-reference-purity-and-node-parity-gate.html` | 1 | 1 | 0 | 0 |
| `multimodal-temporal-qa-calibration.html` | 1 | 1 | 0 | 0 |
| `pass-at-k-confidence-bands.html` | 1 | 1 | 0 | 0 |
| `playground.html` | 1 | 1 | 0 | 0 |
| `recruiter-pack.html` | 2 | 2 | 0 | 0 |
| `silent-gateway-quota-rot-and-canary-failover.html` | 1 | 1 | 0 | 0 |
| `test-suite-production-ledger-pollution-gate.html` | 1 | 1 | 0 | 0 |
| `viewport-hitbox-margin-card.html` | 1 | 1 | 0 | 0 |
| `vlm-computer-use-grounding.html` | 1 | 1 | 0 | 0 |

