# MCP Reliability Bench

An **offline tool-call fuzzer + contract scorer** for MCP-style tool
surfaces. Plain English: you publish a tool contract (what arguments it
takes, what types/enums/ranges they allow), a model calls it, and *some
of those calls are wrong* — the model invents an argument that doesn't
exist, forgets a required one, sends `"twenty"` where an integer was
promised, or picks an enum value nobody declared. This bench generates
45 such synthetic calls across 5 tools, scores every one against the
contract with exactly one first-failure verdict, and draws the
**pass/fail breakdown** as a self-contained HTML chart (dark theme, CSS
bars, sortable table, no CDN, no network).

Stdlib only. Deterministic: same seed → byte-identical chart.

## Run

```bash
cd l3-portfolio/ai-eval-portfolio/projects/mcp-reliability-bench
python3 -m mcp_reliability_bench --out out/mcp_reliability_chart.html \
    --json-out out/results.json        # default seed 279
python3 -m pytest tests/ -q            # hand-anchored scorer/fuzz/CLI tests
```

Default suite: 45 cases (5 tools × 9: 2 valid + 7 labelled mutations),
**10 PASS / 35 FAIL, pass rate 22.22%** (`round(10/45, 4) = 0.2222`).
Failure categories, hand-counted: `hallucinated_arg` 5,
`missing_required` 5, `type_mismatch` 5, `format_violation` 5,
`null_value` 5, `enum_violation` 4, `range_violation` 4,
`nested_type_mismatch` 2.

## How the scorer decides (fixed check order, first failure wins)

1. unknown tool → `unknown_tool`
2. argument key not in the contract → `hallucinated_arg`
3. required argument absent → `missing_required`
4. per provided argument, in spec order: `null_value` →
   `type_mismatch` (container) → `nested_type_mismatch` (array item) →
   `enum_violation` → `range_violation` → `format_violation`
   (min length / regex pattern)
5. otherwise → PASS

Pinned precedence quirks the tests anchor: `null` beats type mismatch;
a hallucinated argument beats a missing required one; a missing required
argument beats any per-parameter type check; `bool` is never an integer;
a string where a list is expected is a container `type_mismatch`, not a
nested error; range bounds are inclusive (`limit` 1..50, `duration_min`
5..480, `days` 1..14, `max_bytes` 256..1e6).

## The fuzzer part

- `build_corpus(seed)` deterministically shuffles the 45 labelled cases
  (same multiset for any seed; order changes).
- `random_valid_call(spec, rng)` is the live fuzz loop: it samples a
  contract-valid call from the spec (random optional-parameter subsets,
  enum members, declared sample values, in-range integers). Test
  invariant: **300 seeded samples × 5 tools all score PASS** — anything
  the scorer fails was either hand-labelled or a scorer bug.

## Chart reading

- Summary cards: cases / pass / fail / pass rate.
- Red bars: failures per contract category (normalised to the worst
  category) — that is *where* models drift.
- Green/red stacked bars: per-tool pass counts — that is *which tool*
  contracts are being drifted at.
- Table: every case with its verdict and the scorer's plain-English
  message; the two header buttons re-sort rows client-side.

## Layout

```
mcp_reliability_bench/
  tool_specs.py   5 synthetic ToolSpec/Param contracts (JSON-Schema subset)
  fuzz.py         45-case labelled corpus + seeded valid-call fuzzer
  scorer.py       first-failure contract scorer + corpus breakdown
  chart.py        self-contained HTML chart renderer (deterministic)
  cli.py          python3 -m mcp_reliability_bench
tests/            test_scorer.py (anchors), test_fuzz.py (invariants), test_cli_e2e.py (e2e)
out/              committed deterministic default output (chart + results.json)
```

## Sources (search_hub web, 2026-12-21, 0 paid credits)

Schema drift as the silent breaker of agent tool calls:
- https://dev.to/nesquikm/my-mcp-tools-broke-silently-schema-drift-is-the-new-dependency-hell-5c49
- https://fixzi.ai/blog/what-is-tool-schema-drift
- https://qaskills.sh/blog/llm-testing-function-calling-schema-drift
- https://www.testmuai.com/blog/mcp-testing/

Contracts/validation around LLM tool calls:
- https://docs.bswen.com/blog/2026-03-20-llm-tool-call-contracts/
- https://www.gmicloud.ai/en/blog/structured-output-for-llm-inference-json-schema-enforcement-constrained-decodi
