# CSS contrast token pairs — WCAG 2.1

File: `site/a11y-landmark-motion-lab.css`
Backdrop token: `--alm-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 11 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--alm-fg)` | `radial-gradient(960px 440px at 10% -4%, rgba(58, 214, 242, 0` | 17.73:1 | pass |
| `.alm-skip` | `var(--alm-bg)` | `var(--alm-cy)` | 11.46:1 | pass |
| `.alm-nav-links a:hover` | `var(--alm-fg)` | `var(--alm-panel-2)` | 15.55:1 | pass |
| `.alm-nav-links a[aria-current="page"]` | `var(--alm-cy)` | `var(--alm-cy-soft)` | 9.07:1 | pass |
| `.alm-offline-pill` | `var(--alm-em)` | `var(--alm-em-soft)` | 9.30:1 | pass |
| `.alm-lede code` | `var(--alm-em)` | `var(--alm-panel-2)` | 10.34:1 | pass |
| `.alm-tab` | `var(--alm-fg-2)` | `var(--alm-panel-2)` | 11.01:1 | pass |
| `.alm-tab:hover` | `var(--alm-fg)` | `var(--alm-panel-3)` | 14.39:1 | pass |
| `.alm-badge--audit` | `var(--alm-em)` | `var(--alm-em-soft)` | 9.30:1 | pass |
| `.alm-badge--synth` | `var(--alm-pu)` | `var(--alm-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.alm-badge--sample` | `var(--alm-cy)` | `var(--alm-cy-soft)` | 9.07:1 | pass |
| `.alm-badge--warn` | `var(--alm-am)` | `var(--alm-am-soft)` | 9.04:1 | pass |
| `.alm-badge--err` | `var(--alm-rd)` | `var(--alm-rd-soft)` | 7.11:1 | pass |
| `.alm-btn` | `var(--alm-fg)` | `var(--alm-panel-2)` | 15.55:1 | pass |
| `.alm-btn--primary` | `var(--alm-cy)` | `var(--alm-cy-soft)` | 9.07:1 | pass |
| `.alm-honesty-banner` | `var(--alm-fg-2)` | `var(--alm-pu-soft)` | 10.39:1 | pass |
| `.alm-chip` | `var(--alm-fg-2)` | `var(--alm-panel-3)` | 10.19:1 | pass |
| `.alm-chip[aria-pressed="true"]` | `var(--alm-em)` | `var(--alm-em-soft)` | 9.30:1 | pass |
| `.alm-input` | `var(--alm-fg)` | `var(--alm-bg)` | 17.73:1 | pass |
| `.alm-detail-box` | `var(--alm-fg-2)` | `var(--alm-panel-3)` | 10.19:1 | pass |
| `.alm-note-strip` | `var(--alm-fg-2)` | `var(--alm-am-soft)` | 9.94:1 | pass |
| `.alm-script-cmd` | `var(--alm-fg)` | `var(--alm-panel-2)` | 15.55:1 | pass |
| `.alm-table th` | `var(--alm-fg-3)` | `var(--alm-panel-3)` | 6.78:1 | F2_pair_below_aaa |
| `.alm-repro-head` | `var(--alm-fg-2)` | `var(--alm-panel-3)` | 10.19:1 | pass |
| `html,
  body` | `#111 !important` | `#fff !important` | 18.88:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 23

## Census (no ratio possible)

