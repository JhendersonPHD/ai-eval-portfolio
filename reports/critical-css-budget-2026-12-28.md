# Critical CSS budget + duplicate-selector audit

Schema `l3-portfolio/critical-css-budget/v1` · `1.1.0` · root `site`

Budgets: raw **14336 B** · gzip-9 **14336 B** · K3 at 50% of raw · strict False
Pages 147 · style blocks 59 (50 critical) · critical raw 223079 B · critical gz 64438 B · sheets 221 (6 missing)

**Findings 76 · advisories 26 · exit 1**

## Findings — D1 4, D2 71, K1 1

|law|page|line|detail|
|---|---|---:|---|
|K1|jepa-vs-llm-eval-translation-matrix.html|23|blocks=1 · budget=14336 · over_by=6250 · raw_bytes=20586|
|D1|oss-tools-hub.html|822|block_ordinal=[3, 6] · declares=2 · identical_bodies=False · selector=.jdt-wrap|
|D1|oss-tools-hub.html|842|block_ordinal=[3, 6] · declares=2 · identical_bodies=False · selector=.jdt-heat|
|D1|oss-tools-hub.html|846|block_ordinal=[3, 6] · declares=2 · identical_bodies=False · selector=.jdt-cell|
|D1|oss-tools-hub.html|1196|block_ordinal=[4, 5] · declares=2 · identical_bodies=False · selector=.h3sl-prov a|
|D2|audit-sample-deliverable.html|42|identical_bodies=True · inline_line=42 · selector=a:focus-visible · sheet=style.css · sheet_line=18|
|D2|audit-sample-deliverable.html|42|identical_bodies=True · inline_line=42 · selector=button:focus-visible · sheet=style.css · sheet_line=18|
|D2|audit-sample-deliverable.html|54|identical_bodies=True · inline_line=54 · selector=html · sheet=style.css · sheet_line=412|
|D2|audit-sample-deliverable.html|55|identical_bodies=False · inline_line=55 · selector=* · sheet=style.css · sheet_line=410|
|D2|audit-sample-deliverable.html|55|identical_bodies=False · inline_line=55 · selector=*::after · sheet=style.css · sheet_line=410|
|D2|audit-sample-deliverable.html|55|identical_bodies=False · inline_line=55 · selector=*::before · sheet=style.css · sheet_line=410|
|D2|audit-sample-deliverable.html|120|identical_bodies=False · inline_line=120 · selector=.nav · sheet=style.css · sheet_line=535|
|D2|audit-sample-deliverable.html|120|identical_bodies=False · inline_line=120 · selector=.skip-link · sheet=style.css · sheet_line=535|
|D2|audit-sample-deliverable.html|121|identical_bodies=False · inline_line=121 · selector=body · sheet=style.css · sheet_line=536|
|D2|audit-sample-deliverable.html|124|identical_bodies=False · inline_line=124 · selector=.wrap · sheet=style.css · sheet_line=597|
|D2|audit-sample-deliverable.html|144|identical_bodies=False · inline_line=144 · selector=a[href^="http"]::after · sheet=style.css · sheet_line=1168|
|D2|audit-sample-deliverable.html|144|identical_bodies=False · inline_line=144 · selector=a[href^="http"]::after · sheet=style.css · sheet_line=544|
|D2|audit-sow.html|103|identical_bodies=False · inline_line=103 · selector=.nav · sheet=style.css · sheet_line=535|
|D2|audit-sow.html|103|identical_bodies=False · inline_line=103 · selector=.skip-link · sheet=style.css · sheet_line=535|
|D2|audit-sow.html|104|identical_bodies=False · inline_line=104 · selector=body · sheet=style.css · sheet_line=536|
|D2|audit-sow.html|104|identical_bodies=False · inline_line=104 · selector=html · sheet=style.css · sheet_line=412|
|D2|audit-sow.html|108|identical_bodies=False · inline_line=108 · selector=.wrap · sheet=style.css · sheet_line=597|
|D2|audit.html|144|identical_bodies=True · inline_line=144 · selector=a:focus-visible · sheet=style.css · sheet_line=18|
|D2|audit.html|144|identical_bodies=True · inline_line=144 · selector=summary:focus-visible · sheet=style.css · sheet_line=18|
|D2|audit.html|147|identical_bodies=True · inline_line=147 · selector=html · sheet=style.css · sheet_line=412|
|D2|audit.html|148|identical_bodies=False · inline_line=148 · selector=* · sheet=style.css · sheet_line=410|
|D2|audit.html|148|identical_bodies=False · inline_line=148 · selector=*::after · sheet=style.css · sheet_line=410|
|D2|audit.html|148|identical_bodies=False · inline_line=148 · selector=*::before · sheet=style.css · sheet_line=410|
|D2|audit.html|149|identical_bodies=False · inline_line=149 · selector=.reveal · sheet=style.css · sheet_line=411|
|D2|audit.html|149|identical_bodies=True · inline_line=149 · selector=.reveal · sheet=style.css · sheet_line=540|
|D2|audit.html|156|identical_bodies=False · inline_line=156 · selector=body · sheet=style.css · sheet_line=536|
|D2|audit.html|157|identical_bodies=False · inline_line=157 · selector=.cta · sheet=style.css · sheet_line=535|
|D2|audit.html|157|identical_bodies=False · inline_line=157 · selector=.nav · sheet=style.css · sheet_line=535|
|D2|audit.html|158|identical_bodies=False · inline_line=158 · selector=.hero · sheet=style.css · sheet_line=583|
|D2|audit.html|158|identical_bodies=False · inline_line=158 · selector=.hero · sheet=style.css · sheet_line=586|
|D2|audit.html|160|identical_bodies=False · inline_line=160 · selector=.lede · sheet=style.css · sheet_line=594|
|D2|audit.html|180|identical_bodies=False · inline_line=180 · selector=body · sheet=style.css · sheet_line=536|
|D2|audit.html|181|identical_bodies=False · inline_line=181 · selector=html · sheet=style.css · sheet_line=412|
|D2|eval-tier-cards.html|52|identical_bodies=False · inline_line=52 · selector=:root · sheet=style.css · sheet_line=2|
|D2|eval-tier-cards.html|67|identical_bodies=False · inline_line=67 · selector=* · sheet=style.css · sheet_line=17|
|D2|eval-tier-cards.html|68|identical_bodies=False · inline_line=68 · selector=body · sheet=style.css · sheet_line=26|
|D2|eval-tier-cards.html|70|identical_bodies=False · inline_line=70 · selector=h1 · sheet=style.css · sheet_line=69|
|D2|eval-tier-cards.html|71|identical_bodies=False · inline_line=71 · selector=h2 · sheet=style.css · sheet_line=103|
|D2|eval-tier-cards.html|77|identical_bodies=False · inline_line=77 · selector=a · sheet=style.css · sheet_line=29|
|D2|eval-tier-cards.html|78|identical_bodies=False · inline_line=78 · selector=a:focus-visible · sheet=style.css · sheet_line=18|
|D2|eval-tier-cards.html|78|identical_bodies=False · inline_line=78 · selector=summary:focus-visible · sheet=style.css · sheet_line=18|
|D2|eval-tier-cards.html|119|identical_bodies=False · inline_line=119 · selector=body · sheet=style.css · sheet_line=536|
|D2|live-3toad-moe-kv-slo.html|49|identical_bodies=False · inline_line=49 · selector=pre · sheet=style.css · sheet_line=35|
|D2|otel-genai-trace-silent-zombie.html|55|identical_bodies=False · inline_line=55 · selector=pre · sheet=style.css · sheet_line=35|
|D2|phd-grant-eval-crosswalk.html|42|identical_bodies=False · inline_line=42 · selector=:root · sheet=style.css · sheet_line=2|
|D2|phd-grant-eval-crosswalk.html|66|identical_bodies=False · inline_line=66 · selector=* · sheet=style.css · sheet_line=17|
|D2|phd-grant-eval-crosswalk.html|67|identical_bodies=False · inline_line=67 · selector=body · sheet=style.css · sheet_line=26|
|D2|phd-grant-eval-crosswalk.html|68|identical_bodies=False · inline_line=68 · selector=.wrap · sheet=style.css · sheet_line=28|
|D2|phd-grant-eval-crosswalk.html|69|identical_bodies=False · inline_line=69 · selector=a · sheet=style.css · sheet_line=29|
|D2|phd-grant-eval-crosswalk.html|81|identical_bodies=False · inline_line=81 · selector=h1 · sheet=style.css · sheet_line=69|
|D2|phd-grant-eval-crosswalk.html|83|identical_bodies=False · inline_line=83 · selector=h2 · sheet=style.css · sheet_line=103|
|D2|phd-grant-eval-crosswalk.html|147|identical_bodies=False · inline_line=147 · selector=footer · sheet=style.css · sheet_line=414|
|D2|publication-impact-timeline.html|42|identical_bodies=False · inline_line=42 · selector=:root · sheet=style.css · sheet_line=2|
|D2|publication-impact-timeline.html|64|identical_bodies=False · inline_line=64 · selector=* · sheet=style.css · sheet_line=17|
|D2|publication-impact-timeline.html|65|identical_bodies=False · inline_line=65 · selector=body · sheet=style.css · sheet_line=26|
|D2|publication-impact-timeline.html|66|identical_bodies=False · inline_line=66 · selector=.wrap · sheet=style.css · sheet_line=28|
|D2|publication-impact-timeline.html|67|identical_bodies=False · inline_line=67 · selector=a · sheet=style.css · sheet_line=29|
|D2|publication-impact-timeline.html|78|identical_bodies=False · inline_line=78 · selector=h1 · sheet=style.css · sheet_line=69|
|D2|publication-impact-timeline.html|139|identical_bodies=False · inline_line=139 · selector=footer · sheet=style.css · sheet_line=414|
|D2|publication-impact-timeline.html|146|identical_bodies=False · inline_line=146 · selector=body · sheet=style.css · sheet_line=536|
|D2|recruiter-pack.html|42|identical_bodies=False · inline_line=42 · selector=html · sheet=style.css · sheet_line=412|
|D2|recruiter-pack.html|59|identical_bodies=False · inline_line=59 · selector=.cta · sheet=style.css · sheet_line=535|
|D2|recruiter-pack.html|59|identical_bodies=False · inline_line=59 · selector=.nav · sheet=style.css · sheet_line=535|
|D2|recruiter-pack.html|59|identical_bodies=False · inline_line=59 · selector=.pg-pointer · sheet=style.css · sheet_line=603|
|D2|recruiter-pack.html|59|identical_bodies=False · inline_line=59 · selector=.skip-link · sheet=style.css · sheet_line=535|
|D2|recruiter-pack.html|59|identical_bodies=True · inline_line=59 · selector=.hm-skim-actions · sheet=style.css · sheet_line=724|
|D2|recruiter-pack.html|80|identical_bodies=False · inline_line=80 · selector=body.rp-page section · sheet=style.css · sheet_line=725|
|D2|tradeoff-calculator.html|78|identical_bodies=False · inline_line=78 · selector=h2 · sheet=style.css · sheet_line=103|
|D2|tradeoff-calculator.html|82|identical_bodies=False · inline_line=82 · selector=.proof-strip · sheet=style.css · sheet_line=1162|
|D2|tradeoff-calculator.html|82|identical_bodies=False · inline_line=82 · selector=.ps-card · sheet=style.css · sheet_line=1162|
|D2|tradeoff-calculator.html|83|identical_bodies=False · inline_line=83 · selector=.tbtn.theme · sheet=style.css · sheet_line=592|

