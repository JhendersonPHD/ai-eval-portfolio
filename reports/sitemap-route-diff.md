# Sitemap route-coverage diff

Schema: `l3-portfolio/sitemap-route-diff/v1`

- locs: 139 | pages: 147 | routes announced: 139 | routes on disk: 147
- orphans: 8 (classes: {"canonical": 3, "deep-dive": 1, "demo": 1, "print": 1, "scratch": 1, "utility": 1}) | phantoms: 0
- findings: 8 (SEVERE 4, ADVISORY 4)

|kind|law|count|
|---|---|---|
|C1|phantom_loc|0|
|C2|move_pair|0|
|C3|literal_form_404|0|
|C4|dual_spelling|0|
|C5|orphan_unregistered|8|

## Coverage census (C6)

|bucket|html files|
|---|---|
|(top-level)|139|
|case-studies|6|
|oss-tools|2|

|kind|severity|loc/page|detail|
|---|---|---|---|
|C5|SEVERE|judge-drift-rubric-tiebreak-explorer.html|canonical page not announced by any <loc>|
|C5|SEVERE|kv-slo-cliff-explorer.html|canonical page not announced by any <loc>|
|C5|SEVERE|oss-tools/rag-injection-fuzz/rag-attack-matrix.html|deep-dive page not announced by any <loc>|
|C5|ADVISORY|oss-tools/status.html|utility page not announced by any <loc>|
|C5|ADVISORY|page.html|scratch page not announced by any <loc>|
|C5|ADVISORY|print-checklist.html|print page not announced by any <loc>|
|C5|ADVISORY|rag-fuzz-multiturn-demo.html|demo page not announced by any <loc>|
|C5|SEVERE|ztb-flame.html|canonical page not announced by any <loc>|
