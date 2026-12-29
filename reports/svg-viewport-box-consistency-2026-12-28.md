# inline SVG viewBox vs RESOLVED CSS box (W339)

schema `l3-portfolio/svg-viewport-box-consistency/v1` v1.0.0 · read-only stdlib ·
cascade-aware (imports `check_mobile_390.py`, W51) at `viewport=390px`, `tol=0.02`

Tool: `scripts/svg_viewport_box_consistency_cli.py`
Fixture: `scripts/svg_viewport_box_consistency_example.html`
Tests: `tests/test_w339mm2_svg_viewport_box_consistency_cli.py` (20 passed, 5.74 s)
Machine report: `reports/svg-viewport-box-consistency-2026-12-28.json`

## Why this axis was unowned

Six SVG viewBox tools exist in this repo and **all six read element
attributes** (`check_svg_viewbox_aspect_cli.py` W213 ratio-vs-attr;
`check_svg_viewbox_budget.py` presence+bytes; `port_svg_viewbox_clip_cli.py`
drawn geometry; `portfolio_svg_viewbox_audit_cli.py` aria; `check_html_media.py`
R5 presence; `svg_node_precision_budget_cli.py` / `svg_path_complexity_cli.py`
precision). Cascade-aware element linting existed only for tables (W51) and
text (W223). The box an `<svg>` actually renders in is a CSS fact: a
stylesheet rule overrides `width`/`height` and the attribute-only linter can
see neither the override nor the resulting mismatch. W339 probe, live site:
**200 inline SVG nodes, 122 with a CSS `width`, 128 with a CSS `height`**
(62 `auto`, 65 `100%`, 37 `16px`) — yet W213 reports `findings=0` because it
never cascades.

## Live site result — 0 errors, 4 advisories, rc 0

|census|value|
|---|---|
|html_files|147|
|svg_elements|200|
|svg_without_css_box|70|
|viewbox_ok|196|
|viewbox_absent|4|
|viewbox_templated|0|
|viewbox_malformed|0|
|css_aspect_ratio|**0**|
|aspect_ratio_fluid_axis|0|
|overflow_scroll|**0**|
|overflow_clip|**0**|
|auto_axis_attr_pair_ok|0|
|stylesheet_missing|0|
|pages_with_missing_css|0|

**This clean number is a fact about the repo, not a claim of perfection.** The
stylesheets of all 147 pages declare `aspect-ratio` and `overflow` on an `<svg>`
**zero times**, so S1–S5 have nothing to fire on; `stylesheet_missing=0` proves
no linked CSS was silently skipped, so the clean run is not a silent miss. The
four A1 advisories are real and named: `jepa-collapse-curve-demo.html#svg1`,
`oss-tools-hub.html#svg2/#svg3/#svg4` — `height:auto` with no viewBox, no
`aspect-ratio` and no attribute pair, so the used size falls back to the CSS
replaced-element default and the drawing is scaled into an arbitrary box.

## The regression proof is the fixture, not the live run

`scripts/svg_viewport_box_consistency_example.html` — 10 SVGs, every one sized
by a stylesheet rule. **W213 scores this file `findings=0` rc 0** (verified
2026-12-28: `svgs=10 viewBox_ok=9 both_abs=1 findings=0 (F1=0 F2=0 F3=0)
advisories=0 (A1=0 A2=0) rc=0`). W339 fires **9 findings / 5 errors / rc 1**
on the same bytes:

|law|name|sev|fixture|detail|
|---|---|---|---|---|
|S1|aspect_ratio_conflicts_with_viewbox|error|1|live `aspect-ratio` (auto axis) supplants the intrinsic viewBox ratio → letterbox/crop|
|S2|aspect_ratio_inert|advisory|1|both axes concrete → per MDN the declaration "has no effect on the box's preferred sizes"|
|S3|resolved_box_ratio_mismatch|error|3|resolved CSS box ratio ≠ viewBox ratio; names the consequence per `preserveAspectRatio` (meet → dead space, none → distortion)|
|S4|overflow_makes_scroll_container|error|1|`overflow-x:auto` on the viewport → "a scrollbar or panner is normally shown … whether or not any of its content is clipped"|
|S5|overflow_clips_viewport|advisory|2|`hidden`/`clip` → "a clip of the exact size of the SVG viewport is applied", geometry past the viewBox silently discarded|
|A1|auto_axis_without_ratio|advisory|1|auto axis + no ratio source; undefined in CSS 2.2 (w3c/csswg-drafts#951) → 300×150 fallback|

`svg10` is the headline case: `width="300" height="150"` attributes **match**
its `viewBox="0 0 400 200"` (2:1), so every incumbent is satisfied, while
`.boxmeet{width:300px;height:100px}` overrides the pair to a 3:1 box → 33.3 %
mismatch. That is exactly the class of drift attribute linting cannot see.

## Grounding (live-fetched 2026-12-28)

- MDN `aspect-ratio`: "If neither the width nor height is an automatic size,
  then the provided aspect ratio has no effect on the box's preferred sizes."
  https://developer.mozilla.org/en-US/docs/Web/CSS/aspect-ratio
- MDN SVG `overflow` attribute: "If the overflow property has the value hidden
  or scroll, a clip of the exact size of the SVG viewport is applied"; "For
  [svg] element, a scrollbar or panner is normally shown for the SVG viewport
  whether or not any of its content is clipped"; `visible` → "a clipping
  rectangle is not created".
  https://developer.mozilla.org/en-US/docs/Web/SVG/Reference/Attribute/overflow
- w3c/csswg-drafts#951, "Define sizing of SVG Boxes with intrinsic
  aspect-ratio but [no intrinsic size]" — auto width+height with an intrinsic
  ratio is undefined in CSS 2.2.
  https://github.com/w3c/csswg-drafts/issues/951

## Deliberate census, never gated

SVGs with no CSS box at all (attribute-sized or unsized, 70 live), percentage /
`em` / `vw` axes that need the containing block (`aspect_ratio_fluid_axis`),
unresolved `var()`/`calc()`/templated viewBoxes, unreadable linked stylesheets
(`stylesheet_missing`, `pages_with_missing_css` — a clean run must never be a
silent miss), and nested `<svg>` viewports, each judged as its own element.

## Overlap disclosed

A1 fires on the sizing consequence of a missing/templated viewBox;
`check_html_media.py` R5 already errors on the *presence* axis, and W213's A2
covers only **inline `style=`** overrides (not the cascade) — W339 is the
cascade path. S3 re-expresses W213's F1/F2 consequences but on the resolved
box, which is why it fires where W213 is silent.
