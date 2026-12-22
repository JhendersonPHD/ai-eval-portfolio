# Grounding error-bucket fix digest — Synthetic CUA grounding failures

- buckets: 8 · tasks: 10 · total retries: 23 · error kinds: 5 · viewports: 3

## Prioritized fix table

| rank | error_kind | viewport | tasks | retries | mean retry | priority | fix hint |
|---|---|---|---|---|---|---|---|
| 1 | off_target | mobile | 3 | 5 | 1.7 | 8 | snap clicks to the element box center; check the strip-height floor |
| 2 | timeout | tablet | 1 | 5 | 5.0 | 6 | raise the settle cap; retry after scroll-into-view |
| 3 | guessed_vlm | mobile | 1 | 4 | 4.0 | 5 | merge label+placeholder names before falling back to the VLM |
| 4 | timeout | mobile | 1 | 3 | 3.0 | 4 | raise the settle cap; retry after scroll-into-view |
| 5 | timeout | desktop | 1 | 2 | 2.0 | 3 | raise the settle cap; retry after scroll-into-view |
| 6 | ambiguous | desktop | 1 | 2 | 2.0 | 3 | disambiguate by role and ancestor scope before matching |
| 7 | off_target | desktop | 1 | 1 | 1.0 | 2 | snap clicks to the element box center; check the strip-height floor |
| 8 | miss | mobile | 1 | 1 | 1.0 | 2 | extend corpus targets; merge label+placeholder names |
