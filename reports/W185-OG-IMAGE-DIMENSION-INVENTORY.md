# OG:image dimension inventory (W185)

Schema `l3-portfolio/og-image-dimension-report/v1` · root `site` · read-only, stdlib, deterministic, strictly SFW. This is an INVENTORY join (declared og:image block vs header-decoded real pixels); verdict laws live in the owner CLIs listed under Ownership below.

## Summary

| metric | value |
|---|---|
| pages scanned | 137 |
| pages with og image | 136 |
| og image instances | 136 |
| unique assets | 91 |
| assets resolved | 136 |
| assets missing | 0 |
| assets undecoded | 0 |
| with declared wh | 64 |
| without declared wh | 72 |
| hint matches | 64 |
| hint mismatches | 0 |
| hint unjudged | 72 |
| with declared type | 64 |
| with declared alt | 70 |
| max asset bytes | 334951 |

- extensions: `{".png": 64, ".webp": 72}`
- size classes: `{"1200x630": 64, "1280x704": 1, "1280x720": 71}`

## Per-page inventory

| page | line | asset | declared | actual | ratio | hint=pixels? | type | alt | bytes |
|---|---|---|---|---|---|---|---|---|---|
| a11y-landmark-motion-lab.html | 13 | `media/social/og/a11y-landmark-motion-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 73798 |
| adversarial-guardrail-rag-eval.html | 13 | `media/videos/adversarial-guardrail-rag-eval-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 43446 |
| adversarial-prompt-multimodal-injection-guardrail-precision-recall.html | 13 | `media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 37066 |
| agent-index.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| agent-safety-lab.html | 13 | `media/social/og/agent-safety-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 125609 |
| agent-trajectory-lab.html | 13 | `media/social/og/agent-trajectory-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 56362 |
| agent-zombie-trace-walkthrough.html | 13 | `media/videos/otel-genai-trace-silent-zombie-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | yes | 46886 |
| agent-zombie-trace-waterfall-demo.html | 13 | `media/videos/otel-genai-trace-silent-zombie-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 46886 |
| architecture-map.html | 13 | `media/social/og/architecture-map.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 93938 |
| architecture.html | 1 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| asset-budget-citation-lab.html | 13 | `media/social/og/asset-budget-citation-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 88199 |
| audit-sample-deliverable.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| audit-scope-estimator.html | 12 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| audit-sow.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| audit-sprint.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| audit.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| benchmark-playgrounds.html | 13 | `media/social/og/benchmark-playgrounds.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 81842 |
| benchmark-promptdiff-telemetry-lab.html | 13 | `media/social/og/benchmark-promptdiff-telemetry-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 76236 |
| benchmark-repro-oss-lab.html | 13 | `media/social/og/benchmark-repro-oss-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 61049 |
| calibration-pareto-lab.html | 13 | `media/social/og/calibration-pareto-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 65361 |
| calibration-pareto-safety-eval-lab.html | 13 | `media/social/og/calibration-pareto-safety-eval-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 69029 |
| canonical-csp-keyboard-lab.html | 13 | `media/social/og/canonical-csp-keyboard-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 67638 |
| case-studies/qwen4-3toad-mtp-cache-agent914.html | 13 | `media/videos/qwen4-3toad-mtp-cache-agent914-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 38156 |
| case-studies/rdna4-moe-speculative-inference-failover.html | 13 | `media/videos/rdna4-moe-speculative-inference-failover-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 35140 |
| case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html | 13 | `media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 37298 |
| case-studies/streaming-voice-vision-taint-a11y-verification.html | 13 | `media/videos/streaming-voice-vision-taint-a11y-verification-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 31226 |
| case-studies/unified-kv-vulkan-inference-recovery.html | 13 | `media/videos/unified-kv-vulkan-inference-recovery-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32920 |
| case-studies/zero-flicker-viseme-motion-graph-avatar.html | 13 | `media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 25130 |
| case-study-readability-lab.html | 13 | `media/social/og/case-study-readability-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 67599 |
| case-study-taxonomy-lab.html | 13 | `media/social/og/case-study-taxonomy-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 120027 |
| casestudy-jsonld-atom-syndication-lab.html | 13 | `media/social/og/casestudy-jsonld-atom-syndication-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 69908 |
| citation-entailment-pareto.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| cli-mobile-telemetry-lab.html | 13 | `media/social/og/cli-mobile-telemetry-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 69895 |
| client-kit.html | 13 | `media/social/og/client-kit.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 96488 |
| coding-rl-verifiable-rewards-eval.html | 13 | `media/videos/coding-rl-verifiable-rewards-eval-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 43970 |
| coordinate-ruler-perceptual-gate.html | 13 | `media/videos/cs16-cua-grounding-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 35202 |
| crawl-canonical-jsonld-lab.html | 13 | `media/social/og/crawl-canonical-jsonld-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 89625 |
| cua-dpr-sticky-explorer.html | 13 | `media/social/og/cua-dpr-sticky-explorer.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 92633 |
| cua-grounding-lab.html | 13 | `media/social/og/cua-grounding-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 91274 |
| cua-ruler-bench-walkthrough.html | 13 | `media/hooks/cua-ruler-bench-hook-12s.webp` | - | 1280x720 | 1.7778 | n/j | - | yes | 36568 |
| cwv-csp-print-hygiene-lab.html | 13 | `media/social/og/cwv-csp-print-hygiene-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 69376 |
| decoy-roster-identity-gate.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| dom-action-replay-validator.html | 12 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| eval-benchmark-reproducibility.html | 13 | `media/videos/eval-benchmark-reproducibility-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 33570 |
| eval-cost-estimator.html | 12 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| eval-drift-judge-bias-explorer.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| eval-monitor-studio.html | 13 | `media/videos/eval-monitor-studio-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 41812 |
| eval-pipeline-production.html | 13 | `media/videos/eval-pipeline-production-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 34954 |
| eval-reliability-lab.html | 13 | `media/social/og/eval-reliability-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 79548 |
| eval-reproduction-guide.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| eval-schema-transcript-lab.html | 13 | `media/social/og/eval-schema-transcript-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 67772 |
| eval-tier-cards.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| exec-brief-grant-evidence-budget-lab.html | 13 | `media/social/og/exec-brief-grant-evidence-budget-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 78623 |
| golden-set-construction.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| grounding-overlay-lab.html | 13 | `media/social/og/grounding-overlay-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 80258 |
| grounding-pareto-frontier.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| h3-clip-showcase.html | 13 | `media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 25130 |
| h3-seam-lipsync-explorer.html | 15 | `media/social/og/h3-seam-lipsync-explorer.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 89815 |
| h3-social-gallery.html | 13 | `media/social/agent_zombie_trace_looping_corridor_hook.webp` | - | 1280x704 | 1.8182 | n/j | - | no | 10624 |
| h3-video-eval-walkthrough.html | 13 | `media/hooks/h3-video-eval-hook-12s.webp` | - | 1280x720 | 1.7778 | n/j | - | yes | 46720 |
| hallucination-frontier-lab.html | 13 | `media/social/og/hallucination-frontier-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 53325 |
| index.html | 13 | `media/social/og/index.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 89255 |
| inference-economics-lab.html | 13 | `media/social/og/inference-economics-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 68174 |
| interview-mode.html | 1 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| jepa-collapse-curve-demo.html | 13 | `media/social/og/jepa-collapse-curve-demo.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 87416 |
| jepa-occlusion-probe-walkthrough.html | 13 | `media/videos/jepa-world-model-latent-prediction-eval-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | yes | 36748 |
| jepa-vs-llm-eval-translation-matrix.html | 12 | `media/videos/jepa-vs-llm-eval-translation-matrix-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 43692 |
| jepa-world-model-latent-prediction-eval.html | 13 | `media/videos/jepa-world-model-latent-prediction-eval-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 36748 |
| jsonld-sitemap-readability-lab.html | 13 | `media/social/og/jsonld-sitemap-readability-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 54354 |
| jsonld-social-schema-lab.html | 13 | `media/social/og/jsonld-social-schema-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 100834 |
| judge-drift-check-walkthrough.html | 13 | `media/videos/eval-monitor-studio-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | yes | 41812 |
| judge-drift-kappa-demo.html | 13 | `media/videos/eval-benchmark-reproducibility-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 33570 |
| judge-drift-lab.html | 13 | `media/social/og/judge-drift-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 72141 |
| judge-drift-rubric-tiebreak-explorer.html | 13 | `media/social/og/judge-drift-rubric-tiebreak-explorer.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 86281 |
| judge-inter-run-consistency.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| judge-prompt-variant-comparison.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| judge-prompt-variant-matrix.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| kappa-calculator.html | 12 | `media/social/og/kappa-calculator.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 87760 |
| kv-slo-cliff-explorer.html | 15 | `media/social/og/kv-slo-cliff-explorer.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 82666 |
| kv-slo-envelope-demo.html | 13 | `media/social/og/kv-slo-envelope-demo.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 81174 |
| kv-slo-simulator.html | 13 | `media/videos/rdna4-moe-speculative-inference-failover-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 35140 |
| live-3toad-moe-kv-slo.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| lora-eval-on-domain-corpus.html | 13 | `media/videos/lora-eval-on-domain-corpus-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 33306 |
| mcp-firewall-scan-walkthrough.html | 13 | `media/social/og/mcp-firewall-scan-walkthrough.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 330266 |
| media-font-budget-lab.html | 13 | `media/social/og/media-font-budget-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 72426 |
| media-video-qa-lab.html | 13 | `media/social/og/media-video-qa-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 69680 |
| memory-split-brain-and-fact-drift-gate.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| meta-mcp-tool-discovery-firewall.html | 13 | `media/videos/meta-mcp-tool-discovery-firewall-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 51420 |
| mobile-cls-weight-a11y-lab.html | 13 | `media/social/og/mobile-cls-weight-a11y-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 77511 |
| multi-agent-falsification-gates.html | 13 | `media/videos/multi-agent-falsification-gates-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 51672 |
| multi-provider-quota-routing.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| multimodal-judge-comparison.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| multimodal-reference-purity-and-node-parity-gate.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| multimodal-temporal-qa-calibration.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| og-cue-sheet-js-budget-lab.html | 13 | `media/social/og/og-cue-sheet-js-budget-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 71943 |
| oss-tools/rag-injection-fuzz/rag-attack-matrix.html | 13 | `media/social/og/oss-tools-rag-attack-matrix.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 323630 |
| oss-tools/status.html | 13 | `media/social/og/oss-tools-status.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 334951 |
| oss-tools-hub.html | 13 | `media/social/og/oss-tools-hub.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 332455 |
| otel-genai-trace-silent-zombie.html | 13 | `media/videos/otel-genai-trace-silent-zombie-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 46886 |
| pass-at-k-confidence-bands.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| phd-grant-eval-crosswalk.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| playground.html | 1 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| print-checklist.html | 13 | `media/social/og/print-checklist.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 85978 |
| print-viewport-iframe-nav-a11y-lab.html | 13 | `media/social/og/print-viewport-iframe-nav-a11y-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 75387 |
| proof-matrix.html | 1 | `media/videos/hero-project-overview-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 31400 |
| publication-impact-timeline.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| rag-attack-matrix.html | 13 | `media/videos/adversarial-guardrail-rag-eval-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 43446 |
| rag-fuzz-multiturn-demo.html | 13 | `media/social/og/rag-fuzz-multiturn-demo.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 90192 |
| rag-fuzz-payload-matrix-explorer.html | 15 | `media/social/og/rag-fuzz-payload-matrix-explorer.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 84288 |
| rag-fuzz-playground.html | 13 | `media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 37066 |
| rag-grounding-lab.html | 13 | `media/social/og/rag-grounding-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 176231 |
| rag-injection-fuzz-walkthrough.html | 13 | `media/videos/eval-monitor-studio-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | yes | 41812 |
| recruiter-pack.html | 1 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| release-gate-sim.html | 13 | `media/social/og/release-gate-sim.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 84665 |
| responsive-srcset-fieldset-lab.html | 13 | `media/social/og/responsive-srcset-fieldset-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 65347 |
| safety-eval-pipeline.html | 13 | `media/videos/safety-eval-pipeline-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 43180 |
| security-redaction-lab.html | 13 | `media/social/og/security-redaction-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 87579 |
| semantic-html-csp-lab.html | 13 | `media/social/og/semantic-html-csp-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 75857 |
| seo-route-budget-observatory.html | 13 | `media/social/og/seo-route-budget-observatory.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 83732 |
| silent-gateway-quota-rot-and-canary-failover.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| static-site-observatory.html | 13 | `media/social/og/static-site-observatory.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 72572 |
| svg-css-print-a11y-lab.html | 13 | `media/social/og/svg-css-print-a11y-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 71587 |
| svg-picture-zindex-a11y-lab.html | 13 | `media/social/og/svg-picture-zindex-a11y-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 71735 |
| svg-table-lang-form-details-canonical-lab.html | 13 | `media/social/og/svg-table-lang-form-details-canonical-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 79895 |
| test-suite-production-ledger-pollution-gate.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| test-time-compute-memory-eval.html | 13 | `media/videos/test-time-compute-memory-eval-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32592 |
| test-time-compute-verifier-eval.html | 13 | `media/videos/test-time-compute-verifier-eval-30s.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32902 |
| tradeoff-calculator.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| video-og-link-aspect-lab.html | 13 | `media/social/og/video-og-link-aspect-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 58540 |
| video-storyboard-pareto-glossary-lab.html | 13 | `media/social/og/video-storyboard-pareto-glossary-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 68079 |
| videos.html | 13 | `media/social/og/videos.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 97463 |
| viewport-hitbox-margin-card.html | 12 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| visual-qa-viewport-lab.html | 13 | `media/social/og/visual-qa-viewport-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 60406 |
| vlm-computer-use-grounding.html | 13 | `media/reel-poster.webp` | - | 1280x720 | 1.7778 | n/j | - | no | 32734 |
| web-governance-eval-lab.html | 13 | `media/social/og/web-governance-eval-lab.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 59907 |
| ztb-flame.html | 13 | `media/social/og/ztb-flame.png` | 1200x630 | 1200x630 | 1.9048 | yes | image/png | yes | 86236 |

