# W366 — MM2 caption sub-cue timing (WebVTT tags + JSON words[])

Schema `l3-portfolio/caption-subcue-timing/v1`. Files audited 5 (other data files skipped: 244), cues 9, cues carrying a sub-cue timeline 2, highlight windows 6.

**Errors 4 | advisories 1**. Caps: burst 20 cps (Netflix TTSG I.14 adult), dead air 1 s, tolerance 0.02 s, word skew 1.

| law | name | sev | file | cue | line | detail |
|---|---|---|---|---|---|---|
| S1 | word_negative_gap | error | runs/caption-sync/caption-sync-v1/word-timeline.json | 0 | 0 | word 'beta' starts before the previous word ends: 0.5s earlier than 'Alpha' |
| S2 | word_outside_cue | error | runs/caption-sync/caption-sync-v1/word-timeline.json | 1 | 0 | word 'Gamma' runs outside its cue: 0.1s of its window lies before the cue starts (4s) |
| S2 | word_outside_cue | error | runs/caption-sync/caption-sync-v1/word-timeline.json | 1 | 0 | word 'echo' runs outside its cue: 0.6s past the cue end (8s) |
| S3 | word_nonpositive | error | runs/caption-sync/caption-sync-v1/word-timeline.json | 1 | 0 | word 'pause' window is zero-length: 6.5 -> 6.5 = 0s |
| S4 | cue_dead_air | advisory | runs/caption-sync/caption-sync-v1/word-timeline.json | 1 | 0 | cue is on screen with no word active for 2.4s (idle 6s -> 8.4s; 2 silent run(s), 2.85s silent of 5.1s spanned) |

## Notes

- runs/caption-sync/caption-sync-v1/head-gap.json: caption-shaped document with no cue carrying a word timeline
- runs/caption-sync/caption-sync-v1/tail-deadair.json: caption-shaped document with no cue carrying a word timeline
- runs/eval-failure-trend-explorer/results.json: not JSON: Expecting value: line 1 column 1 (char 0)
- runs/eval-pipeline-production/arm_summaries.json: caption-shaped document with no cue carrying a word timeline
- runs/grounding-filter-table/results.json: not JSON: Expecting value: line 1 column 1 (char 0)
- runs/h3-caption-safezone/captions-916.json: caption-shaped document with no cue carrying a word timeline
- runs/h3-subtitle-cps-band/subtitle-cps-band-v1.json: caption-shaped document with no cue carrying a word timeline
- runs/vtt-chapters/intro-chapters.json: caption-shaped document with no cue carrying a word timeline

## Files carrying sub-cue timing

| file | format | cues | sub-cued cues | windows | malformed |
|---|---|---|---|---|---|
| runs/caption-sync/caption-sync-v1/bad-arrow.vtt | vtt | 0 | 0 | 0 | 0 |
| runs/caption-sync/caption-sync-v1/clean.vtt | vtt | 3 | 0 | 0 | 0 |
| runs/caption-sync/caption-sync-v1/head-gap.vtt | vtt | 2 | 0 | 0 | 0 |
| runs/caption-sync/caption-sync-v1/word-timeline.json | json | 2 | 2 | 6 | 0 |
| runs/caption-sync/caption-sync-v1/words.vtt | vtt | 2 | 0 | 0 | 0 |

## Law index

- **S1** `word_negative_gap` — error
- **S2** `word_outside_cue` — error
- **S3** `word_nonpositive` — error
- **S4** `cue_dead_air` — advisory
- **S5** `burst_cps_over` — error
- **S6** `payload_mismatch` — error
- **S7** `malformed_sub_timing` — error
- **S8** `unit_suspect_ms` — advisory

## Grounding

- WebVTT timestamp-tag ordering/bounds: https://www.w3.org/TR/webvtt1/
- Reading-speed cap 20 CPS adult / 17 CPS children: https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977-English-USA-Timed-Text-Style-Guide
- The 20 CPS default is a Netflix TTSG I.14 delivery convention, not a WCAG requirement; WCAG 1.2.2 asks only that captions exist.
