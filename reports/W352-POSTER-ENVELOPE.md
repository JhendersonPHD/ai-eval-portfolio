# Showcase poster envelope audit

Schema `l3-portfolio/showcase-poster-envelope/v1` · tool 1.0.0 · deterministic (no clock).

**36 records · 52 errors · 8 advisories** · by_law `{"A1": 3, "A2": 1, "A3": 1, "E1": 3, "E2": 3, "E3": 42, "E4": 1, "E5": 1, "E6": 3, "E7": 2}`

## Records

| id | dims | bytes | surfaces | tightest cap | safe box (px) | margins x/y | retained |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `adversarial-guardrail-rag-eval-30s` | 1280x720 webp | 43446 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s` | 1280x720 webp | 37066 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `coding-rl-verifiable-rewards-eval-30s` | 1280x720 webp | 43970 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `cs16-cua-grounding-30s` | 1280x720 webp | 35202 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `eval-benchmark-reproducibility-30s` | 1280x720 webp | 33570 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `eval-monitor-studio-30s` | 1280x720 webp | 41812 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `eval-pipeline-production-30s` | 1280x720 webp | 34954 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `hero-project-overview-30s` | 1280x720 webp | 31400 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `jepa-vs-llm-eval-translation-matrix-30s` | 1280x720 webp | 43692 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `jepa-world-model-latent-prediction-eval-30s` | 1280x720 webp | 36748 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `lora-eval-on-domain-corpus-30s` | 1280x720 webp | 33306 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `mcp-firewall-scan-h3-hook-12s` | 832x480 webp | 37040 | video_poster, og_image, twitter_large_image | 65536 | 832x416 | 0.0/32.0 | 0.8667 |
| `meta-mcp-tool-discovery-firewall-30s` | 1280x720 webp | 51420 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `multi-agent-falsification-gates-30s` | 1280x720 webp | 51672 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `otel-genai-trace-silent-zombie-30s` | 1280x720 webp | 46886 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `qwen4-3toad-mtp-cache-agent914-30s` | 1280x720 webp | 38156 | video_poster | 65536 | 1280x720 | 0.0/0.0 | 1.0 |
| `rdna4-moe-speculative-inference-failover-30s` | 1280x720 webp | 35140 | video_poster, og_image | 65536 | 1280x670 | 0.0/24.9 | 0.9308 |
| `realtime-multimodal-agent-chat-and-fleet-orchestration-30s` | 1280x720 webp | 37298 | video_poster | 65536 | 1280x720 | 0.0/0.0 | 1.0 |
| `safety-eval-pipeline-30s` | 1280x720 webp | 43180 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `streaming-voice-vision-taint-a11y-verification-30s` | 1280x720 webp | 31226 | video_poster | 65536 | 1280x720 | 0.0/0.0 | 1.0 |
| `synth-four-surface-16x9` | 1280x720 webp | 60000 | video_poster, og_image, linkedin_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `synth-gallery-only` | 832x480 webp | 25130 | gallery_thumb | 65536 | 832x480 | 0.0/0.0 | 1.0 |
| `synth-github-clean` | 1280x640 png | 400000 | github_social_preview | 1000000 | 1280x640 | 0.0/0.0 | 1.0 |
| `synth-github-over-1mb` | 1280x640 png | 1500000 | github_social_preview | 65536 | 1280x640 | 0.0/0.0 | 1.0 |
| `synth-github-webp-refused` | 1280x640 webp | 31400 | github_social_preview | 65536 | 1280x640 | 0.0/0.0 | 1.0 |
| `synth-linkedin-thumbnail` | 400x210 png | 20000 | linkedin_image | 65536 | 400x209 | 0.0/0.3 | 0.9973 |
| `synth-linkedin-too-small` | 800x420 png | 90000 | linkedin_image | 65536 | 800x418 | 0.0/0.6 | 0.9973 |
| `synth-og-below-hard-min` | 180x180 png | 4000 | og_image | 65536 | 180x94 | 0.0/42.9 | 0.5236 |
| `synth-owner-budget-over` | 1280x720 webp | 120000 | video_poster | 65536 | 1280x720 | 0.0/0.0 | 1.0 |
| `synth-owner-budget-per-record` | 1280x720 webp | 120000 | video_poster | 200000 | 1280x720 | 0.0/0.0 | 1.0 |
| `synth-x-over-max-dims` | 5000x2500 png | 900000 | twitter_large_image | 4000000 | 5000x2500 | 0.0/0.0 | 1.0 |
| `synth-x-svg-refused` | 1200x600 svg | 18000 | twitter_large_image | 65536 | 1200x600 | 0.0/0.0 | 1.0 |
| `test-time-compute-memory-eval-30s` | 1280x720 webp | 32592 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `test-time-compute-verifier-eval-30s` | 1280x720 webp | 32902 | video_poster, og_image, twitter_large_image | 65536 | 1280x640 | 0.0/40.0 | 0.8889 |
| `unified-kv-vulkan-inference-recovery-30s` | 1280x720 webp | 32920 | video_poster | 65536 | 1280x720 | 0.0/0.0 | 1.0 |
| `zero-flicker-viseme-motion-graph-avatar-30s` | 1280x720 webp | 25130 | video_poster, og_image | 65536 | 1280x670 | 0.0/24.9 | 0.9308 |

## Findings

| id | law | kind | surface | detail |
| --- | --- | --- | --- | --- |
| `adversarial-guardrail-rag-eval-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `adversarial-guardrail-rag-eval-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `coding-rl-verifiable-rewards-eval-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `coding-rl-verifiable-rewards-eval-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `cs16-cua-grounding-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `cs16-cua-grounding-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `eval-benchmark-reproducibility-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `eval-benchmark-reproducibility-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `eval-monitor-studio-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `eval-monitor-studio-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `eval-pipeline-production-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `eval-pipeline-production-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `hero-project-overview-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `hero-project-overview-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `jepa-vs-llm-eval-translation-matrix-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `jepa-vs-llm-eval-translation-matrix-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `jepa-world-model-latent-prediction-eval-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `jepa-world-model-latent-prediction-eval-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `lora-eval-on-domain-corpus-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `lora-eval-on-domain-corpus-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `mcp-firewall-scan-h3-hook-12s` | A1 crop_loss_minor | advisory | video_poster | `{"loss_axis": "height", "loss_frac": 0.025, "lost_px": 12.0, "ratio": "16:9"}` |
| `mcp-firewall-scan-h3-hook-12s` | E2 below_recommended | advisory | og_image | `{"measured": [832, 480], "recommended": [1200, 630]}` |
| `mcp-firewall-scan-h3-hook-12s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0925, "lost_px": 44.4, "ratio": "1.91:1", "tol": 0.05}` |
| `mcp-firewall-scan-h3-hook-12s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1333, "lost_px": 64.0, "ratio": "2:1", "tol": 0.05}` |
| `meta-mcp-tool-discovery-firewall-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `meta-mcp-tool-discovery-firewall-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `multi-agent-falsification-gates-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `multi-agent-falsification-gates-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `otel-genai-trace-silent-zombie-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `otel-genai-trace-silent-zombie-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `rdna4-moe-speculative-inference-failover-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `safety-eval-pipeline-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `safety-eval-pipeline-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `synth-four-surface-16x9` | A2 bytes_near_cap | advisory | tightest_cap | `{"bytes": 60000, "cap": 65536, "headroom": 5536}` |
| `synth-four-surface-16x9` | E3 crop_loss_over_tol | error | linkedin_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `synth-four-surface-16x9` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `synth-four-surface-16x9` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `synth-github-over-1mb` | E5 bytes_over_platform_cap | error | github_social_preview | `{"bytes": 1500000, "cap": 1000000, "over_by": 500000}` |
| `synth-github-over-1mb` | E6 bytes_over_owner_budget | error | owner_budget | `{"budget": 65536, "bytes": 1500000, "over_by": 1434464}` |
| `synth-github-webp-refused` | E7 format_unsupported | error | github_social_preview | `{"allowed": ["png", "jpg", "jpeg", "gif"], "format": "webp"}` |
| `synth-linkedin-thumbnail` | A1 crop_loss_minor | advisory | linkedin_image | `{"loss_axis": "height", "loss_frac": 0.0027, "lost_px": 0.6, "ratio": "1.91:1"}` |
| `synth-linkedin-thumbnail` | A3 thumbnail_width | advisory | linkedin_image | `{"thumb_below": 401, "width": 400}` |
| `synth-linkedin-thumbnail` | E1 below_hard_min | error | linkedin_image | `{"hard_min": [1200, 627], "measured": [400, 210]}` |
| `synth-linkedin-too-small` | A1 crop_loss_minor | advisory | linkedin_image | `{"loss_axis": "height", "loss_frac": 0.0027, "lost_px": 1.2, "ratio": "1.91:1"}` |
| `synth-linkedin-too-small` | E1 below_hard_min | error | linkedin_image | `{"hard_min": [1200, 627], "measured": [800, 420]}` |
| `synth-linkedin-too-small` | E6 bytes_over_owner_budget | error | owner_budget | `{"budget": 65536, "bytes": 90000, "over_by": 24464}` |
| `synth-og-below-hard-min` | E1 below_hard_min | error | og_image | `{"hard_min": [200, 200], "measured": [180, 180]}` |
| `synth-og-below-hard-min` | E2 below_recommended | advisory | og_image | `{"measured": [180, 180], "recommended": [1200, 630]}` |
| `synth-og-below-hard-min` | E2 below_recommended | advisory | og_image | `{"measured": [180, 180], "recommended": [600, 315], "why": "large-preview floor"}` |
| `synth-og-below-hard-min` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.4764, "lost_px": 85.8, "ratio": "1.91:1", "tol": 0.05}` |
| `synth-owner-budget-over` | E6 bytes_over_owner_budget | error | owner_budget | `{"budget": 65536, "bytes": 120000, "over_by": 54464}` |
| `synth-x-over-max-dims` | E4 above_max_dims | error | twitter_large_image | `{"max_dims": [4096, 4096], "measured": [5000, 2500]}` |
| `synth-x-svg-refused` | E7 format_unsupported | error | twitter_large_image | `{"allowed": ["jpg", "jpeg", "png", "webp", "gif"], "format": "svg"}` |
| `test-time-compute-memory-eval-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `test-time-compute-memory-eval-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `test-time-compute-verifier-eval-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |
| `test-time-compute-verifier-eval-30s` | E3 crop_loss_over_tol | error | twitter_large_image | `{"loss_axis": "height", "loss_frac": 0.1111, "lost_px": 80.0, "ratio": "2:1", "tol": 0.05}` |
| `zero-flicker-viseme-motion-graph-avatar-30s` | E3 crop_loss_over_tol | error | og_image | `{"loss_axis": "height", "loss_frac": 0.0692, "lost_px": 49.8, "ratio": "1.91:1", "tol": 0.05}` |

