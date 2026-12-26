# W200 — eager below-fold image byte-debt audit

Schema `l3-portfolio/img-lazy-policy/v1` · root `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site` · fold 3 imgs · budgets 200/150 KB · rc **0**

**140** HTML files · **109** `<img>` · **4** eager below-fold images resolvable on disk · **138.6 KB** forced through initial load · **0** SFW-refused pages

## Laws

|law|class|meaning|count|
|---|---|---|---|
|E1|error|page eager below-fold bytes over budget|0|
|E2|error|single eager below-fold asset over budget|0|
|A1|advisory|debt image also lacks width/height|0|
|A2|advisory|far-below-fold eager bytes|2|
|A3|advisory|below-fold asset bytes uncountable|0|

## Top 20 pages by eager byte debt

|page|eager debt KB|debt imgs|uncounted|
|---|---|---|---|
|videos.html|138.6|4|0|

## Findings

None under the current budgets and scope rules.

Sources: web.dev browser-level-image-lazy-loading; web.dev articles/lcp-lazy-loading; web.dev learn/performance/lazy-load-images-and-iframe-elements; developer.chrome.com modern-web-guidance optimize-image-priority (live-checked 2026-12-26).
