# Worked example — CSS z-index layer collision audit (W346)

Tool: `tools/check_css_zindex_layer_collision_cli.py` v1.0.0 · schema `l3-portfolio/css-zindex-layer-collision-audit/v1`

**Files scanned:** 1 · z-index declarations: 17 (judged 16) · targets: 8 · overlapping band pairs: 1

**Findings:** 5 (3 error / 2 advisory)

| law | name | severity | count |
|---|---|---|---|
| L1 | `dead_band_override` | error | 1 |
| L2 | `contested_overlap_band` | error | 1 |
| L3 | `sign_crossing_band` | error | 1 |
| L4 | `band_dependent_tier` | advisory | 1 |
| L5 | `opaque_scope` | advisory | 1 |

Census: auto 0 · global keywords 0 · unresolved var() 0 · other 0 · @layer/@supports/@container-wrapped rules 0 · <style> blocks 0

## Errors

- **L1** `tools/css_zindex_layer_collision_example.css:24` — z-index: 30 on `dialog.bad-modal` [>=900px] never wins the cascade anywhere inside its own band — the effective value there is z-index: 999 from `dialog.bad-modal` (line 33, base scope): unreachable declaration
- **L3** `tools/css_zindex_layer_collision_example.css:54` — effective tier for target `||bad-back` crosses zero across viewport width: <=800px -> z-index: -5 (`.bad-back`) vs 800-1800px -> z-index: 5 (`.bad-back`) — one side of the breakpoint renders the element behind the root background
- **L2** `tools/css_zindex_layer_collision_example.css:41` — `.bad-toast` z-index: 60 [100-700px] and `.bad-toast` z-index: 70 [500-1600px] both claim 500-700px; source order resolves the overlap to z-index: 70 (`.bad-toast`, line 47) — `.bad-toast` loses the band it asked for

## Advisories

- **L5** `tools/css_zindex_layer_collision_example.css:15` — z-index: 40 sits in a scope with no static width ordering (non-width axis (orientation)); excluded from L1-L4
- **L4** `tools/css_zindex_layer_collision_example.css:67` — effective tier for target `||bad-flip` is band-dependent and non-monotonic (50 -> 30 -> 50 -> 70): <=600px -> z-index: 50; 600-1000.5px -> z-index: 30; 1000.5-1001px -> z-index: 50; 1001-2001px -> z-index: 70

## Modeling notes

- Single-file cascade: link order between stylesheets is not modeled; collisions are reported per file + per final compound.
- Bands are endpoint-inclusive on both sides (CSS max-width/min-width both match AT the boundary), so adjacent breakpoints collide at one width — reported as boundary_touch.
- Screen media type assumed for bare screen/all queries; print and negated/only/comma queries are opaque (L5), never guessed.
- auto/inherit/initial/revert/unset/unresolved var() values are censused, not judged; stacking-CONTEXT creation (opacity, transform, filter, isolation, will-change, contain) is owned by scripts/portfolio_zindex_layer_map_cli.py (W324).
- CSS nesting is joined as implicit-descendant for specificity; the &-relative form is normalized away at the final compound.
- Pseudo-class and media-type conditions beyond width are not modeled; a band is a width interval only.
