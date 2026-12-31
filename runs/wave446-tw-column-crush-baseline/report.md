# `.tw` column-crush audit (wave 446)

schema `mm2.tw_column_crush_audit/1` · min_cols 4 · baseline true · all_pages false

| viewport | pages | tables | wide | gated | nested | cells | crushed | gated crushed | nested crushed | absorbed | mid-token | numeric | worst row | scroll | artificial |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| w375 (375) | 65 | 166 | 102 | 70 | 32 | 4074 | 3039 | 1523 | 838 | 3 | 3509 | 553 | 2744 | 6 | 0 |
| w390 (390) | 65 | 166 | 102 | 70 | 32 | 4074 | 2906 | 1439 | 814 | 3 | 3090 | 504 | 2351 | 6 | 0 |

Page-level overflow (informational, not a gate): w375: ['multi-agent-falsification-gates.html'], w390: ['multi-agent-falsification-gates.html']
