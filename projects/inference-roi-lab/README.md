# Inference ROI Lab

Token-cost and KV-cache ROI calculator for LLM serving. Compares **prompt
caching**, **batching** and **weight quantization** tradeoffs for one model +
one workload + one price sheet, and exports a self-contained interactive HTML
report (dark theme, hover tooltips, sortable views — no CDN, no network).

Stdlib only. Deterministic: same inputs → byte-identical HTML.

## Run

```bash
cd l3-portfolio/ai-eval-portfolio/projects/inference-roi-lab
python3 -m inference_roi --out out/inference_roi.html --json-out out/metrics.json
python3 -m pytest tests/ -q          # 46 tests, hand-computed anchors
```

Default suite: 7B-class GQA model (32 layers, 8 KV heads, head_dim 128) on a
24 GB card, 1M requests/month at 2k prompt + 500 output tokens, $3/$15 per
Mtok, cache-hit discount 0.1x. Seven scenarios: baseline, prompt-cache-50,
prompt-cache-90, batch-4, weights-int8, weights-int4, combined.

## Formulas (pinned by tests)

- **KV bytes/token** = `2 * n_layers * n_kv_heads * head_dim * kv_bytes`
  (the 2 covers K and V). Anchor: `2*32*8*128*2 = 131,072 B` = 128 KiB/token;
  a 4k-token sequence costs 512 MiB.
- **KV budget** = `vram_total - n_params*weight_bytes - activation_margin`.
  **Max concurrent** = `floor(budget / bytes_per_seq)`. Anchor: 24 GiB card,
  fp16 7B weights → 17 concurrent 4k sequences; int8 weights → 30; int4 → 37.
  Quantization doesn't shrink the KV cache; it frees VRAM for it.
- **Monthly cost** =
  `reqs * prompt * ((1-hit) + hit*cache_mult)/1e6 * $in + reqs * out/1e6 * $out`,
  times `batch_mult`. Anchor: baseline `$0.0135`/req; 50% cache hit →
  `$0.0108` (20% savings); batch-4 at 0.5x → `$0.00675`.
- **Break-even hit rate** (exact, savings are linear in hit rate):
  `h* = target_savings * baseline_total / ((1-cache_mult) * input_spend)`.
  Anchor: 20% total savings needs exactly a 50% hit rate.
- **p50 latency** (heuristic) =
  `(prompt/prefill_tps + output/decode_tps) * (1 + (batch-1)*queue_factor)`.
  Batching halves cost but adds queueing latency (1.3x at batch 4, factor 0.1).
- **Effective cost** = `cost_per_request / (1 - quality_penalty)`; int4 carries
  a documented 2% penalty, int8/fp16 zero.

The latency/queue/quality constants are documented serving heuristics, not
physics — change them in `PriceSheet`/`QUALITY_PENALTY` and the tests will
tell you which anchors moved.

## Layout

```
inference_roi/
  model.py        ModelSpec, PriceSheet, QUANT_LEVELS, QUALITY_PENALTY
  kv_cache.py     KV sizing + concurrency headroom
  cost.py         Workload, cost/latency/savings/break-even math
  scenarios.py    the 7-scenario comparison suite
  html_report.py  self-contained interactive HTML export
  cli.py          python3 -m inference_roi
tests/            test_core.py (anchors), test_html.py, test_cli.py
out/              committed deterministic default output (HTML + metrics.json)
```

## Sources (search_hub web, 2026-12-21, 0 paid credits)

Prompt-caching economics (0.1x cached-input pricing, 41–90% savings claims):
- https://llm-track.com/blog/prompt-caching-reduce-llm-cost
- https://artificialanalysis.ai/models/caching
- https://compresr.ai/blog/prompt-caching-cost-savings-cut-llm-costs
- https://octomind.run/blog/prompt-caching-explained

KV-cache sizing and batching throughput:
- https://blog.prompt20.com/posts/kv-cache/
- https://fanout.sh/blog/kv-cache-formula-llm-inference-memory
- https://enzu.com/kv-cache-memory.php
- https://arxiv.org/html/2412.05693v3 (Batch-Max batching)
- https://intuitionlabs.ai/articles/llm-api-pricing-cost-per-task-comparison
