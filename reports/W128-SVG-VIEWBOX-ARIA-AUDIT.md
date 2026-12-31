# SVG viewBox + ARIA hygiene audit

Schema `ai-eval-portfolio/svg-viewbox-aria/v1` · root `.` · strict advisories `False` · top `40`

## Census

| metric | value |
|---|---|
| files_scanned | 406 |
| svg_files | 92 |
| html_files | 314 |
| files_with_svg | 196 |
| svg_elements | 375 |
| inline_svg_elements | 283 |
| standalone_svg_elements | 92 |
| nested_svg_elements | 2 |
| script_built_svg_elements | 13 |
| with_viewbox | 364 |
| role_img | 257 |
| aria_hidden | 96 |
| with_accessible_name | 256 |
| with_title_child | 150 |
| unresolved_labelledby | 1 |
| e1_missing_viewbox | 5 |
| e2_viewbox_invalid | 2 |
| e3_role_img_no_name | 6 |
| a1_no_metadata | 17 |
| a2_hidden_with_name | 0 |
| a3_labelledby_unresolved | 1 |
| a4_viewbox_set_at_runtime | 4 |

## Errors (13)

| path | line | law | id | detail |
|---|---|---|---|---|
| ops/qa/svg_a11y_fixture/bad.html | 3 | E1_svg_missing_viewbox | - | no viewBox: the element renders at its intrinsic size (or the ~300x150 inline default) and clips anything drawn outside it, so it cannot scale to its container |
| ops/qa/svg_a11y_fixture/bad.html | 4 | E3_role_img_without_accessible_name | - | role="img" promises an image but the accessible name is empty: no aria-label, no resolvable aria-labelledby, no non-empty <title> descendant |
| ops/qa/svg_a11y_fixture/bad.html | 6 | E1_svg_missing_viewbox | - | no viewBox: the element renders at its intrinsic size (or the ~300x150 inline default) and clips anything drawn outside it, so it cannot scale to its container |
| ops/qa/svg_a11y_fixture/bad.html | 8 | E1_svg_missing_viewbox | - | no viewBox: the element renders at its intrinsic size (or the ~300x150 inline default) and clips anything drawn outside it, so it cannot scale to its container |
| ops/qa/svg_a11y_fixture/bad.svg | 1 | E1_svg_missing_viewbox | - | no viewBox: the element renders at its intrinsic size (or the ~300x150 inline default) and clips anything drawn outside it, so it cannot scale to its container |
| runs/cua-trajectory-failure-taxonomy/report.html | 35 | E3_role_img_without_accessible_name | - | role="img" promises an image but the accessible name is empty: no aria-label, no resolvable aria-labelledby, no non-empty <title> descendant |
| runs/prompt-injection-roc/report.html | 36 | E3_role_img_without_accessible_name | - | role="img" promises an image but the accessible name is empty: no aria-label, no resolvable aria-labelledby, no non-empty <title> descendant |
| tools/check_svg_a11y_example.html | 7 | E3_role_img_without_accessible_name | - | role="img" promises an image but the accessible name is empty: no aria-label, no resolvable aria-labelledby, no non-empty <title> descendant |
| tools/check_svg_a11y_example.html | 8 | E3_role_img_without_accessible_name | - | role="img" promises an image but the accessible name is empty: no aria-label, no resolvable aria-labelledby, no non-empty <title> descendant |
| tools/check_svg_a11y_example.html | 9 | E3_role_img_without_accessible_name | - | role="img" promises an image but the accessible name is empty: no aria-label, no resolvable aria-labelledby, no non-empty <title> descendant |
| tools/inline_svg_budget_examples/defective.html | 8 | E1_svg_missing_viewbox | - | no viewBox: the element renders at its intrinsic size (or the ~300x150 inline default) and clips anything drawn outside it, so it cannot scale to its container |
| tools/inline_svg_budget_examples/defective.html | 11 | E2_viewbox_invalid | - | viewBox width/height = 0/10: a zero width or height disables rendering of the element, and a non-positive one makes the viewBox ignored entirely (SVG 2; WebKit bug 320052, Mozilla bug 651696) |
| tools/inline_svg_budget_examples/defective.html | 14 | E2_viewbox_invalid | - | viewBox 'bad' is not exactly four numbers separated by whitespace and/or commas |