- `bg_unresolved:linear-gradient` x 1
- `bg_unresolved:transparent` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/agent-safety-lab.css`
Backdrop token: `--asl-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 21

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 11 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--asl-fg)` | `radial-gradient(960px 440px at 8% -6%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.asl-skip` | `var(--asl-bg)` | `var(--asl-cy)` | 11.46:1 | pass |
| `.asl-nav a:hover` | `var(--asl-fg)` | `var(--asl-panel-2)` | 15.55:1 | pass |
| `.asl-nav a[aria-current="page"]` | `var(--asl-cy)` | `var(--asl-cy-soft)` | 9.07:1 | pass |
| `.asl-offline-pill` | `var(--asl-em)` | `var(--asl-em-soft)` | 9.30:1 | pass |
| `.asl-tab` | `var(--asl-fg-2)` | `var(--asl-panel)` | 11.38:1 | pass |
| `.asl-tab:hover` | `var(--asl-fg)` | `var(--asl-panel-2)` | 15.55:1 | pass |
| `.asl-tab[aria-selected="true"]` | `var(--asl-fg)` | `var(--asl-cy-soft)` | 14.04:1 | pass |
| `.asl-badge--synthetic` | `var(--asl-am)` | `var(--asl-am-soft)` | 9.04:1 | pass |
| `.asl-badge--sample` | `var(--asl-cy)` | `var(--asl-cy-soft)` | 9.07:1 | pass |
| `.asl-badge--pass` | `var(--asl-em)` | `var(--asl-em-soft)` | 9.30:1 | pass |
| `.asl-badge--fail` | `var(--asl-rd)` | `var(--asl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.asl-badge--note` | `var(--asl-pu)` | `var(--asl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.asl-btn` | `var(--asl-fg)` | `var(--asl-panel-2)` | 15.55:1 | pass |
| `.asl-btn--primary` | `var(--asl-em)` | `var(--asl-em-soft)` | 9.30:1 | pass |
| `.asl-chip` | `var(--asl-fg-2)` | `var(--asl-panel)` | 11.38:1 | pass |
| `.asl-chip[aria-pressed="true"]` | `var(--asl-cy)` | `var(--asl-cy-soft)` | 9.07:1 | pass |
| `.asl-detail-box` | `var(--asl-fg-2)` | `var(--asl-panel)` | 11.38:1 | pass |
| `.asl-caveat` | `var(--asl-fg-2)` | `var(--asl-am-soft)` | 9.66:1 | pass |
| `.asl-repro pre` | `var(--asl-em)` | `var(--asl-panel)` | 11.02:1 | pass |
| `.asl-table thead th` | `var(--asl-fg-2)` | `var(--asl-panel-3)` | 10.01:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 19

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/agent-trajectory-lab.css`
Backdrop token: `--atl-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 27

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 3 |
| `F3_translucent_bg_measured` | 14 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--atl-fg)` | `radial-gradient(960px 440px at 8% -5%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.atl-skip` | `var(--atl-bg)` | `var(--atl-cy)` | 11.46:1 | pass |
| `.atl-nav a:hover` | `var(--atl-fg)` | `var(--atl-panel-2)` | 15.55:1 | pass |
| `.atl-nav a[aria-current="page"]` | `var(--atl-cy)` | `var(--atl-cy-soft)` | 9.07:1 | pass |
| `.atl-offline-pill` | `var(--atl-em)` | `var(--atl-em-soft)` | 9.30:1 | pass |
| `.atl-tab` | `var(--atl-fg-2)` | `var(--atl-panel)` | 11.38:1 | pass |
| `.atl-tab:hover` | `var(--atl-fg)` | `var(--atl-panel-2)` | 15.55:1 | pass |
| `.atl-tab[aria-selected="true"]` | `var(--atl-fg)` | `linear-gradient(155deg, var(--atl-cy-soft), rgba(19, 26, 37,` | 14.04:1 | pass |
| `.atl-badge--synthetic` | `var(--atl-am)` | `var(--atl-am-soft)` | 9.04:1 | pass |
| `.atl-badge--sample` | `var(--atl-cy)` | `var(--atl-cy-soft)` | 9.07:1 | pass |
| `.atl-badge--pass` | `var(--atl-em)` | `var(--atl-em-soft)` | 9.30:1 | pass |
| `.atl-badge--fail` | `var(--atl-rd)` | `var(--atl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.atl-btn` | `var(--atl-fg)` | `var(--atl-panel-2)` | 15.55:1 | pass |
| `.atl-btn--primary` | `var(--atl-cy)` | `var(--atl-cy-soft)` | 9.07:1 | pass |
| `.atl-chip` | `var(--atl-fg-2)` | `var(--atl-panel-3)` | 10.01:1 | pass |
| `.atl-chip[aria-pressed="true"]` | `var(--atl-cy)` | `var(--atl-cy-soft)` | 9.07:1 | pass |
| `.atl-chip--em[aria-pressed="true"]` | `var(--atl-em)` | `var(--atl-em-soft)` | 9.30:1 | pass |
| `.atl-chip--am[aria-pressed="true"]` | `var(--atl-am)` | `var(--atl-am-soft)` | 9.04:1 | pass |
| `.atl-chip--rd[aria-pressed="true"]` | `var(--atl-rd)` | `var(--atl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.atl-chip--pu[aria-pressed="true"]` | `var(--atl-pu)` | `var(--atl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.atl-detail-box` | `var(--atl-fg-2)` | `var(--atl-panel)` | 11.38:1 | pass |
| `.atl-caveat` | `var(--atl-fg-2)` | `var(--atl-am-soft)` | 9.66:1 | pass |
| `.atl-table th` | `var(--atl-fg)` | `var(--atl-panel-3)` | 14.56:1 | pass |
| `.atl-foot a:hover` | `var(--atl-cy)` | `var(--atl-panel)` | 10.70:1 | pass |
| `body` | `#000` | `#fff` | 21.00:1 | pass |
| `.atl-detail-box` | `#111` | `#fff` | 18.88:1 | pass |
| `.atl-badge` | `#000 !important` | `#f2f2f2 !important` | 18.76:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/asset-budget-citation-lab.css`
Backdrop token: `--abc-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 33

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 11 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--abc-fg)` | `radial-gradient(960px 440px at 10% -4%, rgba(58, 214, 242, 0` | 17.73:1 | pass |
| `.abc-skip` | `var(--abc-bg)` | `var(--abc-cy)` | 11.46:1 | pass |
| `.abc-nav-links a:hover` | `var(--abc-fg)` | `var(--abc-panel-2)` | 15.55:1 | pass |
| `.abc-nav-links a[aria-current="page"]` | `var(--abc-cy)` | `var(--abc-cy-soft)` | 9.07:1 | pass |
| `.abc-offline-pill` | `var(--abc-em)` | `var(--abc-em-soft)` | 9.30:1 | pass |
| `.abc-lede code` | `var(--abc-fg)` | `var(--abc-panel-2)` | 15.55:1 | pass |
| `.abc-tab` | `var(--abc-fg-2)` | `var(--abc-panel)` | 11.72:1 | pass |
| `.abc-tab:hover` | `var(--abc-fg)` | `var(--abc-panel-2)` | 15.55:1 | pass |
| `.abc-tab-hint code` | `var(--abc-fg-2)` | `var(--abc-panel-2)` | 11.01:1 | pass |
| `.abc-panel-head code` | `var(--abc-fg)` | `var(--abc-panel-2)` | 15.55:1 | pass |
| `.abc-badge` | `var(--abc-fg-2)` | `var(--abc-panel-2)` | 11.01:1 | pass |
| `.abc-badge--audit` | `var(--abc-em)` | `var(--abc-em-soft)` | 9.30:1 | pass |
| `.abc-badge--unpaired` | `var(--abc-pu)` | `var(--abc-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.abc-badge--warn` | `var(--abc-am)` | `var(--abc-am-soft)` | 9.04:1 | pass |
| `.abc-badge--info` | `var(--abc-cy)` | `var(--abc-cy-soft)` | 9.07:1 | pass |
| `.abc-btn` | `var(--abc-fg)` | `var(--abc-panel-2)` | 15.55:1 | pass |
| `.abc-btn--primary` | `var(--abc-cy)` | `var(--abc-cy-soft)` | 9.07:1 | pass |
| `.abc-chip` | `var(--abc-fg-2)` | `var(--abc-panel)` | 11.72:1 | pass |
| `.abc-chip:hover` | `var(--abc-fg)` | `var(--abc-panel-3)` | 14.39:1 | pass |
| `.abc-chip[aria-pressed="true"]` | `var(--abc-cy)` | `var(--abc-cy-soft)` | 9.07:1 | pass |
| `.abc-input` | `var(--abc-fg)` | `var(--abc-bg)` | 17.73:1 | pass |
| `.abc-sub code` | `var(--abc-fg)` | `var(--abc-panel)` | 16.56:1 | pass |
| `.abc-detail-box` | `var(--abc-fg-2)` | `var(--abc-panel)` | 11.72:1 | pass |
| `.abc-note-strip` | `var(--abc-fg)` | `var(--abc-em-soft)` | 13.99:1 | pass |
| `.abc-script-wave` | `var(--abc-cy)` | `var(--abc-cy-soft)` | 9.07:1 | pass |
| `.abc-script-cmd` | `var(--abc-fg-2)` | `var(--abc-bg)` | 12.55:1 | pass |
| `.abc-table th` | `var(--abc-fg)` | `var(--abc-panel-3)` | 14.39:1 | pass |
| `.abc-table td` | `var(--abc-fg-2)` | `var(--abc-bg)` | 12.55:1 | pass |
| `.abc-repro-head` | `var(--abc-fg-2)` | `var(--abc-panel-2)` | 11.01:1 | pass |
| `.owner-pending-tag` | `var(--abc-rd)` | `var(--abc-rd-soft)` | 7.11:1 | pass |
| `html,
  body` | `#0f172a !important` | `#fff !important` | 17.85:1 | pass |
| `.abc-lede code` | `#0f172a` | `#f1f5f9` | 16.30:1 | pass |
| `.abc-table th,
  .abc-table td` | `#0f172a` | `#fff` | 17.85:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 32

## Census (no ratio possible)

- `bg_unresolved:linear-gradient` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/azt-card.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 1

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.azt-btn` | `var(--bg)` | `var(--accent)` | 6.70:1 | F2_pair_below_aaa |

## Advisories (rc-neutral)

_None._

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/benchmark-playgrounds.css`
Backdrop token: `--bp-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 21

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 11 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--bp-fg)` | `radial-gradient(960px 440px at 10% -6%, rgba(58, 214, 242, 0` | 17.73:1 | pass |
| `.bp-skip` | `var(--bp-bg)` | `var(--bp-cy)` | 11.46:1 | pass |
| `.bp-nav a:hover` | `var(--bp-fg)` | `var(--bp-panel-2)` | 15.55:1 | pass |
| `.bp-nav a[aria-current="page"]` | `var(--bp-cy)` | `var(--bp-cy-soft)` | 9.07:1 | pass |
| `.bp-offline-pill` | `var(--bp-em)` | `var(--bp-em-soft)` | 9.30:1 | pass |
| `.bp-tab` | `var(--bp-fg-2)` | `var(--bp-panel)` | 11.38:1 | pass |
| `.bp-tab:hover` | `var(--bp-fg)` | `var(--bp-panel-2)` | 15.55:1 | pass |
| `.bp-tab[aria-selected="true"]` | `var(--bp-fg)` | `var(--bp-cy-soft)` | 14.04:1 | pass |
| `.bp-badge--synthetic` | `var(--bp-am)` | `var(--bp-am-soft)` | 9.04:1 | pass |
| `.bp-badge--sample` | `var(--bp-cy)` | `var(--bp-cy-soft)` | 9.07:1 | pass |
| `.bp-badge--pass` | `var(--bp-em)` | `var(--bp-em-soft)` | 9.30:1 | pass |
| `.bp-badge--fail` | `var(--bp-rd)` | `var(--bp-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.bp-badge--note` | `var(--bp-pu)` | `var(--bp-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.bp-btn` | `var(--bp-fg)` | `var(--bp-panel-2)` | 15.55:1 | pass |
| `.bp-btn--primary` | `var(--bp-em)` | `var(--bp-em-soft)` | 9.30:1 | pass |
| `.bp-chip` | `var(--bp-fg-2)` | `var(--bp-panel)` | 11.38:1 | pass |
| `.bp-chip[aria-pressed="true"]` | `var(--bp-cy)` | `var(--bp-cy-soft)` | 9.07:1 | pass |
| `.bp-detail-box` | `var(--bp-fg-2)` | `var(--bp-panel)` | 11.38:1 | pass |
| `.bp-caveat` | `var(--bp-fg-2)` | `var(--bp-am-soft)` | 9.66:1 | pass |
| `.bp-repro pre` | `var(--bp-em)` | `var(--bp-panel)` | 11.02:1 | pass |
| `.bp-table thead th` | `var(--bp-fg-2)` | `var(--bp-panel-3)` | 10.01:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 19

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/benchmark-promptdiff-telemetry-lab.css`
Backdrop token: `--bpt-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--bpt-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.bpt-skip` | `var(--bpt-bg)` | `var(--bpt-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.bpt-nav-links a:hover` | `var(--bpt-fg)` | `var(--bpt-panel-2)` | 16.19:1 | pass |
| `.bpt-nav-links a[aria-current="page"]` | `var(--bpt-fg)` | `var(--bpt-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.bpt-offline-pill` | `var(--bpt-em)` | `var(--bpt-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.bpt-lede code` | `var(--bpt-cy)` | `var(--bpt-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.bpt-provenance-note` | `var(--bpt-fg-2)` | `var(--bpt-panel)` | 14.03:1 | pass |
| `.bpt-tab` | `var(--bpt-fg-2)` | `var(--bpt-panel)` | 14.03:1 | pass |
| `.bpt-tab:hover` | `var(--bpt-fg)` | `var(--bpt-panel-2)` | 16.19:1 | pass |
| `.bpt-tab[aria-selected="true"]` | `var(--bpt-fg)` | `var(--bpt-panel-3)` | 14.39:1 | pass |
| `.bpt-badge` | `var(--bpt-fg)` | `var(--bpt-panel-2)` | 16.19:1 | pass |
| `.bpt-badge--ok` | `var(--bpt-em)` | `var(--bpt-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.bpt-badge--warn` | `var(--bpt-am)` | `var(--bpt-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.bpt-badge--cy` | `var(--bpt-cy)` | `var(--bpt-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.bpt-badge--pu` | `var(--bpt-pu)` | `var(--bpt-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.bpt-btn` | `var(--bpt-fg)` | `var(--bpt-panel-2)` | 16.19:1 | pass |
| `.bpt-btn--primary` | `var(--bpt-em)` | `var(--bpt-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.bpt-btn--primary:hover` | `var(--bpt-bg)` | `var(--bpt-em)` | 6.44:1 | F2_pair_below_aaa |
| `.bpt-chip` | `var(--bpt-fg-2)` | `var(--bpt-panel-2)` | 13.40:1 | pass |
| `.bpt-chip:hover` | `var(--bpt-fg)` | `var(--bpt-panel-3)` | 14.39:1 | pass |
| `.bpt-chip[aria-pressed="true"]` | `var(--bpt-fg)` | `var(--bpt-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.bpt-field input[type="search"]` | `var(--bpt-fg)` | `var(--bpt-bg)` | 17.74:1 | pass |
| `.bpt-cli-cmd` | `var(--bpt-fg-2)` | `var(--bpt-bg)` | 14.68:1 | pass |
| `.bpt-copy-btn` | `var(--bpt-fg)` | `var(--bpt-panel-3)` | 14.39:1 | pass |
| `.bpt-details summary` | `var(--bpt-fg)` | `var(--bpt-panel-3)` | 14.39:1 | pass |
| `.bpt-table th` | `var(--bpt-fg)` | `var(--bpt-panel-3)` | 14.39:1 | pass |
| `body` | `var(--bpt-fg)` | `var(--bpt-bg)` | 17.74:1 | pass |
| `.bpt-print-table th` | `var(--bpt-fg)` | `var(--bpt-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/benchmark-repro-oss-lab.css`
Backdrop token: `--bro-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 8 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--bro-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.bro-skip` | `var(--bro-bg)` | `var(--bro-cy)` | 11.46:1 | pass |
| `.bro-nav-links a:hover` | `var(--bro-fg)` | `var(--bro-panel-2)` | 15.55:1 | pass |
| `.bro-nav-links a[aria-current="page"]` | `var(--bro-em)` | `var(--bro-em-soft)` | 9.30:1 | pass |
| `.bro-offline-pill` | `var(--bro-em)` | `var(--bro-panel)` | 11.02:1 | pass |
| `.bro-lede code` | `var(--bro-cy)` | `var(--bro-panel-2)` | 10.05:1 | pass |
| `.bro-census-note` | `var(--bro-fg-3)` | `var(--bro-panel)` | 7.80:1 | pass |
| `.bro-tab` | `var(--bro-fg-2)` | `var(--bro-panel)` | 11.72:1 | pass |
| `.bro-tab:hover` | `var(--bro-fg)` | `var(--bro-panel-2)` | 15.55:1 | pass |
| `.bro-tab[aria-selected="true"]` | `var(--bro-fg)` | `linear-gradient(180deg, var(--bro-em-soft), var(--bro-panel-` | 13.99:1 | pass |
| `.bro-panel-head code` | `var(--bro-cy)` | `var(--bro-panel-2)` | 10.05:1 | pass |
| `.bro-badge--ok` | `var(--bro-em)` | `var(--bro-em-soft)` | 9.30:1 | pass |
| `.bro-badge--info` | `var(--bro-cy)` | `var(--bro-cy-soft)` | 9.07:1 | pass |
| `.bro-badge--warn` | `var(--bro-am)` | `var(--bro-am-soft)` | 9.04:1 | pass |
| `.bro-badge--pu` | `var(--bro-pu)` | `var(--bro-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.bro-btn` | `var(--bro-fg)` | `var(--bro-panel-2)` | 15.55:1 | pass |
| `.bro-btn--primary` | `var(--bro-em)` | `var(--bro-em-soft)` | 9.30:1 | pass |
| `.bro-chip` | `var(--bro-fg-2)` | `var(--bro-panel)` | 11.72:1 | pass |
| `.bro-chip[aria-pressed="true"]` | `var(--bro-cy)` | `var(--bro-cy-soft)` | 9.07:1 | pass |
| `.bro-field input[type="search"]` | `var(--bro-fg)` | `var(--bro-bg)` | 17.73:1 | pass |
| `.bro-cli-cmd` | `var(--bro-fg)` | `var(--bro-bg)` | 17.73:1 | pass |
| `.bro-cli-copy` | `var(--bro-fg)` | `var(--bro-panel-3)` | 14.39:1 | pass |
| `.bro-table th` | `var(--bro-fg)` | `var(--bro-panel-3)` | 14.39:1 | pass |
| `body` | `#111` | `#fff` | 18.88:1 | pass |
| `.bro-print-table th` | `#111` | `#eee` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/benchmark-seed-delta-h3-lra-pacing-lab.css`
Backdrop token: `--bsd-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 27

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 8 |
| `F2_pair_below_aaa` | 3 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--bsd-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.bsd-skip` | `var(--bsd-bg)` | `var(--bsd-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.bsd-nav-links a:hover` | `var(--bsd-fg)` | `var(--bsd-panel-2)` | 16.19:1 | pass |
| `.bsd-nav-links a[aria-current="page"]` | `var(--bsd-fg)` | `var(--bsd-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.bsd-offline-pill` | `var(--bsd-em)` | `var(--bsd-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.bsd-lede code` | `var(--bsd-cy)` | `var(--bsd-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.bsd-provenance-note` | `var(--bsd-fg-2)` | `var(--bsd-panel)` | 14.03:1 | pass |
| `.bsd-tab` | `var(--bsd-fg-2)` | `var(--bsd-panel)` | 14.03:1 | pass |
| `.bsd-tab:hover` | `var(--bsd-fg)` | `var(--bsd-panel-2)` | 16.19:1 | pass |
| `.bsd-tab[aria-selected="true"]` | `var(--bsd-fg)` | `var(--bsd-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.bsd-badge` | `var(--bsd-fg)` | `var(--bsd-panel-2)` | 16.19:1 | pass |
| `.bsd-badge-ok` | `var(--bsd-em)` | `var(--bsd-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.bsd-badge-cy` | `var(--bsd-cy)` | `var(--bsd-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.bsd-badge-am` | `var(--bsd-am)` | `var(--bsd-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.bsd-badge-pu` | `var(--bsd-pu)` | `var(--bsd-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.bsd-btn` | `var(--bsd-fg)` | `var(--bsd-panel-2)` | 16.19:1 | pass |
| `.bsd-btn-primary` | `var(--bsd-em)` | `var(--bsd-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.bsd-btn-primary:hover` | `var(--bsd-fg)` | `var(--bsd-panel-3)` | 14.39:1 | pass |
| `.bsd-chip` | `var(--bsd-fg-2)` | `var(--bsd-panel-3)` | 11.91:1 | pass |
| `.bsd-chip[aria-pressed="true"]` | `var(--bsd-fg)` | `var(--bsd-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.bsd-field input` | `var(--bsd-fg)` | `var(--bsd-bg)` | 17.74:1 | pass |
| `.bsd-cli-cmd` | `var(--bsd-fg)` | `var(--bsd-bg)` | 17.74:1 | pass |
| `.bsd-copy-btn` | `var(--bsd-fg)` | `var(--bsd-panel-3)` | 14.39:1 | pass |
| `.bsd-details summary` | `var(--bsd-fg)` | `var(--bsd-panel-3)` | 14.39:1 | pass |
| `.bsd-table th` | `var(--bsd-fg)` | `var(--bsd-panel-3)` | 14.39:1 | pass |
| `body` | `var(--bsd-fg)` | `var(--bsd-bg)` | 17.74:1 | pass |
| `.bsd-print-table th` | `var(--bsd-fg)` | `var(--bsd-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 16

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/calibration-pareto-lab.css`
Backdrop token: `--cpl-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 39

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 5 |
| `F3_translucent_bg_measured` | 15 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--cpl-fg)` | `radial-gradient(960px 440px at 8% -5%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.cpl-skip` | `var(--cpl-bg)` | `var(--cpl-cy)` | 11.46:1 | pass |
| `.cpl-nav-links a:hover` | `var(--cpl-fg)` | `var(--cpl-panel-2)` | 15.55:1 | pass |
| `.cpl-nav-links a[aria-current="page"]` | `var(--cpl-cy)` | `var(--cpl-cy-soft)` | 9.07:1 | pass |
| `.cpl-offline-pill` | `var(--cpl-fg-2)` | `var(--cpl-panel)` | 11.38:1 | pass |
| `.cpl-lede code` | `var(--cpl-fg)` | `var(--cpl-panel-2)` | 15.55:1 | pass |
| `.cpl-tab` | `var(--cpl-fg-2)` | `var(--cpl-panel)` | 11.38:1 | pass |
| `.cpl-tab:hover` | `var(--cpl-fg)` | `var(--cpl-panel-2)` | 15.55:1 | pass |
| `.cpl-tab[aria-selected="true"]` | `var(--cpl-fg)` | `linear-gradient(180deg, rgba(58, 214, 242, 0.14) 0%, var(--c` | 15.55:1 | pass |
| `.cpl-panel-head code` | `var(--cpl-fg)` | `var(--cpl-panel-2)` | 15.55:1 | pass |
| `.cpl-badge` | `var(--cpl-fg-2)` | `var(--cpl-panel-2)` | 10.69:1 | pass |
| `.cpl-badge--synthetic` | `var(--cpl-am)` | `var(--cpl-am-soft)` | 9.04:1 | pass |
| `.cpl-badge--audit` | `var(--cpl-pu)` | `var(--cpl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.cpl-badge--sample` | `var(--cpl-cy)` | `var(--cpl-cy-soft)` | 9.07:1 | pass |
| `.cpl-badge--pass` | `var(--cpl-em)` | `var(--cpl-em-soft)` | 9.30:1 | pass |
| `.cpl-badge--fail` | `var(--cpl-rd)` | `var(--cpl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.cpl-btn` | `var(--cpl-fg)` | `var(--cpl-panel-2)` | 15.55:1 | pass |
| `.cpl-btn:hover` | `var(--cpl-cy)` | `var(--cpl-panel-3)` | 9.41:1 | pass |
| `.cpl-btn--primary` | `var(--cpl-cy)` | `var(--cpl-cy-soft)` | 9.07:1 | pass |
| `.cpl-btn--primary:hover` | `var(--cpl-bg)` | `var(--cpl-cy)` | 11.46:1 | pass |
| `.cpl-chip` | `var(--cpl-fg-2)` | `var(--cpl-panel-2)` | 10.69:1 | pass |
| `.cpl-chip[aria-pressed="true"]` | `var(--cpl-cy)` | `var(--cpl-cy-soft)` | 9.07:1 | pass |
| `.cpl-chip--em[aria-pressed="true"]` | `var(--cpl-em)` | `var(--cpl-em-soft)` | 9.30:1 | pass |
| `.cpl-chip--am[aria-pressed="true"]` | `var(--cpl-am)` | `var(--cpl-am-soft)` | 9.04:1 | pass |
| `.cpl-chip--rd[aria-pressed="true"]` | `var(--cpl-rd)` | `var(--cpl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.cpl-sub code` | `var(--cpl-fg)` | `var(--cpl-panel-3)` | 14.56:1 | pass |
| `.cpl-note-banner` | `var(--cpl-fg)` | `var(--cpl-pu-soft)` | 14.68:1 | pass |
| `.cpl-detail-box` | `var(--cpl-fg-2)` | `var(--cpl-panel)` | 11.38:1 | pass |
| `.cpl-pack-prompt` | `var(--cpl-fg-2)` | `var(--cpl-bg)` | 12.19:1 | pass |
| `.cpl-status-pill--changed` | `var(--cpl-am)` | `var(--cpl-am-soft)` | 9.04:1 | pass |
| `.cpl-status-pill--added,
.cpl-status-pill--ok` | `var(--cpl-em)` | `var(--cpl-em-soft)` | 9.30:1 | pass |
| `.cpl-status-pill--removed,
.cpl-status-pill--breaking` | `var(--cpl-rd)` | `var(--cpl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.cpl-status-pill--unchanged` | `var(--cpl-fg-3)` | `var(--cpl-panel-3)` | 6.54:1 | F2_pair_below_aaa |
| `.cpl-table-details summary` | `var(--cpl-fg)` | `var(--cpl-panel-2)` | 15.55:1 | pass |
| `.cpl-table th` | `var(--cpl-fg)` | `var(--cpl-panel-3)` | 14.56:1 | pass |
| `.cpl-repro-head` | `var(--cpl-fg-2)` | `var(--cpl-panel-2)` | 10.69:1 | pass |
| `.cpl-foot a:hover` | `var(--cpl-cy)` | `var(--cpl-panel-2)` | 10.05:1 | pass |
| `html,
  body` | `#111` | `#fff` | 18.88:1 | pass |
| `.cpl-hero,
  .cpl-panel,
  .cpl-card,
  .cpl-chart-wrap,
  .cpl-kpi,
  .cpl-detail-box,
  .cpl-pack-card,
  .cpl-stat` | `#111` | `#fff` | 18.88:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 34

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/calibration-pareto-safety-eval-lab.css`
Backdrop token: `--cps-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 8 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--cps-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.cps-skip` | `var(--cps-bg)` | `var(--cps-cy)` | 11.46:1 | pass |
| `.cps-nav-links a:hover` | `var(--cps-fg)` | `var(--cps-panel-2)` | 15.55:1 | pass |
| `.cps-nav-links a[aria-current="page"]` | `var(--cps-em)` | `var(--cps-em-soft)` | 9.30:1 | pass |
| `.cps-offline-pill` | `var(--cps-em)` | `var(--cps-panel)` | 11.02:1 | pass |
| `.cps-lede code` | `var(--cps-cy)` | `var(--cps-panel-2)` | 10.05:1 | pass |
| `.cps-provenance-note` | `var(--cps-fg-3)` | `var(--cps-panel)` | 7.80:1 | pass |
| `.cps-tab` | `var(--cps-fg-2)` | `var(--cps-panel)` | 11.72:1 | pass |
| `.cps-tab:hover` | `var(--cps-fg)` | `var(--cps-panel-2)` | 15.55:1 | pass |
| `.cps-tab[aria-selected="true"]` | `var(--cps-fg)` | `linear-gradient(180deg, var(--cps-em-soft), var(--cps-panel-` | 13.99:1 | pass |
| `.cps-panel-head code` | `var(--cps-cy)` | `var(--cps-panel-2)` | 10.05:1 | pass |
| `.cps-badge--ok` | `var(--cps-em)` | `var(--cps-em-soft)` | 9.30:1 | pass |
| `.cps-badge--info` | `var(--cps-cy)` | `var(--cps-cy-soft)` | 9.07:1 | pass |
| `.cps-badge--warn` | `var(--cps-am)` | `var(--cps-am-soft)` | 9.04:1 | pass |
| `.cps-badge--pu` | `var(--cps-pu)` | `var(--cps-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.cps-btn` | `var(--cps-fg)` | `var(--cps-panel-2)` | 15.55:1 | pass |
| `.cps-btn--primary` | `var(--cps-em)` | `var(--cps-em-soft)` | 9.30:1 | pass |
| `.cps-chip` | `var(--cps-fg-2)` | `var(--cps-panel)` | 11.72:1 | pass |
| `.cps-chip[aria-pressed="true"]` | `var(--cps-cy)` | `var(--cps-cy-soft)` | 9.07:1 | pass |
| `.cps-field input[type="search"]` | `var(--cps-fg)` | `var(--cps-bg)` | 17.73:1 | pass |
| `.cps-cli-cmd` | `var(--cps-fg)` | `var(--cps-bg)` | 17.73:1 | pass |
| `.cps-cli-copy` | `var(--cps-fg)` | `var(--cps-panel-3)` | 14.39:1 | pass |
| `.cps-table th` | `var(--cps-fg)` | `var(--cps-panel-3)` | 14.39:1 | pass |
| `body` | `#111` | `#fff` | 18.88:1 | pass |
| `.cps-print-table th` | `#111` | `#eee` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/canonical-csp-keyboard-lab.css`
Backdrop token: `--cck-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 9 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--cck-fg)` | `radial-gradient(960px 440px at 10% -4%, rgba(58, 214, 242, 0` | 17.73:1 | pass |
| `.cck-skip` | `var(--cck-bg)` | `var(--cck-cy)` | 11.46:1 | pass |
| `.cck-nav-links a:hover` | `var(--cck-fg)` | `var(--cck-panel-2)` | 15.55:1 | pass |
| `.cck-nav-links a[aria-current="page"]` | `var(--cck-cy)` | `var(--cck-cy-soft)` | 9.07:1 | pass |
| `.cck-offline-pill` | `var(--cck-em)` | `var(--cck-em-soft)` | 9.30:1 | pass |
| `.cck-lede code` | `var(--cck-cy)` | `var(--cck-panel-2)` | 10.05:1 | pass |
| `.cck-tab` | `var(--cck-fg-2)` | `var(--cck-panel)` | 11.72:1 | pass |
| `.cck-tab:hover` | `var(--cck-fg)` | `var(--cck-panel-2)` | 15.55:1 | pass |
| `.cck-tab[aria-selected="true"]` | `var(--cck-fg)` | `var(--cck-cy-soft)` | 14.04:1 | pass |
| `.cck-badge` | `var(--cck-fg-2)` | `var(--cck-panel-2)` | 11.01:1 | pass |
| `.cck-badge--audit` | `var(--cck-cy)` | `var(--cck-cy-soft)` | 9.07:1 | pass |
| `.cck-badge--ok` | `var(--cck-em)` | `var(--cck-em-soft)` | 9.30:1 | pass |
| `.cck-badge--warn` | `var(--cck-am)` | `var(--cck-am-soft)` | 9.04:1 | pass |
| `.cck-badge--info` | `var(--cck-pu)` | `var(--cck-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.cck-btn` | `var(--cck-fg)` | `var(--cck-panel-2)` | 15.55:1 | pass |
| `.cck-btn--primary` | `var(--cck-cy)` | `var(--cck-cy-soft)` | 9.07:1 | pass |
| `.cck-slider-box` | `var(--cck-fg-2)` | `var(--cck-panel-2)` | 11.01:1 | pass |
| `.cck-field input[type="search"]` | `var(--cck-fg)` | `var(--cck-bg)` | 17.73:1 | pass |
| `.cck-chip` | `var(--cck-fg-2)` | `var(--cck-panel-2)` | 11.01:1 | pass |
| `.cck-chip[aria-pressed="true"]` | `var(--cck-em)` | `var(--cck-em-soft)` | 9.30:1 | pass |
| `.cck-cli-cmd` | `var(--cck-em)` | `var(--cck-bg)` | 11.79:1 | pass |
| `.cck-table caption` | `var(--cck-fg-3)` | `var(--cck-panel)` | 7.80:1 | pass |
| `.cck-table thead th` | `var(--cck-fg-2)` | `var(--cck-panel)` | 11.72:1 | pass |
| `html,
  body` | `#111111 !important` | `#ffffff !important` | 18.88:1 | pass |
| `.cck-print-table thead th` | `#111111 !important` | `#eeeeee !important` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

- `bg_unresolved:transparent` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/case-study-readability-lab.css`
Backdrop token: `--csr-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 9 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--csr-fg)` | `radial-gradient(960px 440px at 10% -4%, rgba(62, 224, 168, 0` | 17.73:1 | pass |
| `.csr-skip` | `var(--csr-bg)` | `var(--csr-cy)` | 11.46:1 | pass |
| `.csr-nav-links a:hover` | `var(--csr-fg)` | `var(--csr-panel-2)` | 15.55:1 | pass |
| `.csr-nav-links a[aria-current="page"]` | `var(--csr-cy)` | `var(--csr-cy-soft)` | 9.07:1 | pass |
| `.csr-offline-pill` | `var(--csr-em)` | `var(--csr-em-soft)` | 9.30:1 | pass |
| `.csr-lede code` | `var(--csr-fg)` | `var(--csr-panel-2)` | 15.55:1 | pass |
| `.csr-tab` | `var(--csr-fg-2)` | `var(--csr-panel)` | 11.72:1 | pass |
| `.csr-tab:hover` | `var(--csr-fg)` | `var(--csr-panel-2)` | 15.55:1 | pass |
| `.csr-tab[aria-selected="true"]` | `var(--csr-fg)` | `var(--csr-cy-soft)` | 14.04:1 | pass |
| `.csr-panel-head code` | `var(--csr-fg)` | `var(--csr-panel-2)` | 15.55:1 | pass |
| `.csr-badge--audit` | `var(--csr-cy)` | `var(--csr-cy-soft)` | 9.07:1 | pass |
| `.csr-badge--ok` | `var(--csr-em)` | `var(--csr-em-soft)` | 9.30:1 | pass |
| `.csr-badge--warn` | `var(--csr-am)` | `var(--csr-am-soft)` | 9.04:1 | pass |
| `.csr-badge--info` | `var(--csr-pu)` | `var(--csr-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.csr-btn` | `var(--csr-fg)` | `var(--csr-panel-2)` | 15.55:1 | pass |
| `.csr-btn--primary` | `var(--csr-em)` | `var(--csr-em-soft)` | 9.30:1 | pass |
| `.csr-btn--primary:hover` | `var(--csr-bg)` | `var(--csr-em)` | 11.79:1 | pass |
| `.csr-chip` | `var(--csr-fg-2)` | `var(--csr-panel-2)` | 11.01:1 | pass |
| `.csr-chip[aria-pressed="true"]` | `var(--csr-cy)` | `var(--csr-cy-soft)` | 9.07:1 | pass |
| `.csr-field input[type="search"]` | `var(--csr-fg)` | `var(--csr-bg)` | 17.73:1 | pass |
| `.csr-cli-cmd` | `var(--csr-em)` | `var(--csr-bg)` | 11.79:1 | pass |
| `.csr-table caption` | `var(--csr-fg-3)` | `var(--csr-panel)` | 7.80:1 | pass |
| `.csr-table thead th` | `var(--csr-fg-2)` | `var(--csr-panel)` | 11.72:1 | pass |
| `html,
  body` | `#111111 !important` | `#ffffff !important` | 18.88:1 | pass |
| `.csr-print-table thead th` | `#111111 !important` | `#eeeeee !important` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

- `bg_unresolved:transparent` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/case-study-taxonomy-lab.css`
Backdrop token: `--cst-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 26

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 10 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--cst-fg)` | `radial-gradient(940px 420px at 8% -4%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.cst-skip` | `var(--cst-bg)` | `var(--cst-cy)` | 11.46:1 | pass |
| `.cst-nav-links a:hover` | `var(--cst-fg)` | `var(--cst-panel-2)` | 15.55:1 | pass |
| `.cst-nav-links a[aria-current="page"]` | `var(--cst-cy)` | `var(--cst-cy-soft)` | 9.07:1 | pass |
| `.cst-offline-pill` | `var(--cst-em)` | `var(--cst-em-soft)` | 9.30:1 | pass |
| `.cst-lede code` | `var(--cst-fg)` | `var(--cst-panel-3)` | 14.39:1 | pass |
| `.cst-tab` | `var(--cst-fg-2)` | `var(--cst-panel)` | 11.38:1 | pass |
| `.cst-tab:hover` | `var(--cst-fg)` | `var(--cst-panel-2)` | 15.55:1 | pass |
| `.cst-tab[aria-selected="true"]` | `var(--cst-fg)` | `linear-gradient(160deg, var(--cst-cy-soft), var(--cst-panel-` | 14.04:1 | pass |
| `.cst-panel-head code` | `var(--cst-fg)` | `var(--cst-panel-3)` | 14.39:1 | pass |
| `.cst-badge--audit` | `var(--cst-em)` | `var(--cst-em-soft)` | 9.30:1 | pass |
| `.cst-badge--synth` | `var(--cst-pu)` | `var(--cst-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.cst-badge--sample` | `var(--cst-cy)` | `var(--cst-cy-soft)` | 9.07:1 | pass |
| `.cst-badge--warn` | `var(--cst-am)` | `var(--cst-am-soft)` | 9.04:1 | pass |
| `.cst-badge--danger` | `var(--cst-rd)` | `var(--cst-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.cst-btn` | `var(--cst-fg)` | `var(--cst-panel-2)` | 15.55:1 | pass |
| `.cst-btn--primary` | `var(--cst-cy)` | `var(--cst-cy-soft)` | 9.07:1 | pass |
| `.cst-chip` | `var(--cst-fg-2)` | `var(--cst-panel-3)` | 9.89:1 | pass |
| `.cst-chip[aria-pressed="true"]` | `var(--cst-cy)` | `var(--cst-cy-soft)` | 9.07:1 | pass |
| `.cst-input,
.cst-select` | `var(--cst-fg)` | `var(--cst-bg)` | 17.73:1 | pass |
| `.cst-tag-pill` | `var(--cst-fg-2)` | `var(--cst-panel-3)` | 9.89:1 | pass |
| `.cst-table-details summary` | `var(--cst-fg)` | `var(--cst-panel-2)` | 15.55:1 | pass |
| `.cst-table thead th` | `var(--cst-fg-2)` | `var(--cst-panel-3)` | 9.89:1 | pass |
| `.cst-repro-head` | `var(--cst-fg-2)` | `var(--cst-panel-3)` | 9.89:1 | pass |
| `html,
  body` | `#0f172a` | `#ffffff` | 17.85:1 | pass |
| `.cst-lede code` | `#0f172a` | `#f1f5f9` | 16.30:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/casestudy-jsonld-atom-syndication-lab.css`
Backdrop token: `--csa-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--csa-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.csa-skip` | `var(--csa-bg)` | `var(--csa-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.csa-nav-links a:hover` | `var(--csa-fg)` | `var(--csa-panel-2)` | 16.19:1 | pass |
| `.csa-nav-links a[aria-current="page"]` | `var(--csa-fg)` | `var(--csa-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.csa-offline-pill` | `var(--csa-em)` | `var(--csa-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.csa-lede code` | `var(--csa-cy)` | `var(--csa-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.csa-provenance-note` | `var(--csa-fg-2)` | `var(--csa-panel)` | 14.03:1 | pass |
| `.csa-tab` | `var(--csa-fg-2)` | `var(--csa-panel)` | 14.03:1 | pass |
| `.csa-tab:hover` | `var(--csa-fg)` | `var(--csa-panel-2)` | 16.19:1 | pass |
| `.csa-tab[aria-selected="true"]` | `var(--csa-fg)` | `var(--csa-panel-3)` | 14.39:1 | pass |
| `.csa-badge` | `var(--csa-fg)` | `var(--csa-panel-2)` | 16.19:1 | pass |
| `.csa-badge--ok` | `var(--csa-em)` | `var(--csa-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.csa-badge--warn` | `var(--csa-am)` | `var(--csa-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.csa-badge--cy` | `var(--csa-cy)` | `var(--csa-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.csa-badge--pu` | `var(--csa-pu)` | `var(--csa-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.csa-btn` | `var(--csa-fg)` | `var(--csa-panel-2)` | 16.19:1 | pass |
| `.csa-btn--primary` | `var(--csa-em)` | `var(--csa-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.csa-btn--primary:hover` | `var(--csa-bg)` | `var(--csa-em)` | 6.44:1 | F2_pair_below_aaa |
| `.csa-chip` | `var(--csa-fg-2)` | `var(--csa-panel-2)` | 13.40:1 | pass |
| `.csa-chip:hover` | `var(--csa-fg)` | `var(--csa-panel-3)` | 14.39:1 | pass |
| `.csa-chip[aria-pressed="true"]` | `var(--csa-fg)` | `var(--csa-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.csa-field input[type="search"]` | `var(--csa-fg)` | `var(--csa-bg)` | 17.74:1 | pass |
| `.csa-cli-cmd` | `var(--csa-fg-2)` | `var(--csa-bg)` | 14.68:1 | pass |
| `.csa-copy-btn` | `var(--csa-fg)` | `var(--csa-panel-3)` | 14.39:1 | pass |
| `.csa-details summary` | `var(--csa-fg)` | `var(--csa-panel-3)` | 14.39:1 | pass |
| `.csa-table th` | `var(--csa-fg)` | `var(--csa-panel-3)` | 14.39:1 | pass |
| `body` | `var(--csa-fg)` | `var(--csa-bg)` | 17.74:1 | pass |
| `.csa-print-table th` | `var(--csa-fg)` | `var(--csa-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/cli-mobile-telemetry-lab.css`
Backdrop token: `--cmt-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 26

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 13 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--cmt-fg)` | `radial-gradient(940px 420px at 8% -4%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.cmt-skip` | `var(--cmt-bg)` | `var(--cmt-cy)` | 11.46:1 | pass |
| `.cmt-nav-links a:hover` | `var(--cmt-fg)` | `var(--cmt-panel-2)` | 15.55:1 | pass |
| `.cmt-nav-links a[aria-current="page"]` | `var(--cmt-cy)` | `var(--cmt-cy-soft)` | 9.07:1 | pass |
| `.cmt-offline-pill` | `var(--cmt-em)` | `var(--cmt-em-soft)` | 9.30:1 | pass |
| `.cmt-tab` | `var(--cmt-fg-2)` | `var(--cmt-panel)` | 11.38:1 | pass |
| `.cmt-tab:hover` | `var(--cmt-fg)` | `var(--cmt-panel-2)` | 15.55:1 | pass |
| `.cmt-tab[aria-selected="true"]` | `var(--cmt-fg)` | `var(--cmt-cy-soft)` | 14.04:1 | pass |
| `.cmt-badge` | `var(--cmt-fg-2)` | `var(--cmt-panel-2)` | 10.69:1 | pass |
| `.cmt-badge--audit` | `var(--cmt-cy)` | `var(--cmt-cy-soft)` | 9.07:1 | pass |
| `.cmt-badge--synthetic` | `var(--cmt-pu)` | `var(--cmt-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.cmt-badge--pass` | `var(--cmt-em)` | `var(--cmt-em-soft)` | 9.30:1 | pass |
| `.cmt-badge--warn` | `var(--cmt-am)` | `var(--cmt-am-soft)` | 9.04:1 | pass |
| `.cmt-badge--fail` | `var(--cmt-rd)` | `var(--cmt-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.cmt-btn` | `var(--cmt-fg)` | `var(--cmt-panel-2)` | 15.55:1 | pass |
| `.cmt-btn--primary` | `var(--cmt-cy)` | `var(--cmt-cy-soft)` | 9.07:1 | pass |
| `.cmt-chip` | `var(--cmt-fg-2)` | `var(--cmt-panel-3)` | 9.89:1 | pass |
| `.cmt-chip[aria-pressed="true"]` | `var(--cmt-cy)` | `var(--cmt-cy-soft)` | 9.07:1 | pass |
| `.cmt-chip--em[aria-pressed="true"]` | `var(--cmt-em)` | `var(--cmt-em-soft)` | 9.30:1 | pass |
| `.cmt-input` | `var(--cmt-fg)` | `var(--cmt-bg)` | 17.73:1 | pass |
| `.cmt-detail-box` | `var(--cmt-fg-2)` | `var(--cmt-bg)` | 12.19:1 | pass |
| `.cmt-note-box` | `var(--cmt-fg-2)` | `var(--cmt-am-soft)` | 9.66:1 | pass |
| `.cmt-table th` | `var(--cmt-fg)` | `rgba(7, 9, 14, 0.5)` | 17.73:1 | pass |
| `.cmt-repro-head` | `var(--cmt-fg-2)` | `var(--cmt-panel-2)` | 10.69:1 | pass |
| `html,
  body` | `#111827` | `#ffffff` | 17.74:1 | pass |
| `.cmt-hero,
  .cmt-panel,
  .cmt-card,
  .cmt-stat,
  .cmt-kpi,
  .cmt-detail-box,
  .cmt-chart-wrap` | `#111827` | `#ffffff` | 17.74:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/client-kit.css`
Backdrop token: `--ck-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 38

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 3 |
| `F3_translucent_bg_measured` | 23 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--ck-fg)` | `radial-gradient(960px 440px at 10% -6%, rgba(58, 214, 242, 0` | 17.73:1 | pass |
| `.ck-skip` | `var(--ck-bg)` | `var(--ck-cy)` | 11.46:1 | pass |
| `.ck-nav a:hover` | `var(--ck-fg)` | `var(--ck-panel-2)` | 15.55:1 | pass |
| `.ck-nav a[aria-current="page"]` | `var(--ck-cy)` | `var(--ck-cy-soft)` | 9.07:1 | pass |
| `.ck-offline-pill` | `var(--ck-em)` | `var(--ck-em-soft)` | 9.30:1 | pass |
| `.ck-btn` | `var(--ck-fg)` | `var(--ck-panel-2)` | 15.55:1 | pass |
| `.ck-btn--primary` | `var(--ck-em)` | `var(--ck-em-soft)` | 9.30:1 | pass |
| `.ck-btn--primary:hover` | `var(--ck-fg)` | `rgba(62, 224, 168, 0.22)` | 11.38:1 | pass |
| `.ck-btn--cyan` | `var(--ck-cy)` | `var(--ck-cy-soft)` | 9.07:1 | pass |
| `.ck-btn--cyan:hover` | `var(--ck-fg)` | `rgba(58, 214, 242, 0.22)` | 11.47:1 | pass |
| `.ck-step-badge` | `var(--ck-cy)` | `var(--ck-cy-soft)` | 9.07:1 | pass |
| `.ck-step-badge--em` | `var(--ck-em)` | `var(--ck-em-soft)` | 9.30:1 | pass |
| `.ck-step-badge--am` | `var(--ck-am)` | `var(--ck-am-soft)` | 9.04:1 | pass |
| `.ck-choice` | `var(--ck-fg-2)` | `var(--ck-panel-2)` | 10.69:1 | pass |
| `.ck-choice:hover` | `var(--ck-fg)` | `var(--ck-panel-3)` | 14.56:1 | pass |
| `.ck-choice[aria-pressed="true"]` | `var(--ck-fg)` | `var(--ck-cy-soft)` | 14.04:1 | pass |
| `.ck-share-url` | `var(--ck-cy)` | `var(--ck-bg)` | 11.46:1 | pass |
| `.ck-thesis` | `var(--ck-fg)` | `var(--ck-panel-2)` | 15.55:1 | pass |
| `.ck-case-id` | `var(--ck-cy)` | `var(--ck-cy-soft)` | 9.07:1 | pass |
| `.ck-extra-tag` | `var(--ck-pu)` | `var(--ck-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.ck-extra-tag--am` | `var(--ck-am)` | `var(--ck-am-soft)` | 9.04:1 | pass |
| `.ck-band-pill` | `var(--ck-rd)` | `var(--ck-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.ck-band-pill--emerging` | `var(--ck-am)` | `var(--ck-am-soft)` | 9.04:1 | pass |
| `.ck-band-pill--measured` | `var(--ck-cy)` | `var(--ck-cy-soft)` | 9.07:1 | pass |
| `.ck-band-pill--audit` | `var(--ck-em)` | `var(--ck-em-soft)` | 9.30:1 | pass |
| `.ck-tri-btn` | `var(--ck-fg-2)` | `var(--ck-bg)` | 12.19:1 | pass |
| `.ck-tri-btn[aria-pressed="true"][data-val="0"]` | `var(--ck-fg)` | `var(--ck-rd-soft)` | 14.88:1 | pass |
| `.ck-tri-btn[aria-pressed="true"][data-val="1"]` | `var(--ck-fg)` | `var(--ck-am-soft)` | 14.05:1 | pass |
| `.ck-tri-btn[aria-pressed="true"][data-val="2"]` | `var(--ck-fg)` | `var(--ck-em-soft)` | 13.99:1 | pass |
| `.ck-table caption` | `var(--ck-fg-2)` | `var(--ck-panel)` | 11.38:1 | pass |
| `.ck-table th` | `var(--ck-fg-3)` | `var(--ck-panel)` | 7.44:1 | pass |
| `.ck-prio--high` | `var(--ck-rd)` | `var(--ck-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.ck-prio--med` | `var(--ck-am)` | `var(--ck-am-soft)` | 9.04:1 | pass |
| `.ck-prio--ok` | `var(--ck-em)` | `var(--ck-em-soft)` | 9.30:1 | pass |
| `.ck-owner-pending` | `var(--ck-fg-3)` | `var(--ck-bg)` | 7.96:1 | pass |
| `body` | `#0f172a !important` | `#ffffff !important` | 17.85:1 | pass |
| `.ck-p-callout` | `#0f172a !important` | `#f1f5f9 !important` | 16.30:1 | pass |
| `.ck-p-table th` | `#0f172a !important` | `#e2e8f0 !important` | 14.48:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 35

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/crawl-canonical-jsonld-lab.css`
Backdrop token: `--ccj-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 29

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 9 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--ccj-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.ccj-skip` | `var(--ccj-bg)` | `var(--ccj-cy)` | 11.46:1 | pass |
| `.ccj-nav-links a:hover` | `var(--ccj-fg)` | `var(--ccj-panel-2)` | 15.55:1 | pass |
| `.ccj-nav-links a[aria-current="page"]` | `var(--ccj-cy)` | `var(--ccj-cy-soft)` | 9.07:1 | pass |
| `.ss-trigger` | `var(--ccj-fg)` | `var(--ccj-panel-2)` | 15.55:1 | pass |
| `.ss-trigger kbd` | `var(--ccj-fg-2)` | `var(--ccj-panel-3)` | 10.19:1 | pass |
| `.ccj-offline-pill` | `var(--ccj-em)` | `var(--ccj-em-soft)` | 9.30:1 | pass |
| `.ccj-lede code` | `var(--ccj-cy)` | `var(--ccj-panel-2)` | 10.05:1 | pass |
| `.ccj-tab` | `var(--ccj-fg-2)` | `var(--ccj-panel)` | 11.72:1 | pass |
| `.ccj-tab:hover` | `var(--ccj-fg)` | `var(--ccj-panel-2)` | 15.55:1 | pass |
| `.ccj-tab[aria-selected="true"]` | `var(--ccj-fg)` | `var(--ccj-cy-soft)` | 14.04:1 | pass |
| `.ccj-panel-head code` | `var(--ccj-cy)` | `var(--ccj-panel-2)` | 10.05:1 | pass |
| `.ccj-badge` | `var(--ccj-fg-2)` | `var(--ccj-panel-2)` | 11.01:1 | pass |
| `.ccj-badge--audit` | `var(--ccj-cy)` | `var(--ccj-cy-soft)` | 9.07:1 | pass |
| `.ccj-badge--ok` | `var(--ccj-em)` | `var(--ccj-em-soft)` | 9.30:1 | pass |
| `.ccj-badge--warn` | `var(--ccj-am)` | `var(--ccj-am-soft)` | 9.04:1 | pass |
| `.ccj-badge--info` | `var(--ccj-pu)` | `var(--ccj-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.ccj-btn` | `var(--ccj-fg)` | `var(--ccj-panel-2)` | 15.55:1 | pass |
| `.ccj-btn--primary` | `var(--ccj-cy)` | `var(--ccj-cy-soft)` | 9.07:1 | pass |
| `.ccj-chip` | `var(--ccj-fg-2)` | `var(--ccj-panel-2)` | 11.01:1 | pass |
| `.ccj-chip[aria-pressed="true"]` | `var(--ccj-cy)` | `var(--ccj-cy-soft)` | 9.07:1 | pass |
| `.ccj-field input[type="search"]` | `var(--ccj-fg)` | `var(--ccj-panel-2)` | 15.55:1 | pass |
| `.ccj-cli-cmd` | `var(--ccj-em)` | `var(--ccj-bg)` | 11.79:1 | pass |
| `.ccj-cli-copy` | `var(--ccj-fg)` | `var(--ccj-panel-3)` | 14.39:1 | pass |
| `.ccj-details > summary::before` | `var(--ccj-cy)` | `var(--ccj-panel-3)` | 9.30:1 | pass |
| `.ccj-table caption` | `var(--ccj-fg-3)` | `var(--ccj-panel)` | 7.80:1 | pass |
| `.ccj-table thead th` | `var(--ccj-fg)` | `var(--ccj-panel-3)` | 14.39:1 | pass |
| `html,
  body` | `#111111 !important` | `#ffffff !important` | 18.88:1 | pass |
| `.ccj-print-table thead th` | `#111111 !important` | `#eeeeee !important` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 28

## Census (no ratio possible)

- `bg_unresolved:transparent` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/csr-tier.css`
Backdrop token: `--csr-bg` (source: own)
Backdrop RGB: `[246.0, 247.0, 251.0]`
Tokens: 1347 · pairs audited: 0

## Findings

_No findings._

## Pairs

_No fg+bg pair declares both sides._

## Advisories (rc-neutral)

_None._

## Census (no ratio possible)

- `fg_unresolved:inherit` x 2

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/cua-grounding-lab.css`
Backdrop token: `--cgl-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 30

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 12 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--cgl-fg)` | `radial-gradient(960px 440px at 8% -6%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.cgl-skip` | `var(--cgl-bg)` | `var(--cgl-cy)` | 11.46:1 | pass |
| `.cgl-nav a:hover` | `var(--cgl-fg)` | `var(--cgl-panel-2)` | 15.55:1 | pass |
| `.cgl-nav a[aria-current="page"]` | `var(--cgl-em)` | `var(--cgl-em-soft)` | 9.30:1 | pass |
| `.cgl-nav .ss-trigger` | `var(--cgl-fg-2)` | `var(--cgl-panel-2)` | 10.69:1 | pass |
| `.cgl-offline-pill` | `var(--cgl-fg-3)` | `var(--cgl-panel)` | 7.44:1 | pass |
| `.cgl-lede code` | `var(--cgl-em)` | `var(--cgl-panel-2)` | 10.34:1 | pass |
| `.cgl-tab` | `var(--cgl-fg-2)` | `var(--cgl-panel)` | 11.38:1 | pass |
| `.cgl-tab:hover` | `var(--cgl-fg)` | `var(--cgl-panel-2)` | 15.55:1 | pass |
| `.cgl-tab[aria-selected="true"]` | `var(--cgl-fg)` | `linear-gradient(180deg, var(--cgl-em-soft), var(--cgl-panel-` | 13.99:1 | pass |
| `.cgl-panel-head code` | `var(--cgl-cy)` | `var(--cgl-panel-2)` | 10.05:1 | pass |
| `.cgl-badge--synthetic` | `var(--cgl-am)` | `var(--cgl-am-soft)` | 9.04:1 | pass |
| `.cgl-badge--sample` | `var(--cgl-cy)` | `var(--cgl-cy-soft)` | 9.07:1 | pass |
| `.cgl-badge--pass` | `var(--cgl-em)` | `var(--cgl-em-soft)` | 9.30:1 | pass |
| `.cgl-badge--warn` | `var(--cgl-pu)` | `var(--cgl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.cgl-badge--fail` | `var(--cgl-rd)` | `var(--cgl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.cgl-btn` | `var(--cgl-fg)` | `var(--cgl-panel-2)` | 15.55:1 | pass |
| `.cgl-btn--primary` | `var(--cgl-em)` | `var(--cgl-em-soft)` | 9.30:1 | pass |
| `.cgl-sub code` | `var(--cgl-cy)` | `var(--cgl-panel-3)` | 9.41:1 | pass |
| `.cgl-chip` | `var(--cgl-fg-2)` | `var(--cgl-panel)` | 11.38:1 | pass |
| `.cgl-chip:hover` | `var(--cgl-fg)` | `var(--cgl-panel-3)` | 14.56:1 | pass |
| `.cgl-chip[aria-pressed="true"]` | `var(--cgl-em)` | `var(--cgl-em-soft)` | 9.30:1 | pass |
| `.cgl-chip--cy[aria-pressed="true"]` | `var(--cgl-cy)` | `var(--cgl-cy-soft)` | 9.07:1 | pass |
| `.cgl-detail-box` | `var(--cgl-fg-2)` | `var(--cgl-panel)` | 11.38:1 | pass |
| `.cgl-caveat` | `var(--cgl-fg-2)` | `var(--cgl-am-soft)` | 9.66:1 | pass |
| `.cgl-caveat code` | `var(--cgl-fg)` | `rgba(7, 9, 14, 0.55)` | 17.73:1 | pass |
| `.cgl-repro pre` | `var(--cgl-em)` | `var(--cgl-panel)` | 11.02:1 | pass |
| `.cgl-table th` | `var(--cgl-fg)` | `var(--cgl-panel)` | 16.56:1 | pass |
| `html,
  body` | `#0f172a !important` | `#ffffff !important` | 17.85:1 | pass |
| `.cgl-stat,
  .cgl-panel,
  .cgl-card,
  .cgl-kpi,
  .cgl-detail-box,
  .cgl-table-details,
  .cgl-caveat` | `#0f172a !important` | `#ffffff !important` | 17.85:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 28

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/cwv-csp-print-hygiene-lab.css`
Backdrop token: `--ccp-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 8 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--ccp-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.ccp-skip` | `var(--ccp-bg)` | `var(--ccp-cy)` | 11.46:1 | pass |
| `.ccp-nav-links a:hover` | `var(--ccp-fg)` | `var(--ccp-panel-2)` | 15.55:1 | pass |
| `.ccp-nav-links a[aria-current="page"]` | `var(--ccp-em)` | `var(--ccp-em-soft)` | 9.30:1 | pass |
| `.ccp-offline-pill` | `var(--ccp-em)` | `var(--ccp-panel)` | 11.02:1 | pass |
| `.ccp-lede code` | `var(--ccp-cy)` | `var(--ccp-panel-2)` | 10.05:1 | pass |
| `.ccp-provenance-note` | `var(--ccp-fg-3)` | `var(--ccp-panel)` | 7.80:1 | pass |
| `.ccp-tab` | `var(--ccp-fg-2)` | `var(--ccp-panel)` | 11.72:1 | pass |
| `.ccp-tab:hover` | `var(--ccp-fg)` | `var(--ccp-panel-2)` | 15.55:1 | pass |
| `.ccp-tab[aria-selected="true"]` | `var(--ccp-fg)` | `linear-gradient(180deg, var(--ccp-em-soft), var(--ccp-panel-` | 13.99:1 | pass |
| `.ccp-panel-head code` | `var(--ccp-cy)` | `var(--ccp-panel-2)` | 10.05:1 | pass |
| `.ccp-badge--ok` | `var(--ccp-em)` | `var(--ccp-em-soft)` | 9.30:1 | pass |
| `.ccp-badge--info` | `var(--ccp-cy)` | `var(--ccp-cy-soft)` | 9.07:1 | pass |
| `.ccp-badge--warn` | `var(--ccp-am)` | `var(--ccp-am-soft)` | 9.04:1 | pass |
| `.ccp-badge--pu` | `var(--ccp-pu)` | `var(--ccp-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.ccp-btn` | `var(--ccp-fg)` | `var(--ccp-panel-2)` | 15.55:1 | pass |
| `.ccp-btn--primary` | `var(--ccp-em)` | `var(--ccp-em-soft)` | 9.30:1 | pass |
| `.ccp-chip` | `var(--ccp-fg-2)` | `var(--ccp-panel)` | 11.72:1 | pass |
| `.ccp-chip[aria-pressed="true"]` | `var(--ccp-cy)` | `var(--ccp-cy-soft)` | 9.07:1 | pass |
| `.ccp-field input[type="search"]` | `var(--ccp-fg)` | `var(--ccp-bg)` | 17.73:1 | pass |
| `.ccp-cli-cmd` | `var(--ccp-fg)` | `var(--ccp-bg)` | 17.73:1 | pass |
| `.ccp-cli-copy` | `var(--ccp-fg)` | `var(--ccp-panel-3)` | 14.39:1 | pass |
| `.ccp-table th` | `var(--ccp-fg)` | `var(--ccp-panel-3)` | 14.39:1 | pass |
| `body` | `#111` | `#fff` | 18.88:1 | pass |
| `.ccp-print-table th` | `#111` | `#eee` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/datalist-dialog-time-output-contrast-lab.css`
Backdrop token: `--ddt-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--ddt-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.ddt-skip` | `var(--ddt-bg)` | `var(--ddt-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.ddt-nav-links a:hover` | `var(--ddt-fg)` | `var(--ddt-panel-2)` | 16.19:1 | pass |
| `.ddt-nav-links a[aria-current="page"]` | `var(--ddt-fg)` | `var(--ddt-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.ddt-offline-pill` | `var(--ddt-em)` | `var(--ddt-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.ddt-lede code` | `var(--ddt-cy)` | `var(--ddt-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.ddt-provenance-note` | `var(--ddt-fg-2)` | `var(--ddt-panel)` | 14.03:1 | pass |
| `.ddt-tab` | `var(--ddt-fg-2)` | `var(--ddt-panel)` | 14.03:1 | pass |
| `.ddt-tab:hover` | `var(--ddt-fg)` | `var(--ddt-panel-2)` | 16.19:1 | pass |
| `.ddt-tab[aria-selected="true"]` | `var(--ddt-fg)` | `var(--ddt-panel-3)` | 14.39:1 | pass |
| `.ddt-badge` | `var(--ddt-fg)` | `var(--ddt-panel-2)` | 16.19:1 | pass |
| `.ddt-badge-ok` | `var(--ddt-em)` | `var(--ddt-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.ddt-badge-warn` | `var(--ddt-am)` | `var(--ddt-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.ddt-badge-cy` | `var(--ddt-cy)` | `var(--ddt-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.ddt-badge-pu` | `var(--ddt-pu)` | `var(--ddt-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.ddt-btn` | `var(--ddt-fg)` | `var(--ddt-panel-2)` | 16.19:1 | pass |
| `.ddt-btn-primary` | `var(--ddt-em)` | `var(--ddt-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.ddt-btn-primary:hover` | `var(--ddt-bg)` | `var(--ddt-em)` | 6.44:1 | F2_pair_below_aaa |
| `.ddt-chip` | `var(--ddt-fg-2)` | `var(--ddt-panel-2)` | 13.40:1 | pass |
| `.ddt-chip:hover` | `var(--ddt-fg)` | `var(--ddt-panel-3)` | 14.39:1 | pass |
| `.ddt-chip[aria-pressed="true"]` | `var(--ddt-fg)` | `var(--ddt-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.ddt-field input[type="search"]` | `var(--ddt-fg)` | `var(--ddt-bg)` | 17.74:1 | pass |
| `.ddt-cli-cmd` | `var(--ddt-fg-2)` | `var(--ddt-bg)` | 14.68:1 | pass |
| `.ddt-copy-btn` | `var(--ddt-fg)` | `var(--ddt-panel-3)` | 14.39:1 | pass |
| `.ddt-details summary` | `var(--ddt-fg)` | `var(--ddt-panel-3)` | 14.39:1 | pass |
| `.ddt-table th` | `var(--ddt-fg)` | `var(--ddt-panel-3)` | 14.39:1 | pass |
| `body` | `var(--ddt-fg)` | `var(--ddt-bg)` | 17.74:1 | pass |
| `.ddt-print-table th` | `var(--ddt-fg)` | `var(--ddt-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/edb.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 6

## Findings

_No findings._

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.edb-seg button` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.edb-seg button[aria-pressed="true"]` | `var(--fg)` | `var(--panel)` | 18.88:1 | pass |
| `.edb-stat` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.edb-mcell` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.edb-table th` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.edb-table tr.edb-hl td` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 6

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/eval-monitor-studio.css`
Backdrop token: `--s-bg` (source: own)
Backdrop RGB: `[11.0, 13.0, 18.0]`
Tokens: 1347 · pairs audited: 16

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 3 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.ems-brand-mark` | `var(--s-btn-active-fg)` | `var(--s-accent)` | 12.24:1 | pass |
| `.ems-nav a:hover` | `var(--s-fg)` | `var(--s-panel-2)` | 14.69:1 | pass |
| `.ems-theme-btn,
.ems-fault-btn` | `var(--s-fg)` | `var(--s-panel-2)` | 14.69:1 | pass |
| `.ems-theme-btn.active` | `var(--s-btn-active-fg)` | `var(--s-accent)` | 12.24:1 | pass |
| `.ems-fault-btn[data-fault="healthy"].active` | `#07140f` | `var(--s-ok)` | 11.01:1 | pass |
| `.ems-fault-btn[data-fault="hallucination_spike"].active,
.ems-fault-btn[data-fault="prompt_injection_wave"].active,
.ems-fault-btn[data-fault="swarm_loop"].active` | `#1c0508` | `var(--s-crit)` | 6.17:1 | F2_pair_below_aaa |
| `.ems-fault-btn[data-fault="jepa_drift"].active` | `#1a1103` | `var(--s-warn)` | 8.58:1 | pass |
| `.ems-pill.ok` | `var(--s-ok)` | `color-mix(in srgb, var(--s-ok) 12%, transparent)` | 9.25:1 | pass |
| `.ems-pill.warn` | `var(--s-warn)` | `color-mix(in srgb, var(--s-warn) 12%, transparent)` | 7.51:1 | pass |
| `.ems-pill.crit` | `var(--s-crit)` | `color-mix(in srgb, var(--s-crit) 14%, transparent)` | 5.27:1 | F2_pair_below_aaa |
| `.ems-tavern-peace` | `var(--s-fg-2)` | `var(--s-panel-inset)` | 13.22:1 | pass |
| `.ems-meme-caption` | `var(--s-fg-2)` | `var(--s-panel-inset)` | 13.22:1 | pass |
| `.ems-link-pill` | `var(--s-fg)` | `var(--s-panel-2)` | 14.69:1 | pass |
| `.ems-tour-step` | `var(--s-fg-2)` | `var(--s-panel-inset)` | 13.22:1 | pass |
| `.ems-skin-card` | `var(--s-fg)` | `var(--s-panel-2)` | 14.69:1 | pass |
| `.ems-tour-trace-btn` | `var(--s-fg-2)` | `var(--s-panel-inset)` | 13.22:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 14

## Census (no ratio possible)

- `bg_unresolved:linear-gradient` x 1
- `bg_unresolved:none` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/eval-pareto-ci-tiebreak-h3-telemetry-lab.css`
Backdrop token: `--ept-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--ept-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.ept-skip` | `var(--ept-bg)` | `var(--ept-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.ept-nav-links a:hover` | `var(--ept-fg)` | `var(--ept-panel-2)` | 16.19:1 | pass |
| `.ept-nav-links a[aria-current="page"]` | `var(--ept-fg)` | `var(--ept-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.ept-offline-pill` | `var(--ept-em)` | `var(--ept-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.ept-lede code` | `var(--ept-cy)` | `var(--ept-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.ept-provenance-note` | `var(--ept-fg-2)` | `var(--ept-panel)` | 14.03:1 | pass |
| `.ept-tab` | `var(--ept-fg-2)` | `var(--ept-panel)` | 14.03:1 | pass |
| `.ept-tab:hover` | `var(--ept-fg)` | `var(--ept-panel-2)` | 16.19:1 | pass |
| `.ept-tab[aria-selected="true"]` | `var(--ept-fg)` | `var(--ept-panel-3)` | 14.39:1 | pass |
| `.ept-badge` | `var(--ept-fg)` | `var(--ept-panel-2)` | 16.19:1 | pass |
| `.ept-badge-ok` | `var(--ept-em)` | `var(--ept-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.ept-badge-warn` | `var(--ept-am)` | `var(--ept-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.ept-badge-cy` | `var(--ept-cy)` | `var(--ept-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.ept-badge-pu` | `var(--ept-pu)` | `var(--ept-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.ept-btn` | `var(--ept-fg)` | `var(--ept-panel-2)` | 16.19:1 | pass |
| `.ept-btn-primary` | `var(--ept-em)` | `var(--ept-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.ept-btn-primary:hover` | `var(--ept-bg)` | `var(--ept-em)` | 6.44:1 | F2_pair_below_aaa |
| `.ept-chip` | `var(--ept-fg-2)` | `var(--ept-panel-2)` | 13.40:1 | pass |
| `.ept-chip:hover` | `var(--ept-fg)` | `var(--ept-panel-3)` | 14.39:1 | pass |
| `.ept-chip[aria-pressed="true"]` | `var(--ept-fg)` | `var(--ept-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.ept-field input[type="search"]` | `var(--ept-fg)` | `var(--ept-bg)` | 17.74:1 | pass |
| `.ept-cli-cmd` | `var(--ept-fg-2)` | `var(--ept-bg)` | 14.68:1 | pass |
| `.ept-copy-btn` | `var(--ept-fg)` | `var(--ept-panel-3)` | 14.39:1 | pass |
| `.ept-details summary` | `var(--ept-fg)` | `var(--ept-panel-3)` | 14.39:1 | pass |
| `.ept-table th` | `var(--ept-fg)` | `var(--ept-panel-3)` | 14.39:1 | pass |
| `body` | `var(--ept-fg)` | `var(--ept-bg)` | 17.74:1 | pass |
| `.ept-print-table th` | `var(--ept-fg)` | `var(--ept-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/eval-reliability-lab.css`
Backdrop token: `--erl-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 32

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 3 |
| `F3_translucent_bg_measured` | 14 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--erl-fg)` | `radial-gradient(960px 440px at 8% -6%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.erl-skip` | `var(--erl-bg)` | `var(--erl-cy)` | 11.46:1 | pass |
| `.erl-nav a:hover` | `var(--erl-fg)` | `var(--erl-panel-2)` | 15.55:1 | pass |
| `.erl-nav a[aria-current="page"]` | `var(--erl-em)` | `var(--erl-em-soft)` | 9.30:1 | pass |
| `.erl-nav .ss-trigger` | `var(--erl-fg-2)` | `var(--erl-panel-2)` | 10.69:1 | pass |
| `.erl-offline-pill` | `var(--erl-fg-3)` | `var(--erl-panel)` | 7.44:1 | pass |
| `.erl-lede code` | `var(--erl-em)` | `var(--erl-panel-2)` | 10.34:1 | pass |
| `.erl-tab` | `var(--erl-fg-2)` | `var(--erl-panel)` | 11.38:1 | pass |
| `.erl-tab:hover` | `var(--erl-fg)` | `var(--erl-panel-2)` | 15.55:1 | pass |
| `.erl-tab[aria-selected="true"]` | `var(--erl-fg)` | `linear-gradient(180deg, var(--erl-em-soft), var(--erl-panel-` | 13.99:1 | pass |
| `.erl-panel-head code` | `var(--erl-cy)` | `var(--erl-panel-2)` | 10.05:1 | pass |
| `.erl-badge--synthetic` | `var(--erl-am)` | `var(--erl-am-soft)` | 9.04:1 | pass |
| `.erl-badge--sample` | `var(--erl-cy)` | `var(--erl-cy-soft)` | 9.07:1 | pass |
| `.erl-badge--pass` | `var(--erl-em)` | `var(--erl-em-soft)` | 9.30:1 | pass |
| `.erl-badge--warn` | `var(--erl-pu)` | `var(--erl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.erl-badge--fail` | `var(--erl-rd)` | `var(--erl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.erl-btn` | `var(--erl-fg)` | `var(--erl-panel-2)` | 15.55:1 | pass |
| `.erl-btn--primary` | `var(--erl-em)` | `var(--erl-em-soft)` | 9.30:1 | pass |
| `.erl-sub code` | `var(--erl-cy)` | `var(--erl-panel-3)` | 9.41:1 | pass |
| `.erl-chip` | `var(--erl-fg-2)` | `var(--erl-panel)` | 11.38:1 | pass |
| `.erl-chip:hover` | `var(--erl-fg)` | `var(--erl-panel-3)` | 14.56:1 | pass |
| `.erl-chip[aria-pressed="true"]` | `var(--erl-em)` | `var(--erl-em-soft)` | 9.30:1 | pass |
| `.erl-chip--cy[aria-pressed="true"]` | `var(--erl-cy)` | `var(--erl-cy-soft)` | 9.07:1 | pass |
| `.erl-chip--am[aria-pressed="true"]` | `var(--erl-am)` | `var(--erl-am-soft)` | 9.04:1 | pass |
| `.erl-chip--pu[aria-pressed="true"]` | `var(--erl-pu)` | `var(--erl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.erl-detail-box` | `var(--erl-fg-2)` | `var(--erl-panel)` | 11.38:1 | pass |
| `.erl-caveat` | `var(--erl-fg-2)` | `var(--erl-am-soft)` | 9.66:1 | pass |
| `.erl-caveat code` | `var(--erl-fg)` | `rgba(7, 9, 14, 0.55)` | 17.73:1 | pass |
| `.erl-repro pre` | `var(--erl-em)` | `var(--erl-panel)` | 11.02:1 | pass |
| `.erl-table th` | `var(--erl-fg)` | `var(--erl-panel)` | 16.56:1 | pass |
| `html,
  body` | `#0f172a !important` | `#ffffff !important` | 17.85:1 | pass |
| `.erl-stat,
  .erl-panel,
  .erl-card,
  .erl-kpi,
  .erl-detail-box,
  .erl-table-details,
  .erl-caveat` | `#0f172a !important` | `#ffffff !important` | 17.85:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 29

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/eval-schema-transcript-lab.css`
Backdrop token: `--est-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 8 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--est-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.est-skip` | `var(--est-bg)` | `var(--est-cy)` | 11.46:1 | pass |
| `.est-nav-links a:hover` | `var(--est-fg)` | `var(--est-panel-2)` | 15.55:1 | pass |
| `.est-nav-links a[aria-current="page"]` | `var(--est-em)` | `var(--est-em-soft)` | 9.30:1 | pass |
| `.est-offline-pill` | `var(--est-em)` | `var(--est-panel)` | 11.02:1 | pass |
| `.est-lede code` | `var(--est-cy)` | `var(--est-panel-2)` | 10.05:1 | pass |
| `.est-census-note` | `var(--est-fg-3)` | `var(--est-panel)` | 7.80:1 | pass |
| `.est-tab` | `var(--est-fg-2)` | `var(--est-panel)` | 11.72:1 | pass |
| `.est-tab:hover` | `var(--est-fg)` | `var(--est-panel-2)` | 15.55:1 | pass |
| `.est-tab[aria-selected="true"]` | `var(--est-fg)` | `linear-gradient(180deg, var(--est-em-soft), var(--est-panel-` | 13.99:1 | pass |
| `.est-panel-head code` | `var(--est-cy)` | `var(--est-panel-2)` | 10.05:1 | pass |
| `.est-badge--ok` | `var(--est-em)` | `var(--est-em-soft)` | 9.30:1 | pass |
| `.est-badge--info` | `var(--est-cy)` | `var(--est-cy-soft)` | 9.07:1 | pass |
| `.est-badge--warn` | `var(--est-am)` | `var(--est-am-soft)` | 9.04:1 | pass |
| `.est-badge--pu` | `var(--est-pu)` | `var(--est-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.est-btn` | `var(--est-fg)` | `var(--est-panel-2)` | 15.55:1 | pass |
| `.est-btn--primary` | `var(--est-em)` | `var(--est-em-soft)` | 9.30:1 | pass |
| `.est-chip` | `var(--est-fg-2)` | `var(--est-panel)` | 11.72:1 | pass |
| `.est-chip[aria-pressed="true"]` | `var(--est-cy)` | `var(--est-cy-soft)` | 9.07:1 | pass |
| `.est-field input[type="search"]` | `var(--est-fg)` | `var(--est-bg)` | 17.73:1 | pass |
| `.est-cli-cmd` | `var(--est-fg)` | `var(--est-bg)` | 17.73:1 | pass |
| `.est-cli-copy` | `var(--est-fg)` | `var(--est-panel-3)` | 14.39:1 | pass |
| `.est-table th` | `var(--est-fg)` | `var(--est-panel-3)` | 14.39:1 | pass |
| `body` | `#111` | `#fff` | 18.88:1 | pass |
| `.est-print-table th` | `#111` | `#eee` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/exec-brief-grant-evidence-budget-lab.css`
Backdrop token: `--ebg-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--ebg-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.ebg-skip` | `var(--ebg-bg)` | `var(--ebg-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.ebg-nav-links a:hover` | `var(--ebg-fg)` | `var(--ebg-panel-2)` | 16.19:1 | pass |
| `.ebg-nav-links a[aria-current="page"]` | `var(--ebg-fg)` | `var(--ebg-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.ebg-offline-pill` | `var(--ebg-em)` | `var(--ebg-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.ebg-lede code` | `var(--ebg-cy)` | `var(--ebg-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.ebg-provenance-note` | `var(--ebg-fg-2)` | `var(--ebg-panel)` | 14.03:1 | pass |
| `.ebg-tab` | `var(--ebg-fg-2)` | `var(--ebg-panel)` | 14.03:1 | pass |
| `.ebg-tab:hover` | `var(--ebg-fg)` | `var(--ebg-panel-2)` | 16.19:1 | pass |
| `.ebg-tab[aria-selected="true"]` | `var(--ebg-fg)` | `var(--ebg-panel-3)` | 14.39:1 | pass |
| `.ebg-badge` | `var(--ebg-fg)` | `var(--ebg-panel-2)` | 16.19:1 | pass |
| `.ebg-badge--ok` | `var(--ebg-em)` | `var(--ebg-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.ebg-badge--warn` | `var(--ebg-am)` | `var(--ebg-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.ebg-badge--cy` | `var(--ebg-cy)` | `var(--ebg-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.ebg-badge--pu` | `var(--ebg-pu)` | `var(--ebg-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.ebg-btn` | `var(--ebg-fg)` | `var(--ebg-panel-2)` | 16.19:1 | pass |
| `.ebg-btn--primary` | `var(--ebg-em)` | `var(--ebg-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.ebg-btn--primary:hover` | `var(--ebg-bg)` | `var(--ebg-em)` | 6.44:1 | F2_pair_below_aaa |
| `.ebg-chip` | `var(--ebg-fg-2)` | `var(--ebg-panel-2)` | 13.40:1 | pass |
| `.ebg-chip:hover` | `var(--ebg-fg)` | `var(--ebg-panel-3)` | 14.39:1 | pass |
| `.ebg-chip[aria-pressed="true"]` | `var(--ebg-fg)` | `var(--ebg-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.ebg-field input[type="search"]` | `var(--ebg-fg)` | `var(--ebg-bg)` | 17.74:1 | pass |
| `.ebg-cli-cmd` | `var(--ebg-fg-2)` | `var(--ebg-bg)` | 14.68:1 | pass |
| `.ebg-copy-btn` | `var(--ebg-fg)` | `var(--ebg-panel-3)` | 14.39:1 | pass |
| `.ebg-details summary` | `var(--ebg-fg)` | `var(--ebg-panel-3)` | 14.39:1 | pass |
| `.ebg-table th` | `var(--ebg-fg)` | `var(--ebg-panel-3)` | 14.39:1 | pass |
| `body` | `var(--ebg-fg)` | `var(--ebg-bg)` | 17.74:1 | pass |
| `.ebg-print-table th` | `var(--ebg-fg)` | `var(--ebg-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/gf-atk.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 6

## Findings

_No findings._

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.gfa-stat` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.gfa-seg button` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.gfa-seg button[aria-pressed="true"]` | `var(--fg)` | `var(--panel)` | 18.88:1 | pass |
| `.gfa-search` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.gfa-chip` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |
| `.gfa-census` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 6

## Census (no ratio possible)

- `bg_unresolved:none` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/grounding-overlay-lab.css`
Backdrop token: `--gol-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 33

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 4 |
| `F3_translucent_bg_measured` | 14 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--gol-fg)` | `radial-gradient(960px 440px at 8% -5%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.gol-skip` | `var(--gol-bg)` | `var(--gol-cy)` | 11.46:1 | pass |
| `.gol-nav-links a:hover` | `var(--gol-fg)` | `var(--gol-panel-2)` | 15.55:1 | pass |
| `.gol-nav-links a[aria-current="page"]` | `var(--gol-cy)` | `var(--gol-cy-soft)` | 9.07:1 | pass |
| `.gol-offline-pill` | `var(--gol-fg-2)` | `var(--gol-panel)` | 11.38:1 | pass |
| `.gol-lede code` | `var(--gol-fg)` | `var(--gol-panel-2)` | 15.55:1 | pass |
| `.gol-tab` | `var(--gol-fg-2)` | `var(--gol-panel)` | 11.38:1 | pass |
| `.gol-tab:hover` | `var(--gol-fg)` | `var(--gol-panel-2)` | 15.55:1 | pass |
| `.gol-tab[aria-selected="true"]` | `var(--gol-fg)` | `linear-gradient(180deg, rgba(58, 214, 242, 0.16) 0%, var(--g` | 15.55:1 | pass |
| `.gol-panel-head code` | `var(--gol-fg)` | `var(--gol-panel-2)` | 15.55:1 | pass |
| `.gol-badge` | `var(--gol-fg-2)` | `var(--gol-panel-2)` | 10.69:1 | pass |
| `.gol-badge--synthetic` | `var(--gol-am)` | `var(--gol-am-soft)` | 9.04:1 | pass |
| `.gol-badge--audit` | `var(--gol-pu)` | `var(--gol-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.gol-badge--sample` | `var(--gol-cy)` | `var(--gol-cy-soft)` | 9.07:1 | pass |
| `.gol-badge--pass` | `var(--gol-em)` | `var(--gol-em-soft)` | 9.30:1 | pass |
| `.gol-badge--fail` | `var(--gol-rd)` | `var(--gol-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.gol-btn` | `var(--gol-fg)` | `var(--gol-panel-2)` | 15.55:1 | pass |
| `.gol-btn--primary` | `var(--gol-cy)` | `var(--gol-cy-soft)` | 9.07:1 | pass |
| `.gol-btn--primary:hover` | `var(--gol-fg)` | `rgba(58, 214, 242, 0.24)` | 10.85:1 | pass |
| `.gol-sub code` | `var(--gol-fg)` | `var(--gol-panel-3)` | 14.56:1 | pass |
| `.gol-chip` | `var(--gol-fg-2)` | `var(--gol-panel)` | 11.38:1 | pass |
| `.gol-chip[aria-pressed="true"]` | `var(--gol-cy)` | `var(--gol-cy-soft)` | 9.07:1 | pass |
| `.gol-chip--em[aria-pressed="true"]` | `var(--gol-em)` | `var(--gol-em-soft)` | 9.30:1 | pass |
| `.gol-chip--am[aria-pressed="true"]` | `var(--gol-am)` | `var(--gol-am-soft)` | 9.04:1 | pass |
| `.gol-chip--pu[aria-pressed="true"]` | `var(--gol-pu)` | `var(--gol-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.gol-chip--rd[aria-pressed="true"]` | `var(--gol-rd)` | `var(--gol-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.gol-detail-box` | `var(--gol-fg-2)` | `var(--gol-panel)` | 11.38:1 | pass |
| `.gol-caveat` | `var(--gol-fg-2)` | `var(--gol-am-soft)` | 9.66:1 | pass |
| `.gol-table th` | `var(--gol-fg)` | `var(--gol-panel-3)` | 14.56:1 | pass |
| `.gol-repro-head` | `var(--gol-fg-2)` | `var(--gol-panel-3)` | 10.01:1 | pass |
| `.gol-foot a:hover` | `var(--gol-cy)` | `var(--gol-panel-2)` | 10.05:1 | pass |
| `html,
  body` | `#111` | `#fff` | 18.88:1 | pass |
| `.gol-hero,
  .gol-panel,
  .gol-card,
  .gol-chart-wrap,
  .gol-kpi,
  .gol-detail-box,
  .gol-stat` | `#111` | `#fff` | 18.88:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 29

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/h3-clip-showcase.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 16

## Findings

| law | count |
| --- | --- |
| `F3_translucent_bg_measured` | 1 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.hs-shell` | `#e8eef7` | `#0a0f17` | 16.46:1 | pass |
| `.hs-skip:focus` | `#08110b` | `#4ade80` | 11.00:1 | pass |
| `.hs-chip,.hs-btn` | `#dbe6f5` | `#142033` | 12.96:1 | pass |
| `.hs-chip.is-active` | `#d1fae5` | `#173a2b` | 11.04:1 | pass |
| `.hs-search` | `#e8eef7` | `#0a111c` | 16.22:1 | pass |
| `.hs-kind` | `#cbd5e1` | `#111c2b` | 11.55:1 | pass |
| `.hs-kind.is-h3` | `#bbf7d0` | `#0d2a1f` | 12.67:1 | pass |
| `.hs-kind.is-slot` | `#fde68a` | `#2a1d07` | 13.20:1 | pass |
| `.hs-kind.is-promo` | `#bae6fd` | `#0c2233` | 12.25:1 | pass |
| `.hs-play-btn` | `#d1fae5` | `rgba(10,17,28,.86)` | 11.33:1 | pass |
| `.hs-fallback-mark` | `#4ade80` | `#0d2a1f` | 8.81:1 | pass |
| `.hs-sb-btn` | `#d1fae5` | `#0d2a1f` | 13.54:1 | pass |
| `.hs-link` | `#cbd5e1` | `#111c2b` | 11.55:1 | pass |
| `.hs-btn-primary` | `#d1fae5` | `#0d2a1f` | 13.54:1 | pass |
| `.hs-beat` | `#cbd5e1` | `#111c2b` | 11.55:1 | pass |
| `.hs-beat.is-active` | `#e0f2fe` | `#10283b` | 13.18:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 16

## Census (no ratio possible)

- `bg_unresolved:radial-gradient` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/h3t.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 1

## Findings

_No findings._

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.h3t-seg button[aria-pressed="true"]` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 1

## Census (no ratio possible)

- `fg_unresolved:inherit` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/hallucination-frontier-lab.css`
Backdrop token: `--hfl-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 31

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 4 |
| `F3_translucent_bg_measured` | 15 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--hfl-fg)` | `radial-gradient(960px 440px at 8% -5%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.hfl-skip` | `var(--hfl-bg)` | `var(--hfl-cy)` | 11.46:1 | pass |
| `.hfl-nav-links a:hover` | `var(--hfl-fg)` | `var(--hfl-panel-2)` | 15.55:1 | pass |
| `.hfl-nav-links a[aria-current="page"]` | `var(--hfl-cy)` | `var(--hfl-cy-soft)` | 9.07:1 | pass |
| `.hfl-offline-pill` | `var(--hfl-fg-3)` | `var(--hfl-panel)` | 7.44:1 | pass |
| `.hfl-lede code` | `var(--hfl-cy)` | `var(--hfl-panel-3)` | 9.41:1 | pass |
| `.hfl-tab` | `var(--hfl-fg-2)` | `var(--hfl-panel)` | 11.38:1 | pass |
| `.hfl-tab:hover` | `var(--hfl-fg)` | `var(--hfl-panel-2)` | 15.55:1 | pass |
| `.hfl-badge` | `var(--hfl-fg-2)` | `var(--hfl-panel-2)` | 10.69:1 | pass |
| `.hfl-badge--synthetic` | `var(--hfl-pu)` | `var(--hfl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.hfl-badge--sample` | `var(--hfl-cy)` | `var(--hfl-cy-soft)` | 9.07:1 | pass |
| `.hfl-badge--pass` | `var(--hfl-em)` | `var(--hfl-em-soft)` | 9.30:1 | pass |
| `.hfl-badge--warn` | `var(--hfl-am)` | `var(--hfl-am-soft)` | 9.04:1 | pass |
| `.hfl-btn` | `var(--hfl-fg)` | `var(--hfl-panel-2)` | 15.55:1 | pass |
| `.hfl-btn--primary` | `var(--hfl-cy)` | `var(--hfl-cy-soft)` | 9.07:1 | pass |
| `.hfl-chip` | `var(--hfl-fg-2)` | `var(--hfl-panel-3)` | 10.01:1 | pass |
| `.hfl-chip[aria-pressed="true"]` | `var(--hfl-cy)` | `var(--hfl-cy-soft)` | 9.07:1 | pass |
| `.hfl-chip--em[aria-pressed="true"]` | `var(--hfl-em)` | `var(--hfl-em-soft)` | 9.30:1 | pass |
| `.hfl-chip--am[aria-pressed="true"]` | `var(--hfl-am)` | `var(--hfl-am-soft)` | 9.04:1 | pass |
| `.hfl-chip--rd[aria-pressed="true"]` | `var(--hfl-rd)` | `var(--hfl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.hfl-chip--pu[aria-pressed="true"]` | `var(--hfl-pu)` | `var(--hfl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.hfl-detail-box` | `var(--hfl-fg-2)` | `var(--hfl-panel-3)` | 10.01:1 | pass |
| `.hfl-caveat` | `var(--hfl-fg-2)` | `var(--hfl-am-soft)` | 9.66:1 | pass |
| `.hfl-pill--tp` | `var(--hfl-em)` | `var(--hfl-em-soft)` | 9.30:1 | pass |
| `.hfl-pill--fp` | `var(--hfl-am)` | `var(--hfl-am-soft)` | 9.04:1 | pass |
| `.hfl-pill--fn` | `var(--hfl-rd)` | `var(--hfl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.hfl-table-details summary` | `var(--hfl-fg-2)` | `var(--hfl-panel-3)` | 10.01:1 | pass |
| `body` | `#000` | `#fff` | 21.00:1 | pass |
| `.hfl-mini-card` | `#eef2f8` | `#0e131c` | 16.56:1 | pass |
| `.hfl-detail-box` | `#111` | `#fff` | 18.88:1 | pass |
| `.hfl-badge` | `#000 !important` | `#f2f2f2 !important` | 18.76:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 27

## Census (no ratio possible)

- `bg_unresolved:linear-gradient` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/hglt.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 1

## Findings

_No findings._

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.hglt-seg button[aria-pressed="true"]` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 1

## Census (no ratio possible)

- `fg_unresolved:inherit` x 2

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/hook12.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 0

## Findings

_No findings._

## Pairs

_No fg+bg pair declares both sides._

## Advisories (rc-neutral)

_None._

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/img-policy-budget-canonical-csp-videoobject-lab.css`
Backdrop token: `--ipb-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 27

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 8 |
| `F2_pair_below_aaa` | 3 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--ipb-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.ipb-skip` | `var(--ipb-bg)` | `var(--ipb-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.ipb-nav-links a:hover` | `var(--ipb-fg)` | `var(--ipb-panel-2)` | 16.19:1 | pass |
| `.ipb-nav-links a[aria-current="page"]` | `var(--ipb-fg)` | `var(--ipb-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.ipb-offline-pill` | `var(--ipb-em)` | `var(--ipb-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.ipb-lede code` | `var(--ipb-cy)` | `var(--ipb-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.ipb-provenance-note` | `var(--ipb-fg-2)` | `var(--ipb-panel)` | 14.03:1 | pass |
| `.ipb-tab` | `var(--ipb-fg-2)` | `var(--ipb-panel)` | 14.03:1 | pass |
| `.ipb-tab:hover` | `var(--ipb-fg)` | `var(--ipb-panel-2)` | 16.19:1 | pass |
| `.ipb-tab[aria-selected="true"]` | `var(--ipb-fg)` | `var(--ipb-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.ipb-badge` | `var(--ipb-fg)` | `var(--ipb-panel-2)` | 16.19:1 | pass |
| `.ipb-badge-ok` | `var(--ipb-em)` | `var(--ipb-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.ipb-badge-cy` | `var(--ipb-cy)` | `var(--ipb-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.ipb-badge-am` | `var(--ipb-am)` | `var(--ipb-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.ipb-badge-pu` | `var(--ipb-pu)` | `var(--ipb-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.ipb-btn` | `var(--ipb-fg)` | `var(--ipb-panel-2)` | 16.19:1 | pass |
| `.ipb-btn-primary` | `var(--ipb-em)` | `var(--ipb-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.ipb-btn-primary:hover` | `var(--ipb-fg)` | `var(--ipb-panel-3)` | 14.39:1 | pass |
| `.ipb-chip` | `var(--ipb-fg-2)` | `var(--ipb-panel-3)` | 11.91:1 | pass |
| `.ipb-chip[aria-pressed="true"]` | `var(--ipb-fg)` | `var(--ipb-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.ipb-field input` | `var(--ipb-fg)` | `var(--ipb-bg)` | 17.74:1 | pass |
| `.ipb-cli-cmd` | `var(--ipb-fg)` | `var(--ipb-bg)` | 17.74:1 | pass |
| `.ipb-copy-btn` | `var(--ipb-fg)` | `var(--ipb-panel-3)` | 14.39:1 | pass |
| `.ipb-details summary` | `var(--ipb-fg)` | `var(--ipb-panel-3)` | 14.39:1 | pass |
| `.ipb-table th` | `var(--ipb-fg)` | `var(--ipb-panel-3)` | 14.39:1 | pass |
| `body` | `var(--ipb-fg)` | `var(--ipb-bg)` | 17.74:1 | pass |
| `.ipb-print-table th` | `var(--ipb-fg)` | `var(--ipb-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 16

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/inference-economics-lab.css`
Backdrop token: `--iel-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 3 |
| `F3_translucent_bg_measured` | 9 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--iel-fg)` | `radial-gradient(960px 440px at 8% -6%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.iel-skip` | `var(--iel-bg)` | `var(--iel-cy)` | 11.46:1 | pass |
| `.iel-nav a:hover` | `var(--iel-fg)` | `var(--iel-panel-2)` | 15.55:1 | pass |
| `.iel-nav a[aria-current="page"]` | `var(--iel-em)` | `var(--iel-em-soft)` | 9.30:1 | pass |
| `.iel-nav .ss-trigger` | `var(--iel-fg-2)` | `var(--iel-panel-2)` | 10.69:1 | pass |
| `.iel-offline-pill` | `var(--iel-fg-3)` | `var(--iel-panel)` | 7.44:1 | pass |
| `.iel-lede code` | `var(--iel-em)` | `var(--iel-panel-2)` | 10.34:1 | pass |
| `.iel-tab` | `var(--iel-fg-2)` | `var(--iel-panel)` | 11.38:1 | pass |
| `.iel-tab:hover` | `var(--iel-fg)` | `var(--iel-panel-2)` | 15.55:1 | pass |
| `.iel-tab[aria-selected="true"]` | `var(--iel-fg)` | `var(--iel-panel-3)` | 14.56:1 | pass |
| `.iel-panel-head code,
.iel-sub code,
.iel-caveat code,
.iel-detail-box code` | `var(--iel-cy)` | `var(--iel-panel-2)` | 10.05:1 | pass |
| `.iel-badge--synthetic` | `var(--iel-pu)` | `var(--iel-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.iel-badge--sample` | `var(--iel-fg-2)` | `var(--iel-panel-2)` | 10.69:1 | pass |
| `.iel-badge--pass` | `var(--iel-em)` | `var(--iel-em-soft)` | 9.30:1 | pass |
| `.iel-badge--warn` | `var(--iel-am)` | `var(--iel-am-soft)` | 9.04:1 | pass |
| `.iel-badge--fail` | `var(--iel-rd)` | `var(--iel-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.iel-btn` | `var(--iel-fg)` | `var(--iel-panel-2)` | 15.55:1 | pass |
| `.iel-btn--primary` | `var(--iel-em)` | `var(--iel-em-soft)` | 9.30:1 | pass |
| `.iel-input` | `var(--iel-fg)` | `var(--iel-bg)` | 17.73:1 | pass |
| `.iel-chip` | `var(--iel-fg-2)` | `var(--iel-panel-3)` | 10.01:1 | pass |
| `.iel-chip[aria-pressed="true"]` | `var(--iel-em)` | `var(--iel-em-soft)` | 9.30:1 | pass |
| `.iel-chip--cy[aria-pressed="true"]` | `var(--iel-cy)` | `var(--iel-cy-soft)` | 9.07:1 | pass |
| `.iel-detail-box` | `var(--iel-fg-2)` | `var(--iel-bg)` | 12.19:1 | pass |
| `.iel-model-pill` | `var(--iel-fg-2)` | `var(--iel-panel)` | 11.38:1 | pass |
| `.iel-caveat` | `var(--iel-fg)` | `var(--iel-am-soft)` | 14.05:1 | pass |
| `.iel-table th` | `var(--iel-fg-3)` | `var(--iel-panel-3)` | 6.54:1 | F2_pair_below_aaa |
| `html,
  body` | `#0f172a !important` | `#ffffff !important` | 17.85:1 | pass |
| `.iel-stat,
  .iel-panel,
  .iel-card,
  .iel-kpi,
  .iel-detail-box,
  .iel-table-details,
  .iel-caveat` | `#0f172a !important` | `#ffffff !important` | 17.85:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 25

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/jdc-card.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 3

## Findings

_No findings._

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.jdc-card` | `#e6ecf7` | `#121a2e` | 14.60:1 | pass |
| `.jdc-badge-block` | `#ff8b8b` | `#3b1420` | 7.13:1 | pass |
| `.jdc-btn` | `#e6ecf7` | `#1b2a4d` | 11.92:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 3

## Census (no ratio possible)

- `bg_unresolved:transparent` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/joc.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 6

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.joc-badge-pass` | `#14532d` | `#d9f2df` | 7.69:1 | pass |
| `.joc-badge-warn` | `#7c4a03` | `#fdeccc` | 6.36:1 | F2_pair_below_aaa |
| `.joc-badge-block` | `#7f1d1d` | `#fbdcdc` | 7.81:1 | pass |
| `.joc-sess button` | `var(--fg2, #c2cbda)` | `var(--panel2, #1a2029)` | 10.02:1 | pass |
| `.joc-sess button[aria-pressed="true"]` | `var(--bg, #0b0d12)` | `var(--accent, #5b9dff)` | 7.14:1 | pass |
| `.joc-spec` | `var(--fg2, #c2cbda)` | `var(--panel2, #1a2029)` | 10.02:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 5

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/jsonld-sitemap-readability-lab.css`
Backdrop token: `--jsr-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 8 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--jsr-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.jsr-skip` | `var(--jsr-bg)` | `var(--jsr-cy)` | 11.46:1 | pass |
| `.jsr-nav-links a:hover` | `var(--jsr-fg)` | `var(--jsr-panel-2)` | 15.55:1 | pass |
| `.jsr-nav-links a[aria-current="page"]` | `var(--jsr-em)` | `var(--jsr-em-soft)` | 9.30:1 | pass |
| `.jsr-offline-pill` | `var(--jsr-em)` | `var(--jsr-panel)` | 11.02:1 | pass |
| `.jsr-lede code` | `var(--jsr-cy)` | `var(--jsr-panel-2)` | 10.05:1 | pass |
| `.jsr-census-note` | `var(--jsr-fg-3)` | `var(--jsr-panel)` | 7.80:1 | pass |
| `.jsr-tab` | `var(--jsr-fg-2)` | `var(--jsr-panel)` | 11.72:1 | pass |
| `.jsr-tab:hover` | `var(--jsr-fg)` | `var(--jsr-panel-2)` | 15.55:1 | pass |
| `.jsr-tab[aria-selected="true"]` | `var(--jsr-fg)` | `linear-gradient(180deg, var(--jsr-em-soft), var(--jsr-panel-` | 13.99:1 | pass |
| `.jsr-panel-head code` | `var(--jsr-cy)` | `var(--jsr-panel-2)` | 10.05:1 | pass |
| `.jsr-badge--ok` | `var(--jsr-em)` | `var(--jsr-em-soft)` | 9.30:1 | pass |
| `.jsr-badge--info` | `var(--jsr-cy)` | `var(--jsr-cy-soft)` | 9.07:1 | pass |
| `.jsr-badge--warn` | `var(--jsr-am)` | `var(--jsr-am-soft)` | 9.04:1 | pass |
| `.jsr-badge--pu` | `var(--jsr-pu)` | `var(--jsr-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.jsr-btn` | `var(--jsr-fg)` | `var(--jsr-panel-2)` | 15.55:1 | pass |
| `.jsr-btn--primary` | `var(--jsr-em)` | `var(--jsr-em-soft)` | 9.30:1 | pass |
| `.jsr-chip` | `var(--jsr-fg-2)` | `var(--jsr-panel)` | 11.72:1 | pass |
| `.jsr-chip[aria-pressed="true"]` | `var(--jsr-cy)` | `var(--jsr-cy-soft)` | 9.07:1 | pass |
| `.jsr-field input[type="search"]` | `var(--jsr-fg)` | `var(--jsr-bg)` | 17.73:1 | pass |
| `.jsr-cli-cmd` | `var(--jsr-fg)` | `var(--jsr-bg)` | 17.73:1 | pass |
| `.jsr-cli-copy` | `var(--jsr-fg)` | `var(--jsr-panel-3)` | 14.39:1 | pass |
| `.jsr-table th` | `var(--jsr-fg)` | `var(--jsr-panel-3)` | 14.39:1 | pass |
| `body` | `#111` | `#fff` | 18.88:1 | pass |
| `.jsr-print-table th` | `#111` | `#eee` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/jsonld-social-schema-lab.css`
Backdrop token: `--jss-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 9 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--jss-fg)` | `radial-gradient(960px 440px at 10% -4%, rgba(58, 214, 242, 0` | 17.73:1 | pass |
| `.jss-skip` | `var(--jss-bg)` | `var(--jss-cy)` | 11.46:1 | pass |
| `.jss-nav-links a:hover` | `var(--jss-fg)` | `var(--jss-panel-2)` | 15.55:1 | pass |
| `.jss-nav-links a[aria-current="page"]` | `var(--jss-cy)` | `var(--jss-cy-soft)` | 9.07:1 | pass |
| `.jss-offline-pill` | `var(--jss-em)` | `var(--jss-em-soft)` | 9.30:1 | pass |
| `.jss-lede code` | `var(--jss-fg)` | `var(--jss-panel-2)` | 15.55:1 | pass |
| `.jss-tab` | `var(--jss-fg-2)` | `var(--jss-panel)` | 11.72:1 | pass |
| `.jss-tab:hover` | `var(--jss-fg)` | `var(--jss-panel-2)` | 15.55:1 | pass |
| `.jss-tab[aria-selected="true"]` | `var(--jss-fg)` | `var(--jss-cy-soft)` | 14.04:1 | pass |
| `.jss-panel-head code` | `var(--jss-fg)` | `var(--jss-panel-2)` | 15.55:1 | pass |
| `.jss-badge--audit` | `var(--jss-cy)` | `var(--jss-cy-soft)` | 9.07:1 | pass |
| `.jss-badge--ok` | `var(--jss-em)` | `var(--jss-em-soft)` | 9.30:1 | pass |
| `.jss-badge--warn` | `var(--jss-am)` | `var(--jss-am-soft)` | 9.04:1 | pass |
| `.jss-badge--info` | `var(--jss-pu)` | `var(--jss-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.jss-btn` | `var(--jss-fg)` | `var(--jss-panel-2)` | 15.55:1 | pass |
| `.jss-btn--primary` | `var(--jss-em)` | `var(--jss-em-soft)` | 9.30:1 | pass |
| `.jss-btn--primary:hover` | `var(--jss-bg)` | `var(--jss-em)` | 11.79:1 | pass |
| `.jss-chip` | `var(--jss-fg-2)` | `var(--jss-panel-2)` | 11.01:1 | pass |
| `.jss-chip[aria-pressed="true"]` | `var(--jss-cy)` | `var(--jss-cy-soft)` | 9.07:1 | pass |
| `.jss-field input[type="search"]` | `var(--jss-fg)` | `var(--jss-bg)` | 17.73:1 | pass |
| `.jss-cli-cmd` | `var(--jss-em)` | `var(--jss-bg)` | 11.79:1 | pass |
| `.jss-table caption` | `var(--jss-fg-3)` | `var(--jss-panel)` | 7.80:1 | pass |
| `.jss-table thead th` | `var(--jss-fg-2)` | `var(--jss-panel)` | 11.72:1 | pass |
| `html,
  body` | `#111111 !important` | `#ffffff !important` | 18.88:1 | pass |
| `.jss-print-table thead th` | `#111111 !important` | `#eeeeee !important` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

- `bg_unresolved:transparent` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/judge-drift-lab.css`
Backdrop token: `--jdl-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 24

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 3 |
| `F3_translucent_bg_measured` | 9 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--jdl-fg)` | `radial-gradient(980px 440px at 8% -6%, rgba(183, 148, 255, 0` | 17.73:1 | pass |
| `.jdl-skip` | `var(--jdl-bg)` | `var(--jdl-cy)` | 11.46:1 | pass |
| `.jdl-nav a:hover` | `var(--jdl-fg)` | `var(--jdl-panel-2)` | 15.55:1 | pass |
| `.jdl-nav a[aria-current="page"]` | `var(--jdl-cy)` | `var(--jdl-cy-soft)` | 9.07:1 | pass |
| `.jdl-nav .ss-trigger` | `var(--jdl-fg-2)` | `var(--jdl-panel-2)` | 10.69:1 | pass |
| `.jdl-offline-pill` | `var(--jdl-fg-3)` | `var(--jdl-panel)` | 7.44:1 | pass |
| `.jdl-lede code` | `var(--jdl-em)` | `var(--jdl-panel-2)` | 10.34:1 | pass |
| `.jdl-tab` | `var(--jdl-fg-2)` | `var(--jdl-panel)` | 11.38:1 | pass |
| `.jdl-tab:hover` | `var(--jdl-fg)` | `var(--jdl-panel-2)` | 15.55:1 | pass |
| `.jdl-tab[aria-selected="true"]` | `var(--jdl-fg)` | `var(--jdl-panel-3)` | 14.56:1 | pass |
| `.jdl-panel-head code,
.jdl-sub code,
.jdl-caveat code,
.jdl-detail-box code` | `var(--jdl-cy)` | `var(--jdl-panel-2)` | 10.05:1 | pass |
| `.jdl-badge--synthetic` | `var(--jdl-pu)` | `var(--jdl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.jdl-badge--sample` | `var(--jdl-fg-2)` | `var(--jdl-panel-2)` | 10.69:1 | pass |
| `.jdl-badge--pass` | `var(--jdl-em)` | `var(--jdl-em-soft)` | 9.30:1 | pass |
| `.jdl-badge--warn` | `var(--jdl-am)` | `var(--jdl-am-soft)` | 9.04:1 | pass |
| `.jdl-badge--fail` | `var(--jdl-rd)` | `var(--jdl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.jdl-btn` | `var(--jdl-fg)` | `var(--jdl-panel-2)` | 15.55:1 | pass |
| `.jdl-btn--primary` | `var(--jdl-cy)` | `var(--jdl-cy-soft)` | 9.07:1 | pass |
| `.jdl-chip` | `var(--jdl-fg-2)` | `var(--jdl-panel-3)` | 10.01:1 | pass |
| `.jdl-chip[aria-pressed="true"]` | `var(--jdl-cy)` | `var(--jdl-cy-soft)` | 9.07:1 | pass |
| `.jdl-chip--em[aria-pressed="true"]` | `var(--jdl-em)` | `var(--jdl-em-soft)` | 9.30:1 | pass |
| `.jdl-detail-box` | `var(--jdl-fg-2)` | `var(--jdl-bg)` | 12.19:1 | pass |
| `.jdl-caveat` | `var(--jdl-fg)` | `var(--jdl-am-soft)` | 14.05:1 | pass |
| `.jdl-table th` | `var(--jdl-fg-3)` | `var(--jdl-panel-3)` | 6.54:1 | F2_pair_below_aaa |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 21

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/kappa-calculator.css`
Backdrop token: `--l-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F3_translucent_bg_measured` | 13 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--l-fg)` | `radial-gradient(900px 420px at 14% -8%, rgba(58, 214, 242, 0` | 17.73:1 | pass |
| `.kc-nav a:hover` | `var(--l-fg)` | `var(--l-panel-2)` | 15.55:1 | pass |
| `.kc-privacy-pill` | `var(--l-em)` | `var(--l-em-soft)` | 9.30:1 | pass |
| `.kc-privacy-banner` | `var(--l-fg)` | `rgba(62, 224, 168, 0.07)` | 16.13:1 | pass |
| `.kc-preset-btn` | `var(--l-fg)` | `var(--l-panel-2)` | 15.55:1 | pass |
| `.kc-mode-btn` | `var(--l-fg-2)` | `var(--l-panel-2)` | 10.02:1 | pass |
| `.kc-mode-btn:hover` | `var(--l-fg)` | `var(--l-panel-3)` | 14.56:1 | pass |
| `.kc-mode-btn[aria-pressed="true"]` | `var(--l-fg)` | `var(--l-cy-soft)` | 14.36:1 | pass |
| `.kc-textarea` | `var(--l-fg)` | `var(--l-bg-2)` | 17.20:1 | pass |
| `.kc-input` | `var(--l-fg)` | `var(--l-bg-2)` | 17.20:1 | pass |
| `.kc-btn` | `var(--l-fg)` | `var(--l-panel-2)` | 15.55:1 | pass |
| `.kc-btn-primary` | `var(--l-em)` | `var(--l-em-soft)` | 9.30:1 | pass |
| `.kc-btn-primary:hover` | `var(--l-fg)` | `rgba(62, 224, 168, 0.22)` | 11.38:1 | pass |
| `.kc-badge` | `var(--l-em)` | `var(--l-em-soft)` | 9.30:1 | pass |
| `.kc-badge.is-warn` | `var(--l-am)` | `var(--l-am-soft)` | 9.04:1 | pass |
| `.kc-badge.is-bad` | `var(--l-danger)` | `var(--l-danger-soft)` | 8.27:1 | pass |
| `.kc-badge.is-info` | `var(--l-cy)` | `var(--l-cy-soft)` | 9.28:1 | pass |
| `.kc-alert` | `var(--l-fg-2)` | `var(--l-panel-2)` | 10.02:1 | pass |
| `.kc-alert.is-degenerate` | `var(--l-fg)` | `var(--l-am-soft)` | 14.05:1 | pass |
| `.kc-alert.is-paradox` | `var(--l-fg)` | `var(--l-cy-soft)` | 14.36:1 | pass |
| `.kc-summary-table thead th` | `var(--l-fg-2)` | `var(--l-panel-2)` | 10.02:1 | pass |
| `.kc-summary-table tbody th` | `var(--l-fg-2)` | `var(--l-panel-2)` | 10.02:1 | pass |
| `.kc-summary-table td.is-diag` | `var(--l-em)` | `rgba(62, 224, 168, 0.08)` | 10.54:1 | pass |
| `.kc-err` | `var(--l-danger)` | `var(--l-danger-soft)` | 8.27:1 | pass |
| `.kc-notes` | `var(--l-fg-2)` | `var(--l-panel)` | 10.67:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 25

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/kv-slo-cliff.css`
Backdrop token: `--ksl-bg` (source: own)
Backdrop RGB: `[246.0, 247.0, 251.0]`
Tokens: 1347 · pairs audited: 0

## Findings

_No findings._

## Pairs

_No fg+bg pair declares both sides._

## Advisories (rc-neutral)

_None._

## Census (no ratio possible)

- `fg_unresolved:inherit` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/kv-slo-sim.css`
Backdrop token: `--kvs-bg` (source: own)
Backdrop RGB: `[247.0, 249.0, 252.0]`
Tokens: 1347 · pairs audited: 2

## Findings

_No findings._

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--kvs-fg)` | `var(--kvs-bg)` | 16.94:1 | pass |
| `.kvs-detail` | `var(--kvs-fg2)` | `var(--kvs-panel2)` | 11.35:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 2

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/kvsb-card.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 1

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.kvsb-btn` | `var(--bg)` | `var(--accent)` | 6.70:1 | F2_pair_below_aaa |

## Advisories (rc-neutral)

_None._

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/landing.css`
Backdrop token: `--l-bg` (source: own)
Backdrop RGB: `[238.0, 241.0, 246.0]`
Tokens: 1347 · pairs audited: 58

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 12 |
| `F2_pair_below_aaa` | 16 |
| `F3_translucent_bg_measured` | 17 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body.landing-page` | `var(--l-fg)` | `var(--l-bg)` | 16.86:1 | pass |
| `body.landing-page code` | `var(--l-fg-2)` | `var(--l-panel-3)` | 8.82:1 | pass |
| `body.landing-page .skip-link` | `#04140e` | `var(--l-em)` | 4.62:1 | F2_pair_below_aaa |
| `body.landing-page .nav-links a:hover` | `var(--l-fg)` | `var(--l-panel-3)` | 16.38:1 | pass |
| `body.landing-page .tbtn` | `var(--l-fg-2)` | `var(--l-panel-2)` | 9.56:1 | pass |
| `body.landing-page .tbtn:hover` | `var(--l-fg)` | `var(--l-panel-3)` | 16.38:1 | pass |
| `body.landing-page .btn.nav-ask:hover` | `#04140e` | `var(--l-em)` | 4.62:1 | F2_pair_below_aaa |
| `body.landing-page .eyebrow` | `var(--l-fg-2)` | `var(--l-panel-2)` | 9.56:1 | pass |
| `body.landing-page .btn` | `var(--l-fg)` | `var(--l-panel-2)` | 17.76:1 | pass |
| `body.landing-page .stage-tip` | `var(--l-fg-2)` | `color-mix(in srgb,var(--l-panel) 88%,transparent)` | 10.12:1 | pass |
| `body.landing-page .intro-badge` | `var(--l-muted)` | `var(--l-panel-2)` | 6.39:1 | F2_pair_below_aaa |
| `body.landing-page .intro-tbtn` | `var(--l-fg-2)` | `var(--l-panel-2)` | 9.56:1 | pass |
| `body.landing-page .intro-tbtn[aria-pressed=true]` | `#04140e` | `var(--l-em)` | 4.62:1 | F2_pair_below_aaa |
| `body.landing-page .intro-ch:hover,body.landing-page .intro-ch.active` | `var(--l-em)` | `var(--l-em-soft)` | 3.22:1 | F1_pair_below_aa |
| `body.landing-page .me-pill` | `var(--l-muted)` | `var(--l-panel-2)` | 6.39:1 | F2_pair_below_aaa |
| `body.landing-page .me-pill.active` | `var(--l-am)` | `var(--l-am-soft)` | 3.90:1 | F1_pair_below_aa |
| `body.landing-page .ex-search input` | `var(--l-fg)` | `var(--l-bg-2)` | 18.10:1 | pass |
| `body.landing-page .vbtn.active,body.landing-page .ex-view-btn.active` | `var(--l-fg)` | `var(--l-panel-3)` | 16.38:1 | pass |
| `body.landing-page .lbtn,body.landing-page .fbtn,body.landing-page .cat-btn` | `var(--l-muted)` | `var(--l-panel-2)` | 6.39:1 | F2_pair_below_aaa |
| `body.landing-page .lbtn.active,body.landing-page .fbtn.active,body.landing-page .cat-btn.active` | `var(--l-em)` | `var(--l-em-soft)` | 3.22:1 | F1_pair_below_aa |
| `body.landing-page .compact-summary` | `var(--l-muted)` | `var(--l-panel-2)` | 6.39:1 | F2_pair_below_aaa |
| `body.landing-page .compact-table th` | `var(--l-muted)` | `var(--l-panel-2)` | 6.39:1 | F2_pair_below_aaa |
| `body.landing-page .sys-metrics li` | `var(--l-muted)` | `var(--l-panel-2)` | 6.39:1 | F2_pair_below_aaa |
| `body.landing-page .ss-chip` | `var(--l-fg-2)` | `var(--l-bg-2)` | 9.74:1 | pass |
| `body.landing-page .ht-motion-btn` | `var(--l-muted)` | `var(--l-panel-2)` | 6.39:1 | F2_pair_below_aaa |
| `body.landing-page .ht-pill` | `var(--l-muted)` | `var(--l-panel-2)` | 6.39:1 | F2_pair_below_aaa |
| `body.landing-page .ht-pill.active` | `var(--l-em)` | `var(--l-em-soft)` | 3.22:1 | F1_pair_below_aa |
| `body.landing-page .tldr-card` | `var(--l-muted)` | `var(--l-panel-2)` | 6.39:1 | F2_pair_below_aaa |
| `body.landing-page .tldr-eval-bar` | `var(--l-muted)` | `var(--l-bg-2)` | 6.51:1 | F2_pair_below_aaa |
| `body.landing-page .contact-links a` | `var(--l-fg-2)` | `var(--l-panel-2)` | 9.56:1 | pass |
| `body.landing-page .foot-nav a` | `var(--l-muted)` | `var(--l-panel)` | 6.86:1 | F2_pair_below_aaa |
| `body.landing-page .drawer-close` | `var(--l-fg-2)` | `var(--l-panel-2)` | 9.56:1 | pass |
| `body.landing-page .d-arch li` | `var(--l-fg-2)` | `var(--l-panel-2)` | 9.56:1 | pass |
| `body.landing-page .ask-sug` | `var(--l-muted)` | `var(--l-panel-2)` | 6.39:1 | F2_pair_below_aaa |
| `body.landing-page .ask-form input` | `var(--l-fg)` | `var(--l-bg-2)` | 18.10:1 | pass |
| `body.landing-page` | `#111!important` | `#fff!important` | 18.88:1 | pass |
| `body.landing-page .vp-badge` | `var(--vp-ac,var(--l-em))` | `var(--vp-ac-soft,var(--l-em-soft))` | 3.22:1 | F1_pair_below_aa |
| `body.landing-page .vp-fbtn` | `var(--l-fg-2)` | `var(--l-panel)` | 10.27:1 | pass |
| `body.landing-page .vp-fbtn.active` | `var(--l-em)` | `var(--l-em-soft)` | 3.22:1 | F1_pair_below_aa |
| `body.landing-page .vp-lightbox` | `var(--l-fg)` | `var(--l-panel)` | 19.09:1 | pass |
| `body.landing-page .vp-lb-close` | `var(--l-fg)` | `var(--l-panel-2)` | 17.76:1 | pass |
| `body.landing-page .bento-plain` | `var(--l-fg-2)` | `color-mix(in srgb,var(--l-panel-2) 86%,transparent)` | 9.49:1 | pass |
| `body.landing-page .avatar-mode-pill` | `var(--l-em)` | `var(--l-em-soft)` | 3.22:1 | F1_pair_below_aa |
| `body.landing-page .avatar-room-wrap` | `var(--l-fg-2)` | `var(--l-bg-2)` | 9.74:1 | pass |
| `body.landing-page .rc-tag` | `var(--rc-ac,var(--l-em))` | `var(--rc-soft,var(--l-em-soft))` | 3.22:1 | F1_pair_below_aa |
| `body.landing-page .explainer-meta .ex-chip` | `var(--l-fg)` | `var(--l-cy-soft)` | 14.90:1 | pass |
| `body.landing-page .vlab-pill` | `var(--l-em)` | `var(--l-panel-2)` | 3.81:1 | F1_pair_below_aa |
| `body.landing-page .vlab-btn` | `var(--l-fg-2)` | `var(--l-panel-2)` | 9.56:1 | pass |
| `body.landing-page .vlab-btn.active` | `var(--l-fg)` | `var(--l-em-soft)` | 15.01:1 | pass |
| `body.landing-page .vlab-hit` | `#eef2f8` | `rgba(14,19,28,.86)` | 11.45:1 | pass |
| `body.landing-page .vlab-hit.is-selected` | `#eef2f8` | `rgba(12,32,27,.92)` | 12.24:1 | pass |
| `body.landing-page .vlab-tok` | `var(--l-fg)` | `var(--l-panel-2)` | 17.76:1 | pass |
| `body.landing-page .vlab-verdict.is-block` | `var(--l-ro)` | `rgba(255,122,138,.12)` | 4.08:1 | F1_pair_below_aa |
| `body.landing-page .vlab-verdict.is-allow` | `var(--l-em)` | `var(--l-em-soft)` | 3.22:1 | F1_pair_below_aa |
| `body.landing-page .vlab-stage` | `var(--l-fg-2)` | `var(--l-panel-2)` | 9.56:1 | pass |
| `body.landing-page .vlab-payload mark` | `#ffd5dc` | `rgba(255,122,138,.28)` | 1.07:1 | F1_pair_below_aa |
| `[data-theme=light] body.landing-page .vlab-payload mark` | `#7f1d1d` | `#fee2e2` | 8.20:1 | pass |
| `body.landing-page .owner-link-pending` | `var(--l-muted)` | `var(--l-panel-2)` | 6.39:1 | F2_pair_below_aaa |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 30
- `A2_pair_large_text_aa` x 11

## Census (no ratio possible)

- `bg_unresolved:linear-gradient` x 7
- `bg_unresolved:none` x 1
- `bg_unresolved:transparent` x 2

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/landmark-font-og-print-anchor-governance-lab.css`
Backdrop token: `--lfp-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--lfp-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.lfp-skip` | `var(--lfp-bg)` | `var(--lfp-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.lfp-nav-links a:hover` | `var(--lfp-fg)` | `var(--lfp-panel-2)` | 16.19:1 | pass |
| `.lfp-nav-links a[aria-current="page"]` | `var(--lfp-fg)` | `var(--lfp-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.lfp-offline-pill` | `var(--lfp-em)` | `var(--lfp-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.lfp-lede code` | `var(--lfp-cy)` | `var(--lfp-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.lfp-provenance-note` | `var(--lfp-fg-2)` | `var(--lfp-panel)` | 14.03:1 | pass |
| `.lfp-tab` | `var(--lfp-fg-2)` | `var(--lfp-panel)` | 14.03:1 | pass |
| `.lfp-tab:hover` | `var(--lfp-fg)` | `var(--lfp-panel-2)` | 16.19:1 | pass |
| `.lfp-tab[aria-selected="true"]` | `var(--lfp-fg)` | `var(--lfp-panel-3)` | 14.39:1 | pass |
| `.lfp-badge` | `var(--lfp-fg)` | `var(--lfp-panel-2)` | 16.19:1 | pass |
| `.lfp-badge-ok` | `var(--lfp-em)` | `var(--lfp-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.lfp-badge-warn` | `var(--lfp-am)` | `var(--lfp-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.lfp-badge-cy` | `var(--lfp-cy)` | `var(--lfp-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.lfp-badge-pu` | `var(--lfp-pu)` | `var(--lfp-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.lfp-btn` | `var(--lfp-fg)` | `var(--lfp-panel-2)` | 16.19:1 | pass |
| `.lfp-btn-primary` | `var(--lfp-em)` | `var(--lfp-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.lfp-btn-primary:hover` | `var(--lfp-bg)` | `var(--lfp-em)` | 6.44:1 | F2_pair_below_aaa |
| `.lfp-chip` | `var(--lfp-fg-2)` | `var(--lfp-panel-2)` | 13.40:1 | pass |
| `.lfp-chip:hover` | `var(--lfp-fg)` | `var(--lfp-panel-3)` | 14.39:1 | pass |
| `.lfp-chip[aria-pressed="true"]` | `var(--lfp-fg)` | `var(--lfp-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.lfp-field input[type="search"]` | `var(--lfp-fg)` | `var(--lfp-bg)` | 17.74:1 | pass |
| `.lfp-cli-cmd` | `var(--lfp-fg-2)` | `var(--lfp-bg)` | 14.68:1 | pass |
| `.lfp-copy-btn` | `var(--lfp-fg)` | `var(--lfp-panel-3)` | 14.39:1 | pass |
| `.lfp-details summary` | `var(--lfp-fg)` | `var(--lfp-panel-3)` | 14.39:1 | pass |
| `.lfp-table th` | `var(--lfp-fg)` | `var(--lfp-panel-3)` | 14.39:1 | pass |
| `body` | `var(--lfp-fg)` | `var(--lfp-bg)` | 17.74:1 | pass |
| `.lfp-print-table th` | `var(--lfp-fg)` | `var(--lfp-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/link-social-css-jsonld-og-inventory-lab.css`
Backdrop token: `--lsg-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--lsg-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.lsg-skip` | `var(--lsg-bg)` | `var(--lsg-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.lsg-nav-links a:hover` | `var(--lsg-fg)` | `var(--lsg-panel-2)` | 16.19:1 | pass |
| `.lsg-nav-links a[aria-current="page"]` | `var(--lsg-fg)` | `var(--lsg-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.lsg-offline-pill` | `var(--lsg-em)` | `var(--lsg-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.lsg-lede code` | `var(--lsg-cy)` | `var(--lsg-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.lsg-provenance-note` | `var(--lsg-fg-2)` | `var(--lsg-panel)` | 14.03:1 | pass |
| `.lsg-tab` | `var(--lsg-fg-2)` | `var(--lsg-panel)` | 14.03:1 | pass |
| `.lsg-tab:hover` | `var(--lsg-fg)` | `var(--lsg-panel-2)` | 16.19:1 | pass |
| `.lsg-tab[aria-selected="true"]` | `var(--lsg-fg)` | `var(--lsg-panel-3)` | 14.39:1 | pass |
| `.lsg-badge` | `var(--lsg-fg)` | `var(--lsg-panel-2)` | 16.19:1 | pass |
| `.lsg-badge-ok` | `var(--lsg-em)` | `var(--lsg-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.lsg-badge-warn` | `var(--lsg-am)` | `var(--lsg-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.lsg-badge-cy` | `var(--lsg-cy)` | `var(--lsg-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.lsg-badge-pu` | `var(--lsg-pu)` | `var(--lsg-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.lsg-btn` | `var(--lsg-fg)` | `var(--lsg-panel-2)` | 16.19:1 | pass |
| `.lsg-btn-primary` | `var(--lsg-em)` | `var(--lsg-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.lsg-btn-primary:hover` | `var(--lsg-bg)` | `var(--lsg-em)` | 6.44:1 | F2_pair_below_aaa |
| `.lsg-chip` | `var(--lsg-fg-2)` | `var(--lsg-panel-2)` | 13.40:1 | pass |
| `.lsg-chip:hover` | `var(--lsg-fg)` | `var(--lsg-panel-3)` | 14.39:1 | pass |
| `.lsg-chip[aria-pressed="true"]` | `var(--lsg-fg)` | `var(--lsg-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.lsg-field input[type="search"]` | `var(--lsg-fg)` | `var(--lsg-bg)` | 17.74:1 | pass |
| `.lsg-cli-cmd` | `var(--lsg-fg-2)` | `var(--lsg-bg)` | 14.68:1 | pass |
| `.lsg-copy-btn` | `var(--lsg-fg)` | `var(--lsg-panel-3)` | 14.39:1 | pass |
| `.lsg-details summary` | `var(--lsg-fg)` | `var(--lsg-panel-3)` | 14.39:1 | pass |
| `.lsg-table th` | `var(--lsg-fg)` | `var(--lsg-panel-3)` | 14.39:1 | pass |
| `body` | `var(--lsg-fg)` | `var(--lsg-bg)` | 17.74:1 | pass |
| `.lsg-print-table th` | `var(--lsg-fg)` | `var(--lsg-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/maf-gates.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 0

## Findings

_No findings._

## Pairs

_No fg+bg pair declares both sides._

## Advisories (rc-neutral)

_None._

## Census (no ratio possible)

- `fg_unresolved:inherit` x 4

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/media-font-budget-lab.css`
Backdrop token: `--mfb-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 9 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--mfb-fg)` | `radial-gradient(960px 440px at 10% -4%, rgba(62, 224, 168, 0` | 17.73:1 | pass |
| `.mfb-skip` | `var(--mfb-bg)` | `var(--mfb-cy)` | 11.46:1 | pass |
| `.mfb-nav-links a:hover` | `var(--mfb-fg)` | `var(--mfb-panel-2)` | 15.55:1 | pass |
| `.mfb-nav-links a[aria-current="page"]` | `var(--mfb-cy)` | `var(--mfb-cy-soft)` | 9.07:1 | pass |
| `.mfb-offline-pill` | `var(--mfb-em)` | `var(--mfb-em-soft)` | 9.30:1 | pass |
| `.mfb-lede code` | `var(--mfb-cy)` | `var(--mfb-panel-2)` | 10.05:1 | pass |
| `.mfb-tab` | `var(--mfb-fg-2)` | `var(--mfb-panel)` | 11.72:1 | pass |
| `.mfb-tab:hover` | `var(--mfb-fg)` | `var(--mfb-panel-2)` | 15.55:1 | pass |
| `.mfb-tab[aria-selected="true"]` | `var(--mfb-fg)` | `var(--mfb-cy-soft)` | 14.04:1 | pass |
| `.mfb-badge` | `var(--mfb-fg-2)` | `var(--mfb-panel-2)` | 11.01:1 | pass |
| `.mfb-badge--audit` | `var(--mfb-cy)` | `var(--mfb-cy-soft)` | 9.07:1 | pass |
| `.mfb-badge--ok` | `var(--mfb-em)` | `var(--mfb-em-soft)` | 9.30:1 | pass |
| `.mfb-badge--warn` | `var(--mfb-am)` | `var(--mfb-am-soft)` | 9.04:1 | pass |
| `.mfb-badge--info` | `var(--mfb-pu)` | `var(--mfb-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.mfb-btn` | `var(--mfb-fg)` | `var(--mfb-panel-2)` | 15.55:1 | pass |
| `.mfb-btn--primary` | `var(--mfb-cy)` | `var(--mfb-cy-soft)` | 9.07:1 | pass |
| `.mfb-slider-box` | `var(--mfb-fg-2)` | `var(--mfb-panel-2)` | 11.01:1 | pass |
| `.mfb-field input[type="search"]` | `var(--mfb-fg)` | `var(--mfb-bg)` | 17.73:1 | pass |
| `.mfb-chip` | `var(--mfb-fg-2)` | `var(--mfb-panel-2)` | 11.01:1 | pass |
| `.mfb-chip[aria-pressed="true"]` | `var(--mfb-em)` | `var(--mfb-em-soft)` | 9.30:1 | pass |
| `.mfb-cli-cmd` | `var(--mfb-em)` | `var(--mfb-bg)` | 11.79:1 | pass |
| `.mfb-table caption` | `var(--mfb-fg-3)` | `var(--mfb-panel)` | 7.80:1 | pass |
| `.mfb-table thead th` | `var(--mfb-fg-2)` | `var(--mfb-panel)` | 11.72:1 | pass |
| `html,
  body` | `#111111 !important` | `#ffffff !important` | 18.88:1 | pass |
| `.mfb-print-table thead th` | `#111111 !important` | `#eeeeee !important` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

- `bg_unresolved:transparent` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/media-video-qa-lab.css`
Backdrop token: `--mvq-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 33

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 3 |
| `F3_translucent_bg_measured` | 10 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--mvq-fg)` | `radial-gradient(940px 420px at 8% -4%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.mvq-skip` | `var(--mvq-bg)` | `var(--mvq-cy)` | 11.46:1 | pass |
| `.mvq-nav-links a:hover` | `var(--mvq-fg)` | `var(--mvq-panel-2)` | 15.55:1 | pass |
| `.mvq-nav-links a[aria-current="page"]` | `var(--mvq-fg)` | `var(--mvq-panel-2)` | 15.55:1 | pass |
| `.mvq-nav .ss-trigger` | `var(--mvq-fg)` | `var(--mvq-panel-2)` | 15.55:1 | pass |
| `.mvq-nav .ss-trigger kbd` | `var(--mvq-fg-2)` | `var(--mvq-panel-3)` | 9.89:1 | pass |
| `.mvq-offline-pill` | `var(--mvq-em)` | `var(--mvq-panel)` | 11.02:1 | pass |
| `.mvq-lede code` | `var(--mvq-fg)` | `var(--mvq-panel-2)` | 15.55:1 | pass |
| `.mvq-tab` | `var(--mvq-fg-2)` | `var(--mvq-panel)` | 11.38:1 | pass |
| `.mvq-tab:hover` | `var(--mvq-fg)` | `var(--mvq-panel-2)` | 15.55:1 | pass |
| `.mvq-tab[aria-selected="true"]` | `var(--mvq-fg)` | `var(--mvq-panel-2)` | 15.55:1 | pass |
| `.mvq-badge` | `var(--mvq-fg-2)` | `var(--mvq-panel-2)` | 10.69:1 | pass |
| `.mvq-badge--audit` | `var(--mvq-em)` | `var(--mvq-em-soft)` | 9.30:1 | pass |
| `.mvq-badge--sweep` | `var(--mvq-cy)` | `var(--mvq-cy-soft)` | 9.07:1 | pass |
| `.mvq-badge--synth` | `var(--mvq-am)` | `var(--mvq-am-soft)` | 9.04:1 | pass |
| `.mvq-badge--warn` | `var(--mvq-rd)` | `var(--mvq-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.mvq-badge--sample` | `var(--mvq-pu)` | `var(--mvq-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.mvq-btn,
.mvq-chip` | `var(--mvq-fg-2)` | `var(--mvq-panel-2)` | 10.69:1 | pass |
| `.mvq-btn:hover,
.mvq-chip:hover` | `var(--mvq-fg)` | `var(--mvq-panel-3)` | 14.39:1 | pass |
| `.mvq-btn--primary` | `var(--mvq-fg)` | `var(--mvq-cy-soft)` | 14.04:1 | pass |
| `.mvq-chip[aria-pressed="true"]` | `var(--mvq-fg)` | `var(--mvq-em-soft)` | 13.99:1 | pass |
| `.mvq-input` | `var(--mvq-fg)` | `var(--mvq-bg)` | 17.73:1 | pass |
| `.mvq-detail-box` | `var(--mvq-fg-2)` | `var(--mvq-panel-3)` | 9.89:1 | pass |
| `.mvq-table-details summary::before` | `var(--mvq-cy)` | `var(--mvq-panel-3)` | 9.30:1 | pass |
| `.mvq-table th` | `var(--mvq-fg)` | `var(--mvq-panel-3)` | 14.39:1 | pass |
| `.mvq-pill--ok` | `var(--mvq-em)` | `var(--mvq-em-soft)` | 9.30:1 | pass |
| `.mvq-pill--warn` | `var(--mvq-am)` | `var(--mvq-am-soft)` | 9.04:1 | pass |
| `.mvq-pill--err` | `var(--mvq-rd)` | `var(--mvq-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.mvq-repro-head` | `var(--mvq-fg-2)` | `var(--mvq-panel-2)` | 10.69:1 | pass |
| `.mvq-script-card pre` | `var(--mvq-fg)` | `var(--mvq-panel-2)` | 15.55:1 | pass |
| `html,
  body` | `#111827` | `#ffffff` | 17.74:1 | pass |
| `.mvq-lede code` | `#111827` | `#f3f4f6` | 16.12:1 | pass |
| `.mvq-print-brief th` | `#0f172a` | `#f1f5f9` | 16.30:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 30

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/meta-mcp-firewall-hook.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 0

## Findings

_No findings._

## Pairs

_No fg+bg pair declares both sides._

## Advisories (rc-neutral)

_None._

## Census (no ratio possible)

- `bg_unresolved:transparent` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/meta-mcp-firewall-sim.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 4

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.gw-sim-lede code,.gw-note code` | `var(--accent)` | `var(--panel)` | 6.70:1 | F2_pair_below_aaa |
| `.gw-btn` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.gw-select,.gw-pre` | `var(--fg2)` | `var(--bg2)` | 14.63:1 | pass |
| `.gw-noscript` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 3

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/mobile-cls-weight-a11y-lab.css`
Backdrop token: `--mca-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 9 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--mca-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.mca-skip` | `var(--mca-bg)` | `var(--mca-cy)` | 11.46:1 | pass |
| `.mca-nav-links a:hover` | `var(--mca-fg)` | `var(--mca-panel-2)` | 15.55:1 | pass |
| `.mca-nav-links a[aria-current="page"]` | `var(--mca-em)` | `var(--mca-em-soft)` | 9.30:1 | pass |
| `.mca-offline-pill` | `var(--mca-em)` | `var(--mca-panel)` | 11.02:1 | pass |
| `.mca-lede code` | `var(--mca-cy)` | `var(--mca-panel-2)` | 10.05:1 | pass |
| `.mca-census-note` | `var(--mca-fg-3)` | `var(--mca-panel)` | 7.80:1 | pass |
| `.mca-tab` | `var(--mca-fg-2)` | `var(--mca-panel-2)` | 11.01:1 | pass |
| `.mca-tab:hover` | `var(--mca-fg)` | `var(--mca-panel-3)` | 14.39:1 | pass |
| `.mca-tab[aria-selected="true"]` | `var(--mca-fg)` | `var(--mca-cy-soft)` | 14.04:1 | pass |
| `.mca-badge--ok` | `var(--mca-em)` | `var(--mca-em-soft)` | 9.30:1 | pass |
| `.mca-badge--warn` | `var(--mca-am)` | `var(--mca-am-soft)` | 9.04:1 | pass |
| `.mca-badge--info` | `var(--mca-cy)` | `var(--mca-cy-soft)` | 9.07:1 | pass |
| `.mca-badge--audit` | `var(--mca-pu)` | `var(--mca-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.mca-btn` | `var(--mca-fg)` | `var(--mca-panel-2)` | 15.55:1 | pass |
| `.mca-btn--primary` | `var(--mca-em)` | `var(--mca-em-soft)` | 9.30:1 | pass |
| `.mca-chip` | `var(--mca-fg-2)` | `var(--mca-panel)` | 11.72:1 | pass |
| `.mca-chip[aria-pressed="true"]` | `var(--mca-cy)` | `var(--mca-cy-soft)` | 9.07:1 | pass |
| `.mca-field input[type="search"]` | `var(--mca-fg)` | `var(--mca-bg)` | 17.73:1 | pass |
| `.mca-cli-tag` | `var(--mca-pu)` | `var(--mca-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.mca-cli-cmd` | `var(--mca-em)` | `var(--mca-bg)` | 11.79:1 | pass |
| `.mca-copy-btn` | `var(--mca-fg)` | `var(--mca-panel)` | 16.56:1 | pass |
| `.mca-table th` | `var(--mca-fg)` | `var(--mca-panel-3)` | 14.39:1 | pass |
| `body` | `#111` | `#fff` | 18.88:1 | pass |
| `.mca-print-table th` | `#111` | `#eee` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 23

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/og-cue-sheet-js-budget-lab.css`
Backdrop token: `--ocj-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 26

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 8 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--ocj-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.ocj-skip` | `var(--ocj-bg)` | `var(--ocj-cy)` | 11.46:1 | pass |
| `.ocj-nav-links a:hover` | `var(--ocj-fg)` | `var(--ocj-panel-2)` | 15.55:1 | pass |
| `.ocj-nav-links a[aria-current="page"]` | `var(--ocj-cy)` | `var(--ocj-cy-soft)` | 9.07:1 | pass |
| `.ocj-offline-pill` | `var(--ocj-em)` | `var(--ocj-panel)` | 11.02:1 | pass |
| `.ocj-lede code` | `var(--ocj-cy)` | `var(--ocj-panel-2)` | 10.05:1 | pass |
| `.ocj-census-note` | `var(--ocj-fg-3)` | `var(--ocj-panel)` | 7.80:1 | pass |
| `.ocj-tab` | `var(--ocj-fg-2)` | `var(--ocj-panel)` | 11.72:1 | pass |
| `.ocj-tab:hover` | `var(--ocj-fg)` | `var(--ocj-panel-2)` | 15.55:1 | pass |
| `.ocj-tab[aria-selected="true"]` | `var(--ocj-fg)` | `var(--ocj-cy-soft)` | 14.04:1 | pass |
| `.ocj-panel-head code` | `var(--ocj-cy)` | `var(--ocj-panel-2)` | 10.05:1 | pass |
| `.ocj-badge` | `var(--ocj-fg-2)` | `var(--ocj-panel-2)` | 11.01:1 | pass |
| `.ocj-badge--audit` | `var(--ocj-cy)` | `var(--ocj-cy-soft)` | 9.07:1 | pass |
| `.ocj-badge--ok` | `var(--ocj-em)` | `var(--ocj-em-soft)` | 9.30:1 | pass |
| `.ocj-badge--warn` | `var(--ocj-am)` | `var(--ocj-am-soft)` | 9.04:1 | pass |
| `.ocj-badge--info` | `var(--ocj-pu)` | `var(--ocj-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.ocj-btn` | `var(--ocj-fg)` | `var(--ocj-panel-2)` | 15.55:1 | pass |
| `.ocj-btn--primary` | `var(--ocj-cy)` | `var(--ocj-cy-soft)` | 9.07:1 | pass |
| `.ocj-chip` | `var(--ocj-fg-2)` | `var(--ocj-panel-2)` | 11.01:1 | pass |
| `.ocj-chip[aria-pressed="true"]` | `var(--ocj-cy)` | `var(--ocj-cy-soft)` | 9.07:1 | pass |
| `.ocj-field input[type="search"]` | `var(--ocj-fg)` | `var(--ocj-panel-2)` | 15.55:1 | pass |
| `.ocj-cli-copy` | `var(--ocj-cy)` | `var(--ocj-panel-3)` | 9.30:1 | pass |
| `.ocj-cli-cmd` | `var(--ocj-em)` | `var(--ocj-bg)` | 11.79:1 | pass |
| `.ocj-table thead th` | `var(--ocj-fg)` | `var(--ocj-panel-3)` | 14.39:1 | pass |
| `html,
  body` | `#111111 !important` | `#ffffff !important` | 18.88:1 | pass |
| `.ocj-print-table thead th` | `#111111 !important` | `#eeeeee !important` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 25

## Census (no ratio possible)

- `bg_unresolved:transparent` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/og-jsonld-webvitals-rel-heading-css-lab.css`
Backdrop token: `--ovc-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--ovc-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.ovc-skip` | `var(--ovc-bg)` | `var(--ovc-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.ovc-nav-links a:hover` | `var(--ovc-fg)` | `var(--ovc-panel-2)` | 16.19:1 | pass |
| `.ovc-nav-links a[aria-current="page"]` | `var(--ovc-fg)` | `var(--ovc-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.ovc-offline-pill` | `var(--ovc-em)` | `var(--ovc-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.ovc-lede code` | `var(--ovc-cy)` | `var(--ovc-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.ovc-provenance-note` | `var(--ovc-fg-2)` | `var(--ovc-panel)` | 14.03:1 | pass |
| `.ovc-tab` | `var(--ovc-fg-2)` | `var(--ovc-panel)` | 14.03:1 | pass |
| `.ovc-tab:hover` | `var(--ovc-fg)` | `var(--ovc-panel-2)` | 16.19:1 | pass |
| `.ovc-tab[aria-selected="true"]` | `var(--ovc-fg)` | `var(--ovc-panel-3)` | 14.39:1 | pass |
| `.ovc-badge` | `var(--ovc-fg)` | `var(--ovc-panel-2)` | 16.19:1 | pass |
| `.ovc-badge-ok` | `var(--ovc-em)` | `var(--ovc-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.ovc-badge-warn` | `var(--ovc-am)` | `var(--ovc-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.ovc-badge-cy` | `var(--ovc-cy)` | `var(--ovc-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.ovc-badge-pu` | `var(--ovc-pu)` | `var(--ovc-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.ovc-btn` | `var(--ovc-fg)` | `var(--ovc-panel-2)` | 16.19:1 | pass |
| `.ovc-btn-primary` | `var(--ovc-em)` | `var(--ovc-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.ovc-btn-primary:hover` | `var(--ovc-bg)` | `var(--ovc-em)` | 6.44:1 | F2_pair_below_aaa |
| `.ovc-chip` | `var(--ovc-fg-2)` | `var(--ovc-panel-2)` | 13.40:1 | pass |
| `.ovc-chip:hover` | `var(--ovc-fg)` | `var(--ovc-panel-3)` | 14.39:1 | pass |
| `.ovc-chip[aria-pressed="true"]` | `var(--ovc-fg)` | `var(--ovc-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.ovc-field input[type="search"]` | `var(--ovc-fg)` | `var(--ovc-bg)` | 17.74:1 | pass |
| `.ovc-cli-cmd` | `var(--ovc-fg-2)` | `var(--ovc-bg)` | 14.68:1 | pass |
| `.ovc-copy-btn` | `var(--ovc-fg)` | `var(--ovc-panel-3)` | 14.39:1 | pass |
| `.ovc-details summary` | `var(--ovc-fg)` | `var(--ovc-panel-3)` | 14.39:1 | pass |
| `.ovc-table th` | `var(--ovc-fg)` | `var(--ovc-panel-3)` | 14.39:1 | pass |
| `body` | `var(--ovc-fg)` | `var(--ovc-bg)` | 17.74:1 | pass |
| `.ovc-print-table th` | `var(--ovc-fg)` | `var(--ovc-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/oss-rag-cua-h3-showcase-lab.css`
Backdrop token: `--orc-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--orc-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.orc-skip` | `var(--orc-bg)` | `var(--orc-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.orc-nav-links a:hover` | `var(--orc-fg)` | `var(--orc-panel-2)` | 16.19:1 | pass |
| `.orc-nav-links a[aria-current="page"]` | `var(--orc-fg)` | `var(--orc-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.orc-offline-pill` | `var(--orc-em)` | `var(--orc-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.orc-lede code` | `var(--orc-cy)` | `var(--orc-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.orc-provenance-note` | `var(--orc-fg-2)` | `var(--orc-panel)` | 14.03:1 | pass |
| `.orc-tab` | `var(--orc-fg-2)` | `var(--orc-panel)` | 14.03:1 | pass |
| `.orc-tab:hover` | `var(--orc-fg)` | `var(--orc-panel-2)` | 16.19:1 | pass |
| `.orc-tab[aria-selected="true"]` | `var(--orc-fg)` | `var(--orc-panel-3)` | 14.39:1 | pass |
| `.orc-badge` | `var(--orc-fg)` | `var(--orc-panel-2)` | 16.19:1 | pass |
| `.orc-badge-ok` | `var(--orc-em)` | `var(--orc-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.orc-badge-warn` | `var(--orc-am)` | `var(--orc-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.orc-badge-cy` | `var(--orc-cy)` | `var(--orc-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.orc-badge-pu` | `var(--orc-pu)` | `var(--orc-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.orc-btn` | `var(--orc-fg)` | `var(--orc-panel-2)` | 16.19:1 | pass |
| `.orc-btn-primary` | `var(--orc-em)` | `var(--orc-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.orc-btn-primary:hover` | `var(--orc-bg)` | `var(--orc-em)` | 6.44:1 | F2_pair_below_aaa |
| `.orc-chip` | `var(--orc-fg-2)` | `var(--orc-panel-2)` | 13.40:1 | pass |
| `.orc-chip:hover` | `var(--orc-fg)` | `var(--orc-panel-3)` | 14.39:1 | pass |
| `.orc-chip[aria-pressed="true"]` | `var(--orc-fg)` | `var(--orc-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.orc-field input[type="search"]` | `var(--orc-fg)` | `var(--orc-bg)` | 17.74:1 | pass |
| `.orc-cli-cmd` | `var(--orc-fg-2)` | `var(--orc-bg)` | 14.68:1 | pass |
| `.orc-copy-btn` | `var(--orc-fg)` | `var(--orc-panel-3)` | 14.39:1 | pass |
| `.orc-details summary` | `var(--orc-fg)` | `var(--orc-panel-3)` | 14.39:1 | pass |
| `.orc-table th` | `var(--orc-fg)` | `var(--orc-panel-3)` | 14.39:1 | pass |
| `body` | `var(--orc-fg)` | `var(--orc-bg)` | 17.74:1 | pass |
| `.orc-print-table th` | `var(--orc-fg)` | `var(--orc-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/oss-suite-launcher.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 0

## Findings

_No findings._

## Pairs

_No fg+bg pair declares both sides._

## Advisories (rc-neutral)

_None._

## Census (no ratio possible)

- `fg_unresolved:inherit` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/ot-span.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 6

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 1 |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 1 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.ot-chip` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.ot-chip[aria-pressed="true"]` | `#0b0d12` | `var(--accent)` | 2.90:1 | F1_pair_below_aa |
| `.ot-verdict[data-zombie="true"]` | `var(--warn)` | `color-mix(in srgb,var(--warn) 14%,transparent)` | 5.70:1 | F2_pair_below_aaa |
| `.ot-fault` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.ot-slo th` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.ot-recon th` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 4

## Census (no ratio possible)

- `bg_unresolved:transparent` x 2

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/picture-svg-srcset-figcaption-a11y-lab.css`
Backdrop token: `--pmv-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--pmv-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.pmv-skip` | `var(--pmv-bg)` | `var(--pmv-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.pmv-nav-links a:hover` | `var(--pmv-fg)` | `var(--pmv-panel-2)` | 16.19:1 | pass |
| `.pmv-nav-links a[aria-current="page"]` | `var(--pmv-fg)` | `var(--pmv-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.pmv-offline-pill` | `var(--pmv-em)` | `var(--pmv-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.pmv-lede code` | `var(--pmv-cy)` | `var(--pmv-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.pmv-provenance-note` | `var(--pmv-fg-2)` | `var(--pmv-panel)` | 14.03:1 | pass |
| `.pmv-tab` | `var(--pmv-fg-2)` | `var(--pmv-panel)` | 14.03:1 | pass |
| `.pmv-tab:hover` | `var(--pmv-fg)` | `var(--pmv-panel-2)` | 16.19:1 | pass |
| `.pmv-tab[aria-selected="true"]` | `var(--pmv-fg)` | `var(--pmv-panel-3)` | 14.39:1 | pass |
| `.pmv-badge` | `var(--pmv-fg)` | `var(--pmv-panel-2)` | 16.19:1 | pass |
| `.pmv-badge-ok` | `var(--pmv-em)` | `var(--pmv-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.pmv-badge-warn` | `var(--pmv-am)` | `var(--pmv-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.pmv-badge-cy` | `var(--pmv-cy)` | `var(--pmv-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.pmv-badge-pu` | `var(--pmv-pu)` | `var(--pmv-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.pmv-btn` | `var(--pmv-fg)` | `var(--pmv-panel-2)` | 16.19:1 | pass |
| `.pmv-btn-primary` | `var(--pmv-em)` | `var(--pmv-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.pmv-btn-primary:hover` | `var(--pmv-bg)` | `var(--pmv-em)` | 6.44:1 | F2_pair_below_aaa |
| `.pmv-chip` | `var(--pmv-fg-2)` | `var(--pmv-panel-2)` | 13.40:1 | pass |
| `.pmv-chip:hover` | `var(--pmv-fg)` | `var(--pmv-panel-3)` | 14.39:1 | pass |
| `.pmv-chip[aria-pressed="true"]` | `var(--pmv-fg)` | `var(--pmv-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.pmv-field input[type="search"]` | `var(--pmv-fg)` | `var(--pmv-bg)` | 17.74:1 | pass |
| `.pmv-cli-cmd` | `var(--pmv-fg-2)` | `var(--pmv-bg)` | 14.68:1 | pass |
| `.pmv-copy-btn` | `var(--pmv-fg)` | `var(--pmv-panel-3)` | 14.39:1 | pass |
| `.pmv-details summary` | `var(--pmv-fg)` | `var(--pmv-panel-3)` | 14.39:1 | pass |
| `.pmv-table th` | `var(--pmv-fg)` | `var(--pmv-panel-3)` | 14.39:1 | pass |
| `body` | `var(--pmv-fg)` | `var(--pmv-bg)` | 17.74:1 | pass |
| `.pmv-print-table th` | `var(--pmv-fg)` | `var(--pmv-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/playground.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 17

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 4 |
| `F2_pair_below_aaa` | 7 |
| `F3_translucent_bg_measured` | 6 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.pg-nav a:hover` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.pg-nav .tbtn` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.pg-tab` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.pg-tab[aria-selected=true]` | `#0b0d12` | `var(--accent)` | 2.90:1 | F1_pair_below_aa |
| `.pg-seg button[aria-pressed=true]` | `#0b0d12` | `var(--accent)` | 2.90:1 | F1_pair_below_aa |
| `[data-theme=light] .pg-seg button[aria-pressed=true]` | `#fff` | `var(--accent)` | 6.70:1 | F2_pair_below_aaa |
| `.pg-verdict.pass` | `var(--ok)` | `color-mix(in srgb,var(--ok) 11%,transparent)` | 4.70:1 | F2_pair_below_aaa |
| `.pg-verdict.fail` | `#c4b5fd` | `color-mix(in srgb,var(--accent2) 11%,transparent)` | 1.54:1 | F1_pair_below_aa |
| `.pg-verdict.warn` | `var(--warn)` | `color-mix(in srgb,var(--warn) 11%,transparent)` | 5.98:1 | F2_pair_below_aaa |
| `.pg-ta` | `var(--fg)` | `var(--bg2)` | 18.88:1 | pass |
| `.pg-hit.inj` | `#c4b5fd` | `color-mix(in srgb,var(--accent2) 18%,transparent)` | 1.37:1 | F1_pair_below_aa |
| `.pg-hit.dlp` | `var(--warn)` | `color-mix(in srgb,var(--warn) 18%,transparent)` | 5.33:1 | F2_pair_below_aaa |
| `.pg-chip` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.pg-chip[aria-pressed=true]` | `var(--accent)` | `color-mix(in srgb,var(--accent) 17%,transparent)` | 5.12:1 | F2_pair_below_aaa |
| `.pg-pre` | `var(--ok)` | `var(--panel2)` | 5.24:1 | F2_pair_below_aaa |
| `.pg-personal-pill` | `var(--fg)` | `var(--panel)` | 18.88:1 | pass |
| `.pg-seg button[aria-pressed=true]` | `#fff!important` | `#1d4ed8!important` | 6.70:1 | F2_pair_below_aaa |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 6

## Census (no ratio possible)

- `bg_unresolved:transparent` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/print-viewport-iframe-nav-a11y-lab.css`
Backdrop token: `--pvi-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 8 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--pvi-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.pvi-skip` | `var(--pvi-bg)` | `var(--pvi-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.pvi-nav-links a:hover` | `var(--pvi-fg)` | `var(--pvi-panel-2)` | 16.19:1 | pass |
| `.pvi-nav-links a[aria-current="page"]` | `var(--pvi-em)` | `var(--pvi-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.pvi-offline-pill` | `var(--pvi-em)` | `var(--pvi-panel)` | 6.16:1 | F2_pair_below_aaa |
| `.pvi-lede code` | `var(--pvi-cy)` | `var(--pvi-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.pvi-provenance-note` | `var(--pvi-fg-3)` | `var(--pvi-panel)` | 9.85:1 | pass |
| `.pvi-tab` | `var(--pvi-fg-2)` | `var(--pvi-panel)` | 14.03:1 | pass |
| `.pvi-tab:hover` | `var(--pvi-fg)` | `var(--pvi-panel-2)` | 16.19:1 | pass |
| `.pvi-tab[aria-selected="true"]` | `var(--pvi-fg)` | `linear-gradient(180deg, var(--pvi-em-soft), var(--pvi-panel-` | 2.31:1 | F1_pair_below_aa |
| `.pvi-panel-head code` | `var(--pvi-cy)` | `var(--pvi-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.pvi-badge--ok` | `var(--pvi-em)` | `var(--pvi-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.pvi-badge--info` | `var(--pvi-cy)` | `var(--pvi-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.pvi-badge--warn` | `var(--pvi-am)` | `var(--pvi-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.pvi-badge--pu` | `var(--pvi-pu)` | `var(--pvi-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.pvi-btn` | `var(--pvi-fg)` | `var(--pvi-panel-2)` | 16.19:1 | pass |
| `.pvi-btn--primary` | `var(--pvi-em)` | `var(--pvi-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.pvi-chip` | `var(--pvi-fg-2)` | `var(--pvi-panel)` | 14.03:1 | pass |
| `.pvi-chip[aria-pressed="true"]` | `var(--pvi-cy)` | `var(--pvi-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.pvi-field input[type="search"]` | `var(--pvi-fg)` | `var(--pvi-bg)` | 17.74:1 | pass |
| `.pvi-cli-cmd` | `var(--pvi-fg)` | `var(--pvi-bg)` | 17.74:1 | pass |
| `.pvi-cli-copy` | `var(--pvi-fg)` | `var(--pvi-panel-3)` | 14.39:1 | pass |
| `.pvi-table th` | `var(--pvi-fg)` | `var(--pvi-panel-3)` | 14.39:1 | pass |
| `body` | `var(--pvi-fg)` | `var(--pvi-bg)` | 17.74:1 | pass |
| `.pvi-print-table th` | `var(--pvi-fg)` | `var(--pvi-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 13

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/rag-fuzz-playground.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 2

## Findings

_No findings._

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.rf-btn` | `var(--fg,#e9edf4)` | `var(--panel2,#1a2029)` | 13.95:1 | pass |
| `.rf-cell` | `var(--fg,#e9edf4)` | `var(--panel2,#1a2029)` | 13.95:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 2

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/rag-grounding-lab.css`
Backdrop token: `--rgl-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 22

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 12 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--rgl-fg)` | `radial-gradient(960px 440px at 8% -6%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.rgl-skip` | `var(--rgl-bg)` | `var(--rgl-cy)` | 11.46:1 | pass |
| `.rgl-nav a:hover` | `var(--rgl-fg)` | `var(--rgl-panel-2)` | 15.55:1 | pass |
| `.rgl-nav a[aria-current="page"]` | `var(--rgl-cy)` | `var(--rgl-cy-soft)` | 9.07:1 | pass |
| `.rgl-offline-pill` | `var(--rgl-em)` | `var(--rgl-em-soft)` | 9.30:1 | pass |
| `.rgl-tab` | `var(--rgl-fg-2)` | `var(--rgl-panel)` | 11.38:1 | pass |
| `.rgl-tab:hover` | `var(--rgl-fg)` | `var(--rgl-panel-2)` | 15.55:1 | pass |
| `.rgl-tab[aria-selected="true"]` | `var(--rgl-fg)` | `var(--rgl-cy-soft)` | 14.04:1 | pass |
| `.rgl-badge--synthetic` | `var(--rgl-am)` | `var(--rgl-am-soft)` | 9.04:1 | pass |
| `.rgl-badge--sample` | `var(--rgl-cy)` | `var(--rgl-cy-soft)` | 9.07:1 | pass |
| `.rgl-badge--pass` | `var(--rgl-em)` | `var(--rgl-em-soft)` | 9.30:1 | pass |
| `.rgl-badge--fail` | `var(--rgl-rd)` | `var(--rgl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.rgl-badge--note` | `var(--rgl-pu)` | `var(--rgl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.rgl-btn` | `var(--rgl-fg)` | `var(--rgl-panel-2)` | 15.55:1 | pass |
| `.rgl-btn--primary` | `var(--rgl-em)` | `var(--rgl-em-soft)` | 9.30:1 | pass |
| `.rgl-chip` | `var(--rgl-fg-2)` | `var(--rgl-panel)` | 11.38:1 | pass |
| `.rgl-chip[aria-pressed="true"]` | `var(--rgl-cy)` | `var(--rgl-cy-soft)` | 9.07:1 | pass |
| `.rgl-detail-box` | `var(--rgl-fg-2)` | `var(--rgl-panel)` | 11.38:1 | pass |
| `.rgl-caveat` | `var(--rgl-fg-2)` | `var(--rgl-am-soft)` | 9.66:1 | pass |
| `.rgl-note-box` | `var(--rgl-fg-2)` | `var(--rgl-pu-soft)` | 10.09:1 | pass |
| `.rgl-repro pre` | `var(--rgl-em)` | `var(--rgl-panel)` | 11.02:1 | pass |
| `.rgl-table thead th` | `var(--rgl-fg-2)` | `var(--rgl-panel-3)` | 10.01:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 20

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/release-gate-sim.css`
Backdrop token: `--rgs-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 26

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 13 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--rgs-fg)` | `radial-gradient(960px 440px at 8% -6%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.rgs-skip` | `var(--rgs-bg)` | `var(--rgs-cy)` | 11.46:1 | pass |
| `.rgs-nav a:hover` | `var(--rgs-fg)` | `var(--rgs-panel-2)` | 15.55:1 | pass |
| `.rgs-nav a[aria-current="page"]` | `var(--rgs-cy)` | `var(--rgs-cy-soft)` | 9.07:1 | pass |
| `.rgs-offline-pill` | `var(--rgs-em)` | `var(--rgs-em-soft)` | 9.30:1 | pass |
| `.rgs-jump a` | `var(--rgs-fg-2)` | `var(--rgs-panel)` | 11.38:1 | pass |
| `.rgs-jump a:hover` | `var(--rgs-fg)` | `var(--rgs-panel-2)` | 15.55:1 | pass |
| `.rgs-badge` | `var(--rgs-fg-2)` | `var(--rgs-panel-2)` | 10.69:1 | pass |
| `.rgs-badge--synthetic` | `var(--rgs-am)` | `var(--rgs-am-soft)` | 9.04:1 | pass |
| `.rgs-badge--sample` | `var(--rgs-cy)` | `var(--rgs-cy-soft)` | 9.07:1 | pass |
| `.rgs-badge--pass` | `var(--rgs-em)` | `var(--rgs-em-soft)` | 9.30:1 | pass |
| `.rgs-badge--warn` | `var(--rgs-am)` | `var(--rgs-am-soft)` | 9.04:1 | pass |
| `.rgs-badge--fail` | `var(--rgs-rd)` | `var(--rgs-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.rgs-verdict-badge` | `var(--rgs-bg)` | `var(--rgs-rd)` | 8.01:1 | pass |
| `.rgs-whatif-pill` | `var(--rgs-am)` | `var(--rgs-am-soft)` | 9.04:1 | pass |
| `.rgs-btn,
.rgs-chip` | `var(--rgs-fg)` | `var(--rgs-panel-2)` | 15.55:1 | pass |
| `.rgs-btn--primary` | `var(--rgs-fg)` | `var(--rgs-cy-soft)` | 14.04:1 | pass |
| `.rgs-chip[aria-pressed="true"]` | `var(--rgs-cy)` | `var(--rgs-cy-soft)` | 9.07:1 | pass |
| `.rgs-gate-pill--PASS` | `var(--rgs-em)` | `var(--rgs-em-soft)` | 9.30:1 | pass |
| `.rgs-gate-pill--WARN` | `var(--rgs-am)` | `var(--rgs-am-soft)` | 9.04:1 | pass |
| `.rgs-gate-pill--FAIL` | `var(--rgs-rd)` | `var(--rgs-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.rgs-note` | `var(--rgs-fg-3)` | `var(--rgs-panel)` | 7.44:1 | pass |
| `.rgs-detail-box` | `var(--rgs-fg-2)` | `var(--rgs-panel-2)` | 10.69:1 | pass |
| `.rgs-table th` | `var(--rgs-fg)` | `var(--rgs-panel-3)` | 14.56:1 | pass |
| `body` | `#111` | `#fff` | 18.88:1 | pass |
| `.rgs-panel,
  .rgs-controls-col,
  .rgs-checks-col,
  .rgs-subcard,
  .rgs-gov-card,
  .rgs-chart-wrap` | `#111` | `#fff` | 18.88:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/responsive-srcset-fieldset-lab.css`
Backdrop token: `--rsf-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 8 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--rsf-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.rsf-skip` | `var(--rsf-bg)` | `var(--rsf-cy)` | 11.46:1 | pass |
| `.rsf-nav-links a:hover` | `var(--rsf-fg)` | `var(--rsf-panel-2)` | 15.55:1 | pass |
| `.rsf-nav-links a[aria-current="page"]` | `var(--rsf-em)` | `var(--rsf-em-soft)` | 9.30:1 | pass |
| `.rsf-offline-pill` | `var(--rsf-em)` | `var(--rsf-panel)` | 11.02:1 | pass |
| `.rsf-lede code` | `var(--rsf-cy)` | `var(--rsf-panel-2)` | 10.05:1 | pass |
| `.rsf-census-note` | `var(--rsf-fg-3)` | `var(--rsf-panel)` | 7.80:1 | pass |
| `.rsf-tab` | `var(--rsf-fg-2)` | `var(--rsf-panel)` | 11.72:1 | pass |
| `.rsf-tab:hover` | `var(--rsf-fg)` | `var(--rsf-panel-2)` | 15.55:1 | pass |
| `.rsf-tab[aria-selected="true"]` | `var(--rsf-fg)` | `linear-gradient(180deg, var(--rsf-em-soft), var(--rsf-panel-` | 13.99:1 | pass |
| `.rsf-panel-head code` | `var(--rsf-cy)` | `var(--rsf-panel-2)` | 10.05:1 | pass |
| `.rsf-badge--ok` | `var(--rsf-em)` | `var(--rsf-em-soft)` | 9.30:1 | pass |
| `.rsf-badge--info` | `var(--rsf-cy)` | `var(--rsf-cy-soft)` | 9.07:1 | pass |
| `.rsf-badge--warn` | `var(--rsf-am)` | `var(--rsf-am-soft)` | 9.04:1 | pass |
| `.rsf-badge--pu` | `var(--rsf-pu)` | `var(--rsf-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.rsf-btn` | `var(--rsf-fg)` | `var(--rsf-panel-2)` | 15.55:1 | pass |
| `.rsf-btn--primary` | `var(--rsf-em)` | `var(--rsf-em-soft)` | 9.30:1 | pass |
| `.rsf-chip` | `var(--rsf-fg-2)` | `var(--rsf-panel)` | 11.72:1 | pass |
| `.rsf-chip[aria-pressed="true"]` | `var(--rsf-cy)` | `var(--rsf-cy-soft)` | 9.07:1 | pass |
| `.rsf-field input[type="search"]` | `var(--rsf-fg)` | `var(--rsf-bg)` | 17.73:1 | pass |
| `.rsf-cli-cmd` | `var(--rsf-fg)` | `var(--rsf-bg)` | 17.73:1 | pass |
| `.rsf-cli-copy` | `var(--rsf-fg)` | `var(--rsf-panel-3)` | 14.39:1 | pass |
| `.rsf-table th` | `var(--rsf-fg)` | `var(--rsf-panel-3)` | 14.39:1 | pass |
| `body` | `#111` | `#fff` | 18.88:1 | pass |
| `.rsf-print-table th` | `#111` | `#eee` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/security-redaction-lab.css`
Backdrop token: `--srl-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 30

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 12 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--srl-fg)` | `radial-gradient(960px 440px at 8% -6%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.srl-skip` | `var(--srl-bg)` | `var(--srl-cy)` | 11.46:1 | pass |
| `.srl-nav a:hover` | `var(--srl-fg)` | `var(--srl-panel-2)` | 15.55:1 | pass |
| `.srl-nav a[aria-current="page"]` | `var(--srl-em)` | `var(--srl-em-soft)` | 9.30:1 | pass |
| `.srl-nav .ss-trigger` | `var(--srl-fg-2)` | `var(--srl-panel-2)` | 10.69:1 | pass |
| `.srl-offline-pill` | `var(--srl-fg-3)` | `var(--srl-panel)` | 7.44:1 | pass |
| `.srl-lede code` | `var(--srl-em)` | `var(--srl-panel-2)` | 10.34:1 | pass |
| `.srl-tab` | `var(--srl-fg-2)` | `var(--srl-panel)` | 11.38:1 | pass |
| `.srl-tab:hover` | `var(--srl-fg)` | `var(--srl-panel-2)` | 15.55:1 | pass |
| `.srl-tab[aria-selected="true"]` | `var(--srl-fg)` | `linear-gradient(180deg, var(--srl-em-soft), var(--srl-panel-` | 13.99:1 | pass |
| `.srl-panel-head code` | `var(--srl-cy)` | `var(--srl-panel-2)` | 10.05:1 | pass |
| `.srl-badge--synthetic` | `var(--srl-am)` | `var(--srl-am-soft)` | 9.04:1 | pass |
| `.srl-badge--sample` | `var(--srl-cy)` | `var(--srl-cy-soft)` | 9.07:1 | pass |
| `.srl-badge--pass` | `var(--srl-em)` | `var(--srl-em-soft)` | 9.30:1 | pass |
| `.srl-badge--warn` | `var(--srl-pu)` | `var(--srl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.srl-badge--fail` | `var(--srl-rd)` | `var(--srl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.srl-btn` | `var(--srl-fg)` | `var(--srl-panel-2)` | 15.55:1 | pass |
| `.srl-btn--primary` | `var(--srl-em)` | `var(--srl-em-soft)` | 9.30:1 | pass |
| `.srl-sub code` | `var(--srl-cy)` | `var(--srl-panel-3)` | 9.41:1 | pass |
| `.srl-chip` | `var(--srl-fg-2)` | `var(--srl-panel)` | 11.38:1 | pass |
| `.srl-chip:hover` | `var(--srl-fg)` | `var(--srl-panel-3)` | 14.56:1 | pass |
| `.srl-chip[aria-pressed="true"]` | `var(--srl-em)` | `var(--srl-em-soft)` | 9.30:1 | pass |
| `.srl-chip--cy[aria-pressed="true"]` | `var(--srl-cy)` | `var(--srl-cy-soft)` | 9.07:1 | pass |
| `.srl-detail-box` | `var(--srl-fg-2)` | `var(--srl-panel)` | 11.38:1 | pass |
| `.srl-caveat` | `var(--srl-fg-2)` | `var(--srl-am-soft)` | 9.66:1 | pass |
| `.srl-caveat code` | `var(--srl-fg)` | `rgba(7, 9, 14, 0.55)` | 17.73:1 | pass |
| `.srl-repro pre` | `var(--srl-em)` | `var(--srl-panel)` | 11.02:1 | pass |
| `.srl-table th` | `var(--srl-fg)` | `var(--srl-panel)` | 16.56:1 | pass |
| `html,
  body` | `#0f172a !important` | `#ffffff !important` | 17.85:1 | pass |
| `.srl-stat,
  .srl-panel,
  .srl-card,
  .srl-kpi,
  .srl-detail-box,
  .srl-table-details,
  .srl-caveat` | `#0f172a !important` | `#ffffff !important` | 17.85:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 28

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/semantic-html-csp-lab.css`
Backdrop token: `--shc-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 31

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 11 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--shc-fg)` | `radial-gradient(960px 440px at 10% -4%, rgba(58, 214, 242, 0` | 17.73:1 | pass |
| `.shc-skip` | `var(--shc-bg)` | `var(--shc-cy)` | 11.46:1 | pass |
| `.shc-nav-links a:hover` | `var(--shc-fg)` | `var(--shc-panel-2)` | 15.55:1 | pass |
| `.shc-nav-links a[aria-current="page"]` | `var(--shc-cy)` | `var(--shc-cy-soft)` | 9.07:1 | pass |
| `.shc-offline-pill` | `var(--shc-em)` | `var(--shc-em-soft)` | 9.30:1 | pass |
| `.shc-lede code` | `var(--shc-fg)` | `var(--shc-panel-2)` | 15.55:1 | pass |
| `.shc-tab` | `var(--shc-fg-2)` | `var(--shc-panel)` | 11.72:1 | pass |
| `.shc-tab:hover` | `var(--shc-fg)` | `var(--shc-panel-2)` | 15.55:1 | pass |
| `.shc-tab[aria-selected="true"]` | `var(--shc-fg)` | `var(--shc-cy-soft)` | 14.04:1 | pass |
| `.shc-panel-head code` | `var(--shc-fg)` | `var(--shc-panel-2)` | 15.55:1 | pass |
| `.shc-badge--audit` | `var(--shc-em)` | `var(--shc-em-soft)` | 9.30:1 | pass |
| `.shc-badge--synth` | `var(--shc-pu)` | `var(--shc-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.shc-badge--warn` | `var(--shc-am)` | `var(--shc-am-soft)` | 9.04:1 | pass |
| `.shc-badge--info` | `var(--shc-cy)` | `var(--shc-cy-soft)` | 9.07:1 | pass |
| `.shc-btn` | `var(--shc-fg)` | `var(--shc-panel-2)` | 15.55:1 | pass |
| `.shc-btn--primary` | `var(--shc-bg)` | `var(--shc-cy)` | 11.46:1 | pass |
| `.shc-chip` | `var(--shc-fg-2)` | `var(--shc-panel)` | 11.72:1 | pass |
| `.shc-chip:hover` | `var(--shc-fg)` | `var(--shc-panel-3)` | 14.39:1 | pass |
| `.shc-chip[aria-pressed="true"]` | `var(--shc-cy)` | `var(--shc-cy-soft)` | 9.07:1 | pass |
| `.shc-input` | `var(--shc-fg)` | `var(--shc-bg)` | 17.73:1 | pass |
| `.shc-detail-box` | `var(--shc-fg-2)` | `var(--shc-panel-3)` | 10.19:1 | pass |
| `.shc-note-strip` | `var(--shc-fg-2)` | `var(--shc-em-soft)` | 9.90:1 | pass |
| `.shc-toggle-row` | `var(--shc-fg-2)` | `var(--shc-bg)` | 12.55:1 | pass |
| `.shc-script-wave` | `var(--shc-pu)` | `var(--shc-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.shc-script-cmd` | `var(--shc-em)` | `var(--shc-panel)` | 11.02:1 | pass |
| `.shc-table th` | `var(--shc-fg)` | `var(--shc-panel-3)` | 14.39:1 | pass |
| `.shc-repro-head` | `var(--shc-fg-2)` | `var(--shc-panel-3)` | 10.19:1 | pass |
| `.owner-pending-tag` | `var(--shc-rd)` | `var(--shc-rd-soft)` | 7.11:1 | pass |
| `html,
  body` | `#0f172a !important` | `#fff !important` | 17.85:1 | pass |
| `.shc-lede code` | `#0f172a` | `#f1f5f9` | 16.30:1 | pass |
| `.shc-table th,
  .shc-table td` | `#0f172a` | `#fff` | 17.85:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 29

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/seo-route-budget-observatory.css`
Backdrop token: `--srb-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 27

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 10 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--srb-fg)` | `radial-gradient(960px 440px at 10% -4%, rgba(58, 214, 242, 0` | 17.73:1 | pass |
| `.srb-skip` | `var(--srb-bg)` | `var(--srb-cy)` | 11.46:1 | pass |
| `.srb-nav-links a:hover` | `var(--srb-fg)` | `var(--srb-panel-2)` | 15.55:1 | pass |
| `.srb-nav-links a[aria-current="page"]` | `var(--srb-cy)` | `var(--srb-cy-soft)` | 9.07:1 | pass |
| `.srb-offline-pill` | `var(--srb-em)` | `var(--srb-em-soft)` | 9.30:1 | pass |
| `.srb-lede code` | `var(--srb-fg)` | `var(--srb-panel-2)` | 15.55:1 | pass |
| `.srb-tab` | `var(--srb-fg-2)` | `var(--srb-panel)` | 11.72:1 | pass |
| `.srb-tab:hover` | `var(--srb-fg)` | `var(--srb-panel-2)` | 15.55:1 | pass |
| `.srb-badge` | `var(--srb-fg-2)` | `var(--srb-panel-2)` | 11.01:1 | pass |
| `.srb-badge--audit` | `var(--srb-em)` | `var(--srb-em-soft)` | 9.30:1 | pass |
| `.srb-badge--synth` | `var(--srb-am)` | `var(--srb-am-soft)` | 9.04:1 | pass |
| `.srb-badge--ci` | `var(--srb-pu)` | `var(--srb-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.srb-badge--warn` | `var(--srb-rd)` | `var(--srb-rd-soft)` | 7.11:1 | pass |
| `.srb-badge--info` | `var(--srb-cy)` | `var(--srb-cy-soft)` | 9.07:1 | pass |
| `.srb-btn` | `var(--srb-fg)` | `var(--srb-panel-2)` | 15.55:1 | pass |
| `.srb-btn--primary` | `var(--srb-cy)` | `var(--srb-cy-soft)` | 9.07:1 | pass |
| `.srb-chip` | `var(--srb-fg-2)` | `var(--srb-panel)` | 11.72:1 | pass |
| `.srb-chip:hover` | `var(--srb-fg)` | `var(--srb-panel-3)` | 14.39:1 | pass |
| `.srb-chip[aria-pressed="true"]` | `var(--srb-cy)` | `var(--srb-cy-soft)` | 9.07:1 | pass |
| `.srb-input` | `var(--srb-fg)` | `var(--srb-bg)` | 17.73:1 | pass |
| `.srb-detail-box` | `var(--srb-fg-2)` | `var(--srb-bg)` | 12.55:1 | pass |
| `.srb-note-strip` | `var(--srb-fg-2)` | `var(--srb-am-soft)` | 9.94:1 | pass |
| `.srb-script-cmd` | `var(--srb-em)` | `var(--srb-panel)` | 11.02:1 | pass |
| `.srb-table th` | `var(--srb-fg)` | `var(--srb-panel-3)` | 14.39:1 | pass |
| `html,
  body` | `#0f172a !important` | `#fff !important` | 17.85:1 | pass |
| `.srb-lede code` | `#0f172a` | `#f1f5f9` | 16.30:1 | pass |
| `.srb-table th,
  .srb-table td` | `#0f172a` | `#fff` | 17.85:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 26

## Census (no ratio possible)

- `bg_unresolved:linear-gradient` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/site-search.css`
Backdrop token: `--ss-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 13

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 1 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.ss-trigger` | `var(--ss-fg-2)` | `var(--ss-surface)` | 12.05:1 | pass |
| `.ss-trigger:hover` | `var(--ss-fg)` | `var(--ss-surface-2)` | 15.43:1 | pass |
| `.ss-trigger-kbd` | `var(--ss-muted)` | `var(--ss-bg)` | 7.58:1 | pass |
| `.ss-hub-link` | `var(--ss-fg-2)` | `var(--ss-bg)` | 12.95:1 | pass |
| `.ss-hub-link:hover` | `var(--ss-fg)` | `var(--ss-surface-2)` | 15.43:1 | pass |
| `.ss-dialog` | `var(--ss-fg)` | `var(--ss-bg)` | 17.85:1 | pass |
| `.ss-close` | `var(--ss-fg-2)` | `var(--ss-bg)` | 12.95:1 | pass |
| `.ss-cat-pill` | `var(--ss-fg-2)` | `var(--ss-surface)` | 12.05:1 | pass |
| `.ss-cat-pill[aria-pressed="true"]` | `var(--ss-accent-ink)` | `var(--ss-accent)` | 5.10:1 | F2_pair_below_aaa |
| `.ss-item-cat` | `var(--ss-accent)` | `var(--ss-accent-soft)` | 4.58:1 | F2_pair_below_aaa |
| `.ss-tag` | `var(--ss-fg-2)` | `var(--ss-surface)` | 12.05:1 | pass |
| `.ss-foot` | `var(--ss-muted)` | `var(--ss-surface)` | 7.05:1 | pass |
| `.ss-kbd` | `var(--ss-fg-2)` | `var(--ss-bg)` | 12.95:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 11

## Census (no ratio possible)

- `bg_unresolved:transparent` x 2

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/static-site-observatory.css`
Backdrop token: `--sso-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 32

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 4 |
| `F3_translucent_bg_measured` | 13 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--sso-fg)` | `radial-gradient(940px 420px at 8% -4%, rgba(58, 214, 242, 0.` | 17.73:1 | pass |
| `.sso-skip` | `var(--sso-bg)` | `var(--sso-cy)` | 11.46:1 | pass |
| `.sso-nav-links a:hover` | `var(--sso-fg)` | `var(--sso-panel)` | 16.56:1 | pass |
| `.sso-nav-links a[aria-current="page"]` | `var(--sso-fg)` | `var(--sso-cy-soft)` | 14.04:1 | pass |
| `.sso-offline-pill` | `var(--sso-em)` | `var(--sso-em-soft)` | 9.30:1 | pass |
| `.sso-lede code` | `var(--sso-fg)` | `var(--sso-panel-3)` | 14.39:1 | pass |
| `.sso-tab` | `var(--sso-fg-2)` | `var(--sso-panel)` | 11.38:1 | pass |
| `.sso-tab:hover` | `var(--sso-fg)` | `var(--sso-panel-2)` | 15.55:1 | pass |
| `.sso-panel-head code` | `var(--sso-fg)` | `var(--sso-panel-3)` | 14.39:1 | pass |
| `.sso-badge` | `var(--sso-fg)` | `var(--sso-panel-2)` | 15.55:1 | pass |
| `.sso-badge--audit` | `var(--sso-cy)` | `var(--sso-cy-soft)` | 9.07:1 | pass |
| `.sso-badge--synth` | `var(--sso-pu)` | `var(--sso-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.sso-badge--sample` | `var(--sso-fg-2)` | `var(--sso-panel-3)` | 9.89:1 | pass |
| `.sso-badge--ok` | `var(--sso-em)` | `var(--sso-em-soft)` | 9.30:1 | pass |
| `.sso-badge--warn` | `var(--sso-am)` | `var(--sso-am-soft)` | 9.04:1 | pass |
| `.sso-btn` | `var(--sso-fg)` | `var(--sso-panel-2)` | 15.55:1 | pass |
| `.sso-btn--primary` | `var(--sso-fg)` | `var(--sso-cy-soft)` | 14.04:1 | pass |
| `.sso-chip` | `var(--sso-fg-2)` | `var(--sso-panel)` | 11.38:1 | pass |
| `.sso-chip:hover` | `var(--sso-fg)` | `var(--sso-panel-3)` | 14.39:1 | pass |
| `.sso-chip[aria-pressed="true"]` | `var(--sso-fg)` | `var(--sso-cy-soft)` | 14.04:1 | pass |
| `.sso-input` | `var(--sso-fg)` | `var(--sso-panel)` | 16.56:1 | pass |
| `.sso-tag` | `var(--sso-fg-2)` | `var(--sso-panel)` | 11.38:1 | pass |
| `.sso-tag--ok` | `var(--sso-em)` | `var(--sso-em-soft)` | 9.30:1 | pass |
| `.sso-tag--warn` | `var(--sso-am)` | `var(--sso-am-soft)` | 9.04:1 | pass |
| `.sso-tag--rd` | `var(--sso-rd)` | `var(--sso-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.sso-tag--pu` | `var(--sso-pu)` | `var(--sso-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.sso-cli-lines` | `var(--sso-pu)` | `var(--sso-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.sso-cli-cmd` | `var(--sso-cy)` | `var(--sso-panel)` | 10.70:1 | pass |
| `.sso-table th` | `var(--sso-fg)` | `var(--sso-panel-3)` | 14.39:1 | pass |
| `.sso-repro pre` | `var(--sso-em)` | `var(--sso-panel)` | 11.02:1 | pass |
| `html,
  body` | `#0f172a` | `#ffffff` | 17.85:1 | pass |
| `.sso-lede code` | `#0f172a` | `#f1f5f9` | 16.30:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 28

## Census (no ratio possible)

- `bg_unresolved:linear-gradient` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/style.css`
Backdrop token: `--bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 117

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 6 |
| `F2_pair_below_aaa` | 37 |
| `F3_translucent_bg_measured` | 19 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.skip-link` | `#0b0d12` | `var(--accent)` | 2.90:1 | F1_pair_below_aa |
| `body` | `var(--fg)` | `var(--bg)` | 18.88:1 | pass |
| `code` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.nav nav a:hover` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.tbtn` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.eyebrow` | `var(--accent)` | `color-mix(in srgb,var(--accent) 8%,transparent)` | 5.92:1 | F2_pair_below_aaa |
| `.tldr-card` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.tldr-eval-bar` | `var(--fg2)` | `var(--bg2)` | 14.63:1 | pass |
| `.flagship-band-kicker` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.btn` | `var(--fg)` | `var(--panel)` | 18.88:1 | pass |
| `.btn.p` | `#fff` | `#1d4ed8` | 6.70:1 | F2_pair_below_aaa |
| `.card .num` | `var(--dim)` | `var(--panel2)` | 9.90:1 | pass |
| `.fm-search` | `var(--fg)` | `var(--panel)` | 18.88:1 | pass |
| `.lbtn` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.lbtn.active` | `var(--ok)` | `color-mix(in srgb,var(--ok) 16%,transparent)` | 4.36:1 | F1_pair_below_aa |
| `.vbtn` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |
| `.vbtn.active` | `var(--accent)` | `color-mix(in srgb,var(--accent) 16%,transparent)` | 5.21:1 | F2_pair_below_aaa |
| `.cite-pre` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.fbtn` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |
| `.fbtn.active` | `var(--accent)` | `color-mix(in srgb,var(--accent) 16%,transparent)` | 5.21:1 | F2_pair_below_aaa |
| `.sys-card .badge` | `var(--ok)` | `color-mix(in srgb,var(--ok) 12%,transparent)` | 4.63:1 | F2_pair_below_aaa |
| `.sys-scale` | `var(--accent)` | `color-mix(in srgb,var(--accent) 10%,var(--panel2))` | 5.58:1 | F2_pair_below_aaa |
| `.sys-metrics span` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.recruiter-path` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |
| `.pm-exec-banner` | `var(--fg)` | `color-mix(in srgb,var(--ok) 8%,var(--panel))` | 17.02:1 | pass |
| `.pm-legend` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |
| `.pm-num` | `var(--accent)` | `color-mix(in srgb,var(--accent) 13%,transparent)` | 5.47:1 | F2_pair_below_aaa |
| `.pm-table th` | `var(--muted)` | `var(--panel2)` | 9.90:1 | pass |
| `.pm-badge.ok` | `var(--ok)` | `color-mix(in srgb,var(--ok) 12%,transparent)` | 4.63:1 | F2_pair_below_aaa |
| `.pm-badge.warn` | `var(--warn)` | `color-mix(in srgb,var(--warn) 12%,transparent)` | 5.88:1 | F2_pair_below_aaa |
| `.pm-pill` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.pm-pill.active,.pm-pill:hover` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.sm-pill` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.sm-pill:hover,.sm-pill.active` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.sm-badge` | `var(--ok)` | `color-mix(in srgb,var(--ok) 12%,transparent)` | 4.63:1 | F2_pair_below_aaa |
| `.hm-skill-pill` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.hm-skill-pill:hover,.hm-skill-pill.active` | `var(--fg)` | `color-mix(in srgb,var(--ok) 16%,var(--panel2))` | 14.88:1 | pass |
| `.hm-skill-readout` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.hm-skill-cmd` | `var(--ok)` | `var(--panel)` | 5.48:1 | F2_pair_below_aaa |
| `.ms-pill` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.ms-pill:hover,.ms-pill.active` | `var(--fg)` | `color-mix(in srgb,var(--accent) 16%,var(--panel2))` | 14.59:1 | pass |
| `.ms-panel` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.star-input` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.star-card` | `#111!important` | `#fff!important` | 18.88:1 | pass |
| `th` | `var(--muted)` | `var(--panel2)` | 9.90:1 | pass |
| `.intro-badge` | `var(--ok)` | `color-mix(in srgb,var(--ok) 12%,var(--panel2))` | 4.52:1 | F2_pair_below_aaa |
| `.intro-tbtn,.intro-ch,.hb-tab,.hb-chip` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.intro-ch[aria-selected="true"],.hb-tab[aria-selected="true"],.intro-tbtn[aria-pressed="true"]` | `#fff` | `#1d4ed8` | 6.70:1 | F2_pair_below_aaa |
| `.hb-chip[aria-pressed="true"]` | `var(--fg)` | `color-mix(in srgb,var(--accent) 16%,var(--panel2))` | 14.59:1 | pass |
| `.intro-jump-btn` | `var(--fg)` | `var(--panel)` | 18.88:1 | pass |
| `.intro-jump-btn[aria-pressed="true"]` | `#fff` | `#1d4ed8` | 6.70:1 | F2_pair_below_aaa |
| `.intro-hook-cue` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |
| `.intro-scene-btn` | `var(--fg)` | `var(--panel)` | 18.88:1 | pass |
| `.intro-scene-qa` | `var(--ok)` | `var(--panel2)` | 5.24:1 | F2_pair_below_aaa |
| `.xref-pill` | `var(--fg)` | `var(--panel)` | 18.88:1 | pass |
| `.xref-pill.active,.xref-pill[aria-pressed="true"]` | `#fff` | `#1d4ed8` | 6.70:1 | F2_pair_below_aaa |
| `.xref-card` | `var(--fg)` | `var(--panel)` | 18.88:1 | pass |
| `.audit90-cmd` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `body` | `#111!important` | `#fff!important` | 18.88:1 | pass |
| `body.landing-page .eyebrow` | `#1d4ed8!important` | `#eff6ff!important` | 6.16:1 | F2_pair_below_aaa |
| `body.landing-page .tldr-eval-bar` | `#1e293b!important` | `#fff!important` | 14.63:1 | pass |
| `body.landing-page .tldr-eval-bar code` | `#0f172a!important` | `#f1f5f9!important` | 16.30:1 | pass |
| `.im-strip-btn` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |
| `.im-strip-active` | `var(--accent)` | `color-mix(in srgb,var(--accent) 16%,transparent)` | 5.21:1 | F2_pair_below_aaa |
| `.im-num-badge` | `var(--accent)` | `color-mix(in srgb,var(--accent) 13%,transparent)` | 5.47:1 | F2_pair_below_aaa |
| `.im-badge.ok` | `var(--ok)` | `color-mix(in srgb,var(--ok) 12%,transparent)` | 4.63:1 | F2_pair_below_aaa |
| `.im-badge.warn` | `var(--warn)` | `color-mix(in srgb,var(--warn) 12%,transparent)` | 5.88:1 | F2_pair_below_aaa |
| `.im-claim` | `var(--fg)` | `color-mix(in srgb,var(--accent) 7%,transparent)` | 16.96:1 | pass |
| `.im-timer-btn` | `var(--accent)` | `var(--panel)` | 6.70:1 | F2_pair_below_aaa |
| `.im-link` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `kbd` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.hm-skim-card,.xref-card` | `#111!important` | `#fff!important` | 18.88:1 | pass |
| `.audit90,.audit90-card` | `#111!important` | `#fff!important` | 18.88:1 | pass |
| `.audit90-cmd,.audit90-cmd code` | `#111!important` | `#f8fafc!important` | 18.05:1 | pass |
| `body.rp-page .rp-pane,body.rp-page .rp-denom-bar,body.rp-page .rp-qa,body.pm-page .pm-denom-strip,body.pm-page .pm-cs21-card,body.pm-page .pg-pointer,body.im-body .im-script,body.im-body .im-num,body.im-body .im-qa-col` | `#111!important` | `#fff!important` | 18.88:1 | pass |
| `body.rp-page .rp-qa-spoken,body.pm-page .pm-prov-cmd` | `#047857!important` | `#f8fafc!important` | 5.24:1 | F2_pair_below_aaa |
| `body.rp-page th,body.rp-page td,body.pm-page .pm-table th,body.pm-page .pm-table td` | `#111!important` | `#fff!important` | 18.88:1 | pass |
| `body.rp-page a.btn.p,body.pm-page a.btn.p,body.im-body a.btn.p` | `#fff!important` | `#1d4ed8!important` | 6.70:1 | F2_pair_below_aaa |
| `body.im-body .im-claim` | `#111!important` | `#f8fafc!important` | 18.05:1 | pass |
| `.pm-prov-all-btn` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.pm-prov-cmd` | `var(--ok)` | `var(--panel)` | 5.48:1 | F2_pair_below_aaa |
| `.pm-search-input` | `var(--fg)` | `var(--panel)` | 18.88:1 | pass |
| `.pm-denom-strip` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |
| `.ar-nav a` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |
| `.ar-sys-n` | `var(--dim)` | `var(--bg2)` | 10.36:1 | pass |
| `.ar-tab` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |
| `.ar-tab[aria-selected="true"]` | `#fff` | `#1d4ed8` | 6.70:1 | F2_pair_below_aaa |
| `.ar-chip` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.ar-chip[aria-pressed="true"]` | `var(--fg)` | `color-mix(in srgb,var(--accent) 16%,var(--panel2))` | 14.59:1 | pass |
| `.ar-trace-btn` | `var(--fg)` | `var(--panel)` | 18.88:1 | pass |
| `.ar-trace-btn[aria-pressed="true"]` | `#fff` | `#1d4ed8` | 6.70:1 | F2_pair_below_aaa |
| `.ar-badge-ok` | `#4ade80` | `rgba(34,197,94,.12)` | 1.57:1 | F1_pair_below_aa |
| `.ar-badge-bad` | `#fca5a5` | `rgba(239,68,68,.14)` | 1.58:1 | F1_pair_below_aa |
| `[data-theme=light] .ar-badge-ok` | `#15803d` | `#f0fdf4` | 4.79:1 | F2_pair_below_aaa |
| `[data-theme=light] .ar-badge-bad` | `#b91c1c` | `#fef2f2` | 5.92:1 | F2_pair_below_aaa |
| `.ar-trace-json` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.ar-badge-ok` | `#15803d!important` | `#f0fdf4!important` | 4.79:1 | F2_pair_below_aaa |
| `.ar-badge-bad` | `#b91c1c!important` | `#fef2f2!important` | 5.92:1 | F2_pair_below_aaa |
| `.ar-trace-btn[aria-pressed="true"]` | `#111!important` | `#eff6ff!important` | 17.35:1 | pass |
| `.ht-motion-btn` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.ht-pill` | `var(--fg2)` | `var(--panel2)` | 13.98:1 | pass |
| `.ht-pill.active` | `#fff` | `#1d4ed8` | 6.70:1 | F2_pair_below_aaa |
| `.fc-num` | `var(--accent)` | `color-mix(in srgb,var(--accent) 12%,var(--panel2))` | 5.44:1 | F2_pair_below_aaa |
| `.fc-tag` | `var(--ok)` | `color-mix(in srgb,var(--ok) 11%,var(--panel2))` | 4.57:1 | F2_pair_below_aaa |
| `.avatar-status` | `var(--warn)` | `color-mix(in srgb,var(--warn) 14%,var(--panel2))` | 5.61:1 | F2_pair_below_aaa |
| `.avatar-status.is-ready` | `var(--ok)` | `color-mix(in srgb,var(--ok) 14%,var(--panel2))` | 4.42:1 | F1_pair_below_aa |
| `.cs-nav nav a:hover` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.po-disc` | `#e6edf7` | `rgba(16,24,40,.48)` | 2.71:1 | F1_pair_below_aa |
| `.duration-badge` | `#e6edf7` | `rgba(7,11,19,.72)` | 6.93:1 | F2_pair_below_aaa |
| `.vs-kbd-hint` | `#cbd5e1` | `rgba(7,11,19,.72)` | 5.50:1 | F2_pair_below_aaa |
| `.cs24-verdict,.kv-verdict,.av-verdict,
  .cs24-toggle,.cs24-tab,.cs24-chip,.av-tab,.kv-meter-bar` | `var(--print-ink)!important` | `#fff!important` | 18.88:1 | pass |
| `.vch-btn` | `var(--fg2)` | `var(--panel)` | 14.63:1 | pass |
| `.vch-panel` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.pf4-verify-meta code` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.pf4-cmd` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.pf4-copy-btn` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |
| `.pf4-verify-card` | `var(--fg)!important` | `var(--panel)!important` | 18.88:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 74
- `A2_pair_large_text_aa` x 2

## Census (no ratio possible)

- `bg_unresolved:linear-gradient` x 1
- `bg_unresolved:none` x 4
- `bg_unresolved:transparent` x 2
- `fg_unresolved:inherit` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/svg-css-print-a11y-lab.css`
Backdrop token: `--scp-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 27

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 8 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--scp-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.scp-skip` | `var(--scp-bg)` | `var(--scp-cy)` | 11.46:1 | pass |
| `.scp-nav-links a:hover` | `var(--scp-fg)` | `var(--scp-panel-2)` | 15.55:1 | pass |
| `.scp-nav-links a[aria-current="page"]` | `var(--scp-em)` | `var(--scp-em-soft)` | 9.30:1 | pass |
| `.scp-offline-pill` | `var(--scp-em)` | `var(--scp-panel)` | 11.02:1 | pass |
| `.scp-lede code` | `var(--scp-cy)` | `var(--scp-panel-2)` | 10.05:1 | pass |
| `.scp-census-note` | `var(--scp-fg-3)` | `var(--scp-panel)` | 7.80:1 | pass |
| `.scp-tab` | `var(--scp-fg-2)` | `var(--scp-panel)` | 11.72:1 | pass |
| `.scp-tab:hover` | `var(--scp-fg)` | `var(--scp-panel-2)` | 15.55:1 | pass |
| `.scp-tab[aria-selected="true"]` | `var(--scp-fg)` | `var(--scp-em-soft)` | 13.99:1 | pass |
| `.scp-panel-head code` | `var(--scp-cy)` | `var(--scp-panel-2)` | 10.05:1 | pass |
| `.scp-badge` | `var(--scp-fg-2)` | `var(--scp-panel-2)` | 11.01:1 | pass |
| `.scp-badge--audit` | `var(--scp-cy)` | `var(--scp-cy-soft)` | 9.07:1 | pass |
| `.scp-badge--ok` | `var(--scp-em)` | `var(--scp-em-soft)` | 9.30:1 | pass |
| `.scp-badge--warn` | `var(--scp-am)` | `var(--scp-am-soft)` | 9.04:1 | pass |
| `.scp-badge--info` | `var(--scp-pu)` | `var(--scp-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.scp-btn` | `var(--scp-fg)` | `var(--scp-panel-2)` | 15.55:1 | pass |
| `.scp-btn--primary` | `var(--scp-em)` | `var(--scp-em-soft)` | 9.30:1 | pass |
| `.scp-chip` | `var(--scp-fg-2)` | `var(--scp-panel-2)` | 11.01:1 | pass |
| `.scp-chip[aria-pressed="true"]` | `var(--scp-em)` | `var(--scp-em-soft)` | 9.30:1 | pass |
| `.scp-field input[type="search"]` | `var(--scp-fg)` | `var(--scp-panel-2)` | 15.55:1 | pass |
| `.scp-note` | `var(--scp-fg-2)` | `var(--scp-panel-2)` | 11.01:1 | pass |
| `.scp-cli-copy` | `var(--scp-em)` | `var(--scp-panel-3)` | 9.57:1 | pass |
| `.scp-cli-cmd` | `var(--scp-cy)` | `var(--scp-bg)` | 11.46:1 | pass |
| `.scp-table thead th` | `var(--scp-fg)` | `var(--scp-panel-3)` | 14.39:1 | pass |
| `html,
  body` | `#111111 !important` | `#ffffff !important` | 18.88:1 | pass |
| `.scp-print-table thead th` | `#111111 !important` | `#eeeeee !important` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 26

## Census (no ratio possible)

- `bg_unresolved:transparent` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/svg-picture-zindex-a11y-lab.css`
Backdrop token: `--spz-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 25

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 8 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--spz-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.spz-skip` | `var(--spz-bg)` | `var(--spz-cy)` | 11.46:1 | pass |
| `.spz-nav-links a:hover` | `var(--spz-fg)` | `var(--spz-panel-2)` | 15.55:1 | pass |
| `.spz-nav-links a[aria-current="page"]` | `var(--spz-em)` | `var(--spz-em-soft)` | 9.30:1 | pass |
| `.spz-offline-pill` | `var(--spz-em)` | `var(--spz-panel)` | 11.02:1 | pass |
| `.spz-lede code` | `var(--spz-cy)` | `var(--spz-panel-2)` | 10.05:1 | pass |
| `.spz-census-note` | `var(--spz-fg-3)` | `var(--spz-panel)` | 7.80:1 | pass |
| `.spz-tab` | `var(--spz-fg-2)` | `var(--spz-panel)` | 11.72:1 | pass |
| `.spz-tab:hover` | `var(--spz-fg)` | `var(--spz-panel-2)` | 15.55:1 | pass |
| `.spz-tab[aria-selected="true"]` | `var(--spz-fg)` | `linear-gradient(180deg, var(--spz-em-soft), var(--spz-panel-` | 13.99:1 | pass |
| `.spz-panel-head code` | `var(--spz-cy)` | `var(--spz-panel-2)` | 10.05:1 | pass |
| `.spz-badge--ok` | `var(--spz-em)` | `var(--spz-em-soft)` | 9.30:1 | pass |
| `.spz-badge--info` | `var(--spz-cy)` | `var(--spz-cy-soft)` | 9.07:1 | pass |
| `.spz-badge--warn` | `var(--spz-am)` | `var(--spz-am-soft)` | 9.04:1 | pass |
| `.spz-badge--pu` | `var(--spz-pu)` | `var(--spz-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.spz-btn` | `var(--spz-fg)` | `var(--spz-panel-2)` | 15.55:1 | pass |
| `.spz-btn--primary` | `var(--spz-em)` | `var(--spz-em-soft)` | 9.30:1 | pass |
| `.spz-chip` | `var(--spz-fg-2)` | `var(--spz-panel)` | 11.72:1 | pass |
| `.spz-chip[aria-pressed="true"]` | `var(--spz-cy)` | `var(--spz-cy-soft)` | 9.07:1 | pass |
| `.spz-field input[type="search"]` | `var(--spz-fg)` | `var(--spz-bg)` | 17.73:1 | pass |
| `.spz-cli-cmd` | `var(--spz-fg)` | `var(--spz-bg)` | 17.73:1 | pass |
| `.spz-cli-copy` | `var(--spz-fg)` | `var(--spz-panel-3)` | 14.39:1 | pass |
| `.spz-table th` | `var(--spz-fg)` | `var(--spz-panel-3)` | 14.39:1 | pass |
| `body` | `#111` | `#fff` | 18.88:1 | pass |
| `.spz-print-table th` | `#111` | `#eee` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/svg-table-lang-form-details-canonical-lab.css`
Backdrop token: `--slf-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--slf-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.slf-skip` | `var(--slf-bg)` | `var(--slf-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.slf-nav-links a:hover` | `var(--slf-fg)` | `var(--slf-panel-2)` | 16.19:1 | pass |
| `.slf-nav-links a[aria-current="page"]` | `var(--slf-fg)` | `var(--slf-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.slf-offline-pill` | `var(--slf-em)` | `var(--slf-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.slf-lede code` | `var(--slf-cy)` | `var(--slf-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.slf-provenance-note` | `var(--slf-fg-2)` | `var(--slf-panel)` | 14.03:1 | pass |
| `.slf-tab` | `var(--slf-fg-2)` | `var(--slf-panel)` | 14.03:1 | pass |
| `.slf-tab:hover` | `var(--slf-fg)` | `var(--slf-panel-2)` | 16.19:1 | pass |
| `.slf-tab[aria-selected="true"]` | `var(--slf-fg)` | `var(--slf-panel-3)` | 14.39:1 | pass |
| `.slf-badge` | `var(--slf-fg)` | `var(--slf-panel-2)` | 16.19:1 | pass |
| `.slf-badge--ok` | `var(--slf-em)` | `var(--slf-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.slf-badge--warn` | `var(--slf-am)` | `var(--slf-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.slf-badge--cy` | `var(--slf-cy)` | `var(--slf-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.slf-badge--pu` | `var(--slf-pu)` | `var(--slf-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.slf-btn` | `var(--slf-fg)` | `var(--slf-panel-2)` | 16.19:1 | pass |
| `.slf-btn--primary` | `var(--slf-em)` | `var(--slf-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.slf-btn--primary:hover` | `var(--slf-bg)` | `var(--slf-em)` | 6.44:1 | F2_pair_below_aaa |
| `.slf-chip` | `var(--slf-fg-2)` | `var(--slf-panel-2)` | 13.40:1 | pass |
| `.slf-chip:hover` | `var(--slf-fg)` | `var(--slf-panel-3)` | 14.39:1 | pass |
| `.slf-chip[aria-pressed="true"]` | `var(--slf-fg)` | `var(--slf-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.slf-field input[type="search"]` | `var(--slf-fg)` | `var(--slf-bg)` | 17.74:1 | pass |
| `.slf-cli-cmd` | `var(--slf-fg-2)` | `var(--slf-bg)` | 14.68:1 | pass |
| `.slf-copy-btn` | `var(--slf-fg)` | `var(--slf-panel-3)` | 14.39:1 | pass |
| `.slf-details summary` | `var(--slf-fg)` | `var(--slf-panel-3)` | 14.39:1 | pass |
| `.slf-table th` | `var(--slf-fg)` | `var(--slf-panel-3)` | 14.39:1 | pass |
| `body` | `var(--slf-fg)` | `var(--slf-bg)` | 17.74:1 | pass |
| `.slf-print-table th` | `var(--slf-fg)` | `var(--slf-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/table-wrap-grid-lazy-button-type-lab.css`
Backdrop token: `--twg-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--twg-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.twg-skip` | `var(--twg-bg)` | `var(--twg-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.twg-nav-links a:hover` | `var(--twg-fg)` | `var(--twg-panel-2)` | 16.19:1 | pass |
| `.twg-nav-links a[aria-current="page"]` | `var(--twg-fg)` | `var(--twg-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.twg-offline-pill` | `var(--twg-em)` | `var(--twg-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.twg-lede code` | `var(--twg-cy)` | `var(--twg-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.twg-provenance-note` | `var(--twg-fg-2)` | `var(--twg-panel)` | 14.03:1 | pass |
| `.twg-tab` | `var(--twg-fg-2)` | `var(--twg-panel)` | 14.03:1 | pass |
| `.twg-tab:hover` | `var(--twg-fg)` | `var(--twg-panel-2)` | 16.19:1 | pass |
| `.twg-tab[aria-selected="true"]` | `var(--twg-fg)` | `var(--twg-panel-3)` | 14.39:1 | pass |
| `.twg-badge` | `var(--twg-fg)` | `var(--twg-panel-2)` | 16.19:1 | pass |
| `.twg-badge-ok` | `var(--twg-em)` | `var(--twg-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.twg-badge-warn` | `var(--twg-am)` | `var(--twg-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.twg-badge-cy` | `var(--twg-cy)` | `var(--twg-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.twg-badge-pu` | `var(--twg-pu)` | `var(--twg-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.twg-btn` | `var(--twg-fg)` | `var(--twg-panel-2)` | 16.19:1 | pass |
| `.twg-btn-primary` | `var(--twg-em)` | `var(--twg-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.twg-btn-primary:hover` | `var(--twg-bg)` | `var(--twg-em)` | 6.44:1 | F2_pair_below_aaa |
| `.twg-chip` | `var(--twg-fg-2)` | `var(--twg-panel-2)` | 13.40:1 | pass |
| `.twg-chip:hover` | `var(--twg-fg)` | `var(--twg-panel-3)` | 14.39:1 | pass |
| `.twg-chip[aria-pressed="true"]` | `var(--twg-fg)` | `var(--twg-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.twg-field input[type="search"]` | `var(--twg-fg)` | `var(--twg-bg)` | 17.74:1 | pass |
| `.twg-cli-cmd` | `var(--twg-fg-2)` | `var(--twg-bg)` | 14.68:1 | pass |
| `.twg-copy-btn` | `var(--twg-fg)` | `var(--twg-panel-3)` | 14.39:1 | pass |
| `.twg-details summary` | `var(--twg-fg)` | `var(--twg-panel-3)` | 14.39:1 | pass |
| `.twg-table th` | `var(--twg-fg)` | `var(--twg-panel-3)` | 14.39:1 | pass |
| `body` | `var(--twg-fg)` | `var(--twg-bg)` | 17.74:1 | pass |
| `.twg-print-table th` | `var(--twg-fg)` | `var(--twg-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/video-og-link-aspect-lab.css`
Backdrop token: `--vla-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 26

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 1 |
| `F3_translucent_bg_measured` | 8 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--vla-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.vla-skip` | `var(--vla-bg)` | `var(--vla-cy)` | 11.46:1 | pass |
| `.vla-nav-links a:hover` | `var(--vla-fg)` | `var(--vla-panel-2)` | 15.55:1 | pass |
| `.vla-nav-links a[aria-current="page"]` | `var(--vla-em)` | `var(--vla-em-soft)` | 9.30:1 | pass |
| `.vla-offline-pill` | `var(--vla-em)` | `var(--vla-panel)` | 11.02:1 | pass |
| `.vla-lede code` | `var(--vla-cy)` | `var(--vla-panel-2)` | 10.05:1 | pass |
| `.vla-census-note` | `var(--vla-fg-3)` | `var(--vla-panel)` | 7.80:1 | pass |
| `.vla-tab` | `var(--vla-fg-2)` | `var(--vla-panel)` | 11.72:1 | pass |
| `.vla-tab:hover` | `var(--vla-fg)` | `var(--vla-panel-2)` | 15.55:1 | pass |
| `.vla-tab[aria-selected="true"]` | `var(--vla-fg)` | `linear-gradient(135deg, var(--vla-em-soft), var(--vla-cy-sof` | 13.99:1 | pass |
| `.vla-badge` | `var(--vla-fg-2)` | `var(--vla-panel-2)` | 11.01:1 | pass |
| `.vla-badge--ok` | `var(--vla-em)` | `var(--vla-em-soft)` | 9.30:1 | pass |
| `.vla-badge--warn` | `var(--vla-am)` | `var(--vla-am-soft)` | 9.04:1 | pass |
| `.vla-badge--info` | `var(--vla-cy)` | `var(--vla-cy-soft)` | 9.07:1 | pass |
| `.vla-badge--audit` | `var(--vla-pu)` | `var(--vla-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.vla-btn` | `var(--vla-fg)` | `var(--vla-panel-2)` | 15.55:1 | pass |
| `.vla-btn--primary` | `var(--vla-em)` | `var(--vla-em-soft)` | 9.30:1 | pass |
| `.vla-chip` | `var(--vla-fg-2)` | `var(--vla-panel-2)` | 11.01:1 | pass |
| `.vla-chip[aria-pressed="true"]` | `var(--vla-cy)` | `var(--vla-cy-soft)` | 9.07:1 | pass |
| `.vla-field input[type="search"]` | `var(--vla-fg)` | `var(--vla-bg)` | 17.73:1 | pass |
| `.vla-cli-tag` | `var(--vla-fg-2)` | `var(--vla-panel-3)` | 10.19:1 | pass |
| `.vla-cli-cmd` | `var(--vla-em)` | `var(--vla-bg)` | 11.79:1 | pass |
| `.vla-copy-btn` | `var(--vla-fg)` | `var(--vla-panel-3)` | 14.39:1 | pass |
| `.vla-table th` | `var(--vla-fg)` | `var(--vla-panel-3)` | 14.39:1 | pass |
| `body` | `#111` | `#fff` | 18.88:1 | pass |
| `.vla-print-table th` | `#111` | `#eee` | 16.27:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 25

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/video-storyboard-pareto-glossary-lab.css`
Backdrop token: `--vpg-bg` (source: own)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 28

## Findings

| law | count |
| --- | --- |
| `F1_pair_below_aa` | 7 |
| `F2_pair_below_aaa` | 4 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--vpg-fg)` | `radial-gradient(960px 440px at 8% -4%, rgba(62, 224, 168, 0.` | 17.74:1 | pass |
| `.vpg-skip` | `var(--vpg-bg)` | `var(--vpg-cy)` | 5.93:1 | F2_pair_below_aaa |
| `.vpg-nav-links a:hover` | `var(--vpg-fg)` | `var(--vpg-panel-2)` | 16.19:1 | pass |
| `.vpg-nav-links a[aria-current="page"]` | `var(--vpg-fg)` | `var(--vpg-em-soft)` | 2.31:1 | F1_pair_below_aa |
| `.vpg-offline-pill` | `var(--vpg-em)` | `var(--vpg-panel-2)` | 5.88:1 | F2_pair_below_aaa |
| `.vpg-lede code` | `var(--vpg-cy)` | `var(--vpg-panel-2)` | 5.42:1 | F2_pair_below_aaa |
| `.vpg-provenance-note` | `var(--vpg-fg-2)` | `var(--vpg-panel)` | 14.03:1 | pass |
| `.vpg-tab` | `var(--vpg-fg-2)` | `var(--vpg-panel)` | 14.03:1 | pass |
| `.vpg-tab:hover` | `var(--vpg-fg)` | `var(--vpg-panel-2)` | 16.19:1 | pass |
| `.vpg-tab[aria-selected="true"]` | `var(--vpg-fg)` | `var(--vpg-panel-3)` | 14.39:1 | pass |
| `.vpg-badge` | `var(--vpg-fg)` | `var(--vpg-panel-2)` | 16.19:1 | pass |
| `.vpg-badge--ok` | `var(--vpg-em)` | `var(--vpg-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.vpg-badge--warn` | `var(--vpg-am)` | `var(--vpg-am-soft)` | 1.28:1 | F1_pair_below_aa |
| `.vpg-badge--cy` | `var(--vpg-cy)` | `var(--vpg-cy-soft)` | 1.27:1 | F1_pair_below_aa |
| `.vpg-badge--pu` | `var(--vpg-pu)` | `var(--vpg-pu-soft)` | 1.26:1 | F1_pair_below_aa |
| `.vpg-btn` | `var(--vpg-fg)` | `var(--vpg-panel-2)` | 16.19:1 | pass |
| `.vpg-btn--primary` | `var(--vpg-em)` | `var(--vpg-em-soft)` | 1.19:1 | F1_pair_below_aa |
| `.vpg-btn--primary:hover` | `var(--vpg-bg)` | `var(--vpg-em)` | 6.44:1 | F2_pair_below_aaa |
| `.vpg-chip` | `var(--vpg-fg-2)` | `var(--vpg-panel-2)` | 13.40:1 | pass |
| `.vpg-chip:hover` | `var(--vpg-fg)` | `var(--vpg-panel-3)` | 14.39:1 | pass |
| `.vpg-chip[aria-pressed="true"]` | `var(--vpg-fg)` | `var(--vpg-cy-soft)` | 2.35:1 | F1_pair_below_aa |
| `.vpg-field input[type="search"]` | `var(--vpg-fg)` | `var(--vpg-bg)` | 17.74:1 | pass |
| `.vpg-cli-cmd` | `var(--vpg-fg-2)` | `var(--vpg-bg)` | 14.68:1 | pass |
| `.vpg-copy-btn` | `var(--vpg-fg)` | `var(--vpg-panel-3)` | 14.39:1 | pass |
| `.vpg-details summary` | `var(--vpg-fg)` | `var(--vpg-panel-3)` | 14.39:1 | pass |
| `.vpg-table th` | `var(--vpg-fg)` | `var(--vpg-panel-3)` | 14.39:1 | pass |
| `body` | `var(--vpg-fg)` | `var(--vpg-bg)` | 17.74:1 | pass |
| `.vpg-print-table th` | `var(--vpg-fg)` | `var(--vpg-panel-3)` | 14.39:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 17

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/videos-hub.css`
Backdrop token: `--vh-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 20

## Findings

| law | count |
| --- | --- |
| `F3_translucent_bg_measured` | 8 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--vh-fg)` | `radial-gradient(960px 440px at 12% -6%, rgba(58, 214, 242, 0` | 17.73:1 | pass |
| `.vh-skip` | `#07090e` | `var(--vh-cy)` | 11.46:1 | pass |
| `.vh-nav a:hover` | `var(--vh-fg)` | `var(--vh-panel-2)` | 15.55:1 | pass |
| `.vh-nav a[aria-current="page"]` | `var(--vh-cy)` | `var(--vh-cy-soft)` | 9.07:1 | pass |
| `.vh-offline-pill` | `var(--vh-em)` | `var(--vh-em-soft)` | 9.30:1 | pass |
| `.vh-chip` | `var(--vh-fg-2)` | `var(--vh-panel-2)` | 10.69:1 | pass |
| `.vh-chip[aria-pressed="true"]` | `var(--vh-fg)` | `var(--vh-cy-soft)` | 14.04:1 | pass |
| `.vh-search` | `var(--vh-fg)` | `var(--vh-bg-2)` | 17.07:1 | pass |
| `.vh-reset` | `var(--vh-fg-2)` | `var(--vh-panel-2)` | 10.69:1 | pass |
| `.vh-play-disc` | `var(--vh-fg)` | `rgba(7, 9, 14, 0.82)` | 17.73:1 | pass |
| `.vh-dur-pill` | `var(--vh-fg)` | `rgba(7, 9, 14, 0.88)` | 17.73:1 | pass |
| `.vh-tag` | `var(--vh-fg-2)` | `var(--vh-panel-2)` | 10.69:1 | pass |
| `.vh-tag--captioned` | `var(--vh-am)` | `var(--vh-am-soft)` | 9.04:1 | pass |
| `.vh-tag--flagship` | `var(--vh-em)` | `var(--vh-em-soft)` | 9.30:1 | pass |
| `.vh-btn` | `var(--vh-fg)` | `var(--vh-panel-2)` | 15.55:1 | pass |
| `.vh-btn--primary` | `var(--vh-fg)` | `var(--vh-cy-soft)` | 14.04:1 | pass |
| `.vh-empty` | `var(--vh-fg-2)` | `var(--vh-panel)` | 11.38:1 | pass |
| `.vh-modal` | `var(--vh-fg)` | `var(--vh-panel)` | 16.56:1 | pass |
| `.vh-icon-btn` | `var(--vh-fg)` | `var(--vh-panel-2)` | 15.55:1 | pass |
| `.vh-drawer-links a` | `var(--vh-fg)` | `var(--vh-panel-2)` | 15.55:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 20

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/visual-qa-viewport-lab.css`
Backdrop token: `--vql-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 27

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 3 |
| `F3_translucent_bg_measured` | 14 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--vql-fg)` | `radial-gradient(980px 460px at 10% -6%, rgba(58, 214, 242, 0` | 17.73:1 | pass |
| `.vql-skip` | `var(--vql-bg)` | `var(--vql-cy)` | 11.46:1 | pass |
| `.vql-nav a:hover` | `var(--vql-fg)` | `var(--vql-panel-2)` | 15.55:1 | pass |
| `.vql-nav a[aria-current="page"]` | `var(--vql-cy)` | `var(--vql-cy-soft)` | 9.07:1 | pass |
| `.vql-offline-pill` | `var(--vql-em)` | `var(--vql-em-soft)` | 9.30:1 | pass |
| `.vql-tab` | `var(--vql-fg-2)` | `var(--vql-panel)` | 11.38:1 | pass |
| `.vql-tab:hover` | `var(--vql-fg)` | `var(--vql-panel-2)` | 15.55:1 | pass |
| `.vql-tab[aria-selected="true"]` | `var(--vql-fg)` | `linear-gradient(155deg, var(--vql-cy-soft), rgba(19, 26, 37,` | 14.04:1 | pass |
| `.vql-badge--synthetic` | `var(--vql-am)` | `var(--vql-am-soft)` | 9.04:1 | pass |
| `.vql-badge--audit` | `var(--vql-pu)` | `var(--vql-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.vql-badge--sample` | `var(--vql-cy)` | `var(--vql-cy-soft)` | 9.07:1 | pass |
| `.vql-badge--pass` | `var(--vql-em)` | `var(--vql-em-soft)` | 9.30:1 | pass |
| `.vql-badge--fail` | `var(--vql-rd)` | `var(--vql-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.vql-btn` | `var(--vql-fg)` | `var(--vql-panel-2)` | 15.55:1 | pass |
| `.vql-btn--primary` | `var(--vql-cy)` | `var(--vql-cy-soft)` | 9.07:1 | pass |
| `.vql-chip` | `var(--vql-fg-2)` | `var(--vql-panel-3)` | 10.01:1 | pass |
| `.vql-chip[aria-pressed="true"]` | `var(--vql-cy)` | `var(--vql-cy-soft)` | 9.07:1 | pass |
| `.vql-chip--em[aria-pressed="true"]` | `var(--vql-em)` | `var(--vql-em-soft)` | 9.30:1 | pass |
| `.vql-chip--am[aria-pressed="true"]` | `var(--vql-am)` | `var(--vql-am-soft)` | 9.04:1 | pass |
| `.vql-chip--rd[aria-pressed="true"]` | `var(--vql-rd)` | `var(--vql-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.vql-input,
.vql-select` | `var(--vql-fg)` | `var(--vql-panel)` | 16.56:1 | pass |
| `.vql-detail-box` | `var(--vql-fg-2)` | `var(--vql-panel)` | 11.38:1 | pass |
| `.vql-caveat` | `var(--vql-fg-2)` | `var(--vql-am-soft)` | 9.66:1 | pass |
| `.vql-table th` | `var(--vql-fg)` | `var(--vql-panel-3)` | 14.56:1 | pass |
| `.vql-foot a:hover` | `var(--vql-cy)` | `var(--vql-panel)` | 10.70:1 | pass |
| `body` | `#000` | `#fff` | 21.00:1 | pass |
| `.vql-panel,
  .vql-card,
  .vql-hero` | `#000` | `#fff` | 21.00:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 24

## Census (no ratio possible)

_Nothing skipped._

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/web-governance-eval-lab.css`
Backdrop token: `--wgl-bg` (source: own)
Backdrop RGB: `[7.0, 9.0, 14.0]`
Tokens: 1347 · pairs audited: 30

## Findings

| law | count |
| --- | --- |
| `F2_pair_below_aaa` | 2 |
| `F3_translucent_bg_measured` | 9 |

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `body` | `var(--wgl-fg)` | `radial-gradient(940px 420px at 6% -5%, rgba(62, 224, 168, 0.` | 17.73:1 | pass |
| `.wgl-skip` | `var(--wgl-bg)` | `var(--wgl-cy)` | 11.46:1 | pass |
| `.wgl-nav-links a:hover` | `var(--wgl-fg)` | `var(--wgl-panel-2)` | 15.55:1 | pass |
| `.wgl-nav-links a[aria-current="page"]` | `var(--wgl-em)` | `var(--wgl-em-soft)` | 9.30:1 | pass |
| `.wgl-offline-pill` | `var(--wgl-fg-2)` | `var(--wgl-panel)` | 11.38:1 | pass |
| `.wgl-lede code` | `var(--wgl-cy)` | `var(--wgl-panel-3)` | 9.41:1 | pass |
| `.wgl-tab` | `var(--wgl-fg-2)` | `var(--wgl-panel)` | 11.38:1 | pass |
| `.wgl-tab:hover` | `var(--wgl-fg)` | `var(--wgl-panel-2)` | 15.55:1 | pass |
| `.wgl-panel-head code` | `var(--wgl-cy)` | `var(--wgl-panel-3)` | 9.41:1 | pass |
| `.wgl-badge` | `var(--wgl-fg-2)` | `var(--wgl-panel-2)` | 10.69:1 | pass |
| `.wgl-badge--audit` | `var(--wgl-cy)` | `var(--wgl-cy-soft)` | 9.07:1 | pass |
| `.wgl-badge--synthetic` | `var(--wgl-pu)` | `var(--wgl-pu-soft)` | 6.83:1 | F2_pair_below_aaa |
| `.wgl-badge--sample` | `var(--wgl-fg)` | `var(--wgl-panel-3)` | 14.56:1 | pass |
| `.wgl-badge--pass` | `var(--wgl-em)` | `var(--wgl-em-soft)` | 9.30:1 | pass |
| `.wgl-badge--warn` | `var(--wgl-am)` | `var(--wgl-am-soft)` | 9.04:1 | pass |
| `.wgl-badge--fail` | `var(--wgl-rd)` | `var(--wgl-rd-soft)` | 6.72:1 | F2_pair_below_aaa |
| `.wgl-btn` | `var(--wgl-fg)` | `var(--wgl-panel-2)` | 15.55:1 | pass |
| `.wgl-btn--primary` | `var(--wgl-em)` | `var(--wgl-em-soft)` | 9.30:1 | pass |
| `.wgl-chip` | `var(--wgl-fg-2)` | `var(--wgl-panel-3)` | 10.01:1 | pass |
| `.wgl-chip[aria-pressed="true"]` | `var(--wgl-cy)` | `var(--wgl-cy-soft)` | 9.07:1 | pass |
| `.wgl-chip--em[aria-pressed="true"]` | `var(--wgl-em)` | `var(--wgl-em-soft)` | 9.30:1 | pass |
| `.wgl-sub code` | `var(--wgl-cy)` | `var(--wgl-panel-3)` | 9.41:1 | pass |
| `.wgl-detail-box` | `var(--wgl-fg-2)` | `var(--wgl-panel)` | 11.38:1 | pass |
| `.wgl-parity-cmd` | `var(--wgl-em)` | `var(--wgl-bg)` | 11.79:1 | pass |
| `.wgl-table th` | `var(--wgl-fg)` | `var(--wgl-panel-3)` | 14.56:1 | pass |
| `.wgl-repro pre` | `var(--wgl-em)` | `var(--wgl-panel)` | 11.02:1 | pass |
| `html,
  body` | `#111` | `#fff` | 18.88:1 | pass |
| `.wgl-hero` | `#000` | `#fff` | 21.00:1 | pass |
| `.wgl-badge` | `#111` | `#f3f4f6` | 17.16:1 | pass |
| `.wgl-parity-cmd` | `#000` | `#f5f5f5` | 19.26:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 28

## Census (no ratio possible)

- `bg_unresolved:linear-gradient` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html


# CSS contrast token pairs — WCAG 2.1

File: `site/ztb.css`
Backdrop token: `--bg` (source: shared)
Backdrop RGB: `[255.0, 255.0, 255.0]`
Tokens: 1347 · pairs audited: 1

## Findings

_No findings._

## Pairs

| selector | fg | bg | ratio | law |
| --- | --- | --- | --- | --- |
| `.ztb-seg button[aria-pressed="true"]` | `var(--fg)` | `var(--panel2)` | 18.05:1 | pass |

## Advisories (rc-neutral)

- `A1_pair_passes_aaa` x 1

## Census (no ratio possible)

- `fg_unresolved:inherit` x 1

## Sources

- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
- https://www.w3.org/TR/css-color-4/#color-mix
- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html
