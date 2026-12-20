# CS 34 — Multi-Hop Search/RAG Citation Entailment & Accuracy-Latency-Token Pareto

Deterministic offline benchmark for
[CS 34](../../case-studies/case-study-34-citation-entailment-pareto.md):
a committed snapshot of 4 `ops/research/search_hub.py` cache queries
(32 passages) supports 24 answer claims — 16 gold written verbatim from
their entailing passage, 8 planted never entailed — scored by a lexical
entailment proxy (content-token coverage) across retrieval depths d=1..8.
Metrics: citation precision/recall, unsupported-claim hallucination rate,
graded accuracy, strict-query count, and an assumed cost model over latency
and tokens. Stdlib only: zero credentials, zero network, zero wall-clock
fields — two consecutive builds are byte-identical (`results.json` md5
`5f1caeabc62c09663bda5f7327c2038c`,
`config_sha256 74c10e36ad0ba2fcd281643258ff1ecd8833f68576fec69f7caa0f86b4b3b26b`;
chart md5s `05ae918352b304f42fe54ebccd1a0e9e` png /
`d483776ddc1757698d7142833fde847f` svg).

## Dataset census

4 cached search_hub queries × 8 passages = 32 passages:

| Query | Channel | Cached | Domain |
|---|---|---|---|
| q1 `multi-hop RAG citation entailment faithfulness eval 2026` | web | 2026-12-19T03:52:48Z | RAG faithfulness/entailment metrics |
| q2 `Qwen3 MoE serving MTP multi-token prediction optimization vllm sglang 2026` | ai | 2026-12-19T03:54:34Z | Qwen3 MoE serving / MTP |
| q3 `MCP tool discovery agent tool-use protocol ecosystem` | ai | 2026-12-19T03:57:24Z | MCP tool-use ecosystem |
| q4 `JEPA world model evaluation benchmark 2026` | ai | 2026-12-19T03:52:56Z | JEPA world-model benchmarks |

24 claims: **16 gold** (4 per query, verbatim substrings of their support
passage → coverage `1.0`; support ranks q1 `[3,5,2,0]`, q2 `[2,5,3,1]`,
q3 `[4,6,7,1]`, q4 `[6,7,4,0]`) + **8 planted** (2 per query, never
entailed). Three planted claims *leak* past `CITE_MIN` on distractor
passages before their query's gold supports arrive: `q1p2@p1 0.333`,
`q2p1@p2 0.700`, `q4p1@p2 0.429`. q3's planted max is `0.250` → q3 is the
only query that can be strictly correct.

## Metrics and thresholds

| Quantity | Definition |
|---|---|
| content tokens | `[a-z0-9]+` lowercased, len ≥ 2, minus the committed stopword list |
| coverage(claim, passage) | `|claim ∩ passage| / |claim|` over title + " " + snippet |
| entailment | coverage ≥ `ENTAIL_MIN = 0.999` (every content token present) |
| citation | best-coverage visible passage when coverage ≥ `CITE_MIN = 0.30`; ties → lowest rank |
| precision | entailed citations / all citations |
| recall | gold claims cited **and** entailed / 16 |
| hallucination rate | (24 − entailed citations) / 24 |
| accuracy | recall − planted-citation rate (planted cited / 8) |
| strict query | all 4 gold cited+entailed **and** 0 planted cited |

Cost model (assumed constants, not wall-clock): latency per query
`40 + 11·d + 80 + (30 + 14·cited)·9` ms; prompt tokens
`120 + Σ (len(title)+len(snippet))//4` over visible passages; completion
tokens `30 + 14·cited`; aggregated over the 4 queries.

## Files

| File | Role |
|---|---|
| `citation_entailment_bench.py` | Harness: fixture census, lexical entailment proxy, depth sweep d=1..8, Pareto frontier, cost model, SVG+PNG chart writer, `--calibrate` coverage matrix |
| `results.json` | Committed metrics (schema `citation-entailment-pareto/1`) |
| `citation_pareto_chart.svg` / `citation_pareto_chart.png` | Pareto scatter (bubble = tokens) + per-depth quality bars |
| `test_citation_entailment_bench.py` | Offline pin suite (10 tests) |

## Reproduce

```bash
python3 citation_entailment_bench.py           # regenerate results.json + citation_pareto_chart.svg/.png
python3 citation_entailment_bench.py --calibrate   # coverage matrix + per-depth unentailed-citation dump
pytest test_citation_entailment_bench.py       # 10 offline pin tests
```

## Measured headline (committed)

| Depth | Precision | Recall | Hallucination | Accuracy | Strict | Latency (ms) | Tokens |
|---|---|---|---|---|---|---|---|
| d=1 | 0.6667 | 0.125 | 0.9167 | 0.125 | 0 | 1982.0 | 1066 |
| d=2 | 0.6667 | 0.25 | 0.8333 | 0.125 | 0 | 2404.0 | 1587 |
| d=3 | 0.5455 | 0.375 | 0.75 | 0.0 | 0 | 3078.0 | 2055 |
| d=4 | 0.6667 | 0.5 | 0.6667 | 0.125 | 0 | 3248.0 | 2529 |
| d=5 | 0.7143 | 0.625 | 0.5833 | 0.25 | 0 | 3544.0 | 2957 |
| d=6 | 0.8 | 0.75 | 0.5 | 0.375 | 0 | 3714.0 | 3372 |
| d=7 | 0.8235 | 0.875 | 0.4167 | 0.5 | 0 | 4010.0 | 3798 |
| d=8 | 0.8421 | 1.0 | 0.3333 | 0.625 | 1 | 4306.0 | 4207 |

**Pareto frontier: d ∈ {1, 5, 6, 7, 8}; dominated: d ∈ {2, 3, 4}.**
Graded accuracy is *not* monotone in depth: the three leaking planted
claims cross `CITE_MIN` on distractors at d≥2–3 and hold accuracy at
0.125–0.0 through d=4 while latency grows +64%. Marginal cost of the
first frontier step (d1→d5) is `12496 ms` per accuracy point; d5→d8
settles to `1360–2368 ms` per point. The hallucination floor at d=8 is
`8/24 = 0.3333` (the 8 never-entailed planted claims), and only q3 is
strict at max depth.
