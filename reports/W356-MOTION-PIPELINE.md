# Motion pipeline cost audit

Schema `l3-portfolio/motion-pipeline-cost/v1`

**19 errors / 550 advisories** over 11198 rules in 83 files.

| law | count |
|---|---|
| A1 | 486 |
| A3 | 64 |
| M1 | 7 |
| M3 | 12 |

## Census

| key | value |
|---|---|
| compositor_props | 66 |
| files | 83 |
| keyframe_steps | 31 |
| keyframes_blocks | 11 |
| layout_props | 7 |
| max_will_change_selectors | 1 |
| motion_family_decls | 396 |
| motion_rules | 324 |
| no_preference_scopes | 5 |
| paint_props | 490 |
| reduce_scopes | 140 |
| rules | 11198 |
| transition_shorthands | 324 |
| unclassified_props | 257 |
| unresolved_props | 64 |
| will_change_decls | 1 |
| zero_duration_skipped | 57 |

## Findings

| law | file:line | selector | detail |
|---|---|---|---|
| A1 | `site/a11y-landmark-motion-lab.css:139` | `.alm-nav-links a` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/a11y-landmark-motion-lab.css:139` | `.alm-nav-links a` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/a11y-landmark-motion-lab.css:279` | `.alm-tab` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/a11y-landmark-motion-lab.css:279` | `.alm-tab` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/a11y-landmark-motion-lab.css:426` | `.alm-btn` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/a11y-landmark-motion-lab.css:523` | `.alm-chip` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/a11y-landmark-motion-lab.css:523` | `.alm-chip` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-safety-lab.css:124` | `.asl-nav a` | transition animates paint property background-color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-safety-lab.css:124` | `.asl-nav a` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-safety-lab.css:235` | `.asl-tab` | transition animates paint property background-color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-safety-lab.css:235` | `.asl-tab` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-safety-lab.css:235` | `.asl-tab` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-safety-lab.css:381` | `.asl-btn` | transition animates paint property background-color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-safety-lab.css:381` | `.asl-btn` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-safety-lab.css:470` | `.asl-chip` | transition animates paint property background-color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-safety-lab.css:470` | `.asl-chip` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-safety-lab.css:470` | `.asl-chip` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-trajectory-lab.css:124` | `.atl-nav a` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-trajectory-lab.css:124` | `.atl-nav a` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-trajectory-lab.css:252` | `.atl-tab` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-trajectory-lab.css:252` | `.atl-tab` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-trajectory-lab.css:389` | `.atl-btn` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-trajectory-lab.css:477` | `.atl-chip` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/agent-trajectory-lab.css:477` | `.atl-chip` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/asset-budget-citation-lab.css:133` | `.abc-nav-links a` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/asset-budget-citation-lab.css:133` | `.abc-nav-links a` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/asset-budget-citation-lab.css:271` | `.abc-tab` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/asset-budget-citation-lab.css:271` | `.abc-tab` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/asset-budget-citation-lab.css:432` | `.abc-btn` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/asset-budget-citation-lab.css:512` | `.abc-chip` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/asset-budget-citation-lab.css:512` | `.abc-chip` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-playgrounds.css:124` | `.bp-nav a` | transition animates paint property background-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-playgrounds.css:124` | `.bp-nav a` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-playgrounds.css:235` | `.bp-tab` | transition animates paint property background-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-playgrounds.css:235` | `.bp-tab` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-playgrounds.css:235` | `.bp-tab` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-playgrounds.css:381` | `.bp-btn` | transition animates paint property background-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-playgrounds.css:381` | `.bp-btn` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-playgrounds.css:466` | `.bp-chip` | transition animates paint property background-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-playgrounds.css:466` | `.bp-chip` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-playgrounds.css:466` | `.bp-chip` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-promptdiff-telemetry-lab.css:137` | `.bpt-nav-links a` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-promptdiff-telemetry-lab.css:137` | `.bpt-nav-links a` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-promptdiff-telemetry-lab.css:285` | `.bpt-tab` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-promptdiff-telemetry-lab.css:285` | `.bpt-tab` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-promptdiff-telemetry-lab.css:427` | `.bpt-btn` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-promptdiff-telemetry-lab.css:479` | `.bpt-chip` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-promptdiff-telemetry-lab.css:479` | `.bpt-chip` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-repro-oss-lab.css:134` | `.bro-nav-links a` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-repro-oss-lab.css:134` | `.bro-nav-links a` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-repro-oss-lab.css:279` | `.bro-tab` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-repro-oss-lab.css:279` | `.bro-tab` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-repro-oss-lab.css:423` | `.bro-btn` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-repro-oss-lab.css:477` | `.bro-chip` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-repro-oss-lab.css:477` | `.bro-chip` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-seed-delta-h3-lra-pacing-lab.css:138` | `.bsd-nav-links a` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-seed-delta-h3-lra-pacing-lab.css:138` | `.bsd-nav-links a` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-seed-delta-h3-lra-pacing-lab.css:288` | `.bsd-tab` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-seed-delta-h3-lra-pacing-lab.css:288` | `.bsd-tab` | transition animates paint property color: layout is skipped, pixels repaint every frame |
| A1 | `site/benchmark-seed-delta-h3-lra-pacing-lab.css:437` | `.bsd-btn` | transition animates paint property border-color: layout is skipped, pixels repaint every frame |

... 509 more findings (totals unchanged).
