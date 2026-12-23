# CSS Custom Property Audit — css_custom_properties_example.css

`tools/check_css_custom_properties.py` — schema `l3-portfolio/css-custom-property-audit/v1` — exit contract 0 clean / 2 findings / 1 error

## Summary

- Stylesheets scanned: 1
- Tokens: 13 (9 declared, 11 referenced)
- Findings: 5 | Advisories: 3
- Verdict: FINDINGS

## Token ledger (declared vs referenced)

| Token | Verdict | Declarations | References | Declared in | Referenced in |
|---|---|---:|---:|---|---|
| `--Brand` | unused | 1 | 0 | css_custom_properties_example.css:15 | — |
| `--brand` | duplicate | 2 | 2 | css_custom_properties_example.css:11,27 | css_custom_properties_example.css:28,34 |
| `--dead-token` | unused | 1 | 0 | css_custom_properties_example.css:16 | — |
| `--empty-val` | ok | 1 | 1 | css_custom_properties_example.css:17 | css_custom_properties_example.css:39 |
| `--font-body` | ok | 1 | 1 | css_custom_properties_example.css:14 | css_custom_properties_example.css:29 |
| `--ghost` | undefined | 0 | 1 | — | css_custom_properties_example.css:32 |
| `--ghost2` | undefined-rescued | 0 | 1 | — | css_custom_properties_example.css:34 |
| `--legacy` | undefined-rescued | 0 | 1 | — | css_custom_properties_example.css:33 |
| `--loose` | ok | 1 | 1 | css_custom_properties_example.css:8 | css_custom_properties_example.css:38 |
| `--space-1` | ok | 1 | 1 | css_custom_properties_example.css:12 | css_custom_properties_example.css:30 |
| `--space-2` | ok | 1 | 1 | css_custom_properties_example.css:13 | css_custom_properties_example.css:30 |
| `--space-3` | ok | 1 | 1 | css_custom_properties_example.css:22 | css_custom_properties_example.css:31 |
| `--unterminated` | undefined | 0 | 1 | — | css_custom_properties_example.css:46 |

## Findings

| # | File | Line | Law | Detail |
|---:|---|---:|---|---|
| 1 | tools/css_custom_properties_example.css | 15 | D1_unused_declared_token | --Brand declared at line(s) [15] but never referenced by any var() in the audited set |
| 2 | tools/css_custom_properties_example.css | 16 | D1_unused_declared_token | --dead-token declared at line(s) [16] but never referenced by any var() in the audited set |
| 3 | tools/css_custom_properties_example.css | 32 | D2_undefined_reference_no_fallback | --ghost referenced without fallback at css_custom_properties_example.css:32; declared nowhere in the audited set |
| 4 | tools/css_custom_properties_example.css | 46 | D2_undefined_reference_no_fallback | --unterminated referenced without fallback at css_custom_properties_example.css:46; declared nowhere in the audited set |
| 5 | tools/css_custom_properties_example.css | 27 | D3_duplicate_declaration | --brand declared 2 times; the last declaration wins (source order) |

## Advisories

| # | File | Line | Law | Detail |
|---:|---|---:|---|---|
| 1 | tools/css_custom_properties_example.css | 33 | A1_undefined_reference_with_fallback | --legacy undeclared but rescued by fallback at line(s) [33] |
| 2 | tools/css_custom_properties_example.css | 34 | A1_undefined_reference_with_fallback | --ghost2 undeclared but rescued by fallback at line(s) [34] |
| 3 | tools/css_custom_properties_example.css | 8 | A2_declaration_outside_block | --loose declared at brace depth 0; browsers drop it (needs a rule block) |

