# Launch Content Pack: `agent-zombie-trace` (`schema 1.0`)

**Cadence Slot:** Roadmap Days 9–12 (`2026-12-23` draft — **0 external posts published**, owner-gated)  
**Package Path:** `l3-portfolio/oss-tools/agent-zombie-trace/`  
**H3 Storyboard Source:** `l3-portfolio/oss-tools/agent-zombie-trace/docs/H3_CLIP_STORYBOARD.md`  
**Verified Local Test Suite:** `64 passed in 0.07s` (stdlib-only Python ≥ 3.9, MIT, zero runtime dependencies)  
**Strict L3 SFW Air-Gap:** Verified 100% SFW · 0 credentials · 0 private LAN IPs · 0 internal hostnames

---

## Part 1 — Long-Form Technical Tutorial

### HTTP 200 Lies: Catching Silent-Zombie Token Burn in Agent Traces

Standard observability dashboards are great at catching crashes. When a tool raises a 500 or times out, error rates spike and PagerDuty fires.

Production AI agents fail in a much quieter way: **every span returns `status: "OK"`, HTTP 200 comes back clean, latency looks normal—and the agent burns thousands of tokens in a zero-output loop.**

Maybe a browser fetch returns an empty shell, a tool wrapper swallows a stale response with a 200, or a planner keeps invoking `tool.fetch_page` with the exact same arguments until a step budget runs out. Traditional error-rate alerts never blink because nothing officially errored—a failure pattern echoed across 2026 agent runtime postmortems on un-reaped loops and daemon retries (`https://github.com/EpiLogos/ai-kit/issues/377`, `https://github.com/jiahao-shao1/sjh-skills/blob/main/CHANGELOG.md`).

To catch these silent loops deterministically from standard OpenTelemetry GenAI JSONL trace exports, I built **`agent-zombie-trace`**: a pure-stdlib, zero-dependency Python CLI that distinguishes **silent-zombie loops** from **visible retry loops**, accounts for exact wasted token spend, exits with CI-ready codes, and renders a single-file, zero-CDN interactive HTML span waterfall.

---

### 1. The Five Exact Detection Laws

`agent-zombie-trace` avoids opaque heuristics and LLM-based trace judges in favor of five deterministic laws:

1. **Deterministic Sibling Grouping:** Spans within the same `trace_id` sharing the same `parent_span_id` (`null` forms the root group) are sorted by `(start_ms, span_id)`. Input line order never changes the verdict.
2. **Consecutive Run Floor (`RETRY_MIN_SPANS = 3`):** A run is a maximal consecutive sequence of siblings with the same `name`. One or two calls never false-alarm.
3. **Silent Zombie (`zombie`, `rc = 2`):** A run of `>= 3` consecutive same-name siblings where **every span has `status == "OK"`** AND **every span has `output_tokens == 0`**. Healthy-looking spans, zero progress, full input token bill.
4. **Visible Retry (`retry`, `rc = 1`):** A run of `>= 3` consecutive same-name siblings that is *not* silent (mixed `ERROR`/`OK` status, or at least one span producing `output_tokens > 0`). One outputting span breaks the zombie classification: its tokens count as value, while its zero-output predecessors still count as waste.
5. **Exact Waste Accounting:** Inside every flagged run, only the zero-output spans' full token bill (`input_tokens + output_tokens`) counts as `wasted_tokens`. Worst verdict across traces wins (`zombie` > `retry` > `clean`).

---

### 2. Install & 10-Second Verified Walkthrough

```bash
pip install -e .          # or: uvx agent-zombie-trace otel.jsonl --out report.html
agent-zombie-trace --fixture --out report.html --json-out summary.json
```

Running on the bundled 14-span, 3-trace OpenTelemetry fixture (`otel_demo.jsonl`) produces this exact verified output and exits with **`rc = 2`** (`zombie`):

```text
ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 3400 wasted tokens [t-clean=clean, t-zombie=zombie, t-retry=retry] | report report.html
```

Inspecting the verified `summary.json` (`schema: agent-zombie-trace/1.0`):

