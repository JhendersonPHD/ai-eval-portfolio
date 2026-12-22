# CUA virtual-scroll miss report — Wave 287

_Generated 2026-12-22T21:57:51+00:00 from `cua_virtual_scroll_miss_example.jsonl` — schema `l3-portfolio/virtual-scroll-miss/v1`._

## Summary

4 records across 2 lists (11 lookups, 18 attempts); overall stale-DOM-index miss rate 44.4%, mean retries 0.636, unconverged 1; budget miss rate <= 50.0% and mean retries <= 1.000 and unconverged == 0.

## Per-list census

| list | records | lookups | attempts | miss rate | mean retries | unconverged | all records within |
|---|---|---|---|---|---|---|---|
| feed | 2 | 5 | 9 | 44.4% | 0.800 | 0 | yes |
| inventory | 2 | 6 | 9 | 44.4% | 0.500 | 1 | NO |

## Per-record detail

| record | list | lookups | attempts | misses | miss rate | retries | mean retries | unconverged | within budget |
|---|---|---|---|---|---|---|---|---|---|
| f1 | feed | 2 | 3 | 1 | 33.3% | 1 | 0.500 | 0 | yes |
| f2 | feed | 3 | 6 | 3 | 50.0% | 3 | 1.000 | 0 | yes |
| i1 | inventory | 3 | 6 | 3 | 50.0% | 3 | 1.000 | 0 | yes |
| i2 | inventory | 3 | 3 | 1 | 33.3% | 0 | 0.000 | 1 | NO |

**VERDICT: FAIL** — i2 unconverged 1 > 0.

## Over-budget records

- **i2** (inventory): 1 unconverged lookup(s).

## Laws

- ORDER: records by (list_id, record_id); lists alphabetical; input line order irrelevant.
- MISS: an attempt with found == false is a stale-DOM-index miss; miss_rate = misses / attempts (3dp).
- RETRY: retries = len(attempts) - 1 per lookup; mean_retries = retries-sum / lookups (3dp, every lookup in the denominator).
- UNCONVERGED: a lookup whose LAST attempt has found == false never landed in the window.
- BUDGET: per record: within iff miss_rate <= 0.5 AND mean_retries <= 1.0 AND unconverged == 0 (boundaries PASS).
- VERDICT: PASS iff EVERY record within budget; one reason per failed record-law, records sorted.
- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate record_id, missing/blank/non-str list_id, total_rows/window_size non-int or <= 0 (bools fail), empty lookups or attempts, row/dom_index non-int or out of range, found non-bool.
- GATE: --fail-on-miss-rate N -> rc 4 when ANY record miss_rate > N; N < 0 -> rc 3; rc 4 precedes the verdict rc.
- DETERMINISM: two runs are byte-identical; the --json envelope carries md_sha256 bound to the MD bytes.
- ZERO-HTTP: no URL scheme anywhere in this report.

## Citations (verified live via search_hub; scheme-less by law)

- testproject.to testing virtualized tables, windowing and row recycling in browser automation
- github.com/sveltejs/svelte/issues/4096 (windowing / virtualized list feature)
- dev.to bnevilleoneill windowing wars: react-virtualized vs react-window
- dev.to praekiko what is windowing (react-window, react-virtualized)
