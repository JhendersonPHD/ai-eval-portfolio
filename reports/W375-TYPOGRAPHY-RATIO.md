# Typography ratio monotonicity — tokens.json

Schema `l3-portfolio/typography-ratio-monotonic/v1` · tool `typography_ratio_monotonic_cli.py`

- ladders: **11** · rungs: **22** (resolvable 21)
- errors: **5** · advisories: **3**
- knobs: root_px=16 expect=either min_ratio=1 max_ratio=2 max_ratio_step=0.25

## Ladders

| ladder | rung | size px | line-height px | ratio |
|---|---|---|---|---|
| clean-display | display-small | 36.0000 | 44.0000 | 1.2222 |
| clean-display | display-medium | 45.0000 | 52.0000 | 1.1556 |
| clean-display | display-large | 57.0000 | 64.0000 | 1.1228 |
| clean-headline | headline-small | 24.0000 | 32.0000 | 1.3333 |
| clean-headline | headline-medium | 28.0000 | 36.0000 | 1.2857 |
| clean-headline | headline-large | 32.0000 | 40.0000 | 1.2500 |
| m1-size-tie | m1-tie-a | 16.0000 | 24.0000 | 1.5000 |
| m1-size-tie | m1-tie-b | 16.0000 | 23.2000 | 1.4500 |
| m1-size-inversion | m1-inversion-high | 24.0000 | 30.0000 | 1.2500 |
| m1-size-inversion | m1-inversion-low | 18.0000 | 25.2000 | 1.4000 |
| m2-reversal | m2-body | 16.0000 | 24.0000 | 1.5000 |
| m2-reversal | m2-title | 32.0000 | 40.0000 | 1.2500 |
| m2-reversal | m2-display | 48.0000 | 64.8000 | 1.3500 |
| m3-below-em | m3-cramped | 14.0000 | 12.0000 | 0.8571 |
| m4-loosens | m4-small | 14.0000 | 20.0000 | 1.4286 |
| m4-loosens | m4-large | 16.0000 | 24.0000 | 1.5000 |
| a1-ceiling | a1-loose | 16.0000 | 40.0000 | 2.5000 |
| a2-step | a2-jump-low | 16.0000 | 19.2000 | 1.2000 |
| a2-step | a2-jump-high | 18.0000 | 30.6000 | 1.7000 |
| u1-unresolvable | u1-normal-leading | 16.0000 | — | — |
| a3-duplicate | a3-dup | 16.0000 | 24.0000 | 1.5000 |
| a3-duplicate | a3-dup | 20.0000 | 28.0000 | 1.4000 |

## Findings

| law | severity | ladder | rung | message |
|---|---|---|---|---|
| A1 ratio_above_ceiling | advisory | a1-ceiling | a1-loose | leading ratio 2.5000 exceeds the 2 ceiling |
| A2 ratio_step_large | advisory | a2-step | a2-jump-high | leading ratio moves +0.5000 from a2-jump-low (1.2000) to a2-jump-high (1.7000), past the 0.25 step |
| A3 duplicate_name | advisory | a3-duplicate | a3-dup | duplicate rung name in this ladder |
| M1 size_not_increasing | error | m1-size-inversion | m1-inversion-low | size 18.0000px does not rise above the previous rung m1-inversion-high (24.0000px) |
| M1 size_not_increasing | error | m1-size-tie | m1-tie-b | size 16.0000px does not rise above the previous rung m1-tie-a (16.0000px) |
| M2 ratio_direction_reversal | error | m2-reversal | m2-display | leading ratio reverses direction at m2-display (1.3500): it moved down into m2-title and now moves up |
| M3 leading_below_em | error | m3-below-em | m3-cramped | leading ratio 0.8571 is below the 1 em floor: the line box is shorter than the em box |
| U1 unresolvable_value | error | u1-unresolvable | u1-normal-leading | size or line-height could not be resolved to px; the rung is ungraded |
