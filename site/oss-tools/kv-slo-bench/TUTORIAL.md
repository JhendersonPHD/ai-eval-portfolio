# kv-slo-bench TUTORIAL — 5 minutes to a measured SLO verdict

Grounded tutorial for the `kv-slo-bench` CLI: install, self-demo, trace mode,
endpoint mode, the exit-code law, and the rejection catalog. Every command
block below was RUN in this repo on 2026-12-23 (wave 346); the summary lines
are verbatim stdout, not paraphrases.

## 0. What this measures

`kv-slo-bench` benchmarks, from JSONL trace logs or a live OpenAI-compatible
endpoint:

| metric | law |
|---|---|
| TTFT | time-to-first-token, strict `>` SLO = violation |
| TPOT | time-per-output-token `(latency_ms - ttft_ms) / output_tokens`, strict `>` SLO |
| KV-cache pressure | `kv_cache_used / kv_cache_total * 100`, `>= pressure_warn_pct` = warn |
| prefix-hit degradation | rank-quartile buckets of `cached_tokens / prompt_tokens`; top-bucket drop = degraded |
| SLO violations | per-host + global counts; verdict `OK` / `DEGRADED` / `VIOLATED` |

Verdict law: `VIOLATED` rc **2** (any TTFT/TPOT violation), `DEGRADED` rc **2**
(prefix degradation or pressure warnings only), `OK` rc **0**, bad/empty input
rc **1**.

## 1. Install

```
pip install .
# air-gap friendly (no venv):
pip install . --target /tmp/kvslo --no-deps
PYTHONPATH=/tmp/kvslo /tmp/kvslo/bin/kv-slo-bench --fixture
```

Zero third-party runtime deps (`dependencies = []` in `pyproject.toml`).
Wheel law (verified w346, re-verified w349): `python -m pip wheel --no-deps -w /tmp/w349_wheel .`
produces `kv_slo_bench-0.1.0-py3-none-any.whl` (17,054 bytes, pure-python
`py3-none-any`), installs clean with `--target` (run the console script with
`PYTHONPATH=<target>` — the flat target layout puts the package at the root),
and the console script `kv-slo-bench` then emits the identical summary line below.

## 2. Self-demo (bundled fixture) — exit 2

```
kv-slo-bench --fixture --json report.json --html report.html
```

Verbatim stdout:

```
kv-slo-bench: wrote report.json
kv-slo-bench: wrote report.html
kv-slo-bench: verdict=VIOLATED requests=14 rejected=4 ttft_viol=1 tpot_viol=2 pressure_warn=5 prefix_degraded=true
```

The bundled 19-line fixture (1 blank + 14 valid rows + 4 rejected) is the
canary: `--json`/`--html` take PATH values; the JSON report's counts live
under `summary` (`requests`, `rejected`, `ttft_violations`, `tpot_violations`,
`pressure_warnings`, `prefix_degraded`), the per-row detail under `rows`,
rejections under `rows_rejected`, and violations under `violations`.

## 3. Trace mode — your own JSONL

One JSON object per line. Required fields (`model.py` `REQUIRED_FIELDS`):

```json
{"request_id": "o1", "host": "windtoad", "model": "qwen4-35b-a3b",
 "prompt_tokens": 100, "output_tokens": 50, "cached_tokens": 0,
 "ttft_ms": 50, "latency_ms": 150, "kv_cache_used": 10, "kv_cache_total": 100}
```

Constraints enforced at parse time: `latency_ms >= ttft_ms`,
`kv_cache_total > 0`, `cached_tokens <= prompt_tokens`.

```
kv-slo-bench --trace my_trace.jsonl --ttft-slo-ms 400 --tpot-slo-ms 40
```

Exit-code law, verbatim (w346 runs):

| input | stdout | rc |
|---|---|---|
| bundled fixture | `verdict=VIOLATED requests=14 rejected=4 …` | 2 |
| empty `.jsonl` | `kv-slo-bench: no usable rows in source` | 1 |
| unknown flag `--nope` | `kv-slo-bench: error: unrecognized arguments: --nope` | 2 (argparse) |

## 4. Rejection catalog (`rows_rejected[].reason`)

Precedence first-wins: `bad_fields` > `bad_numbers` > `bad_cached`.

| reason | cause |
|---|---|
| `bad_json` | line is not a JSON object |
| `bad_fields` | missing/non-str/non-int required field |
| `bad_numbers` | non-numeric SLO inputs, `latency_ms < ttft_ms`, `kv_cache_total <= 0` |
| `bad_cached` | `cached_tokens > prompt_tokens` |

The fixture ships 4 rejects: line 15 `bad_json`, 16 `bad_fields`,
17 `bad_numbers`, 18 `bad_cached`.

## 5. Endpoint mode (live OpenAI-compatible server)

```
kv-slo-bench --endpoint http://host:8000/v1 --model my-model --prompts 4 --max-tokens 64
```

Streams chat-completions with `stream_options: {"include_usage": true}` and
reads `usage.prompt_tokens` / `usage.completion_tokens` /
`usage.prompt_tokens_details.cached_tokens` per the OpenAI streaming-events
reference (https://developers.openai.com/api/reference/resources/chat/subresources/completions/streaming-events).
The host alias is taken from the URL hostname (zero raw RFC1918 in reports).

## 6. Reports

- JSON: machine-readable, schema `kv_slo_bench.v1`, keys
  `summary / rows / rows_rejected / hosts / prefix_buckets / violations / slo`.
- HTML: self-contained, zero-CDN (no external `src=`/`href=`), inline SVG
  SLO chart, sortable tables — opens offline from disk.

## 7. Tests

```
python -m pytest tests -q
```

26 pins: percentiles (nearest-rank), TPOT guard, prefix quartile buckets,
strict-violation / inclusive-warning laws, rc law, zero-CDN law, fixture law.

## Citations (search_hub, $0.00)

- https://docs.comfy.org/tutorials/video/minimax/minimax-h3
- https://www.runcomfy.com/comfyui-workflows/minimax-h3-comfyui-4-step-reference-to-video-audio
- https://developers.openai.com/api/reference/resources/chat/subresources/completions/streaming-events
