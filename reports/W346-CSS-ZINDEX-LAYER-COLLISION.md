# AI Eval Portfolio — CSS z-index layer collision audit (W346)

Tool: `tools/check_css_zindex_layer_collision_cli.py` v1.0.0 · schema `l3-portfolio/css-zindex-layer-collision-audit/v1`

**Files scanned:** 230 · z-index declarations: 97 (judged 97) · targets: 96 · overlapping band pairs: 0

**Findings:** 0 (0 error / 0 advisory)

| law | name | severity | count |
|---|---|---|---|
| L1 | `dead_band_override` | error | 0 |
| L2 | `contested_overlap_band` | error | 0 |
| L3 | `sign_crossing_band` | error | 0 |
| L4 | `band_dependent_tier` | advisory | 0 |
| L5 | `opaque_scope` | advisory | 0 |

Census: auto 0 · global keywords 0 · unresolved var() 0 · other 0 · @layer/@supports/@container-wrapped rules 0 · <style> blocks 59

## Errors

None.

## Advisories

None.

## Modeling notes

- Single-file cascade: link order between stylesheets is not modeled; collisions are reported per file + per final compound.
- Bands are endpoint-inclusive on both sides (CSS max-width/min-width both match AT the boundary), so adjacent breakpoints collide at one width — reported as boundary_touch.
- Screen media type assumed for bare screen/all queries; print and negated/only/comma queries are opaque (L5), never guessed.
- auto/inherit/initial/revert/unset/unresolved var() values are censused, not judged; stacking-CONTEXT creation (opacity, transform, filter, isolation, will-change, contain) is owned by scripts/portfolio_zindex_layer_map_cli.py (W324).
- CSS nesting is joined as implicit-descendant for specificity; the &-relative form is normalized away at the final compound.
- Pseudo-class and media-type conditions beyond width are not modeled; a band is a width interval only.
