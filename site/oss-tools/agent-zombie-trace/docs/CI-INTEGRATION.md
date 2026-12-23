# CI Integration Guide — running agent-zombie-trace in any OTel-instrumented agent repository

Grounded upstream integration guide: every command below was run in this
repository on 2026-12-23 (package version 0.1.0, 81/81 tests green —
`pytest -q` → `81 passed in 0.09s`), and every pasted output is verbatim from
that run. No external submissions were made — this document, the PR-note
drafts in §8, and the workflow in §6 are drafts for
`github.com/JhendersonPHD/agent-zombie-trace` and its downstream consumers.

Reproduction law: all outputs were produced from a checkout with
`PYTHONPATH=src /usr/bin/python3 -m agent_zombie_trace.cli` (the console
script is not pip-installed on the authoring host); after `pip install .` the
`agent-zombie-trace` console script emits identical output. §9 lists the exact
commands to re-derive every literal in this guide.

## 1. The facts CI depends on

Verified against `src/agent_zombie_trace/cli.py` + `model.py`, and by running
them:

| Fact | Value | Where |
|---|---|---|
| Exit codes | `0` clean · `1` retry-loops found · `2` zombie found · `64` usage error | `model.py`: `EXIT_CODES = {clean: 0, retry: 1, zombie: 2}`, `EXIT_USAGE = 64`; confirmed by §7 |
| Loop law | a retry run needs ≥ 3 consecutive same-name sibling spans (`RETRY_MIN_SPANS = 3`); a silent-zombie run = spans burning tokens with zero delta | `model.py`; the fixture contains 1 zombie + 1 retry run (§7.1) |
| Input shapes | OTel spans JSONL (positional path), `-` (stdin), or `--fixture` (bundled demo) — `--fixture` **plus** a source is a usage error | `cli.py::_load_spans` |
| Artifacts | `--out` zero-CDN interactive span-waterfall HTML (fixture: 14888 B); `--json-out` JSON summary twin (fixture: 4334 B) | §7.1 |
| JSON schema | `agent-zombie-trace/1.0`; top-level keys `exit_code · schema · totals · traces · verdict` | fixture JSON (§7.1) |
| Determinism | no randomness, no network, **no clock stamp** in the JSON — the report is byte-diffable across CI runs | fixture JSON keys (no timestamp field) |
| Zero runtime deps | `dependencies = []`; Python ≥ 3.9 | `pyproject.toml` |

## 2. Recipe 1 — PR trace gate (the zombie net)

The cheapest gate: the agent repo commits a spans JSONL dump (exported from a
staging or eval run — any OTel GenAI-conventions tracer works); every PR that
touches the agent or the dump re-audits it. Exit code alone is the gate —
no plugins needed.

```yaml
# .github/workflows/trace-gate.yml  (gate step)
- run: pip install agent-zombie-trace
- name: Zombie/retry gate
  run: agent-zombie-trace traces/pr-spans.jsonl --out trace-report.html --json-out trace-summary.json
```

`0` passes; `1` (retry loops only) fails by default and can be tolerated via
§3; `2` (a silent-zombie run) always fails. A `64` means the dump path or
shape broke — the workflow itself is misconfigured.

## 3. Recipe 2 — retry-budget gate (tolerate `1`, block on `2`)

Repos that allow bounded retry loops while blocking on zombies wrap the call
in shell — the exit ladder is the threshold:

```yaml
- name: Gate on zombie only
  run: |
    agent-zombie-trace traces/pr-spans.jsonl --json-out trace-summary.json
    rc=$?
    if [ "$rc" -gt 1 ]; then exit 2; fi   # 0 clean / 1 retry tolerated / 2 zombie fails
```

A stricter variant fails on *either* loop type (plain `rc != 0`); the fixture
corpus exercises all three verdicts (`t-clean=clean, t-zombie=zombie,
t-retry=retry`), so the ladder is testable in-repo without new fixtures.

## 4. Recipe 3 — nightly staging smoke

The trace dump goes stale between PRs: a scheduled workflow re-exports spans
from the staging agent (whatever exporter the OTel GenAI conventions use —
SDK, collector, or vendor), audits the fresh dump, and uploads the
zero-CDN HTML so a red gate is debuggable from the run page:

