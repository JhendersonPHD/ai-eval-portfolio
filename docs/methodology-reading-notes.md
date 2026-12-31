# Methodology Reading Notes

Foundational references behind this portfolio's eval and systems
decisions, each with a one-line engineering takeaway and the artifact
in this repo that applies it. Curated 2026-12-31; URLs verified live
via `ops/research/search_hub.py` (scholar mode) and arXiv fetches.
This is a reading list, not a bibliography — read the takeaway first,
the paper when the takeaway is challenged.

## LLM evaluation

| Reference | Engineering takeaway | Applied in |
|---|---|---|
| Zheng et al., *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*, arXiv:2306.05685 | LLM judges are useful but biased (position, verbosity, self-preference) — calibrate against humans before trusting a score. | `site/oss-tools/judge_kappa_gate.py`, `docs/WALKTHROUGH-AGENT-EVAL-FORENSICS.md` (deterministic checks first, judges second) |
| Chen et al., *Evaluating Large Language Models Trained on Code*, arXiv:2107.03374 | pass@k measures sampling luck, not single-shot skill — report k and the unbiased estimator, not just the headline. | `site/oss-tools/pass_at_k_gate.py`, `site/pass-at-k-confidence-bands.html` |
| Newcombe, *Confidence Intervals for Proportions and Related Measures of Effect Size* (book); Wilson interval comparison, arXiv:2508.10223 | For small samples, Wilson intervals beat the normal approximation — never quote a bare percentage from n<100. | `site/oss-tools/wilson_ci_gate.py` (demo: 42/50 → [0.7149, 0.9166]) |
| McNemar (paired proportions test, classic statistics) | Comparing two judges on the *same* items needs a paired test — independent CIs overstate the difference. | `site/oss-tools/mcnemar_gate.py` |
| Cohen's kappa (classic statistics) | Raw agreement flatters when one class dominates — report chance-corrected agreement. | `site/oss-tools/judge_kappa_gate.py` |

## Systems performance

| Reference | Engineering takeaway | Applied in |
|---|---|---|
| Williams, Waterman & Patterson, *Roofline: An Insightful Visual Performance Model…*, OSTI 1407078 | Plot attainable performance vs arithmetic intensity; the ridge point (peak ÷ bandwidth) tells you whether to add compute or bandwidth. | `tools/llm_serving_roofline.py`, `docs/roofline-lab-guide.md` |
| *Applying the Roofline Model for Deep Learning Performance Optimizations*, arXiv:2009.11224 | Deep-learning kernels are usually memory-bound at decode — batching and quantization move you along the roofline, not past it. | Roofline lab presets (NVFP4 / FP8 KV, DFlash-2 boost taper) |
| *Metrics and Design of an Instruction Roofline Model for AMD GPUs*, arXiv:2110.08221 | Roofline ceilings are only as good as the measured peak/bandwidth you feed them — state your efficiency assumptions. | Roofline lab "Limits" section (estimates, not measurements) |

## How to use this list

- **Before adding a metric:** find its reference here, or add one.
  A metric without a receipt is a gap, not a claim
  (`docs/CASE-STUDY-INDEX.md` rules).
- **Before quoting a number:** check the takeaway's warning first —
  most of these papers exist because the naive version of the metric
  misleads.
- **Reading order for a new contributor:** Wilson → kappa/McNemar →
  MT-Bench judge paper → roofline. That sequence covers statistics,
  judges, and hardware in one pass.

## Not included, deliberately

- Benchmark leaderboards (MMLU, HumanEval, …): they are inputs to
  this portfolio, not foundations — see `docs/CASE-STUDY-INDEX.md`.
- Reading times for case-study pages: computed separately in
  `docs/READING-TIMES.md` (238 wpm badge rate).
