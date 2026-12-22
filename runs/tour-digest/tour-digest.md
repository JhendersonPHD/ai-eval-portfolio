# 60-Second Portfolio Tour — Recruiter Digest

> Every claim ships with a harness, a number, and a reproducible check — 14 stops, 30 seconds each.

**How to use this sheet:** each stop is a 30-second explainer video. Play the video, open its Deep Dive, then quote ONE proof metric. 14 stops = 420s of video; pick the 3-4 that match the role you are hiring for.

## Stop 1 — AI Systems You Can Measure, Audit & Trust (30s)

The whole portfolio in 30 seconds: every claim ships with a harness, a number, and a reproducible check.

- ▶ Watch (30s): [../../site/media/videos/hero-project-overview-30s.mp4](../../site/media/videos/hero-project-overview-30s.mp4)
- 📊 Deep dive: [../../site/proof-matrix.html](../../site/proof-matrix.html)
- Proof metrics:
  - **Message ledger** — 389,669 msgs across 36 studies (14/14 harnesses)
  - **Harness checks** — 498 checks
  - **Fleet throughput / latency** — 1,234.9 tok/s aggregate · 275 ms TTFA

## Stop 2 — Stopping AI Agents From Clicking the Wrong Button (30s)

Why computer-use agents stop misclicking: coordinate-ruler grounding plus a perceptual gate that rejects ambient noise.

- ▶ Watch (30s): [../../site/media/videos/cs16-cua-grounding-30s.mp4](../../site/media/videos/cs16-cua-grounding-30s.mp4)
- 📊 Deep dive: [../../site/coordinate-ruler-perceptual-gate.html](../../site/coordinate-ruler-perceptual-gate.html)
- Proof metrics:
  - **Click hit rate** — 44.2% -> 98.3% (coordinate ruler + Set-of-Marks)
  - **Compact targets (<=28px)** — 16.7% -> 96.7%, median error 23.6 -> 2.3 px
  - **Ambient-noise false accepts** — 100% -> 0% (perceptual gate)

## Stop 3 — Reproducing Public Benchmarks — Honestly (30s)

Reproducing public benchmarks honestly — confidence intervals, not point estimates, with the contamination audit included.

- ▶ Watch (30s): [../../site/media/videos/eval-benchmark-reproducibility-30s.mp4](../../site/media/videos/eval-benchmark-reproducibility-30s.mp4)
- 📊 Deep dive: [../../site/eval-benchmark-reproducibility.html](../../site/eval-benchmark-reproducibility.html)
- Proof metrics:
  - **Honest reporting** — 95% Wilson CI on every 100-sample subset
  - **Contamination audit** — 2/164 HumanEval-X problems excluded (>50% token overlap, ~3-pt inflation)

## Stop 4 — Auditing a Production Gate Against Negatives (30s)

Auditing a production identity gate against the negative class nobody had built — a 100% false-accept rate, found and fixed.

- ▶ Watch (30s): [../../site/media/videos/eval-pipeline-production-30s.mp4](../../site/media/videos/eval-pipeline-production-30s.mp4)
- 📊 Deep dive: [../../site/eval-pipeline-production.html](../../site/eval-pipeline-production.html)
- Proof metrics:
  - **Positive class** — 646/646 accept decisions
  - **False-accept rate** — 100% (20/20) -> 0% after the leading-prompt fix
  - **Fix cost, disclosed** — true accepts 23/23 -> 20/23 (strict JSON) / 17/23 (one-line)

## Stop 5 — Does a LoRA Adapter Actually Specialize? (30s)

Did the LoRA adapter truly specialize on the domain corpus, or just memorize it? The harness tells you which.

- ▶ Watch (30s): [../../site/media/videos/lora-eval-on-domain-corpus-30s.mp4](../../site/media/videos/lora-eval-on-domain-corpus-30s.mp4)
- 📊 Deep dive: [../../site/lora-eval-on-domain-corpus.html](../../site/lora-eval-on-domain-corpus.html)
- Proof metrics:
  - **Top-1, 100-class labels** — vs 1% random baseline and ~80-88% published SOTA
  - **pass@1, 164 held-out problems** — vs ~50-75% SOTA for ~7B-class bases
  - **Contamination** — 2/164 problems excluded before scoring

