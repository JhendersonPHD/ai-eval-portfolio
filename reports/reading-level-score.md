# Prose reading-level score — 3 file(s)

_Schema: l3-portfolio/reading-level-score/v1 · max sentence 25 words · max passive 10% · max jargon 5% · min sentences 5_

## Documents

| File | Sentences | Words | Avg words | Longest | Passive | Undefined acronyms | Jargon density |
|------|----------:|------:|----------:|--------:|--------:|---------------------|---------------:|
| clean.md | 8 | 70 | 8.8 | 15 | 0 (0.0%) | — | 0.0% |
| defective.md | 6 | 76 | 12.7 | 40 | 2 (33.3%) | SLO, TTFB | 5.3% |
| no_prose.md | 0 | 0 | 0.0 | 0 | 0 (0.0%) | — | 0.0% |

## Findings

| File | Line | Law | Kind | Value | Limit | Detail |
|------|-----:|-----|------|------:|------:|--------|
| defective.md | 11 | J1 | undefined_acronym | 2 | — | SLO is used 2 time(s) (first at line 11) and never expanded as 'Full Form (SLO)' or 'SLO (Full Form)': a non-expert reader has no way in |
| defective.md | 11 | J1 | undefined_acronym | 2 | — | TTFB is used 2 time(s) (first at line 11) and never expanded as 'Full Form (TTFB)' or 'TTFB (Full Form)': a non-expert reader has no way in |
| defective.md | 0 | J2 | jargon_density_over_cap | 0.0526 | 0.05 | 4 undefined-acronym tokens of 76 words (5.3%) is above --max-jargon-density 5% |
| defective.md | 0 | P1 | passive_ratio_over_cap | 0.3333 | 0.1 | 2 of 6 sentences are passive (33.3%), above --max-passive-ratio 10%: L7 'was curated'; L11 'is defined' |
| defective.md | 7 | S1 | sentence_too_long | 40 | 25 | 40 words exceeds --max-sentence-words 25: The model was trained on a corpus that was curated by a tea… |
| no_prose.md | 0 | X1 | no_prose | — | — | the document has no scorable prose sentence: every ratio below is undefined, so the draft cannot be scored |

## Advisories

_None._

_Total: 6 finding(s), 0 advisory(ies)._
