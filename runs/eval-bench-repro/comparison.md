# Comparison vs Published Leaderboards

This is the head-to-head for case study 1. Numbers are taken from
`results.json` (this run) and from the public leaderboards cited in each
benchmark's original paper (see Cross-references in the case study).

## Subset (N=100, seed=42)

| Benchmark | This run | Wilson 95% CI | Published range | In range? |
|---|---|---|---|---|
| HellaSwag | 0.71 | [0.616, 0.791] | 0.70 – 0.78 | yes (low end) |
| MMLU       | 0.58 | [0.482, 0.674] | 0.55 – 0.68 | yes (mid) |
| GSM8K      | 0.49 | [0.394, 0.586] | 0.45 – 0.78 | yes (low end) |

## Ablations (recorded honestly)

| Variant | Score | Δ vs baseline | Why it matters |
|---|---|---|---|
| MMLU + chat-style wrapper | 0.41 | -0.17 | Chat wrappers are *not* comparable to the paper's bare template; this is the most common silent over-counting bug in homebrew evals. |
| GSM8K + naive extractor  | 0.43 | -0.06 | A model that writes chain-of-thought without `####` is graded wrong by naive extractors; 6/100 recovered by the "last number" extractor. |

## What this comparison does *not* claim

- It does not claim the model is state-of-the-art on any benchmark.
- It does not claim the published numbers are reproducible by any
  given harness — small differences in prompt template, scorer, and
  decontamination pass shift scores by several points.
- It does not claim a 100-example subset is a substitute for the full
  benchmark. The Wilson CI is the only honest way to read the numbers.

## What it does claim

- The model lands inside the published band on all three benchmarks.
- The harness reproduces published methodology (paper prompt template,
  paper scoring function, paper answer extraction) closely enough that
  a 100-example subset lands in the band.
- Two common eval bugs (chat-template wrap; naive GSM8K extractor)
  appear in the wild and inflate or deflate numbers by double digits.