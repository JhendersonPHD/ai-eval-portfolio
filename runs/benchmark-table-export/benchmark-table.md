## Benchmark regression changelog

*Source: runs/benchmark-regression-changelog/results.json*

| baseline | candidate | delta | delta_pct | direction | metric | verdict |
| ---: | ---: | ---: | ---: | --- | --- | --- |
| 1200.0 | 1450.0 | 250.0 | 20.83 | lower | tokens_out | drop |
| 0.712 | 0.781 | 0.069 | 9.69 | higher | acc | gain |
| 0.4 | 0.4 | 0.0 | 0.0 | higher | exact_match | tie |
| 0.5 | 0.5 | 0.0 | 0.0 | higher | weird\|name | tie |
| 0.655 | 0.641 | -0.014 | -2.14 | higher | f1 | drop |
| 310.0 | 245.0 | -65.0 | -20.97 | lower | latency_ms | gain |
| 0.08 | 0.06 | -0.02 | -25.0 | lower | refusal_rate | gain |
|  | 0.88 |  |  | higher | judge_agreement | added |
| 0.3 |  |  |  | higher | legacy_score | removed |
| 0.0 | 0.25 | 0.25 |  | higher | zero_baseline | gain |