## Advisories (22)

| path | line | law | id | detail |
|---|---|---|---|---|
| ops/qa/svg_a11y_fixture/bad.html | 3 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| ops/qa/svg_a11y_fixture/bad.html | 7 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| ops/qa/svg_a11y_fixture/bad.svg | 1 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| projects/prompt-injection-arena/runs/all/asr-by-defense.svg | 1 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| projects/prompt-injection-arena/runs/all/defense-heatmap.svg | 1 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| projects/prompt-injection-arena/runs/all/escalation-curve.svg | 1 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| projects/prompt-injection-arena/runs/all/rerendered/asr-by-defense.svg | 1 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| projects/prompt-injection-arena/runs/all/rerendered/defense-heatmap.svg | 1 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| projects/prompt-injection-arena/runs/all/rerendered/escalation-curve.svg | 1 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| projects/rag-faithfulness-lab/runs/all/confusion-matrix.svg | 1 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| projects/rag-faithfulness-lab/runs/all/report.html | 27 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| projects/rag-faithfulness-lab/runs/all/rerendered/confusion-matrix.svg | 1 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| projects/rag-faithfulness-lab/runs/all/rerendered/report.html | 27 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| site/favicon.svg | 1 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| site/jepa-collapse-curve-demo.html | 91 | A4_viewbox_set_at_runtime | - | no viewBox attribute, but this file assigns one at runtime (setAttribute("viewBox", ...) or a .viewBox write). File-scoped, not element-scoped: this CLI does not execute the page, so it cannot prove the assignment reaches this element. Confirm in a rendered check. |
| site/oss-tools-hub.html | 315 | A4_viewbox_set_at_runtime | joc-cos | no viewBox attribute, but this file assigns one at runtime (setAttribute("viewBox", ...) or a .viewBox write). File-scoped, not element-scoped: this CLI does not execute the page, so it cannot prove the assignment reaches this element. Confirm in a rendered check. |
| site/oss-tools-hub.html | 316 | A4_viewbox_set_at_runtime | joc-rank | no viewBox attribute, but this file assigns one at runtime (setAttribute("viewBox", ...) or a .viewBox write). File-scoped, not element-scoped: this CLI does not execute the page, so it cannot prove the assignment reaches this element. Confirm in a rendered check. |
| site/oss-tools-hub.html | 596 | A4_viewbox_set_at_runtime | - | no viewBox attribute, but this file assigns one at runtime (setAttribute("viewBox", ...) or a .viewBox write). File-scoped, not element-scoped: this CLI does not execute the page, so it cannot prove the assignment reaches this element. Confirm in a rendered check. |
| tools/check_svg_a11y_example.html | 9 | A3_aria_labelledby_unresolved | - | aria-labelledby names id(s) ['ghost'] that appear nowhere in this document, so the accessible name resolves to empty |
| tools/inline_svg_budget_examples/defective.html | 8 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| tools/svg_aria_enhancer_example.html | 13 | A1_svg_no_accessibility_metadata | chart-sales | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |
| tools/svg_aria_enhancer_example.html | 17 | A1_svg_no_accessibility_metadata | - | no role, aria-label, aria-labelledby, <title> or aria-hidden: nothing declares whether the graphic is informative or decorative |

Laws: E1_svg_missing_viewbox · E2_viewbox_invalid · E3_role_img_without_accessible_name · A1_svg_no_accessibility_metadata · A2_aria_hidden_with_name · A3_aria_labelledby_unresolved · A4_viewbox_set_at_runtime. Overlap disclosed: l3-portfolio/scripts/portfolio_svg_viewbox_cli.py (W123) owns viewBox validity and aspect-ratio parity from the parent root; ai-eval-portfolio/scripts/check_svg_contrast.py (wave 173) owns <title>/<desc>/contrast for standalone .svg files. This CLI owns inline <svg> joined to the accessible-name axis and does not compute contrast or parity. References: https://www.accesslint.com/core/docs/rules/text-alternatives/svg-img-alt/ · https://getwcag.com/en/accessibility-guide/role-img-alt · https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/img_role · https://pixelquil.com/guides/svg-accessibility-explained/ · https://www.w3.org/TR/SVG/latest/coords.html
