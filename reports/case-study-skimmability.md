# Case-study skimmability (W180)

Schema `l3-portfolio/case-study-skimmability/v1` — files=33 findings=47 advisories=0 by_law={"P1": 3, "V1": 44}

Thresholds: max_paragraph_words=120 words_per_heading=250 max_gap_words=300

| file | words | paras | longest | headings | w/heading | visuals | worst gap | findings |
|---|---|---|---|---|---|---|---|---|
| case-study-24-fishstream-ttfa-wcag.md | 609 | 7 | 61 | 9 | 60.9 | 4 | 268 | 0 |
| case-study-25-qwen4-3toad-mtp-cache-agent914.md | 1868 | 36 | 73 | 21 | 82.6 | 14 | 476 | 1 |
| case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md | 938 | 6 | 73 | 8 | 109.2 | 1 | 563 | 2 |
| case-study-27-jepa-world-model-latent-prediction-eval.md | 1049 | 11 | 60 | 13 | 74.8 | 8 | 384 | 1 |
| case-study-28-test-time-compute-verifier-eval.md | 1234 | 11 | 59 | 13 | 88.8 | 8 | 418 | 2 |
| case-study-29-jepa-vs-llm-eval-translation-matrix.md | 911 | 10 | 82 | 9 | 95.6 | 3 | 324 | 1 |
| case-study-30-coding-rl-verifiable-rewards-eval.md | 1901 | 38 | 107 | 13 | 140.3 | 12 | 485 | 3 |
| case-study-31-live-3toad-moe-kv-slo.md | 1424 | 17 | 96 | 13 | 102.1 | 12 | 327 | 1 |
| case-study-32-otel-genai-trace-silent-zombie.md | 1290 | 18 | 121 | 12 | 100.3 | 12 | 268 | 1 |
| case-study-33-guardrail-injection-precision-recall.md | 974 | 18 | 78 | 12 | 76.9 | 6 | 421 | 2 |
| case-study-34-citation-entailment-pareto.md | 1114 | 19 | 131 | 12 | 88.2 | 6 | 402 | 3 |
| case-study-35-adversarial-guardrail-rag-eval.md | 839 | 4 | 56 | 12 | 63.5 | 5 | 304 | 1 |
| case-study-36-test-time-compute-memory-eval.md | 962 | 5 | 58 | 13 | 67.4 | 8 | 611 | 1 |
| coordinate-ruler-perceptual-gate.md | 988 | 6 | 61 | 11 | 82.0 | 5 | 593 | 1 |
| decoy-roster-identity-gate.md | 1430 | 20 | 62 | 20 | 64.0 | 12 | 405 | 2 |
| eval-benchmark-reproducibility.md | 1659 | 40 | 97 | 19 | 83.6 | 2 | 747 | 2 |
| eval-pipeline-production.md | 4677 | 94 | 122 | 25 | 181.9 | 11 | 2198 | 5 |
| golden-set-construction.md | 1671 | 42 | 98 | 20 | 77.4 | 8 | 590 | 2 |
| judge-inter-run-consistency.md | 1354 | 26 | 101 | 11 | 116.5 | 6 | 543 | 2 |
| judge-prompt-variant-comparison.md | 853 | 16 | 99 | 11 | 70.6 | 6 | 329 | 1 |
| judge-prompt-variant-matrix.md | 2596 | 49 | 80 | 20 | 122.3 | 13 | 776 | 2 |
| lora-eval-on-domain-corpus.md | 1403 | 42 | 82 | 19 | 69.8 | 4 | 665 | 1 |
| memory-split-brain-and-fact-drift-gate.md | 318 | 4 | 25 | 8 | 33.5 | 5 | 169 | 0 |
| meta-mcp-tool-discovery-firewall.md | 807 | 7 | 56 | 14 | 51.9 | 5 | 435 | 1 |
| multi-agent-falsification-gates.md | 719 | 8 | 42 | 13 | 48.8 | 5 | 392 | 1 |
| multi-provider-quota-routing.md | 1512 | 34 | 101 | 12 | 118.9 | 10 | 451 | 2 |
| multimodal-judge-comparison.md | 1258 | 17 | 58 | 20 | 59.2 | 9 | 434 | 1 |
| multimodal-reference-purity-and-node-parity-gate.md | 349 | 4 | 26 | 8 | 37.1 | 5 | 198 | 0 |
| multimodal-temporal-qa-calibration.md | 795 | 6 | 25 | 14 | 49.8 | 5 | 418 | 1 |
| safety-eval-pipeline.md | 1664 | 53 | 67 | 18 | 88.6 | 3 | 780 | 2 |
| silent-gateway-quota-rot-and-canary-failover.md | 318 | 4 | 26 | 8 | 33.2 | 5 | 166 | 0 |
| test-suite-production-ledger-pollution-gate.md | 326 | 4 | 27 | 8 | 34.4 | 5 | 187 | 0 |
| vlm-computer-use-grounding.md | 1251 | 32 | 74 | 10 | 117.6 | 8 | 374 | 2 |

