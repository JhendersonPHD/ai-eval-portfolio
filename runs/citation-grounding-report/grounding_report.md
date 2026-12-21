# Synthetic claim-to-source grounding audit

_5 claims · 3 sources · 5 citations · schema `l3-portfolio/citation-grounding-report/v1`_

## Summary

| metric | value |
| --- | ---: |
| supported sentences | 5/5 |
| partial sentences | 0/5 |
| unsupported sentences | 0/5 |
| unsupported-sentence ratio (USR) | 0.00% |
| mean sentence coverage | 100.00% |
| corpus source coverage | 97.93% |
| broken span indices | 0 |
| repeat citations (same span reused; counted once) | 0 |

## Findings

_none — every citation resolves and every sentence is fully supported._

## Claims

| id | status | coverage | supported/total tokens | valid/total citations |
| --- | --- | ---: | ---: | ---: |
| `C1` | supported | 100.00% | 9/9 | 1/1 |
| `C2` | supported | 100.00% | 7/7 | 1/1 |
| `C3` | supported | 100.00% | 7/7 | 1/1 |
| `C4` | supported | 100.00% | 10/10 | 1/1 |
| `C5` | supported | 100.00% | 12/12 | 1/1 |

## Sources

| id | characters | covered characters | coverage | claims citing |
| --- | ---: | ---: | ---: | ---: |
| `S1` | 90 | 85 | 94.44% | 2 |
| `S2` | 82 | 82 | 100.00% | 2 |
| `S3` | 69 | 69 | 100.00% | 1 |

## Method (the honest limits)

- Support is LEXICAL: a claim token counts as supported when the same token (casefolded, punctuation stripped, intra-word apostrophes kept) occurs in the union of its cited span texts. This is not entailment, so a correct paraphrase with no shared token reads as unsupported.
- A source's coverage is the UNION of its cited spans: overlapping and duplicated spans count once.
- Sentence coverage is 100.0% only when every token of the sentence appears in the cited evidence; anything lower is `partial`, and zero evidence or zero coverage is `unsupported`.
