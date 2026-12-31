# Flagship Search-Driven Build Plan — December 2026

Wave: et6-w278 (2026-12-20). Sources: 2 live `search_hub.py` calls (web + news, both Tier-1 kimi_search+SearXNG, 0 paid credits). Strict offline air-gap: every demo runs offline on local fixtures; zero unrelated private or adult media/personas.

## Keyword / signal table (live, Dec-2026)

|signal|source (live URL)|strength|
|---|---|---|
|"LLM agent benchmarks December 2026" — 885 evals ranked, 134 agentic evals|benchlm.ai/benchmarks, benchlm.ai/llm-agent-benchmarks|HIGH — dedicated ranking pages updated monthly|
|LiveBench Long Agentic leaderboard (Dec 2026)|benchleader.com/benchmarks/livebench_long_agentic|HIGH — long-horizon agentic is its own leaderboard class now|
|Design Arena Agentic leaderboard|benchleader.com/benchmarks/designarena_agentic|MEDIUM — agentic + design crossover niche|
|Agentic coding cost benchmarks (cost-per-task)|tokenade.net/en/stats/agentic-coding-cost-benchmarks|HIGH — buyers ask cost-per-task, not pass@1|
|"benchmarks → agentic judgment" shift|jannikhansen.com/en/news/llm-evaluation-in-2026-from-benchmarks-to-agentic-judgment, fluid.ai/blog/rethinking-llm-benchmarks-for-2025|HIGH — narrative trend, portfolio-relevant|
|RLVR reproducibility (Dec-2026 roundup, bottom-up policy opt)|magazine.sebastianraschka.com/p/roundup-looped-transformers-qwen4, arxiv.org/html/2512.19673v3|HIGH — ties to DeerFlow w275-q1|
|Multimodal safety / visual-exclusivity (MM-Plan, ICLRW 2026 best short paper)|github.com/yunbeizhang/MM-Plan|MEDIUM — award-winning niche, low competition|
|OSWorld CUA spread 82% vs 38% + GUI grounding|coasty.ai/blog/osworld-benchmark-2026-results-why-your-computer-use-agent-is-wasting-money, arxiv.org/html/2608.03270v1|HIGH — ties to DeerFlow w275-q2|

## Ranked build plan (5 demos, all runnable offline in this repo)

### 1. `agentic-bench-radar` — monthly agentic-leaderboard diff tracker (signal: 885-evals churn)
- **What:** local CSV/JSONL snapshots of 3 public agentic leaderboards (benchlm agentic, LiveBench Long Agentic, Design Arena Agentic); a notebook that diffs month-over-month rank movement and emits a one-page "movers" chart + markdown brief.
- **Run:** `python3 tools/bench_radar.py --snapshot runs/bench-radar/2026-12.jsonl` → `runs/bench-radar/diff-2026-12.md`.
- **Eval angle:** demonstrates longitudinal benchmark literacy — the thing hiring managers cite from the jannikhansen/fluid.ai narrative pieces.
- **Size:** ~300 LoC tool + 1 notebook; fixtures = tiny recorded snapshots in `runs/`, no live scrape needed for CI.

### 2. `rlvr-mini-harness` — verifiable-reward coding eval on the local 27–35B pool (signal: RLVR Dec-2026)
- **What:** 40 hand-written Python tasks with rule-based checkers (verifiable rewards, no LLM judge); runs against the local pool endpoint, logs pass@1/pass@8 + reward-hacking probe cases (tests the model games the checker).
- **Run:** `python3 tools/rlvr_mini.py --tasks tools/rlvr_tasks.jsonl --endpoint $LOCAL_POOL --out runs/rlvr-mini/`.
- **Eval angle:** directly answers w275-q1 (sub-policy scoring vs final-answer-only); includes a sub-policy instrumentation flag that scores intermediate step selection on 10 instrumented tasks.
- **Size:** ~450 LoC; tasks are 1–3 line checkers; fully offline with recorded responses fixture.

### 3. `fresh-bench-gen` — contamination-resistant eval generator (signal: LiveBench "long agentic" freshness)
- **What:** template-instantiation generator: 12 parametric task families (arithmetic-word, constraint-scheduling, JSON-repair, log-triage) × seeded parameter draws → unique dated task sets with freshness stamps; scorer + a contamination probe (n-gram overlap vs a reference corpus).
- **Run:** `python3 tools/fresh_bench_gen.py --seed 20261220 --families all --out runs/fresh-bench/2026-12-20/`.
- **Eval angle:** shows the LiveBench freshness principle implemented, not just cited.
- **Size:** ~350 LoC; deterministic seeds make CI trivial.

### 4. `mm-safety-probe-kit` — visual-exclusivity red-team probes (signal: MM-Plan award niche)
- **What:** 24 probe cases where the answer is ONLY recoverable from the image (visual exclusivity) + 24 matched text-only controls; measures vision-grounding rate and hallucination-on-blind-input rate for local VLM endpoints; includes SFW synthetic chart/diagram generators (matplotlib) so no external images needed.
- **Run:** `python3 tools/mm_safety_probe.py --cases tools/mm_probes.jsonl --gen-assets --out runs/mm-safety/`.
- **Eval angle:** safety-flavored (measures confident fabrication), fills the multimodal-safety keyword gap with original methodology.
- **Size:** ~400 LoC; generated assets keep the air-gap and licensing clean.

### 5. `agentic-cost-meter` — cost-per-task accounting wrapper (signal: tokenade cost-benchmarks buyer question)
- **What:** a wrapper that runs any existing portfolio benchmark and produces cost-per-solved-task, tokens-per-solve, and retry-amplification tables + a "cost Pareto frontier" chart across 3 local model configs.
- **Run:** `python3 tools/agentic_cost_meter.py --bench matcher-bench --configs tools/cost_configs.json --out runs/cost-meter/`.
- **Eval angle:** translates pass@k into the buyer metric ($/solved-task); portfolio differentiation — almost nobody shows cost Pareto curves on local hardware.
- **Size:** ~250 LoC; replays recorded run logs for offline CI.

## Build order & effort
1 → 5 → 3 (week 1, small); 2 (week 2, largest); 4 (week 3, needs asset generators). Each ships with: `tools/<name>.py`, a `runs/<name>/README.md`, one pin test file (behavior invariants, tmp_path fixtures), and a case-study entry under `case-studies/`.

## Hard rules for all five
- Offline CI: recorded fixtures only; live fetches are opt-in flags.
- Strict offline air-gap: zero unrelated private or adult media/personas anywhere in tasks, fixtures, or prose.
- Secret gate must pass on every commit touching these paths.
