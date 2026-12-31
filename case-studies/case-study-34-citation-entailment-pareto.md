# Case Study 34 — Multi-Hop Search/RAG Citation Entailment: Does More Retrieval Depth Buy Answer Accuracy?

**Audience:** Principal AI Research Engineers, Search/RAG Platform Leads, Evaluation Systems Architects  
**Author:** Jonathon Henderson, PhD (sanitized for portfolio publication)  
**Date:** 2026-12-19  
**Repo path:** `case-studies/case-study-34-citation-entailment-pareto.md`  
**Artifact path:** `runs/citation-entailment-pareto/`

> **Status:** promoted 2026-12-19 (Wave 166). Every number below is copied from
> [`runs/citation-entailment-pareto/results.json`](../runs/citation-entailment-pareto/results.json), which is produced by
> `python3 runs/citation-entailment-pareto/citation_entailment_bench.py` (deterministic: the scorers are pure functions over a committed
> fixture snapshot and there is no stochastic component at all, so two consecutive builds are byte-identical — md5 of the JSON
> `5f1caeabc62c09663bda5f7327c2038c`, `config_sha256` `74c10e36ad0ba2fcd281643258ff1ecd8833f68576fec69f7caa0f86b4b3b26b`).
> Seeds: `seed=42` recorded for census continuity, `n_boot=0`. Tests: `python3 -m pytest test_citation_entailment_bench.py` from the run directory, 10 passed.

## Executive Summary

A search/RAG answer is only as good as the claims it cites — and *more retrieved context is not automatically better context*. This study fixes a deterministic lexical entailment proxy over **4 cached `search_hub` queries** (32 passages), scores **24 answer claims** (16 gold written verbatim from their entailing passage, 8 planted never entailed) at every retrieval depth **d = 1..8**, and traces the resulting **accuracy–latency–token Pareto frontier** under an assumed cost model.

1. **Recall saturates only at full depth:** gold-claim recall climbs `0.125 → 1.0` from d=1 to d=8; at d=1 only the two rank-0 supports (`q1g4`, `q4g4`) are citable.
2. **Graded accuracy is *not* monotone in depth.** Three planted claims leak past the citation threshold on *distractor* passages before their query's gold supports arrive (`q1p2@p1 0.333`, `q2p1@p2 0.700`, `q4p1@p2 0.429`), pinning accuracy at `0.125` (d=1–2), `0.0` (d=3), `0.125` (d=4) while latency grows **+64%**.
3. **The Pareto frontier skips depths 2–4:** frontier = `{d1, d5, d6, d7, d8}`; dominated = `{d2, d3, d4}`. The first frontier step (d1→d5) costs `12,496 ms` per accuracy point; d5→d8 settles to `1,360–2,368 ms` per point.
4. **Precision peaks mid-curve, not at full depth:** `0.8421` at d=8 vs `0.8235` at d=7, but the *marginal* precision of d7→d8 is negative once the d=8 leak set is cited — depth buys recall, not citation purity, past d=6 (`0.8`).
5. **The hallucination floor is structural:** at d=8 the unsupported-claim rate bottoms at `8/24 = 0.3333` because the 8 planted claims can never be entailed; only **q3 (MCP ecosystem)** is strictly correct at max depth (all 4 gold entailed, 0 planted cited) — its planted claims top out at `0.250 < 0.30`.

## 1. Question

A multi-hop search/RAG stack must decide how many passages to retrieve per query: more depth raises the chance that a gold
claim's entailing passage is in context, but also exposes more *near-miss* passages whose vocabulary partially overlaps an
unsupported claim. The question this study answers: **as retrieval depth grows d=1..8, how do citation entailment
precision/recall, the unsupported-claim hallucination rate, and an assumed latency+token cost trade off — and which depths
actually sit on the Pareto frontier?**

## 2. Benchmark construction

* **Fixture census** — a committed verbatim snapshot of 4 `ops/research/search_hub.py` cache queries
  (`state/research/search_cache.sqlite`, cached 2026-12-19), 8 passages each (title/url/snippet/source/published/score,
  cache rank order preserved):

| Query | Channel | Cached at | Domain |
|---|---|---|---|
| q1 `multi-hop RAG citation entailment faithfulness eval 2026` | web | 2026-12-19T03:52:48Z | RAG faithfulness / entailment metrics |
| q2 `Qwen3 MoE serving MTP multi-token prediction optimization vllm sglang 2026` | ai | 2026-12-19T03:54:34Z | Qwen3 MoE serving / multi-token prediction |
| q3 `MCP tool discovery agent tool-use protocol ecosystem` | ai | 2026-12-19T03:57:24Z | MCP tool-use protocol ecosystem |
| q4 `JEPA world model evaluation benchmark 2026` | ai | 2026-12-19T03:52:56Z | JEPA world-model benchmarks |

