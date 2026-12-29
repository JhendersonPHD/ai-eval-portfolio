# W517 — MM4 transcript sync audit (JSON words[] rate spikes + punctuation)

Schema `l3-portfolio/transcript-sync/v1`. Files audited 6 (non-transcript JSON skipped: 298), cues 41, cues with a word track 2, words 6.

**Errors 19 | advisories 1**. Caps: word 25 cps (1.25x Netflix 20 CPS adult), window 200 wpm over 6 words, terminal required from 3 words, breath ceiling 25 words.

| law | name | sev | file | cue | detail |
|---|---|---|---|---|---|
| M1 | malformed_word | error | runs/caption-sync/caption-sync-v1/head-gap.json | -1 | transcript-shaped document carries no words[] track: rate spikes cannot be graded (fail-closed, not a silent skip) |
| M1 | malformed_word | error | runs/caption-sync/caption-sync-v1/tail-deadair.json | -1 | transcript-shaped document carries no words[] track: rate spikes cannot be graded (fail-closed, not a silent skip) |
| P1 | terminal_punct_missing | error | runs/caption-sync/caption-sync-v1/word-timeline.json | 1 | cue ends with no terminal punctuation: 'echo' (4 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| M1 | malformed_word | error | runs/h3-caption-safezone/captions-916.json | -1 | transcript-shaped document carries no words[] track: rate spikes cannot be graded (fail-closed, not a silent skip) |
| P1 | terminal_punct_missing | error | runs/h3-caption-safezone/captions-916.json | 0 | cue ends with no terminal punctuation: 'boundary' (7 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| P1 | terminal_punct_missing | error | runs/h3-caption-safezone/captions-916.json | 1 | cue ends with no terminal punctuation: '18px' (4 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| P1 | terminal_punct_missing | error | runs/h3-caption-safezone/captions-916.json | 2 | cue ends with no terminal punctuation: 'EVAL' (3 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| P1 | terminal_punct_missing | error | runs/h3-caption-safezone/captions-916.json | 3 | cue ends with no terminal punctuation: '27' (3 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| P1 | terminal_punct_missing | error | runs/h3-caption-safezone/captions-916.json | 4 | cue ends with no terminal punctuation: 'dFID' (4 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| P1 | terminal_punct_missing | error | runs/h3-caption-safezone/captions-916.json | 5 | cue ends with no terminal punctuation: 'weeks' (7 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| P1 | terminal_punct_missing | error | runs/h3-caption-safezone/captions-916.json | 6 | cue ends with no terminal punctuation: 'ctx' (5 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| P1 | terminal_punct_missing | error | runs/h3-caption-safezone/captions-916.json | 7 | cue ends with no terminal punctuation: 'silently' (4 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| P1 | terminal_punct_missing | error | runs/h3-caption-safezone/captions-916.json | 8 | cue ends with no terminal punctuation: 'poisoned' (3 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| P1 | terminal_punct_missing | error | runs/h3-caption-safezone/captions-916.json | 10 | cue ends with no terminal punctuation: 'edge' (5 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| M1 | malformed_word | error | runs/h3-subtitle-cps-band/subtitle-cps-band-v1.json | -1 | transcript-shaped document carries no words[] track: rate spikes cannot be graded (fail-closed, not a silent skip) |
| P2 | unbroken_clause_run | advisory | runs/h3-subtitle-cps-band/subtitle-cps-band-v1.json | -1 | 28 consecutive words carry no comma, colon, dash or terminal break (ceiling 25): 'A single line of caption copy that runs past the budget One short two s…' |
| P1 | terminal_punct_missing | error | runs/h3-subtitle-cps-band/subtitle-cps-band-v1.json | 3 | cue ends with no terminal punctuation: 'budget' (11 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| P1 | terminal_punct_missing | error | runs/h3-subtitle-cps-band/subtitle-cps-band-v1.json | 4 | cue ends with no terminal punctuation: 'short' (6 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| P1 | terminal_punct_missing | error | runs/h3-subtitle-cps-band/subtitle-cps-band-v1.json | 5 | cue ends with no terminal punctuation: 'now</i>' (4 words) — an unpunctuated transcript breaks TTS prosody and every caption clause boundary |
| M1 | malformed_word | error | runs/vtt-chapters/intro-chapters.json | -1 | transcript-shaped document carries no words[] track: rate spikes cannot be graded (fail-closed, not a silent skip) |

## Files

| file | cues | cues+words | words | zero-dur | malformed |
|---|---|---|---|---|---|
| runs/caption-sync/caption-sync-v1/head-gap.json | 2 | 0 | 0 | 0 | 1 |
| runs/caption-sync/caption-sync-v1/tail-deadair.json | 3 | 0 | 0 | 0 | 1 |
| runs/caption-sync/caption-sync-v1/word-timeline.json | 2 | 2 | 6 | 1 | 0 |
| runs/h3-caption-safezone/captions-916.json | 11 | 0 | 0 | 0 | 1 |
| runs/h3-subtitle-cps-band/subtitle-cps-band-v1.json | 18 | 0 | 0 | 0 | 1 |
| runs/vtt-chapters/intro-chapters.json | 5 | 0 | 0 | 0 | 1 |

## Notes

- not JSON: Expecting property name enclosed in double quotes: line 1 column 11 (char 10)
- not JSON: Expecting property name enclosed in double quotes: line 3 column 1 (char 13)
- not JSON: Expecting value: line 1 column 1 (char 0)
- not JSON: Expecting value: line 1 column 1 (char 0)
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped
- not transcript-shaped

## Law index

- **T1** `word_cps_spike` — error
- **T2** `window_wpm_spike` — error
- **P1** `terminal_punct_missing` — error
- **P2** `unbroken_clause_run` — advisory
- **M1** `malformed_word` — error

## Incumbency (delegated, not re-graded)

- word interval algebra (gap/overlap/outside-cue/zero-length): caption_subcue_timing_cli.py W366 S1-S3
- cue-level burst CPS over the active union: W366 S5; average cue rate: W508 R1; whole-script wpm: W323
- storyboard declared-vs-recomputed word_count / runtime: narration_pacing_cli.py N1-N4

## Grounding

- professional narration ~150 wpm, range 140-160: https://www.parlixa.com/blog/words-per-minute-voice-over
- baseline 150-160 wpm, 170+ only for action: https://synvoice.io/blog/audiobook-narration-tips
- ACX ~9,300 words per finished hour (~155 wpm): https://clipeasy.app/answers/how-fast-do-audiobook-narrators-read-in-words-per-minute
- TTSG I.14 20 CPS adult cap (T1 = cap x 1.25 at word scale); TTSG II.15 U.S. punctuation norms: https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977-English-USA-Timed-Text-Style-Guide
- thought groups = one breath cluster (P2 ceiling): https://getspeakright.com/blog/how-to-use-thought-groups-in-english
