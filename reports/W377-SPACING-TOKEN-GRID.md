# Spacing token map — grid, references, density modes and order

Schema `l3-portfolio/spacing-token-grid/v1` · tool `spacing_token_grid_audit_cli.py` v1.0.0

- files: **1** · tokens: **30** (resolvable 23, density-mapped 1)
- grid: **4px** · root 16px · tolerance 0.01px · max step ratio 4 · magic count 3 · density 'comfortable' modes compact/comfortable/spacious
- scale: 4,8,12,16,20,24,32,40,48,64 · families space,gap,inset,margin,padding,magic · order expect 'ascending'
- errors: **13** · advisories: **15**

## Tokens

| file | token | family | suffix | px | kind | modes | scale? |
|---|---|---|---|---|---|---|---|
| spacing-tokens.json | space-050 | space | 50 | 4 | literal | — | on |
| spacing-tokens.json | space-100 | space | 100 | 8 | literal | — | on |
| spacing-tokens.json | space-150 | space | 150 | 12 | literal | — | on |
| spacing-tokens.json | space-200 | space | 200 | 16 | literal | — | on |
| spacing-tokens.json | space-250 | space | 250 | 24 | literal | — | on |
| spacing-tokens.json | space-300 | space | 300 | 32 | literal | — | on |
| spacing-tokens.json | space-350 | space | 350 | 48 | literal | — | on |
| spacing-tokens.json | space-155 | space | 155 | 15 | literal | — | off |
| spacing-tokens.json | margin-odd | margin | — | 6 | literal | — | off |
| spacing-tokens.json | space-base-plus | space | — | 28 | literal | — | off |
| spacing-tokens.json | space-half | space | — | 8.005 | literal | — | on |
| spacing-tokens.json | space-ghost | space | — | — | reference | — | — |
| spacing-tokens.json | margin-loop-a | margin | — | — | reference | — | — |
| spacing-tokens.json | margin-loop-b | margin | — | — | reference | — | — |
| spacing-tokens.json | space-em | space | — | — | literal | — | — |
| spacing-tokens.json | space-percent | space | — | — | literal | — | — |
| spacing-tokens.json | space-responsive | space | — | 24 | reference | comfortable:24.0, compact:4.0, spacious:U1 | on |
| spacing-tokens.json | space-refmap | space | — | — | reference | — | — |
| spacing-tokens.json | [18] | — | — | — | unnamed | — | — |
| spacing-tokens.json | gap-10 | gap | 10 | 4 | literal | — | on |
| spacing-tokens.json | gap-12 | gap | 12 | 20 | literal | — | on |
| spacing-tokens.json | inset-10 | inset | 10 | 24 | literal | — | on |
| spacing-tokens.json | inset-12 | inset | 12 | 16 | literal | — | on |
| spacing-tokens.json | margin-rule | margin | — | 40 | literal | — | on |
| spacing-tokens.json | padding-rule | padding | — | 40 | literal | — | on |
| spacing-tokens.json | magic-a | magic | — | 36 | literal | — | off |
| spacing-tokens.json | magic-b | magic | — | 36 | literal | — | off |
| spacing-tokens.json | magic-c | magic | — | 36 | literal | — | off |
| spacing-tokens.json | padding-minus | padding | — | -4 | literal | — | off |
| spacing-tokens.json | fluid-shadow | fluid | — | 44 | literal | — | off |

## Findings