## Stop 6 — Scaling Test-Time Compute on a Live Model (30s)

Scaling test-time compute against a memory wall: stochastic decoding beats greedy on both accuracy and tokens-per-correct.

- ▶ Watch (30s): [../../site/media/videos/test-time-compute-memory-eval-30s.mp4](../../site/media/videos/test-time-compute-memory-eval-30s.mp4)
- 📊 Deep dive: [../../site/test-time-compute-memory-eval.html](../../site/test-time-compute-memory-eval.html)
- Proof metrics:
  - **Stochastic vs greedy** — 47.9% pass@1 (1,883 tok/correct) vs 38.9% (2,268) = +9.0 pp at -17.0% tok/correct
  - **Pareto dominance** — verifier_bon@2 61.1% beats majority@2 at k=2 and k=4

## Stop 7 — Best-of-N, Voting & Verifier Economics (30s)

Best-of-N, voting, and verifier economics: at N=64 the verifier rerank captures 72% of the oracle headroom while voting stalls.

- ▶ Watch (30s): [../../site/media/videos/test-time-compute-verifier-eval-30s.mp4](../../site/media/videos/test-time-compute-verifier-eval-30s.mp4)
- 📊 Deep dive: [../../site/test-time-compute-verifier-eval.html](../../site/test-time-compute-verifier-eval.html)
- Proof metrics:
  - **Verifier rerank at N=64** — 84.17% vs 43.83% pass@1 (+40.34 pp)
  - **Oracle headroom captured** — 72.0%
  - **Majority-vote self-consistency** — 52.00% (+8.17 pp) — dominated at every budget

## Stop 8 — Catching Injections Without Blocking Innocence (30s)

Catching multimodal prompt injections without blocking innocence: precision/recall on hard negatives and benign controls.

- ▶ Watch (30s): [../../site/media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.mp4](../../site/media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.mp4)
- 📊 Deep dive: [../../site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html](../../site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html)
- Proof metrics:
  - **Hard-negative detection** — 91.7% (11/12)
  - **Benign controls** — 45.8% of all benign controls flagged at the guardrail threshold
  - **Tier comparison** — T1: recall 1.0 at 91.7% hard-negative FPR vs T2/T3 at 1.0 / 0%

## Stop 9 — 8× the Context at Zero Extra VRAM (30s)

8x per-slot context on a 32 GiB Vulkan pool at zero extra VRAM, with a deterministic swap-wedge auto-recovery watchdog.

- ▶ Watch (30s): [../../site/media/videos/unified-kv-vulkan-inference-recovery-30s.mp4](../../site/media/videos/unified-kv-vulkan-inference-recovery-30s.mp4)
- 📊 Deep dive: [../../site/case-studies/unified-kv-vulkan-inference-recovery.html](../../site/case-studies/unified-kv-vulkan-inference-recovery.html)
- Proof metrics:
  - **Per-slot context** — 24,576 -> 196,608 tokens (8x, 8 parallel slots)
  - **Decode speed** — 40.78 tok/s
  - **Extra VRAM** — +0.00 GiB (18.69 GiB constant)

## Stop 10 — Three 32 GB Nodes, Zero Evictions (30s)

Three 32 GB RDNA4 nodes, zero queue evictions: NVMe-pinned embeddings plus speculative decoding inside a 970 MiB RAM ceiling.

- ▶ Watch (30s): [../../site/media/videos/rdna4-moe-speculative-inference-failover-30s.mp4](../../site/media/videos/rdna4-moe-speculative-inference-failover-30s.mp4)
- 📊 Deep dive: [../../site/case-studies/rdna4-moe-speculative-inference-failover.html](../../site/case-studies/rdna4-moe-speculative-inference-failover.html)
- Proof metrics:
  - **Peak 1-stream decode** — 370.6 tok/s at 80.8% acceptance
  - **Fleet aggregate** — 1,234.9 tok/s (4-stream E2E)
  - **Host RAM discipline** — 970 MiB pinned inside a 15 GiB ceiling, >= 11.76 GiB free

