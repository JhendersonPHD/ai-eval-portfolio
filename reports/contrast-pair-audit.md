# Colour-pair contrast audit (W181)

Schema `l3-portfolio/contrast-pair-audit/v1` — source=pairs.md pairs=8 findings=3 advisories=4 by_law={"C1": 1, "X1": 2} aaa_mode=advisory

| label | line | role | fg | bg | ratio | AA | AAA |
|---|---|---|---|---|---|---|---|
| body on white | 10 | text | #767676 | #ffffff | 4.54:1 | pass | FAIL |
| faint on white | 11 | text | #999999 | #ffffff | 2.85:1 | FAIL | FAIL |
| white on near-black | 12 | text | #ffffff | #0b0f14 | 19.22:1 | pass | pass |
| hero heading | 13 | large-text | #949494 | #ffffff | 3.03:1 | pass | FAIL |
| control boundary | 14 | ui | #949494 | #ffffff | 3.03:1 | pass | n/a |
| broken hex | 15 | text | #12345 | #ffffff | n/a | n/a | n/a |
| aaa only | 17 | text | #5a5a5a | #ffffff | 6.90:1 | pass | FAIL |
| unreadable both | 18 | text | #zz | #yy | n/a | n/a | n/a |

## Findings

- `C1` faint on white (line 11) — 2.8490:1 below AA 4.5:1 for text
- `X1` broken hex (line 15) — unreadable colour(s): #12345
- `X1` unreadable both (line 18) — unreadable colour(s): #zz, #yy

## Advisories

- `A1` body on white (line 10) — 4.5422:1 below AAA 7.0:1 for text
- `A1` faint on white (line 11) — 2.8490:1 below AAA 7.0:1 for text
- `A1` hero heading (line 13) — 3.0335:1 below AAA 4.5:1 for large-text
- `A1` aaa only (line 17) — 6.8969:1 below AAA 7.0:1 for text

