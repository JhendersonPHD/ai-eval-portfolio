# CUA transient-target race report — Wave 289

_Generated 2026-12-22T22:12:12+00:00 from `cua_transient_target_race_example.jsonl` — schema `l3-portfolio/transient-target-race/v1`._

## Summary

3 records across 2 targets (9 hover-click trials); overall won rate 66.7% (6/9), near losses 1, hard losses 2; budget won rate >= 75.0% and hard losses == 0 (GRACE_MS = 50).

## Per-target census

| target | records | trials | wins | won rate | near losses | hard losses | all records within |
|---|---|---|---|---|---|---|---|
| popover_menu | 1 | 3 | 3 | 100.0% | 0 | 0 | yes |
| tooltip_help | 2 | 6 | 3 | 50.0% | 1 | 2 | NO |

## Per-record detail

| record | target | trials | wins | won rate | near losses | hard losses | within budget |
|---|---|---|---|---|---|---|---|
| r3 | popover_menu | 3 | 3 | 100.0% | 0 | 0 | yes |
| r1 | tooltip_help | 4 | 3 | 75.0% | 1 | 0 | yes |
| r2 | tooltip_help | 2 | 0 | 0.0% | 0 | 2 | NO |

**VERDICT: FAIL** — r2 won rate 0.0 < 0.75; r2 hard losses 2 > 0.

## Over-budget records

- **r2** (tooltip_help): won rate 0.0% vs min 75.0%; 2 hard loss(es).

## Laws

- ORDER: records by (target_id, record_id); targets alphabetical; input line order irrelevant.
- RACE: per trial WON iff click_ms < vanish_ms (strictly; click_ms == vanish_ms is a LOSS); won_rate = wins / trials (3dp).
- NEAR/HARD: a lost trial with click_ms - vanish_ms <= GRACE_MS (50) is a NEAR loss; beyond it a HARD loss.
- BUDGET: per record: within iff won_rate >= 0.75 AND hard_losses == 0 (boundaries PASS; near losses tolerated).
- VERDICT: PASS iff EVERY record within budget; one reason per failed record-law, records sorted.
- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate record_id, missing/blank/non-str target_id, empty trials, hover_ms/vanish_ms non-int or <= 0 (bools fail), click_ms non-int or < 0.
- GATE: --fail-on-won-rate N -> rc 4 when ANY record won_rate < N (LOW rate fires); N < 0 -> rc 3; rc 4 precedes the verdict rc.
- DETERMINISM: two runs are byte-identical; the --json envelope carries md_sha256 bound to the MD bytes.
- ZERO-HTTP: no URL scheme anywhere in this report.

## Citations (verified live via search_hub; scheme-less by law)

- halfaccessible.com hover tooltip that vanishes before the pointer can reach it
- browserbash.com how to test tooltips, popovers and hover states with AI
- techinterview.org build a tooltip and popover system
- gravity-ui.com design guides popover (transient lifetime)
- setproduct.com tooltip UI design (why tooltips quietly hurt)
