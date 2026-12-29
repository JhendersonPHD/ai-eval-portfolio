# Typography modular-scale + line-height audit

schema `l3-portfolio/css-typography-scale-lineheight/v1` v1.0.0 — font-size ladders fitted to a modular ratio per theme; leading graded against the SC 1.4.12 1.5 floor; clamp() floors and vw-only sizes graded against SC 1.4.4 user-resize.

**2870 errors / 0 advisories** (of 2870); 230 files, 4684 type rules, 5549 sizes + 1897 leadings graded.

- ladder **dark**: ratio 1.2 over 26 steps, 24 off-grid; sizes [9.5, 10.0, 10.5, 11.0, 11.5, 12.0, 12.5, 13.0, 13.5, 13.9, 14.0, 14.5]
- ladder **default**: ratio 1.2 over 7 steps, 6 off-grid; sizes [11.0, 11.5, 12.0, 12.5, 13.0, 14.0, 20.0]
- ladder **light**: ratio 1.2 over 26 steps, 24 off-grid; sizes [9.5, 10.0, 10.5, 11.0, 11.5, 12.0, 12.5, 13.0, 13.5, 13.9, 14.0, 14.5]
- ladder **media-light**: ratio 1.125 over 9 steps, 5 off-grid; sizes [11.0, 11.5, 12.0, 12.5, 13.0, 14.0, 15.0, 16.0, 20.0]

Law mix: {"T1": 1355, "T2": 1452, "T4": 63}.

Counted not convicted: 0 calc(), 76 unparsed sizes, 0 unresolved var(), 8 leadings without an own font-size, 0 explicit normal.

