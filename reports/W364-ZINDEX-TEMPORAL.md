# z-index temporal tier audit (l3-portfolio/zindex-temporal-tier/v1)

| census | value |
|---|---|
| applied_animations | 14 |
| files_scanned | 280 |
| keyframes_blocks | 13 |
| keyframes_with_zindex | 0 |
| static_tiers | -5, 0, 1, 2, 3, 4, 5, 10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 90, 95, 96, 900, 910, 999, 1200, 9990 |
| static_zindex_decls | 119 |
| steps_with_zindex | 0 |
| transition_rules | 470 |
| zindex_transition_rules | 1 |

errors: 0 · advisories: 1

- **T3** site/landing.css:986 — body.landing-page .drawer-close declares z-index under a transition covering `all` — z-index is animatable, so the tier transition is implicit
