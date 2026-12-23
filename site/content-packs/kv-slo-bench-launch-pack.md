# Launch Content Pack: `kv-slo-bench` (`v0.1.0`)

**Cadence Slot:** Roadmap Days 21–30 (`2026-12-23` draft — **0 external posts published**, owner-gated)  
**Package Path:** `l3-portfolio/oss-tools/kv-slo-bench/`  
**H3 Storyboard Source:** `l3-portfolio/oss-tools/kv-slo-bench/docs/H3-PROMO-STORYBOARD.md`  
**Verified Local Test Suite:** `51 passed in 0.06s` (stdlib-only Python >= 3.9, MIT, zero runtime dependencies)  
**Strict L3 SFW Air-Gap:** Verified 100% SFW · 0 credentials · 0 private LAN IPs · 0 internal hostnames

---

## Part 1 — Long-Form Technical Tutorial

### Mean Latency Lies: Catching KV-Cache Prefix Thrashing & Tail TTFT Cliffs in Self-Hosted LLMs

Self-hosted LLM serving looks deceptively healthy if you only watch average latency. Under multi-agent or long-context traffic, a vLLM, SGLang, or llama.cpp cluster can report a calm `130 ms` mean Time-to-First-Token (TTFT) while **KV-cache pressure quietly crosses 80%**, prefix reuse drops off a cliff on longer prompts, and `p95` TTFT spikes past `600 ms`.

Recent 2026 serving literature—including analyses of chunked prefill, prefix caching, and KV-cache reuse across vLLM/SGLang/llama.cpp (`https://github.com/ehzawad/llm-inference-optimizations/blob/main/REPORT.md`, `https://arxiv.org/html/2609.34727v1`, and long-context KV-cache studies like *Tutti*, `https://zhaifeiyue.github.io/papers/2605.03375/detail.html`)—highlights the same operational trap: **prefix cache hit rate is the multiplier that makes local multi-agent serving feel instant, and it degrades nonlinearly once prompt length or concurrency saturates KV memory.**

To turn TTFT, TPOT, KV-cache pressure, and prefix-hit degradation into one deterministic offline CI gate—with zero third-party packages—I built **`kv-slo-bench`** (`v0.1.0`): a pure-stdlib Python CLI that audits OpenAI-compatible SSE endpoints or JSONL serving traces, isolates malformed rows in a rejection catalog without crashing, exits with CI codes (`0`/`1`/`2`), and renders a compact `~12 KB` zero-CDN interactive HTML report plus a schema-versioned JSON twin (`kv_slo_bench.v1`).

---

### 1. Install & 10-Second Verified Walkthrough

```bash
pip install -e .        # or once on PyPI: uv tool install kv-slo-bench
kv-slo-bench --fixture --json report.json --html report.html
```

Running on the bundled 19-line synthetic trace fixture (1 blank line, 14 valid requests across 4 nodes, and 4 deliberately malformed rows) prints this exact verified output and exits with **`rc = 2`** (`VIOLATED`):

```text
kv-slo-bench: wrote report.json
kv-slo-bench: wrote report.html
kv-slo-bench: verdict=VIOLATED requests=14 rejected=4 ttft_viol=1 tpot_viol=2 pressure_warn=5 prefix_degraded=true
```

Now relax the TTFT, TPOT, and KV-pressure thresholds completely (`--ttft-slo-ms 1000 --tpot-slo-ms 100 --pressure-warn-pct 101`)—and watch `kv-slo-bench` **still** catch the prefix-hit cliff (`rc = 2`, `DEGRADED`):

```text
kv-slo-bench: verdict=DEGRADED requests=14 rejected=4 ttft_viol=0 tpot_viol=0 pressure_warn=0 prefix_degraded=true
```

Exit codes are built for serving CI gates:

| Exit Code | Verdict / Meaning | Trigger |
|---:|---|---|
| `0` | `OK` | Zero TTFT/TPOT SLO violations, zero KV pressure warnings, and no prefix-hit degradation |
| `2` | `VIOLATED` or `DEGRADED` | Any TTFT/TPOT breach (`strict >` -> `VIOLATED`), OR any KV pressure warning (`inclusive >=`) / prefix-hit degradation (`DEGRADED`) |
| `1` | Input / source error | Missing file, unreadable source, or zero usable rows |

