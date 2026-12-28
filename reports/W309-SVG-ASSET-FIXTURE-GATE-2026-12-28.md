# W309 — SVG asset-fixture gate (2026-12-28)

New standalone stdlib CLI [scripts/svg_asset_fixture_gate_cli.py](scripts/svg_asset_fixture_gate_cli.py):
pixel MAGNITUDE of hardcoded boxes in standalone .svg assets, joined with
scalability (G2) and the accessible name (G3). The magnitude axis was gated
nowhere in the tree: W103 budgets BYTES, W213 gates viewBox RATIO, W173/W114/W336/W195
gate the NAME axis; the only max_dim laws (check_portfolio_shots, social-card A7)
measure decoded RASTER images.

## Laws
| law | sev | rule |
|---|---|---|
| G1 fixture_oversize | error | effective absolute side > --max-dim (default 4096px); inline style beats attribute; unitless=px; pt/pc/in/cm/mm/q converted |
| G2 fixed_size_unscalable | error | no viewBox AND >=1 absolute side (compound defect W103 V1 + W213 F3 both miss) |
| G3 oversize_unnamed | error | G1 fired AND no <title> text outside comments AND no non-empty aria-label |
| A1 relative_only_box | advisory | viewBox + relative box: magnitude ungateable |
| A2 viewbox_axis_incumbent | advisory | no viewBox, no gateable box (W103 owns) |
| A3 name_axis_incumbent | advisory | unnamed, not oversized (W173/W114 own the error) |

## Live dogfood
- `--root .` (92 svg): **rc 1 — 1 error / 10 advisories**; G2 on `ops/qa/svg_a11y_fixture/bad.svg` (8x8 no viewBox — a deliberate negative fixture); A3 x10 (favicon, arena run charts, rag confusion matrices). Zero G1/G3 at 4096: live max absolute side is 1440px (`runs/moe-kv-slo-eval/charts/chart_latency_percentiles.svg`).
- `--max-dim 1024` sensitivity: G1 x30 — chart exports cluster 1056-1440px (11in/12in matplotlib defaults x96dpi, e.g. 1171.2px = 12.2in); the 4096 default leaves deliberate headroom so only export blowups fire, not normal chart widths.
- `--root .. --exclude ai-eval-portfolio/*` (parent l3-portfolio, 14 svg): **rc 0** — 14 A3 advisories only.

## Verification
```
$ /usr/bin/python3 -m pytest tests/test_wave309_svg_asset_fixture_gate_cli.py -q
5 passed in 1.47s
```
Pins: unit conversion (34in=3264px), style-over-attr, G2+A3 census, comment-only title = unnamed, nested title / aria-label satisfy, empty aria-label fails, relative-box A1/A2, rc 0/1/2/3 (protected path never echoed, SFW body fail-closed nothing written), byte-deterministic --json-out.

Docs cited: MDN viewBox attribute (no viewBox = cannot scale to container), html-eslint svg-require-viewbox, WCAG 2.2 SC 1.1.1 non-text content, SVG2 coords/lengths (unitless user units ~= px). Fetches today quota-throttled (w3.org 429); citations from prior-wave verified headers.

Limits: regex-level root-tag parse (no full XML; entities in style decls unhandled); no CSS-stylesheet width resolution; % magnitudes ungateable by design (A1).
