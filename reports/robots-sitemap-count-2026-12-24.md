# Robots/sitemap URL-count audit

- schema: `l3-portfolio/robots-sitemap-count/v1`
- root: `site`  sitemap: `site/sitemap.xml`  base-url: `https://jonathonhendersonphd.com`
- sitemap `<loc>` entries: 81 (unique 81)
- local HTML pages: 89  matched: 81
- findings: 8  advisories: 0  by_law: {"page_not_in_sitemap": 8}
- verdict: FINDINGS

## Findings

|law|loc|page|
|---|---|---|
|page_not_in_sitemap|-|judge-drift-rubric-tiebreak-explorer.html|
|page_not_in_sitemap|-|kv-slo-cliff-explorer.html|
|page_not_in_sitemap|-|oss-tools/rag-injection-fuzz/rag-attack-matrix.html|
|page_not_in_sitemap|-|oss-tools/status.html|
|page_not_in_sitemap|-|page.html|
|page_not_in_sitemap|-|print-checklist.html|
|page_not_in_sitemap|-|rag-fuzz-multiturn-demo.html|
|page_not_in_sitemap|-|ztb-flame.html|

## Counts

|metric|value|
|---|---|
|sitemap_locs|81|
|sitemap_unique_locs|81|
|local_pages|89|
|matched|81|
|sitemap_loc_missing_on_disk|0|
|sitemap_duplicate_locs|0|
|page_not_in_sitemap|8|
|findings|8|
|advisories|0|
