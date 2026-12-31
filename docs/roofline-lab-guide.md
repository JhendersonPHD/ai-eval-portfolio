# User Guide: LLM Serving Roofline Lab

**What it is:** an interactive, offline model of LLM serving speed —
`site/llm-serving-roofline-lab.html`, backed by
`tools/llm_serving_roofline.py` (schema
`l3-portfolio/llm-serving-roofline/v1`). It answers one question before
you buy or tune hardware: *is this workload limited by compute or by
memory bandwidth, and what changes when concurrency rises?*

**Honest label first:** outputs are analytical estimates from stated
hardware ceilings (peak TFLOPS, memory bandwidth, VRAM), not live
measurements. Use it to compare envelopes and find the knee; measure
your real stack to confirm.

## The two ideas you need

### 1. Arithmetic intensity

Arithmetic intensity (AI) is work per byte moved:

```
AI = FLOPs performed / bytes read from memory
```

Decode is mostly *reading weights* to produce one token at a time, so
its AI is low. Prefill (processing a prompt) does many FLOPs per byte,
so its AI is high. The lab computes decode AI from the active model
size, KV bytes per token, and concurrency at the point you select.

### 2. The ridge point (roofline knee)

The ridge point is the AI at which compute and bandwidth balance:

```
ridge point = peak TFLOPS / memory bandwidth   (FLOP/byte)
```

- **AI < ridge → MEMORY_BOUND.** The GPU waits on memory. More
  concurrency helps (more work per weight read), until the ridge.
- **AI ≥ ridge → COMPUTE_BOUND.** The GPU is the limit. More
  concurrency stops helping throughput; it only adds queueing.

The lab labels every point `MEMORY_BOUND` or `COMPUTE_BOUND` from this
comparison. The ridge is a property of the *hardware*, not the model —
which is why presets differ wildly:

| Preset | Bandwidth | Peak | VRAM | Ridge point |
|---|---|---|---|---|
| `r9700_dflash2` (R9700 + DFlash-2) | 640 GB/s | 192 TFLOPS | 32 GiB | 300.0 FLOP/B |
| `nvfp4_workstation` (Blackwell, NVFP4) | 1,792 GB/s | 838 TFLOPS | 32 GiB | 467.6 FLOP/B |
| `dgx_spark_nvfp4` (unified 128 GB) | 273 GB/s | 500 TFLOPS | 128 GiB | 1,831.5 FLOP/B |
| `dgx_b200_nvfp4` (HBM3e server) | 8,000 GB/s | 4,480 TFLOPS | 180 GiB | 560.0 FLOP/B |

The DGX Spark-class preset has the *highest* ridge despite modest
bandwidth — huge compute, slow unified memory — so most decode stays
memory-bound there. The B200's 8 TB/s HBM3e pulls the ridge down.

## Visitor walkthrough

1. **Pick a preset** (top control). Start with `r9700_dflash2` — the
   workstation case most visitors can relate to.
2. **Set concurrency** (1–32 streams). Watch the regime label: at
   concurrency 1 decode is almost always memory-bound; as streams
   rise, AI rises and the point may cross the ridge into
   `COMPUTE_BOUND`. That crossing is the useful number: it is the
   concurrency where adding streams stops buying throughput.
3. **Raise context length.** KV-cache footprint (GiB) grows with
   context × concurrency. When VRAM headroom goes negative, the model
   host-swaps / evicts KV and throughput throttles visibly — the lab
   shows this instead of hiding it.
4. **Raise prefix-cache hit rate** (0–98%). Prefill is skipped for
   cached prefixes, so time-to-first-token (TTFT, ms) falls. This is
   the cheapest TTFT lever when prompts share a long system prompt.
5. **Read the sweep, not one point.** The concurrency sweep
   (1, 2, 4, 6, 8, 12, 16, 24, 32) shows aggregate vs per-stream
   tok/s. Aggregate rising while per-stream falls is normal batching
   behaviour, not a bug — the bottleneck has shifted from bandwidth
   to compute, and then to queueing.

## Reading bottleneck shifts

| Symptom in the lab | Meaning | Lever |
|---|---|---|
| `MEMORY_BOUND`, aggregate tok/s rises with concurrency | Weights are being re-read per stream | Add concurrency; quantize weights (NVFP4/FP8) to cut bytes |
| Crossed into `COMPUTE_BOUND`, aggregate flat | Compute ceiling reached | Fewer streams per GPU; faster tensor cores; speculative decoding (DFlash-2 boost tapers as concurrency rises) |
| KV footprint > VRAM headroom | Host-swap / KV eviction | Shorter context, lower concurrency, paged FP8 KV |
| TTFT high, hit rate low | Prefill dominates first token | Raise prefix-cache hit rate; chunked prefill |
| Per-stream tok/s falls but aggregate rises | Normal batching tradeoff | Decide by SLO: aggregate for cost, per-stream for latency |

## Reproduce it from the CLI

```bash
# Default point: r9700_dflash2, 32k context, concurrency 4, 85% prefix hit
python3 tools/llm_serving_roofline.py --format markdown

# Compare the same workload on the B200-class server
python3 tools/llm_serving_roofline.py --preset dgx_b200_nvfp4 --concurrency 32 --format json

# Tests (6 passed, 2026-12-31)
python3 -m pytest tests/test_llm_serving_roofline.py -q
```

## Limits, stated plainly

- Ceilings are nominal (peak TFLOPS, headline bandwidth); real
  efficiency factors (`decode_efficiency`, `prefill_efficiency`) are
  per-preset assumptions, not measurements.
- No thermal, power, or interconnect modelling.
- Speculative-decoding boost is a smooth taper model, not a measured
  acceptance-rate curve.
- Treat the ridge crossing as a planning estimate, then verify with a
  real benchmark on the target hardware.
