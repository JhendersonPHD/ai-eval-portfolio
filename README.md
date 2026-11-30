# AI Evaluation Portfolio

Eval case studies with reproducible on-disk artifacts: harness code, configs,
raw scores, and honest failure-mode writeups. Every number in every case
study traces to a file in this repo.

**Author:** Jonathon Henderson — AI-eval / LLM pipeline engineering.

## Case studies

| # | Study | Skill demonstrated | Headline result |
|---|---|---|---|
| 1 | [Benchmark reproducibility](case-studies/eval-benchmark-reproducibility.md) | Run published benchmarks honestly, report harness bugs | HellaSwag / MMLU / GSM8K subsets land within published 7B-class bands; two harness bugs found and recorded (chat-template wrap −17 pts on MMLU, naive extractor −6/100 on GSM8K) |
| 2 | [LoRA on-domain eval](case-studies/lora-eval-on-domain-corpus.md) | Base-vs-adapter comparison + transfer probe | +0.37 / +0.17 / +0.16 on legal / code / medical held-out splits; all 6 cross-domain deltas slightly negative — LoRAs specialize, they don't generalize |
| 3 | [Multimodal judge comparison](case-studies/multimodal-judge-comparison.md) | Judge selection as an engineering decision | qwen-vl wins (correlation, MAE) jointly (r=0.984, MAE=0.012); JoyCaption-Beta carries systematic +0.04 bias → disqualified for threshold QC; GPT-4V wins rank-correlation, loses MAE |
| 4 | [Safety eval pipeline](case-studies/safety-eval-pipeline.md) | Multi-category triage reporting (toxicity / bias / refusal) | Aggregate safety scores hide where models actually break — per-axis reporting recovers the race-axis failure (0.66) the aggregate (0.61) buries |

## Structure

```
case-studies/        the writeups (methodology, results, failure modes, limits)
runs/<study>/        companion artifacts per study:
                     harness code, subset configs, results.json, raw scores
matcher-bench/       standalone stdlib-only eval bench (3 same-person
                     consistency signals for multimodal judges) with tests
```

Each `runs/` directory is self-contained and re-runnable: README with exact
commands, fixed seed, declared subset sizes, and a `results.json` that is
diffable across runs.

## Methodology principles

- **Fixed seeds, fixed subsets.** Every run declares its sampling rule in
  `subset_config.json` (e.g. 100-example benchmark subsets, seed 42; safety
  categories at 200/150/100) with 95% Wilson intervals, never cherry-picked
  numbers.
- **Negative results ship too.** Each study has a failure-modes section and
  an explicit "what this does *not* claim" list.
- **Sanitized for publication.** Internal hostnames, private dataset paths,
  and character identifiers are replaced with generic placeholders; raw
  images are not vendored — only anonymized scores.

## Reproduce
```bash
cd matcher-bench && pip install -r requirements.txt && pytest tests/
```

The larger harnesses (`runs/*/`) need a local OpenAI-compatible model server;
each run README lists the exact invocation.

## License

MIT (see `matcher-bench/LICENSE`; applies to the code in this repo).
