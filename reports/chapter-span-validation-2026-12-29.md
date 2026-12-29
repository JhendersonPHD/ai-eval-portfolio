# Chapter span validation — l3-portfolio/chapter-span-validator/v1

Manifests: 4 · findings: 8 · advisories: 8 · tol_s 0.050 · min_span_s 10.0 · min_chapters 3 · strict False

| law | name | count |
|---|---|---|
| A4 | open_spans_only | 2 |
| A5 | chapter_below_min_span | 6 |
| S0 | malformed_manifest | 3 |
| S1 | non_monotonic_or_equal_start | 3 |
| S2 | zero_or_negative_span | 1 |
| S3 | total_duration_mismatch | 1 |

## chapter-cue-sheet/clean.json
- chapters 4 · parsed 4 · declared total 30.0 (clip_duration_s) · coverage end 30.0
- _A5_ [0] chapter spans 7.500s, under the 10.0s floor (S5-class: hard with --strict-advisories)
- _A5_ [1] chapter spans 7.500s, under the 10.0s floor (S5-class: hard with --strict-advisories)
- _A5_ [2] chapter spans 7.500s, under the 10.0s floor (S5-class: hard with --strict-advisories)
- _A5_ [3] chapter spans 7.500s, under the 10.0s floor (S5-class: hard with --strict-advisories)

## chapter-cue-sheet/defects.json
- chapters 4 · parsed 4 · declared total 30.0 (clip_duration_s) · coverage end 31.0
- **S1** [3] start 12.000s is at or before previous start 14.000s (equal starts are a zero-length chapter)
- **S2** [2] span 0.000s is zero or negative (start 14.000s, end 14.000s)
- **S3** [3] end 31.000s runs 1.000s past declared total 30.000s
- _A5_ [0] chapter spans 7.500s, under the 10.0s floor (S5-class: hard with --strict-advisories)
- _A5_ [1] chapter spans 6.000s, under the 10.0s floor (S5-class: hard with --strict-advisories)

## clean.json
- chapters 6 · parsed 6 · declared total 96.7 (duration_s) · coverage end None
- _A4_ [-1] no chapter carries an end key; S2/S3/S5 undecidable (start-only axis belongs to the marker incumbent)

## defective.json
- chapters 10 · parsed 7 · declared total 96.7 (duration_s) · coverage end None
- **S0** [7] timestamp is negative
- **S0** [8] unparsable timestamp string '1：05'
- **S0** [9] unparsable timestamp string 'not-a-time'
- **S1** [3] start 40.000s is at or before previous start 40.000s (equal starts are a zero-length chapter)
- **S1** [4] start 30.000s is at or before previous start 40.000s (equal starts are a zero-length chapter)
- _A4_ [-1] no chapter carries an end key; S2/S3/S5 undecidable (start-only axis belongs to the marker incumbent)

