# CUA scroll-to-target visibility budget

6 records across 2 sizes (13 scroll events, 12 clicks); overall overshoot rate 38.5%, mean overshoot 84.615px, off-screen click rate 33.3%; budget 120px mean overshoot / 25% off-screen.

**VERDICT: FAIL** — mobile mean overshoot 125.0 > 120.0; mobile offscreen 0.5 > 0.25.

## Per-size census

| size | records | scroll events | overshoot rate | mean overshoot px | off-screen rate | within budget |
|---|---|---|---|---|---|---|
| desktop | 3 | 7 | 28.6% | 50.000 | 16.7% | yes |
| mobile | 3 | 6 | 50.0% | 125.000 | 50.0% | NO |

## Record table

| record | size | scroll events | overshoot events | mean overshoot px | clicks | off-screen clicks |
|---|---|---|---|---|---|---|
| r1 | desktop | 3 | 1 | 83.333 | 2 | 0 |
| r2 | desktop | 2 | 1 | 50.000 | 3 | 1 |
| r3 | desktop | 2 | 0 | 0.000 | 1 | 0 |
| r4 | mobile | 2 | 2 | 300.000 | 2 | 2 |
| r5 | mobile | 2 | 1 | 75.000 | 2 | 1 |
| r6 | mobile | 2 | 0 | 0.000 | 2 | 0 |

## Over-budget detail

- **mobile**: mean overshoot 125.000px vs budget 120px; off-screen rate 50.0% vs max 25% (3/6 clicks).

## Laws

* **ORDER** — sizes alphabetical; records sorted by record_id; input line order never matters.
* **OVERSHOOT** — overshoot event = scroll with overshoot_px > 0; rate = events / scroll events (3dp); mean = sum(px) / scroll events (zero gestures count in the denominator), 3dp.
* **OFFSCREEN** — offscreen_rate = off-screen clicks / clicks, 3dp.
* **BUDGET** — a size is within budget iff mean overshoot <= 120.0px AND offscreen rate <= 0.25; boundaries land in the PASSING side.
* **VERDICT** — PASS iff EVERY size is within budget; else FAIL with one reason per failed size-law.
* **VALIDATION** — bad JSON, missing/duplicate record_id, missing/non-str size, empty scrolls or clicks, non-int overshoot_px < 0, non-bool offscreen -> rc 3.
* **GATE** — --fail-on-offscreen-rate N -> rc 4 when ANY size's offscreen rate is ABOVE N; N < 0 -> rc 3; rc 4 precedes the verdict rc.
* **DETERMINISM** — same input bytes -> byte-identical MD; --json exports the envelope with md_sha256 bound to the rendered MD.
* **ZERO-HTTP** — citations are scheme-less text; the MD carries no URL scheme.

## Provenance

* fixture: `ops/evals/cua_scroll_visibility_budget_example.jsonl` (6 records)
* schema: `l3-portfolio/scroll-visibility-budget/v1`
* citations: www.smashingmagazine.com/2022/03/designing-better-infinite-scroll; blog.openreplay.com/virtual-scrolling-high-performance-interfaces; www.nngroup.com/articles/infinite-scrolling-tips; kreya.app/blog/using-virtual-scrolling
