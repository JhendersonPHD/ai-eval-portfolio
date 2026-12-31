# Caption cue overlap & inversion sweep — .

Schema `l3-portfolio/caption-cue-overlap/v1` — 8 file(s), 33 cue(s), **9 finding(s)**.

Laws: OVL overlap (start < running max end, measured overlap_s), INV inverted (end <= start, signed duration_s; zero_length when equal). Touching chains are clean. Fail-closed: missing_header / zero_cues / bad_timing / unreadable.

## fixtures/chapter_audit/bad/bad.vtt — 6 cue(s): 3 finding(s)

| line | kind | seconds |
|---:|---|---:|
| 9 | overlap | 2 |
| 12 | inverted | -1.5 |
| 15 | overlap | 5 |

## fixtures/chapter_audit/good/good.vtt — 5 cue(s): clean

_No overlaps, no inversions._

## fixtures/intro-chapters.vtt — 5 cue(s): clean

_No overlaps, no inversions._

## fixtures/transcripts/eval-30s.vtt — 3 cue(s): clean

_No overlaps, no inversions._

## fixtures/transcripts/intro-30s.vtt — 3 cue(s): clean

_No overlaps, no inversions._

## fixtures/transcripts/redteam-30s.vtt — 3 cue(s): clean

_No overlaps, no inversions._

## fixtures/vtt-syntax/clean.vtt — 3 cue(s): clean

_No overlaps, no inversions._

## fixtures/vtt-syntax/defects.vtt — 5 cue(s): 6 finding(s)

| line | kind | seconds |
|---:|---|---:|
| 2 | bad_timing | 0 |
| 10 | bad_timing | 0 |
| 12 | overlap | 1 |
| 12 | zero_length | 0 |
| 19 | overlap | 3 |
| 25 | overlap | 0.98 |
