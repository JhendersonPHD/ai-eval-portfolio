# agent-zombie-trace — hands-on tutorial

A practical walkthrough: install the package, run it against the bundled demo
fixture, then build a realistic three-trace OTel JSONL file by hand and read
every output law off the verified CLI results. Every command block below was
run against `agent-zombie-trace 0.1.0`; the outputs are verbatim.

The package is stdlib-only (no dependencies), imports nothing outside itself,
and renders a single-file zero-CDN HTML report. Schema: `agent-zombie-trace/1.0`.

## 1. Install

From the package root (the directory holding `pyproject.toml`):

```console
pip install .            # or: pip install -e .   for development
agent-zombie-trace --version
```

Verified output:

```console
agent-zombie-trace 0.1.0
```

No console-script installed? The module entry point works identically:
`python3 -m agent_zombie_trace.cli ...`.

## 2. Quickstart — the bundled demo fixture

```console
agent-zombie-trace --fixture
```

The fixture ships inside the package (`src/agent_zombie_trace/fixtures/otel_demo.jsonl`):
14 spans across 3 traces (`t-clean`, `t-zombie`, `t-retry`) plus one intentional
blank line to prove blank-line skipping. Verified output:

```console
ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 3400 wasted tokens [t-clean=clean, t-zombie=zombie, t-retry=retry]
```

Exit code: `2` (zombie). Reading the line:

- `t-clean` — a healthy agent run: every sibling tool span emits output tokens. Verdict `clean`, contributes nothing to `wasted`.
- `t-zombie` — `tool.fetch_page` fired 4 times back-to-back under the same parent, **every span `OK`, every span `output_tokens: 0`**. That is the silent-zombie law: the agent looked healthy while burning 800 input tokens per call and producing nothing. Wasted counts the zero-output spans' full bills: all 4 fetches are zero-output, so `4 × 800 = 3200` wasted.
- `t-retry` — `tool.http_call` fired 3 times: `ERROR`, `ERROR`, `OK`. A retry loop: the two errors burned `100 + 100 = 200` input tokens with zero output; the third call produced 50 output tokens and is not wasted.

Total wasted: `3200 + 200 = 3400`.

## 3. Input format — OTel spans as JSONL

One JSON object per line. Required fields:

| Field | Type | Law |
|---|---|---|
| `trace_id` | string | required, non-empty |
| `span_id` | string | required, non-empty, unique **within a trace** (duplicate → error carrying the 1-based line number) |
| `name` | string | required, non-empty (e.g. `agent.run`, `tool.fetch_page`) |
| `parent_span_id` | string or null | `null` = trace root; siblings = spans sharing the same parent |
| `service` | string | required, non-empty |
| `start_ms`, `end_ms` | int | required, `>= 0`, `end_ms >= start_ms` (bools rejected; no string coercion) |
| `status` | string | `"OK"` or `"ERROR"` |
| `attributes` | object | token counters `gen_ai.usage.input_tokens` / `gen_ai.usage.output_tokens` must be ints `>= 0`; strings and bools are rejected, not coerced |

Loader laws worth knowing before you write traces:

- Blank lines are skipped (anywhere in the file).
- Errors are `line N: ...` with 1-based line numbers.
- Malformed JSON → `line N: invalid JSON (<msg>)`.
- Duplicate span id → `line N: duplicate span_id 'y' in trace 'x'`.
- The parser never mutates your input order; detection sorts internally.

## 4. Detection laws (the whole algorithm)

1. **Siblings**: spans sharing the same `parent_span_id` within one trace, sorted by `(start_ms, span_id)`.
2. **Run**: a maximal consecutive group of same-name siblings. A run only counts at the floor `RETRY_MIN_SPANS = 3` — two identical calls are normal life; three is a pattern.
3. **Silent zombie**: run length ≥ 3 **and** every span `status: OK` **and** every span `output_tokens == 0`. Healthy-looking spans that produce nothing, repeatedly — the silent failure mode.
4. **Retry**: any other qualifying run (≥ 3 same-name siblings). Errors inside the run make the waste visible.
5. **Wasted tokens**: only zero-output spans' full input bills, and only inside runs. A single zero-output span outside a run wastes nothing.
6. **Verdict**: the worst across traces — `zombie > retry > clean`. Overall verdict drives the exit code: `0` clean, `1` retry, `2` zombie, `64` usage.
7. **Determinism**: same input bytes → same report bytes. Runs sort deterministically; traces keep first-appearance order; `analyze` never mutates its input.

## 5. Walkthrough — a three-trace research pipeline

Save this as `tutorial_demo.jsonl`. It is one root span per trace, a zombie
crawler, a flaky sync endpoint, and a healthy run:

