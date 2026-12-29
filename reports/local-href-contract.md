# Local href contract audit

Offline audit of the *contract* carried by local hrefs: query
parameters the target page actually consumes, values present in the
target's registry, and inert anchors. Companion to W325 (ref
authenticity), W340 (fragment resolution), W318 (file resolution).

- schema: `l3-portfolio/local-href-contract/v1`
- tool: `local_href_contract_cli`
- root: `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site`
- html pages: **147**
- exit code: **1**

## Census: 2285 local refs, 61 with query

| signal | count |
|---|---|
| `local_refs` | 2285 |
| `query_refs` | 61 |
| `fragment_refs` | 321 |
| `inert_href` | 0 |
| `skip_external` | 311 |
| `skip_fragment` | 191 |
| `skip_protocol_relative` | 0 |
| `skip_vendor` | 0 |
| `oversize` | 0 |
| `target_missing` | 0 |

**49** error findings, **34** advisories over 83 total rows.

| law | class | meaning | live rows |
|---|---|---|---|
| `H1` | ERROR | javascript: href on a local anchor | 0 |
| `H2` | ERROR | inert href ('' or '#') | 0 |
| `Q1` | ERROR | query parameter never consumed by the target page | 49 |
| `Q2` | ERROR | query value absent from the target registry | 0 |
| `N1` | ADVISORY | page receives query links but has zero URL readers | 2 |
| `V1` | ADVISORY | query (target, param, value) census | 32 |

## `Q1` query parameter never consumed by the target page — 49 error row(s)

