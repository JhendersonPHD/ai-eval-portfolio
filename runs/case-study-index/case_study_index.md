# Case-study reading-time & outline index

_6 studies, 11792 visible words, 50 sections; reading time at 200 wpm (max(1, ceil(words/wpm)))._

| path | words | read (min) | sections |
| --- | --- | --- | --- |
| `site/case-studies/qwen4-3toad-mtp-cache-agent914.html` | 3371 | 17 | 8 |
| `site/case-studies/rdna4-moe-speculative-inference-failover.html` | 1943 | 10 | 9 |
| `site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | 883 | 5 | 6 |
| `site/case-studies/streaming-voice-vision-taint-a11y-verification.html` | 2028 | 11 | 9 |
| `site/case-studies/unified-kv-vulkan-inference-recovery.html` | 1326 | 7 | 8 |
| `site/case-studies/zero-flicker-viseme-motion-graph-avatar.html` | 2241 | 12 | 10 |

## Local 3-Node Qwen4-35B-A3B Inference Pool: MTP Speculative Decoding at 43.6% Live Acceptance, 93.0% Prefix-Cache Hits, and an Oracle-Audited 3-Node Computer-Use Regression Gate

`site/case-studies/qwen4-3toad-mtp-cache-agent914.html` — 3371 words, ~17 min read, 8 sections.

- Local 3-Node Qwen4-35B-A3B Inference Pool: MTP Speculative Decoding at 43.6% Live Acceptance, 93.0% Prefix-Cache Hits, and an Oracle-Audited 3-Node Computer-Use Regression Gate
  - Pillar 1 — MTP Speculative Decoding on a Local 3-Node Pool
  - Pillar 2 — Prefix / Prompt Caching and KV Accounting
  - Pillar 3 — Evaluation Methodology: Three Scored Metrics, Never Conflated
  - Pillar 4 — Agent914: The Agent Runtime That Consumes the Pool
    - Pool Budget Calculator — 3-Node Qwen4-35B-A3B Capacity Model
  - What This Study Does NOT Claim
  - Artifacts &amp; Traceability

## RDNA4 gfx1201 Local MoE Speculative Inference & 3-Node Failover: 370.6 tok/s Peak / 1,234.9 tok/s Fleet Aggregate Inside 970 MiB Pinned Host RAM

`site/case-studies/rdna4-moe-speculative-inference-failover.html` — 1943 words, ~10 min read, 9 sections.

- RDNA4 gfx1201 Local MoE Speculative Inference &amp; 3-Node Failover: 370.6 tok/s Peak / 1,234.9 tok/s Fleet Aggregate Inside 970 MiB Pinned Host RAM
  - Context — Why Naive ROCm MoE Serving Livelocks 15 GiB Host Nodes
  - Methodology — NVMe PLE Disk-Tier + 160K×6 KV Geometry + 28-Slot Linear-State Prefix Cache
  - Measured Results — KV Geometry, Prefix-Cache &amp; In-VRAM Vision Breakthroughs
  - Measured Results — Live 2026-12-05 3-Node Fleet Telemetry (Node-A / Node-B / Node-C)
    - Interactive RDNA4 gfx1201 VRAM &amp; Host-RAM Placement Calculator
    - Try the Live CS 22 VRAM &amp; Host-RAM Placement Calculator
  - What This Study Does NOT Claim
  - Artifacts &amp; Traceability

## Real-Time Multimodal Agent Chat: 37+ FPS GPU Video Synthesis, 144 ms FP32-Normalized CUDA STT & 26-Slot Quota-Isolated Fleet Orchestration

`site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` — 883 words, ~5 min read, 6 sections.

- Real-Time Multimodal Agent Chat: 37+ FPS GPU Video Synthesis, 144 ms FP32-Normalized CUDA STT &amp; 26-Slot Quota-Isolated Fleet Orchestration
  - Pillar 1 — Mixed-Precision Whisper Stabilization (FP16 + FP32 LayerNorm)
  - Pillar 2 — Dedicated 32 GB GPU 4-Step DiT Video Pipeline
    - Turn-Latency Budget Simulator — STT + TTS + 4-Step DiT Avatar
  - What This Study Does NOT Claim
  - Artifacts &amp; Cross-Links

## Production Streaming Voice, Multimodal Vision Taint Defense & Self-Falsified A11y Verification

`site/case-studies/streaming-voice-vision-taint-a11y-verification.html` — 2028 words, ~11 min read, 9 sections.

- Production Streaming Voice, Multimodal Vision Taint Defense &amp; Self-Falsified A11y Verification
  - Context — Three Silent Production Bottlenecks Across Voice, Vision &amp; UI Gates
  - Methodology — Chunked Streaming, Provenance Taint Tracking &amp; Adversarial A11y Probes
  - Pillar 1 — Audio Streaming Optimization (FISH_STREAM=1)
  - Pillar 2 — Multimodal Vision Prompt-Injection Defense (SessionTaintGuard)
  - Pillar 3 — Self-Falsified Design-System &amp; Accessibility Verification (184 → 0 Axe)
    - Interactive CS 24 Production Verification Explorer
  - What This Study Does NOT Claim
  - Artifacts &amp; Traceability

## Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery: 8x Per-Slot Context (24k -> 196k) at 40.78 tok/s with +0.00 GiB Extra VRAM

`site/case-studies/unified-kv-vulkan-inference-recovery.html` — 1326 words, ~7 min read, 8 sections.

- Unified-KV Vulkan Inference &amp; Swap-Wedge Auto-Recovery: 8x Per-Slot Context (24k -&gt; 196k) at 40.78 tok/s with +0.00 GiB Extra VRAM
  - Context — Why Local Multi-Slot Routers Silently Spill to Cloud APIs
  - Methodology — Unified-KV Pooling + Swap-Wedge Auto-Recovery
  - Measured Results — Before vs After (2026-12-04 Live Telemetry)
    - Interactive 8-Slot KV Partition vs --kv-unified + MemoryMax=13G Simulator
    - Try the Live CS 21 Interactive Router Simulator
  - Failure Modes Caught &amp; Operational Lessons
  - Artifacts &amp; Traceability

## Zero-Flicker Viseme Motion-Graph & Dual-Buffer Avatar Sequencer: 0 DOM Remounts, 0 Black Frames & <50ms Neutral-Pose Return

`site/case-studies/zero-flicker-viseme-motion-graph-avatar.html` — 2241 words, ~12 min read, 10 sections.

- Zero-Flicker Viseme Motion-Graph &amp; Dual-Buffer Avatar Sequencer: 0 DOM Remounts, 0 Black Frames &amp; &lt;50ms Neutral-Pose Return
  - Context — Why Naive Browser Avatar Players Flash Black &amp; Drift Past TTS Audio
  - Methodology — Neutral-Anchor Motion Graph + DP Beam Search + Dual-Buffer rVFC
  - Measured Results — Naive React Remount vs Dual-Buffer Motion-Graph Sequencer
  - Act 6 — Multimodal Visual/OCR Taint Defense &amp; Fused Prosody-Seam Continuity (8-Card Vision Sweep)
  - 2026-12-09 Production Sync-Clock &amp; Text-Affinity Beam-Search Audit
    - Interactive Viseme Motion-Graph &amp; Wave 7 Verification Explorer
    - Try the Live CS 23 Viseme Motion-Graph &amp; Beam-Search Sandbox
  - What This Study Does NOT Claim
  - Artifacts &amp; Traceability
