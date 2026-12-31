# Design-token pair contrast — landing.css (W471)

Schema: `l3-portfolio/design-token-contrast-pairs/v1` v1.0.0. Read-only, stdlib, offline. Errors move rc; advisories only with --strict.

| pair | theme | role | fg | bg | ratio | verdict |
|---|---|---|---|---|---|---|
| l-am-on-bg | base | text | --l-am | --l-bg | 11.40:1 | pass |
| l-am-on-bg | light | text | --l-am | --l-bg | 4.42:1 | E3 pair_below_aa |
| l-am-soft-chip | base | text | --l-am | --l-am-soft | 8.32:1 | pass |
| l-am-soft-chip | light | text | --l-am | --l-am-soft | 4.39:1 | E3 pair_below_aa |
| l-body | base | text | --l-fg | --l-bg | 17.73:1 | pass |
| l-body | light | text | --l-fg | --l-bg | 16.86:1 | pass |
| l-cy-on-bg | base | text | --l-cy | --l-bg | 11.46:1 | pass |
| l-cy-on-bg | light | text | --l-cy | --l-bg | 4.10:1 | E3 pair_below_aa |
| l-cy-soft-chip | base | text | --l-cy | --l-cy-soft | 8.32:1 | pass |
| l-cy-soft-chip | light | text | --l-cy | --l-cy-soft | 4.07:1 | E3 pair_below_aa |
| l-dim-on-bg | base | text | --l-dim | --l-bg | 7.34:1 | pass |
| l-dim-on-bg | light | text | --l-dim | --l-bg | 5.65:1 | A1 pair_below_aaa |
| l-em-on-bg | base | text | --l-em | --l-bg | 11.79:1 | pass |
| l-em-on-bg | light | text | --l-em | --l-bg | 3.61:1 | E3 pair_below_aa |
| l-em-soft-chip | base | text | --l-em | --l-em-soft | 8.34:1 | pass |
| l-em-soft-chip | light | text | --l-em | --l-em-soft | 3.61:1 | E3 pair_below_aa |
| l-hairline | base | ui | --l-line | --l-panel | 1.17:1 | E3 pair_below_aa |
| l-hairline | light | ui | --l-line | --l-panel | 1.28:1 | E3 pair_below_aa |
| l-hairline-2 | base | ui | --l-line-2 | --l-panel | 1.39:1 | E3 pair_below_aa |
| l-hairline-2 | light | ui | --l-line-2 | --l-panel | 1.52:1 | E3 pair_below_aa |
| l-hairline-3 | base | ui | --l-line-3 | --l-panel | 1.84:1 | E3 pair_below_aa |
| l-hairline-3 | light | ui | --l-line-3 | --l-panel | 2.03:1 | E3 pair_below_aa |
| l-muted-on-bg | base | text | --l-muted | --l-bg | 8.86:1 | pass |
| l-muted-on-bg | light | text | --l-muted | --l-bg | 6.06:1 | A1 pair_below_aaa |
| l-muted-on-panel | base | text | --l-muted | --l-panel | 8.28:1 | pass |
| l-muted-on-panel | light | text | --l-muted | --l-panel | 6.86:1 | A1 pair_below_aaa |
| l-panel-copy | base | text | --l-fg | --l-panel | 16.56:1 | pass |
| l-panel-copy | light | text | --l-fg | --l-panel | 19.09:1 | pass |
| l-ro-on-bg | base | text | --l-ro | --l-bg | 7.97:1 | pass |
| l-ro-on-bg | light | text | --l-ro | --l-bg | 4.50:1 | E3 pair_below_aa |
| l-secondary | base | text | --l-fg-2 | --l-bg | 11.42:1 | pass |
| l-secondary | light | text | --l-fg-2 | --l-bg | 9.07:1 | pass |

## Findings

- E3 (error) l-am-on-bg / light — pair_below_aa: --l-am on --l-bg => 4.42:1, below AA (4.5:1) for text
- E3 (error) l-am-soft-chip / light — pair_below_aa: --l-am on --l-am-soft => 4.39:1, below AA (4.5:1) for text
- E3 (error) l-cy-on-bg / light — pair_below_aa: --l-cy on --l-bg => 4.10:1, below AA (4.5:1) for text
- E3 (error) l-cy-soft-chip / light — pair_below_aa: --l-cy on --l-cy-soft => 4.07:1, below AA (4.5:1) for text
- A1 (advisory) l-dim-on-bg / light — pair_below_aaa: --l-dim on --l-bg => 5.65:1, passes AA but below AAA (7.0:1) for text
- E3 (error) l-em-on-bg / light — pair_below_aa: --l-em on --l-bg => 3.61:1, below AA (4.5:1) for text
- E3 (error) l-em-soft-chip / light — pair_below_aa: --l-em on --l-em-soft => 3.61:1, below AA (4.5:1) for text
- E3 (error) l-hairline / base — pair_below_aa: --l-line on --l-panel => 1.17:1, below AA (3.0:1) for ui
- E3 (error) l-hairline-2 / base — pair_below_aa: --l-line-2 on --l-panel => 1.39:1, below AA (3.0:1) for ui
- E3 (error) l-hairline-3 / base — pair_below_aa: --l-line-3 on --l-panel => 1.84:1, below AA (3.0:1) for ui
- A1 (advisory) l-muted-on-bg / light — pair_below_aaa: --l-muted on --l-bg => 6.06:1, passes AA but below AAA (7.0:1) for text
- A1 (advisory) l-muted-on-panel / light — pair_below_aaa: --l-muted on --l-panel => 6.86:1, passes AA but below AAA (7.0:1) for text
- E3 (error) l-ro-on-bg / light — pair_below_aa: --l-ro on --l-bg => 4.50:1, below AA (4.5:1) for text

TOTAL: 16 pair(s) x 2 theme(s), 10 error(s), 3 advisory(ies).
