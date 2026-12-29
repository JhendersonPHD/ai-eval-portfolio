# State-aware design-token contrast audit — wave 348 (mm2)

- schema `l3-portfolio/state-token-contrast/v1` · inputs: tools/state_token_contrast_landing_dark.json, tools/state_token_contrast_landing_light.json
- components 12 · states 34 active / 2 inactive · pairs 26 text / 12 non-text · large-text 0
- excluded: 0 unresolvable colours, 0 unresolved refs, 0 ref cycles, 0 missing adjacent, 14 alpha-composited, 18 states with a per-state backdrop, 0 unmeasurable (translucent bg with no backdrop)
- exemptions (never a finding): 2

| law | name | severity | count |
|---|---|---|---|
| S1 | text_below_sc143 | error | 1 |
| S2 | nontext_below_sc1411 | error | 1 |
| S3 | state_contrast_regression | error | 1 |
| A1 | aaa_miss | advisory | 4 |
| A2 | hover_supplemental | advisory | 11 |
- `S1` error — [state_token_contrast_landing_light.json] lbtn/active: text #0b8f66 on #e7f4f0 = 3.6135:1 under 4.5:1 (SC 1.4.3)
- `S2` error — [state_token_contrast_landing_light.json] ex-search-input/focus: nontext #91ebce on #f7f9fc = 1.3265:1 under 3.0:1 (SC 1.4.11)
- `S3` error — [state_token_contrast_landing_light.json] lbtn/active: state LOSES contrast — default 6.3878:1 complies, this state 3.6135:1 under 4.5:1 (SC 1.4.11: a state must not lose contrast with the adjacent colors)
- `A1` advisory — [state_token_contrast_landing_light.json] ex-search-input/placeholder: 6.0628:1 passes AA (4.5:1), misses AAA (7.0:1)
- `A1` advisory — [state_token_contrast_landing_light.json] lbtn/default: 6.3878:1 passes AA (4.5:1), misses AAA (7.0:1)
- `A1` advisory — [state_token_contrast_landing_light.json] nav-ask/hover: 4.6197:1 passes AA (4.5:1), misses AAA (7.0:1)
- `A1` advisory — [state_token_contrast_landing_light.json] vbtn/default: 6.5077:1 passes AA (4.5:1), misses AAA (7.0:1)
- `A2` advisory — [state_token_contrast_landing_dark.json] lbtn/active: restyled state; per SC 1.4.11 a hover/active treatment need NOT contrast with the default state — this silence is deliberate, not a pass of a state-vs-state check
- `A2` advisory — [state_token_contrast_landing_dark.json] lbtn/hover: restyled state; per SC 1.4.11 a hover/active treatment need NOT contrast with the default state — this silence is deliberate, not a pass of a state-vs-state check
- `A2` advisory — [state_token_contrast_landing_light.json] lbtn/hover: restyled state; per SC 1.4.11 a hover/active treatment need NOT contrast with the default state — this silence is deliberate, not a pass of a state-vs-state check
- `A2` advisory — [state_token_contrast_landing_dark.json] nav-ask/hover: restyled state; per SC 1.4.11 a hover/active treatment need NOT contrast with the default state — this silence is deliberate, not a pass of a state-vs-state check
- `A2` advisory — [state_token_contrast_landing_light.json] nav-ask/hover: restyled state; per SC 1.4.11 a hover/active treatment need NOT contrast with the default state — this silence is deliberate, not a pass of a state-vs-state check
- `A2` advisory — [state_token_contrast_landing_dark.json] nav-link/hover: restyled state; per SC 1.4.11 a hover/active treatment need NOT contrast with the default state — this silence is deliberate, not a pass of a state-vs-state check
- `A2` advisory — [state_token_contrast_landing_light.json] nav-link/hover: restyled state; per SC 1.4.11 a hover/active treatment need NOT contrast with the default state — this silence is deliberate, not a pass of a state-vs-state check
- `A2` advisory — [state_token_contrast_landing_dark.json] vbtn/active: restyled state; per SC 1.4.11 a hover/active treatment need NOT contrast with the default state — this silence is deliberate, not a pass of a state-vs-state check
- `A2` advisory — [state_token_contrast_landing_light.json] vbtn/active: restyled state; per SC 1.4.11 a hover/active treatment need NOT contrast with the default state — this silence is deliberate, not a pass of a state-vs-state check
- `A2` advisory — [state_token_contrast_landing_dark.json] vbtn/hover: restyled state; per SC 1.4.11 a hover/active treatment need NOT contrast with the default state — this silence is deliberate, not a pass of a state-vs-state check
- `A2` advisory — [state_token_contrast_landing_light.json] vbtn/hover: restyled state; per SC 1.4.11 a hover/active treatment need NOT contrast with the default state — this silence is deliberate, not a pass of a state-vs-state check

## Exemptions
- `E1` [state_token_contrast_landing_dark.json] owner-link-pending/aria-disabled: 1.8567:1 under 3.0:1 but EXEMPT — WCAG exempts text/indicators that are part of an inactive user interface component
- `E1` [state_token_contrast_landing_light.json] owner-link-pending/aria-disabled: 2.0098:1 under 3.0:1 but EXEMPT — WCAG exempts text/indicators that are part of an inactive user interface component

rc=2
