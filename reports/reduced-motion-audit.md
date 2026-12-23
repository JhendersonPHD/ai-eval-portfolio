# Reduced-motion media-query audit (W356)

- schema: `l3-portfolio/reduced-motion/v1`
- file: `l3-portfolio/ai-eval-portfolio/tools/check_reduced_motion_example.css`
- rules seen: 8 · motion rules: 5 · reduced-motion blocks: 1 · keyframes: 2
- **findings: 4** (R1 x1, R2 x2, R3 x1)
- A1 unreferenced-keyframes advisories (rc-neutral): 1

Laws: animation motion needs a prefers-reduced-motion fallback (R1; developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion) · transition motion needs its own fallback — resets are property-family specific (R2; MDN Using_for_accessibility) · only the canonical "(prefers-reduced-motion: reduce)" query counts (R3).

## Findings

| line | law | kind | detail |
|---|---|---|---|
| 16 | R1 | `animation_without_reduced_motion` | selector ".float-badge" declares animation motion with no reduced-motion fallback (selector match or universal "*" animation reset) |
| 19 | R2 | `transition_without_reduced_motion` | selector ".hero" declares transition motion with no reduced-motion fallback (selector match or universal "*" transition reset) |
| 22 | R2 | `transition_without_reduced_motion` | selector ".slide2" declares transition motion with no reduced-motion fallback (selector match or universal "*" transition reset) |
| 36 | R3 | `reduced_motion_query_malformed` | media query "(prefers-reduced-motion)" mentions prefers-reduced-motion but is not the canonical "(prefers-reduced-motion: reduce)" form (no (feature: value) colon); provides no coverage |

## Advisories (rc-neutral)

- [A1] line 28: @keyframes "unused-anim" is never referenced by any animation value
