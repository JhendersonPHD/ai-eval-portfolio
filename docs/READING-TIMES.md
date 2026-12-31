# Case-Study Reading Times

Word counts and read times for every case-study page in the showcase,
computed from the published HTML — not from draft notes. Regenerate
with `python3 scripts/build_reading_times.py`; `--check` fails when
this file is stale.

## Method

- **Badge rate:** 238 wpm — Brysbaert & Duñabeitia 2019 meta-analysis (190 studies, 18,573 participants): 238 wpm adult silent non-fiction rate.
- **Prose words:** visible words in `<main>`/`<article>` plus un-nested
  prose. Chrome (header/nav/footer/aside) and code are counted
  separately and never charged as prose.
- **Bands:** scan 200 wpm (prose only); avg 238 wpm (prose only);
  technical 175 wpm (prose + half of code tokens). Minutes round
  half-up; the badge is the avg band, minimum 1 min.
- **Corpus:** `site/case-studies/*.html` plus `site/*.html` pages
  carrying the case-study chrome. Counting reuses
  `scripts/check_case_study_word_budget.py` (W252).

## Reading-time table

| Page | Prose words | Code words | Chrome words | Scan (200 wpm) | Avg (238 wpm) | Technical (175 wpm) | Badge |
|---|---|---|---|---|---|---|---|
| `case-studies/qwen4-3toad-mtp-cache-agent914.html` | 3233 | 634 | 60 | 16 min | 14 min | 20 min | 14 min read |
| `case-studies/streaming-voice-vision-taint-a11y-verification.html` | 2083 | 575 | 141 | 10 min | 9 min | 14 min | 9 min read |
| `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | 2198 | 525 | 140 | 11 min | 9 min | 14 min | 9 min read |
| `case-studies/rdna4-moe-speculative-inference-failover.html` | 1994 | 491 | 163 | 10 min | 8 min | 13 min | 8 min read |
| `case-studies/unified-kv-vulkan-inference-recovery.html` | 1767 | 293 | 134 | 9 min | 7 min | 11 min | 7 min read |
| `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | 1461 | 197 | 58 | 7 min | 6 min | 9 min | 6 min read |
| `otel-genai-trace-silent-zombie.html` | 1432 | 120 | 22 | 7 min | 6 min | 9 min | 6 min read |
| `live-3toad-moe-kv-slo.html` | 1128 | 59 | 22 | 6 min | 5 min | 7 min | 5 min read |
| `pass-at-k-confidence-bands.html` | 763 | 54 | 22 | 4 min | 3 min | 5 min | 3 min read |
| `tradeoff-calculator.html` | 608 | 36 | 10 | 3 min | 3 min | 4 min | 3 min read |
| `adversarial-guardrail-rag-eval.html` | 435 | 36 | 22 | 2 min | 2 min | 3 min | 2 min read |
| `citation-entailment-pareto.html` | 368 | 14 | 22 | 2 min | 2 min | 2 min | 2 min read |
| `coding-rl-verifiable-rewards-eval.html` | 490 | 24 | 22 | 2 min | 2 min | 3 min | 2 min read |
| `eval-drift-judge-bias-explorer.html` | 499 | 20 | 10 | 2 min | 2 min | 3 min | 2 min read |
| `test-time-compute-memory-eval.html` | 367 | 44 | 22 | 2 min | 2 min | 2 min | 2 min read |
| `adversarial-prompt-multimodal-injection-guardrail-precision-recall.html` | 356 | 15 | 22 | 2 min | 1 min | 2 min | 1 min read |
| `jepa-world-model-latent-prediction-eval.html` | 348 | 40 | 22 | 2 min | 1 min | 2 min | 1 min read |
| `test-time-compute-verifier-eval.html` | 350 | 35 | 22 | 2 min | 1 min | 2 min | 1 min read |

Corpus: 18 case-study pages. Badge = avg band, minimum 1 min.
