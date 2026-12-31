# CSS breakpoint selector-coverage audit — wave 347 (mm2)

- tool: `tools/css_breakpoint_selector_coverage_cli.py` schema `l3-portfolio/css-breakpoint-selector-coverage/v1`
- root `site` | files **230** | layout decls **27445** | component groups **23018** | bands 1338 | band pairs 237
- judged: min-gap 24px, off-ladder 16px, rem=16px, properties=47
- findings: **2 errors / 18 advisories** | B2:component_boundary_collision=2, B4:solo_off_ladder_breakpoint=16, B5:opaque_scope=2
- excluded: 1859 non-screen decls, 13 opaque, 0 identical-value reuses kept silent; census: style-blocks 59, selector-lists +2319, container-wrapped 0, nested 0
- elapsed 1.14s

| law | name | severity | count |
|---|---|---|---|
| B1 | component_band_gap | error | 0 |
| B2 | component_boundary_collision | error | 2 |
| B3 | sub_threshold_seam | advisory | 0 |
| B4 | solo_off_ladder_breakpoint | advisory | 16 |
| B5 | opaque_scope | advisory | 2 |

## B2 component_boundary_collision — 2

- `site/landing.css:651` — .cards/grid-template-columns: [1040,1239] and [1200,inf] overlap at 1200-1239px with different values; cascade winner 'body.landing-page .cards' L653 kills 'body.landing-page .cards' L651 there
- `site/landing.css:653` — .cards/grid-template-columns: [900,1179] and [1040,1239] overlap at 1040-1179px with different values; cascade winner 'body.landing-page .cards' L656 kills 'body.landing-page .cards' L653 there

## B4 solo_off_ladder_breakpoint — 16

- `site/case-studies/qwen4-3toad-mtp-cache-agent914.html:39` — site/case-studies/qwen4-3toad-mtp-cache-agent914.html: 640px is a breakpoint used only by (.cs25-sim·padding); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/case-studies/rdna4-moe-speculative-inference-failover.html:54` — site/case-studies/rdna4-moe-speculative-inference-failover.html: 640px is a breakpoint used only by (.r4-sim·padding); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/eval-cost-estimator.html:53` — site/eval-cost-estimator.html: 760px is a breakpoint used only by (.ece-grid·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/h3-seam-lipsync-explorer.html:64` — site/h3-seam-lipsync-explorer.html: 640px is a breakpoint used only by (.h3sl-grid·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/index.html:1291` — site/index.html: 600px is a breakpoint used only by (.oc-table·font-size); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/landing.css:145` — site/landing.css: 1080px is a breakpoint used only by (.brand-name·display); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/landing.css:651` — site/landing.css: 1200px is a breakpoint used only by (.cards·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/landing.css:653` — site/landing.css: 1040px is a breakpoint used only by (.cards·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/landing.css:653` — site/landing.css: 1239px is a breakpoint used only by (.cards·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/landing.css:1687` — site/landing.css: 960px is a breakpoint used only by (.vlab-grid·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/maf-gates.css:80` — site/maf-gates.css: 900px is a breakpoint used only by (.mf-body·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/meta-mcp-firewall-sim.css:18` — site/meta-mcp-firewall-sim.css: 860px is a breakpoint used only by (.gw-grid·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/meta-mcp-firewall-sim.css:61` — site/meta-mcp-firewall-sim.css: 700px is a breakpoint used only by (.gw-pipe·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/oss-tools-hub.html:1198` — site/oss-tools-hub.html: 640px is a breakpoint used only by (.h3sl-grid·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/ot-span.css:33` — site/ot-span.css: 860px is a breakpoint used only by (.ot-grid·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores
- `site/style.css:1179` — site/style.css: 860px is a breakpoint used only by (.pb-strip·grid-template-columns); no other breakpoint in the file is within 16px — a solo, hand-tuned edge the rest of the page ignores

## B5 opaque_scope — 2

- `site/landing.css:1528` — site/landing.css: 8 min-height declaration(s) excluded from B1-B4 (comma list of 2 queries), first at 'body.landing-page .intro-tbtn' L1528
- `site/style.css:1245` — site/style.css: 5 display declaration(s) excluded from B1-B4 (comma list of 2 queries), first at '.vs-kbd-hint' L1245

