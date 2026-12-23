# Synthetic colour-pair declarations (W181 fixture)

Not a site palette. Every row below is a hand-picked pair chosen to exercise one
branch of `scripts/check_contrast_pairs.py`: a clean pass, an AA fail, an
AAA-only fail, a large-text pass that would fail as body text, a UI pair with no
AAA tier, and an unreadable colour.

| label | fg | bg | role |
|---|---|---|---|
| body on white | #767676 | #ffffff | text |
| faint on white | #999999 | #ffffff | text |
| white on near-black | #ffffff | #0b0f14 | text |
| hero heading | #949494 | #ffffff | large-text |
| control boundary | #949494 | #ffffff | ui |
| broken hex | #12345 | #ffffff | text |

- aaa only: #5a5a5a on #ffffff (text)
- unreadable both: #zz on #yy