| law | severity | file | token | message |
|---|---|---|---|---|
| A1 alias_duplicate_value | advisory | spacing-tokens.json | gap-10 | 2 distinct tokens all resolve to 4px (spacing-tokens.json:gap-10, spacing-tokens.json:space-050): the vocabulary drifted, the spacing did not |
| A1 alias_duplicate_value | advisory | spacing-tokens.json | inset-10 | 2 distinct tokens all resolve to 24px (spacing-tokens.json:inset-10, spacing-tokens.json:space-250): the vocabulary drifted, the spacing did not |
| A1 alias_duplicate_value | advisory | spacing-tokens.json | inset-12 | 2 distinct tokens all resolve to 16px (spacing-tokens.json:inset-12, spacing-tokens.json:space-200): the vocabulary drifted, the spacing did not |
| A1 alias_duplicate_value | advisory | spacing-tokens.json | magic-a | 3 distinct tokens all resolve to 36px (spacing-tokens.json:magic-a, spacing-tokens.json:magic-b, spacing-tokens.json:magic-c): the vocabulary drifted, the spacing did not |
| A1 alias_duplicate_value | advisory | spacing-tokens.json | margin-rule | 2 distinct tokens all resolve to 40px (spacing-tokens.json:margin-rule, spacing-tokens.json:padding-rule): the vocabulary drifted, the spacing did not |
| A2 sub_step_on_grid | advisory | spacing-tokens.json | fluid-shadow | 44px is on the 4px grid but off the declared scale (nearest step 40) |
| A2 sub_step_on_grid | advisory | spacing-tokens.json | magic-a | 36px is on the 4px grid but off the declared scale (nearest step 32) |
| A2 sub_step_on_grid | advisory | spacing-tokens.json | magic-b | 36px is on the 4px grid but off the declared scale (nearest step 32) |
| A2 sub_step_on_grid | advisory | spacing-tokens.json | magic-c | 36px is on the 4px grid but off the declared scale (nearest step 32) |
| A2 sub_step_on_grid | advisory | spacing-tokens.json | padding-minus | -4px is on the 4px grid but off the declared scale (nearest step 4) |
| A2 sub_step_on_grid | advisory | spacing-tokens.json | space-base-plus | 28px is on the 4px grid but off the declared scale (nearest step 24) |
| A3 scale_jump | advisory | spacing-tokens.json | gap-12 | gap-10 (4px) -> gap-12 (20px) leaps 5.0x, past --max-ratio 4 |
| A4 magic_cluster | advisory | spacing-tokens.json | magic-a | 36px repeats off-scale across 3 tokens (magic-a, magic-b, magic-c): a hand-tuned cluster, not a scale step |
| A5 token_outside_family | advisory | spacing-tokens.json | fluid-shadow | family 'fluid' is outside the declared vocabulary ['gap', 'inset', 'magic', 'margin', 'padding', 'space']; no order or scale check can apply |
| A6 sub_pixel | advisory | spacing-tokens.json | space-half | 8.005px is sub-pixel; it renders as a partial line even where it is a grid multiple |
| G1 off_grid | error | spacing-tokens.json | margin-odd | 6px is off the 4px grid (nearest 4, 2px away) |
| G1 off_grid | error | spacing-tokens.json | space-155 | 15px is off the 4px grid (nearest 16, 1px away) |
| G2 reference_cycle | error | spacing-tokens.json | margin-loop-a | reference cycle: margin-loop-a->margin-loop-b->margin-loop-a->margin-loop-b |
| G2 reference_cycle | error | spacing-tokens.json | margin-loop-b | reference cycle: margin-loop-b->margin-loop-a->margin-loop-b->margin-loop-a |
| G3 unknown_reference | error | spacing-tokens.json | space-ghost | unknown reference 'space-404' (chain space-ghost->space-404) |
| G3 unknown_reference | error | spacing-tokens.json | space-responsive | mode 'spacious' unknown reference 'space-404' |
| G4 scale_order_reversal | error | spacing-tokens.json | inset-12 | inset-12 (16px) is smaller than inset-10 (24px): a step up in suffix must not shrink the length |
| G5 negative_on_nongressive_family | error | spacing-tokens.json | padding-minus | -4px is negative in family 'padding', declared non-negative |
| U1 unresolvable_field | error | spacing-tokens.json | [18] | tokens[18] has no usable name; nothing can key it |
| U1 unresolvable_field | error | spacing-tokens.json | [30] | tokens[30] is not an object |
| U1 unresolvable_field | error | spacing-tokens.json | space-em | cannot measure 'space-em': em is context-relative |
| U1 unresolvable_field | error | spacing-tokens.json | space-percent | cannot measure 'space-percent': % is context-relative |
| U1 unresolvable_field | error | spacing-tokens.json | space-refmap | cannot measure 'space-refmap': resolves to a density-mode map, not one length |

## Law census

| law | hits |
|---|---|
| G1 off_grid | 2 |
| G2 reference_cycle | 2 |
| G3 unknown_reference | 2 |
| G4 scale_order_reversal | 1 |
| G5 negative_on_nongressive_family | 1 |
| U1 unresolvable_field | 5 |
| A1 alias_duplicate_value | 5 |
| A2 sub_step_on_grid | 6 |
| A3 scale_jump | 1 |
| A4 magic_cluster | 1 |
| A5 token_outside_family | 1 |
| A6 sub_pixel | 1 |

## Not audited (disclosed)

- **CSS declarations.** W354's spacing_scale_audit_cli.py owns measuring margin/padding/gap in .css/.html; this grades the token map those declarations consume, not the sheet.
- **What a token is used for.** A map has no cascade and no element; whether `space-150` becomes a real 15px gap is the emitter's contract (W323/W367), not this file's.
- **% and em.** Both resolve against a context a token map does not carry, so they are U1 here — assuming root-relative would certify a length never measured.
- **Tap-target size.** WCAG 2.2 SC 2.5.8 (24 CSS px) is about interactive targets, not token multiples; no law here claims an SC number or a target-size guarantee.
- **Naming convention.** The ordering law trusts the trailing integer as the intended step; two families that disagree on that convention are A5, not G4.
