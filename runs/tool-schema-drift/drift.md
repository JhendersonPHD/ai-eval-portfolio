# Tool-schema drift · navigate tool drift — v2 \| breaking

5 parameters compared (name browser_navigate -> browser_navigate): 3 breaking, 2 non-breaking.

## Breaking changes

| # | Parameter | Verdict | Detail |
|---|---|---|---|
| 1 | frame | REMOVED | gone from candidate |
| 2 | timeout | TYPE_CHANGED | number -> integer |
| 3 | viewport | ADDED | new param (required) |

## Non-breaking changes

| # | Parameter | Verdict | Detail |
|---|---|---|---|
| 1 | wait | ADDED | new param (optional) |

## All parameters (baseline order first)

| # | Parameter | Verdict | Breaking | Detail |
|---|---|---|---|---|
| 1 | url | UNCHANGED | no | (no drift) |
| 2 | frame | REMOVED | yes | gone from candidate |
| 3 | timeout | TYPE_CHANGED | yes | number -> integer |
| 4 | viewport | ADDED | yes | new param (required) |
| 5 | wait | ADDED | no | new param (optional) |

tool-schema-drift v1 · deterministic · zero-CDN
