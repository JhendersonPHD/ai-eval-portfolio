# Inline-SVG NAME-AGREEMENT audit — W209

schema `l3-portfolio/svg-name-agreement/v1` v1.2.0 · generated 2026-12-26T06:46:10Z · read-only, stdlib, zero HTML edits

- pages: 147 · svg roots: 200 · decorative: 134
- single-named: 62 · multi-named: 4 · unnamed: 0 · nested (non-root) titles: 6 — presence is W282/W175's law, census only here
- N1 name_conflict: 4 · N2 name_duplicate: 0 · N3 title_muted co-findings: 4 · A2 advisories: 0

AccName precedence (aria-labelledby > aria-label > title): losers are NEVER announced. Every finding below is scored CLEAN by the presence-only siblings portfolio_inline_svg_title_cli.py (W282), check_inline_svg_a11y.py (W175), svg_role_title_conformance_cli.py (W195), check_svg_title_a11y.py (W336).

## Findings

- **N1** `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site/eval-reproduction-guide.html` — svg line 86: aria-label announces 'Architecture diagram of the reproduction chain: committed fixtures feed an offline deterministic harness, which produces' while title (never spoken by AccName) says 'Reproduction chain architecture' — dead text already drifted
- **N3** `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site/eval-reproduction-guide.html` — svg line 86: <title> shadowed by aria-label — migrate or delete the title in one pass
- **N1** `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site/index.html` — svg line 625: aria-label announces 'Interactive UI viewport comparing raw click misses against Set-of-Marks perceptual coordinate locks' while title (never spoken by AccName) says 'CUA Set-of-Marks Grounding Viewport' — dead text already drifted
- **N3** `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site/index.html` — svg line 625: <title> shadowed by aria-label — migrate or delete the title in one pass
- **N1** `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site/index.html` — svg line 681: aria-label announces 'Animated 3-node GPU topology showing WindToad, FireToad, and EarthToad streaming tokens through an MTP aggregator' while title (never spoken by AccName) says '3-Toad Local MoE Topology' — dead text already drifted
- **N3** `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site/index.html` — svg line 681: <title> shadowed by aria-label — migrate or delete the title in one pass
- **N1** `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site/index.html` — svg line 790: aria-label announces 'JEPA latent vector trajectory maintaining high similarity under visual occlusion' while title (never spoken by AccName) says 'JEPA Latent Manifold Stability' — dead text already drifted
- **N3** `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site/index.html` — svg line 790: <title> shadowed by aria-label — migrate or delete the title in one pass

## Grounding (live-verified 2026-12-26)
- https://www.w3.org/TR/accname-1.1/  (name source order; first relevant markup only)
- https://developer.mozilla.org/en-US/docs/Web/SVG/Element/title  (title = short-text, first child element)
- https://developer.mozilla.org/en-US/docs/Web/SVG/Element/desc
- https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/
- https://www.w3.org/TR/graphics-aria-1.0/  (SVG role=img naming)
