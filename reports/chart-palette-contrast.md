# Chart palette contrast — 3 palette(s)

_Schema: l3-portfolio/chart-palette-contrast/v1 · non-text 3:1 (SC 1.4.11) · text 4.5:1 (SC 1.4.3) · large text 3:1_

## Palettes

| file | series |
|---|---:|
| `tools/chart_palette_examples/legible.json` | 2 |
| `tools/chart_palette_examples/defective.json` | 3 |
| `tools/chart_palette_examples/single_series.json` | 1 |

## Findings

| file | law | kind | ratio | limit | detail |
|---|---|---|---:|---:|---|
| `tools/chart_palette_examples/defective.json` | X1 | colour_unparseable |  |  | overlay: colour 'rgba(12, 20, 30, 0.6)' is not a hex colour (#rgb, #rrggbb or #rrggbbaa) |
| `tools/chart_palette_examples/defective.json` | X1 | colour_unparseable |  |  | legend: colour 'hsl(210 40% 12%)' is not a hex colour (#rgb, #rrggbb or #rrggbbaa) |
| `tools/chart_palette_examples/defective.json` | X1 | colour_unparseable |  |  | ghost: colour '#fffff' is not a hex colour (#rgb, #rrggbb or #rrggbbaa) |
| `tools/chart_palette_examples/defective.json` | C1 | series_below_non_text | 1.5668 | 3.0 | baseline: series colour #f7c948 against the background is 1.57:1, below the SC 1.4.11 non-text minimum of 3:1 |
| `tools/chart_palette_examples/defective.json` | C1 | series_below_non_text | 1.5668 | 3.0 | ours: series colour #f7c948 against the background is 1.57:1, below the SC 1.4.11 non-text minimum of 3:1 |
| `tools/chart_palette_examples/defective.json` | C1 | series_below_non_text | 1.2395 | 3.0 | ablation: series colour #fbe6a2 against the background is 1.24:1, below the SC 1.4.11 non-text minimum of 3:1 |
| `tools/chart_palette_examples/defective.json` | C3 | text_below_aa | 1.8023 | 4.5 | text: text colour #b9c2cc on the background is 1.80:1, below the SC 1.4.3 minimum of 4.5:1 |
| `tools/chart_palette_examples/defective.json` | C4 | duplicate_series_colour | 2.0 | 1.0 | baseline, ours all declare #f7c948; the categorical encoding carries no information, so contrast cannot separate them at any size |

## Advisories

| file | law | kind | detail |
|---|---|---|---|
| `tools/chart_palette_examples/legible.json` | A4 | large_text_declared | ablation: claims the large-scale allowance (3:1 instead of 4.5:1); this tool cannot verify that the text is 18pt / 14pt bold |
| `tools/chart_palette_examples/legible.json` | A6 | adjacent_series_low_luminance | baseline (#4c8dff) next to ours (#f2a33c) is 1.54:1 — below 3:1, but WCAG contrast is a luminance measure and cannot see hue, so a hue-distinct pair of similar luminance reads fine; confirm with a colour-vision-deficiency simulation rather than treating this ratio as a verdict |
| `tools/chart_palette_examples/defective.json` | A6 | adjacent_series_low_luminance | baseline (#f7c948) next to ours (#f7c948) is 1.00:1 — below 3:1, but WCAG contrast is a luminance measure and cannot see hue, so a hue-distinct pair of similar luminance reads fine; confirm with a colour-vision-deficiency simulation rather than treating this ratio as a verdict |
| `tools/chart_palette_examples/defective.json` | A6 | adjacent_series_low_luminance | ours (#f7c948) next to ablation (#fbe6a2) is 1.26:1 — below 3:1, but WCAG contrast is a luminance measure and cannot see hue, so a hue-distinct pair of similar luminance reads fine; confirm with a colour-vision-deficiency simulation rather than treating this ratio as a verdict |
| `tools/chart_palette_examples/defective.json` | A1 | series_pair_below_non_text | baseline (#f7c948) and ablation (#fbe6a2) are 1.26:1 apart but are not adjacent in the palette; whether that matters depends on whether the chart lets the reader compare them directly |
| `tools/chart_palette_examples/single_series.json` | A5 | single_series | only one series is declared, so no adjacent pair exists and the duplicate-colour law cannot apply |

## Measured pairs

| file | a | b | kind | ratio |
|---|---|---|---|---:|
| `tools/chart_palette_examples/legible.json` | baseline | background | series-vs-background | 6.00:1 |
| `tools/chart_palette_examples/legible.json` | ours | background | series-vs-background | 9.22:1 |
| `tools/chart_palette_examples/legible.json` | ablation | background | text-vs-background | 7.57:1 |
| `tools/chart_palette_examples/legible.json` | text | background | text-vs-background | 16.27:1 |
| `tools/chart_palette_examples/legible.json` | baseline | ours | adjacent-series | 1.54:1 |
| `tools/chart_palette_examples/defective.json` | baseline | background | series-vs-background | 1.57:1 |
| `tools/chart_palette_examples/defective.json` | ours | background | series-vs-background | 1.57:1 |
| `tools/chart_palette_examples/defective.json` | ablation | background | series-vs-background | 1.24:1 |
| `tools/chart_palette_examples/defective.json` | text | background | text-vs-background | 1.80:1 |
| `tools/chart_palette_examples/defective.json` | baseline | ours | adjacent-series | 1.00:1 |
| `tools/chart_palette_examples/defective.json` | ours | ablation | adjacent-series | 1.26:1 |
| `tools/chart_palette_examples/single_series.json` | only | background | series-vs-background | 5.81:1 |

_Total: 8 finding(s), 6 advisory(ies)._
