# Accessibility Label Audit (HTML -> MD)

schema: l3-portfolio/accessibility-label-audit/v1
site_root: /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site
pages_audited: 56
findings: 27 (clean: false)

## Findings by kind

| kind | law | count |
|---|---|---|
| video_label_missing | A2 | 27 |

## Findings

| file | law | kind | line | detail |
|---|---|---|---|---|
| adversarial-prompt-multimodal-injection-guardrail-precision-recall.html | A2 | video_label_missing | 64 | video poster=media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp has no aria-label/aria-labelledby |
| case-studies/qwen4-3toad-mtp-cache-agent914.html | A2 | video_label_missing | 126 | video poster=../media/videos/qwen4-3toad-mtp-cache-agent914-30s.webp has no aria-label/aria-labelledby |
| case-studies/rdna4-moe-speculative-inference-failover.html | A2 | video_label_missing | 107 | video poster=../media/videos/rdna4-moe-speculative-inference-failover-30s.webp has no aria-label/aria-labelledby |
| case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html | A2 | video_label_missing | 124 | video poster=../media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.webp has no aria-label/aria-labelledby |
| case-studies/streaming-voice-vision-taint-a11y-verification.html | A2 | video_label_missing | 128 | video poster=../media/videos/streaming-voice-vision-taint-a11y-verification-30s.webp has no aria-label/aria-labelledby |
| case-studies/unified-kv-vulkan-inference-recovery.html | A2 | video_label_missing | 117 | video poster=../media/videos/unified-kv-vulkan-inference-recovery-30s.webp has no aria-label/aria-labelledby |
| case-studies/zero-flicker-viseme-motion-graph-avatar.html | A2 | video_label_missing | 124 | video poster=../media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp has no aria-label/aria-labelledby |
| eval-benchmark-reproducibility.html | A2 | video_label_missing | 83 | video poster=media/videos/eval-benchmark-reproducibility-30s.webp has no aria-label/aria-labelledby |
| eval-pipeline-production.html | A2 | video_label_missing | 83 | video poster=media/videos/eval-pipeline-production-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 115 | video poster=media/reel-poster.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 156 | video poster=media/videos/hero-project-overview-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 172 | video poster=media/videos/cs16-cua-grounding-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 188 | video poster=media/videos/eval-benchmark-reproducibility-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 204 | video poster=media/videos/eval-pipeline-production-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 220 | video poster=media/videos/lora-eval-on-domain-corpus-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 236 | video poster=media/videos/test-time-compute-memory-eval-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 252 | video poster=media/videos/test-time-compute-verifier-eval-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 268 | video poster=media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 284 | video poster=media/videos/unified-kv-vulkan-inference-recovery-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 300 | video poster=media/videos/rdna4-moe-speculative-inference-failover-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 316 | video poster=media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 332 | video poster=media/videos/streaming-voice-vision-taint-a11y-verification-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 348 | video poster=media/videos/qwen4-3toad-mtp-cache-agent914-30s.webp has no aria-label/aria-labelledby |
| index.html | A2 | video_label_missing | 364 | video poster=media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.webp has no aria-label/aria-labelledby |
| lora-eval-on-domain-corpus.html | A2 | video_label_missing | 83 | video poster=media/videos/lora-eval-on-domain-corpus-30s.webp has no aria-label/aria-labelledby |
| test-time-compute-memory-eval.html | A2 | video_label_missing | 64 | video poster=media/videos/test-time-compute-memory-eval-30s.webp has no aria-label/aria-labelledby |
| test-time-compute-verifier-eval.html | A2 | video_label_missing | 64 | video poster=media/videos/test-time-compute-verifier-eval-30s.webp has no aria-label/aria-labelledby |

## Laws

- A1 alt — every <img> carries a non-missing alt; alt="" is legal decorative; whitespace-only alt is ambiguous (img_alt_blank).
- A2 video-label — every <video> shell carries aria-label or aria-labelledby (video_label_missing).
- A3 headings — every <h1>-<h6> subtree accumulates non-whitespace text (heading_empty).
- A4 names — every <a>/<button> accumulates a non-empty accessible name (text, descendant img alt, aria-label/aria-labelledby); every aria-labelledby token resolves to a same-page id.

WCAG 2.1 SC 1.1.1 / 2.4.6 / 4.1.2. Complements check_a11y_headings.py (W177 outline laws: h1-single, heading-skip, landmarks).
