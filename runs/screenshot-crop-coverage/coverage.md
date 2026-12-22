# Screenshot crop coverage · Checkout page grounding coverage — desk \| tab \| phone

13 elements across 3 viewports: 5 fully visible, 5 clipped, 3 offscreen. Mean coverage 63.6%.

## Viewport buckets

| Bucket | Viewport | Size | Elements | Fully | Clipped | Offscreen | Mean cov % |
|---|---|---|---|---|---|---|---|
| desktop | desk 1280 | 1280x800 | 6 | 2 | 2 | 2 | 55.8 |
| tablet | tab 800 | 800x600 | 3 | 1 | 2 | 0 | 72.2 |
| mobile | phone 390 | 390x844 | 4 | 2 | 1 | 1 | 68.8 |
| **desktop (all)** | — | — | 6 | 2 | 2 | 2 | 55.8 |
| **tablet (all)** | — | — | 3 | 1 | 2 | 0 | 72.2 |
| **mobile (all)** | — | — | 4 | 2 | 1 | 1 | 68.8 |

## Actionable failures (worst first)

| Rank | Element | Viewport | Bucket | Coverage % | Status | Clipped sides |
|---|---|---|---|---|---|---|
| 1 | el_off_both | desk 1280 | desktop | 0.0 | OFFSCREEN | right+bottom |
| 2 | el_off_left | phone 390 | mobile | 0.0 | OFFSCREEN | left |
| 3 | el_off_right | desk 1280 | desktop | 0.0 | OFFSCREEN | right |
| 4 | el_right_clip | desk 1280 | desktop | 0.4 | CLIPPED | right |
| 5 | el_bot_clip | tab 800 | tablet | 0.5 | CLIPPED | bottom |
| 6 | el_top_clip | tab 800 | tablet | 0.667 | CLIPPED | top |
| 7 | el_left_clip | phone 390 | mobile | 0.75 | CLIPPED | left |
| 8 | el_frac_top | desk 1280 | desktop | 0.95 | CLIPPED | top |

## All elements (input order)

| # | Element | Viewport | Bucket | Coverage % | Status | Clipped sides |
|---|---|---|---|---|---|---|
| 1 | el_ok1 | desk 1280 | desktop | 1.0 | FULLY_VISIBLE | (none) |
| 2 | el_right_clip | desk 1280 | desktop | 0.4 | CLIPPED | right |
| 3 | el_off_right | desk 1280 | desktop | 0.0 | OFFSCREEN | right |
| 4 | el_off_both | desk 1280 | desktop | 0.0 | OFFSCREEN | right+bottom |
| 5 | el_frac_ok | desk 1280 | desktop | 1.0 | FULLY_VISIBLE | (none) |
| 6 | el_frac_top | desk 1280 | desktop | 0.95 | CLIPPED | top |
| 7 | el_top_clip | tab 800 | tablet | 0.667 | CLIPPED | top |
| 8 | el\|pipe | tab 800 | tablet | 1.0 | FULLY_VISIBLE | (none) |
| 9 | el_bot_clip | tab 800 | tablet | 0.5 | CLIPPED | bottom |
| 10 | el_full_m | phone 390 | mobile | 1.0 | FULLY_VISIBLE | (none) |
| 11 | el_left_clip | phone 390 | mobile | 0.75 | CLIPPED | left |
| 12 | el_off_left | phone 390 | mobile | 0.0 | OFFSCREEN | left |
| 13 | el_small_ok | phone 390 | mobile | 1.0 | FULLY_VISIBLE | (none) |

screenshot-crop-coverage v1 · deterministic · zero-CDN
