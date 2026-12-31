# W224 — CSS custom-property live gate (mm2_visual_media_qa)

`tools/check_css_custom_properties.py` (W207) shipped 34 tmp_path pins and **never read the live site**: its published report (Dec 23) audits the example stylesheet only. Per the W179/W180 precedent — axis owned, ship the missing piece — this wave ships the process-boundary **live gate** `tests/test_w224_css_custom_props_live_gate.py` (6 pins) over `site/`, with the D1 reconciliation the CSS-only corpus limit demands.

## Live census (rc 2, schema `l3-portfolio/css-custom-property-audit/v1`)

- 83 stylesheets, 1357 tokens (1349 declared / 1353 referenced)
-
**392 findings**: D3 duplicate x387, D1 unused x4, D2 undefined-no-fallback x1 (`--bad`, edb.css:65)
-
**46 advisories**: A2 depth-0 declaration x39, A1 rescued-undefined x7
-
D3 storm tops: landing.css 28, eval-monitor-studio.css 19, benchmark-promptdiff-telemetry-lab.css 18, benchmark-seed-delta-h3-lra-pacing-lab.css 18, casestudy-jsonld-atom-syndication-lab.css 18

## The finding: D1 x4 reconciled against the whole corpus

| token | verdict | evidence |
|---|---|---|
| `--cyan` | fp-html-style | jepa-vs-llm-eval-translation-matrix.html; phd-grant-eval-crosswalk.html; publication-impact-timeline.html |
| `--ksl-bg` | dead-confirmed | appears in 7 .js files, all *-data.js audit payloads; real-code hits: og-jsonld-webvitals-rel-heading-css-lab.js |
| `--l-glow-em` | dead-confirmed | appears in 8 .js files, all *-data.js audit payloads; real-code hits: og-jsonld-webvitals-rel-heading-css-lab.js |
| `--primary` | dead-confirmed | appears in 6 .js files, all *-data.js audit payloads; real-code hits: client-kit.js, og-jsonld-webvitals-rel-heading-css-lab.js |

`--cyan` is the **documented false positive of the CSS-only law**: dead in every `site/*.css`, yet `var(--cyan)` is written inside `<style>`/`style=` in exactly three HTML pages (jepa-vs-llm-eval-translation-matrix, phd-grant-eval-crosswalk, publication-impact-timeline). The incumbent's own docstring states the limitation (custom properties cascade across a document's sheets; its input is `.css` files only) — the gate now **pins the FP class** (`fp == {--cyan}`) so it cannot silently grow. The other three tokens appear only inside `*-data.js` audit payloads: strings naming them, never consumption.

## Cross-tool disagreement (disclosed, not resolved this wave)

The parent `scripts/css_unused_var_audit_cli.py` (W306) walks css+html+js **and prunes dead clusters**; on the same corpus it reports 6 U1 (`--acc2 --dpr1 --dpr15 --dpr2 --dpr3 --l-glow-em`) — only `--l-glow-em` overlaps the incumbent's D1 set. Both readings are correct for their corpus width; the gate pins the incumbent's own truth, and the parent owns cross-corpus claims.

## Gate pins (6, 4.25s, zero hardcoded corpus counts except the pinned FP class)

1. live rc 2 + schema + **two scans cmp byte-identical** + files == directory count
2. counts == arrays, closed law set, all three finding laws stay exercised live
3. FP-class membership `{--cyan}` + exactly 3 HTML consumers (re-derived raw, not from the tool)
4. **independent raw-CSS recheck**: every D1 token has zero `var()` in `site/*.css` — a tool regression fails here
5. **law precedence measured, not assumed**: unreferenced duplicates take verdict `unused` (D1), never `duplicate` (D3) — D3 == count(referenced duplicates), and unused duplicates ⊆ D1 set; landing.css storm (28) still dominant
6. read-only law: scan mutates no `site/*.css` mtime/size

Pin 5 was RED on first run (387 D3 != 390 duplicate tokens). Diagnosis against the payload: the three extra tokens (`--primary`, `--l-glow-em`, `--ksl-bg`) each declare 2+ times **and** are unreferenced — the ledger assigns one verdict per token, so D1 wins over D3. The assertion was overreach; the corrected pin encodes the precedence, it did not weaken anything.

## Coexistence

`test_check_css_custom_properties.py` 34 + gate 6 + W223 6 + W222 6 = **52 passed**; no law was moved, no incumbent file touched. Zero network, zero `site/` writes, `page.html` untouched, 0 pushes, $0.00.

**STRICTLY SFW: 0 explicit assets read, 0 media writes, 0 pushes, $0.**