## Stop 11 — Zero Black Frames Between Clips (30s)

Zero black frames between avatar clips: motion-graph transitions and a dual-buffer player that never remounts the DOM.

- ▶ Watch (30s): [../../site/media/videos/zero-flicker-viseme-motion-graph-avatar-30s.mp4](../../site/media/videos/zero-flicker-viseme-motion-graph-avatar-30s.mp4)
- 📊 Deep dive: [../../site/case-studies/zero-flicker-viseme-motion-graph-avatar.html](../../site/case-studies/zero-flicker-viseme-motion-graph-avatar.html)
- Proof metrics:
  - **Compositor artifacts** — 0 DOM remounts, 0 black frames (was 30-180 ms black frames)
  - **Neutral-pose return** — < 50 ms on TTS audio stop
  - **Transition latency** — 2,443.3 -> 45.2 ms (-98.1%)

## Stop 12 — First Audio in 275 ms, 184 → 0 Violations (30s)

First audio in 275 ms and 184 -> 0 a11y violations: chunked streaming TTS with a hardened multimodal taint guard.

- ▶ Watch (30s): [../../site/media/videos/streaming-voice-vision-taint-a11y-verification-30s.mp4](../../site/media/videos/streaming-voice-vision-taint-a11y-verification-30s.mp4)
- 📊 Deep dive: [../../site/case-studies/streaming-voice-vision-taint-a11y-verification.html](../../site/case-studies/streaming-voice-vision-taint-a11y-verification.html)
- Proof metrics:
  - **Voice TTFA** — 2.1-17 s blobs -> 275-872 ms chunked HTTP (22 chunks)
  - **A11y violations** — 184 -> 0 across 353 routes / 706 sweeps
  - **Taint guard** — 9/9 expanded attack blocks at 0.0% clean FP across 39 calls

## Stop 13 — The Grader That Leaked Its Own Answer Key (30s)

The grader that leaked its own answer key — oracle-audited MTP speculative decoding on a 3-node local pool.

- ▶ Watch (30s): [../../site/media/videos/qwen4-3toad-mtp-cache-agent914-30s.mp4](../../site/media/videos/qwen4-3toad-mtp-cache-agent914-30s.mp4)
- 📊 Deep dive: [../../site/case-studies/qwen4-3toad-mtp-cache-agent914.html](../../site/case-studies/qwen4-3toad-mtp-cache-agent914.html)
- Proof metrics:
  - **MTP live acceptance** — 43.61%
  - **Prefix-cache hits** — 93.04%
  - **Regression gate** — oracle-audited 3-node computer-use gate

## Stop 14 — 2,667 ms of Speech-to-Text Down to 144 ms (30s)

2,667 ms of speech-to-text down to 144 ms: FP32-normalized CUDA STT isolated from a 37 FPS GPU avatar pipeline.

- ▶ Watch (30s): [../../site/media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.mp4](../../site/media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.mp4)
- 📊 Deep dive: [../../site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html](../../site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html)
- Proof metrics:
  - **CUDA STT latency** — 2,667.1 -> 144.0 ms direct (11x-16.7x speedup)
  - **Avatar synthesis** — 37.05 FPS steady, 647.7 ms steady chunk, 5.023 GiB VRAM
  - **Fleet** — 26-slot quota-isolated orchestration, zero background burn

## Proof ledger (manifest-derived, never typed)

- Videos: 14 x 30s = 420s total tour time
- Deep dives linked: 14 (every one resolves under site/)
- Proof metrics cited: 40
- Air-gap: 0 glassthorn / adult / nsfw tokens

_Generated by `scripts/tour_digest.py` (SCHEMA l3-portfolio/tour-digest/v1) from `site/media/videos/manifest.json`._