| law | SC | sev | file:line | theme | where | value | detail |
|---|---|---|---|---|---|---|---|
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 9.9px -> 10.1px | `1.020` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 11.5px -> 11.8px | `1.026` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 11.8px -> 12.2px | `1.034` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 12.2px -> 12.3px | `1.008` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 12.3px -> 12.5px | `1.016` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 12.5px -> 12.8px | `1.024` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 12.8px -> 13.1px | `1.023` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 13.4px -> 13.6px | `1.015` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 13.8px -> 14.0px | `1.014` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 14.0px -> 14.1px | `1.007` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 14.1px -> 14.4px | `1.021` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 16.0px -> 16.6px | `1.038` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 19.2px -> 20.0px | `1.042` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 22.1px -> 23.2px | `1.050` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `a11y-landmark-motion-lab.css:0` | default | ladder 23.2px -> 28.0px | `1.207` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 11.5px -> 11.7px | `1.017` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 11.7px -> 11.8px | `1.009` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 12.2px -> 12.5px | `1.025` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 12.5px -> 12.6px | `1.008` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 12.6px -> 12.8px | `1.016` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 12.8px -> 13.1px | `1.023` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 13.1px -> 13.3px | `1.015` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 13.8px -> 14.1px | `1.022` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 14.1px -> 14.4px | `1.021` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 14.4px -> 14.6px | `1.014` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 14.6px -> 15.0px | `1.027` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 15.0px -> 16.0px | `1.067` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 19.8px -> 20.0px | `1.010` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-safety-lab.css:0` | default | ladder 20.0px -> 28.0px | `1.400` | step off fitted ratio 1.200 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 7.0px -> 7.2px | `1.029` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 7.2px -> 7.4px | `1.028` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 7.4px -> 7.8px | `1.054` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 7.8px -> 8.0px | `1.026` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 8.0px -> 8.2px | `1.025` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 8.2px -> 8.3px | `1.012` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 8.7px -> 8.8px | `1.011` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 8.8px -> 9.0px | `1.023` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 9.8px -> 9.9px | `1.010` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 10.0px -> 10.5px | `1.050` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 11.8px -> 12.0px | `1.017` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-trajectory-lab.css:0` | default | ladder 16.0px -> 16.5px | `1.031` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-zombie-trace-walkthrough.html:0` | default | ladder 12.8px -> 13.1px | `1.023` | step off fitted ratio 1.104 (tol 0.06) |
| T1 | scale | error | `agent-zombie-trace-walkthrough.html:0` | default | ladder 13.1px -> 13.6px | `1.038` | step off fitted ratio 1.104 (tol 0.06) |
| T1 | scale | error | `agent-zombie-trace-walkthrough.html:0` | default | ladder 20.0px -> 24.0px | `1.200` | step off fitted ratio 1.104 (tol 0.06) |
| T1 | scale | error | `agent-zombie-trace-waterfall-demo.html:0` | default | ladder 12.0px -> 12.5px | `1.042` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-zombie-trace-waterfall-demo.html:0` | default | ladder 12.5px -> 13.0px | `1.040` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `agent-zombie-trace-waterfall-demo.html:0` | default | ladder 16.0px -> 20.0px | `1.250` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `architecture-map.html:0` | default | ladder 11.5px -> 12.0px | `1.043` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `architecture-map.html:0` | default | ladder 12.0px -> 12.5px | `1.042` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `architecture-map.html:0` | default | ladder 12.5px -> 13.0px | `1.040` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `architecture-map.html:0` | default | ladder 17.0px -> 18.0px | `1.059` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `architecture-map.html:0` | default | ladder 18.0px -> 19.0px | `1.056` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `architecture-map.html:0` | default | ladder 19.0px -> 24.0px | `1.263` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 9.6px -> 10.0px | `1.042` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 10.0px -> 10.4px | `1.040` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 11.1px -> 11.5px | `1.036` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 11.5px -> 11.8px | `1.026` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 11.8px -> 12.0px | `1.017` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 12.2px -> 12.5px | `1.025` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 12.5px -> 12.6px | `1.008` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 12.6px -> 12.8px | `1.016` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 12.8px -> 13.1px | `1.023` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 13.1px -> 13.3px | `1.015` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 13.8px -> 14.1px | `1.022` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 14.1px -> 14.4px | `1.021` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 14.7px -> 14.9px | `1.014` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 16.0px -> 16.8px | `1.050` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `asset-budget-citation-lab.css:0` | default | ladder 20.7px -> 21.6px | `1.043` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit-sample-deliverable.html:0` | default | ladder 10.5px -> 11.0px | `1.048` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit-sample-deliverable.html:0` | default | ladder 11.0px -> 11.5px | `1.045` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit-sample-deliverable.html:0` | default | ladder 11.5px -> 12.0px | `1.043` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit-sample-deliverable.html:0` | default | ladder 12.0px -> 12.5px | `1.042` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit-sample-deliverable.html:0` | default | ladder 12.5px -> 13.0px | `1.040` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit-sample-deliverable.html:0` | default | ladder 13.0px -> 13.5px | `1.038` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit-sample-deliverable.html:0` | default | ladder 13.5px -> 14.0px | `1.037` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit-sample-deliverable.html:0` | default | ladder 15.0px -> 15.5px | `1.033` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit-sample-deliverable.html:0` | default | ladder 15.5px -> 16.0px | `1.032` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit-sample-deliverable.html:0` | default | ladder 20.0px -> 21.0px | `1.050` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 11.5px -> 11.7px | `1.017` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 11.7px -> 12.0px | `1.026` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 12.2px -> 12.5px | `1.025` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 12.5px -> 12.8px | `1.024` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 12.8px -> 13.1px | `1.023` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 13.1px -> 13.3px | `1.015` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 13.6px -> 14.1px | `1.037` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 14.1px -> 14.4px | `1.021` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 14.7px -> 15.2px | `1.034` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 15.2px -> 16.0px | `1.053` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 16.0px -> 16.8px | `1.050` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-scope-estimator.html:0` | default | ladder 16.8px -> 26.4px | `1.571` | step off fitted ratio 1.250 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 10.5px -> 11.0px | `1.048` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 11.0px -> 11.5px | `1.045` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 11.5px -> 12.0px | `1.043` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 12.0px -> 12.5px | `1.042` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 12.5px -> 13.0px | `1.040` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 13.0px -> 13.5px | `1.038` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 13.5px -> 14.0px | `1.037` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 14.0px -> 14.5px | `1.036` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 14.5px -> 15.0px | `1.034` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 15.0px -> 15.5px | `1.033` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 15.5px -> 16.0px | `1.032` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sow.html:0` | default | ladder 16.0px -> 26.0px | `1.625` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sprint.html:0` | default | ladder 10.5px -> 11.0px | `1.048` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sprint.html:0` | default | ladder 11.0px -> 12.0px | `1.091` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sprint.html:0` | default | ladder 12.0px -> 12.5px | `1.042` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sprint.html:0` | default | ladder 12.5px -> 13.5px | `1.080` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sprint.html:0` | default | ladder 13.5px -> 14.0px | `1.037` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sprint.html:0` | default | ladder 14.0px -> 16.0px | `1.143` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sprint.html:0` | default | ladder 16.0px -> 18.0px | `1.125` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sprint.html:0` | default | ladder 18.0px -> 19.0px | `1.056` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sprint.html:0` | default | ladder 19.0px -> 20.0px | `1.053` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit-sprint.html:0` | default | ladder 20.0px -> 34.0px | `1.700` | step off fitted ratio 1.333 (tol 0.06) |
| T1 | scale | error | `audit.html:0` | default | ladder 11.0px -> 11.5px | `1.045` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit.html:0` | default | ladder 11.5px -> 12.0px | `1.043` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit.html:0` | default | ladder 12.0px -> 12.5px | `1.042` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit.html:0` | default | ladder 12.5px -> 13.0px | `1.040` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit.html:0` | default | ladder 13.0px -> 13.5px | `1.038` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit.html:0` | default | ladder 13.5px -> 14.0px | `1.037` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit.html:0` | default | ladder 14.0px -> 14.5px | `1.036` | step off fitted ratio 1.125 (tol 0.06) |
| T1 | scale | error | `audit.html:0` | default | ladder 17.0px -> 17.5px | `1.029` | step off fitted ratio 1.125 (tol 0.06) |
