# A11y Locator Resilience — Checkout toolbar — locator resilience under 8 DOM mutations

- elements: 7 · locators: 8 (css 3, xpath 2, aria 3) · mutations: 8
- pooled survival winner: **aria 83.3%**
- marks: Y = survived (exactly 1 match) · X = broken (0) · A = ambiguous (2+); symbol is never the sole carrier (survived column repeats it).

## Locator x mutation matrix

| locator | kind | M1 | M2 | M3 | M4 | M5 | M6 | M7 | M8 | survived |
|---|---|---|---|---|---|---|---|---|---|---|
| css-id-submit | css | Y | Y | Y | Y | Y | Y | Y | Y | 8/8 |
| css-primary-class | css | Y | X | Y | Y | Y | A | Y | Y | 6/8 |
| css-child-button | css | X | Y | Y | Y | X | A | Y | Y | 5/8 |
| xpath-id | xpath | Y | Y | Y | Y | Y | Y | Y | Y | 8/8 |
| xpath-button-text | xpath | X | Y | X | Y | Y | A | Y | Y | 5/8 |
| aria-pay-button | aria | Y | Y | X | Y | Y | A | Y | Y | 6/8 |
| aria-help-link | aria | Y | Y | Y | Y | Y | Y | Y | X | 7/8 |
| aria-email-textbox | aria | Y | Y | Y | Y | Y | Y | X | Y | 7/8 |

## Per-locator survival

| locator | kind | expr | survived | rate % | first broken |
|---|---|---|---|---|---|
| css-id-submit | css | #submit | 8/8 | 100.0 | none |
| css-primary-class | css | .btn-primary | 6/8 | 75.0 | M2 |
| css-child-button | css | div.toolbar > button | 5/8 | 62.5 | M1 |
| xpath-id | xpath | //*[@id='submit'] | 8/8 | 100.0 | none |
| xpath-button-text | xpath | //button[text()='Pay now'] | 5/8 | 62.5 | M1 |
| aria-pay-button | aria | button+Pay now | 6/8 | 75.0 | M3 |
| aria-help-link | aria | link+Help | 7/8 | 87.5 | M8 |
| aria-email-textbox | aria | textbox+Email address | 7/8 | 87.5 | M7 |

## Pooled survival by kind

| kind | locators | pairs | survived | rate % | rank |
|---|---|---|---|---|---|
| css | 3 | 24 | 19 | 79.2 | 3 |
| xpath | 2 | 16 | 13 | 81.2 | 2 |
| aria | 3 | 24 | 20 | 83.3 | 1 |

## Per-mutation breakage

| mutation | label | op | broken | ambiguous | survived |
|---|---|---|---|---|---|
| M1 | Submit button demoted to bare div (explicit role kept) | rename_tag | 2 | 0 | 6 |
| M2 | Primary class dropped | set_attr | 1 | 0 | 7 |
| M3 | Button label shortened | set_text | 2 | 0 | 6 |
| M4 | Toolbar children reversed (control: nothing breaks) | reorder_children | 0 | 0 | 8 |
| M5 | Submit wrapped in an extra div | wrap | 1 | 0 | 7 |
| M6 | Duplicate submit sibling inserted | dup_sibling | 0 | 4 | 4 |
| M7 | Email aria-label removed | remove_attr | 1 | 0 | 7 |
| M8 | Help link given explicit role | add_attr | 1 | 0 | 7 |

## Findings

- Pooled survival winner: aria (83.3%) over xpath 81.2%, css 79.2%.
- Always survives (8/8): css-id-submit, xpath-id.
- Never survives: none.
- Most destructive mutation: M6 Duplicate submit sibling inserted — 4 non-survivals (0 broken, 4 ambiguous).
