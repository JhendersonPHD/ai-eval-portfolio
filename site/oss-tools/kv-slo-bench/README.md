# kv-slo-bench

[![Version](https://img.shields.io/badge/version-v0.1.0-0ea5e9.svg)](pyproject.toml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-10b981.svg)](LICENSE)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0%20%28stdlib%29-10b981.svg)](pyproject.toml)
[![Tests: 75 passing](https://img.shields.io/badge/tests-75%20passing-10b981.svg)](tests/)

Zero-dependency Python CLI that benchmarks **TTFT**, **TPOT**, **KV-cache
pressure**, **prefix-hit degradation** and **SLO violations** for
OpenAI-compatible LLM endpoints or JSONL trace logs, emitting a JSON report
plus a self-contained, zero-CDN interactive HTML report.

```
pip install .
kv-slo-bench --fixture --json report.json --html report.html
kv-slo-bench --trace my_trace.jsonl --ttft-slo-ms 400 --tpot-slo-ms 40
kv-slo-bench --endpoint http://host:8000/v1 --model my-model --prompts 8
```


## Docs

- [TUTORIAL.md](TUTORIAL.md) — 5-minute grounded tutorial: install, self-demo, trace/endpoint modes, exit-code law, rejection catalog (all command lines verbatim from live runs).
- [docs/H3-PROMO-STORYBOARD.md](docs/H3-PROMO-STORYBOARD.md) — 10-15 s SFW H3 promo hook spec: base + `minimax_h3_ref2v_turbo_4step` only, Strictly SFW, public-safe assets only, 3x124-frame shot law.

## Trace format (JSONL)

One JSON object per line:

```json
{"request_id": "r01", "host": "windtoad", "model": "qwen4-35b-a3b",
 "prompt_tokens": 500, "output_tokens": 48, "cached_tokens": 400,
 "ttft_ms": 12.3, "latency_ms": 1018.1, "kv_cache_used": 2.4, "kv_cache_total": 8.0}
```

Malformed lines land in a rejection zoo (`bad_json` > `bad_fields` >
`bad_numbers` > `bad_cached`, first wins) instead of failing the run.

## Metric laws

- `tpot_ms = (latency_ms - ttft_ms) / (output_tokens - 1)`; `None` when
  `output_tokens < 2`.
- `prefix_hit_rate = cached_tokens / prompt_tokens` (`0.0` when
  `prompt_tokens <= 0`).
- `kv_pressure_pct = 100 * kv_cache_used / kv_cache_total`.
- Percentiles: nearest-rank, `idx = ceil(q/100*n) - 1`.
- Prefix buckets: rank-quartile by `(prompt_tokens, request_id)` with
  contiguous `(n*i)//k` splits; `prefix_degraded` iff the last bucket mean is
  strictly below the first bucket mean.
- Verdict: `VIOLATED` on any TTFT/TPOT SLO breach (strict `>`), else
  `DEGRADED` on any pressure warning (inclusive `>=`) or prefix degradation,
  else `OK`. Exit code: `0` OK, `2` DEGRADED/VIOLATED, `1` bad document or
  missing source.

Endpoint mode streams chat completions over `urllib` (SSE) and measures TTFT
with `time.monotonic` — the only clock in the package, so trace-mode reports
are byte-identical deterministic.

## License

MIT — see [LICENSE](LICENSE).