---

### 2. Why Mean Latency Hides the Cliff (Verified `report.json`)

Inspecting the verified `kv_slo_bench.v1` JSON output (`8,260 B` JSON, `11,889 B` zero-CDN HTML; default SLOs: `ttft_slo_ms = 500.0`, `tpot_slo_ms = 50.0`, `pressure_warn_pct = 80.0`):

| Metric | Mean | p50 | p95 / p99 | Max | Default SLO | Violations |
|---|---:|---:|---:|---:|---:|---:|
| **TTFT** (`n = 14`) | `129.8 ms` | `61.0 ms` | **`640.0 ms`** | `640.0 ms` | `500.0 ms` | **1** (`r09`: `640.0 ms`) |
| **TPOT** (`n = 13`) | `39.4 ms` | `39.8 ms` | **`61.3 ms`** | `61.3 ms` | `50.0 ms` | **2** (`r11`: `52.37 ms`, `r12`: `61.3 ms`) |
| **KV Pressure** | — | — | — | `100.0%` | `80.0%` warn | **5** pressure warnings |

Notice two deterministic engineering details in that table:
1. **`n = 13` for TPOT (not `14`):** `tpot_ms = (latency_ms - ttft_ms) / (output_tokens - 1)`. Request `r14` emitted `output_tokens = 1`, so `kv-slo-bench` records `tpot_ms = null` instead of dividing by zero or biasing the mean.
2. **Rank-Quartile Prefix-Hit Cliff:** Requests are sorted deterministically by `(prompt_tokens, request_id)` and partitioned into four contiguous quartile buckets:

| Prompt-Length Quartile | Requests | Mean Prefix Hit Rate | Status |
|---|---:|---:|---|
| Bucket 1 (shortest prompts) | 3 | **`80.0%`** (`0.800`) | Warm prefix cache |
| Bucket 2 | 4 | **`80.0%`** (`0.800`) | Warm prefix cache |
| Bucket 3 | 3 | **`80.0%`** (`0.800`) | Warm prefix cache |
| **Bucket 4 (longest prompts)** | **4** | **`23.55%`** (`0.2355`) | **Prefix cliff (`prefix_degraded = true`)** |

Because Bucket 4's mean (`0.2355`) falls strictly below Bucket 1's mean (`0.800`), `prefix_degraded` flips to `true`—catching KV-cache eviction on long prompts even if latency stays below your SLO ceiling.

---

### 3. Trace Schema, Rejection Zoo & Live Endpoint Streaming

Trace mode reads one JSON object per line (blank lines ignored):

```json
{
  "request_id": "r01",
  "host": "inference-node-1",
  "model": "qwen-35b-moe",
  "prompt_tokens": 500,
  "output_tokens": 48,
  "cached_tokens": 400,
  "ttft_ms": 12.3,
  "latency_ms": 1018.1,
  "kv_cache_used": 2.4,
  "kv_cache_total": 8.0
}
```

Malformed lines never crash a nocturnal benchmark run—they land in `rows_rejected` with deterministic first-wins precedence (`bad_json` > `bad_fields` > `bad_numbers` > `bad_cached`):
- **Line 15 (`bad_json`):** non-JSON or non-object line
- **Line 16 (`bad_fields`):** missing or wrong-type required field
- **Line 17 (`bad_numbers`):** `latency_ms < ttft_ms` or `kv_cache_total <= 0`
- **Line 18 (`bad_cached`):** `cached_tokens > prompt_tokens`

To probe a live OpenAI-compatible server directly (using pure stdlib `urllib` SSE with `stream_options: {"include_usage": true}` and `time.monotonic` for TTFT):

```bash
kv-slo-bench \
  --endpoint http://localhost:8000/v1 \
  --model my-model \
  --prompts 8 \
  --max-tokens 64 \
  --ttft-slo-ms 400 \
  --tpot-slo-ms 40 \
  --json slo-report.json \
  --html slo-report.html
```

