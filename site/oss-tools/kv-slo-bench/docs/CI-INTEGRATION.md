# CI Integration Guide — running kv-slo-bench against any vLLM / OpenAI-compatible server

Grounded upstream integration guide: every command below was run in this
repository on 2026-12-23 (package version 0.1.0, 41/41 tests green —
`pytest -q` → `41 passed in 0.06s`), and every pasted output is verbatim from
that run. No external submissions were made — this document, the PR-note
drafts in §8, and the workflow in §6 are drafts for
`github.com/JhendersonPHD/kv-slo-bench` and its downstream consumers.

Reproduction law: all outputs were produced from a checkout with
`PYTHONPATH=src /usr/bin/python3 -m kv_slo_bench.cli` (the console script is
not pip-installed on the authoring host); after `pip install .` the
`kv-slo-bench` console script emits identical output. §9 lists the exact
commands to re-derive every literal in this guide.

## 1. The facts CI depends on

Verified against `src/kv_slo_bench/cli.py`, and by running it:

| Fact | Value | Where |
|---|---|---|
| Exit law | `0` verdict OK · `2` any other verdict (VIOLATED etc.) · **`1` usage error** — note: *not* 64; this package's usage rc differs from agent-zombie-trace's 64 | `cli.py`: `return 0 if verdict == "OK" else 2`; usage paths `return 1`; confirmed by §7 |
| SLO defaults | `--ttft-slo-ms 500.0` (strict `>`) · `--tpot-slo-ms 50.0` (strict `>`) · `--pressure-warn-pct 80.0` (`>=`) | `cli.py` defaults; echoed in the JSON `slo` block (§7.1) |
| Source modes | mutually exclusive: `--trace FILE` (JSONL trace log) · `--fixture` (bundled demo) · `--endpoint URL` (OpenAI-compatible, streaming) | `cli.py` source group |
| Endpoint knobs | `--model` (default `kv-slo-demo`) · `--prompts` (default 3) · `--max-tokens` (default 64) | `cli.py` |
| Measured metrics | TTFT, TPOT, KV-cache pressure, prefix-hit degradation, SLO violations; per-metric `p50/p95/p99/mean/max/n` in `summary` | fixture run (§7.1) |
| Artifacts | `--json` report (fixture: 8260 B) · `--html` report (fixture: 11889 B) | §7.1 |
| JSON top-level keys | `hosts · prefix_buckets · rows · rows_rejected · schema · slo · source · summary · verdict · violations` | fixture JSON |
| Fixtures | `fixtures/demo_trace.jsonl` (bundled demo); `fixtures/toad_moe_prefix_hit_trace.jsonl` (prefix-degradation witness †) | `src/kv_slo_bench/fixtures/` |
| Determinism | trace mode: no network, no clock stamp — byte-diffable across CI runs. Endpoint mode: live server, not deterministic | `cli.py`; §7 |
| Zero runtime deps | `dependencies = []`; Python ≥ 3.9 | `pyproject.toml` |

† the prefix-hit fixture is an **uncommitted sibling addition** (worktree
truth, flagged in the w582 suite matrix); if it is reverted, re-derive §4/§7.3
from `demo_trace.jsonl` instead.

## 2. Recipe 1 — PR SLO gate on a committed trace