```yaml
- name: Nightly staging trace smoke
  run: |
    your-agent-exporter dump-spans > traces/nightly-spans.jsonl
    agent-zombie-trace traces/nightly-spans.jsonl \
      --out nightly-report.html --json-out nightly-summary.json
- uses: actions/upload-artifact@v4
  if: always()
  with:
    name: trace-reports
    path: |
      nightly-report.html
      nightly-summary.json
```

## 5. Recipe 4 — JSON summary as CI data

`--json-out` writes the machine-readable summary. Verified shape
(`agent-zombie-trace/1.0`):

```
exit_code · schema · totals · traces · verdict
```

`totals` carries exactly:
`spans · tokens_in · tokens_out · wasted_tokens · zombie_runs · retry_runs`.

PR-comment / dashboard one-liner (run for real against the fixture summary):

```bash
python3 -c "import json;d=json.load(open('trace-summary.json'));t=d['totals'];print(d['verdict'],d['exit_code'],'|',t['spans'],'spans,',t['wasted_tokens'],'wasted tokens,',t['zombie_runs'],'zombie runs,',t['retry_runs'],'retry runs')"
```

```
zombie 2 | 14 spans, 3400 wasted tokens, 1 zombie runs, 1 retry runs
```

Because the JSON has no timestamp field, two runs on identical input are
byte-identical — safe to commit as an approved baseline and diff (the
same approved-snapshot law as the MCP drift gates).

## 6. Complete workflow (paste-ready)

Standard actions only; pin to SHAs if your org requires it.

```yaml
name: agent-zombie-trace
on:
  pull_request:
  push:
    branches: [main]
  schedule:
    - cron: "23 6 * * *"        # nightly staging smoke
jobs:
  trace-gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install agent-zombie-trace
      - name: PR trace gate (zombie blocks; retry budget via §3 if wanted)
        run: |
          agent-zombie-trace traces/pr-spans.jsonl \
            --out trace-report.html \
            --json-out trace-summary.json
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: trace-gate-reports
          path: |
            trace-report.html
            trace-summary.json
```

Local equivalents — `Makefile`:

```makefile
ci-trace-gate:            ## zombie/retry gate on the committed dump
	agent-zombie-trace traces/pr-spans.jsonl --out trace-report.html --json-out trace-summary.json

ci-trace-budget:          ## tolerate retry loops, block on zombies only
	agent-zombie-trace traces/pr-spans.jsonl --json-out trace-summary.json; \
	  rc=$$?; if [ $$rc -gt 1 ]; then exit 2; fi
```

`pre-commit` hook:

```yaml
repos:
  - repo: local
    hooks:
      - id: agent-zombie-trace
        name: agent-zombie-trace
        entry: agent-zombie-trace
        language: system
        files: traces/.*\.jsonl$
        args: [--json-out, trace-summary.json]
```

## 7. Real fixture output (verbatim, this repo, 2026-12-23)

### 7.1 Fixture audit — banner, rc, artifacts

```console
$ PYTHONPATH=src python3 -m agent_zombie_trace.cli --fixture
ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 3400 wasted tokens [t-clean=clean, t-zombie=zombie, t-retry=retry]
rc=2
$ PYTHONPATH=src python3 -m agent_zombie_trace.cli --fixture --out /tmp/w583_azt.html --json-out /tmp/w583_azt.json
rc=2
-rw-rw-r-- 1 jonathon jonathon 14888 Dec 23 05:51 /tmp/w583_azt.html
-rw-rw-r-- 1 jonathon jonathon  4334 Dec 23 05:51 /tmp/w583_azt.json
```

JSON summary (keys + `totals` verbatim):

```console
$ python3 -c "import json;d=json.load(open('/tmp/w583_azt.json'));print(sorted(d.keys()));print(d['totals'])"
['exit_code', 'schema', 'totals', 'traces', 'verdict']
{'spans': 14, 'tokens_in': 4290, 'tokens_out': 1010, 'wasted_tokens': 3400, 'zombie_runs': 1, 'retry_runs': 1}
```

(`schema` = `agent-zombie-trace/1.0`; `verdict` = `zombie`; `exit_code` = 2;
`traces` = 3 per-trace entries: `t-clean`, `t-zombie`, `t-retry`.)

### 7.2 Stdin pipe (the `-` source)