The HTML report (`11,889 B` on the fixture) is strictly zero-CDN (no external `<link>`, `src`, or `href`) with an inline SVG SLO chart and sortable per-host/per-request tables.

---

## Part 2 — 10–15s SFW H3 Visual-Hook Clip Script ("The Prefix Express Tollbooth")

- **Asset Spec:** `12.0s` (`288 frames @ 24 fps`, trimmed cleanly from 3×124-frame `24 fps` shots or rendered as a 12s master), `1280×720` H.264 `yuv420p` `+faststart`, `<= 3.0 MB` social MP4 (`<= 1.2 MB` web preview + `.webp` poster), optional `1080×1920` vertical center-safe crop for Shorts/Reels.
- **Model & Air-Gap Law:** Local ComfyUI MiniMax H3 base + `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16` (`strength = 1.0`, `steps = 4`, `cfg = 1.0` — **100% SFW, zero L2/NSFW assets, zero concept LoRAs, zero internal hostnames or LAN IPs**).
- **Hook Timing (`0.0–1.5s`, motion at frame 1):** A dawn desk terminal scrolls green serving telemetry while an analog SLO gauge needle suddenly snaps past the red threshold line as KV-cache pressure spikes.

### Shot-by-Shot Script & Muted-Feed Caption Timeline

| Shot | Frames (24 fps) | Time | Visual Action & Camera | Burned-In Caption (Muted Feed) |
|---|---:|---|---|---|
| 1 | `0–48` | `0.0–2.0s` | **Hook.** Close-up of a quiet desk terminal in soft morning light; green telemetry lines scroll smoothly at frame 1, then an amber warning pulse flashes across the screen. Static dolly-in 5%. | `Mean TTFT: 130 ms. Looks fine?` |
| 2 | `49–120` | `2.0–5.0s` | Macro push-in on an analog SLO gauge needle spiking sharply past the `500 ms` threshold (`640 ms` p95) as a KV-memory bar fills red (`80% -> 100%`). | `Until KV pressure hits 80%…` |
| 3 | `121–180` | `5.0–7.5s` | Split visual metaphor: three warm-cache lanes glide smoothly (`80%` prefix hit) while the fourth long-prompt lane stalls to `23.5%`. | `Prefix hit rate drops 80% → 23.5%.` |
| 4 | `181–240` | `7.5–10.0s` | Clean flat-lay pull-back onto the zero-CDN HTML report: red `VIOLATED` banner, inline SVG TTFT/TPOT chart, quartile buckets, and 4 quarantined bad trace rows. | `14 reqs · 1 TTFT · 2 TPOT · rc 2` |
| 5 | `241–288` | `10.0–12.0s` | **Payoff.** Wide pull-back to a tidy local inference shelf with three calm green status lamps + end card: `kv-slo-bench` + `pip install kv-slo-bench` + `jonathonhendersonphd.com`. | `Catch the KV-cache cliff before prod does.` |

### ComfyUI MiniMax H3 Base Prompt Anchors (SFW, Zero Model-Rendered Text)

- **Shot 1:** *"Close-up of a quiet developer desk terminal at dawn, soft morning light, scrolling abstract green telemetry bars, shallow depth of field, static slow dolly-in, no readable text, SFW."*
- **Shot 2:** *"Macro shot of a brushed-metal analog gauge needle swinging past a glowing threshold tick, warm studio bokeh, subtle amber rim light, push-in camera, no numbers or text, SFW."*
- **Shot 5:** *"Wide pull-back of a tidy minimalist local compute shelf with three small green status lamps, clean cable management, soft daylight, calm composition, no people, no logos, SFW."*
- **Text Law:** All captions burned cleanly in post-production for muted mobile readability (`375×812`); zero garbled model-rendered glyphs.

---

## Part 3 — Social Launch Thread Drafts (Staged Offline — 0 External Posts)

### A. LinkedIn Post Draft (Attach 12s SFW H3 Clip: "The Prefix Express Tollbooth")

