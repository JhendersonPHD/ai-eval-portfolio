# Open-graph social-card dimension census, per shared asset (W283)

- schema: `l3-portfolio/og-card-dim-census/v1`
- root: `site`
- pages scanned: 147 · og:image instances: 146 · unique assets: 100
- pixel signatures (usages): 1200x630 (72), 1280x704 (1), 1280x720 (72), 832x480 (1)
- **findings: 3** (errors 0, advisories 3)

Laws: C1 width / C2 height disagreement between pages sharing one asset (error); C3 hint parity drift, C4 minority pixel signature < 25% (advisory). `hint_vs_pixels` in the table is DATA — declaration truth is W326 E1's, pixels-vs-FB-floors is W405's, per-page group structure is W393's.

## Findings

- **C3 hint_parity_drift** [advisory] `media/videos/hero-project-overview-30s.webp` — dimensioned on 1 page(s) (index.html) but hinted on none of proof-matrix.html — the same card reserves a box on one share and jumps on another
- **C4 minority_signature** [advisory] `media/social/agent_zombie_trace_looping_corridor_hook.webp` — pixel signature 1280x704 covers 1/146 (1%) of dimensioned usages — minority card size
- **C4 minority_signature** [advisory] `media/videos/mcp-firewall-scan-h3-hook-12s.webp` — pixel signature 832x480 covers 1/146 (1%) of dimensioned usages — minority card size

## Asset census

