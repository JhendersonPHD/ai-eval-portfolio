# Video media paths, posters & byte-identity audit

Schema `l3-portfolio/media-poster-paths/v1` v1.0.0 · root `site` · manifest `media/videos/manifest.json`

**0 errors, 23 warnings** across 147 pages / 56 `<video>` elements / 158 media refs / 24 manifest entries · 68 files hashed (28459299 B) · 0 duplicate groups.

| code | severity | count |
|---|---|---|
| `M1_poster_absent` | warn | 1 |
| `M5_upward_ref` | warn | 12 |
| `M9_mp4_unmanifested` | warn | 10 |

## Warnings

| code | where | detail |
|---|---|---|
| `M1_poster_absent` | videos.html | poster attribute missing |
| `M5_upward_ref` | case-studies/qwen4-3toad-mtp-cache-agent914.html | ref '../media/videos/qwen4-3toad-mtp-cache-agent914-30s.mp4' traverses above its page dir (fragile at deploy root) |
| `M5_upward_ref` | case-studies/qwen4-3toad-mtp-cache-agent914.html | ref '../media/videos/qwen4-3toad-mtp-cache-agent914-30s.webp' traverses above its page dir (fragile at deploy root) |
| `M5_upward_ref` | case-studies/rdna4-moe-speculative-inference-failover.html | ref '../media/videos/rdna4-moe-speculative-inference-failover-30s.mp4' traverses above its page dir (fragile at deploy root) |
| `M5_upward_ref` | case-studies/rdna4-moe-speculative-inference-failover.html | ref '../media/videos/rdna4-moe-speculative-inference-failover-30s.webp' traverses above its page dir (fragile at deploy root) |
| `M5_upward_ref` | case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html | ref '../media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.mp4' traverses above its page dir (fragile at deploy root) |
| `M5_upward_ref` | case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html | ref '../media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.webp' traverses above its page dir (fragile at deploy root) |
| `M5_upward_ref` | case-studies/streaming-voice-vision-taint-a11y-verification.html | ref '../media/videos/streaming-voice-vision-taint-a11y-verification-30s.mp4' traverses above its page dir (fragile at deploy root) |
| `M5_upward_ref` | case-studies/streaming-voice-vision-taint-a11y-verification.html | ref '../media/videos/streaming-voice-vision-taint-a11y-verification-30s.webp' traverses above its page dir (fragile at deploy root) |
| `M5_upward_ref` | case-studies/unified-kv-vulkan-inference-recovery.html | ref '../media/videos/unified-kv-vulkan-inference-recovery-30s.mp4' traverses above its page dir (fragile at deploy root) |
| `M5_upward_ref` | case-studies/unified-kv-vulkan-inference-recovery.html | ref '../media/videos/unified-kv-vulkan-inference-recovery-30s.webp' traverses above its page dir (fragile at deploy root) |
| `M5_upward_ref` | case-studies/zero-flicker-viseme-motion-graph-avatar.html | ref '../media/videos/zero-flicker-viseme-motion-graph-avatar-30s.mp4' traverses above its page dir (fragile at deploy root) |
| `M5_upward_ref` | case-studies/zero-flicker-viseme-motion-graph-avatar.html | ref '../media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp' traverses above its page dir (fragile at deploy root) |
| `M9_mp4_unmanifested` | site | agent-zombie-trace-hook-12s.mp4 referenced by HTML <video>/<source> but absent from the manifest |
| `M9_mp4_unmanifested` | site | cua-ruler-bench-hook-12s.mp4 referenced by HTML <video>/<source> but absent from the manifest |
| `M9_mp4_unmanifested` | site | dewey-highlight-reel-20261129.mp4 referenced by HTML <video>/<source> but absent from the manifest |
| `M9_mp4_unmanifested` | site | h3-promo-w351-preview-12s.mp4 referenced by HTML <video>/<source> but absent from the manifest |
| `M9_mp4_unmanifested` | site | h3-video-eval-hook-12s.mp4 referenced by HTML <video>/<source> but absent from the manifest |
| `M9_mp4_unmanifested` | site | jepa-occlusion-probe-hook-12s.mp4 referenced by HTML <video>/<source> but absent from the manifest |
| `M9_mp4_unmanifested` | site | judge-drift-check-hook-12s.mp4 referenced by HTML <video>/<source> but absent from the manifest |
| `M9_mp4_unmanifested` | site | kv-slo-bench-hook-12s.mp4 referenced by HTML <video>/<source> but absent from the manifest |
| `M9_mp4_unmanifested` | site | mcp-firewall-scan-hook-12s.mp4 referenced by HTML <video>/<source> but absent from the manifest |
| `M9_mp4_unmanifested` | site | rag-injection-fuzz-hook-12s.mp4 referenced by HTML <video>/<source> but absent from the manifest |
