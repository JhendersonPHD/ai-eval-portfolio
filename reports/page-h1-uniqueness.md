# Page H1 uniqueness

Schema `l3-portfolio/page-h1-uniqueness/v1` · root `site`

**Scanned** 89 html · **judged** 88 · **fragments skipped** 1 · **exactly one h1** 83 · **missing h1** 3 · **multiple h1** 2 · **h1 elements** 88 · **empty h1** 0 · **hidden h1** 0

Errors **5** (E1 3, E2 2) · Advisories **1** (A5 1)

## Findings

| law | page | line | why |
|---|---|---|---|
| E1 | `h3-seam-lipsync-explorer.html` | — | 0 non-empty h1 elements |
| E1 | `kv-slo-cliff-explorer.html` | — | 0 non-empty h1 elements |
| E1 | `rag-fuzz-payload-matrix-explorer.html` | — | 0 non-empty h1 elements |
| E2 | `oss-tools-hub.html` | 101 | 3 non-empty h1 elements: line 101 "Open-Source Evaluation Tools"; line 580 "jepa-occlusion-probe — latent-collapse curve BLOCK"; line 854 "judge-drift-check — rubric tie-break explorer BLOCK" |
| E2 | `viewport-hitbox-margin-card.html` | 62 | 2 non-empty h1 elements: line 62 "Viewport hit-box margin card"; line 78 "Viewport hit-box margin card" |

## Advisories

| law | page | note |
|---|---|---|
| A5 | `page.html` | fragment: no doctype and no <html> tag; a partial cannot declare a page title, so h1 uniqueness is not judged |

_Read-only: one parse per page, nothing written inside the scanned tree, no network, no clock; byte-deterministic_._
