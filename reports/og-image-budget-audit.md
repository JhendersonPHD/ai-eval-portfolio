# Open-graph social-preview aspect & byte-cap audit (W353)

- schema: `l3-portfolio/og-image-budget/v1`
- manifest: `l3-portfolio/ai-eval-portfolio/tools/og_image_budget_example.json`
- entries checked: 5
- **findings: 7** (byte_cap_exceeded x1, entry_incomplete x2, format_unsupported x2, ratio_off_og x2)
- A1 near-cap advisories (rc-neutral): 1

Budgets: 1200x630 (1.91:1, +/-1% ratio tolerance) · file strictly under 5 MB (X-card law; entry > manifest > default cap resolution) · png/jpg/jpeg only (ogdynamic.com/blog/og-image-size-guide; krumzi.com/blog/og-image-size-cheat-sheet-1200x630; tool.teamzlab.com/seo/og-image-preview-validator).

## Findings

| id | law | kind | detail |
|---|---|---|---|
| `adversarial-guardrail-og` | G1 | `ratio_off_og` | 1200x600 ratio 2.0000:1 deviates 5.00% from OG 1.9048:1 (1200x630, tolerance 1%) |
| `adversarial-guardrail-og` | G3 | `format_unsupported` | format 'gif', social preview allows png/jpg/jpeg |
| `eval-pipeline-production-og` | G2 | `byte_cap_exceeded` | 6200000 bytes >= cap 5000000 (law: strictly under cap; delta +1200000) |
| `eval-pipeline-production-og` | G3 | `format_unsupported` | format 'webp', social preview allows png/jpg/jpeg |
| `hero-project-overview-og` | G1 | `ratio_off_og` | 1920x1080 ratio 1.7778:1 deviates 6.67% from OG 1.9048:1 (1200x630, tolerance 1%) |
| `rag-faithfulness-og` | E0 | `entry_incomplete` | missing required key 'bytes' |
| `rag-faithfulness-og` | E0 | `entry_incomplete` | missing required key 'height' |

## Advisories (rc-neutral)

- `hero-project-overview-og` [A1] near_cap: 4600000 bytes >= 90% of cap 5000000 (still under cap)