## Findings

- `V1` case-study-25-qwen4-3toad-mtp-cache-agent914.md:249 — 476 — 476 prose words trailing run
- `V1` case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md:3 — 311 — 311 prose words before line 26
- `V1` case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md:37 — 563 — 563 prose words trailing run
- `V1` case-study-27-jepa-world-model-latent-prediction-eval.md:3 — 384 — 384 prose words before line 31
- `V1` case-study-28-test-time-compute-verifier-eval.md:3 — 418 — 418 prose words before line 31
- `V1` case-study-28-test-time-compute-verifier-eval.md:118 — 345 — 345 prose words before line 145
- `V1` case-study-29-jepa-vs-llm-eval-translation-matrix.md:32 — 324 — 324 prose words before line 56
- `V1` case-study-30-coding-rl-verifiable-rewards-eval.md:3 — 425 — 425 prose words before line 33
- `V1` case-study-30-coding-rl-verifiable-rewards-eval.md:42 — 365 — 365 prose words before line 70
- `V1` case-study-30-coding-rl-verifiable-rewards-eval.md:208 — 485 — 485 prose words before line 245
- `V1` case-study-31-live-3toad-moe-kv-slo.md:138 — 327 — 327 prose words before line 163
- `P1` case-study-32-otel-genai-trace-silent-zombie.md:15 — 121 — The LangChain AI Observability & Evals profile reads as five
- `V1` case-study-33-guardrail-injection-precision-recall.md:3 — 421 — 421 prose words before line 38
- `V1` case-study-33-guardrail-injection-precision-recall.md:83 — 338 — 338 prose words before line 121
- `P1` case-study-34-citation-entailment-pareto.md:93 — 131 — Depth two through four are **dead budget**. The leak census 
- `V1` case-study-34-citation-entailment-pareto.md:3 — 402 — 402 prose words before line 40
- `V1` case-study-34-citation-entailment-pareto.md:111 — 316 — 316 prose words before line 144
- `V1` case-study-35-adversarial-guardrail-rag-eval.md:3 — 304 — 304 prose words before line 23
- `V1` case-study-36-test-time-compute-memory-eval.md:3 — 611 — 611 prose words before line 39
- `V1` coordinate-ruler-perceptual-gate.md:56 — 593 — 593 prose words before line 96
- `V1` decoy-roster-identity-gate.md:3 — 405 — 405 prose words before line 37
- `V1` decoy-roster-identity-gate.md:170 — 375 — 375 prose words before line 186
- `V1` eval-benchmark-reproducibility.md:3 — 747 — 747 prose words before line 133
- `V1` eval-benchmark-reproducibility.md:170 — 718 — 718 prose words trailing run
- `P1` eval-pipeline-production.md:512 — 122 — This is **one pipeline, one judge, one dataset, 44 judged it
- `V1` eval-pipeline-production.md:3 — 709 — 709 prose words before line 98
- `V1` eval-pipeline-production.md:107 — 347 — 347 prose words before line 162
- `V1` eval-pipeline-production.md:383 — 377 — 377 prose words before line 426
- `V1` eval-pipeline-production.md:432 — 2198 — 2198 prose words before line 705
- `V1` golden-set-construction.md:3 — 322 — 322 prose words before line 57
- `V1` golden-set-construction.md:178 — 590 — 590 prose words before line 255
- `V1` judge-inter-run-consistency.md:3 — 329 — 329 prose words before line 50
- `V1` judge-inter-run-consistency.md:138 — 543 — 543 prose words before line 196
- `V1` judge-prompt-variant-comparison.md:116 — 329 — 329 prose words before line 149
- `V1` judge-prompt-variant-matrix.md:3 — 386 — 386 prose words before line 53
- `V1` judge-prompt-variant-matrix.md:277 — 776 — 776 prose words before line 356
- `V1` lora-eval-on-domain-corpus.md:156 — 665 — 665 prose words trailing run
- `V1` meta-mcp-tool-discovery-firewall.md:3 — 435 — 435 prose words before line 51
- `V1` multi-agent-falsification-gates.md:3 — 392 — 392 prose words before line 49
- `V1` multi-provider-quota-routing.md:3 — 443 — 443 prose words before line 70
- `V1` multi-provider-quota-routing.md:204 — 451 — 451 prose words before line 268
- `V1` multimodal-judge-comparison.md:192 — 434 — 434 prose words before line 232
- `V1` multimodal-temporal-qa-calibration.md:3 — 418 — 418 prose words before line 47
- `V1` safety-eval-pipeline.md:3 — 780 — 780 prose words before line 134
- `V1` safety-eval-pipeline.md:200 — 644 — 644 prose words trailing run
- `V1` vlm-computer-use-grounding.md:3 — 374 — 374 prose words before line 61
- `V1` vlm-computer-use-grounding.md:175 — 315 — 315 prose words before line 220