```console
$ cat src/agent_zombie_trace/fixtures/otel_demo.jsonl | PYTHONPATH=src python3 -m agent_zombie_trace.cli -
ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 3400 wasted tokens [t-clean=clean, t-zombie=zombie, t-retry=retry]
rc=2
```

Byte-identical banner to §7.1 — same corpus, same verdict, no file needed.

### 7.3 Usage error + version

```console
$ PYTHONPATH=src python3 -m agent_zombie_trace.cli
agent-zombie-trace: error: provide a JSONL source path, '-' for stdin, or --fixture
rc=64
$ PYTHONPATH=src python3 -m agent_zombie_trace.cli --version
agent-zombie-trace 0.1.0
```

### 7.4 Test suite

```console
$ python3 -m pytest -q -p no:cacheprovider tests/
81 passed in 0.09s
```

## 8. Upstream PR-note drafts (not submitted)

Two scoped notes, drafted for reproducibility; submission is owner-gated.

**Note 1 — feature request: `--fail-on {clean|retry|zombie}` severity
threshold.** Today the verdict ladder is frozen (zombie → 2, retry → 1) and
repos that tolerate retry loops must wrap the call in shell (§3). A
`--fail-on` flag would make the tolerance declarative in the workflow
itself. Acceptance criteria: (a) `--fail-on retry` turns the fixture's exit
`2` into `1`-tolerated semantics without changing the report; (b) usage
error `64` on an unknown value; (c) README exit-code table updated.

**Note 2 — ecosystem note: GenAI-conventions spans are a CI input class.**
The OTel GenAI semantic conventions (spans/metrics/events for GenAI clients,
agents, tools, MCP) are still in Development, and the community already
validates *span shape* in CI (OpenTelemetry Weaver). This package adds the
*behaviour* layer on top: silent-zombie loops, retry loops, zero-delta token
burn — the failure modes shape validation cannot see. Draft text ready to
paste into a `semantic-conventions-genai` docs issue or an agent-repo README.

## 9. Reproduction block + grounding

### 9.1 Re-derive every literal

```bash
cd agent-zombie-trace
RUN="PYTHONPATH=src /usr/bin/python3 -m agent_zombie_trace.cli"   # or: agent-zombie-trace  (after pip install .)
eval $RUN --fixture                                                # §7.1 banner, rc=2
eval $RUN --fixture --out /tmp/a.html --json-out /tmp/a.json       # sizes 14888 B / 4334 B
cat src/agent_zombie_trace/fixtures/otel_demo.jsonl | eval $RUN -  # §7.2, rc=2
eval $RUN                                                          # §7.3 usage error, rc=64
eval $RUN --version                                               # agent-zombie-trace 0.1.0
python3 -m pytest -q                                              # 81 passed
```

### 9.2 Grounding (live search, 2026-12-23)

OTel GenAI-conventions span audit is an emerging CI pattern, not a solo
invention:

- <https://github.com/open-telemetry/semantic-conventions-genai> — Semantic Conventions for Generative AI (spans, metrics, events for GenAI clients, MCP, providers; extends OTel semconv).
- <https://opentelemetry.io/blog/2026/genai-observability/> — "Inside the LLM Call: GenAI Observability with OpenTelemetry" (standardized model/token-count recording; content opt-in).
- <https://opentelemetry.io/blog/2026/agent-harness-genai-instrumentation/> — agent-harness instrumentation with GenAI conventions; naming-collision caveat for vendor prefixes.
- <https://qainsights.com/opentelemetry-weaver-genai-validate-llm-spans-in-ci/> — "OpenTelemetry Weaver GenAI: Validate LLM Spans in CI" (the shape-validation precedent §8 Note 2 extends).
- <https://sentryml.com/posts/opentelemetry-genai-semantic-conventions-instrumenting-llm-apps/> — 2026 status guide: client-inference / remote-agent / tool conventions in Development.

Package-internal grounding: `cli.py` (source precedence, flags, exit ladder),
`model.py` (`EXIT_CODES`, `EXIT_USAGE`, `RETRY_MIN_SPANS`), `fixtures.py` +
`fixtures/otel_demo.jsonl` (the three-trace corpus), `pyproject.toml`
(zero deps, Python ≥ 3.9, console script).

Air-gap note (house law): no hostnames, credentials, or internal paths in the
package; this guide adds none beyond the repo-relative paths above.
