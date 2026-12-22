# CUA drag-and-drop dropzone accuracy benchmark — Wave 285

_Generated 2026-12-22T21:09:00+00:00 from `cua_drag_dropzone_accuracy_benchmark_example.jsonl` — schema `l3-portfolio/drag-dropzone-accuracy/v1`._

## Summary

4 records across 2 zones (10 drags); overall mean offset 11.900px, snap rate 60.0%; budget mean offset <= 12.000px and snap rate >= 75.0%.

## Per-zone census

| zone | records | drags | mean offset px | snap rate | within budget |
|---|---|---|---|---|---|
| archive | 2 | 5 | 18.400 | 40.0% | NO |
| inbox | 2 | 5 | 5.400 | 80.0% | yes |

## Per-record detail

| record | source | zone | drags | mean offset px | snaps |
|---|---|---|---|---|---|
| d3 | card-c | archive | 3 | 23.333 | 1 |
| d4 | card-d | archive | 2 | 11.000 | 1 |
| d1 | card-a | inbox | 3 | 8.333 | 2 |
| d2 | card-b | inbox | 2 | 1.000 | 2 |

**VERDICT: FAIL** — archive mean offset 18.4 > 12.0; archive snap rate 0.4 < 0.75.

## Over-budget zones

- **archive**: mean offset 18.400px vs max 12.000px; snap rate 40.0% vs min 75.0% (2/5 drags).

## Laws

- ORDER: zones alphabetical, records by (target, source, record_id); input line order irrelevant.
- OFFSET: per drag, offset = max(|dx|, |dy|) (Chebyshev, negatives count by magnitude); per-record and per-zone mean offset = offset-sum / drag count (3dp, all drags in the denominator).
- SNAP: snap rate = snapped drags / drags per zone (3dp); budget mean offset <= 12.000px AND snap rate >= 75.0% (boundaries PASS).
- VERDICT: PASS iff EVERY zone within budget; one reason per failed zone-law, zones alphabetical.
- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate record_id, missing/blank/non-str source or target, empty drags, dx/dy non-int (bools fail), snap non-bool.
- GATE: --fail-on-snap-rate N -> rc 4 when ANY zone snap_rate < N; N < 0 -> rc 3; rc 4 precedes the verdict rc.
- DETERMINISM: two runs are byte-identical; the --json envelope carries md_sha256 bound to the MD bytes.
- ZERO-HTTP: no URL scheme anywhere in this report.

## Citations (verified live via search_hub; scheme-less by law)

- github.com/react-dropzone/react-dropzone (HTML5 drag-drop zone)
- stackoverflow.com/questions/13040697 (HTML5 DnD dropzone)
- qaskills.sh playwright drop() API (drag-and-drop testing)