The cheapest gate: the serving repo commits a JSONL trace dump (from a staging
or load-test run — any OpenAI-compatible server's streaming logs work); every
PR that touches the server config or the dump re-audits it against the
committed SLO budget. Exit code alone is the gate — no plugins needed.

```yaml
# .github/workflows/slo-gate.yml  (gate step)
- run: pip install kv-slo-bench
- name: SLO gate
  run: kv-slo-bench --trace traces/pr-trace.jsonl --json slo-summary.json --html slo-report.html
```

`0` passes (verdict OK); `2` fails (any violation: TTFT, TPOT, or the
pressure/prefix laws); `1` means the trace path or shape broke — the workflow
itself is misconfigured.

## 3. Recipe 2 — nightly live-endpoint smoke (the vLLM net)

`--endpoint` streams an OpenAI-compatible server and benches it live. A
scheduled workflow against a staging vLLM deployment catches server-side
latency regressions that never pass through a PR; the SLO budget is declared
in the workflow, not buried in code:

```yaml
- name: Nightly SLO smoke (staging vLLM)
  run: |
    kv-slo-bench --endpoint "$VLLM_BASE_URL" \
      --model "$VLLM_MODEL" \
      --prompts 20 --max-tokens 256 \
      --ttft-slo-ms 500 --tpot-slo-ms 50 --pressure-warn-pct 80 \
      --json nightly-slo.json --html nightly-slo.html
```

Budget guidance (grounding §9.2): production SLO guides treat TTFT and
per-token latency (ITL/TPOT) as the two user-facing budgets, with p99 as the
tail guard — this package reports exactly those percentiles. Chunked-prefill
tuning trades TTFT against ITL, so re-run the smoke whenever
`--enable-chunked-prefill` or the token budget changes.

## 4. Recipe 3 — prefix-hit regression gate (the KV-cache net)

KV-cache prefix hits decide serving cost; a hit-rate regression shows up as
`prefix_degraded=true` before users feel it. Commit the witness trace and
gate on the flag:

```yaml
- name: Prefix-hit regression gate
  run: |
    kv-slo-bench --trace traces/prefix-witness.jsonl --json prefix-summary.json
    python3 -c "import json,sys;sys.exit(1 if json.load(open('prefix-summary.json'))['summary']['prefix_degraded'] else 0)"
```

Real run against the bundled witness (§7.3):
`verdict=VIOLATED requests=12 rejected=2 ttft_viol=1 tpot_viol=1
pressure_warn=4 prefix_degraded=true`, rc `2` — the degradation is detected
*and* the SLO violations are reported alongside.

## 5. Recipe 4 — JSON report as CI data

`--json` writes the machine-readable report. Verified top-level keys:

```
hosts · prefix_buckets · rows · rows_rejected · schema · slo · source · summary · verdict · violations
```

The `slo` block echoes the effective budget (CI-visible provenance):

```
{'pressure_warn_pct': 80.0, 'tpot_slo_ms': 50.0, 'ttft_slo_ms': 500.0}
```

The `summary` block carries the percentiles (fixture run, verbatim):

```
ttft_ms: {max: 640.0, mean: 129.8, n: 14, p50: 61.0, p95: 640.0, p99: 640.0}   → ttft_violations: 1
tpot_ms: {max: 61.3, mean: 39.4, n: 13, p50: 39.8, p95: 61.3, p99: 61.3}       → tpot_violations: 2
pressure_warnings: 5 · prefix_degraded: true · requests: 14 · rejected: 4 · blank_lines: 1
```

(`violations` = 3 entries for the fixture run.)

PR-comment / dashboard one-liner (run for real against the fixture report):

```bash
python3 -c "import json;d=json.load(open('slo-summary.json'));s=d['summary'];print(d['verdict'],'| TTFT p99',s['ttft_ms']['p99'],'ms vs SLO',d['slo']['ttft_slo_ms'],'| TPOT p99',s['tpot_ms']['p99'],'ms vs SLO',d['slo']['tpot_slo_ms'],'| prefix_degraded',s['prefix_degraded'])"
```

```
VIOLATED | TTFT p99 640.0 ms vs SLO 500.0 | TPOT p99 61.3 ms vs SLO 50.0 | prefix_degraded True
```

Trace mode has no timestamp field — two runs on identical input are
byte-identical, safe to commit as an approved baseline and diff.

## 6. Complete workflow (paste-ready)

Standard actions only; pin to SHAs if your org requires it.

```yaml
name: kv-slo-bench
on:
  pull_request:
  push:
    branches: [main]
  schedule:
    - cron: "31 6 * * *"        # nightly live-endpoint smoke
jobs:
  slo-gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install kv-slo-bench
      - name: PR SLO gate (committed trace)
        run: |
          kv-slo-bench --trace traces/pr-trace.jsonl \
            --json slo-summary.json --html slo-report.html
      - name: Prefix-hit regression gate
        run: |
          kv-slo-bench --trace traces/prefix-witness.jsonl --json prefix-summary.json
          python3 -c "import json,sys;sys.exit(1 if json.load(open('prefix-summary.json'))['summary']['prefix_degraded'] else 0)"
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: slo-reports
          path: |
            slo-summary.json
            slo-report.html
            prefix-summary.json
```

Local equivalents — `Makefile`:

```makefile
ci-slo-gate:            ## SLO gate on the committed trace
	kv-slo-bench --trace traces/pr-trace.jsonl --json slo-summary.json --html slo-report.html

ci-slo-endpoint:        ## nightly smoke against a running server
	kv-slo-bench --endpoint $$VLLM_BASE_URL --model $$VLLM_MODEL \
	  --prompts 20 --max-tokens 256 --json nightly-slo.json
```

`pre-commit` hook:

```yaml
repos:
  - repo: local
    hooks:
      - id: kv-slo-bench
        name: kv-slo-bench
        entry: kv-slo-bench
        language: system
        files: traces/.*\.jsonl$
        args: [--json, slo-summary.json]
```

## 7. Real fixture output (verbatim, this repo, 2026-12-23)

### 7.1 Fixture run — banner, artifacts, JSON shape

```console
$ PYTHONPATH=src python3 -m kv_slo_bench.cli --fixture
kv-slo-bench: verdict=VIOLATED requests=14 rejected=4 ttft_viol=1 tpot_viol=2 pressure_warn=5 prefix_degraded=true
rc=2
$ PYTHONPATH=src python3 -m kv_slo_bench.cli --fixture --json /tmp/w583_kv.json --html /tmp/w583_kv.html
kv-slo-bench: wrote /tmp/w583_kv.json
kv-slo-bench: wrote /tmp/w583_kv.html
kv-slo-bench: verdict=VIOLATED requests=14 rejected=4 ttft_viol=1 tpot_viol=2 pressure_warn=5 prefix_degraded=true
rc=2
-rw-rw-r-- 1 jonathon jonathon 11889 Dec 23 05:51 /tmp/w583_kv.html
-rw-rw-r-- 1 jonathon jonathon  8260 Dec 23 05:51 /tmp/w583_kv.json
```

JSON shape (keys + `slo` + `summary` verbatim; §5 one-liner output derives
from these):

```console
$ python3 -c "import json;d=json.load(open('/tmp/w583_kv.json'));print(sorted(d.keys()));print(d['slo'])"
['hosts', 'prefix_buckets', 'rows', 'rows_rejected', 'schema', 'slo', 'source', 'summary', 'verdict', 'violations']
{'pressure_warn_pct': 80.0, 'tpot_slo_ms': 50.0, 'ttft_slo_ms': 500.0}
```

### 7.2 Usage error (note rc=1, not 64)

```console
$ PYTHONPATH=src python3 -m kv_slo_bench.cli
kv-slo-bench: no source given (--trace FILE | --fixture | --endpoint URL)
rc=1
```

### 7.3 Prefix-hit witness trace †

```console
$ PYTHONPATH=src python3 -m kv_slo_bench.cli --trace src/kv_slo_bench/fixtures/toad_moe_prefix_hit_trace.jsonl
kv-slo-bench: verdict=VIOLATED requests=12 rejected=2 ttft_viol=1 tpot_viol=1 pressure_warn=4 prefix_degraded=true
rc=2
```

### 7.4 Test suite

```console
$ python3 -m pytest -q -p no:cacheprovider tests/
41 passed in 0.06s
```

## 8. Upstream PR-note drafts (not submitted)

Two scoped notes, drafted for reproducibility; submission is owner-gated.

**Note 1 — feature request: `--fail-on {ok|violated}` + usage-rc
unification.** Today the exit law is frozen (`0` OK / `2` else / `1` usage)
and repos that want a warn-band must inspect the JSON (§5). A `--fail-on`
flag plus a documented decision (should usage errors be `1` here and `64`
elsewhere in the ecosystem — agent-zombie-trace uses 64?) would make the
gate declarative and the family consistent. Acceptance criteria: (a)
`--fail-on violated` keeps the fixture at `2`; (b) a hypothetical `--fail-on
ok-strict` turns pressure-only warnings into `2` without SLO violations;
(c) README exit-code table states the usage-rc choice explicitly.

**Note 2 — ecosystem note: SLO budgets belong in CI config, not code.**
The grounding guides (§9.2) all treat TTFT / ITL / p99 as deployment-tuned
budgets that change with chunked-prefill and hardware. This package's design
— budget as flags, echoed into the JSON `slo` block for provenance — lets a
workflow declare the budget next to the trigger. Draft text ready to paste
into a serving-repo README or a vLLM-docs issue.

## 9. Reproduction block + grounding

### 9.1 Re-derive every literal

```bash
cd kv-slo-bench
RUN="PYTHONPATH=src /usr/bin/python3 -m kv_slo_bench.cli"   # or: kv-slo-bench  (after pip install .)
eval $RUN --fixture                                                # §7.1 banner, rc=2
eval $RUN --fixture --json /tmp/k.json --html /tmp/k.html          # sizes 8260 B / 11889 B
eval $RUN                                                          # §7.2 usage error, rc=1
eval $RUN --trace src/kv_slo_bench/fixtures/toad_moe_prefix_hit_trace.jsonl   # §7.3, rc=2 †
python3 -m pytest -q                                              # 41 passed
```

### 9.2 Grounding (live search, 2026-12-23)

TTFT/TPOT/KV-pressure SLO gating is an emerging vLLM-CI pattern, not a solo
invention:

- <https://www.spheron.network/blog/llm-inference-slo-ttft-itl-latency-budget-guide-2026/> — "LLM Inference SLO Engineering: TTFT, ITL, and P99 Latency Budgets for Production".
- <https://gpusmith.com/articles/en/chunked-prefill-tuning-itl-ttft-tradeoff> — chunked-prefill tuning: token budget, TTFT/ITL tradeoff (why §3 re-runs on prefill changes).
- <https://aiengineeringfromscratch.com/lesson?path=phases%2F17-infrastructure-and-production%2F08-inference-metrics-goodput> — inference metrics: TTFT, TPOT, ITL, goodput, p99.
- <https://juejin.cn/post/7694465851320500265> — TTFT / TPOT / KV-hit-rate ↔ which vLLM / SGLang parameters they map to (the prefix-hit law §4).
- <https://neelmishra.github.io/blog/mlops/llm-inference/inference-benchmarking.html> — benchmarking latency vs throughput, TTFT, TPS.

Package-internal grounding: `cli.py` (source group, SLO defaults, exit law),
`fixtures/demo_trace.jsonl` + `fixtures/toad_moe_prefix_hit_trace.jsonl`
(† uncommitted sibling witness), `pyproject.toml` (zero deps, Python ≥ 3.9,
console script).

Air-gap note (house law): no hostnames, credentials, or internal paths in the
package; this guide adds none beyond the repo-relative paths above.
