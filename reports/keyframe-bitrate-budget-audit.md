# Hero-frame bitrate & GOP keyframe audit (W193)

- schema: `l3-portfolio/keyframe-bitrate-budget/v1`
- manifest: `tools/keyframe_bitrate_budget_example.json`
- clips checked: 6 of 6 declared
- **findings: 11** (bitrate_over_ceiling x1, bitrate_under_floor x2, declared_bytes_mismatch x1, duration_out_of_profile_band x1, hero_frame_not_faststart x1, hero_frame_unmeasured x1, keyframe_count_short x1, keyframe_interval_over_cap x1, off_the_bitrate_ladder x1, profile_unknown x1)
- advisories (rc-neutral): 9

A keyframe is the only frame a decoder can enter at, so the distance between keyframes is the worst case a visitor waits when scrubbing. A band is inclusive at both ends. Resolution chain for a band: clip `bitrate_band_mbps` > profile > manifest `defaults` > built-in LADDER; for the cap: clip `keyframe_max_s` > profile > `defaults.keyframe_max_s` > built-in 2 s.

## Caps in force

- keyframe cap (default): **2 s** (defaults)

| profile | duration band (s) | keyframe cap (s) |
|---|---|---|
| `explainer-30s` | 15 – 45 | 2 |
| `showcase-90s` | 60 – 120 | 2 |

## Bitrate ladder (Mbps)

| class / fps band | floor | ceiling | source |
|---|---|---|---|
| `1080p/fps30` | 5 | 8 | builtin |
| `1080p/fps60` | 8 | 12 | builtin |
| `4k/fps30` | 35 | 80 | builtin |
| `4k/fps60` | 53 | 100 | builtin |
| `720p/fps30` | 2.5 | 5 | builtin |
| `720p/fps60` | 4 | 7.5 | builtin |

## Clips

| clip | profile | dur (s) | class | fps | total | band | verdict | GOP (s) | cap | verdict | keyframes | faststart | hero frame |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `intro-90s-showcase` | showcase-90s | 91.4 | 1080p | 30 | 7.53 Mbps | 5–8 | ok | 1 | 2 | ok | 91 / 91 | yes | 60 KiB |
| `case-study-01-explainer` | explainer-30s | 30 | 720p | 30 | 9.33 Mbps | 2.5–5 | **over** | 4 | 2 | **over** | 7 / 7 | yes | 46.9 KiB |
| `case-study-02-explainer` | explainer-30s | 28 | 1080p | 30.0 | 4.90 Mbps | 5–8 | **under** | 1.9 | 2 | ok | 12 / 14 | **no** | — |
| `case-study-02-explainer` | explainer-60s | 30 | 720p | 30 | 1.30 Mbps | 2.5–5 | **under** | 2 | 2 | ok | 15 / 15 | yes | 3.4 MiB |
| `flagship-platform-explainer` | explainer-30s | 45 | 1080p | 60 | 8.03 Mbps | 8–12 | ok | 2 | 2 | ok | 22 / 22 | yes | 96 KiB |
| `hero-loop-4k-plus` | showcase-90s | 12 | — | 30 | 40.1 Mbps | 0–0 | ok | 2 | 2 | ok | 6 / 6 | yes | 117.2 KiB |

`keyframes` is declared / expected (`duration // interval`). `verdict` for bitrate compares total (video + audio) Mbps against the resolved band. `—` marks a clip E0 could not read.

## Findings

| clip | law | kind | detail |
|---|---|---|---|
| `case-study-01-explainer` | K1 | `keyframe_interval_over_cap` | keyframe interval 4s exceeds the cap 2s (profile keyframe_max_s); a visitor who drags the timeline can wait up to one whole GOP for the next IDR |
| `case-study-01-explainer` | K3 | `bitrate_over_ceiling` | total bitrate 9.33 Mbps exceeds the 5.00 Mbps ceiling for 720p/fps30 (builtin LADDER.720p.fps30); 34,980,000 B of file for a page that streams it |
| `case-study-02-explainer` | K10 | `profile_unknown` | profile 'explainer-60s' is neither a built-in profile (explainer-30s, showcase-90s) nor resolvable from the manifest, so no duration band applies and K9 cannot fire |
| `case-study-02-explainer` | K2 | `keyframe_count_short` | declared 12 keyframes for 28s at a 1.9s interval implies >= 14; the real average interval is 2.3s |
| `case-study-02-explainer` | K4 | `bitrate_under_floor` | total bitrate 1.30 Mbps is under the 2.50 Mbps floor for 720p/fps30 (builtin LADDER.720p.fps30); detail is being thrown away the encoder was paid for |
| `case-study-02-explainer` | K4 | `bitrate_under_floor` | total bitrate 4.90 Mbps is under the 5.00 Mbps floor for 1080p/fps30 (builtin LADDER.1080p.fps30); detail is being thrown away the encoder was paid for |
| `case-study-02-explainer` | K5 | `declared_bytes_mismatch` | bytes*8/duration implies 3.20 Mbps but the declared bitrate is 1.30 Mbps (146.9% apart, tolerance 5%); one of the two is wrong |
| `case-study-02-explainer` | K6 | `hero_frame_not_faststart` | faststart is false: on a progressive MP4 the moov atom sits at the END of the file, so the player must receive all of mdat before the first frame can be painted |
| `case-study-02-explainer` | K7 | `hero_frame_unmeasured` | no hero_frame_bytes declared: the first painted frame has no measurement behind it |
| `hero-loop-4k-plus` | K8 | `off_the_bitrate_ladder` | 4096x2304 @ 30fps is off the ladder (long edge must be <= 3840 and fps must be in (0, 60]), so no bitrate band resolves |
| `hero-loop-4k-plus` | K9 | `duration_out_of_profile_band` | 12s is outside the showcase-90s band [60s, 120s]; the budget applied is not the profile's |

## Advisories (rc-neutral)

- `case-study-02-explainer` [A1] keyframe_interval_near_cap: keyframe interval 1.9s is 95% of the 2s cap (profile keyframe_max_s) — one more I-frame and it is over
- `case-study-02-explainer` [A1] keyframe_interval_near_cap: keyframe interval 2s is 100% of the 2s cap (defaults.keyframe_max_s) — one more I-frame and it is over
- `case-study-02-explainer` [A3] gop_not_frame_aligned: 1.9s x 30.0fps = 56.9 frames, not a whole number, so keyframes land mid-frame and the real interval drifts
- `case-study-02-explainer` [A4] audio_bitrate_dominant: audio is 1.90 Mbps of 4.90 Mbps total (38.8%, threshold 25%) — a muted autoplay explainer pays for audio it never plays
- `case-study-02-explainer` [A5] hero_frame_oversized: hero frame is 3.4 MiB of 11.4 MiB (30.0%, threshold 25%)
- `case-study-02-explainer` [A6] video_shared_across_profiles: clip case-study-02-explainer is declared under 2 profiles (explainer-30s, explainer-60s); one of the two budgets is not the one being applied
- `flagship-platform-explainer` [A1] keyframe_interval_near_cap: keyframe interval 2s is 100% of the 2s cap (profile keyframe_max_s) — one more I-frame and it is over
- `hero-loop-4k-plus` [A1] keyframe_interval_near_cap: keyframe interval 2s is 100% of the 2s cap (profile keyframe_max_s) — one more I-frame and it is over
- `intro-90s-showcase` [A2] bitrate_near_ceiling: total bitrate 7.53 Mbps is 94% of the 8.00 Mbps ceiling (builtin LADDER.1080p.fps30)