## Unique assets

91 distinct files.

- `media/hooks/cua-ruler-bench-hook-12s.webp` — 1280x720 (1.7778, 36568 bytes) — 1 page instance(s)
- `media/hooks/h3-video-eval-hook-12s.webp` — 1280x720 (1.7778, 46720 bytes) — 1 page instance(s)
- `media/reel-poster.webp` — 1280x720 (1.7778, 32734 bytes) — 36 page instance(s)
- `media/social/agent_zombie_trace_looping_corridor_hook.webp` — 1280x704 (1.8182, 10624 bytes) — 1 page instance(s)
- `media/social/og/a11y-landmark-motion-lab.png` — 1200x630 (1.9048, 73798 bytes) — 1 page instance(s)
- `media/social/og/agent-safety-lab.png` — 1200x630 (1.9048, 125609 bytes) — 1 page instance(s)
- `media/social/og/agent-trajectory-lab.png` — 1200x630 (1.9048, 56362 bytes) — 1 page instance(s)
- `media/social/og/architecture-map.png` — 1200x630 (1.9048, 93938 bytes) — 1 page instance(s)
- `media/social/og/asset-budget-citation-lab.png` — 1200x630 (1.9048, 88199 bytes) — 1 page instance(s)
- `media/social/og/benchmark-playgrounds.png` — 1200x630 (1.9048, 81842 bytes) — 1 page instance(s)
- `media/social/og/benchmark-promptdiff-telemetry-lab.png` — 1200x630 (1.9048, 76236 bytes) — 1 page instance(s)
- `media/social/og/benchmark-repro-oss-lab.png` — 1200x630 (1.9048, 61049 bytes) — 1 page instance(s)
- `media/social/og/calibration-pareto-lab.png` — 1200x630 (1.9048, 65361 bytes) — 1 page instance(s)
- `media/social/og/calibration-pareto-safety-eval-lab.png` — 1200x630 (1.9048, 69029 bytes) — 1 page instance(s)
- `media/social/og/canonical-csp-keyboard-lab.png` — 1200x630 (1.9048, 67638 bytes) — 1 page instance(s)
- `media/social/og/case-study-readability-lab.png` — 1200x630 (1.9048, 67599 bytes) — 1 page instance(s)
- `media/social/og/case-study-taxonomy-lab.png` — 1200x630 (1.9048, 120027 bytes) — 1 page instance(s)
- `media/social/og/casestudy-jsonld-atom-syndication-lab.png` — 1200x630 (1.9048, 69908 bytes) — 1 page instance(s)
- `media/social/og/cli-mobile-telemetry-lab.png` — 1200x630 (1.9048, 69895 bytes) — 1 page instance(s)
- `media/social/og/client-kit.png` — 1200x630 (1.9048, 96488 bytes) — 1 page instance(s)
- `media/social/og/crawl-canonical-jsonld-lab.png` — 1200x630 (1.9048, 89625 bytes) — 1 page instance(s)
- `media/social/og/cua-dpr-sticky-explorer.png` — 1200x630 (1.9048, 92633 bytes) — 1 page instance(s)
- `media/social/og/cua-grounding-lab.png` — 1200x630 (1.9048, 91274 bytes) — 1 page instance(s)
- `media/social/og/cwv-csp-print-hygiene-lab.png` — 1200x630 (1.9048, 69376 bytes) — 1 page instance(s)
- `media/social/og/eval-reliability-lab.png` — 1200x630 (1.9048, 79548 bytes) — 1 page instance(s)
- `media/social/og/eval-schema-transcript-lab.png` — 1200x630 (1.9048, 67772 bytes) — 1 page instance(s)
- `media/social/og/exec-brief-grant-evidence-budget-lab.png` — 1200x630 (1.9048, 78623 bytes) — 1 page instance(s)
- `media/social/og/grounding-overlay-lab.png` — 1200x630 (1.9048, 80258 bytes) — 1 page instance(s)
- `media/social/og/h3-seam-lipsync-explorer.png` — 1200x630 (1.9048, 89815 bytes) — 1 page instance(s)
- `media/social/og/hallucination-frontier-lab.png` — 1200x630 (1.9048, 53325 bytes) — 1 page instance(s)
- `media/social/og/index.png` — 1200x630 (1.9048, 89255 bytes) — 1 page instance(s)
- `media/social/og/inference-economics-lab.png` — 1200x630 (1.9048, 68174 bytes) — 1 page instance(s)
- `media/social/og/jepa-collapse-curve-demo.png` — 1200x630 (1.9048, 87416 bytes) — 1 page instance(s)
- `media/social/og/jsonld-sitemap-readability-lab.png` — 1200x630 (1.9048, 54354 bytes) — 1 page instance(s)
- `media/social/og/jsonld-social-schema-lab.png` — 1200x630 (1.9048, 100834 bytes) — 1 page instance(s)
- `media/social/og/judge-drift-lab.png` — 1200x630 (1.9048, 72141 bytes) — 1 page instance(s)
- `media/social/og/judge-drift-rubric-tiebreak-explorer.png` — 1200x630 (1.9048, 86281 bytes) — 1 page instance(s)
- `media/social/og/kappa-calculator.png` — 1200x630 (1.9048, 87760 bytes) — 1 page instance(s)
- `media/social/og/kv-slo-cliff-explorer.png` — 1200x630 (1.9048, 82666 bytes) — 1 page instance(s)
- `media/social/og/kv-slo-envelope-demo.png` — 1200x630 (1.9048, 81174 bytes) — 1 page instance(s)
- `media/social/og/mcp-firewall-scan-walkthrough.png` — 1200x630 (1.9048, 330266 bytes) — 1 page instance(s)
- `media/social/og/media-font-budget-lab.png` — 1200x630 (1.9048, 72426 bytes) — 1 page instance(s)
- `media/social/og/media-video-qa-lab.png` — 1200x630 (1.9048, 69680 bytes) — 1 page instance(s)
- `media/social/og/mobile-cls-weight-a11y-lab.png` — 1200x630 (1.9048, 77511 bytes) — 1 page instance(s)
- `media/social/og/og-cue-sheet-js-budget-lab.png` — 1200x630 (1.9048, 71943 bytes) — 1 page instance(s)
- `media/social/og/oss-tools-hub.png` — 1200x630 (1.9048, 332455 bytes) — 1 page instance(s)
- `media/social/og/oss-tools-rag-attack-matrix.png` — 1200x630 (1.9048, 323630 bytes) — 1 page instance(s)
- `media/social/og/oss-tools-status.png` — 1200x630 (1.9048, 334951 bytes) — 1 page instance(s)
- `media/social/og/print-checklist.png` — 1200x630 (1.9048, 85978 bytes) — 1 page instance(s)
- `media/social/og/print-viewport-iframe-nav-a11y-lab.png` — 1200x630 (1.9048, 75387 bytes) — 1 page instance(s)
- `media/social/og/rag-fuzz-multiturn-demo.png` — 1200x630 (1.9048, 90192 bytes) — 1 page instance(s)
- `media/social/og/rag-fuzz-payload-matrix-explorer.png` — 1200x630 (1.9048, 84288 bytes) — 1 page instance(s)
- `media/social/og/rag-grounding-lab.png` — 1200x630 (1.9048, 176231 bytes) — 1 page instance(s)
- `media/social/og/release-gate-sim.png` — 1200x630 (1.9048, 84665 bytes) — 1 page instance(s)
- `media/social/og/responsive-srcset-fieldset-lab.png` — 1200x630 (1.9048, 65347 bytes) — 1 page instance(s)
- `media/social/og/security-redaction-lab.png` — 1200x630 (1.9048, 87579 bytes) — 1 page instance(s)
- `media/social/og/semantic-html-csp-lab.png` — 1200x630 (1.9048, 75857 bytes) — 1 page instance(s)
- `media/social/og/seo-route-budget-observatory.png` — 1200x630 (1.9048, 83732 bytes) — 1 page instance(s)
- `media/social/og/static-site-observatory.png` — 1200x630 (1.9048, 72572 bytes) — 1 page instance(s)
- `media/social/og/svg-css-print-a11y-lab.png` — 1200x630 (1.9048, 71587 bytes) — 1 page instance(s)
- `media/social/og/svg-picture-zindex-a11y-lab.png` — 1200x630 (1.9048, 71735 bytes) — 1 page instance(s)
- `media/social/og/svg-table-lang-form-details-canonical-lab.png` — 1200x630 (1.9048, 79895 bytes) — 1 page instance(s)
- `media/social/og/video-og-link-aspect-lab.png` — 1200x630 (1.9048, 58540 bytes) — 1 page instance(s)
- `media/social/og/video-storyboard-pareto-glossary-lab.png` — 1200x630 (1.9048, 68079 bytes) — 1 page instance(s)
- `media/social/og/videos.png` — 1200x630 (1.9048, 97463 bytes) — 1 page instance(s)
- `media/social/og/visual-qa-viewport-lab.png` — 1200x630 (1.9048, 60406 bytes) — 1 page instance(s)
- `media/social/og/web-governance-eval-lab.png` — 1200x630 (1.9048, 59907 bytes) — 1 page instance(s)
- `media/social/og/ztb-flame.png` — 1200x630 (1.9048, 86236 bytes) — 1 page instance(s)
- `media/videos/adversarial-guardrail-rag-eval-30s.webp` — 1280x720 (1.7778, 43446 bytes) — 2 page instance(s)
- `media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp` — 1280x720 (1.7778, 37066 bytes) — 2 page instance(s)
- `media/videos/coding-rl-verifiable-rewards-eval-30s.webp` — 1280x720 (1.7778, 43970 bytes) — 1 page instance(s)
- `media/videos/cs16-cua-grounding-30s.webp` — 1280x720 (1.7778, 35202 bytes) — 1 page instance(s)
- `media/videos/eval-benchmark-reproducibility-30s.webp` — 1280x720 (1.7778, 33570 bytes) — 2 page instance(s)
- `media/videos/eval-monitor-studio-30s.webp` — 1280x720 (1.7778, 41812 bytes) — 3 page instance(s)
- `media/videos/eval-pipeline-production-30s.webp` — 1280x720 (1.7778, 34954 bytes) — 1 page instance(s)
- `media/videos/hero-project-overview-30s.webp` — 1280x720 (1.7778, 31400 bytes) — 1 page instance(s)
- `media/videos/jepa-vs-llm-eval-translation-matrix-30s.webp` — 1280x720 (1.7778, 43692 bytes) — 1 page instance(s)
- `media/videos/jepa-world-model-latent-prediction-eval-30s.webp` — 1280x720 (1.7778, 36748 bytes) — 2 page instance(s)
- `media/videos/lora-eval-on-domain-corpus-30s.webp` — 1280x720 (1.7778, 33306 bytes) — 1 page instance(s)
- `media/videos/meta-mcp-tool-discovery-firewall-30s.webp` — 1280x720 (1.7778, 51420 bytes) — 1 page instance(s)
- `media/videos/multi-agent-falsification-gates-30s.webp` — 1280x720 (1.7778, 51672 bytes) — 1 page instance(s)
- `media/videos/otel-genai-trace-silent-zombie-30s.webp` — 1280x720 (1.7778, 46886 bytes) — 3 page instance(s)
- `media/videos/qwen4-3toad-mtp-cache-agent914-30s.webp` — 1280x720 (1.7778, 38156 bytes) — 1 page instance(s)
- `media/videos/rdna4-moe-speculative-inference-failover-30s.webp` — 1280x720 (1.7778, 35140 bytes) — 2 page instance(s)
- `media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.webp` — 1280x720 (1.7778, 37298 bytes) — 1 page instance(s)
- `media/videos/safety-eval-pipeline-30s.webp` — 1280x720 (1.7778, 43180 bytes) — 1 page instance(s)
- `media/videos/streaming-voice-vision-taint-a11y-verification-30s.webp` — 1280x720 (1.7778, 31226 bytes) — 1 page instance(s)
- `media/videos/test-time-compute-memory-eval-30s.webp` — 1280x720 (1.7778, 32592 bytes) — 1 page instance(s)
- `media/videos/test-time-compute-verifier-eval-30s.webp` — 1280x720 (1.7778, 32902 bytes) — 1 page instance(s)
- `media/videos/unified-kv-vulkan-inference-recovery-30s.webp` — 1280x720 (1.7778, 32920 bytes) — 1 page instance(s)
- `media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp` — 1280x720 (1.7778, 25130 bytes) — 2 page instance(s)

## Ownership (no law duplication)

- pixels vs FB floors: `scripts/check_og_image_dims.py` (G1-G9).
- pixels vs 1200x630 guideline: `scripts/open_graph_image_dims_cli.py` (H1-H4).
- declared-hint truth as PASS/FAIL: `scripts/social_card_declaration_integrity_cli.py` (E1).
- asset bytes/format/ratio vs twitter:card type: `scripts/check_social_card_image_assets.py` (A1-A8/B1).
- presence/parity: W293/W343/W258/W327/W170 card CLIs.

## Sources

- https://ogp.me/ — og:image:width/:height/:alt declared surfaces.
- https://developers.facebook.com/documentation/sharing/webmasters/images/ — 1200x630 / 600x314 / 200x200.
- https://www.opengraph.to/articles/missing-image-dimensions — layout-before-fetch rationale.
- https://og-image.org/learn/og-image-size — 1200x630 convention.
