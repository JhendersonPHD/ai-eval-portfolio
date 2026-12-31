# og image alt-text budget (W212)

schema `l3-portfolio/og-alt-text-budget/v1` v1.0.0 · read-only stdlib · presence (B1), hard cap (B2), soft budget (B3), cross-page dupes (B4), og×twitter mismatch (A1)

|census|value|
|---|---|
|alt_decls|154|
|blank_alts|0|
|image_decls|281|
|legacy_link_image_src|0|
|pages_alt_mismatch|24|
|pages_with_alt|80|
|pages_with_meta|146|

**Findings:** 66  |  **Advisories:** 112  |  **rc:** 1

- (B1) site/adversarial-guardrail-rag-eval.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/agent-index.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/agent-zombie-trace-waterfall-demo.html:13 page declares og:image but carries no non-blank og/twitter image alt
- (B1) site/architecture.html:1 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/audit-sample-deliverable.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/audit-scope-estimator.html:12 page declares og:image but carries no non-blank og/twitter image alt
- (B1) site/audit-sow.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/audit-sprint.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/audit.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/case-studies/qwen4-3toad-mtp-cache-agent914.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/case-studies/rdna4-moe-speculative-inference-failover.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/case-studies/streaming-voice-vision-taint-a11y-verification.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/case-studies/unified-kv-vulkan-inference-recovery.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/case-studies/zero-flicker-viseme-motion-graph-avatar.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/citation-entailment-pareto.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/coding-rl-verifiable-rewards-eval.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/coordinate-ruler-perceptual-gate.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (B1) site/decoy-roster-identity-gate.html:13 page declares og:image,twitter:image but carries no non-blank og/twitter image alt
- (A1) site/a11y-landmark-motion-lab.html:17 og:image:alt and twitter:image:alt differ — the same card image gets two different narrations
- (B3) site/a11y-landmark-motion-lab.html:17 og:image:alt alt is 178 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (A1) site/agent-safety-lab.html:17 og:image:alt and twitter:image:alt differ — the same card image gets two different narrations
- (B3) site/agent-safety-lab.html:17 og:image:alt alt is 170 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (A1) site/agent-trajectory-lab.html:17 og:image:alt and twitter:image:alt differ — the same card image gets two different narrations
- (B3) site/agent-trajectory-lab.html:17 og:image:alt alt is 134 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (A1) site/asset-budget-citation-lab.html:17 og:image:alt and twitter:image:alt differ — the same card image gets two different narrations
- (B3) site/asset-budget-citation-lab.html:17 og:image:alt alt is 150 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (A1) site/benchmark-playgrounds.html:17 og:image:alt and twitter:image:alt differ — the same card image gets two different narrations
- (B3) site/benchmark-playgrounds.html:17 og:image:alt alt is 194 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (B3) site/benchmark-promptdiff-telemetry-lab.html:17 og:image:alt alt is 214 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (B3) site/benchmark-promptdiff-telemetry-lab.html:22 twitter:image:alt alt is 214 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (B3) site/benchmark-repro-oss-lab.html:17 og:image:alt alt is 158 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (B3) site/benchmark-repro-oss-lab.html:22 twitter:image:alt alt is 158 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (B3) site/benchmark-seed-delta-h3-lra-pacing-lab.html:17 og:image:alt alt is 341 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (B3) site/benchmark-seed-delta-h3-lra-pacing-lab.html:22 twitter:image:alt alt is 341 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (A1) site/calibration-pareto-lab.html:17 og:image:alt and twitter:image:alt differ — the same card image gets two different narrations
- (B3) site/calibration-pareto-lab.html:17 og:image:alt alt is 159 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (B3) site/calibration-pareto-safety-eval-lab.html:17 og:image:alt alt is 172 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
- (B3) site/calibration-pareto-safety-eval-lab.html:22 twitter:image:alt alt is 172 chars: past the 125 visible-truncation soft budget, below the 420 hard cap
