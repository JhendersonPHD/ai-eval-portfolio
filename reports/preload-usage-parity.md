# Preload usage parity — `port_preload_usage_parity_cli.py` (l3-portfolio/preload-usage-parity/v1)

Root: `site` · rc semantics: 0 clean · 1 ERROR (E1/E2) · 2 input.

|census|value|
|---|---:|
| consumers_registered | 100750 |
| pages | 147 |
| pages_with_preloads | 0 |
| preloads_advisories | 0 |
| preloads_clean | 0 |
| preloads_error | 0 |
| preloads_local_judged | 0 |
| preloads_total | 0 |
| skipped_bad_as | 0 |
| skipped_empty | 0 |
| skipped_escaped | 0 |
| skipped_external | 0 |
| skipped_no_as_token | 0 |
| unresolved_refs | 0 |

## Errors (0)

|page:line|law|as|href|detail|
|---|---|---|---|---|
| — | — | — | — | no E1/E2 findings |

## Advisories (0)

|page:line|law|href|detail|
|---|---|---|---|
| — | — | — | none |

Laws: E1 dead_preload (no consumer anywhere in the reachable graph) · E2 destination_mismatch (consumers exist, none at the preload's `as` destination → discarded preload + refetch) · A1 split_destinations · A2 generic_only.
