# Explainer poster ratio + text safe-zone audit (W520)

- schema: `l3-portfolio/explainer-poster-ratio/v1`
- target ratio: **1.7778:1** (+/-0.01 rel); title-safe **90.0%** (EBU R 95), action-safe 93.0%; tol 0.5 px; strict advisories: `False`
- sources swept: 181 | manifests audited: 4 | skipped: 177
- verdict: **FINDINGS** (3 error, 2 advisory)

## Findings

| level | law | file | # | detail |
|---|---|---|---|---|
| error | G1 canvas_ratio_off | `poster_text_safe_examples/defective.json` | 0 | canvas 1200x800 is 1.5000:1, 15.6% off the 1.7778:1 target |
| error | T1 text_outside_title_safe | `poster_text_safe_examples/defective.json` | 1 | element 1 (off-edge badge) escapes the 95% title-safe rect: right 1280.0 > 1170.0 (also bleeds off the 1200x800 canvas) |
| error | T3 text_overlap | `poster_text_safe_examples/defective.json` | 3 | elements 2 (caption alpha) and 3 (caption beta) overlap 120x50 px |
| advisory | A2 safe_zone_custom | `poster_text_safe_examples/defective.json` | -1 | manifest declares its own title safe zone at 95.0%; EBU R 95 default 90.0% not applied (declared value honored) |
| advisory | A3 element_degenerate | `poster_text_safe_examples/defective.json` | 4 | element 4 (ghost) has non-positive area 0x40 |

## Cards

| file | card | canvas | ratio | dev% | els |
|---|---|---|---|---|---|
| `codec-profile/flat-single-stream.json` | bare-720p | 1280x720 | 1.7778 | 0.0 | 0 |
| `hooks/hooks.json` | agent-zombie-trace-hook-12s | 1280x720 | 1.7778 | 0.0 | 0 |
| `hooks/hooks.json` | cua-ruler-bench-hook-12s | 1280x720 | 1.7778 | 0.0 | 0 |
| `hooks/hooks.json` | h3-video-eval-hook-12s | 1280x720 | 1.7778 | 0.0 | 0 |
| `hooks/hooks.json` | jepa-occlusion-probe-hook-12s | 1280x720 | 1.7778 | 0.0 | 0 |
| `hooks/hooks.json` | judge-drift-check-hook-12s | 1280x720 | 1.7778 | 0.0 | 0 |
| `hooks/hooks.json` | kv-slo-bench-hook-12s | 1280x720 | 1.7778 | 0.0 | 0 |
| `hooks/hooks.json` | mcp-firewall-scan-hook-12s | 1280x720 | 1.7778 | 0.0 | 0 |
| `hooks/hooks.json` | rag-injection-fuzz-hook-12s | 1280x720 | 1.7778 | 0.0 | 0 |
| `poster_text_safe_examples/clean.json` | safety-eval-pipeline-explainer | 1280x720 | 1.7778 | 0.0 | 3 |
| `poster_text_safe_examples/defective.json` | eval-monitor-studio-explainer | 1200x800 | 1.5000 | 15.6 | 5 |

