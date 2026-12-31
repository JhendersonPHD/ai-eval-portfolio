# Chart palette CVD — l3-portfolio/chart-palette-cvd/v1

tool `chart_palette_cvd_cli` v1.0.0 · palettes **3** · colours **7** · pairs **6** · errors **8** · advisories **1**

Floors: `dE*ab >= 2.30` (CIE76 JND) · `luminance ratio >= 1.09` · severities `100` · CVD types `deuteranopia, protanopia`.

|law|file|cvd|sev|a|b|dE*ab|dE normal|lum ratio|limit|
|-|-|-|-|-|-|-:|-:|-:|-:|
|D1 pair_below_jnd|`defective.json`|`deuteranopia`|100|baseline|ours|0.00|0.00|1.000|2.30|
|D1 pair_below_jnd|`defective.json`|`protanopia`|100|baseline|ours|0.00|0.00|1.000|2.30|
|D2 pair_below_luminance_floor|`defective.json`|`deuteranopia`|100|baseline|ours|0.00|0.00|1.000|1.09|
|D2 pair_below_luminance_floor|`defective.json`|`protanopia`|100|baseline|ours|0.00|0.00|1.000|1.09|
|X1 colour_unparseable|`defective.json`|`-`|-|ghost||-|-|-|-|
|X1 colour_unparseable|`defective.json`|`-`|-|legend||-|-|-|-|
|X1 colour_unparseable|`defective.json`|`-`|-|overlay||-|-|-|-|
|D2 pair_below_luminance_floor|`legible.json`|`protanopia`|100|ours|ablation|9.84|78.71|1.003|1.09|

## Advisories

|law|file|cvd|sev|a|b|detail|
|-|-|-|-|-|-|
|A2 no_pairs_in_scope|`single_series.json`|`-`|-|||1 parseable colour(s): no pair exists, so no separation claim is made|

Census: 3 file(s), 3 palette(s), 7 colour(s), 6 pair(s) × 2 CVD type(s) × 1 severity value(s) = 12 pair evaluations; 3 background(s) read but not audited (incumbent C1 owns series-vs-background); 3 unparseable colour(s).
