# SVG viewBox / weight / SFW audit — ``

Schema `l3-portfolio/svg-viewbox-budget/v1` · 90 svg files (2,341,966 B, budget 120,000 B each) · 273 inline blocks (606,818 chars, budget 15,000 each)

**18 findings** — 0 errors, 18 advisories.

|Law|Count|
|---|---:|
|`over_budget`|11|
|`viewbox_runtime`|4|
|`viewbox_templated`|3|

|Where|Law|Sev|Detail|
|---|---|---|---|
|`projects/cs16-som-explorer/index.html:280`|`viewbox_templated`|advisory|viewBox="0 0 '+W+' '+(rowH*3+16)+'" is JS-templated; not statically verifiable|
|`runs/coding-rl-eval/charts/mutation_kill_map_heatmap.svg`|`over_budget`|advisory|151920 bytes > budget 120000|
|`runs/confusion-matrix-heatmap/heatmap.html:37`|`over_budget`|advisory|15748 chars > budget 15000|
|`runs/cua-click-offset-heatmap/preview.html:29`|`over_budget`|advisory|17341 chars > budget 15000|
|`runs/defense-matrix-showcase/index.html:80`|`over_budget`|advisory|29323 chars > budget 15000|
|`runs/error-taxonomy-treemap/index.html:49`|`over_budget`|advisory|20233 chars > budget 15000|
|`runs/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg`|`over_budget`|advisory|120375 bytes > budget 120000|
|`runs/pass-at-k-confidence/index.html:11`|`over_budget`|advisory|19036 chars > budget 15000|
|`runs/rag-chunk-curve/index.html:68`|`over_budget`|advisory|20147 chars > budget 15000|
|`site/architecture-map.html:173`|`over_budget`|advisory|16799 chars > budget 15000|
|`site/jepa-collapse-curve-demo.html:78`|`viewbox_runtime`|advisory|no static viewBox; set at runtime|
|`site/kv-slo-cliff-explorer.html:133`|`viewbox_templated`|advisory|viewBox="0 0 ' + W + ' ' + H + '" is JS-templated; not statically verifiable|
|`site/media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg`|`over_budget`|advisory|151920 bytes > budget 120000|
|`site/media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg`|`over_budget`|advisory|120375 bytes > budget 120000|
|`site/oss-tools-hub.html:1486`|`viewbox_templated`|advisory|viewBox="0 0 ' + W + ' ' + H + '" is JS-templated; not statically verifiable|
|`site/oss-tools-hub.html:315`|`viewbox_runtime`|advisory|no static viewBox; set at runtime|
|`site/oss-tools-hub.html:316`|`viewbox_runtime`|advisory|no static viewBox; set at runtime|
|`site/oss-tools-hub.html:596`|`viewbox_runtime`|advisory|no static viewBox; set at runtime|

Excluded by flag: `ops/qa/*`, `tools/inline_svg_budget_examples/*`, `.git/*`

