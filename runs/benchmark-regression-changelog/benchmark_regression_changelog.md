# Synthetic eval run regression changelog (wave-191 dogfood)

Baseline `synth-base-2026-12-01` → candidate `synth-cand-2026-12-21` — benchmark regression changelog (metric-level deltas; gains ▲, drops ▼).

| Metric | Baseline | Candidate | Δ | Δ% | Verdict |
| --- | ---: | ---: | ---: | ---: | :-- |
| acc | 0.712 | 0.781 | +0.069 | +9.69% | ▲ gain |
| exact_match | 0.4 | 0.4 | 0 | 0.00% | = tie |
| f1 | 0.655 | 0.641 | -0.014 | -2.14% | ▼ drop |
| judge_agreement | — | 0.88 | — | — | + added |
| latency_ms | 310 | 245 | -65 | -20.97% | ▲ gain |
| legacy_score | 0.3 | — | — | — | - removed |
| refusal_rate | 0.08 | 0.06 | -0.02 | -25.00% | ▲ gain |
| tokens_out | 1200 | 1450 | +250 | +20.83% | ▼ drop |
| weird\|name | 0.5 | 0.5 | 0 | 0.00% | = tie |
| zero_baseline | 0 | 0.25 | +0.25 | — | ▲ gain |

**Summary:** 10 metrics — 4 gains, 2 drops, 2 ties, 1 added, 1 removed.

Gate: rc 3 (a drop exists — CI regression gate fires).

Schema `l3-portfolio/benchmark-regression-changelog/v1`. Deterministic, offline, stdlib-only.
