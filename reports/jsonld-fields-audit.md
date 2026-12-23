# JSON-LD required-field audit — portfolio (W346)

- schema: `l3-portfolio/jsonld-fields/v1`
- site root: `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site`
- pages scanned: 59 (fragments skipped: 1)
- ld+json blocks: 61 · nodes checked: 79 · pages without ld+json: 0
- **J1 jsonld_field_missing: 35**
- **J2 jsonld_author_unresolved: 3**
- J0 jsonld_parse_error: 0 · read_error: 0
- A1 jsonld_type_unmapped advisories (rc-neutral): 1

## Findings

| page | law | kind | line | detail |
|---|---|---|---|---|
| `site/architecture.html` | J1 | `jsonld_field_missing` | 2 | $: TechArticle requires 'datePublished' |
| `site/case-studies/unified-kv-vulkan-inference-recovery.html` | J1 | `jsonld_field_missing` | 26 | $: TechArticle requires 'datePublished' |
| `site/coordinate-ruler-perceptual-gate.html` | J1 | `jsonld_field_missing` | 26 | $: TechArticle requires 'datePublished' |
| `site/decoy-roster-identity-gate.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/dom-action-replay-validator.html` | J1 | `jsonld_field_missing` | 18 | $: TechArticle requires 'author' |
| `site/dom-action-replay-validator.html` | J1 | `jsonld_field_missing` | 18 | $: TechArticle requires 'datePublished' |
| `site/dom-action-replay-validator.html` | J2 | `jsonld_author_unresolved` | 18 | $: TechArticle author does not resolve (dict without name / empty string) |
| `site/eval-benchmark-reproducibility.html` | J1 | `jsonld_field_missing` | 26 | $: TechArticle requires 'datePublished' |
| `site/eval-pipeline-production.html` | J1 | `jsonld_field_missing` | 26 | $: TechArticle requires 'datePublished' |
| `site/eval-reproduction-guide.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/eval-tier-cards.html` | J1 | `jsonld_field_missing` | 19 | $: FAQPage requires 'name' |
| `site/golden-set-construction.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/grounding-pareto-frontier.html` | J1 | `jsonld_field_missing` | 18 | $: TechArticle requires 'author' |
| `site/grounding-pareto-frontier.html` | J1 | `jsonld_field_missing` | 18 | $: TechArticle requires 'datePublished' |
| `site/grounding-pareto-frontier.html` | J2 | `jsonld_author_unresolved` | 18 | $: TechArticle author does not resolve (dict without name / empty string) |
| `site/interview-mode.html` | J1 | `jsonld_field_missing` | 2 | $: TechArticle requires 'datePublished' |
| `site/jepa-vs-llm-eval-translation-matrix.html` | J1 | `jsonld_field_missing` | 760 | $: TechArticle requires 'datePublished' |
| `site/judge-inter-run-consistency.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/judge-prompt-variant-comparison.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/judge-prompt-variant-matrix.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/lora-eval-on-domain-corpus.html` | J1 | `jsonld_field_missing` | 26 | $: TechArticle requires 'datePublished' |
| `site/memory-split-brain-and-fact-drift-gate.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/meta-mcp-tool-discovery-firewall.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/multi-agent-falsification-gates.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/multi-provider-quota-routing.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/multimodal-judge-comparison.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/multimodal-reference-purity-and-node-parity-gate.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/multimodal-temporal-qa-calibration.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/phd-grant-eval-crosswalk.html` | J1 | `jsonld_field_missing` | 19 | $: TechArticle requires 'datePublished' |
| `site/proof-matrix.html` | J1 | `jsonld_field_missing` | 7 | $: TechArticle requires 'datePublished' |
| `site/publication-impact-timeline.html` | J1 | `jsonld_field_missing` | 19 | $: TechArticle requires 'datePublished' |
| `site/safety-eval-pipeline.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/silent-gateway-quota-rot-and-canary-failover.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/test-suite-production-ledger-pollution-gate.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |
| `site/viewport-hitbox-margin-card.html` | J1 | `jsonld_field_missing` | 18 | $: TechArticle requires 'author' |
| `site/viewport-hitbox-margin-card.html` | J1 | `jsonld_field_missing` | 18 | $: TechArticle requires 'datePublished' |
| `site/viewport-hitbox-margin-card.html` | J2 | `jsonld_author_unresolved` | 18 | $: TechArticle author does not resolve (dict without name / empty string) |
| `site/vlm-computer-use-grounding.html` | J1 | `jsonld_field_missing` | 21 | $: TechArticle requires 'datePublished' |

## Type census (mapped types + members)

- `CollectionPage` x1
- `FAQPage` x1
- `ItemList` x1  _(unmapped -> A1 advisory)_
- `OfferCatalog` x1
- `Person` x1
- `ProfilePage` x1
- `Service` x4
- `SoftwareSourceCode` x1
- `TechArticle` x47
- `VideoObject` x15
- `WebApplication` x5
- `WebSite` x1
