# W311 — CSS z-index layering audit (portfolio + site scope)

Wave: mm2_visual_media_qa #311, 2026-12-28. Tool:
`scripts/css_zindex_layering_audit_cli.py` (stdlib-only, schema
`l3-portfolio/css-zindex-layering-audit/v1`). Sources: MDN z-index
(developer.mozilla.org/en-US/docs/Web/CSS/z-index — "Negative values to lower
the priority"), MDN stacking-context guide
(developer.mozilla.org/en-US/docs/Web/CSS/Guides/Positioned_layout/Stacking_context),
CSS21 Appendix E paint order (body background propagates to the canvas unless
html/:root paints), web.dev/learn/css/z-index/.

## What it finds (laws)

| law | sev | rule |
|---|---|---|
| E1 extreme_layer_value | error | \|resolved z-index\| >= `--extreme` (9999), ints reached through the custom-property registry |
| N1 negative_trapped_in_context | error | positioned negative whose selector ancestor (descendant/child chain only; `+`/`~` break it) creates a stacking context in the SAME stylesheet — the element sinks inside the ancestor, never below the page |
| N2 negative_behind_root_paint | error | positioned negative in a file that paints BOTH html/:root and body backgrounds — body's own box paints at step 4, above negative levels (step 3): invisible |
| D1 duplicate_layer_constant | error | two layer tokens (`--z*/--layer*/--stack*/--tier*`) resolving to one integer, or one token resolving to two integers (registry divergence) — cross-file, where W317 Z2 is per-page only |
| A1 ratchet_gap | advisory | adjacent positive tiers >= 10x apart (unrounded gate) — arms-race budget hole |
| A2 var_unresolved | advisory | `var(--x)` z-index with no token and no fallback |
| A3 auto/global census | advisory | `auto/inherit/initial/unset/revert*` — level comes from DOM order |

Ranked output: `tier_ladder` descending with rank, declarations, selectors,
files, ratio-to-next-lower; summary carries spread_ratio and per-law counts.
rc: 0 clean, 1 errors (`--strict-advisories` counts advisories), 2 bad root,
3 protected tree (ZWork/Probate/koopa backup — path never echoed).

## Results — portfolio repo (`--root .`, 493 files, 105 decls)

0 errors, 0 advisories. 21 tiers, max 9990, spread 9990. Ladder head:
9990 x1 `.ss-backdrop` → 1200 x38 (skip-links) → 999 x3 → 910 → 900 x20 →
96/95/90/80/75/60/50/40/20/10/5/4/3/2/1/0. Honest clean result: the tree
already runs a disciplined ladder — no negatives at all, nothing >= 9999, no
`--z*` token collisions, no 10x ratchet (9990→1200 is 8.3x, just under).
`.ss-backdrop` at 9990 is the one value to watch: it is 8.3x above the next
tier and one escalation away from tripping E1.
`reports/W311-CSS-ZINDEX-LAYERING-AUDIT-2026-12-28.json`.

## Results — site scope (`--root ../site`, 38 files, 5 decls)

0 errors, 2 advisories: A1 999→60 (16.65x) and A1 50→2 (25x) in
`style.css` — real dead budget, fixable by inserting a mid-tier or lowering
`.skip-link` (skip-links only need to clear content, not the world).
`reports/W311-SITE-SCOPE-AUDIT-2026-12-28.json`.

## Verification

- `python3 -m pytest tests/test_wave311_css_zindex_layering_audit_cli.py -q` →
  **6 passed** (N1 combinator gates incl. cross-file non-inheritance, N2
  html+body pair vs body-only vs none/transparent, E1 both signs + var path +
  movable threshold, ranked ladder + A1 boundary 9.9999 < 10, D1 cross-file +
  registry divergence + non-layer tokens ignored, A2/A3 + `<style>` block
  lines, rc 0/1/2/3, protected path not echoed, byte-deterministic JSON out).
- `pytest -k "wave310 or wave311"` → 11 passed (no neighbor regression).
- pyflakes clean; dogfood runs above are the live smoke.
- Incumbent axes untouched: W317 `css_zindex_layer_budget_cli.py` (per-page
  ceiling/dup/static), W252 `portfolio_zindex_gap_cli.py` (HTML-tree context).
  This tool owns the stylesheet-internal topology join; E1's 9999 threshold
  is disclosed as higher than W317's Z1 (1000) on purpose — Z1 budgets a page,
  E1 flags war values.
