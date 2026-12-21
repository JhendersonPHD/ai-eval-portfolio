# Benchmark prompt-complexity coverage — prompt-complexity coverage

- n tasks: 40 · step bands: 13 / 17 / 10 · constraint bands: 10 / 21 / 9
- coverage: 9/9 cells (100.0%) · uncovered: none

| steps | 0-1 | 2-4 | 5+ | row total |
| --- | ---: | ---: | ---: | ---: |
| 1-3 | 4 | 7 | 2 | 13 |
| 4-8 | 3 | 11 | 3 | 17 |
| 9+ | 3 | 3 | 4 | 10 |
| col total | 10 | 21 | 9 | 40 |

## Band definitions

- steps: 1-3 = low, 4-8 = mid, 9+ = high (inclusive; last band open)
- constraints: 0-1 / 2-4 / 5+ (inclusive; last band open)
- complexity score = steps + 2 x constraints

## Top 3 tasks by complexity score

| rank | task | steps | constraints | score |
| ---: | --- | ---: | ---: | ---: |
| 1 | task_0026 | 9 | 6 | 21 |
| 2 | task_0038 | 11 | 5 | 21 |
| 3 | task_0017 | 10 | 5 | 20 |