## Surface envelopes

| surface | ratio | hard min | recommended | max dims | byte cap | formats | note |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gallery_thumb | none | — | — | — | — | — | repo-local thumbnail; owner budget only |
| github_social_preview | 2:1 | — | [1280, 640] | — | 1000000 | png, jpg, jpeg, gif | GitHub: PNG/JPG/GIF under 1 MB, 1280x640 for best display |
| linkedin_image | 1.91:1 | [1200, 627] | — | — | 5000000 | — | LinkedIn: min 1200x627, 5 MB max, <401px wide = thumbnail |
| og_image | 1.91:1 | [200, 200] | [1200, 630] | — | 8000000 | — | Meta: min 200x200, >=600x315 large preview, 8 MB max |
| twitter_large_image | 2:1 | [300, 157] | — | [4096, 4096] | 5000000 | jpg, jpeg, png, webp, gif | X summary_large_image (archived rules); SVG unsupported |
| video_poster | 16:9 | — | — | — | — | — | repo pipeline frame (spec line 39); no platform law |

## Sources

- https://developers.facebook.com/docs/sharing/webmasters/images
- https://www.linkedin.com/help/linkedin/answer/a521928
- https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/customizing-your-repositorys-social-media-preview
- https://web.archive.org/web/20250531182428/https://developer.x.com/en/docs/x-for-websites/cards/overview/summary-card-with-large-image
- PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md:39
