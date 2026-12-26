# JS-injected button `type` guard audit (W222) — live site corpus

- schema: `l3-portfolio/button-type-js/v1`
- root: `site/` · files scanned: 302
- createElement buttons: 14 (guarded 14) · injected <button> in JS literals: 54 (clean typed 26, duplicate type attrs 1)
- **findings: 28** (J1 26, J1F 0, J2 2, J3 0) · advisories: 0 (A1 0 A2 0 A3 0)

Laws: J1 injected <button> literal with no type attribute · J1F same in a
form-shaped scope (function/file name matches form|submit|search|login) —
MDN (developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button,
fetched 2026-12-26): submit is the DEFAULT when type is absent, empty or
invalid, so an untyped injected button joins the implicit-submission path.
J2 invalid token. J3 = createElement(button) never statically typed.
A1/A2/A3 = statically unverifiable guard shapes, reported not hidden.

## W201 comparison (why this exists)

- scripts/check_button_type_attr.py (W201) parses HTML with html.parser:
  every <button inside a JS string is raw TEXT it never sees, and
  createElement() produces no markup. W201 on site/ = 38 static B1s and
  ZERO of the 28 runtime findings here. The two tools are complementary
  halves of one spec law; coexistence proven (W201 suite 5/5).

## Findings by file

- `site/canonical-csp-keyboard-lab-data.js` — J1@4, J1@4, J1@4, J1@4
- `site/case-study-readability-lab-data.js` — J1@4
- `site/cwv-csp-print-hygiene-lab-data.js` — J1@287
- `site/picture-svg-srcset-figcaption-a11y-lab-data.js` — J1@374
- `site/print-viewport-iframe-nav-a11y-lab-data.js` — J1@554, J1@564, J1@574, J1@584, J1@594
- `site/svg-picture-zindex-a11y-lab-data.js` — J1@1492, J1@1503, J1@1514, J1@1525, J1@1536, J1@1547, J1@1806
- `site/svg-picture-zindex-a11y-lab.js` — J1@603
- `site/table-wrap-grid-lazy-button-type-lab-data.js` — J1@96, J1@309, J1@313, J1@347, J2@348, J1@349, J2@350
- `site/table-wrap-grid-lazy-button-type-lab.js` — J1@873

## Notes

- All 14 live createElement sites are guarded (verified site/architecture.js:490
  btn.type = 'button' two lines after creation) — J3 0 is the corpus
  being correct, stated not inflated; J3 is exercised by fixtures.
- J1F 0 live: no untyped literal sits in a form-named scope; the upgrade
  rule is fixture-pinned (pin1 b.js).
- Worst files: svg-picture-zindex-a11y-lab-data.js (7 J1),
  table-wrap-grid-lazy-button-type-lab-data.js (5 J1 + 2 J2),
  print-viewport-iframe-nav-a11y-lab-data.js (5 J1) — all *-data.js
  demo-content generators; fixes are one-word type= additions, owner call.
