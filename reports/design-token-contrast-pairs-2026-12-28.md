# Design-token pair contrast — style.css (W471)

Schema: `l3-portfolio/design-token-contrast-pairs/v1` v1.0.0. Read-only, stdlib, offline. Errors move rc; advisories only with --strict.

| pair | theme | role | fg | bg | ratio | verdict |
|---|---|---|---|---|---|---|
| accent-border | base | ui | --accent | --bg | 7.14:1 | pass |
| accent-border | light | ui | --accent | --bg | 6.70:1 | pass |
| accent-border | print | ui | --accent | --bg | 6.70:1 | pass |
| accent-link | base | text | --accent | --bg | 7.14:1 | pass |
| accent-link | light | text | --accent | --bg | 6.70:1 | A1 pair_below_aaa |
| accent-link | print | text | --accent | --bg | 6.70:1 | A1 pair_below_aaa |
| accent-on-panel | base | text | --accent | --panel | 6.47:1 | A1 pair_below_aaa |
| accent-on-panel | light | text | --accent | --panel | 6.70:1 | A1 pair_below_aaa |
| accent-on-panel | print | text | --accent | --panel | 6.70:1 | A1 pair_below_aaa |
| accent2-on-bg | base | text | --accent2 | --bg | 4.47:1 | E3 pair_below_aa |
| accent2-on-bg | light | text | --accent2 | --bg | 8.98:1 | pass |
| accent2-on-bg | print | text | --accent2 | --bg | 7.90:1 | pass |
| body | base | text | --fg | --bg | 16.55:1 | pass |
| body | light | text | --fg | --bg | 17.87:1 | pass |
| body | print | text | --fg | --bg | 18.88:1 | pass |
| body-on-raise | base | text | --fg | --bg2 | 15.86:1 | pass |
| body-on-raise | light | text | --fg | --bg2 | 16.94:1 | pass |
| body-on-raise | print | text | --fg | --bg2 | 18.88:1 | pass |
| dim-on-bg | base | text | --dim | --bg | 6.82:1 | A1 pair_below_aaa |
| dim-on-bg | light | text | --dim | --bg | 6.39:1 | A1 pair_below_aaa |
| dim-on-bg | print | text | --dim | --bg | 10.35:1 | pass |
| dim-on-panel | base | text | --dim | --panel | 6.18:1 | A1 pair_below_aaa |
| dim-on-panel | light | text | --dim | --panel | 6.39:1 | A1 pair_below_aaa |
| dim-on-panel | print | text | --dim | --panel | 10.35:1 | pass |
| hairline | base | ui | --line | --bg | 1.38:1 | E3 pair_below_aa |
| hairline | light | ui | --line | --bg | 1.23:1 | E3 pair_below_aa |
| hairline | print | ui | --line | --bg | 1.48:1 | E3 pair_below_aa |
| hairline-strong | base | ui | --line2 | --bg | 1.66:1 | E3 pair_below_aa |
| hairline-strong | light | ui | --line2 | --bg | 1.41:1 | E3 pair_below_aa |
| hairline-strong | print | ui | --line2 | --bg | 2.56:1 | E3 pair_below_aa |
| muted-on-bg | base | text | --muted | --bg | 7.88:1 | pass |
| muted-on-bg | light | text | --muted | --bg | 7.58:1 | pass |
| muted-on-bg | print | text | --muted | --bg | 10.35:1 | pass |
| muted-on-panel | base | text | --muted | --panel | 7.14:1 | pass |
| muted-on-panel | light | text | --muted | --panel | 7.58:1 | pass |
| muted-on-panel | print | text | --muted | --panel | 10.35:1 | pass |
| ok-status | base | text | --ok | --bg | 11.00:1 | pass |
| ok-status | light | text | --ok | --bg | 7.68:1 | pass |
| ok-status | print | text | --ok | --bg | 5.48:1 | A1 pair_below_aaa |
| panel-copy | base | text | --fg | --panel | 15.01:1 | pass |
| panel-copy | light | text | --fg | --panel | 17.87:1 | pass |
| panel-copy | print | text | --fg | --panel | 18.88:1 | pass |
| panel-edge | base | ui | --line2 | --panel | 1.51:1 | E3 pair_below_aa |
| panel-edge | light | ui | --line2 | --panel | 1.41:1 | E3 pair_below_aa |
| panel-edge | print | ui | --line2 | --panel | 2.56:1 | E3 pair_below_aa |
| secondary | base | text | --fg2 | --bg | 11.89:1 | pass |
| secondary | light | text | --fg2 | --bg | 12.40:1 | pass |
| secondary | print | text | --fg2 | --bg | 14.63:1 | pass |
| warn-status | base | text | --warn | --bg | 11.02:1 | pass |
| warn-status | light | text | --warn | --bg | 6.80:1 | A1 pair_below_aaa |
| warn-status | print | text | --warn | --bg | 7.09:1 | pass |

## Findings

- A1 (advisory) accent-link / light — pair_below_aaa: --accent on --bg => 6.70:1, passes AA but below AAA (7.0:1) for text
- A1 (advisory) accent-on-panel / base — pair_below_aaa: --accent on --panel => 6.47:1, passes AA but below AAA (7.0:1) for text
- E3 (error) accent2-on-bg / base — pair_below_aa: --accent2 on --bg => 4.47:1, below AA (4.5:1) for text
- A1 (advisory) dim-on-bg / light — pair_below_aaa: --dim on --bg => 6.39:1, passes AA but below AAA (7.0:1) for text
- A1 (advisory) dim-on-panel / base — pair_below_aaa: --dim on --panel => 6.18:1, passes AA but below AAA (7.0:1) for text
- E3 (error) hairline / light — pair_below_aa: --line on --bg => 1.23:1, below AA (3.0:1) for ui
- E3 (error) hairline-strong / light — pair_below_aa: --line2 on --bg => 1.41:1, below AA (3.0:1) for ui
- A1 (advisory) ok-status / print — pair_below_aaa: --ok on --bg => 5.48:1, passes AA but below AAA (7.0:1) for text
- E3 (error) panel-edge / light — pair_below_aa: --line2 on --panel => 1.41:1, below AA (3.0:1) for ui
- A1 (advisory) warn-status / light — pair_below_aaa: --warn on --bg => 6.80:1, passes AA but below AAA (7.0:1) for text

TOTAL: 17 pair(s) x 3 theme(s), 4 error(s), 6 advisory(ies).
