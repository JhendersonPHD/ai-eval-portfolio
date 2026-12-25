# Portfolio inline-SVG root-name audit

Schema `l3-portfolio/inline-svg-title/v1` · wave W282 · generated 2026-12-25.

Every inline `<svg>` that is not effectively `aria-hidden` must name its
ROOT element: a direct-child `<title>`, a non-empty `aria-label`, or an
`aria-labelledby` whose ids resolve to non-empty text. A `<title>` buried
inside `<g>`/`<defs>` names the group, not the root (CSS-Tricks *Accessible
SVGs*; SVG2 title-first-child rule), so it does not count.

| law | class | meaning |
|---|---|---|
| V1 | violation | root <svg> carries no name source (no <title>, aria-label or aria-labelledby) |
| V2 | violation | <title> exists only nested under a child element — it names the group, not the root |
| V4 | violation | name source present on root but yields no text (empty title / blank aria-label / dangling aria-labelledby) |
| V3 | advisory | root named only by a direct-child <title> that is not its first child (partial AT support) |
| A1 | advisory | <svg> not hidden itself but inside an aria-hidden ancestor (excluded from V1/V2/V4) |

## Census

- roots scanned: /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site
- pages scanned: 89 · inline `<svg>` elements: 149
- hidden by own `aria-hidden`: 87 · hidden via ancestor (A1): 0
- named root (pass): 62 · nested-title-only (V2): 0 · name yields nothing (V4): 0
- unnamed roots (V1): 0 · late-title advisories (V3): 0

**Verdict: clean — 0 violations across 149 inline `<svg>` element(s) in 89 page(s).**

## Notes

- `role` declaration is judged by W175 `check_inline_svg_a11y.py`; this
  audit is name-only, so a named root without `role="img"` passes here.
- V3/A1 are advisories unless `--strict-advisories` promotes V3.
- JS-injected `<svg>` is invisible to this static pass.
