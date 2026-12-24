# bench_delta_summary live sweep — 2026-12-24 (mm4 wave 254)

No baseline/candidate snapshot PAIRS exist in the corpus: every study
ships ONE results.json. The gate workflow this CLI enables is to snapshot
run N as baseline and diff run N+1; today's sweep proves the engine on the
pair-shaped data that does exist, all read-only.

| pair | rc | summary |
|---|---|---|
| same-file clean proof (`result.json` → `result.json`) | 0 | bench_delta_summary: 8 metrics, 0 laws, 8 advisories -> rc 0 |
| spec vs report (`spec_live.json` → `report.json`) | 2 | bench_delta_summary: 18 metrics, 18 laws, 0 advisories -> rc 2 |
| drift vs repair studies (`results.json` → `results.json`) | 2 | bench_delta_summary: 128 metrics, 128 laws, 0 advisories -> rc 2 |
| results vs telemetry capture (`results.json` → `live-capture-2026-12-18.json`) | 2 | bench_delta_summary: 1499 metrics, 1499 laws, 0 advisories -> rc 2 |
| results vs subset config (`results.json` → `subset_config.json`) | 2 | bench_delta_summary: 14 metrics, 13 laws, 1 advisories -> rc 2 |
| before/after fixture pair (`tools.json` → `tools_after.json`) | 1 | no paired numeric metrics between the two files (schema drift?) |

## Fail-closed probes observed
- rc 1 `not a file` (missing paths)
- rc 1 `top level must be a JSON object` (list-root file)
- rc 1 `invalid JSON constant 'NaN'` (json.loads default would accept it)
- rc 1 `no paired numeric metrics` (tools.json vs tools_after.json: schema
  change with zero shared numeric dot paths — R2 dominance is the honest signal)
- rc 1 `threshold-pct/improve-pct must be positive` (--threshold-pct 0)

## Reference detail (cli-flag-parity pair)
- rows=18 laws=18 R2=18 — table above in bench-delta-summary-audit.md
