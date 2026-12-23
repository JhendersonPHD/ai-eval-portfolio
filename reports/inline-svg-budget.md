# Inline SVG byte budget & viewBox/aria audit — 2 page(s)

_Schema: l3-portfolio/inline-svg-budget/v1 · max svg 4096 B · max page 16384 B · icon 1024 B_

## Pages

| Page | Inline SVGs | SVG bytes |
|------|------------:|----------:|
| clean.html | 4 | 453 |
| defective.html | 11 | 16511 |

## Elements

| Page | Line | Depth | Bytes | Closed |
|------|-----:|------:|------:|:------:|
| clean.html | 8 | 0 | 100 | yes |
| clean.html | 11 | 0 | 234 | yes |
| clean.html | 18 | 0 | 119 | yes |
| clean.html | 19 | 1 | 50 | yes |
| defective.html | 8 | 0 | 53 | yes |
| defective.html | 11 | 0 | 78 | yes |
| defective.html | 14 | 0 | 72 | yes |
| defective.html | 17 | 0 | 220 | yes |
| defective.html | 20 | 1 | 58 | yes |
| defective.html | 25 | 0 | 48 | yes |
| defective.html | 28 | 0 | 158 | yes |
| defective.html | 35 | 0 | 3493 | yes |
| defective.html | 66 | 0 | 9890 | yes |
| defective.html | 186 | 0 | 2424 | yes |
| defective.html | 223 | 0 | 75 | NO |

## Findings

| Page | Line | Law | Kind | Detail |
|------|-----:|-----|------|--------|
| defective.html | 0 | D7 | page_over_budget | 16511 inline SVG bytes on this page exceeds --max-page-svg-bytes 16384 |
| defective.html | 8 | D1 | svg_missing_viewbox | no viewBox attribute: the element has no scalable user-space coordinate system, so it renders at its intrinsic size and clips or collapses when the container resizes |
| defective.html | 8 | D4 | svg_missing_aria | no role, aria-label, aria-labelledby, aria-hidden or descendant <title>: a bare inline <svg> has undefined assistive-technology behaviour, so the author must choose decorative or named explicitly |
| defective.html | 11 | D3 | svg_nonpositive_viewbox | viewBox='0 0 0 10' has width=0.0 height=10.0: a zero or negative extent disables rendering, so the icon ships and draws nothing |
| defective.html | 14 | D2 | svg_invalid_viewbox | viewBox='bad' is not exactly four finite numbers (MDN grammar: <number>,? x4); the parser ignores it, which is silently equivalent to D1 |
| defective.html | 20 | D8 | svg_duplicate_id | id='grad' already used at line 17: inline SVG ids share the host document's id namespace, so a duplicate resolves to whichever element is found first and the wrong gradient or mask can paint |
| defective.html | 66 | D5 | svg_over_budget | 9890 bytes exceeds --max-svg-bytes 4096 |
| defective.html | 223 | D6 | svg_unclosed | no matching </svg>: the markup is malformed and this element's byte cost is a floor, not a fact |

## Advisories

| Page | Line | Advisory | Kind | Detail |
|------|-----:|----------|------|--------|
| clean.html | 8 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| clean.html | 11 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| clean.html | 18 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| clean.html | 19 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| clean.html | 19 | A4 | svg_empty | zero bytes of interior markup: an <svg> that contributes cost and draws nothing |
| defective.html | 8 | A2 | svg_fixed_px_size | width='10px' height='10px' are absolute px with no viewBox fallback: the icon most likely to clip on a narrow viewport |
| defective.html | 11 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| defective.html | 14 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| defective.html | 17 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| defective.html | 20 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| defective.html | 20 | A4 | svg_empty | zero bytes of interior markup: an <svg> that contributes cost and draws nothing |
| defective.html | 25 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| defective.html | 25 | A4 | svg_empty | zero bytes of interior markup: an <svg> that contributes cost and draws nothing |
| defective.html | 28 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| defective.html | 35 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| defective.html | 66 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| defective.html | 186 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |
| defective.html | 223 | A1 | svg_no_width_or_height | no width and no height attribute: usually intentional when a viewBox and CSS drive sizing, recorded not failed |

_Total: 8 finding(s), 18 advisory(ies)._
