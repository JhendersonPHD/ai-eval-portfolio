# Selector stability decay across DOM revisions

**selector_stability_decay** -- survival of CSS/ARIA/role locators over 4 simulated DOM revisions (5 locators, 20 cells).

- **verdict: PASS** -- survival_rate 0.600 >= floor 0.600 (2 stable, 3 broken; mean first break 0.667)

## Per-kind survival

| kind | locators | alive | cells | survival_rate |
|---|---|---|---|---|
| aria | 2 | 5 | 8 | 0.625 |
| css | 2 | 5 | 8 | 0.625 |
| role | 1 | 2 | 4 | 0.500 |

## Decay census (per revision)

| revision | alive | broken | survival_rate |
|---|---|---|---|
| 0 | 4 | 1 | 0.800 |
| 1 | 2 | 3 | 0.400 |
| 2 | 3 | 2 | 0.600 |
| 3 | 3 | 2 | 0.600 |

## Locator detail

| locator_id | kind | first_break | survived |
|---|---|---|---|
| aria-1 | aria | null | yes |
| aria-2 | aria | 1 | no |
| css-1 | css | null | yes |
| css-2 | css | 1 | no |
| role-1 | role | 0 | no |
