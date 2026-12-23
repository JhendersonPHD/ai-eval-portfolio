# Video-poster codec & size budget audit (W347)

- schema: `l3-portfolio/video-poster-budget/v1`
- manifest: `tools/video_poster_budget_example.json`
- entries checked: 4
- **findings: 10** (bitrate_over_budget x1, codec_unexpected x1, dim_mp4_unexpected x1, dim_poster_mismatch x1, duration_off_budget x2, faststart_missing x1, poster_codec_unexpected x1, size_over_budget x2)
- A1 near-budget advisories (rc-neutral): 2

Budgets: 1280x720 · h264/yuv420p · +faststart · 30.0s +/-0.5 · mp4 < 1.2 MiB · poster <= 64 KiB · bitrate <= 640 kbps (PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md lines 39/75 + ffmpeg-cookbook.com/en/articles/compress-video).

## Findings

| id | law | kind | detail |
|---|---|---|---|
| `adversarial-prompt-guardrail-30s` | B4 | `duration_off_budget` | duration 10.2s, budget 30.0 +/- 0.5s |
| `adversarial-prompt-guardrail-30s` | B6 | `bitrate_over_budget` | effective bitrate 705882 bps > cap 640000 bps |
| `eval-pipeline-production-30s` | B1 | `dim_mp4_unexpected` | mp4 1920x1080, budget 1280x720 |
| `eval-pipeline-production-30s` | B1 | `dim_poster_mismatch` | poster 640x360 != mp4 1920x1080 |
| `eval-pipeline-production-30s` | B2 | `codec_unexpected` | mp4 codec 'vp9', budget 'h264' |
| `eval-pipeline-production-30s` | B2 | `poster_codec_unexpected` | poster codec 'jpeg', budget 'webp' |
| `eval-pipeline-production-30s` | B3 | `faststart_missing` | mp4 faststart False, budget True (moov-atom-first) |
| `eval-pipeline-production-30s` | B4 | `duration_off_budget` | duration 31.8s, budget 30.0 +/- 0.5s |
| `eval-pipeline-production-30s` | B5 | `size_over_budget` | mp4 1400000 bytes vs budget 1258292 (< law, delta +141708) |
| `eval-pipeline-production-30s` | B5 | `size_over_budget` | poster 70000 bytes vs budget 65536 (<= law, delta +4464) |

## Advisories (rc-neutral)

- `hero-project-overview-30s` [A1] near_budget: mp4 1150000 bytes >= 90% of budget 1258292
- `hero-project-overview-30s` [A1] near_budget: poster 60000 bytes >= 90% of budget 65536