| site file | line | value | detail |
|---|---|---|---|
| `adversarial-guardrail-rag-eval.html:54` | 54 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `adversarial-prompt-multimodal-injection-guardrail-precision-recall.html:51` | 51 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:54` | 54 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:211` | 211 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `case-studies/streaming-voice-vision-taint-a11y-verification.html:87` | 87 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `citation-entailment-pareto.html:46` | 46 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `coding-rl-verifiable-rewards-eval.html:52` | 52 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `index.html:1271` | 1271 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `index.html:1271` | 1271 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `interview-mode.html:11` | 11 | `index.html?bench` | target page index.html is linked with query parameter 'bench' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `interview-mode.html:11` | 11 | `index.html?bench` | target page index.html is linked with query parameter 'bench' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `interview-mode.html:11` | 11 | `index.html?chapter` | target page index.html is linked with query parameter 'chapter' 9x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `interview-mode.html:11` | 11 | `index.html?chapter` | target page index.html is linked with query parameter 'chapter' 9x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `interview-mode.html:11` | 11 | `index.html?chapter` | target page index.html is linked with query parameter 'chapter' 9x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `interview-mode.html:11` | 11 | `index.html?mode` | target page index.html is linked with query parameter 'mode' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `interview-mode.html:11` | 11 | `index.html?mode` | target page index.html is linked with query parameter 'mode' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `jepa-world-model-latent-prediction-eval.html:51` | 51 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `live-3toad-moe-kv-slo.html:63` | 63 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `otel-genai-trace-silent-zombie.html:82` | 82 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:12` | 12 | `index.html?bench` | target page index.html is linked with query parameter 'bench' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:12` | 12 | `index.html?bench` | target page index.html is linked with query parameter 'bench' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:12` | 12 | `index.html?chapter` | target page index.html is linked with query parameter 'chapter' 9x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:12` | 12 | `index.html?chapter` | target page index.html is linked with query parameter 'chapter' 9x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:12` | 12 | `index.html?chapter` | target page index.html is linked with query parameter 'chapter' 9x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:12` | 12 | `index.html?mode` | target page index.html is linked with query parameter 'mode' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:12` | 12 | `index.html?mode` | target page index.html is linked with query parameter 'mode' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:15` | 15 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:15` | 15 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:15` | 15 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:15` | 15 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:15` | 15 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:16` | 16 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:21` | 21 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:26` | 26 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:31` | 31 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:36` | 36 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:41` | 41 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:46` | 46 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `proof-matrix.html:51` | 51 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `recruiter-pack.html:133` | 133 | `index.html?bench` | target page index.html is linked with query parameter 'bench' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `recruiter-pack.html:133` | 133 | `index.html?bench` | target page index.html is linked with query parameter 'bench' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `recruiter-pack.html:133` | 133 | `index.html?chapter` | target page index.html is linked with query parameter 'chapter' 9x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `recruiter-pack.html:133` | 133 | `index.html?chapter` | target page index.html is linked with query parameter 'chapter' 9x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `recruiter-pack.html:133` | 133 | `index.html?chapter` | target page index.html is linked with query parameter 'chapter' 9x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `recruiter-pack.html:133` | 133 | `index.html?mode` | target page index.html is linked with query parameter 'mode' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `recruiter-pack.html:133` | 133 | `index.html?mode` | target page index.html is linked with query parameter 'mode' 6x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `recruiter-pack.html:143` | 143 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `test-time-compute-memory-eval.html:51` | 51 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |
| `test-time-compute-verifier-eval.html:51` | 51 | `playground.html?case` | target page playground.html is linked with query parameter 'case' 28x but contains no URL-query reading construct (location.search / URLSearchParams / location.hash) — the parameter is decoration; the browser lands on the default view |

## `N1` page receives query links but has zero URL readers — 2 advisory row(s)

| site file | line | value | detail |
|---|---|---|---|
| `index.html:1` | 1 | `index.html` | 21 query-carrying inbound links, zero URL readers |
| `playground.html:1` | 1 | `playground.html` | 28 query-carrying inbound links, zero URL readers |

## `V1` query (target, param, value) census — 32 advisory row(s)

| target?param=value | referencing pages |
|---|---|
| `audit-sow.html?preset=cua-coding` | 1 referencing page(s) |
| `audit-sow.html?preset=multi-router` | 2 referencing page(s) |
| `audit-sow.html?preset=multimodal-video` | 1 referencing page(s) |
| `audit-sow.html?preset=regulated-rag` | 3 referencing page(s) |
| `index.html?bench=cs14` | 3 referencing page(s) |
| `index.html?bench=cs16` | 3 referencing page(s) |
| `index.html?chapter=ch1` | 3 referencing page(s) |
| `index.html?chapter=ch2` | 3 referencing page(s) |
| `index.html?chapter=ch4` | 3 referencing page(s) |
| `index.html?mode=classes` | 3 referencing page(s) |
| `index.html?mode=pareto` | 3 referencing page(s) |
| `playground.html?case=cs24` | 4 referencing page(s) |
| `playground.html?case=cs25` | 1 referencing page(s) |
| `playground.html?case=cs26` | 3 referencing page(s) |
| `playground.html?case=cs27` | 2 referencing page(s) |
| `playground.html?case=cs28` | 2 referencing page(s) |
| `playground.html?case=cs29` | 1 referencing page(s) |
| `playground.html?case=cs30` | 2 referencing page(s) |
| `playground.html?case=cs31` | 2 referencing page(s) |
| `playground.html?case=cs32` | 2 referencing page(s) |
| `playground.html?case=cs33` | 2 referencing page(s) |
| `playground.html?case=cs34` | 2 referencing page(s) |
| `playground.html?case=cs35` | 2 referencing page(s) |
| `playground.html?case=cs36` | 2 referencing page(s) |
| `proof-matrix.html?study=cs-24` | 1 referencing page(s) |
| `proof-matrix.html?study=cs-27` | 1 referencing page(s) |
| `proof-matrix.html?study=cs-28` | 1 referencing page(s) |
| `proof-matrix.html?study=cs-30` | 1 referencing page(s) |
| `proof-matrix.html?study=cs-33` | 1 referencing page(s) |
| `proof-matrix.html?study=cs-34` | 1 referencing page(s) |
| `proof-matrix.html?study=cs-35` | 1 referencing page(s) |
| `proof-matrix.html?study=cs-36` | 1 referencing page(s) |

## Resolution and skip semantics

- Relative refs resolve against the referencing page's directory; raw value
  first, then percent-decoded (WHATWG URL: servers decode %XX before the
  filesystem). Values decoded with `unquote_plus` (URLSearchParams decodes
  `+` and %XX before `get()`).
- `mailto:`/`tel:` and every absolute scheme are skipped, including
  mailto `?subject=` (a header, not a page parameter). Pure `#frag` links
  are W340's axis; query parts of them are read here.
- Query parsing splits on `&`/`=` then decodes — the application/x-www-form-
  urlencoded parser, same as URLSearchParams.
- Q2 fires only when the target exposes a discoverable registry (quoted keys
  of an object literal named like the parameter's plural, or `data-<param>`)
  attributes; otherwise values are censused (V1) never judged — no guessing.
- Consumption evidence restricted to script rawtext when the page has
  scripts, so a prose mention of 'case' in body copy never silences Q1.

## Exit code

- `0` clean or advisories only
- `1` at least one ERROR (Q1/Q2/H1/H2)
- `2` usage or IO failure
- `3` scanned root inside a banned legacy tree (nothing read)

## Next actions

Owner-gated: either delete the dead parameter from the href, or teach
the target page to consume it (a `?case=` reader in playground.html is
~15 lines given its existing selector). Until one side moves, the
video-era chapter/deep-dive links promise views the site cannot open.
