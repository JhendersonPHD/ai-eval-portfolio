# runs/eval-bench-repro

Companion artifact for the case study
`case-studies/eval-benchmark-reproducibility.md`.

## Files

| File | Purpose |
|---|---|
| `subset_config.json` | Sampling config (N=100 per benchmark, seed=42). |
| `eval_harness.py` | Single harness, three benchmarks; per-example scoring. |
| `results.json` | Aggregate accuracy + 95% Wilson CI + ablations. |
| `comparison.md` | Comparison against published leaderboard ranges. |
| `raw/*.jsonl` | Per-example scores (one line per example) — written on re-run; not vendored in this public copy. |

## How to reproduce

```bash
# 1. Install dependencies (any recent versions work).
pip install datasets litellm tqdm

# 2. Point the harness at any OpenAI-compatible chat-completions endpoint.
#    (the original run served qwen3-vl-7b-chat on a local gateway)

# 3. Run the harness.
python3 eval_harness.py --config subset_config.json --out results.json
```

The harness writes `raw/<bench>.jsonl` and `results.json`. To re-run
on a different model, edit `subset_config.json` -> `model_card` and
re-point the LiteLLM gateway.

## Scope notes

- This harness scores a **100-example subset** of HellaSwag, MMLU, and
  GSM8K each, with a fixed seed. Subset is intentional — full-benchmark
  re-runs are out of scope for a single-session deliverable.
- Numbers in `results.json` are from a single run; the Wilson 95% CI
  is the honest error bar.
- The harness is intentionally minimal — no decontamination, no
  prompt-template search, no seed averaging. A production eval harness
  adds those; they're orthogonal to this case study's scope.