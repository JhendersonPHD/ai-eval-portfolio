# route_spec_slash_dupe_cli.py — canonical route audit (duplicate paths, slash drift)

Schema `l3-portfolio/route-spec-slash-dupe/v1` · pure stdlib · offline · read-only · byte-deterministic.

**Exit code 1** — 9 finding(s), 10 advisory(ies).

## Census

|metric|value|
|---|---|
|`files_scanned`|205|
|`specs`|10|
|`skipped`|195|
|`malformed`|4|
|`routes`|38|
|`hosts`|3|
|`extless_slash`|14|
|`extless_bare`|9|
|`collision_keys`|3|
|`alias_pairs`|1|

## Findings by law

|law|name|count|
|---|---|---|
|`D1`|duplicate_across_specs|6|
|`D3`|anchor_form_drift|2|
|`S0`|malformed_spec|1|

## Findings detail (9)

|law|spec|row|detail|
|---|---|---|---|
|`D3`|`portfolio_sitemap_fresh_examples/clean.manifest.json`|-|spec mixes path anchor forms (root, relative); a base-relative row resolves against the spec base while a root-absolute row does not, so one file describes no single URL space|
|`D1`|`portfolio_sitemap_fresh_examples/clean.manifest.json`|0|route '/index.html' on host 'ex.example' is declared by 2 specs (portfolio_sitemap_fresh_examples/clean.manifest.json, portfolio_sitemap_fresh_examples/dirty.manifest.json) as '/index.html'; the build routes one URL twice with no winner|
|`D1`|`portfolio_sitemap_fresh_examples/dirty.manifest.json`|0|route '/index.html' on host 'ex.example' is declared by 2 specs (portfolio_sitemap_fresh_examples/clean.manifest.json, portfolio_sitemap_fresh_examples/dirty.manifest.json) as '/index.html'; the build routes one URL twice with no winner|
|`S0`|`route-weight-budget/broken.json`|-|routes is present but not a list|
|`D1`|`route-weight-budget/clean.json`|0|route '/' on host 'jonathonhendersonphd.com' is declared by 2 specs (route-weight-budget/clean.json, route_weight_budget_example.json) as '/'; the build routes one URL twice with no winner|
|`D1`|`route-weight-budget/clean.json`|2|route '/contact' on host 'jonathonhendersonphd.com' is declared by 2 specs (route-weight-budget/clean.json, route_weight_budget_example.json) as '/contact/'; the build routes one URL twice with no winner|
|`D1`|`route_weight_budget_example.json`|0|route '/' on host 'jonathonhendersonphd.com' is declared by 2 specs (route-weight-budget/clean.json, route_weight_budget_example.json) as '/'; the build routes one URL twice with no winner|
|`D1`|`route_weight_budget_example.json`|2|route '/contact' on host 'jonathonhendersonphd.com' is declared by 2 specs (route-weight-budget/clean.json, route_weight_budget_example.json) as '/contact/'; the build routes one URL twice with no winner|
|`D3`|`sitemap_routes_example.json`|-|spec mixes path anchor forms (root, relative); a base-relative row resolves against the spec base while a root-absolute row does not, so one file describes no single URL space|

## Advisories by law

|law|name|count|
|---|---|---|
|`A1`|no_slash_policy_declared|6|
|`A5`|index_root_alias|3|
|`A6`|route_has_query|1|

## Advisories detail (10)

|law|spec|row|detail|
|---|---|---|---|
|`A1`|`route-weight-budget/advisories.json`|-|spec declares extension-less routes with no slash_policy; D2/D4 fall back to a majority census instead of the spec's own word|
|`A1`|`route-weight-budget/clean.json`|-|spec declares extension-less routes with no slash_policy; D2/D4 fall back to a majority census instead of the spec's own word|
|`A5`|`route-weight-budget/clean.json`|0|the corpus declares '/index.html' and the directory route '/' it aliases on host 'jonathonhendersonphd.com'; most static hosts serve both as one page, so they are duplicate URLs|
|`A1`|`route-weight-budget/defects.json`|-|spec declares extension-less routes with no slash_policy; D2/D4 fall back to a majority census instead of the spec's own word|
|`A1`|`route-weight-budget/resolution.json`|-|spec declares extension-less routes with no slash_policy; D2/D4 fall back to a majority census instead of the spec's own word|
|`A1`|`route_weight_budget_example.json`|-|spec declares extension-less routes with no slash_policy; D2/D4 fall back to a majority census instead of the spec's own word|
|`A5`|`route_weight_budget_example.json`|0|the corpus declares '/index.html' and the directory route '/' it aliases on host 'jonathonhendersonphd.com'; most static hosts serve both as one page, so they are duplicate URLs|
|`A1`|`sitemap_robots_example.json`|-|spec declares extension-less routes with no slash_policy; D2/D4 fall back to a majority census instead of the spec's own word|
|`A5`|`sitemap_routes_example.json`|0|the corpus declares '/index.html' and the directory route '/' it aliases on host 'jonathonhendersonphd.com'; most static hosts serve both as one page, so they are duplicate URLs|
|`A6`|`sitemap_routes_example.json`|2|path 'search.html?q=eval&lang=en' carries a query string; a route URL with a query is not a canonical page address|
