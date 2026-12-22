# CUA keyboard focus-order audit — Wave 288

_Generated 2026-12-22T22:05:45+00:00 from `cua_keyboard_focus_order_example.jsonl` — schema `l3-portfolio/keyboard-focus-order/v1`._

## Summary

3 records across 2 pages (10 keyboard events, 11 expected controls); overall skip rate 27.3% (3/11), extras 2; budget skip rate <= 25.0% and extras == 0.

## Per-page census

| page | records | events | expected controls | matches | skips | skip rate | extras | all records within |
|---|---|---|---|---|---|---|---|---|
| checkout | 1 | 4 | 3 | 3 | 0 | 0.0% | 1 | NO |
| forms | 2 | 6 | 8 | 5 | 3 | 37.5% | 1 | NO |

## Per-record detail

| record | page | expected | events | matches | skips | skip rate | extras | within budget |
|---|---|---|---|---|---|---|---|---|
| c1 | checkout | 3 | 4 | 3 | 0 | 0.0% | 1 | NO |
| f1 | forms | 4 | 3 | 3 | 1 | 25.0% | 0 | yes |
| f2 | forms | 4 | 3 | 2 | 2 | 50.0% | 1 | NO |

**VERDICT: FAIL** — c1 extras 1 > 0; f2 skip rate 0.5 > 0.25; f2 extras 1 > 0.

## Over-budget records

- **c1** (checkout): 1 extra focus landings.
- **f2** (forms): skip rate 50.0% vs max 25.0%; 1 extra focus landings.

## Laws

- ORDER: records by (page_id, record_id); pages alphabetical; input line order irrelevant.
- MATCH: events walked in order with a pointer into expected_focus; an event whose focus is the FIRST remaining occurrence at/after the pointer matches and advances it.
- SKIP: a match at expected index j > pointer skips expected[pointer..j-1]; skip_rate = skips / expected length (3dp).
- EXTRA: focus not in expected_focus at all, or already behind the pointer (a revisit), counts as an extra.
- BUDGET: per record: within iff skip_rate <= 0.25 AND extras == 0 (boundaries PASS).
- VERDICT: PASS iff EVERY record within budget; one reason per failed record-law, records sorted.
- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate record_id, missing/blank/non-str page_id, expected_focus empty/non-list/element non-str, events empty/non-list, key not in (Tab, Shift+Tab), focus non-str/blank.
- GATE: --fail-on-skip-rate N -> rc 4 when ANY record skip_rate > N; N < 0 -> rc 3; rc 4 precedes the verdict rc.
- DETERMINISM: two runs are byte-identical; the --json envelope carries md_sha256 bound to the MD bytes.
- ZERO-HTTP: no URL scheme anywhere in this report.

## Citations (verified live via search_hub; scheme-less by law)

- w3.org WCAG 2.4.3 focus order (understanding SC 2.4.3)
- w3.org WAI-ARIA APG developing a keyboard interface (tab sequence, roving tabindex)
- webaim.org/techniques/keyboard (keyboard accessibility)
- nexasphere.io keyboard navigation audit checklist
- unimelb.edu.au WAI-ARIA keyboard focus (tabindex semantics)