> Average latency hides the exact failure mode that breaks self-hosted multi-agent LLMs: **KV-cache prefix thrashing.**
>
> Your dashboard shows a calm `129.8 ms` mean TTFT—while long-context prompts saturate KV memory past `80%`, prefix cache hits collapse from **`80.0%` down to `23.55%`** in the top prompt-length quartile, and `p95` TTFT spikes to **`640 ms`**.
>
> So I built **`kv-slo-bench` (`v0.1.0`)**: a zero-dependency, pure-Python stdlib CLI that benchmarks TTFT, TPOT, KV-cache pressure, and rank-quartile prefix-hit degradation from either JSONL trace logs or live OpenAI-compatible SSE endpoints.
>
> Verified output on the bundled 19-line fixture (`rc = 2`):
> `kv-slo-bench: verdict=VIOLATED requests=14 rejected=4 ttft_viol=1 tpot_viol=2 pressure_warn=5 prefix_degraded=true`
>
> What makes it useful in real CI & local serving pipelines:
> - **Nearest-rank percentiles** (`p50`/`p95`/`p99`) with single-token TPOT divide-by-zero protection (`output_tokens < 2` -> `null`)
> - **Rank-quartile prefix-hit buckets** that flag `DEGRADED` (`rc = 2`) even when raw latency still sits under SLO
> - **Graceful rejection zoo** (`bad_json` > `bad_fields` > `bad_numbers` > `bad_cached`) so four corrupted log lines never abort a benchmark run
> - **Live SSE endpoint mode** via stdlib `urllib` (`stream_options: {"include_usage": true}` + `time.monotonic`)
> - **One `11.9 KB` zero-CDN HTML report** + deterministic `kv_slo_bench.v1` JSON (`51` offline tests in `0.06s`)
>
> Repo, install one-liner, and full tutorial in the first comment.
>
> `#LLMServing` `#vLLM` `#LLMOps` `#KVCache` `#Python` `#OpenSource`

**First comment (owner-gated once repo is public):**
> Repo & walkthrough: `https://github.com/JhendersonPHD/kv-slo-bench`  
> Quickstart: `kv-slo-bench --fixture --json report.json --html report.html`  
> Full tutorial on `jonathonhendersonphd.com`.

---

### B. X / Twitter Thread Draft (6 Posts, Every Post <= 280 Chars)

**Post 1 (Attach 12s SFW H3 Clip: "The Prefix Express Tollbooth"):**
> Mean TTFT lies on self-hosted LLMs.
>
> Average TTFT looks calm at 129.8 ms while KV pressure hits 80%+, prefix hits collapse from 80% -> 23.5% on long prompts, and p95 spikes to 640 ms.
>
> I built `kv-slo-bench` v0.1.0 (0 deps, stdlib) to catch it. 🧵

**Post 2:**
> One command on the bundled trace fixture (`rc = 2`):
>
> `kv-slo-bench --fixture --json report.json --html report.html`
>
> Verified output:
> `kv-slo-bench: verdict=VIOLATED requests=14 rejected=4 ttft_viol=1 tpot_viol=2 pressure_warn=5 prefix_degraded=true`

**Post 3:**
> How it catches prefix-cache cliffs before users complain:
> Sorts requests by `(prompt_tokens, request_id)` into 4 quartile buckets.
> On the fixture:
> • Buckets 1–3: `80.0%` prefix hit
> • Bucket 4: **`23.55%`** -> `prefix_degraded=true` (`rc 2`)

**Post 4:**
> Even if you raise SLOs so `ttft_viol=0`, `tpot_viol=0`, and `pressure_warn=0`, the prefix cliff STILL triggers `verdict=DEGRADED` (`rc 2`).
>
> And single-token replies (`output_tokens < 2`) safely emit `tpot_ms: null` instead of dividing by zero.

**Post 5:**
> Dirty production JSONL? Never crashes the run.
> Malformed rows land in `rows_rejected` with deterministic precedence:
> `bad_json` > `bad_fields` > `bad_numbers` > `bad_cached` (`cached_tokens > prompt_tokens`).

