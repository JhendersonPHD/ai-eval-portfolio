# svg_icon_stroke_consistency_cli.py — inline SVG icon stroke consistency

schema `l3-portfolio/svg-icon-stroke-consistency/v1` v1.0.0  |  grid **24**, quantum **0.5**, max viewBox **128**, group-by **class**, strict **False**

- HTML files **147**, files with stroke icons **7**, stroke icons **13**, chart SVGs skipped **28**, groups **7**, CSS stroke-width rules pooled **55**
- **errors 2**, advisories **46** → rc **1**

| law | code | severity | count |
|---|---|---|---|
| S1 | `mixed_stroke_rungs` | error | 1 |
| S2 | `off_rung_width` | advisory | 46 |
| S3 | `unscaled_grid_mismatch` | error | 1 |
| S4 | `strokeless_linecap` | advisory | 0 |

- **S1** `site/index.html:1556` [<noclass>] — icon mixes stroke rungs [0.5625, 0.675] (viewBox width 64.0)
- **S2** `site/case-studies/qwen4-3toad-mtp-cache-agent914.html:156` [pb-ico] — stroke-width 2.4 off 0.5-rung (circle)
- **S2** `site/case-studies/qwen4-3toad-mtp-cache-agent914.html:156` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/qwen4-3toad-mtp-cache-agent914.html:156` [pb-ico] — stroke-width 2.4 off 0.5-rung (svg)
- **S2** `site/case-studies/qwen4-3toad-mtp-cache-agent914.html:162` [pb-ico] — stroke-width 2.4 off 0.5-rung (circle)
- **S2** `site/case-studies/qwen4-3toad-mtp-cache-agent914.html:162` [pb-ico] — stroke-width 2.4 off 0.5-rung (circle)
- **S2** `site/case-studies/qwen4-3toad-mtp-cache-agent914.html:162` [pb-ico] — stroke-width 2.4 off 0.5-rung (circle)
- **S2** `site/case-studies/qwen4-3toad-mtp-cache-agent914.html:162` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/qwen4-3toad-mtp-cache-agent914.html:162` [pb-ico] — stroke-width 2.4 off 0.5-rung (svg)
- **S2** `site/case-studies/rdna4-moe-speculative-inference-failover.html:124` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/rdna4-moe-speculative-inference-failover.html:124` [pb-ico] — stroke-width 2.4 off 0.5-rung (rect)
- **S2** `site/case-studies/rdna4-moe-speculative-inference-failover.html:124` [pb-ico] — stroke-width 2.4 off 0.5-rung (svg)
- **S2** `site/case-studies/rdna4-moe-speculative-inference-failover.html:130` [pb-ico] — stroke-width 2.4 off 0.5-rung (circle)
- **S2** `site/case-studies/rdna4-moe-speculative-inference-failover.html:130` [pb-ico] — stroke-width 2.4 off 0.5-rung (circle)
- **S2** `site/case-studies/rdna4-moe-speculative-inference-failover.html:130` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/rdna4-moe-speculative-inference-failover.html:130` [pb-ico] — stroke-width 2.4 off 0.5-rung (rect)
- **S2** `site/case-studies/rdna4-moe-speculative-inference-failover.html:130` [pb-ico] — stroke-width 2.4 off 0.5-rung (svg)
- **S2** `site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:141` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:141` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:141` [pb-ico] — stroke-width 2.4 off 0.5-rung (rect)
- **S2** `site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:141` [pb-ico] — stroke-width 2.4 off 0.5-rung (svg)
- **S2** `site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:147` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:147` [pb-ico] — stroke-width 2.4 off 0.5-rung (rect)
- **S2** `site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:147` [pb-ico] — stroke-width 2.4 off 0.5-rung (rect)
- **S2** `site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:147` [pb-ico] — stroke-width 2.4 off 0.5-rung (svg)
- **S2** `site/case-studies/streaming-voice-vision-taint-a11y-verification.html:145` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/streaming-voice-vision-taint-a11y-verification.html:145` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/streaming-voice-vision-taint-a11y-verification.html:145` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/streaming-voice-vision-taint-a11y-verification.html:145` [pb-ico] — stroke-width 2.4 off 0.5-rung (svg)
- **S2** `site/case-studies/unified-kv-vulkan-inference-recovery.html:139` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/unified-kv-vulkan-inference-recovery.html:139` [pb-ico] — stroke-width 2.4 off 0.5-rung (rect)
- **S2** `site/case-studies/unified-kv-vulkan-inference-recovery.html:139` [pb-ico] — stroke-width 2.4 off 0.5-rung (rect)
- **S2** `site/case-studies/unified-kv-vulkan-inference-recovery.html:139` [pb-ico] — stroke-width 2.4 off 0.5-rung (rect)
- **S2** `site/case-studies/unified-kv-vulkan-inference-recovery.html:139` [pb-ico] — stroke-width 2.4 off 0.5-rung (svg)
- **S2** `site/case-studies/unified-kv-vulkan-inference-recovery.html:145` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/unified-kv-vulkan-inference-recovery.html:145` [pb-ico] — stroke-width 2.4 off 0.5-rung (rect)
- **S2** `site/case-studies/unified-kv-vulkan-inference-recovery.html:145` [pb-ico] — stroke-width 2.4 off 0.5-rung (svg)
- **S2** `site/case-studies/zero-flicker-viseme-motion-graph-avatar.html:141` [pb-ico] — stroke-width 2.4 off 0.5-rung (path)
- **S2** `site/case-studies/zero-flicker-viseme-motion-graph-avatar.html:141` [pb-ico] — stroke-width 2.4 off 0.5-rung (rect)
- **S2** `site/case-studies/zero-flicker-viseme-motion-graph-avatar.html:141` [pb-ico] — stroke-width 2.4 off 0.5-rung (rect)
- … 8 more (see JSON)