| Trace | Verdict | Spans | Tokens In | Tokens Out | Wasted Tokens | What Happened |
|---|---|---:|---:|---:|---:|---|
| `t-clean` | `clean` | 4 | `340` | `680` | `0` | Normal flow: `agent.run` → `tool.plan` → `tool.web_search` → `tool.write_summary` |
| `t-zombie` | `zombie` | 6 | `3,500` | `220` | **`3,200`** | `tool.fetch_page` repeated `4×` (`z-fetch-1..4`), all `status="OK"`, `800` in / `0` out each |
| `t-retry` | `retry` | 4 | `450` | `110` | **`200`** | `tool.http_call` `2× ERROR` (`100` in, `0` out each) then `1× OK` (`100` in, `50` out) |
| **Total** | **`zombie`** | **14** | **`4,290`** | **`1,010`** | **`3,400`** | **79.3% of total input tokens burned inside loops** |

Look at `t-zombie`: **91.4% of its input token budget (`3,200 / 3,500`)** vanished into four consecutive `OK` spans that emitted zero output tokens, before `tool.summarize` finally closed the run with `220` output tokens. A dashboard tracking only `status == "ERROR"` would report `0%` errors for `t-zombie`!

---

### 3. Input Contract & Strict Loader Hygiene

Each line in the JSONL export represents one OTel GenAI span (blank lines skipped; parse errors cite the 1-based line number and exit `64`):

```json
{
  "trace_id": "t-zombie",
  "span_id": "z-fetch-1",
  "parent_span_id": "z-root",
  "name": "tool.fetch_page",
  "service": "agent-worker",
  "start_ms": 100,
  "end_ms": 420,
  "status": "OK",
  "attributes": {
    "gen_ai.usage.input_tokens": 800,
    "gen_ai.usage.output_tokens": 0
  }
}
```

Booleans are rejected where integers are required (`isinstance(True, int)` traps prevented), negative timestamps and `end_ms < start_ms` fail closed (`rc = 64`), and duplicate `(trace_id, span_id)` keys are rejected deterministically.

---

### 4. CI Regression Gate & Offline Interactive Span Waterfall

Pipe exported OTel traces directly from an integration test suite into `agent-zombie-trace`:

```bash
# Exit 0 on clean, 1 on visible retries, 2 on silent-zombie token burn
cat artifacts/agent_eval_spans.jsonl \
  | agent-zombie-trace - \
      --out artifacts/zombie-waterfall.html \
      --json-out artifacts/zombie-summary.json
```

`--out report.html` writes ONE self-contained file (inline CSS + inline JS, zero `<link>`, zero remote `src`/`href`, zero `@import`, zero web fonts or analytics—pinned by the 64-test suite). Open it straight from disk to inspect the verdict banner, summary metric cards, color-coded span waterfall (`red` zombie / `amber` retry / `green` ok), `All / Zombies / Retries` filter chips, and click-to-expand per-span token details.

---

## Part 2 — 10–15s SFW H3 Clip Hook Spec ("The Looping Corridor")

- **Asset Spec:** `12.0s` (`360 frames @ 30 fps`), `1280×720` H.264 `yuv420p` `+faststart`, `<= 3.0 MB` social MP4 (`<= 1.2 MB` web + `.webp` poster), optional `1080×1920` vertical center-safe crop for Shorts/Reels. Model: local ComfyUI MiniMax H3 base + `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16` (**Strictly SFW, public-safe assets only**).
- **Visual Hook (`0.0–1.5s`, motion at frame 1):** A tiny courier robot slides a blank clipboard across a desk in a quiet corridor; the receptionist stamps it `OK` without looking.
- **Burned-In Muted-Feed Captions:**
  - `0.0–1.5s`: `"HTTP 200. Everything fine?"`
  - `1.5–3.5s`: `"Four fetches. Zero output."` (jump-cut loop; wall token meter climbs `800 · 1,600 · 2,400 · 3,200`; `OUTPUT: 0` glows)
  - `3.5–5.5s`: `"Nothing errored. Nothing changed."` (brass alarm bell rings; red shockwave freezes the robot mid-handoff)
  - `5.5–7.5s`: `"Silent-zombie loop: 3,200 tokens wasted."` (morphs to four red `tool.fetch_page ×4` waterfall bars)
  - `7.5–9.5s`: `"Visible retries cost less — but they cost."` (amber retry row: `2× ERROR` + `1× OK`, `200 wasted`)
  - `9.5–11.0s`: `"One trace. One zombie. rc 2."` (full HTML report flat-lay: `14 spans · 4,290 in · 3,400 wasted`)
  - `11.0–12.0s` (payoff card): `"Catch the loops that never error."` + `agent-zombie-trace` + `pip install agent-zombie-trace`

