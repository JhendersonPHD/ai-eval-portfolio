# OCR-vs-DOM grounding mismatch matrix — Synthetic OCR-box vs DOM-selector grounding pairs

- pairs: 15 · matched: 4 · mismatched: 11 · hits: 9 · misses: 6 · buckets: 7 · band A: 4 · band B: 2 · band C: 6 · n/a: 2 · verdict: FAIL

## Source comparison

| source | pairs | hits | misses | hit rate |
|---|---|---|---|---|
| ocr_box | 7 | 2 | 5 | 0.286 |
| dom_selector | 8 | 7 | 1 | 0.875 |

## Mismatch matrix (bucket × source)

| bucket | source | pairs | hits | misses | hit rate | band | fix hint |
|---|---|---|---|---|---|---|---|
| text_match | ocr_box | 2 | 1 | 1 | 0.5 | band_b | text grounded; audit click targeting when the outcome is miss |
| text_match | dom_selector | 2 | 2 | 0 | 1.0 | band_c | text grounded; audit click targeting when the outcome is miss |
| ocr_truncation | ocr_box | 2 | 1 | 1 | 0.5 | band_b | widen OCR boxes / raise the OCR confidence floor before clicking |
| ocr_truncation | dom_selector | 1 | 1 | 0 | 1.0 | band_c | widen OCR boxes / raise the OCR confidence floor before clicking |
| ocr_garbled | ocr_box | 1 | 0 | 1 | 0.0 | band_a | re-run OCR at higher DPI or swap the OCR engine for the region |
| ocr_garbled | dom_selector | 1 | 1 | 0 | 1.0 | band_c | re-run OCR at higher DPI or swap the OCR engine for the region |
| dom_hidden | ocr_box | 1 | 0 | 1 | 0.0 | band_a | prefer DOM accessible text over OCR when CSS hides generated content |
| dom_hidden | dom_selector | 1 | 1 | 0 | 1.0 | band_c | prefer DOM accessible text over OCR when CSS hides generated content |
| duplicate_text | ocr_box | 1 | 0 | 1 | 0.0 | band_a | disambiguate with a second anchor (position or aria role) before clicking |
| duplicate_text | dom_selector | 1 | 1 | 0 | 1.0 | band_c | disambiguate with a second anchor (position or aria role) before clicking |
| icon_only | ocr_box | 0 | 0 | 0 | n/a | na | fall back to aria-label/icon-name grounding when OCR yields no text |
| icon_only | dom_selector | 1 | 1 | 0 | 1.0 | band_c | fall back to aria-label/icon-name grounding when OCR yields no text |
| stale_selector | ocr_box | 0 | 0 | 0 | n/a | na | re-resolve selectors after layout shifts; refresh the DOM snapshot |
| stale_selector | dom_selector | 1 | 0 | 1 | 0.0 | band_a | re-resolve selectors after layout shifts; refresh the DOM snapshot |

## Remediation bands

- band A (fix now): hit rate < 0.5 — 4 cells: ocr_garbled × ocr_box, dom_hidden × ocr_box, duplicate_text × ocr_box, stale_selector × dom_selector
- band B (watch): 0.5 <= hit rate < 0.8 — 2 cells: text_match × ocr_box, ocr_truncation × ocr_box
- band C (healthy): hit rate >= 0.8 — 6 cells: text_match × dom_selector, ocr_truncation × dom_selector, ocr_garbled × dom_selector, dom_hidden × dom_selector, duplicate_text × dom_selector, icon_only × dom_selector
- n/a: zero pairs — 2 cells: icon_only × ocr_box, stale_selector × ocr_box

## Mismatch findings

| pair_id | element_id | bucket | ocr_text | dom_text | clicked_via | outcome | fix hint |
|---|---|---|---|---|---|---|---|
| odm05 | btn-download | ocr_truncation | Download report | Download quarterly report | ocr_box | miss | widen OCR boxes / raise the OCR confidence floor before clicking |
| odm06 | btn-export | ocr_truncation | Export | Export CSV | ocr_box | hit | widen OCR boxes / raise the OCR confidence floor before clicking |
| odm07 | btn-save-draft | ocr_truncation | Save draft | Save draft and continue | dom_selector | hit | widen OCR boxes / raise the OCR confidence floor before clicking |
| odm08 | btn-confirm | ocr_garbled | Cntirm | Confirm | ocr_box | miss | re-run OCR at higher DPI or swap the OCR engine for the region |
| odm09 | lnk-settings | ocr_garbled | Settings | Settings | dom_selector | hit | re-run OCR at higher DPI or swap the OCR engine for the region |
| odm10 | btn-next | dom_hidden |  | Next step | ocr_box | miss | prefer DOM accessible text over OCR when CSS hides generated content |
| odm11 | tab-reviews | dom_hidden |  | Reviews (12) | dom_selector | hit | prefer DOM accessible text over OCR when CSS hides generated content |
| odm12 | btn-more-a | duplicate_text | More | More | dom_selector | hit | disambiguate with a second anchor (position or aria role) before clicking |
| odm13 | btn-more-b | duplicate_text | More | More | ocr_box | miss | disambiguate with a second anchor (position or aria role) before clicking |
| odm14 | icon-cart | icon_only |  | Cart | dom_selector | hit | fall back to aria-label/icon-name grounding when OCR yields no text |
| odm15 | btn-cta | stale_selector | Buy now | Buy now | dom_selector | miss | re-resolve selectors after layout shifts; refresh the DOM snapshot |

## Laws

- CONSISTENCY LAW: bucket text_match requires whitespace-normalized ocr_text == dom_text; other buckets may carry equal texts.
- MATRIX ORDER LAW: bucket rows render in canonical BUCKETS order; absent buckets omitted; every present bucket renders BOTH source cells (zero-pair cells n/a, never dropped).
- BAND LAW: pairs == 0 -> n/a; hit rate < 0.5 -> band_a (fix now); < 0.8 -> band_b (watch); else band_c (healthy); rate = round(hits/pairs, 3).
- SOURCE LAW: per-source totals table compares ocr_box vs dom_selector clicks (rate rounded to 3 decimals).
- VERDICT LAW: PASS iff misses == 0.
- GATE LAW: --fail-on-worst-rate N (0.0 <= N <= 1.0) exits 4 when the worst non-empty cell hit rate < N; rc 3 precedes rc 4.
- FINDINGS LAW: mismatch rows (bucket != text_match) sorted by pair_id with bucket fix hints.
- MIRROR LAW: source/matrix/finding rows render verbatim from envelope records.
- DETERMINISM: no clock, no randomness; markdown_sha256 pins the render.

## Provenance

- source CSV: ops/evals/ocr_dom_mismatch_example.csv
- generator: ocr_dom_mismatch_matrix.py (wave 276, wt4_cua_grounding_v2)
- cited: https://www.llms.blog/posts/gui-agent-architectures-in-production-visual-grounding-dom-vs-pixel-parsing-and-action-spaces — DOM vs pixel grounding architectures in production GUI agents
- cited: https://arxiv.org/abs/2505.00684 — Visual Test-time Scaling for GUI Agent Grounding
