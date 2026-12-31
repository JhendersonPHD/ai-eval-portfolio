# Benchmark JSON schema-identity audit — `runs`

Schema `l3-portfolio/bench-json-schema-id/v1` · 141 files · 107 markers declared · 105 distinct · 34 absent · 1 colliding

**Errors** — S1: 4 · S2: 0 · S3: 1 · S4: 1 · S5: 0 · D1: 2 · D2: 0 · D3: 0

## ERROR (8)
- `eval-failure-trend-explorer/results.json:1` **D1 unparseable** — not JSON: Expecting value: line 1 column 1 (char 0)
- `grounding-filter-table/results.json:1` **D1 unparseable** — not JSON: Expecting value: line 1 column 1 (char 0)
- `jepa-real-weights-eval/results.json:1` **S4 marker_type** — schema_version is int (1), not a non-empty string: the identity claim is unreadable to any consumer that expects the marker grammar
- `mobile-390-audit/results.json:1` **S1 marker_grammar** — schema='mm2.mobile_390_audit/1' does not match the namespaced <ns>/<slug>/v<major> grammar accepted for this key: a consumer cannot split the claim into name and major version
- `mobile-390-full-w242:1` **S3 marker_collision** — marker 'mm2.mobile_390_playwright/1' is claimed by 3 run directories (mobile-390-full-w242, mobile-390-playwright, mobile-390-playwright-w242): the identity does not identify, so a consumer routing on it cannot tell them apart
- `mobile-390-full-w242/results.json:1` **S1 marker_grammar** — schema='mm2.mobile_390_playwright/1' does not match the namespaced <ns>/<slug>/v<major> grammar accepted for this key: a consumer cannot split the claim into name and major version
- `mobile-390-playwright-w242/results.json:1` **S1 marker_grammar** — schema='mm2.mobile_390_playwright/1' does not match the namespaced <ns>/<slug>/v<major> grammar accepted for this key: a consumer cannot split the claim into name and major version
- `mobile-390-playwright/results.json:1` **S1 marker_grammar** — schema='mm2.mobile_390_playwright/1' does not match the namespaced <ns>/<slug>/v<major> grammar accepted for this key: a consumer cannot split the claim into name and major version

## ADVISORY (32)
- `<corpus>:1` **A3 marker_grammar_split** — the corpus declares markers under 2 grammars (bare <slug>/<major>, namespaced <ns>/<slug>/v<major>): each is legal for its own key, but a consumer that does not know which to expect must branch
- `case-study-digest/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `coding-rl-eval/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `coordinate-ruler-perceptual-gate/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `cost-breakdown-stacked-bar/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `decoy-roster-identity-gate/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `eval-bench-repro/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `eval-pipeline-production/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `grant-timeline/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `jepa-world-model-eval/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `judge-compare/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `judge-consistency/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `lora-domain-eval/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `memory-split-brain-fact-drift/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `meta-mcp-firewall/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `moe-kv-slo-eval/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `multi-agent-falsification/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `multimodal-reference-node-parity/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `multimodal-temporal-qa/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- `otel-genai-trace-eval/results.json:1` **A1 marker_absent** — neither schema nor schema_version is present: the document makes no identity claim, so it cannot be versioned or routed by a consumer
- … 12 more
