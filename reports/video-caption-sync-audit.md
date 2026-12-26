# Video caption-sync audit (cue bounds vs manifest duration)

- schema: `l3-portfolio/video-caption-sync/v1` · parser: imported `caption_cue_overlap_cli.parse_vtt`
- tolerance: 0.05s · early-track advisory threshold: 1s
- entries: 3 · cues: 9 · findings: 0 · verdict: CLEAN

| slug | duration_s | caption | cues | max end | overshoot |
|---|---:|---|---:|---:|---:|
| intro-30s | 30.000 | intro-30s.vtt | 3 | 30.000 | +0.000 |
| redteam-30s | 30.000 | redteam-30s.vtt | 3 | 30.000 | +0.000 |
| eval-30s | 30.000 | eval-30s.vtt | 3 | 30.000 | +0.000 |

## Findings

- (none)

## Zero-write

Read-only audit: zero media/site bytes written, zero network, zero clock, zero hostnames or credentials in output.