---

## Part 3 — Social Launch Thread Drafts (Staged Offline — 0 External Posts)

### A. LinkedIn Post Draft (Attach 12s SFW H3 Clip: "The Looping Corridor")

> Error-rate dashboards look 100% green while your AI agent burns thousands of tokens doing nothing.
>
> That's the **HTTP 200 lie**: an agent calls `tool.fetch_page` four times in a row, every span returns `status: "OK"`, every call bills `800` input tokens, and every call emits `0` output tokens. Zero exceptions. Zero alerts. 3,200 wasted tokens on a single trace.
>
> So I built **`agent-zombie-trace`**: a zero-dependency, pure-Python stdlib CLI that audits OpenTelemetry GenAI JSONL exports for silent-zombie loops and visible retry loops, then renders a single-file offline span waterfall.
>
> Verified run on the bundled 14-span, 3-trace fixture:
> `ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 3400 wasted tokens [t-clean=clean, t-zombie=zombie, t-retry=retry]` (`rc = 2`)
>
> How it separates signal from noise:
> - Groups siblings by `(trace_id, parent_span_id)` sorted by `(start_ms, span_id)`
> - Requires `>= 3` consecutive same-name spans (`RETRY_MIN_SPANS = 3`) so normal double-checks never false-alarm
> - Flags **silent zombies** (`rc = 2`: all `OK`, all `output_tokens == 0`) separately from **visible retries** (`rc = 1`: mixed status or outputting recovery span)
> - Counts only zero-output spans inside loops as `wasted_tokens`
> - Emits ONE self-contained zero-CDN HTML waterfall + deterministic JSON twin (`64` offline tests)
>
> Repo, install one-liner, and full tutorial in the first comment.
>
> `#OpenTelemetry` `#LLMOps` `#Observability` `#AIAgents` `#Python` `#OpenSource`

**First comment (owner-gated once repo is public):**
> Repo & walkthrough: `https://github.com/JhendersonPHD/agent-zombie-trace`  
> Quickstart: `uvx agent-zombie-trace --fixture --out report.html`  
> Full tutorial on `jonathonhendersonphd.com`.

---

### B. X / Twitter Thread Draft (6 Posts, Every Post <= 280 Chars)

**Post 1 (Attach 12s SFW H3 Clip: "The Looping Corridor"):**
> HTTP 200 lies to AI agent dashboards.
>
> Your agent calls the same tool 4×, every span returns `OK`, every call burns 800 input tokens, and `output_tokens == 0`. Error rate: 0%. Token bill: climbing.
>
> I built `agent-zombie-trace` (0 deps, stdlib) to catch it. 🧵

**Post 2:**
> One command on the bundled 14-span, 3-trace OTel fixture:
>
> `agent-zombie-trace --fixture --out report.html`
>
> Verified output (rc=2):
> `ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 3400 wasted tokens [t-clean=clean, t-zombie=zombie, t-retry=retry]`

**Post 3:**
> The exact detection laws (no LLM judge, 100% deterministic):
> • Group siblings by `(trace_id, parent_span_id)`, sort by `(start_ms, span_id)`
> • Require `>= 3` consecutive same-name siblings
> • **Silent zombie (`rc 2`)**: all `OK` AND all `output_tokens == 0`

**Post 4:**
> How it avoids false alarms on real retries:
> • **Visible retry (`rc 1`)**: `>= 3` consecutive spans with mixed `ERROR`/`OK` or an outputting span
> • In `t-retry`, `2× ERROR` + `1× OK` (50 out) bills only the 2 zero-output spans as waste (`200` tokens), not the recovery span.

