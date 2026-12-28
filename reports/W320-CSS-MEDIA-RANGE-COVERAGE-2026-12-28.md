# CSS media range coverage — site

schema `l3-portfolio/css-media-range-coverage/v1` v1.0.0 · root-font-px 16

- media members: **236** (live 236, unsatisfiable 0)
- width-only members: 236 · partial (non-width features present): 0
- finite bands: 235 merged into 1 · union span: [0, 1280]
- distinct bounds: 31 · strict (open) bounds: 0
- files scanned: 115 · thresholds: band < 8px, gap >= 24px
- findings: **0 errors**, **14 advisories**, 0 census

|law|code|where|measured|detail|
|---|---|---|---|---|
|boundary_double_fire|A3|landing.css:652|width_px=1040|viewport exactly 1040px matches BOTH a min-width and a max-width block — the two branches are active together|
|boundary_double_fire|A3|landing.css:655|width_px=900|viewport exactly 900px matches BOTH a min-width and a max-width block — the two branches are active together|
|duplicate_range|E2|landing.css:1107|lo_px=none|4 media members resolve to the identical viewport interval; later blocks add no new state|
|duplicate_range|E2|landing.css:300|lo_px=none|4 media members resolve to the identical viewport interval; later blocks add no new state|
|duplicate_range|E2|landing.css:739|lo_px=none|4 media members resolve to the identical viewport interval; later blocks add no new state|
|duplicate_range|E2|landing.css:740|lo_px=none|2 media members resolve to the identical viewport interval; later blocks add no new state|
|duplicate_range|E2|landing.css:892|lo_px=none|3 media members resolve to the identical viewport interval; later blocks add no new state|
|duplicate_range|E2|meta-mcp-firewall-sim.css:90|lo_px=none|3 media members resolve to the identical viewport interval; later blocks add no new state|
|duplicate_range|E2|oss-tools-hub.html:1428|lo_px=none|2 media members resolve to the identical viewport interval; later blocks add no new state|
|duplicate_range|E2|style.css:275|lo_px=none|2 media members resolve to the identical viewport interval; later blocks add no new state|
|duplicate_range|E2|style.css:331|lo_px=none|3 media members resolve to the identical viewport interval; later blocks add no new state|
|duplicate_range|E2|style.css:595|lo_px=none|4 media members resolve to the identical viewport interval; later blocks add no new state|
|duplicate_range|E2|style.css:646|lo_px=none|2 media members resolve to the identical viewport interval; later blocks add no new state|
|duplicate_range|E2|style.css:669|lo_px=none|3 media members resolve to the identical viewport interval; later blocks add no new state|

## Interpretation

E1 is structural: an empty intersection is a fact about the declared conditions, not a style opinion, so it is an error by default. E2 (identical intervals) is advisory: reuse is normal.
A1/A2/A3/A4 are advisories with measured px numbers. A gap is only a bug if the design claims continuous coverage; the CLI reports the width of the hole and leaves the call to the reader. `--strict-advisories` promotes them when a suite wants a hard gate.
Every interval is a projection onto the width axis. Where a head also tests `prefers-reduced-motion`, `hover`, or `orientation` (A5), the true match set is a subset of the reported band — never read a wide band as a guarantee of coverage.
rem/em bounds are converted with one explicit constant (default 16px). Real users zoom text independently of page width, so a rem breakpoint fires at different px per reader; re-run with the `--root-font-px` you actually target and compare.
This tool deliberately does not name a canonical breakpoint set. There is none; the defect class it targets is inconsistency that survives generation, not choice of value.
