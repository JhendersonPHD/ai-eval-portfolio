# Portfolio JSON Fixture Schema

Status: measured 2026-12-31 against `tools/*_example.json` (104 files,
all parse as JSON). This doc describes what exists; it does not invent
fields. Where a fixture has no `schema` key, the consuming tool's
parser is the source of truth.

## Inventory (measured)
| Fact | Count |
|---|---|
| `tools/*_example.json` files | 104 |
| Parse as JSON | 104 / 104 (103 top-level objects, 1 top-level list: `check_h3_archetype_diversity_example.json`) |
| Carry a `schema` key | 41 |
| Carry a `title` key | 62 |
| `schema` matching `l3-portfolio/<slug>/v<digit>` | 41 / 41 |

## Naming and placement

- Fixtures live next to their tool: `tools/<tool>_example.json`
  (e.g. `tools/benchmark-matrix-example.json` next to
  `tools/benchmark_matrix.py`).
- Synthetic only: no real user data, no host names, no LAN IPs, no
  secrets. Names like `synth-base-2026-12-01` and `agent-pro` are
  placeholders, not measurements of a real run.
- CSV siblings (`*_example.csv`) exist for tabular tools; this doc
  covers the JSON majority. XML/JSON-LD fixtures (`@context` /
  `@graph`) follow their own standards, not the archetypes below.

## Common conventions

1. **`schema` (41 files, optional but preferred).** Form:
   `l3-portfolio/<kebab-slug>/v<digit>`, e.g.
   `l3-portfolio/benchmark-matrix/v1`. Bump the digit on a breaking
   field change; never rename the slug.
2. **`title` (62 files, optional).** Human-readable label for the
   fixture, e.g. "Synthetic eval run regression changelog".
3. **No envelope wrapper.** Top-level keys are the payload itself
   (`runs`, `steps`, `configs`, `baseline`/`candidate`). There is no
   shared `{data: ...}` envelope.
4. **`status` is tool-local, not global.** Observed values include
   `pass` / `warn` / `fail` (benchmark-matrix), `verified` /
   `present` / `missing` / `pending` (checklist tools), and
   `satisfied` / `partial` / `not_applicable` (rubric tools). Do not
   assume `pass`/`fail` everywhere — read the consuming tool.
5. **Numbers are plain JSON numbers** (no string-encoded metrics);
   units, when needed, live in a sibling `unit` field.

## Archetype 1 — Benchmark matrix (schema'd)

Example: `tools/benchmark-matrix-example.json`
(`schema: l3-portfolio/benchmark-matrix/v1`).

```json
{
  "schema": "l3-portfolio/benchmark-matrix/v1",
  "runs": [
    {
      "name": "judge-agreement | golden set A",
      "metric": "agreement",
      "value": 92.0,
      "unit": "%",
      "baseline": 84.0,
      "status": "pass",
      "notes": "Cohen's kappa 0.87; rubric-first scoring"
    }
  ]
}
```

| Field | Required | Notes |
|---|---|---|
| `schema` | yes | `l3-portfolio/benchmark-matrix/v1` |
| `runs[]` | yes | One entry per measured claim |
| `runs[].name` | yes | Free text; `\|` separates claim from scope |
| `runs[].metric` / `value` / `unit` | yes | `value` numeric; `unit` e.g. `%`, `ms`, `items`, `tok/s` |
| `runs[].baseline` | no | Comparable prior value, same unit |
| `runs[].status` | yes | `pass` / `warn` / `fail` |
| `runs[].notes` | no | Evidence detail (kappa, harness, controls) |

## Archetype 2 — Baseline vs candidate regression

Example: `tools/benchmark_regression_example.json` (no `schema` key;
the consuming tool defines the contract).

```json
{
  "title": "Synthetic eval run regression changelog (wave-191 dogfood)",
  "directions": {"latency_ms": "lower", "tokens_out": "lower"},
  "baseline": {"run_name": "synth-base-2026-12-01", "metrics": {"acc": 0.712}},
  "candidate": {"run_name": "synth-cand-2026-12-21", "metrics": {"acc": 0.781}}
}
```

| Field | Required | Notes |
|---|---|---|
| `title` | no | Label for the changelog |
| `directions` | yes | Map metric name → `lower` or `higher` (which direction is better) |
| `baseline` / `candidate` | yes | Each: `run_name` (string) + `metrics` (flat name → number map) |
| `metrics` keys | — | May differ between baseline and candidate; missing keys are new/dropped metrics, not errors |

## Archetype 3 — Agent trajectory timeline

Example: `tools/agent_trajectory_timeline_example.json` (no `schema`
key).

```json
{
  "title": "Agent Trajectory <demo> & notes",
  "steps": [
    {"id": "t1", "kind": "thought", "label": "Plan: search then verify",
     "detail": "Pick sources", "duration_ms": 400, "tokens": 30}
  ]
}
```

| Field | Required | Notes |
|---|---|---|
| `title` | no | Free text; HTML-escaping is the renderer's job |
| `steps[]` | yes | Ordered; `id` values (`t1`, `t2`, …) are sequential |
| `steps[].id` / `kind` / `label` | yes | `kind` observed: `thought`, `tool_call`, `observation`, `error`, `final` |
| `steps[].detail` | no | Short free-text annotation |
| `steps[].duration_ms` | no | Integer; `0` allowed for terminal `final` steps |
| `steps[].tokens` | no | Integer token count when the step consumed tokens |

## Archetype 4 — Pareto frontier configs

Example: `tools/agent_eval_pareto_frontier_example.json` (no `schema`
key).

```json
{
  "configs": [
    {"id": "agent-pro", "cost": 2.4, "pass_rate": 0.86, "tokens": 9600}
  ]
}
```

| Field | Required | Notes |
|---|---|---|
| `configs[]` | yes | One entry per candidate configuration |
| `configs[].id` | yes | Unique slug; duplicate rows (e.g. `agent-twin`) are allowed and must be handled by the tool |
| `configs[].cost` | yes | Numeric, same currency/unit across all rows |
| `configs[].pass_rate` | yes | Fraction in [0, 1] |
| `configs[].tokens` | yes | Integer token budget |

## Adding a new fixture

1. Copy the closest archetype above; keep field names identical.
2. Add `schema: l3-portfolio/<slug>/v1` if the tool does not already
   define one — and make the tool read it, or drop it.
3. Keep values synthetic and unit-consistent within a file.
4. Run the consuming tool against the fixture and the targeted test
   before committing; a fixture that no tool reads is dead weight.
5. Re-measure the inventory table above if the file count changes.

## Out of scope

- Full JSON Schema (draft) definitions per tool — add one only when a
  tool starts validating, not speculatively.
- `tests/fixtures/` (HTML mobile-overflow cases) and `site/*.json`
  (lab data) — separate formats, separate docs.