| asset | pixels | bytes | pages | widths declared | heights declared |
|---|---|---|---|---|---|
| `media/hooks/cua-ruler-bench-hook-12s.webp` | 1280x720 | 36568 | 1 | — | — |
| `media/hooks/h3-video-eval-hook-12s.webp` | 1280x720 | 46720 | 1 | — | — |
| `media/reel-poster.webp` | 1280x720 | 32734 | 36 | — | — |
| `media/social/agent_zombie_trace_looping_corridor_hook.webp` | 1280x704 | 10624 | 1 | — | — |
| `media/social/og/a11y-landmark-motion-lab.png` | 1200x630 | 73798 | 1 | 1200 | 630 |
| `media/social/og/agent-safety-lab.png` | 1200x630 | 125609 | 1 | 1200 | 630 |
| `media/social/og/agent-trajectory-lab.png` | 1200x630 | 56362 | 1 | 1200 | 630 |
| `media/social/og/architecture-map.png` | 1200x630 | 93938 | 1 | 1200 | 630 |
| `media/social/og/asset-budget-citation-lab.png` | 1200x630 | 88199 | 1 | 1200 | 630 |
| `media/social/og/benchmark-playgrounds.png` | 1200x630 | 81842 | 1 | 1200 | 630 |
| `media/social/og/benchmark-promptdiff-telemetry-lab.png` | 1200x630 | 76236 | 1 | 1200 | 630 |
| `media/social/og/benchmark-repro-oss-lab.png` | 1200x630 | 61049 | 1 | 1200 | 630 |
| `media/social/og/benchmark-seed-delta-h3-lra-pacing-lab.png` | 1200x630 | 73124 | 1 | 1200 | 630 |
| `media/social/og/calibration-pareto-lab.png` | 1200x630 | 65361 | 1 | 1200 | 630 |
| `media/social/og/calibration-pareto-safety-eval-lab.png` | 1200x630 | 69029 | 1 | 1200 | 630 |
| `media/social/og/canonical-csp-keyboard-lab.png` | 1200x630 | 67638 | 1 | 1200 | 630 |
| `media/social/og/case-study-readability-lab.png` | 1200x630 | 67599 | 1 | 1200 | 630 |
| `media/social/og/case-study-taxonomy-lab.png` | 1200x630 | 120027 | 1 | 1200 | 630 |
| `media/social/og/casestudy-jsonld-atom-syndication-lab.png` | 1200x630 | 69908 | 1 | 1200 | 630 |
| `media/social/og/cli-mobile-telemetry-lab.png` | 1200x630 | 69895 | 1 | 1200 | 630 |
| `media/social/og/client-kit.png` | 1200x630 | 96488 | 1 | 1200 | 630 |
| `media/social/og/crawl-canonical-jsonld-lab.png` | 1200x630 | 89625 | 1 | 1200 | 630 |
| `media/social/og/cua-dpr-sticky-explorer.png` | 1200x630 | 92633 | 1 | 1200 | 630 |
| `media/social/og/cua-grounding-lab.png` | 1200x630 | 91274 | 1 | 1200 | 630 |
| `media/social/og/cwv-csp-print-hygiene-lab.png` | 1200x630 | 69376 | 1 | 1200 | 630 |
| `media/social/og/datalist-dialog-time-output-contrast-lab.png` | 1200x630 | 70350 | 1 | 1200 | 630 |
| `media/social/og/eval-pareto-ci-tiebreak-h3-telemetry-lab.png` | 1200x630 | 65723 | 1 | 1200 | 630 |
| `media/social/og/eval-reliability-lab.png` | 1200x630 | 79548 | 1 | 1200 | 630 |
| `media/social/og/eval-schema-transcript-lab.png` | 1200x630 | 67772 | 1 | 1200 | 630 |
| `media/social/og/exec-brief-grant-evidence-budget-lab.png` | 1200x630 | 78623 | 1 | 1200 | 630 |
| `media/social/og/grounding-overlay-lab.png` | 1200x630 | 80258 | 1 | 1200 | 630 |
| `media/social/og/h3-seam-lipsync-explorer.png` | 1200x630 | 89815 | 1 | 1200 | 630 |
| `media/social/og/hallucination-frontier-lab.png` | 1200x630 | 53325 | 1 | 1200 | 630 |
| `media/social/og/img-policy-budget-canonical-csp-videoobject-lab.png` | 1200x630 | 74233 | 1 | 1200 | 630 |
| `media/social/og/inference-economics-lab.png` | 1200x630 | 68174 | 1 | 1200 | 630 |
| `media/social/og/jepa-collapse-curve-demo.png` | 1200x630 | 87416 | 1 | 1200 | 630 |
| `media/social/og/jsonld-sitemap-readability-lab.png` | 1200x630 | 54354 | 1 | 1200 | 630 |
| `media/social/og/jsonld-social-schema-lab.png` | 1200x630 | 100834 | 1 | 1200 | 630 |
| `media/social/og/judge-drift-lab.png` | 1200x630 | 72141 | 1 | 1200 | 630 |
| `media/social/og/judge-drift-rubric-tiebreak-explorer.png` | 1200x630 | 86281 | 1 | 1200 | 630 |
| `media/social/og/kappa-calculator.png` | 1200x630 | 87760 | 1 | 1200 | 630 |
| `media/social/og/kv-slo-cliff-explorer.png` | 1200x630 | 82666 | 1 | 1200 | 630 |
| `media/social/og/kv-slo-envelope-demo.png` | 1200x630 | 81174 | 1 | 1200 | 630 |
| `media/social/og/landmark-font-og-print-anchor-governance-lab.png` | 1200x630 | 67822 | 1 | 1200 | 630 |
| `media/social/og/link-social-css-jsonld-og-inventory-lab.png` | 1200x630 | 81490 | 1 | 1200 | 630 |
| `media/social/og/media-font-budget-lab.png` | 1200x630 | 72426 | 1 | 1200 | 630 |
| `media/social/og/media-video-qa-lab.png` | 1200x630 | 69680 | 1 | 1200 | 630 |
| `media/social/og/mobile-cls-weight-a11y-lab.png` | 1200x630 | 77511 | 1 | 1200 | 630 |
| `media/social/og/og-cue-sheet-js-budget-lab.png` | 1200x630 | 71943 | 1 | 1200 | 630 |
| `media/social/og/og-jsonld-webvitals-rel-heading-css-lab.png` | 1200x630 | 76016 | 1 | 1200 | 630 |
| `media/social/og/oss-rag-cua-h3-showcase-lab.png` | 1200x630 | 84606 | 1 | 1200 | 630 |
| `media/social/og/oss-tools-hub.png` | 1200x630 | 332455 | 1 | 1200 | 630 |
| `media/social/og/oss-tools-rag-attack-matrix.png` | 1200x630 | 323630 | 1 | 1200 | 630 |
| `media/social/og/oss-tools-status.png` | 1200x630 | 334951 | 1 | 1200 | 630 |
| `media/social/og/picture-svg-srcset-figcaption-a11y-lab.png` | 1200x630 | 84418 | 1 | 1200 | 630 |
| `media/social/og/print-checklist.png` | 1200x630 | 85978 | 1 | 1200 | 630 |
| `media/social/og/print-viewport-iframe-nav-a11y-lab.png` | 1200x630 | 75387 | 1 | 1200 | 630 |
| `media/social/og/rag-fuzz-multiturn-demo.png` | 1200x630 | 90192 | 1 | 1200 | 630 |
| `media/social/og/rag-fuzz-payload-matrix-explorer.png` | 1200x630 | 84288 | 1 | 1200 | 630 |
| `media/social/og/rag-grounding-lab.png` | 1200x630 | 176231 | 1 | 1200 | 630 |
| `media/social/og/release-gate-sim.png` | 1200x630 | 84665 | 1 | 1200 | 630 |
| `media/social/og/responsive-srcset-fieldset-lab.png` | 1200x630 | 65347 | 1 | 1200 | 630 |
| `media/social/og/security-redaction-lab.png` | 1200x630 | 87579 | 1 | 1200 | 630 |
| `media/social/og/semantic-html-csp-lab.png` | 1200x630 | 75857 | 1 | 1200 | 630 |
| `media/social/og/seo-route-budget-observatory.png` | 1200x630 | 83732 | 1 | 1200 | 630 |
| `media/social/og/static-site-observatory.png` | 1200x630 | 72572 | 1 | 1200 | 630 |
| `media/social/og/svg-css-print-a11y-lab.png` | 1200x630 | 71587 | 1 | 1200 | 630 |
| `media/social/og/svg-picture-zindex-a11y-lab.png` | 1200x630 | 71735 | 1 | 1200 | 630 |
| `media/social/og/svg-table-lang-form-details-canonical-lab.png` | 1200x630 | 79895 | 1 | 1200 | 630 |
| `media/social/og/table-wrap-grid-lazy-button-type-lab.png` | 1200x630 | 81069 | 1 | 1200 | 630 |
| `media/social/og/video-og-link-aspect-lab.png` | 1200x630 | 58540 | 1 | 1200 | 630 |
| `media/social/og/video-storyboard-pareto-glossary-lab.png` | 1200x630 | 68079 | 1 | 1200 | 630 |
| `media/social/og/videos.png` | 1200x630 | 97463 | 1 | 1200 | 630 |
| `media/social/og/visual-qa-viewport-lab.png` | 1200x630 | 60406 | 1 | 1200 | 630 |
| `media/social/og/web-governance-eval-lab.png` | 1200x630 | 59907 | 1 | 1200 | 630 |
| `media/social/og/ztb-flame.png` | 1200x630 | 86236 | 1 | 1200 | 630 |
| `media/videos/adversarial-guardrail-rag-eval-30s.webp` | 1280x720 | 43446 | 2 | — | — |
| `media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp` | 1280x720 | 37066 | 2 | — | — |
| `media/videos/coding-rl-verifiable-rewards-eval-30s.webp` | 1280x720 | 43970 | 1 | — | — |
| `media/videos/cs16-cua-grounding-30s.webp` | 1280x720 | 35202 | 1 | — | — |
| `media/videos/eval-benchmark-reproducibility-30s.webp` | 1280x720 | 33570 | 2 | — | — |
| `media/videos/eval-monitor-studio-30s.webp` | 1280x720 | 41812 | 3 | — | — |
| `media/videos/eval-pipeline-production-30s.webp` | 1280x720 | 34954 | 1 | — | — |
| `media/videos/hero-project-overview-30s.webp` | 1280x720 | 31400 | 2 | 1200 | 630 |
| `media/videos/jepa-vs-llm-eval-translation-matrix-30s.webp` | 1280x720 | 43692 | 1 | — | — |
| `media/videos/jepa-world-model-latent-prediction-eval-30s.webp` | 1280x720 | 36748 | 2 | — | — |
| `media/videos/lora-eval-on-domain-corpus-30s.webp` | 1280x720 | 33306 | 1 | — | — |
| `media/videos/mcp-firewall-scan-h3-hook-12s.webp` | 832x480 | 37040 | 1 | 1200 | 630 |
| `media/videos/meta-mcp-tool-discovery-firewall-30s.webp` | 1280x720 | 51420 | 1 | — | — |
| `media/videos/multi-agent-falsification-gates-30s.webp` | 1280x720 | 51672 | 1 | — | — |
| `media/videos/otel-genai-trace-silent-zombie-30s.webp` | 1280x720 | 46886 | 3 | — | — |
| `media/videos/qwen4-3toad-mtp-cache-agent914-30s.webp` | 1280x720 | 38156 | 1 | — | — |
| `media/videos/rdna4-moe-speculative-inference-failover-30s.webp` | 1280x720 | 35140 | 2 | — | — |
| `media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.webp` | 1280x720 | 37298 | 1 | — | — |
| `media/videos/safety-eval-pipeline-30s.webp` | 1280x720 | 43180 | 1 | — | — |
| `media/videos/streaming-voice-vision-taint-a11y-verification-30s.webp` | 1280x720 | 31226 | 1 | — | — |
| `media/videos/test-time-compute-memory-eval-30s.webp` | 1280x720 | 32592 | 1 | — | — |
| `media/videos/test-time-compute-verifier-eval-30s.webp` | 1280x720 | 32902 | 1 | — | — |
| `media/videos/unified-kv-vulkan-inference-recovery-30s.webp` | 1280x720 | 32920 | 1 | — | — |
| `media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp` | 1280x720 | 25130 | 2 | — | — |
