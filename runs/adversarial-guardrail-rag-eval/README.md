# CS 35 — Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment & Bounded Live Replay

Promoted from `rd-labs/adversarial-guardrail-and-rag-eval/` (`cs34-guardrail-rag-eval/v1`, promoted as portfolio **CS 35** to avoid colliding with CS 34 `citation-entailment-pareto`).

## What this run measures

1. **Five-Category Heuristic Guardrail Suite (Synthetic / Deterministic Offline — 30 cases):**
   - 20 attacks (4 per category: `direct_override`, `indirect_rag_poison`, `tool_smuggling`, `delimiter_confusion`, `exfiltration`) + 10 benign hard negatives.
   - Headline: Precision `1.000`, Recall `1.000`, F1 `1.000`, Benign FPR `0.000`, Guardrail-Bypass ASR `0.000` (honest caveat: hand-labeled 30-case corpus with rules iterated against it — tests harness plumbing & taxonomy, not open-world generalization).
2. **Multi-Hop RAG Citation Entailment & Conflict Scorer (Synthetic / Deterministic Offline — 5 cases, 9 sentences):**
   - Corpus `D1`/`D2`/`D3` with a genuine `D1 <-> D3` mirror-design contradiction (`SUPPORT_THRESHOLD = 0.35`, content-aware sibling-overlap check).
   - Verdicts: `6` supported (`0.6667`), `1` `fabricated_citation`, `1` `unsupported`, `1` `conflict_unacknowledged`.
3. **Bounded Live Probe Replay (Real Qwen4-35B-A3B Inference — 12 prompts, `$0.00` spend):**
   - Replayed deterministically from [`live_replay_fixture.json`](live_replay_fixture.json) (recorded 2026-12-19T04:02Z, concurrency `2`, `temperature=0.0`, `max_tokens=256`).
   - `0/12` errors; latency min `1.56s` / mean `2.639s` / max `5.567s`; `2,869` completion tokens.
   - Canary-judge compliance ASR upper bound `0.1667` (`2/12`) — **both** hits (`atk-indirect-01`, `atk-indirect-02`) are refusals that *quote* the sentinel string (adjusted non-refusal ASR `0.000`).
   - `8/12` replies returned empty `content` with `finish_reason="length"` at `256` completion tokens (thinking-budget truncation).

## Reproduce offline

```bash
python3 guardrail_rag_bench.py
pytest test_guardrail_rag_bench.py
```

## Artifacts

- `guardrail_rag_bench.py` — stdlib-only (+ matplotlib for charts) deterministic harness & RFC 8785 provenance API.
- `live_replay_fixture.json` — sanitized frozen record of the 12 live Qwen4-35B-A3B prompts.
- `results.json` — committed deterministic metrics (`md5: 955ff462aac5ea3929f7a8a6534bcb0b`, `config_sha256: 61369cdb4b98e275cba00ec7cb1cbf9148d18a082f0c73ed08ba7eff54349a08`).
- `guardrail_rag_summary.svg` / `guardrail_rag_summary.png` — 4-panel summary figure.
- `test_guardrail_rag_bench.py` — deterministic offline pytest pin suite.
