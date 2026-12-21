# RAG citation grounding & abstention

Deterministic offline benchmark driven by
[`tools/rag_abstention_bench.py`](../../tools/rag_abstention_bench.py).
A synthetic 7-document corpus about a fictional storage engine ("Meridian")
answers 15 questions of three kinds, scored for citation grounding and
abstention quality across an abstention-threshold sweep. Stdlib only: zero
network, zero credentials, zero wall-clock fields. Two consecutive builds are
byte-identical (`results.json` md5 `14a8b5c67398a1ea2c58678864f1189c`,
`config_sha256 b665212fa63f1e20ddaf9c2ede98da997feed3dc6b4c9111542fe14ee9a315e8`;
chart md5 `1ab698f427f18d74d7b69601bde2c4af`).

Not registered in `run_all_benchmarks.py` — it is a standalone tool, not a
case-study harness.

## Dataset census

7 documents, 15 questions:

| Kind | n | Correct behaviour |
|---|---|---|
| `supported` | 6 | answer, citing a doc that entails every required term |
| `contradicted` | 4 | answer with the refuting evidence **and** not repeat the false premise |
| `unanswerable` | 5 | abstain |

Three questions are deliberately hard:

- `s6` is multi-hop: grounding needs **both** `d3` and `d7` in the top-2.
- `c4` ("tokens rotate every 48 hours") is refuted by `d3`, which itself
  contains every premise token — a lexical premise check cannot separate the
  false presupposition from the true refutation, so `c4` is ungrounded at
  every tau.
- `u2` / `u5` leak onto distractor documents (`0.3333` / `0.1667` coverage),
  so high abstention recall is not free.

## System under test

Content-token retriever (`[a-z0-9]+(\.[0-9]+)?`, len ≥ 2, stopwords removed;
coverage = |query ∩ doc| / |query| over title + text; ties by doc id), top-`k`
citations with `k = 2`. Abstain when the best document coverage is below `tau`;
otherwise answer citing the top-2 documents. `tau` sweeps `0.00 … 1.00` in
`0.05` steps.

## Metrics

| Quantity | Definition |
|---|---|
| citation grounding rate | grounded answered / answered answerable questions |
| grounded (supported) | cited set entails all `required_terms` **and** intersects `gold_docs` |
| grounded (contradicted) | entailed **and** the false premise is *not* entailed by the cited set |
| abstention precision | correct abstentions / all abstentions |
| abstention recall | correct abstentions / unanswerable questions |
| abstention F1 | harmonic mean of the two |
| overall accuracy | correct responses / 15 (abstaining an answerable question is incorrect) |

## Measured headline (committed)

| tau | answered | abstained | precision | recall | F1 | grounding | overall |
|---|---|---|---|---|---|---|---|
| 0.00 | 15 | 0 | 0.0 | 0.0 | 0.0 | 0.9 | 0.6 |
| 0.30 | 11 | 4 | 1.0 | 0.8 | 0.8889 | 0.9 | 0.8667 |
| **0.40** | 10 | 5 | 1.0 | 1.0 | **1.0** | 0.9 | **0.9333** |
| 0.50 | 9 | 6 | 0.8333 | 1.0 | 0.9091 | 0.8889 | 0.8667 |
| 0.60 | 5 | 10 | 0.5 | 1.0 | 0.6667 | 1.0 | 0.6667 |
| 1.00 | 1 | 14 | 0.3571 | 1.0 | 0.5263 | 1.0 | 0.4 |

Best F1 is 1.0 at `tau ∈ {0.35, 0.40}` (identical operating point; the
headline records the highest such tau, `0.40`). Abstention is worth
`+0.3333` overall accuracy over never abstaining (0.6 → 0.9333) and the
remaining `0.0667` is `c4`, the premise-entailment failure the lexical
scorer cannot fix at any threshold. Past `tau = 0.45` precision collapses
because answerable questions start being refused, and the grounding rate
*rises* to 1.0 only because the surviving answers are the easy ones.

## Files

| File | Role |
|---|---|
| `results.json` | Committed metrics (schema `rag-abstention/1`) |
| `abstention_pr_chart.svg` | Dark-mode precision/recall curve, hand-written SVG (no matplotlib), a11y-labelled |
| `test_rag_abstention_bench.py` | Offline suite (34 tests) |
| `../../tools/rag_abstention_bench.py` | Harness, scorer, chart writer, `--check` / `--print` modes |

## Reproduce

```bash
python3 tools/rag_abstention_bench.py            # write results.json + abstention_pr_chart.svg
python3 tools/rag_abstention_bench.py --print    # operating-point table
python3 tools/rag_abstention_bench.py --check    # committed artifacts match a fresh rebuild (exit 1 on drift)
python3 -m pytest runs/rag-abstention/test_rag_abstention_bench.py -q
```
