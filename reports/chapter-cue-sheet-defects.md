# Chapter cue-sheet validation (W183)

Schema `l3-portfolio/chapter-cue-sheet/v1` — source=defects.json clip_duration_s=30.0 chapters=4 findings=6 advisories=1 by_law={"D1": 1, "G1": 1, "M1": 1, "N1": 1, "O1": 2}

tol_s=0.0 min_chapter_s=2.0

| # | start_s | end_s | duration_s | title |
|---|---|---|---|---|
| 0 | 0.000 | 7.500 | 7.500 | Hook |
| 1 | 9.000 | 15.000 | 6.000 | Hook |
| 2 | 14.000 | 14.000 | 0.000 | Stutter |
| 3 | 12.000 | 31.000 | 19.000 | Result |

## Findings

- `D1` chapter 3 (1.000s) — end 31.000 exceeds clip duration 30.000
- `G1` chapter 1 (1.500s) — 1.500s uncovered after previous end 7.500
- `M1` chapter 3 (2.000s) — start 12.000 precedes previous start 14.000
- `N1` chapter 2 (0.000s) — duration 0.000s is not positive
- `O1` chapter 2 (1.000s) — 1.000s overlaps previous end 15.000
- `O1` chapter 3 (2.000s) — 2.000s overlaps previous end 14.000

## Advisories

- `A2` chapter 1 — duplicate title 'Hook'