```jsonl
{"trace_id": "t-research-agent", "span_id": "ra-root", "name": "agent.run", "parent_span_id": null, "service": "vexpivot-agent", "start_ms": 0, "end_ms": 1700, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 120, "gen_ai.usage.output_tokens": 0}}
{"trace_id": "t-research-agent", "span_id": "ra-crawl-1", "name": "tool.crawl_url", "parent_span_id": "ra-root", "service": "vexpivot-agent", "start_ms": 0, "end_ms": 400, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 640, "gen_ai.usage.output_tokens": 0}}
{"trace_id": "t-research-agent", "span_id": "ra-crawl-2", "name": "tool.crawl_url", "parent_span_id": "ra-root", "service": "vexpivot-agent", "start_ms": 400, "end_ms": 800, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 640, "gen_ai.usage.output_tokens": 0}}
{"trace_id": "t-research-agent", "span_id": "ra-crawl-3", "name": "tool.crawl_url", "parent_span_id": "ra-root", "service": "vexpivot-agent", "start_ms": 800, "end_ms": 1200, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 640, "gen_ai.usage.output_tokens": 0}}
{"trace_id": "t-research-agent", "span_id": "ra-rank", "name": "tool.rank_results", "parent_span_id": "ra-root", "service": "vexpivot-agent", "start_ms": 1200, "end_ms": 1400, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 200, "gen_ai.usage.output_tokens": 90}}
{"trace_id": "t-research-agent", "span_id": "ra-compose", "name": "tool.compose_brief", "parent_span_id": "ra-root", "service": "vexpivot-agent", "start_ms": 1400, "end_ms": 1700, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 300, "gen_ai.usage.output_tokens": 260}}
{"trace_id": "t-flaky-sync", "span_id": "fs-root", "name": "agent.run", "parent_span_id": null, "service": "vexpivot-agent", "start_ms": 0, "end_ms": 900, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 80, "gen_ai.usage.output_tokens": 25}}
{"trace_id": "t-flaky-sync", "span_id": "fs-post-1", "name": "tool.http_post", "parent_span_id": "fs-root", "service": "vexpivot-agent", "start_ms": 0, "end_ms": 300, "status": "ERROR", "attributes": {"gen_ai.usage.input_tokens": 90, "gen_ai.usage.output_tokens": 0}}
{"trace_id": "t-flaky-sync", "span_id": "fs-post-2", "name": "tool.http_post", "parent_span_id": "fs-root", "service": "vexpivot-agent", "start_ms": 300, "end_ms": 600, "status": "ERROR", "attributes": {"gen_ai.usage.input_tokens": 90, "gen_ai.usage.output_tokens": 0}}
{"trace_id": "t-flaky-sync", "span_id": "fs-post-3", "name": "tool.http_post", "parent_span_id": "fs-root", "service": "vexpivot-agent", "start_ms": 600, "end_ms": 850, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 90, "gen_ai.usage.output_tokens": 45}}
{"trace_id": "t-flaky-sync", "span_id": "fs-confirm", "name": "tool.confirm", "parent_span_id": "fs-root", "service": "vexpivot-agent", "start_ms": 850, "end_ms": 900, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 50, "gen_ai.usage.output_tokens": 30}}
{"trace_id": "t-quiet-success", "span_id": "qs-root", "name": "agent.run", "parent_span_id": null, "service": "vexpivot-agent", "start_ms": 0, "end_ms": 500, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 60, "gen_ai.usage.output_tokens": 40}}
{"trace_id": "t-quiet-success", "span_id": "qs-read", "name": "tool.read_doc", "parent_span_id": "qs-root", "service": "vexpivot-agent", "start_ms": 0, "end_ms": 250, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 100, "gen_ai.usage.output_tokens": 150}}
{"trace_id": "t-quiet-success", "span_id": "qs-write", "name": "tool.write_note", "parent_span_id": "qs-root", "service": "vexpivot-agent", "start_ms": 250, "end_ms": 500, "status": "OK", "attributes": {"gen_ai.usage.input_tokens": 80, "gen_ai.usage.output_tokens": 220}}
```

Run the audit and ask for both report surfaces:

```console
agent-zombie-trace tutorial_demo.jsonl --out report.html --json-out summary.json
```

Verified output (exit code `2`):

```console
ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 2100 wasted tokens [t-research-agent=zombie, t-flaky-sync=retry, t-quiet-success=clean] | report report.html
```

Trace by trace:

- **`t-research-agent` → `zombie`.** `tool.crawl_url` ran 3 consecutive times, all `OK`, all `output_tokens: 0`, 640 input tokens each. Classic silent zombie: the crawler "succeeded" three times and produced nothing to show for it. Run waste: `3 × 640 = 1920`. The `rank_results` and `compose_brief` spans emit output (90 / 260) and sit outside any run — they waste nothing.
- **`t-flaky-sync` → `retry`.** `tool.http_post` ran 3 times: `ERROR`, `ERROR`, `OK`. The retry law fires on any qualifying run; the two errors burned `90 + 90 = 180` input tokens with zero output. The successful third call (45 output) is not wasted.
- **`t-quiet-success` → `clean`.** Distinct sibling names, all emitting output. No run reaches the 3-span floor.

Totals across the file: 14 spans, 3,180 tokens in, 860 tokens out, **2,100 wasted**
(1,920 zombie + 180 retry). The verdict is the worst across traces: `zombie`.

The `--json-out` twin is the same numbers as structured JSON — verified excerpt:

