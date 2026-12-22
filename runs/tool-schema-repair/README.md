# Tool-calling schema repair & retry cost

Deterministic offline benchmark driven by
[`tools/tool_schema_eval.py`](../../tools/tool_schema_eval.py). A model emits
a tool call as text; the benchmark measures whether a local repair pipeline
can turn it into a schema-valid call at **zero token cost**, and what a
schema-guided model retry costs for the calls it cannot. Stdlib only: no
network, no credentials, no wall-clock fields, no randomness. Two consecutive
builds are byte-identical (`results.json` md5
`77b8e647636b03d174ca7b7b297e1f90`, `config_sha256`
`56263f98d2769a017e812c7078c2cd8ef18dcfdff5e5592743e58d7d780d2fba`; chart
md5 `040b46d55d823ccf667884e820666c8e`).

Not registered in `run_all_benchmarks.py` — standalone tool, not a
case-study harness.

## Dataset census

17 malformed calls over 4 fictional tool schemas, 16 corruption classes,
843 raw characters:

| Schema | Required | Declared args |
|---|---|---|
| `get_weather` | `city`, `unit` | `unit` enum `c,f`; `days` integer |
| `search_docs` | `query` | `top_k` integer |
| `create_ticket` | `title`, `priority` | `labels` array; `dry_run` boolean |
| `transfer_funds` | `account_id`, `amount` | `currency` enum `USD,EUR,GBP` |

Each case carries its corruption class, its ground-truth argument object
(where one exists), and its schema-guided retry path. Three cases are
deliberately unrecoverable: `c13` (schema-valid but the wrong city — no
validator can see it), `c16` (duplicate key — last-wins is a guess, so the
strict parser rejects it rather than silently picking one), `c17`
(underspecified — the amount was never in the conversation, so no retry can
invent it).

## Repair pipeline

Nine pure text→text operators in a **fixed** order; each records whether it
changed the text, so a recovery can be attributed:

`strip_fence` → `unwrap_json_string` → `extract_object` → `strip_comments` →
`trailing_comma` → `unquoted_keys` → `single_quotes` → `python_literals` →
`balance_braces`.

Order matters and is pinned: an escaped object inside a JSON string has no
literal braces to scan, so extraction before unwrapping leaves the escapes
intact and the parse fails. With the wrong order parse recovery measures
`0.8824`; with the shipped order it measures `0.9412`.

Parsing is `json.loads` with both leniencies switched **off**: `NaN` /
`Infinity` rejected, and duplicate keys rejected by an
`object_pairs_hook` instead of silently collapsing.

Two coercions a schema layer may legitimately perform: numeric string →
integer/number (non-integral floats are refused for an integer field), and
`"true"`/`"false"` → boolean. Enum strings are never coerced.

## Metrics

| Quantity | Definition |
|---|---|
| parse recovery | text parses to a JSON object after the operator pipeline |
| schema valid | every required key present, every value matching its declared type/enum, no undeclared arg |
| locally repaired | repaired object **equals** the ground-truth argument object |
| overhead tokens | Σ over retries of (repair-prompt tokens + retry completion tokens), `ceil(chars/4)` |
| tokens per resolved case | overhead / resolved |
| unrecoverable | cases with no local repair **and** no retry path |

`locally_repaired` is exact argument equality, not schema validity: `c13` is
schema-valid and still wrong, so it is counted as an unrecovered failure.

## Measured headline (committed)

| Retries | Resolved | Overhead tokens | Tokens / resolved |
|---|---|---|---|
| 0 | 10 / 17 | 0 | 0.0 |
| 1 | 13 / 17 | 313 | 24.08 |
| 2 | 14 / 17 | 507 | 36.21 |
| 3 | 14 / 17 | 507 | 36.21 |

Parse recovery `0.9412`, schema-valid `0.6471`, local repair `0.5882`.
Local repair resolves 10 of 17 cases at **zero** token cost; a one-round
retry buys 3 more for 313 tokens; a second round buys 1 more (`c12`, the
model defends its out-of-enum value once) for another 194. A third round
buys nothing. The ceiling is 14/17 — `c13`, `c16` and `c17` are not retry
problems.

## Files

| File | Role |
|---|---|
| `results.json` | Committed metrics (schema `tool-schema-repair/1`) |
| `schema_repair_chart.svg` | Dark-mode per-class outcome bars + retry budget curve, hand-written SVG (no matplotlib), a11y-labelled |
| `test_tool_schema_eval.py` | Offline suite (53 tests) |
| `../../tools/tool_schema_eval.py` | Fixture, operators, validator, retry model, chart writer, `--check` / `--print` |

## Reproduce

```bash
python3 tools/tool_schema_eval.py            # write results.json + schema_repair_chart.svg
python3 tools/tool_schema_eval.py --print    # per-case and per-budget tables
python3 tools/tool_schema_eval.py --check    # committed artifacts match a fresh rebuild (exit 1 on drift)
python3 -m pytest runs/tool-schema-repair/test_tool_schema_eval.py -q
```

## Related work (live search, 2026-12-20)

External benchmarks and repair methods this harness is modelled against:

- CHECKJSON — conservative post-hoc repair for broken tool calls — <https://www.alphaxiv.org/abs/2611.checkjson-tool-call-repair.pdf>
- PRFC — progressive recovery from function-calling errors — <https://aclanthology.org/2026.findings-emnlp.1762.pdf>
- ContractRL — shielded GRPO for auditable tool-call repair — <https://arxiv.org/html/2610.00328v2>
- Beyond Function Calling — tool-using agents under tool-environment unreliability — <https://arxiv.org/html/2606.25819v2>
- Robust Function Calling under interface drift — <https://arxiv.org/html/2610.23342>
