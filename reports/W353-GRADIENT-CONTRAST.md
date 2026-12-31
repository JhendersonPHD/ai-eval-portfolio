# Gradient-backdrop contrast audit

Schema `l3-portfolio/gradient-backdrop-contrast/v1` · tool 1.0.0 · deterministic (no clock).

**3 pairs · 1 errors · 2 advisories** · by_law `{"A1": 1, "A2": 0, "A3": 1, "A4": 0, "A5": 0, "A6": 0, "E1": 1}`

## Pairs

| id | role | backdrop | stops | worst | at | best | AA |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `audit-scope-estimator-ln126` | text | gradient | 2 | 14.8518 | 0.0000 | 15.7535 | pass |
| `jepa-vs-llm-eval-translation-matrix-ln401` | text | gradient | 2 | 12.7207 | 0.0000 | 15.1147 | pass |
| `kv-slo-envelope-demo-ln42` | text | gradient | 2 | 1.6675 | 1.0000 | 4.2360 | FAIL |

## Findings

- **A1** `kv-slo-envelope-demo-ln42` (pair) — aaa_miss — the worst ratio misses the AAA threshold (text roles only) · `{"aaa": 7.0, "role": "text", "worst_ratio": 1.6675}`
- **A3** `kv-slo-envelope-demo-ln42` (pair) — contrast_swing — best/worst ratio spread across the backdrop is large · `{"best_ratio": 4.236, "knob": 2.0, "swing": 2.5402, "worst_ratio": 1.6675}`
- **E1** `kv-slo-envelope-demo-ln42` (pair) — below_aa — the WORST ratio along the backdrop misses the role's AA threshold · `{"at": 1.0, "at_declared_stop": true, "backdrop": "gradient", "role": "text", "shortfall": 2.8325, "threshold": 4.5, "worst_ratio": 1.6675}`

## Sources

- https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
- https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html
- https://www.w3.org/TR/2024/REC-WCAG22-20241212/
- https://drafts.csswg.org/css-images-3/#color-stop-syntax
