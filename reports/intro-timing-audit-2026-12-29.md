# Intro host-window timing audit (W519)

- schema: `l3-portfolio/intro-timing/v1`
- host cap: **6.5s** (+/-0.001 s tolerance); strict advisories: `False`
- sources swept: 5 | timelines audited: 5 | skipped: 0
- verdict: **FINDINGS** (5 error, 4 advisory)

## Findings

| level | law | file | # | detail |
|---|---|---|---|---|
| error | H1 host_window_over_cap | `clean.json` | 0 | host window ends 12.000s > 6.5s cap by 5.500s (source: segment) |
| advisory | A1 host_window_unidentified | `clean.json` | 0 | no host_end_s/intro_s key and no host-marked first beat; presenter window unstated |
| advisory | A2 marker_dialect | `clean.json` | 0 | start-only marker beats: every end is inferred from the next start |
| error | X1 malformed_timeline | `defective.json` | 1 | beat 1 has no finite start_s/start |
| error | X1 malformed_timeline | `defective.json` | 8 | beat 8 has no finite start_s/start |
| error | X1 malformed_timeline | `defective.json` | 9 | beat 9 has no finite start_s/start |
| error | H1 host_window_over_cap | `defective.json` | 0 | host window ends 40.000s > 6.5s cap by 33.500s (source: segment) |
| advisory | A2 marker_dialect | `defective.json` | 0 | start-only marker beats: every end is inferred from the next start |
| advisory | A1 host_window_unidentified | `defects.json` | 0 | no host_end_s/intro_s key and no host-marked first beat; presenter window unstated |

## Timelines

| file | beats | dialect | host source | host end | total | E | A |
|---|---|---|---|---|---|---|---|
| `clean.json` | 6 | marker | segment | 12.000 | 96.700 | 1 | 1 |
| `clean.json` | 4 | pairs | none | n/a | 30.000 | 0 | 1 |
| `defective.json` | 10 | marker | segment | 40.000 | 96.700 | 4 | 1 |
| `defects.json` | 4 | pairs | none | n/a | 30.000 | 0 | 1 |
| `intro-chapters.json` | 5 | pairs | cold_open | 6.500 | 90.000 | 0 | 0 |

