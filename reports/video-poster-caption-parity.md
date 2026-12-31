# Video/poster 16:9 aspect parity & captions audit

- schema: `l3-portfolio/video-poster-caption-parity/v1`
- manifest: `site/media/videos/manifest.json`
- entries: 14
- aspect tolerance: 1.00% relative
- findings: 42 (video_aspect_off_16x9=0, poster_aspect_off_16x9=0, poster_video_aspect_mismatch=0, dims_missing=28, captions_field_missing=14, captions_file_missing=0, captions_unusable=0)
- advisories: 0 (captions_kind_not_captions=0)

## Entries

| slug | video | poster | captions | state |
|---|---|---|---|---|
| `adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s` | - | - | - | absent |
| `cs16-cua-grounding-30s` | - | - | - | absent |
| `eval-benchmark-reproducibility-30s` | - | - | - | absent |
| `eval-pipeline-production-30s` | - | - | - | absent |
| `hero-project-overview-30s` | - | - | - | absent |
| `lora-eval-on-domain-corpus-30s` | - | - | - | absent |
| `qwen4-3toad-mtp-cache-agent914-30s` | - | - | - | absent |
| `rdna4-moe-speculative-inference-failover-30s` | - | - | - | absent |
| `realtime-multimodal-agent-chat-and-fleet-orchestration-30s` | - | - | - | absent |
| `streaming-voice-vision-taint-a11y-verification-30s` | - | - | - | absent |
| `test-time-compute-memory-eval-30s` | - | - | - | absent |
| `test-time-compute-verifier-eval-30s` | - | - | - | absent |
| `unified-kv-vulkan-inference-recovery-30s` | - | - | - | absent |
| `zero-flicker-viseme-motion-graph-avatar-30s` | - | - | - | absent |

## Findings

- `adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s` **captions_field_missing** - no captions reference declared
- `adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s` **dims_missing** - poster poster_width/poster_height not declared
- `adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s` **dims_missing** - video width/height not declared
- `cs16-cua-grounding-30s` **captions_field_missing** - no captions reference declared
- `cs16-cua-grounding-30s` **dims_missing** - poster poster_width/poster_height not declared
- `cs16-cua-grounding-30s` **dims_missing** - video width/height not declared
- `eval-benchmark-reproducibility-30s` **captions_field_missing** - no captions reference declared
- `eval-benchmark-reproducibility-30s` **dims_missing** - poster poster_width/poster_height not declared
- `eval-benchmark-reproducibility-30s` **dims_missing** - video width/height not declared
- `eval-pipeline-production-30s` **captions_field_missing** - no captions reference declared
- `eval-pipeline-production-30s` **dims_missing** - poster poster_width/poster_height not declared
- `eval-pipeline-production-30s` **dims_missing** - video width/height not declared
- `hero-project-overview-30s` **captions_field_missing** - no captions reference declared
- `hero-project-overview-30s` **dims_missing** - poster poster_width/poster_height not declared
- `hero-project-overview-30s` **dims_missing** - video width/height not declared
- `lora-eval-on-domain-corpus-30s` **captions_field_missing** - no captions reference declared
- `lora-eval-on-domain-corpus-30s` **dims_missing** - poster poster_width/poster_height not declared
- `lora-eval-on-domain-corpus-30s` **dims_missing** - video width/height not declared
- `qwen4-3toad-mtp-cache-agent914-30s` **captions_field_missing** - no captions reference declared
- `qwen4-3toad-mtp-cache-agent914-30s` **dims_missing** - poster poster_width/poster_height not declared
- `qwen4-3toad-mtp-cache-agent914-30s` **dims_missing** - video width/height not declared
- `rdna4-moe-speculative-inference-failover-30s` **captions_field_missing** - no captions reference declared
- `rdna4-moe-speculative-inference-failover-30s` **dims_missing** - poster poster_width/poster_height not declared
- `rdna4-moe-speculative-inference-failover-30s` **dims_missing** - video width/height not declared
- `realtime-multimodal-agent-chat-and-fleet-orchestration-30s` **captions_field_missing** - no captions reference declared
- `realtime-multimodal-agent-chat-and-fleet-orchestration-30s` **dims_missing** - poster poster_width/poster_height not declared
- `realtime-multimodal-agent-chat-and-fleet-orchestration-30s` **dims_missing** - video width/height not declared
- `streaming-voice-vision-taint-a11y-verification-30s` **captions_field_missing** - no captions reference declared
- `streaming-voice-vision-taint-a11y-verification-30s` **dims_missing** - poster poster_width/poster_height not declared
- `streaming-voice-vision-taint-a11y-verification-30s` **dims_missing** - video width/height not declared
- `test-time-compute-memory-eval-30s` **captions_field_missing** - no captions reference declared
- `test-time-compute-memory-eval-30s` **dims_missing** - poster poster_width/poster_height not declared
- `test-time-compute-memory-eval-30s` **dims_missing** - video width/height not declared
- `test-time-compute-verifier-eval-30s` **captions_field_missing** - no captions reference declared
- `test-time-compute-verifier-eval-30s` **dims_missing** - poster poster_width/poster_height not declared
- `test-time-compute-verifier-eval-30s` **dims_missing** - video width/height not declared
- `unified-kv-vulkan-inference-recovery-30s` **captions_field_missing** - no captions reference declared
- `unified-kv-vulkan-inference-recovery-30s` **dims_missing** - poster poster_width/poster_height not declared
- `unified-kv-vulkan-inference-recovery-30s` **dims_missing** - video width/height not declared
- `zero-flicker-viseme-motion-graph-avatar-30s` **captions_field_missing** - no captions reference declared
- `zero-flicker-viseme-motion-graph-avatar-30s` **dims_missing** - poster poster_width/poster_height not declared
- `zero-flicker-viseme-motion-graph-avatar-30s` **dims_missing** - video width/height not declared