```json
{
 "schema": "agent-zombie-trace/1.0",
 "verdict": "zombie",
 "exit_code": 2,
 "totals": {
  "spans": 14,
  "tokens_in": 3180,
  "tokens_out": 860,
  "wasted_tokens": 2100,
  "zombie_runs": 1,
  "retry_runs": 1
 },
 "traces": [
  {
   "trace_id": "t-research-agent",
   "verdict": "zombie",
   "tokens_in": 2540,
   "tokens_out": 350,
   "wasted_tokens": 1920,
   "runs": [
    {
     "name": "tool.crawl_url",
     "parent_span_id": "ra-root",
     "family": "zombie",
     "length": 3,
     "wasted_tokens": 1920,
     "all_ok": true,
     "span_ids": ["ra-crawl-1", "ra-crawl-2", "ra-crawl-3"]
    }
   ]
  }
 ]
}
```

Piping works too — `-` reads stdin (verified output, same verdict line without the
`| report` suffix because no `--out` was given):

```console
cat tutorial_demo.jsonl | agent-zombie-trace -
```

```console
ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 2100 wasted tokens [t-research-agent=zombie, t-flaky-sync=retry, t-quiet-success=clean]
```

## 6. Reading the HTML report

`report.html` is a single self-contained file — inline CSS and JS, **zero CDN**,
no `<link>`, no remote `src`, no `@import`, no `<img>` — so it opens offline
from a USB stick or an air-gapped reviewer's laptop (~15 KB for this demo):

- **Verdict banner** on top: `ZOMBIE` in the run color, with the one-line summary.
- **Summary cards**: span count, tokens in/out, wasted tokens, run counts.
- **Per-trace span waterfalls**: one row per span, bars positioned by
  `start_ms`/`end_ms`. Bar color = family: **red** zombie run, **amber** retry
  run, **green** everything else.
- **Filter chips**: All / Zombies / Retries — client-side, no reload.
- **Click-to-expand rows**: full attributes, timing, and run membership per span.

## 7. Python API

Everything the CLI does is importable. Verified snippet:

```python
from agent_zombie_trace import parse_jsonl, analyze, span_families

text = open("tutorial_demo.jsonl", encoding="utf-8").read()
spans = parse_jsonl(text)          # strict loader; TraceError carries "line N: ..."
report = analyze(spans)            # never mutates `spans`

print(report.verdict, report.span_count, report.wasted_tokens)
print(report.tokens_in, report.tokens_out, report.zombie_runs, report.retry_runs)
families = span_families(report)   # span_id -> "zombie" | "retry"
```

Verified output:

```console
zombie 14 2100
3180 860 1 1
```

`span_families(report)` for this file maps exactly the six run members:
`ra-crawl-1/2/3 -> zombie`, `fs-post-1/2/3 -> retry`; every other span id is
absent from the map (not in a run).

`render_html(report, spans)` and `render_json(report, spans)` produce the two
report surfaces; `--out` / `--json-out` are thin wrappers.

## 8. Error handling (verified)

Usage errors exit `64` and print `agent-zombie-trace: error: ...` on stderr:

```console
$ agent-zombie-trace
agent-zombie-trace: error: provide a JSONL source path, '-' for stdin, or --fixture
$ agent-zombie-trace --fixture tutorial_demo.jsonl
agent-zombie-trace: error: give either --fixture or a source path, not both
```

Data errors also exit `64`, naming the offending line:

```console
$ agent-zombie-trace dup.jsonl    # span_id 'y' appears twice in trace 'x'
agent-zombie-trace: error: line 2: duplicate span_id 'y' in trace 'x'
```

## 9. CI integration

The exit-code law makes the CLI a drop-in gate:

```yaml
- name: OTel zombie audit
  run: |
    agent-zombie-trace traces/nightly.jsonl --out reports/zombies.html || {
      rc=$?
      [ "$rc" -le 1 ] || exit "$rc"   # 2 = zombie loop found: fail the build
    }
```

`0` clean and `1` retry pass; `2` zombie fails; `64` means the trace file itself
is malformed — fix the exporter, not the gate.

## 10. Further reading

- https://codeongrass.com/blog/opentelemetry-genai-spans-agent-workflows-trace-tool-calls/
- https://theinstrumentedagent.com/posts/opentelemetry-genai-semantic-conventions-for-agent-spans
- https://tianpan.co/blog/2026/04/23/retry-amplification-agent-tool-error-rate-cascade
- https://costhawk.ai/glossary/llm-observability
- https://mortalapps.com/agents/production-engineering/opentelemetry-span-types-for-agents/
- https://www.matthewswong.com/en/blog/opentelemetry-genai-agent-spans-tracing/
- https://www.diego-rodriguez.work/blog/llm-observability-opentelemetry-langfuse-2026-tutorial
- https://docs.datadoghq.com/llm_observability/instrument/otel_instrumentation/
- https://www.morphllm.com/agent-tracing

Companion docs: `README.md` (install + API summary), `H3_CLIP_STORYBOARD.md`
(the 12-second SFW clip treatment of the same zombie law).
