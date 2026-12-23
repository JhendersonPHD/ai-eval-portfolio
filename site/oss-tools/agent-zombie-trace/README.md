# agent-zombie-trace

[![Version](https://img.shields.io/badge/version-v0.1.0-0ea5e9.svg)](pyproject.toml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-10b981.svg)](LICENSE)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0%20%28stdlib%29-10b981.svg)](pyproject.toml)
[![Tests: 93 passing](https://img.shields.io/badge/tests-93%20passing-10b981.svg)](tests/)

**Catch silent-zombie token burn in OpenTelemetry agent traces.**

Agent runs return HTTP 200 and burn thousands of tokens inside loops that
never produce anything: the same tool retried until it "succeeds", stale tool
outputs re-fetched forever, zero-delta state stalls. Every span looks healthy.
`agent-zombie-trace` reads an OTel spans JSONL export and flags the loops that
cost tokens without producing output, then renders a zero-CDN interactive span
waterfall you can open from disk with the network unplugged.

Zero dependencies (stdlib only) · MIT · Python ≥ 3.9 · deterministic.

## Install

```bash
pip install -e .          # from a checkout
# or run without installing:
uvx agent-zombie-trace otel.jsonl --out report.html
```

## Quickstart

```bash
# audit the bundled demo fixture and write the interactive HTML report
agent-zombie-trace --fixture --out report.html

# audit your own export (one JSON span per line)
agent-zombie-trace otel.jsonl --out report.html --json-out summary.json

# or pipe spans on stdin
cat otel.jsonl | agent-zombie-trace - --out report.html
```

## Exit codes

| rc | verdict | meaning |
|---|---|---|
| 0 | `clean` | no loop runs — every sibling set is distinct or below the loop floor |
| 1 | `retry` | visible retry loops (≥ 3 consecutive same-name siblings, some span errored or produced output) |
| 2 | `zombie` | at least one **silent-zombie loop**: ≥ 3 consecutive same-name siblings, **all OK**, **all `output_tokens == 0`** |
| 64 | usage | bad/missing arguments, unreadable or malformed input |

## Detection laws

- **Siblings** = spans sharing the same `parent_span_id` within one trace
  (`null` parents form the root sibling group). Sorted by
  `(start_ms, span_id)` — deterministic under any input order.
- **Run** = a maximal consecutive same-name sibling group. Runs shorter than
  `RETRY_MIN_SPANS` (3) never fire.
- **Silent zombie** = run ≥ 3 **and** every span `status == "OK"` **and** every
  span `output_tokens == 0`. The HTTP-200 lie: healthy-looking spans, zero
  state change, full token bill.
- **Retry** = run ≥ 3 that is not silent (mixed status or some output). One
  outputting span "breaks the loop" — its tokens count as value, the
  zero-output predecessors count as waste.
- **Wasted tokens** = inside every run, only the zero-output spans' full token
  bills (`input_tokens + output_tokens`) count as waste.
- **Verdict** = worst across traces (`zombie` > `retry` > `clean`).

## Input schema (OTel JSONL)

One JSON object per line; blank lines skipped; errors carry the 1-based line
number.

| field | type | law |
|---|---|---|
| `trace_id` | string | required, non-empty |
| `span_id` | string | required, non-empty; unique per `(trace_id, span_id)` |
| `name` | string | required, non-empty |
| `parent_span_id` | string \| null | optional; `null` = root sibling group |
| `service` | string | optional, default `""` |
| `start_ms` | int | optional, default `0`, ≥ 0 (bools rejected, strings not coerced) |
| `end_ms` | int \| null | optional, ≥ `start_ms` |
| `status` | `"OK"` \| `"ERROR"` | optional, default `"OK"` |
| `attributes` | object | optional; `gen_ai.usage.input_tokens` / `gen_ai.usage.output_tokens` ints ≥ 0, default 0 |

## Demo fixture

`agent-zombie-trace --fixture` ships a 14-span, 3-trace demo
(`src/agent_zombie_trace/fixtures/otel_demo.jsonl`):

- `t-clean` — one agent run with three distinct tool spans → `clean`.
- `t-zombie` — `tool.fetch_page` re-fetched 4× with `status OK` and
  `output_tokens 0` (800 input tokens each) → **silent-zombie loop, 3,200
  wasted tokens** → `zombie`.
- `t-retry` — `tool.http_call` twice `ERROR` then once `OK` → visible retry
  loop, 200 wasted tokens → `retry`.

Overall verdict `zombie`, rc 2.

## The report

`render_html(report, spans)` produces ONE self-contained file: inline CSS +
inline JS, no `<link>`, no remote `src`/`href`, no `@import`, no web fonts, no
analytics. It contains:

- a verdict banner and summary cards (spans, tokens in/out, wasted tokens,
  zombie/retry run counts);
- per-trace sections with a **span waterfall** — every bar positioned by
  `start_ms`/duration, colored red (zombie), amber (retry) or green (ok);
- **interactive filter chips** (All / Zombies / Retries) and click-to-expand
  per-span detail rows, driven by inline JS only;
- `render_json(report, spans)` — the deterministic JSON twin (schema, verdict,
  totals, per-trace runs + span families) for CI or further tooling.

## H3 clip

`docs/H3_CLIP_STORYBOARD.md` — "The Looping Corridor": a 10–15 s SFW visual
hook where a tiny courier robot hands the exact same empty clipboard to a
receptionist on loop (every handoff stamped OK, the token meter climbing, zero
output) until an alarm bell breaks the loop and the waterfall report appears.

## Tutorial

`docs/TUTORIAL.md` — hands-on walkthrough: install, quickstart on the bundled
fixture, span schema + strict-loader laws, the detection-law table, a verified
three-trace demo (CLI summary, JSON twin, stdin variant, HTML report), Python
API, error-handling examples, CI gate snippet, and further reading.
Pinned by `tests/test_tutorial_pins.py` (DB6) so the doc cannot drift.

## Development

```bash
python -m pytest tests/ -q     # 64 pins, offline, deterministic
python -m ruff check src tests # lint
```

## License

MIT — see [LICENSE](LICENSE).