**Post 5:**
> Output: ONE offline HTML span waterfall—zero CDN, zero web fonts, zero analytics—with red/amber/green bars, `All / Zombies / Retries` filter chips, and click-to-expand token rows, plus a `--json-out` CI twin. 64 offline tests in 0.07s.

**Post 6:**
> Pipe your OTel JSONL right into CI so silent loops fail the PR before they hit prod:
>
> `cat otel.jsonl | agent-zombie-trace - --out report.html`
>
> MIT · Python ≥ 3.9 · stdlib only: `[OWNER_REPO_LINK]`

---

### C. Hacker News (`Show HN`) Draft

**Title:**
> Show HN: agent-zombie-trace – Catch silent-zombie token loops in OpenTelemetry agent traces

**Maker Comment:**
> Hi HN—I built `agent-zombie-trace` after watching multi-step agent runs burn thousands of tokens while every observability dashboard stayed green.
>
> The pattern we kept seeing wasn't HTTP 500s—it was **silent-zombie loops**: an agent calls `tool.fetch_page` 4+ times in a row, every span completes with `status: "OK"`, every call incurs the full input prompt token cost, and every call produces `output_tokens: 0` (stale cache, empty page shell, or zero-delta state stall).
>
> `agent-zombie-trace` is a zero-dependency Python stdlib CLI (Python ≥ 3.9, MIT, 64 deterministic tests) that reads an OpenTelemetry JSONL span export (`gen_ai.usage.input_tokens` / `gen_ai.usage.output_tokens`) and flags two distinct loop classes:
> - **Silent zombie (`rc = 2`):** `>= 3` consecutive same-name sibling spans under the same `parent_span_id`, all `status == "OK"`, all `output_tokens == 0`.
> - **Visible retry (`rc = 1`):** `>= 3` consecutive same-name siblings with mixed status or an outputting recovery span (only zero-output spans count as `wasted_tokens`).
>
> On the bundled 14-span demo fixture (`agent-zombie-trace --fixture --out report.html`), it exits `2` (`ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 3400 wasted tokens` out of `4,290` input tokens) and writes a single offline, zero-CDN interactive span waterfall HTML file plus a `--json-out` twin.
>
> Would love feedback from anyone running OTel GenAI semantic conventions in production—especially on whether non-zero boilerplate outputs (e.g., identical repeated tool responses with `output_tokens > 0`) should be a separate optional detector in v0.2.

---

### D. Reddit Launch Draft (`r/LocalLLaMA` / `r/MLOps` / `r/ExperiencedDevs`)

**Title:**
> Built a zero-dependency Python CLI (`agent-zombie-trace`) to catch "HTTP 200" silent-zombie token burn in OpenTelemetry agent traces

**Body:**
> Standard APM dashboards catch agent crashes, but they completely miss **silent-zombie loops**: an agent invokes the same tool 4+ times in a row, every span returns `status: "OK"`, and every span emits `0` output tokens while charging full input context tokens.
>
> **`agent-zombie-trace`** is a pure-stdlib Python CLI (0 runtime deps, MIT, 64 tests) that reads OTel GenAI JSONL exports, flags silent zombies (`rc = 2`) separately from visible retries (`rc = 1`), totals exact wasted tokens, and emits a single offline interactive HTML waterfall (zero CDN/fonts/analytics).
>
> Quick demo on the bundled 14-span, 3-trace fixture:
>
> ```bash
> uvx agent-zombie-trace --fixture --out report.html --json-out summary.json
> # -> ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 3400 wasted tokens [t-clean=clean, t-zombie=zombie, t-retry=retry] (exit 2)
> ```
>
> In that fixture, `t-zombie` spends `3,200` of its `3,500` input tokens on four consecutive `OK` `tool.fetch_page` calls that return zero output tokens, while `t-retry` (`2× ERROR` + `1× OK`) only bills the two zero-output error spans (`200` tokens) as waste.
>
> Happy to hear what trace exporters (Langfuse, Phoenix, Jaeger, raw OTLP JSONL) people would want first-class adapters for next.
