# Synthetic tool-timeout recovery table

census: cases 15 · categories 5 · recovered 12 · unrecovered 3 · policies 5 · verdict **FAIL**

## Recovery by tool category

| tool_category | cases | recovered | recovery_rate | mean_attempts | policies | case_ids |
|---|---|---|---|---|---|---|
| browser | 3 | 2 | 0.667 | 2.333 | exponential, exponential_jitter, fixed | t01, t02, t03 |
| shell | 3 | 3 | 1.000 | 2.333 | decorrelated, exponential_jitter, linear | t04, t05, t06 |
| file_io | 3 | 2 | 0.667 | 2.000 | exponential, fixed, linear | t07, t08, t09 |
| network | 3 | 2 | 0.667 | 2.333 | decorrelated, exponential, exponential_jitter | t10, t11, t12 |
| vision | 3 | 3 | 1.000 | 2.000 | exponential_jitter, fixed, linear | t13, t14, t15 |

## Unrecovered cases

| case_id | tool_category | timeout_policy | attempts_used | retry_budget | headroom |
|---|---|---|---|---|---|
| t03 | browser | fixed | 2 | 1 | 0 |
| t09 | file_io | exponential | 3 | 2 | 0 |
| t11 | network | decorrelated | 3 | 2 | 0 |

## Policy census

| timeout_policy | cases |
|---|---|
| fixed | 3 |
| linear | 3 |
| exponential | 3 |
| exponential_jitter | 4 |
| decorrelated | 2 |

schema l3-portfolio/tool-timeout-recovery-table/v1 · 15 case rows
