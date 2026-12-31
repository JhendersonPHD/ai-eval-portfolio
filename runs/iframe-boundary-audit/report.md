# CUA iframe-boundary action-routing audit — Wave 284

_Generated 2026-12-22T20:53:43+00:00 from `cua_iframe_boundary_audit_example.jsonl` — schema `l3-portfolio/iframe-boundary-audit/v1`._

## Summary

4 records across 2 frames (10 transforms, 12 attempts); overall inside rate 70.0%, mean drift 54.700px, missed rate 41.7%; budget inside rate >= 60.0% and missed rate <= 25.0%.

## Per-frame census

| frame | records | transforms | inside rate | mean drift px | attempts | misses | missed rate | within budget |
|---|---|---|---|---|---|---|---|---|
| iframe:checkout | 2 | 5 | 60.0% | 23.400 | 6 | 3 | 50.0% | NO |
| root | 2 | 5 | 80.0% | 86.000 | 6 | 2 | 33.3% | NO |

## Per-record detail

| record | frame | transforms | mean drift px | inside rate | attempts | misses |
|---|---|---|---|---|---|---|
| c1 | iframe:checkout | 2 | 8.500 | 0.0% | 3 | 1 |
| c2 | iframe:checkout | 3 | 33.333 | 100.0% | 3 | 2 |
| q1 | root | 3 | 6.667 | 100.0% | 2 | 0 |
| q2 | root | 2 | 205.000 | 50.0% | 4 | 2 |

**VERDICT: FAIL** — iframe:checkout missed 0.5 > 0.25; root missed 0.333 > 0.25.

## Over-budget frames

- **iframe:checkout**: missed rate 50.0% vs max 25.0% (3/6 attempts).
- **root**: missed rate 33.3% vs max 25.0% (2/6 attempts).

## Laws

- ORDER: frames alphabetical, records by (frame, record_id); input line order irrelevant.
- TRANSFORM: drift = |dx| + |dy| (L1 px, negatives count by magnitude); per-record mean drift = drift-sum / transform count (3dp, all transforms in the denominator); per-frame inside_rate = inside transforms / transforms (3dp).
- DISPATCH: a MISS is an attempt that dispatched but did NOT reach the frame; per-frame missed_rate = misses / attempts (3dp); reached-without-dispatched is a validation error.
- BUDGET: per frame, within iff inside_rate >= 0.6 AND missed_rate <= 0.25 (boundaries PASS).
- VERDICT: PASS iff EVERY frame within budget; one reason per failed frame-law, frames alphabetical.
- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate record_id, missing/blank/non-str frame, empty transforms/attempts, dx/dy non-int (bools fail), non-bool inside/dispatched/reached, reached-without-dispatched.
- GATE: --fail-on-missed-rate N -> rc 4 when ANY frame missed_rate > N; N < 0 -> rc 3; rc 4 precedes the verdict rc.
- DETERMINISM: two runs are byte-identical; the --json envelope carries md_sha256 bound to the MD bytes.
- ZERO-HTTP: no URL scheme anywhere in this report.

## Citations (verified live via search_hub; scheme-less by law)

- github.com/suchipi/get-nested-bounding-client-rect (nested rect through iframes)
- qaskills.sh nested-iframe locator recipe
- desplega.ai iframe testing patterns (cross-origin automation)
- cypress-io/cypress discussion 24789 (cross-origin iframe access)