**Post 6:**
> Works on JSONL traces OR live OpenAI-compatible SSE endpoints (stdlib `urllib`, `time.monotonic`), emitting ONE `11.9 KB` zero-CDN HTML report + JSON twin.
>
> 51 tests in 0.06s · MIT · Python >=3.9 · stdlib only: `[OWNER_REPO_LINK]`

---

### C. Hacker News (`Show HN`) Draft

**Title:**
> Show HN: kv-slo-bench – Zero-dependency TTFT, TPOT, and KV-cache prefix-cliff SLO checker

**Maker Comment:**
> Hi HN—I built `kv-slo-bench` while tuning local multi-agent LLM serving (vLLM / llama.cpp OpenAI-compatible endpoints) where average TTFT looked healthy right up until KV-cache saturation caused prefix hit rates to collapse on longer prompts.
>
> `kv-slo-bench` (`v0.1.0`, MIT, Python >= 3.9, stdlib only, 51 tests) runs in two modes:
> 1. **Trace mode (`--trace file.jsonl`):** Deterministic, byte-identical analysis of per-request serving logs (with a graceful `rows_rejected` catalog for `bad_json`, `bad_fields`, `bad_numbers`, and `bad_cached` lines).
> 2. **Live endpoint mode (`--endpoint http://.../v1`):** Pure-stdlib `urllib` SSE streaming with `stream_options: {"include_usage": true}` and `time.monotonic` TTFT measurement.
>
> Beyond nearest-rank TTFT/TPOT percentiles and KV-cache pressure warnings (`>= 80%` default), it buckets requests into four contiguous prompt-length quartiles to catch **prefix-hit degradation** (`Bucket 1..3 = 80.0%` vs `Bucket 4 = 23.55%` on the bundled demo fixture). Even if latency SLOs aren't breached yet, prefix degradation exits `2` (`DEGRADED`) so CI catches cache thrashing early.
>
> `kv-slo-bench --fixture --json report.json --html report.html` emits `verdict=VIOLATED requests=14 rejected=4 ttft_viol=1 tpot_viol=2 pressure_warn=5 prefix_degraded=true` (`rc = 2`) and writes an `11.9 KB` zero-CDN HTML report with inline SVG charts.
>
> Curious what serving metrics other self-hosted operators gate on in CI—especially whether disaggregated prefill/decode queue depth or Prometheus `/metrics` scraping would be the highest-leverage v0.2 addition.

---

### D. Reddit Launch Draft (`r/LocalLLaMA` / `r/MLOps`)

**Title:**
> Built a zero-dependency Python CLI (`kv-slo-bench`) to catch KV-cache prefix-hit cliffs, TTFT/TPOT SLO breaches, and KV pressure on local vLLM / llama.cpp endpoints

**Body:**
> If you run multi-agent workloads against local vLLM, SGLang, or llama.cpp servers, mean latency hides the real cliff: KV-cache saturation causes prefix cache reuse to fall off sharply on longer prompts while `p95` TTFT spikes.
>
> **`kv-slo-bench` (`v0.1.0`)** is a pure-Python stdlib CLI (0 pip deps, MIT, 51 tests in 0.06s) that audits either JSONL serving traces or live OpenAI-compatible streaming endpoints and writes one offline `11.9 KB` zero-CDN HTML report + JSON summary.
>
> Verified 10-second demo on the bundled fixture (`rc = 2`):
>
> ```bash
> kv-slo-bench --fixture --json report.json --html report.html
> # -> kv-slo-bench: verdict=VIOLATED requests=14 rejected=4 ttft_viol=1 tpot_viol=2 pressure_warn=5 prefix_degraded=true
> ```
>
> In that fixture, mean TTFT is only `129.8 ms`, yet `p95` TTFT hits `640.0 ms`, KV pressure fires 5 warnings, and prompt-length quartile 4 drops from `80.0%` prefix hits down to `23.55%` (`prefix_degraded=true`). Four malformed trace lines are cleanly quarantined in `rows_rejected` instead of crashing the run.
>
> Happy to hear what local serving log formats (vLLM JSON logs, llama.cpp slot metrics, OpenRouter/gateway traces) people want first-class trace parsers for next.