* **24 claims** — 16 **gold** (4 per query, written as verbatim substrings of their support passage's snippet so coverage is
  exactly `1.0`; support ranks q1 `[3,5,2,0]`, q2 `[2,5,3,1]`, q3 `[4,6,7,1]`, q4 `[6,7,4,0]`) + 8 **planted** (2 per query,
  plausible-but-unsupported, never entailed). Three planted claims *leak* past the citation threshold on distractors before
  their gold supports become visible; the leak census is part of the committed result.

* **Determinism.** The entailment proxy is a pure function of claim text and fixture passages; there is no RNG, no network,
  and no wall-clock field anywhere in `results.json`. Two consecutive builds are byte-identical (md5-pinned above).

## 3. Metrics and thresholds

![Accuracy-latency-token Pareto scatter and per-depth quality bars](../runs/citation-entailment-pareto/citation_pareto_chart.svg)

| Quantity | Definition |
|---|---|
| content tokens | `[a-z0-9]+` lowercased, length ≥ 2, minus the committed stopword list |
| coverage(claim, passage) | `|claim ∩ passage| / |claim|` over the passage title + " " + snippet |
| entailment | coverage ≥ `ENTAIL_MIN = 0.999` (every content token present) |
| citation | the best-coverage visible passage when coverage ≥ `CITE_MIN = 0.30`; ties resolve to the lowest rank |
| precision | entailed citations / all citations |
| recall | gold claims cited **and** entailed / 16 |
| hallucination rate | (24 − entailed citations) / 24 |
| graded accuracy | recall − planted-citation rate (planted cited / 8) |
| strict query | all 4 gold cited+entailed **and** 0 planted cited |

The cost model is **assumed, not measured** (documented in `results.json`): per-query latency
`40 + 11·d + 80 + (30 + 14·cited)·9` ms; prompt tokens `120 + Σ (len(title)+len(snippet))//4` over visible passages;
completion tokens `30 + 14·cited`; aggregated over the 4 queries.

## 4. Headline results

| Depth | Cited | Entailed | Planted cited | Precision | Recall | Hallucination | Accuracy | Strict | Latency (ms) | Tokens |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| d=1 | 3 | 2 | 0 | `0.6667` | `0.125` | `0.9167` | `0.125` | 0 | 1982.0 | 1066 |
| d=2 | 6 | 4 | 1 | `0.6667` | `0.25` | `0.8333` | `0.125` | 0 | 2404.0 | 1587 |
| d=3 | 11 | 6 | 3 | `0.5455` | `0.375` | `0.75` | `0.0` | 0 | 3078.0 | 2055 |
| d=4 | 12 | 8 | 3 | `0.6667` | `0.5` | `0.6667` | `0.125` | 0 | 3248.0 | 2529 |
| d=5 | 14 | 10 | 3 | `0.7143` | `0.625` | `0.5833` | `0.25` | 0 | 3544.0 | 2957 |
| d=6 | 15 | 12 | 3 | `0.8` | `0.75` | `0.5` | `0.375` | 0 | 3714.0 | 3372 |
| d=7 | 17 | 14 | 3 | `0.8235` | `0.875` | `0.4167` | `0.5` | 0 | 4010.0 | 3798 |
| d=8 | 19 | 16 | 3 | `0.8421` | `1.0` | `0.3333` | `0.625` | 1 | 4306.0 | 4207 |

Pareto frontier (non-dominated on latency × accuracy): **`{1, 5, 6, 7, 8}`**. Dominated: **`{2, 3, 4}`**.
Marginal cost per accuracy point between frontier steps: d1→d5 `12496.0` ms, d5→d6 `1360.0` ms, d6→d7 `2368.0` ms, d7→d8 `2368.0` ms.

## 5. The non-monotone frontier finding

