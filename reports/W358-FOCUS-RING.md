# focus ring contrast audit — l3-portfolio/focus-ring-contrast/v1

- min width 2.0px | min ratio 3.0:1 | min alpha 0.5 | root 16.0px
- files 83 | rules 11167 | focus rules 188 | with outline 114 | suppressed 2 (replaced 2) | box-shadow rings 0
- widths measured 111 | contrasts measured 54 | unresolved 58
- errors 0 | advisories 247

| law | where | paint | px / ratio | detail |
| --- | --- | --- | --- | --- |
| A2 | site/a11y-landmark-motion-lab.css:108 .alm-skip:focus,
.alm-skip:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |
| A6 | site/a11y-landmark-motion-lab.css:61 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A2 | site/a11y-landmark-motion-lab.css:698 .alm-svg-click:hover rect.alm-bar-hit,
.alm-svg-click:focus-visible rect.alm-bar-hit |  |  | focus rule declares no outline; the UA default indicator remains |
| A6 | site/agent-safety-lab.css:61 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A2 | site/agent-safety-lab.css:92 .asl-skip:focus,
.asl-skip:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |
| A6 | site/agent-trajectory-lab.css:61 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A2 | site/agent-trajectory-lab.css:623 .atl-svg-btn:focus-visible rect,
.atl-svg-btn:hover rect |  |  | focus rule declares no outline; the UA default indicator remains |
| A2 | site/agent-trajectory-lab.css:92 .atl-skip:focus,
.atl-skip:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |
| A2 | site/asset-budget-citation-lab.css:102 .abc-skip:focus,
.abc-skip:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |
| A6 | site/asset-budget-citation-lab.css:67 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A6 | site/asset-budget-citation-lab.css:693 .abc-svg-hit:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A2 | site/azt-card.css:53 .azt-btn:hover, .azt-btn:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |
| A6 | site/benchmark-playgrounds.css:61 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A6 | site/benchmark-playgrounds.css:811 .bp-treemap-cell:hover,
.bp-treemap-cell:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A6 | site/benchmark-playgrounds.css:821 .bp-point-btn:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A2 | site/benchmark-playgrounds.css:92 .bp-skip:focus,
.bp-skip:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |
| A2 | site/benchmark-promptdiff-telemetry-lab.css:105 .bpt-skip:focus,
.bpt-skip:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |
| A1 | site/benchmark-promptdiff-telemetry-lab.css:69 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible | var(--bpt-cy) |  | ring colour is not measurable; no contrast claim |
| A6 | site/benchmark-promptdiff-telemetry-lab.css:69 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A2 | site/benchmark-repro-oss-lab.css:102 .bro-skip:focus,
.bro-skip:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |
| A6 | site/benchmark-repro-oss-lab.css:67 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A2 | site/benchmark-seed-delta-h3-lra-pacing-lab.css:106 .bsd-skip:focus,
.bsd-skip:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |
| A1 | site/benchmark-seed-delta-h3-lra-pacing-lab.css:70 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible | var(--bsd-cy) |  | ring colour is not measurable; no contrast claim |
| A6 | site/benchmark-seed-delta-h3-lra-pacing-lab.css:70 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A6 | site/calibration-pareto-lab.css:62 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A6 | site/calibration-pareto-lab.css:642 .cpl-chart-wrap .cpl-pt-hit:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A2 | site/calibration-pareto-lab.css:96 .cpl-skip:focus,
.cpl-skip:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |
| A2 | site/calibration-pareto-safety-eval-lab.css:104 .cps-skip:focus,
.cps-skip:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |
| A6 | site/calibration-pareto-safety-eval-lab.css:68 a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex]:focus-visible |  |  | this stylesheet declares no resolvable html/body background; contrast graded against --canvas |
| A2 | site/canonical-csp-keyboard-lab.css:101 .cck-skip:focus,
.cck-skip:focus-visible |  |  | focus rule declares no outline; the UA default indicator remains |

_… 217 more_

Sources: https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance · https://www.w3.org/WAI/WCAG21/Understanding/focus-visible.html · https://www.w3.org/WAI/WCAG21/Techniques/failures/F78 · https://www.w3.org/TR/css-ui-4/
