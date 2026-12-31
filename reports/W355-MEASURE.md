# Typography measure audit (W355)

schema `l3-portfolio/typography-measure-audit/v1` · max-ch 80 · min-ch 45 · ch-ratio 0.5 · root-px 16

## Totals

errors 33 · advisories 331 · by law {"A1": 28, "A2": 89, "A3": 149, "A6": 65, "E1": 33}

## Census

```json
{
  "candidate_rules": 377,
  "cap_units": {
    "ch": 134,
    "em": 0,
    "px": 94,
    "rem": 0
  },
  "distinct_capped_selectors": 228,
  "files": 83,
  "max_width_decls": 882,
  "non_candidate_width_rules": 505,
  "para_selectors_typed": 194,
  "para_width_caps": 132,
  "root_px_source": "default",
  "rules": 11167,
  "unresolved": 149
}
```

## Findings

| law | file:line | selector | value | measure (ch) |
|---|---|---|---|---|
| A2 | site/a11y-landmark-motion-lab.css:115 | `.alm-wrap` | `1240px` | 155.0 |
| A6 | site/a11y-landmark-motion-lab.css:115 | `.alm-wrap` | `1240px` | 155.0 |
| E1 | site/a11y-landmark-motion-lab.css:211 | `.alm-lede` | `82ch` | 82.0 |
| A3 | site/a11y-landmark-motion-lab.css:677 | `.alm-chart-wrap` | `100%` | — |
| A3 | site/a11y-landmark-motion-lab.css:687 | `.alm-chart-wrap svg` | `100%` | — |
| A3 | site/a11y-landmark-motion-lab.css:820 | `.alm-table-wrap` | `100%` | — |
| A3 | site/a11y-landmark-motion-lab.css:1055 | `.alm-wrap` | `none` | — |
| A2 | site/agent-safety-lab.css:97 | `.asl-wrap` | `1240px` | 155.0 |
| A6 | site/agent-safety-lab.css:97 | `.asl-wrap` | `1240px` | 155.0 |
| A3 | site/agent-safety-lab.css:603 | `.asl-chart-wrap svg` | `100%` | — |
| A2 | site/agent-trajectory-lab.css:97 | `.atl-wrap` | `1240px` | 155.0 |
| A6 | site/agent-trajectory-lab.css:97 | `.atl-wrap` | `1240px` | 155.0 |
| A3 | site/agent-trajectory-lab.css:612 | `.atl-chart-wrap svg` | `100%` | — |
| A3 | site/agent-trajectory-lab.css:899 | `.atl-wrap` | `none` | — |
| A3 | site/agent-trajectory-lab.css:1018 | `.atl-chart-wrap svg` | `100%` | — |
| A2 | site/asset-budget-citation-lab.css:109 | `.abc-wrap` | `1240px` | 155.0 |
| A6 | site/asset-budget-citation-lab.css:109 | `.abc-wrap` | `1240px` | 155.0 |
| E1 | site/asset-budget-citation-lab.css:207 | `.abc-lede` | `82ch` | 82.0 |
| A3 | site/asset-budget-citation-lab.css:669 | `.abc-chart-wrap` | `100%` | — |
| A3 | site/asset-budget-citation-lab.css:1035 | `.abc-wrap` | `100%` | — |
| A2 | site/benchmark-playgrounds.css:97 | `.bp-wrap` | `1240px` | 155.0 |
| A6 | site/benchmark-playgrounds.css:97 | `.bp-wrap` | `1240px` | 155.0 |
| A3 | site/benchmark-playgrounds.css:608 | `.bp-chart-wrap svg` | `100%` | — |
| A2 | site/benchmark-promptdiff-telemetry-lab.css:112 | `.bpt-wrap` | `1240px` | 155.0 |
| A6 | site/benchmark-promptdiff-telemetry-lab.css:112 | `.bpt-wrap` | `1240px` | 155.0 |
| E1 | site/benchmark-promptdiff-telemetry-lab.css:203 | `.bpt-lede` | `92ch` | 92.0 |
| A3 | site/benchmark-promptdiff-telemetry-lab.css:758 | `.bpt-table-wrap` | `100%` | — |
| A3 | site/benchmark-promptdiff-telemetry-lab.css:962 | `.bpt-wrap` | `none` | — |
| A2 | site/benchmark-repro-oss-lab.css:109 | `.bro-wrap` | `1240px` | 155.0 |
| A6 | site/benchmark-repro-oss-lab.css:109 | `.bro-wrap` | `1240px` | 155.0 |
| E1 | site/benchmark-repro-oss-lab.css:200 | `.bro-lede` | `84ch` | 84.0 |
| A3 | site/benchmark-repro-oss-lab.css:926 | `.bro-wrap` | `none` | — |
| A2 | site/benchmark-seed-delta-h3-lra-pacing-lab.css:113 | `.bsd-wrap` | `1240px` | 155.0 |
| A6 | site/benchmark-seed-delta-h3-lra-pacing-lab.css:113 | `.bsd-wrap` | `1240px` | 155.0 |
| E1 | site/benchmark-seed-delta-h3-lra-pacing-lab.css:204 | `.bsd-lede` | `96ch` | 96.0 |
| A3 | site/benchmark-seed-delta-h3-lra-pacing-lab.css:805 | `.bsd-table-wrap` | `100%` | — |
| A3 | site/benchmark-seed-delta-h3-lra-pacing-lab.css:1004 | `.bsd-wrap` | `none` | — |
| A2 | site/calibration-pareto-lab.css:103 | `.cpl-wrap` | `1240px` | 155.0 |
| A6 | site/calibration-pareto-lab.css:103 | `.cpl-wrap` | `1240px` | 155.0 |
| A3 | site/calibration-pareto-lab.css:632 | `.cpl-chart-wrap svg` | `100%` | — |

… 324 more (totals unchanged)

## Laws

- **E1** measure_over_ceiling — resolved characters-per-line exceeds --max-ch (SC 1.4.8: 80)
- **E2** measure_under_floor — paragraph-level prose narrower than --min-ch
- **E3** measure_scope_inversion — a narrower @media scope widens the measure
- **A1** measure_under_floor_soft — hint-only container narrower than --min-ch
- **A2** measure_px_locked — px cap does not track a rem/em/inherited font-size
- **A3** measure_unresolved — width in %/vw/calc()/clamp()/unresolvable var(); no claim
- **A4** no_measure_cap — prose typed with no ch/em width cap anywhere in scope
- **A5** measure_jump — base vs @media scope differ by more than --jump-ch
- **A6** measure_over_ceiling_soft — hint-only container (a page/grid wrapper, not a paragraph selector) wider than --max-ch; prose inside may be capped further

## Sources

- https://www.w3.org/WAI/WCAG22/Understanding/visual-presentation.html
- https://www.uxpin.com/studio/blog/optimal-line-length-for-readability/
- https://anticode.dev/designs/line-length-for-web
- https://meyerweb.com/eric/thoughts/2018/06/28/what-is-the-css-ch-unit/
- https://developer.mozilla.org/en-US/docs/Web/CSS/length#ch
