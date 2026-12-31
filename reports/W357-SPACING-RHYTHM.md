# spacing rhythm stack audit — l3-portfolio/spacing-rhythm-stack/v1

- unit: 8.0px | root: 16.0px | base font: 16.0px | tol: 1.0px
- files 83 | rules 11167 | text rules 505 | on-unit stacks 6 | off-unit 422 | unresolved 3
- errors 500 | advisories 179 | max drift per 10 stacked instances 40.0px (site/videos-hub.css:616 .vh-icon-btn)

| law | where | stack px | residual | drift/10 | detail |
| --- | --- | --- | --- | --- | --- |
| R4 | site/a11y-landmark-motion-lab.css:1036 html,
  body | 16.192 | 0.192 | 1.92 | line-height misses the unit grid by under --tol-px |
| A2 | site/a11y-landmark-motion-lab.css:203 .alm-hero h1 |  |  |  | leading normalized against --base-font-px |
| R1 | site/a11y-landmark-motion-lab.css:203 .alm-hero h1 | 18.4 | 2.4 | 24.0 | line-height does not land on the base unit |
| R1 | site/a11y-landmark-motion-lab.css:316 .alm-tab-title | 18.400000000000002 | 2.4 | 24.0 | line-height does not land on the base unit |
| R1 | site/a11y-landmark-motion-lab.css:348 .alm-panel-head h2 | 27.599999999999998 | 3.6 | 36.0 | line-height does not land on the base unit |
| R1 | site/a11y-landmark-motion-lab.css:894 .alm-repro pre | 18.72 | 2.72 | 27.2 | line-height does not land on the base unit |
| R3 | site/a11y-landmark-motion-lab.css:894 .alm-repro pre | 42.72 | 2.72 | 27.2 | composed block stack misses the unit grid |
| A2 | site/agent-safety-lab.css:176 .asl-hero h1 |  |  |  | leading normalized against --base-font-px |
| R1 | site/agent-safety-lab.css:176 .asl-hero h1 | 17.92 | 1.92 | 19.2 | line-height does not land on the base unit |
| R1 | site/agent-safety-lab.css:184 .asl-lede | 25.28 | 1.28 | 12.8 | line-height does not land on the base unit |
| R4 | site/agent-safety-lab.css:209 .asl-stat strong | 23.808 | -0.192 | 1.92 | line-height misses the unit grid by under --tol-px |
| R1 | site/agent-safety-lab.css:273 .asl-tab-title | 18.2 | 2.2 | 22.0 | line-height does not land on the base unit |
| A2 | site/agent-safety-lab.css:308 .asl-panel-head h2 |  |  |  | leading normalized against --base-font-px |
| R1 | site/agent-safety-lab.css:308 .asl-panel-head h2 | 19.2 | 3.2 | 32.0 | line-height does not land on the base unit |
| R1 | site/agent-safety-lab.css:455 .asl-sub | 19.72 | 3.72 | 37.2 | line-height does not land on the base unit |

_… 664 more_

Sources: https://scalecomposer.com/learn/spacing/baseline-grid-vs-8pt-grid/ · https://scalecomposer.com/learn/type-scale/line-height-baseline-grid/ · https://uiuxatlas.com/lessons/visual-design/spacing-rhythm-and-the-8pt-grid/ · https://www.w3.org/TR/css-values-4/