## Advisories — D3 8, K3 9, K4 9

|law|page|line|detail|
|---|---|---:|---|
|K3|agent-zombie-trace-waterfall-demo.html|20|half_budget=7168 · raw_bytes=10302|
|K3|architecture-map.html|68|half_budget=7168 · raw_bytes=8579|
|K3|audit-sample-deliverable.html|24|half_budget=7168 · raw_bytes=10182|
|K3|audit-scope-estimator.html|30|half_budget=7168 · raw_bytes=11484|
|K3|audit-sow.html|24|half_budget=7168 · raw_bytes=11627|
|K3|audit.html|91|half_budget=7168 · raw_bytes=7518|
|K3|cua-dpr-sticky-explorer.html|23|half_budget=7168 · raw_bytes=7748|
|K3|jepa-vs-llm-eval-translation-matrix.html|23|half_budget=7168 · raw_bytes=20586|
|K3|recruiter-pack.html|5|half_budget=7168 · raw_bytes=10697|
|K4|index.html|1276|raw_bytes=1090|
|K4|oss-tools-hub.html|341|raw_bytes=4361|
|K4|oss-tools-hub.html|539|raw_bytes=4650|
|K4|oss-tools-hub.html|821|raw_bytes=3731|
|K4|oss-tools-hub.html|1159|raw_bytes=2660|
|K4|oss-tools-hub.html|1346|raw_bytes=692|
|K4|oss-tools-hub.html|1355|raw_bytes=852|
|K4|oss-tools-hub.html|1372|raw_bytes=4549|
|K4|oss-tools-hub.html|1610|raw_bytes=2678|
|D3|audit-sample-deliverable.html|42|lines=[42, 18] · selector=a:focus-visible · where=inline-vs-style.css|
|D3|audit-sample-deliverable.html|42|lines=[42, 18] · selector=button:focus-visible · where=inline-vs-style.css|
|D3|audit-sample-deliverable.html|54|lines=[54, 412] · selector=html · where=inline-vs-style.css|
|D3|audit.html|144|lines=[144, 18] · selector=a:focus-visible · where=inline-vs-style.css|
|D3|audit.html|144|lines=[144, 18] · selector=summary:focus-visible · where=inline-vs-style.css|
|D3|audit.html|147|lines=[147, 412] · selector=html · where=inline-vs-style.css|
|D3|audit.html|149|lines=[149, 540] · selector=.reveal · where=inline-vs-style.css|
|D3|recruiter-pack.html|59|lines=[59, 724] · selector=.hm-skim-actions · where=inline-vs-style.css|

Grounding: RFC 6928 (IW=10 segments) + web.dev/articles/extract-critical-css, both fetched live 2026-12-28. Boundary rule: equal passes (strict >). media=print/none blocks never bill the critical path.
