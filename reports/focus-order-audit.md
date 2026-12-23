# Interactive-card keyboard focus-order audit (W354)

- schema: `l3-portfolio/focus-order/v1`
- file: `l3-portfolio/ai-eval-portfolio/tools/check_focus_order_example.html`
- elements seen: 17 · anchors: 2
- **findings: 4** (K1 x1, K2 x1, K3 x1, K4 x1)
- A1 redundant-tabindex advisories (rc-neutral): 1

Laws: positive tabindex anti-pattern (K1; laioutr.com/en/glossary/focus-order) · WCAG 2.4.3 focus order (greadme.com/blog/accessibility/how-to-use-tabindex-for-better-keyboard-navigation-complete-guide) · WCAG 2.1.1 keyboard reachability (K2/K3) · WCAG 2.4.1 bypass blocks via skip-nav anchor (blog.equally.ai/developer-guide/bypass-blocks/; dockaccess.org/documentation/wcag-success-criteria/wcag241/).

## Findings

| line | law | kind | detail |
|---|---|---|---|
| 18 | K1 | `positive_tabindex` | tabindex="3" > 0 reorders focus against DOM/source order |
| 20 | K2 | `card_click_no_button_semantics` | <article> with onclick but no role="button" + tabindex="0" — mouse-clickable, not keyboard-reachable |
| 26 | K3 | `anchor_missing_href` | <a> without href — not focusable, not a link |
| 26 | K4 | `skip_nav_missing` | no skip-nav anchor (<a href="#id"> with "skip" text resolving to an existing id) — WCAG 2.4.1 bypass blocks |

## Advisories (rc-neutral)

- [A1] line 30: tabindex="0" on natively focusable <button> — already in the natural tab order
