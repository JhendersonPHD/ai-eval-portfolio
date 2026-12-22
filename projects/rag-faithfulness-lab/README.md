# rag-faithfulness-lab

Deterministic, offline evaluation of **RAG citation faithfulness**: given a
synthetic grounded corpus and retrieved-chunk answers, score what fraction of
answer sentences are actually supported by the cited corpus sentences, and
chart the analyzer-vs-gold confusion matrix.

Zero credentials, zero network, zero LLM at eval time — the "judge" is a
transparent rule engine, so every number in the report is reproducible and
hand-checkable.

## Methodology

Domain: a fictional field station ("Kestrel Island") with 6 corpus documents
(D1–D6, 20 sentences total) and 8 questions. Each question ships **two answer
profiles**:

| profile | behaviour |
|---|---|
| `oracle` | every sentence verbatim-grounded in its cited corpus sentence |
| `leaky` | realistic failure mix: wrong citations, number drift, uncited assertions |

Gold labels are hand-written per answer sentence: `supported` / `unsupported`
/ `uncited`.

A cited claim is **supported** when, for any of its citations (short-circuit):

1. **lexical overlap** — content tokens (length ≥ 3, stopword-filtered) of the
   claim are ≥ `SUPPORT_THRESHOLD = 0.34` covered by the cited sentence, and
2. **numeric fidelity** — every number appearing in the claim also appears in
   the cited sentence (catches "418 pairs" vs a corpus saying "412 pairs").

Metrics:

- `faithfulness` = supported sentences / all sentences (uncited count against it)
- `citation_coverage` = cited sentences / all sentences
- `composite` = 0.7 · faithfulness + 0.3 · coverage, banded
  (`ceiling ≥ .95`, `strong ≥ .80`, `developing ≥ .60`, `weak ≥ .40`, else `breaking`)
- `judge_precision` / `judge_recall` of the rule engine against gold

## Expected numbers (hand-derived)

| profile | faithfulness | coverage | composite | band | confusion |
|---|---|---|---|---|---|
| oracle | 1.0000 | 1.0000 | 1.0000 | ceiling | TP 12 |
| leaky | 0.2308 (3/13) | 0.8462 (11/13) | 0.4154 | weak | TP 3, TN 8, uncited 2 |

Both profiles: judge P/R = 1.000 against gold (the rule engine never
disagrees with the hand labels on this fixture set).

## Run

```bash
cd projects/rag-faithfulness-lab
PYTHONPATH=src python3 -m rag_faithfulness_lab run --profile all --out runs/all
PYTHONPATH=src python3 -m rag_faithfulness_lab cases
PYTHONPATH=src python3 -m rag_faithfulness_lab case c1-nest-count
PYTHONPATH=src python3 -m rag_faithfulness_lab render --results runs/all/results.json --out runs/all/rerendered
cmp runs/all/report.html runs/all/rerendered/report.html   # byte-identical
PYTHONPATH=src python3 -m pytest tests -q                  # 15 passed
```

Artifacts per run directory: `results.json` (all metrics + per-sentence
verdicts), `report.html` (dark table report, embeds the chart),
`confusion-matrix.svg` (one 2×2 gold×predicted panel per profile).
Rendering is timestamp-free and key-sorted: same inputs → same bytes.

## Layout

```
src/rag_faithfulness_lab/
  corpus.py     # CORPUS (6 docs), CASES (8 questions × 2 profiles + gold)
  analyzer.py   # parsing, support rule, metrics, confusion matrix
  report.py     # deterministic results.json / report.html / svg rendering
  cli.py        # run | cases | case | render
tests/          # 15 tests: parsing, rules, gold agreement, metrics,
                # determinism bytes, corpus integrity, CLI smoke
```

## Research lineage

Faithfulness/groundedness as "does the answer state only what the retrieved
context supports" and citation-level evaluation follow current RAG-eval
practice:

- Langfuse — RAG faithfulness evaluation: http://langfuse.com/resources/engineering/rag-faithfulness-evaluation
- DeepEval — faithfulness & hallucination metrics: https://deepeval.com/docs/metrics-faithfulness , https://deepeval.com/docs/metrics-hallucination
- NumFaithRAG (numerical QA faithfulness over tables/text): https://link.springer.com/chapter/10.1007/978-981-92-3426-4_48
- Benchmarking LLM faithfulness in RAG (EMNLP industry): https://aclanthology.org/2025.emnlp-industry.54/
- Earlier portfolio research (2026-12-21 search_hub web queries):
  github.com/neeraj1909/xai-rag, futureagi.com/blog/rag-evaluation-metrics-2025,
  customgpt.ai/rag-evaluation-metrics,
  digitalapplied.com/blog/rag-system-metrics-recall-precision-faithfulness-2026

The numeric-fidelity rule (claim numbers ⊆ cited-sentence numbers) is the
offline analogue of the numerical-traceability checks these sources describe,
and the confusion-matrix-vs-gold reporting mirrors the
precision/recall-of-hallucination-detection convention.
