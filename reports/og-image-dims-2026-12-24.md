# Portfolio og:image dimension audit (mm2 W101)

Schema: `l3-portfolio/og-image-dims/v1` · pages 89 · unique og:image assets 28 · errors 14 · advisories 4

Targets (live-cited): FB hi-res 1200x630, min usable 600x314, hard floor 200x200, ratio ~1.91:1 — developers.facebook.com/documentation/sharing/webmasters/images · ogp.me

## Assets (unique)

| asset | exists | dims | ratio | pages |
|---|---|---|---|---|
| `media/hooks/cua-ruler-bench-hook-12s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/hooks/h3-video-eval-hook-12s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/reel-poster.webp` | y | 1280x720 | 1.78 | 36 |
| `media/social/agent_zombie_trace_looping_corridor_hook.webp` | y | 1280x704 | 1.82 | 1 |
| `media/videos/adversarial-guardrail-rag-eval-30s.webp` | y | 1280x720 | 1.78 | 2 |
| `media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp` | y | 1280x720 | 1.78 | 2 |
| `media/videos/coding-rl-verifiable-rewards-eval-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/cs16-cua-grounding-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/eval-benchmark-reproducibility-30s.webp` | y | 1280x720 | 1.78 | 2 |
| `media/videos/eval-monitor-studio-30s.webp` | y | 1280x720 | 1.78 | 3 |
| `media/videos/eval-pipeline-production-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/hero-project-overview-30s.webp` | y | 1280x720 | 1.78 | 2 |
| `media/videos/jepa-vs-llm-eval-translation-matrix-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/jepa-world-model-latent-prediction-eval-30s.webp` | y | 1280x720 | 1.78 | 2 |
| `media/videos/lora-eval-on-domain-corpus-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/mcp-firewall-scan-h3-hook-12s.webp` | y | 832x480 | 1.73 | 2 |
| `media/videos/meta-mcp-tool-discovery-firewall-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/multi-agent-falsification-gates-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/otel-genai-trace-silent-zombie-30s.webp` | y | 1280x720 | 1.78 | 3 |
| `media/videos/qwen4-3toad-mtp-cache-agent914-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/rdna4-moe-speculative-inference-failover-30s.webp` | y | 1280x720 | 1.78 | 2 |
| `media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/safety-eval-pipeline-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/streaming-voice-vision-taint-a11y-verification-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/test-time-compute-memory-eval-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/test-time-compute-verifier-eval-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/unified-kv-vulkan-inference-recovery-30s.webp` | y | 1280x720 | 1.78 | 1 |
| `media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp` | y | 1280x720 | 1.78 | 2 |

## Findings

| page | line | law | detail |
|---|---|---|---|
| `architecture-map.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `cua-dpr-sticky-explorer.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `h3-seam-lipsync-explorer.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `jepa-collapse-curve-demo.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `judge-drift-rubric-tiebreak-explorer.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `kv-slo-cliff-explorer.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `kv-slo-envelope-demo.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `mcp-firewall-scan-walkthrough.html` | 13 | G7 og_not_hi_res | 832x480 < 1200x630 (media/videos/mcp-firewall-scan-h3-hook-12s.webp) |
| `mcp-firewall-scan-walkthrough.html` | 13 | G8 og_ratio_drift | ratio 1.73 vs 1.91 ideal (media/videos/mcp-firewall-scan-h3-hook-12s.webp) |
| `oss-tools-hub.html` | 13 | G7 og_not_hi_res | 832x480 < 1200x630 (media/videos/mcp-firewall-scan-h3-hook-12s.webp) |
| `oss-tools-hub.html` | 13 | G8 og_ratio_drift | ratio 1.73 vs 1.91 ideal (media/videos/mcp-firewall-scan-h3-hook-12s.webp) |
| `oss-tools/rag-injection-fuzz/rag-attack-matrix.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `oss-tools/status.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `page.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `print-checklist.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `rag-fuzz-multiturn-demo.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `rag-fuzz-payload-matrix-explorer.html` | 1 | G1 og_meta_missing | no og:image meta tag |
| `ztb-flame.html` | 1 | G1 og_meta_missing | no og:image meta tag |

## Counts by law

- `G1 og_meta_missing`: 14
- `G7 og_not_hi_res`: 2
- `G8 og_ratio_drift`: 2
