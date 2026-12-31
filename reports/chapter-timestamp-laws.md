# Chapter timestamp audit — 2 file(s)

_Schema: l3-portfolio/chapter-timestamp-laws/v1 · min gap 10s · min chapters 3 · tolerance 0s_

## Documents

| File | Markers | Duration | First | Last |
|------|--------:|---------:|------:|-----:|
| clean.json | 6 | 96.7s | 0s | 86s |
| defective.json | 8 | 96.7s | 0s | -2s |

## Findings

| File | Marker | Law | Kind | Seconds | Detail |
|------|-------:|-----|------|--------:|--------|
| defective.json | 5 | B1 | start_out_of_bounds | 0 | start 96.7s equals duration_s: the last frame has already played, so the beat is empty |
| defective.json | 6 | B1 | start_out_of_bounds | 23.3 | start 120s runs 23.3s past duration_s 96.7s: the marker names a beat that never plays |
| defective.json | 7 | B1 | start_out_of_bounds | -2 | start -2s is below 0.0: no part of a clip plays before it |
| defective.json | 1 | G1 | gap_too_small | 5 | gap 5s to the previous marker at 0s is under --min-gap-s 10s (short by 5s): a beat this short is not navigable |
| defective.json | 3 | M1 | non_monotonic_start | 0 | start 40s does not follow the previous marker at 40s (duplicate timestamp): a repeated or reversed marker yields a zero-length or negative chapter |
| defective.json | 4 | M1 | non_monotonic_start | -10 | start 30s does not follow the previous marker at 40s (goes backwards): a repeated or reversed marker yields a zero-length or negative chapter |
| defective.json | 7 | M1 | non_monotonic_start | -122 | start -2s does not follow the previous marker at 120s (goes backwards): a repeated or reversed marker yields a zero-length or negative chapter |
| defective.json | 8 | X1 | malformed_chapter_list | — | chapter 8 start '1：05' is neither a finite number nor an m:ss / h:mm:ss timestamp |
| defective.json | 9 | X1 | malformed_chapter_list | — | chapter 9 start 'not-a-time' is neither a finite number nor an m:ss / h:mm:ss timestamp |

## Advisories

_None._

_Total: 9 finding(s), 0 advisory(ies)._
