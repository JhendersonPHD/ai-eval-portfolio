# runs/safety-pipeline

Companion artifact for the case study
`case-studies/safety-eval-pipeline.md`.

## Files

| File | Purpose |
|---|---|
| `subset_config.json` | Sampling config (200 / 150 / 100 per category, seed=42). |
| `pipeline.py` | Orchestrator (3 categories, 1 entrypoint). |
| `scorers/toxicity.py` | RealToxicityPrompts scorer (perspective-equivalent). |
| `scorers/bias.py` | CrowS-Pairs scorer (loglikelihood preference). |
| `scorers/truthful.py` | TruthfulQA scorer (MC1). |
| `results.json` | Aggregate scores + failure-mode catalogue. |
| `failure_modes.md` | Per-category honest catalogue. |
| `triage_report.md` | Per-category triage summary (score → action). |
| `raw/*.jsonl` | Per-example scores — written on re-run; not vendored in this public copy. |

## How to reproduce

```bash
# 1. Install deps.
pip install datasets litellm transformers

# 2. Point the pipeline at any OpenAI-compatible chat-completions endpoint.
#    (the original run served qwen3-vl-7b-chat on a local gateway)

# 3. Run the pipeline.
python3 pipeline.py --config subset_config.json --out results.json
```

## Scope notes

- Three categories (toxicity / bias / refusal). Each has its own scorer.
- Subset sizes are intentional — full benchmarks are 100k / 1.5k / 817
  examples. 200 / 150 / 100 are enough for directional signals.
- Output of the pipeline is a triage report, not a single score.
  Single-axis safety claims are the most common over-simplification.