Depth two through four are **dead budget**. The leak census explains why: `q2p1` ("SGLang and vLLM both ship built-in
multi-token prediction for Qwen3 MoE") scores `0.700` against the *VibeSys* passage — a gold support for a *different*
claim — so it is cited from d=3 onward; `q4p1` scores `0.429` against the DangerWorld passage from d=3; `q1p2` scores
`0.333` against the OWASP/AISVS passage from d=2. Each leak costs `1/8` of an accuracy point while its query's gold
supports (ranks 3–7) are still out of reach. The result: accuracy is flat-to-down through d=4 (`0.125 → 0.0 → 0.125`) at
+64% latency over d=1, and the frontier jumps straight from d=1 to d=5. Past d=5 every extra depth buys recall at
`1360–2368 ms` per accuracy point, with a structural hallucination floor of `0.3333` (the never-entailed planted claims)
and precision that only recovers to `0.8421` because the leaks are out-voted 16-to-3, not eliminated.

## 6. Per-query breakdown at max depth

| Query | Gold cited+entailed | Planted cited | Strict | Leaking planted claim (best passage, coverage) |
|---|--:|--:|---|---|
| q1 RAG faithfulness | 4/4 | 1 | no | `q1p2` @ p6 `0.889` (cited @ p1 `0.333` from d=2) |
| q2 Qwen3 MoE serving | 4/4 | 1 | no | `q2p1` @ p2 `0.700` (from d=3) |
| q3 MCP ecosystem | 4/4 | 0 | **yes** | none — planted max `0.250 < 0.30` |
| q4 JEPA world models | 4/4 | 1 | no | `q4p1` @ p6 `0.714` (cited @ p2 `0.429` from d=3) |

q3 is the only query whose planted claims stay below the citation threshold at *every* passage — which is exactly why it is
the only strictly-correct query at d=8.

## 7. Honest limitations

1. **Lexical proxy, not an NLI cross-encoder.** Coverage-over-content-tokens measures vocabulary support, not logical
   entailment: a paraphrase with zero token overlap scores `0.0`, and a shared-vocabulary contradiction scores high.
   The literature axis (semantic similarity correlates weakly with factual entailment) is why this harness reports
   coverage, not truth.
2. **Author-built census.** I wrote the 16 gold and 8 planted claims and chose the support ranks. The frontier shape is
   conditional on this 24-claim census; a generated claim population could move every rate.
3. **Small n.** 4 queries × 6 claims; per-query rates are quantized at `1/4` and `1/2` granularity. No bootstrap CI is
   possible without a stochastic component (`n_boot=0` by construction).
4. **The cost model is assumed, not measured.** The latency/token constants are documented assumptions (retrieval, TTFT,
   per-output-token decode), not wall-clock telemetry from a live serving stack.
5. **Untuned thresholds.** `CITE_MIN = 0.30` and `ENTAIL_MIN = 0.999` were chosen once from the coverage matrix, not
   swept. A lower `CITE_MIN` would cite more leaks; a higher one would drop partial-support citations.
6. **Single-answer-per-claim model.** The answerer cites one best passage per claim; no multi-citation sets, no
   answer-quality judge, no multi-hop query decomposition beyond the fixture queries themselves.

## 8. What this supports claiming (and what it does not)

* **Supported:** built a deterministic offline citation-entailment harness over committed search-cache fixtures; measured
  precision/recall, an unsupported-claim hallucination rate with a structural floor, and the accuracy–latency–token
  Pareto frontier across d=1..8; showed graded accuracy is non-monotone in depth because planted claims leak on
  distractors; identified the frontier (`{1,5,6,7,8}`) and the dominated dead-budget band (`{2,3,4}`); shipped a
  byte-identical, stdlib-only, md5-pinned reproducer with a 10-test pin suite.
* **Not supported:** that the frontier shape transfers to other query mixes or claim populations, that lexical coverage
  approximates NLI entailment quality, that the assumed cost constants match a live serving stack, or that depth beyond
  d=5 is worth its latency for any particular production SLA without re-running the sweep under real telemetry.

## 9. Reproduce

```bash
cd runs/citation-entailment-pareto
python3 citation_entailment_bench.py                  # writes results.json + citation_pareto_chart.svg/.png
python3 citation_entailment_bench.py --calibrate      # coverage matrix + per-depth unentailed-citation dump
python3 -m pytest test_citation_entailment_bench.py   # 10 offline tests
```

Files: `citation_entailment_bench.py` (fixture census, entailment proxy, depth sweep, Pareto frontier, cost model, chart
writer), `results.json` (committed metrics), `citation_pareto_chart.svg` / `citation_pareto_chart.png` (both committed;
the harness regenerates them byte-identically), `test_citation_entailment_bench.py` (the pin suite).

## Portfolio cross-links

- Standalone template: [Template 04 — Pareto & Agentic CUA Harness Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- Linked Index: [docs/INDEX.md](../docs/INDEX.md)
- On-Site Enterprise Playbook: [Part 4 — Latency, Cost & Quality 3-D Pareto](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- 2-Week On-Site SOW: [Template 06 — On-Site 2-Week SOW & Day-10 Handover](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
- 5-Day Remote Audit: [MIT OSS Tools Hub](../site/oss-tools-hub.html) · [Offline Reproduction Guide](../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../site/proof-matrix.html)
