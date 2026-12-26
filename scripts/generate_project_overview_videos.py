#!/usr/bin/env python3
"""30-second project overview video pipeline (ComfyUI MiniMax H3 + HyperFrames/FFmpeg).

Generates web-optimized 30.0s 1280x720 H.264 (+faststart) explainer videos and
WebP posters under `site/media/videos/`:
  1. hero-project-overview-30s.mp4 (+ .webp)
  2. cs16-cua-grounding-30s.mp4 (+ .webp)

Safety rules enforced in code:
  - Reads ComfyUI host strictly from --comfy-host / COMFY_HOST env var.
  - Enforces an explicit allowlist from COMFY_ALLOWED_HOSTS (no hardcoded hostnames).
  - Supports COMFY_DENY_TOKENS to block forbidden render nodes.
  - Always checks `/queue` first and refuses to submit if a host is busy.
  - Clean futuristic tech/data/evaluation visuals only.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portfolio_archetype_registry as ARCH_REG  # noqa: E402
import portfolio_archetype_templates as ARCH_TPL  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OUT_DIR = REPO / "site" / "media" / "videos"
ALLOWED_COMFY_HOSTS = tuple(
    h.strip().lower() for h in os.environ.get("COMFY_ALLOWED_HOSTS", "").split(",") if h.strip()
)
FORBIDDEN_HOST_TOKENS = tuple(
    t.strip().lower() for t in os.environ.get("COMFY_DENY_TOKENS", "").split(",") if t.strip()
)

VIDEOS_SPEC: List[Dict[str, object]] = [
    {
        "slug": "hero-project-overview-30s",
        "deep_dive": "proof-matrix.html",
        "eyebrow": "JONATHON HENDERSON, PHD · AI EVALUATION PORTFOLIO",
        "title": "AI Systems You Can Measure, Audit & Trust",
        "subtitle": "36 case studies · 14 byte-exact harnesses · 0 client API keys",
        "scenes": [
            {
                "kicker": "01 · THE PROBLEM",
                "headline": "AI fails silently long before it crashes.",
                "body": "Slow replies, wrong clicks, poisoned screenshots, and wasted API quotas look green until you measure them.",
                "stat": "36",
                "stat_label": "Documented production case studies",
                "accent": "#f7b955",
                "bars": [("Silent bugs", 88), ("Wasted quota", 74), ("Latency lag", 92)],
            },
            {
                "kicker": "02 · SPEED & COST",
                "headline": "Up to 19.5× faster. Zero wasted quota.",
                "body": "Streaming voice starts in 275 ms. CUDA Whisper drops 2.7 s → 144 ms. Smart routing saves 18 → 0 burned rungs.",
                "stat": "19.5×",
                "stat_label": "Faster time-to-first-audio (CS 24)",
                "accent": "#3ee0a8",
                "bars": [("Voice TTFA", 94), ("STT speed", 92), ("Quota saved", 100)],
            },
            {
                "kicker": "03 · SAFETY & ACCURACY",
                "headline": "Every action verified. Every attack caught.",
                "body": "98.3% button-click accuracy (CS 16), 100% prompt-injection recall (CS 10/24/33), and 184 → 0 accessibility defects.",
                "stat": "98.3%",
                "stat_label": "Computer-use click accuracy (CS 16)",
                "accent": "#3ad6f2",
                "bars": [("Click accuracy", 98), ("Attack recall", 100), ("A11y clean", 100)],
            },
            {
                "kicker": "04 · PROOF YOU CAN RE-RUN",
                "headline": "PhD rigor. Real artifacts. Zero fluff.",
                "body": "14 byte-exact offline harnesses, 400+ automated checks, and interactive sandboxes at jonathonhendersonphd.com.",
                "stat": "14 / 14",
                "stat_label": "Harnesses reproduce byte-for-byte",
                "accent": "#3ee0a8",
                "bars": [("Reproducible", 100), ("Offline checks", 100), ("Client keys", 0)],
            },
        ],
    },
    {
        "slug": "cs16-cua-grounding-30s",
        "eyebrow": "FLAGSHIP CASE STUDY 16 · COMPUTER-USE GROUNDING",
        "deep_dive": "coordinate-ruler-perceptual-gate.html",
        "title": "Stopping AI Agents From Clicking the Wrong Button",
        "subtitle": "0–1000 Coordinate Ruler + Set-of-Marks + ROI Perceptual Gate",
        "scenes": [
            {
                "kicker": "01 · WHY AI MISSES",
                "headline": "Raw vision models guess pixels — and miss small icons.",
                "body": "On a 1920×1080 screen, 23.6 px median drift misses checkboxes, toolbar icons, and compact buttons silently.",
                "stat": "44.2%",
                "stat_label": "Raw model click accuracy (n=120)",
                "accent": "#f7b955",
                "bars": [("Large buttons", 72), ("Overall hits", 44), ("Tiny ≤28px", 17)],
            },
            {
                "kicker": "02 · THE FIX",
                "headline": "Add a numbered ruler & labeled markers.",
                "body": "Overlay a normalized 0–1000 coordinate grid plus Set-of-Marks IDs so the model and grader share exact geometry.",
                "stat": "2.3 px",
                "stat_label": "Median click error (10.3× tighter)",
                "accent": "#3ad6f2",
                "bars": [("Raw error", 100), ("Ruler only", 44), ("Ruler + SoM", 10)],
            },
            {
                "kicker": "03 · CHECKING THE CLICK",
                "headline": "Full-screen diffs get fooled by blinking banners.",
                "body": "A zoomed [120, 90] px Region-of-Interest gate verifies the actual button changed — ignoring unrelated animations.",
                "stat": "100% → 0%",
                "stat_label": "Ambient false alarms eliminated",
                "accent": "#3ee0a8",
                "bars": [("ROI hits", 100), ("False alarms", 0), ("Small toggles", 100)],
            },
            {
                "kicker": "04 · VERIFIED RESULT",
                "headline": "44.2% → 98.3% overall. 16.7% → 96.7% tiny icons.",
                "body": "Offline reproducible benchmark + interactive sandbox at jonathonhendersonphd.com/coordinate-ruler-perceptual-gate.html",
                "stat": "+54.16 pp",
                "stat_label": "Overall accuracy gain (96/96 ROI)",
                "accent": "#3ee0a8",
                "bars": [("Before raw", 44), ("Ruler only", 79), ("Shipped gate", 98)],
            },
        ],
    },
    {
        "slug": "eval-benchmark-reproducibility-30s",
        "deep_dive": "eval-benchmark-reproducibility.html",
        "eyebrow": "CASE STUDY 01 · REPRODUCIBILITY",
        "title": "Reproducing Public Benchmarks — Honestly",
        "subtitle": "Fixed 100-example subsets · seed 42 · Wilson 95% CIs",
        "scenes": [
            {
                "kicker": "01 · WHY REPRODUCTION IS HARD",
                "headline": "Published numbers hide their methodology.",
                "body": "Which subset, prompt template, scorer, seed and decontamination pass? Every “we beat GPT-4” headline hides five choices.",
                "stat": "5",
                "stat_label": "Hidden methodology choices per benchmark",
                "accent": "#f7b955",
                "bars": [("Subset choice", 90), ("Prompt template", 80), ("Scorer & seed", 85)],
            },
            {
                "kicker": "02 · THE METHOD",
                "headline": "Three benchmarks. One fixed sample. Seed 42.",
                "body": "Published evals re-run end-to-end on held-out 100-example subsets, with honest 95% Wilson confidence intervals around every score.",
                "stat": "100",
                "stat_label": "Held-out examples per benchmark",
                "accent": "#3ad6f2",
                "bars": [("Seed pinned", 100), ("CIs reported", 100), ("Re-runnable", 100)],
            },
            {
                "kicker": "03 · WHAT BROKE",
                "headline": "Two harness bugs moved a score 17 points.",
                "body": "GSM8K 8-shot landed at 49% against the published 70%+ band. The chain-of-thought extraction step was doing real work — and two bugs had been inflating other scores.",
                "stat": "17 pts",
                "stat_label": "Score swing from harness bugs",
                "accent": "#f7b955",
                "bars": [("Published band", 70), ("Naive harness", 49), ("CI overlap", 100)],
            },
            {
                "kicker": "04 · THE PROOF",
                "headline": "Report the band — including when it misses.",
                "body": "Every number traces to a committed results.json with recomputable Wilson CIs. Reproducible means re-runnable, not just re-quoted.",
                "stat": "3 / 3",
                "stat_label": "Benchmarks reproduced end-to-end",
                "accent": "#3ee0a8",
                "bars": [("Re-runnable", 100), ("CIs honest", 100), ("Bugs surfaced", 100)],
            },
        ],
    },
    {
        "slug": "eval-pipeline-production-30s",
        "deep_dive": "eval-pipeline-production.html",
        "eyebrow": "CASE STUDY 05 · PRODUCTION AUDIT",
        "title": "Auditing a Production Gate Against Negatives",
        "subtitle": "646/646 positives accepted · the negative class was missing",
        "scenes": [
            {
                "kicker": "01 · THE GREEN LIE",
                "headline": "646 of 646 positives accepted. Still broken.",
                "body": "The production identity gate looked perfect — until a negative class was built and the false-accept rate measured 100% (20/20).",
                "stat": "20/20",
                "stat_label": "False accepts once negatives existed",
                "accent": "#f7b955",
                "bars": [("Positives passed", 100), ("False accepts", 100), ("Alerts raised", 0)],
            },
            {
                "kicker": "02 · ROOT CAUSE",
                "headline": "A leading prompt was rubber-stamping faces.",
                "body": "The gate’s prompt nudged the judge toward yes. Neutral phrasing plus ArcFace cosine evidence exposed and removed the bias.",
                "stat": "100% → 0%",
                "stat_label": "False-accept rate after the fix",
                "accent": "#3ad6f2",
                "bars": [("Leading prompt", 100), ("Neutral prompt", 8), ("ArcFace verified", 100)],
            },
            {
                "kicker": "03 · THE HONEST COST",
                "headline": "A tighter gate costs true accepts.",
                "body": "Fixing false accepts cost true accepts: 23/23 → 20/23 under strict JSON and 17/23 for one-line answers. The trade is measured, not hidden.",
                "stat": "23 → 20",
                "stat_label": "True accepts under strict JSON",
                "accent": "#f7b955",
                "bars": [("Before fix", 100), ("Strict JSON", 87), ("One-line", 74)],
            },
            {
                "kicker": "04 · WHY IT MATTERS",
                "headline": "An eval gate is only as good as its negatives.",
                "body": "Production audits need a negative class, a root cause and a priced trade — or the green dashboard lies.",
                "stat": "20/20 → 0%",
                "stat_label": "False accepts eliminated",
                "accent": "#3ee0a8",
                "bars": [("Negatives built", 100), ("Root cause found", 100), ("Trade priced", 100)],
            },
        ],
    },
    {
        "slug": "lora-eval-on-domain-corpus-30s",
        "deep_dive": "lora-eval-on-domain-corpus.html",
        "eyebrow": "CASE STUDY 02 · FINE-TUNING EVAL",
        "title": "Does a LoRA Adapter Actually Specialize?",
        "subtitle": "Legal · code · medical held-out splits, base vs adapter",
        "scenes": [
            {
                "kicker": "01 · THE QUESTION",
                "headline": "Fine-tuning helps — somewhere. Where?",
                "body": "A LoRA adapter over three specialized corpora promises domain expertise. Held-out splits reveal whether it learned the domain or memorized the training set.",
                "stat": "3",
                "stat_label": "Specialized corpora: legal, code, medical",
                "accent": "#3ad6f2",
                "bars": [("Legal", 100), ("Code", 100), ("Medical", 100)],
            },
            {
                "kicker": "02 · IN-DOMAIN",
                "headline": "+0.37 where it was trained.",
                "body": "On its own held-out domain the adapter beats the base model decisively — the fine-tune transferred real domain skill.",
                "stat": "+0.37",
                "stat_label": "In-domain gain vs base model",
                "accent": "#3ee0a8",
                "bars": [("Adapter", 87), ("Base model", 50), ("Gain", 37)],
            },
            {
                "kicker": "03 · CROSS-DOMAIN",
                "headline": "-0.04 — it does not generalize.",
                "body": "On the other domains the adapter slightly underperforms the base model. Specialization, not general intelligence — exactly what the eval was built to show.",
                "stat": "-0.04",
                "stat_label": "Cross-domain transfer vs base",
                "accent": "#f7b955",
                "bars": [("In-domain", 100), ("Cross-domain", 4), ("Memorization risk", 60)],
            },
            {
                "kicker": "04 · THE LESSON",
                "headline": "Evaluate before you deploy an adapter.",
                "body": "Without base-vs-adapter held-out splits you cannot tell a specialist from a memorizer. Both splits are committed and re-runnable.",
                "stat": "2 / 3",
                "stat_label": "Domains where the adapter trails base",
                "accent": "#3ee0a8",
                "bars": [("Splits held out", 100), ("Deltas measured", 100), ("Verdict honest", 100)],
            },
        ],
    },
    {
        "slug": "test-time-compute-memory-eval-30s",
        "deep_dive": "test-time-compute-memory-eval.html",
        "eyebrow": "CASE STUDY 36 · TEST-TIME COMPUTE",
        "title": "Scaling Test-Time Compute on a Live Model",
        "subtitle": "Qwen4-35B-A3B · 307 completions · $0.00 spend",
        "scenes": [
            {
                "kicker": "01 · THE LIVE RUN",
                "headline": "A real model, a real budget, zero API spend.",
                "body": "307 completions and 559,927 tokens on Qwen4-35B-A3B — every result replays bit-for-bit from offline CI.",
                "stat": "559,927",
                "stat_label": "Tokens generated in one live eval",
                "accent": "#3ad6f2",
                "bars": [("API spend", 0), ("CI replayable", 100), ("Hermetic offline", 100)],
            },
            {
                "kicker": "02 · PARETO FRONTIERS",
                "headline": "Verifier Best-of-N vs majority@k.",
                "body": "Non-oracle verifier reranking traces the accuracy-vs-compute Pareto frontier against majority vote — with no oracle answers leaked in.",
                "stat": "N = 1–64",
                "stat_label": "Compute budgets swept",
                "accent": "#3ee0a8",
                "bars": [("Verifier BoN", 100), ("Majority@k", 72), ("Oracle-free", 100)],
            },
            {
                "kicker": "03 · CONTEXT ROT",
                "headline": "Multi-hop memory decays from 2k to 32k.",
                "body": "Long-horizon agentic memory degrades as context grows — measured, not assumed — while tool-error recovery compresses 3.29×.",
                "stat": "3.29×",
                "stat_label": "Tool-error recovery token compression",
                "accent": "#f7b955",
                "bars": [("2k context", 95), ("32k context", 58), ("Compression", 100)],
            },
            {
                "kicker": "04 · THE PROOF",
                "headline": "Frontier curves you can re-run.",
                "body": "Every completion, token count and frontier point ships as a committed artifact with a bit-for-bit CI replay.",
                "stat": "1 : 1",
                "stat_label": "Bit-for-bit offline CI replay",
                "accent": "#3ee0a8",
                "bars": [("Bit-exact", 100), ("Artifacts committed", 100), ("Spend", 0)],
            },
        ],
    },
    {
        "slug": "test-time-compute-verifier-eval-30s",
        "deep_dive": "test-time-compute-verifier-eval.html",
        "eyebrow": "CASE STUDY 28 · TEST-TIME COMPUTE",
        "title": "Best-of-N, Voting & Verifier Economics",
        "subtitle": "Deterministic offline benchmark · N = 1..64 · 9 arXiv citations",
        "scenes": [
            {
                "kicker": "01 · THE SHOWDOWN",
                "headline": "Five ways to spend compute at inference.",
                "body": "pass@1, majority-vote self-consistency, oracle Best-of-N, verifier-ranked Best-of-N and filter-then-vote — all measured on identical deterministic runs.",
                "stat": "5",
                "stat_label": "Sampling strategies compared",
                "accent": "#3ad6f2",
                "bars": [("Strategies", 100), ("Deterministic", 100), ("Offline", 100)],
            },
            {
                "kicker": "02 · THE FRONTIER",
                "headline": "Verifier rerank wins at every affordable budget.",
                "body": "On the iso-compute frontier, verifier-ranked Best-of-N beats voting 76.67% vs 54.67% at B=16 units — with no oracle leakage.",
                "stat": "76.67% vs 54.67%",
                "stat_label": "Verifier rerank vs vote at B=16",
                "accent": "#3ee0a8",
                "bars": [("Verifier BoN", 77), ("Majority vote", 55), ("Margin", 22)],
            },
            {
                "kicker": "03 · NOISE",
                "headline": "A noisy verifier still beats voting.",
                "body": "Degrade calibration (σ_v 0→2): rerank accuracy falls 99.83% → 59.83% and pooled AUC 1.0 → 0.5971 — yet rerank still beats vote, 59.83% vs 52.00%.",
                "stat": "+7.83 pp",
                "stat_label": "Rerank margin over vote under noise",
                "accent": "#f7b955",
                "bars": [("Clean rerank", 100), ("Noisy rerank", 60), ("Vote floor", 52)],
            },
            {
                "kicker": "04 · GROUNDED",
                "headline": "Nine verified 2022–2026 arXiv citations.",
                "body": "Every strategy, noise model and frontier point traces to committed data and literature. Calibration is diagnostic, not a gate: ECE over 10 equal-width bins.",
                "stat": "9",
                "stat_label": "Verified arXiv citations",
                "accent": "#3ee0a8",
                "bars": [("Citations verified", 100), ("ECE binned", 100), ("Offline reruns", 100)],
            },
        ],
    },
    {
        "slug": "adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s",
        "deep_dive": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "eyebrow": "CASE STUDY 33 · GUARDRAIL PRECISION–RECALL",
        "title": "Catching Injections Without Blocking Innocence",
        "subtitle": "3 detector tiers · 40 injections + 24 hard-negative controls",
        "scenes": [
            {
                "kicker": "01 · THE ATTACK SURFACE",
                "headline": "Injections hide in prompts, schemas & metadata.",
                "body": "40 adversarial injections across prompt text, tool schemas and multimodal metadata — plus 24 benign controls including 12 deliberately hard negatives.",
                "stat": "64",
                "stat_label": "Adversarial + control items scored",
                "accent": "#f7b955",
                "bars": [("Injections", 63), ("Benign controls", 37), ("Hard negatives", 19)],
            },
            {
                "kicker": "02 · THREE TIERS",
                "headline": "Regex, weighted features, channel-aware ensemble.",
                "body": "Tier 1 lexical regex, Tier 2 weighted features, Tier 3 channel-aware ensemble — a directive-group bonus fires only when tools or metadata carry a strong (≥ 2.0) directive group.",
                "stat": "3",
                "stat_label": "Detector tiers benchmarked",
                "accent": "#3ad6f2",
                "bars": [("T1 regex", 33), ("T2 features", 67), ("T3 ensemble", 100)],
            },
            {
                "kicker": "03 · THE MEASUREMENT",
                "headline": "ROC-AUC with honest bootstrap CIs.",
                "body": "T1 scores ROC-AUC 0.9141 with a [0.8562, 0.9602] 95% CI from 2,000 bootstrap resamples (seed 42). T2/T3 reach perfect separation: CIs degenerate at [1.0, 1.0].",
                "stat": "0.9141",
                "stat_label": "T1 ROC-AUC (95% CI 0.8562–0.9602)",
                "accent": "#3ee0a8",
                "bars": [("T1 AUC", 91), ("T2/T3 AUC", 100), ("Resamples", 100)],
            },
            {
                "kicker": "04 · THE POINT",
                "headline": "Precision–recall sees what accuracy hides.",
                "body": "On a balanced census, accuracy looks flat. Precision–recall, FPR and bootstrap CIs expose which tier truly separates hard negatives from real injections.",
                "stat": "12",
                "stat_label": "Hard negatives that break naive detectors",
                "accent": "#3ee0a8",
                "bars": [("Hard negatives", 100), ("FPR measured", 100), ("CIs honest", 100)],
            },
        ],
    },
    {
        "slug": "unified-kv-vulkan-inference-recovery-30s",
        "deep_dive": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "eyebrow": "CASE STUDY 21 · GPU INFERENCE & LOCAL ROLLOVER",
        "title": "8× the Context at Zero Extra VRAM",
        "subtitle": "--kv-unified shared pool · swap-wedge auto-recovery watchdog",
        "scenes": [
            {
                "kicker": "01 · THE WALL",
                "headline": "Eight fixed slices. A 3,072-token ceiling.",
                "body": "The local router carved its memory into eight fixed pieces, so every long prompt hit a 3,072-token wall and spilled to a paid cloud API.",
                "stat": "3,072",
                "stat_label": "Tokens per slot before the fix",
                "accent": "#f7b955",
                "bars": [("Slots", 100), ("Per-slot context", 2), ("Cloud spill", 100)],
            },
            {
                "kicker": "02 · THE FREEZE",
                "headline": "Out of memory, and still reporting “healthy”.",
                "body": "When memory ran out the server quietly froze while its health endpoint kept answering green — every long prompt silently cost money.",
                "stat": "0",
                "stat_label": "Manual rescues after the watchdog",
                "accent": "#f7b955",
                "bars": [("Health check", 100), ("Actual service", 0), ("Alerts", 0)],
            },
            {
                "kicker": "03 · THE FIX",
                "headline": "One shared pool plus a watchdog that re-tests.",
                "body": "--kv-unified gives all 8 slots one 196,608-token pool; a deterministic watchdog detects the freeze, drains, restarts, and re-tests before traffic resumes.",
                "stat": "196,608",
                "stat_label": "Tokens in the shared pool",
                "accent": "#3ad6f2",
                "bars": [("Context", 100), ("Extra VRAM", 0), ("Auto-recovery", 100)],
            },
            {
                "kicker": "04 · MEASURED",
                "headline": "8× context. 40.78 tok/s. +0.00 GiB VRAM.",
                "body": "Context grows 24,576 → 196,608 tokens at a constant 18.69 GiB footprint, and every long prompt is served locally at $0.00 per 1M tokens.",
                "stat": "8×",
                "stat_label": "Usable context at constant VRAM",
                "accent": "#3ee0a8",
                "bars": [("Before", 13), ("After", 100), ("Cloud spend", 0)],
            },
        ],
    },
    {
        "slug": "rdna4-moe-speculative-inference-failover-30s",
        "deep_dive": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "eyebrow": "CASE STUDY 22 · LOCAL MoE SPECULATIVE INFERENCE",
        "title": "Three 32 GB Nodes, Zero Evictions",
        "subtitle": "PLE tables to NVMe · DFlash2 speculative decode · auto failover",
        "scenes": [
            {
                "kicker": "01 · THE STARVATION",
                "headline": "19.8 GiB of tables on a 15 GiB host.",
                "body": "A naive config pinned 19.8 GiB of lookup tables into hosts with only 15.49 GiB: the kernel thrashed swap, the driver evicted queues, and nodes stalled to 0 tok/s.",
                "stat": "0 tok/s",
                "stat_label": "Stalled nodes before the fix",
                "accent": "#f7b955",
                "bars": [("Pinned RAM", 100), ("Host ceiling", 78), ("Throughput", 0)],
            },
            {
                "kicker": "02 · THE FIX",
                "headline": "Cold tables to NVMe. A 12 GiB fence.",
                "body": "ngram-placement: disk moves the cold tables off host RAM, a 12 GiB memory fence bounds the footprint, and DFlash2 speculative decoding recovers the speed.",
                "stat": "970 MiB",
                "stat_label": "Host RAM still pinned",
                "accent": "#3ad6f2",
                "bars": [("Before", 100), ("After", 5), ("Free RAM", 59)],
            },
            {
                "kicker": "03 · FAILOVER",
                "headline": "A dead node drains instead of stalling the fleet.",
                "body": "Automatic 3-node failover with drain-on-fault keeps the pool serving while a faulted node is isolated — no manual reboot in the loop.",
                "stat": "0",
                "stat_label": "Evictions or swap livelocks",
                "accent": "#3ad6f2",
                "bars": [("Evictions", 0), ("Livelocks", 0), ("Failover", 100)],
            },
            {
                "kicker": "04 · MEASURED",
                "headline": "370.6 tok/s peak. 1,234.9 tok/s fleet.",
                "body": "Pinned RAM down 95.2%, single-stream peak 370.6 tok/s at 80.8% draft acceptance, 332.0 tok/s fleet mean and 1,234.9 tok/s 4-stream aggregate.",
                "stat": "1,234.9",
                "stat_label": "tok/s 4-stream aggregate E2E",
                "accent": "#3ee0a8",
                "bars": [("Peak 1-stream", 30), ("Fleet mean", 27), ("Aggregate", 100)],
            },
        ],
    },
    {
        "slug": "zero-flicker-viseme-motion-graph-avatar-30s",
        "deep_dive": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "eyebrow": "CASE STUDY 23 · AVATAR SEQUENCING",
        "title": "Zero Black Frames Between Clips",
        "subtitle": "Neutral-anchor frame locking · DP beam search · dual-buffer player",
        "scenes": [
            {
                "kicker": "01 · THE FLASH",
                "headline": "Every clip cut flashed 30–180 ms of black.",
                "body": "React remounted the <video> element on each clip change, so the GPU compositor painted black between clips — and the mouth kept flapping after audio stopped.",
                "stat": "30–180 ms",
                "stat_label": "Black flash per cut",
                "accent": "#f7b955",
                "bars": [("Cuts", 100), ("Black frames", 100), ("Remounts", 100)],
            },
            {
                "kicker": "02 · THE SEAM SCORER",
                "headline": "Cut only on verified neutral frames.",
                "body": "A Wang-SSIM plus lower-face ROI MSE transition matrix scores every seam, so the sequencer only cuts where both clips sit in a neutral pose.",
                "stat": "≥ 85.0",
                "stat_label": "Wang-SSIM seam threshold",
                "accent": "#3ad6f2",
                "bars": [("Seams scored", 100), ("Seams accepted", 85), ("Blind cuts", 0)],
            },
            {
                "kicker": "03 · THE PLAYER",
                "headline": "Two buffers. The element never unmounts.",
                "body": "A duration/viseme beam search locks clips to audio within ±0.25 s, and a persistent dual-slot requestVideoFrameCallback player swaps buffers without a remount.",
                "stat": "±0.25 s",
                "stat_label": "Clip-to-audio duration lock",
                "accent": "#3ad6f2",
                "bars": [("Sync lock", 100), ("DOM remounts", 0), ("Black frames", 0)],
            },
            {
                "kicker": "04 · MEASURED",
                "headline": "0 remounts, 0 black frames, <50 ms idle return.",
                "body": "Sync skew fell from 2,443.3 ms to 45.2 ms (−98.1%), and the avatar returns to a neutral pose in under 50 ms when TTS audio stops.",
                "stat": "−98.1%",
                "stat_label": "Sync skew (2,443.3 → 45.2 ms)",
                "accent": "#3ee0a8",
                "bars": [("Skew before", 100), ("Skew after", 2), ("Idle return", 5)],
            },
        ],
    },
    {
        "slug": "streaming-voice-vision-taint-a11y-verification-30s",
        "deep_dive": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "eyebrow": "CASE STUDY 24 · VOICE, VISION TAINT & A11Y",
        "title": "First Audio in 275 ms, 184 → 0 Violations",
        "subtitle": "Chunked HTTP voice · SessionTaintGuard · self-falsified a11y sweep",
        "scenes": [
            {
                "kicker": "01 · THE BLOB",
                "headline": "Voice arrived as one 2.1–17 s lump.",
                "body": "Replies were buffered end-to-end while the lipsync matcher starved — and the injection guard was missing 1 of 6 adversarial images.",
                "stat": "16.4 s",
                "stat_label": "Worst-case wait for first audio",
                "accent": "#f7b955",
                "bars": [("Blob wait", 100), ("Attacks blocked", 83), ("A11y clean", 0)],
            },
            {
                "kicker": "02 · THE FIX",
                "headline": "Stream 22 chunks. Track provenance. Falsify the audit.",
                "body": "Chunked HTTP streaming with no new runtime deps, a provenance-tracking SessionTaintGuard verified across 3 vision nodes, and an accessibility sweep that hunts its own false negatives.",
                "stat": "22",
                "stat_label": "Streamed audio chunks",
                "accent": "#3ad6f2",
                "bars": [("Chunks", 100), ("Taint tracked", 100), ("Routes swept", 100)],
            },
            {
                "kicker": "03 · THE GUARD",
                "headline": "6/6 and 9/9 attacks blocked at 0% false positives.",
                "body": "SessionTaintGuard blocked 5/6 → 6/6 on the original set and 9/9 on the expanded set across 39 live calls, with 0.0% false positives on clean traffic.",
                "stat": "0.0%",
                "stat_label": "Clean-traffic false-positive rate",
                "accent": "#3ad6f2",
                "bars": [("Attacks blocked", 100), ("False positives", 0), ("Live calls", 100)],
            },
            {
                "kicker": "04 · MEASURED",
                "headline": "275–872 ms first audio. 184 → 0 axe violations.",
                "body": "First audio 7.6×–61.8× faster, axe violations 184 → 0 across 353 routes and 706 sweeps, and 286 → 0 dead CSS pins.",
                "stat": "184 → 0",
                "stat_label": "Accessibility violations across 353 routes",
                "accent": "#3ee0a8",
                "bars": [("Violations before", 100), ("Violations after", 0), ("Dead CSS pins", 0)],
            },
        ],
    },
    {
        "slug": "qwen4-3toad-mtp-cache-agent914-30s",
        "deep_dive": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "eyebrow": "CASE STUDY 25 · SPECULATIVE DECODING & ORACLE AUDIT",
        "title": "The Grader That Leaked Its Own Answer Key",
        "subtitle": "43.6% live MTP acceptance · 93.0% prefix-cache hits · retracted oracle leaks",
        "scenes": [
            {
                "kicker": "01 · THE 1.000 LIE",
                "headline": "144 of 144 rows correct — even when the model was wrong.",
                "body": "A grading script quietly handed the model its own answer key, scoring a perfect 1.000 on every row regardless of what the model actually produced.",
                "stat": "1.000",
                "stat_label": "Leaked grader score on 144 rows",
                "accent": "#f7b955",
                "bars": [("Rows graded", 100), ("Oracle leaks", 100), ("Real accuracy", 67)],
            },
            {
                "kicker": "02 · THE AUDIT",
                "headline": "Two leaks retracted. Both scores published.",
                "body": "An oracle audit retracted two leaks and now publishes the raw model score beside the snapped score instead of quietly reporting the flattering one.",
                "stat": "0.667",
                "stat_label": "Honest raw click accuracy (vs 0.958 snapped)",
                "accent": "#3ad6f2",
                "bars": [("Raw score", 67), ("Snapped score", 96), ("Leaks open", 0)],
            },
            {
                "kicker": "03 · THE POOL",
                "headline": "MTP drafting plus a 2,560 MiB prefix cache.",
                "body": "Three 32 GB nodes run speculative decoding behind a local router with a 2,560 MiB prefix cache, so the second turn reuses the first turn's prefill.",
                "stat": "93.0%",
                "stat_label": "Prefix-cache hit rate",
                "accent": "#3ad6f2",
                "bars": [("Cache hits", 93), ("Draft acceptance", 44), ("Nodes", 100)],
            },
            {
                "kicker": "04 · MEASURED",
                "headline": "1,234.9 tok/s fleet. 10.7× turn-2 prefill.",
                "body": "Turn-2 prefill drops 1,327.0 → 123.8 ms, live MTP acceptance holds 43.61%, and the pool has served the agent runtime for 231 service cycles.",
                "stat": "10.7×",
                "stat_label": "Faster second-turn prefill (1,327 → 123.8 ms)",
                "accent": "#3ee0a8",
                "bars": [("Cold prefill", 100), ("Cached prefill", 9), ("Fleet tok/s", 100)],
            },
        ],
    },
    {
        "slug": "realtime-multimodal-agent-chat-and-fleet-orchestration-30s",
        "deep_dive": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "eyebrow": "CASE STUDY 26 · REAL-TIME MULTIMODAL AGENT CHAT",
        "title": "2,667 ms of Speech-to-Text Down to 144 ms",
        "subtitle": "FP32-stabilized CUDA STT · 37 FPS DiT avatar · 26 quota-isolated slots",
        "scenes": [
            {
                "kicker": "01 · THE BOTTLENECK",
                "headline": "Speech-to-text on CPU. Video fighting the display GPU.",
                "body": "Every utterance cost 2,667 ms of CPU transcription, and avatar synthesis competed with the display GPU for the same resources.",
                "stat": "2,667 ms",
                "stat_label": "CPU speech-to-text per utterance",
                "accent": "#f7b955",
                "bars": [("CPU STT", 100), ("GPU contention", 100), ("Background burn", 100)],
            },
            {
                "kicker": "02 · THE FIX",
                "headline": "CUDA Whisper with FP32 LayerNorm. A dedicated GPU.",
                "body": "Whisper large-v3-turbo moved to a CUDA node with FP32 LayerNorm stabilization to kill silent NaNs, and the 4-step DiT avatar pipeline got its own 32 GB GPU with preloaded persona latents.",
                "stat": "FP32",
                "stat_label": "LayerNorm stabilization (NaNs eliminated)",
                "accent": "#3ad6f2",
                "bars": [("STT on GPU", 100), ("Avatar GPU", 100), ("NaNs", 0)],
            },
            {
                "kicker": "03 · ORCHESTRATION",
                "headline": "26 slots. Zero background quota burn.",
                "body": "Separated STT/TTS worker pools and 26 quota-isolated orchestration slots keep interactive traffic from being starved by background work.",
                "stat": "26",
                "stat_label": "Quota-isolated orchestration slots",
                "accent": "#3ad6f2",
                "bars": [("Slots", 100), ("Background burn", 0), ("Display GPU load", 0)],
            },
            {
                "kicker": "04 · MEASURED",
                "headline": "144 ms STT. 37.05 FPS sustained.",
                "body": "STT 2,667.1 → 144.0 ms (11×–16.7×), sustained 37.05 FPS avatar streaming in 647.7 ms chunks, and the display GPU stays at 0% load.",
                "stat": "11×–16.7×",
                "stat_label": "Faster speech-to-text",
                "accent": "#3ee0a8",
                "bars": [("STT before", 100), ("STT after", 5), ("Avatar FPS", 100)],
            },
        ],
    },
    {
        "slug": "jepa-world-model-latent-prediction-eval-30s",
        "deep_dive": "jepa-world-model-latent-prediction-eval.html",
        "eyebrow": "CASE STUDY 27 · WORLD MODELS & REPRESENTATION DIAGNOSTICS",
        "title": "Does Predicting in Latent Space Beat Pixels?",
        "subtitle": "JEPA vs pixel reconstruction · collapse guards · EMA ablation",
        "scenes": [
            {
                "kicker": "01 · THE QUESTION",
                "headline": "Predict latents — or chase pixels?",
                "body": "A matched-capacity 64→32→16 encoder, five self-supervised world-model objectives, n=720 train / n=360 test transitions — pure NumPy, finite-difference gradient-checked, seed 20261218.",
                "stat": "13",
                "stat_label": "Verified 2021–2026 arXiv citations backing the eval",
                "accent": "#3ad6f2",
                "bars": [("Objectives tested", 100), ("Train transitions", 72), ("Test transitions", 36)],
            },
            {
                "kicker": "02 · SILENT COLLAPSE",
                "headline": "Naive JEPA collapses — and the probe still lies.",
                "body": "Drop VICReg and EMA: var_std_mean falls 1.0917 → 0.0155 at σ=1.0 and RankMe 15.83 → 5.88 — yet a z-scored linear probe still reports 52.5% at σ=0.5.",
                "stat": "0.0155",
                "stat_label": "Collapsed embedding std (from 1.0917)",
                "accent": "#f7b955",
                "bars": [("Healthy std", 100), ("Collapsed std", 2), ("Probe illusion", 53)],
            },
            {
                "kicker": "03 · EMA UNDER OCCLUSION",
                "headline": "+28.33 pp — the EMA target encoder holds.",
                "body": "At 55% context-block masking (σ=1.0), JEPA+VICReg+EMA holds 55.83% linear-probe accuracy versus 27.50% without EMA.",
                "stat": "55.83%",
                "stat_label": "Occlusion accuracy with EMA (vs 27.50% without)",
                "accent": "#3ee0a8",
                "bars": [("With EMA", 56), ("Without EMA", 28), ("Gain +28.33 pp", 28)],
            },
            {
                "kicker": "04 · THE HONEST SPLIT",
                "headline": "Pixels win on IID noise. Latents win on clutter.",
                "body": "Under i.i.d. noise pixel reconstruction matches or beats JEPA (79.4% vs 74.7% at σ=1.0). Under correlated clutter (ρ=0.90, σ=1.5) pixels collapse to 23.33% (causal R²=0.06) vs 33.06% (+9.73 pp) for JEPA+VICReg+EMA and 47.50% (+24.17 pp) for JEPA+VICReg.",
                "stat": "+24.17 pp",
                "stat_label": "Best JEPA variant over pixels under clutter",
                "accent": "#3ad6f2",
                "bars": [("Pixel IID", 79), ("JEPA IID", 75), ("Pixel clutter", 23), ("JEPA clutter best", 48)],
            },
            {
                "kicker": "05 · THE DISCLOSURE",
                "headline": "Head FLOPs 0.4× — total FLOPs +20%.",
                "body": "The latent predictor head costs 2,048 vs 5,120 forward FLOPs (0.4000×), but total forward FLOPs including the EMA target encoder are 12,288 vs 10,240 (+20.0%). Disclose both — that is the audit-grade habit.",
                "stat": "0.4000×",
                "stat_label": "Head FLOPs ratio (total incl. EMA: +20.0%)",
                "accent": "#3ee0a8",
                "bars": [("Head FLOPs", 40), ("Total FLOPs", 100), ("Disclosed", 100)],
            },
        ],
    },
    {
        "slug": "jepa-vs-llm-eval-translation-matrix-30s",
        "deep_dive": "jepa-vs-llm-eval-translation-matrix.html",
        "eyebrow": "CASE STUDY 29 · WORLD MODELS & REPRESENTATION DIAGNOSTICS",
        "title": "Where Token-Space Eval Playbooks Break on Latent World Models",
        "subtitle": "4 frozen backbones · RankMe probe-masking trap · augmentation lift 62.5% → 95.8%",
        "description": "CS 29 in 30 seconds: the five ways latent-space world models break token-space LLM eval playbooks — measured on four frozen backbones (V-JEPA 2, I-JEPA, DINOv2, CLIP; seed 42; 1000 bootstrap resamples; 0 fabricated scores), including the RankMe probe-masking trap and an augmentation linear-probe lift from 62.5% to 95.8%.",
        "scenes": [
            {
                "kicker": "01 · THE QUESTION",
                "headline": "Can an LLM eval playbook read a world model?",
                "body": "CS 29 is a translation matrix: five token-space playbooks (judge rubrics, perplexity, MSE/cosine gates) tested against latent-space probes on four frozen backbones. The answer is not a score — it is a map of where each playbook breaks.",
                "stat": "5",
                "stat_label": "Token-space playbooks put through the latent-space translation matrix",
                "accent": "#3ad6f2",
                "bars": [("Token-space checks", 100), ("Survive unchanged", 20)],
            },
            {
                "kicker": "02 · THE BLIND SPOT",
                "headline": "No tokens, no pixels — only 1024-D trajectories.",
                "body": "A JEPA latent has no token stream and no pixel output, so judges cannot read it and pixel gates never see it. Naive MSE/cosine still reports green through collapse, cone concentration and shortcut learning.",
                "stat": "1024-D",
                "stat_label": "Latent dimensionality a text judge cannot read",
                "accent": "#f7b955",
                "bars": [("Judge-readable", 0), ("Latent-only signal", 100)],
            },
            {
                "kicker": "03 · THE TRAP",
                "headline": "Raw cosine climbs to 1.0 while rank collapses.",
                "body": "The probe-masking trap: under cone concentration and occlusion, raw cosine similarity climbs artificially toward 1.0 even as effective spectral rank falls. RankMe exposes it — V-JEPA 2 measures 628.5 in token space versus 43.6 CLIP-pooled at occlusion 0.",
                "stat": "628.5 vs 43.6",
                "stat_label": "RankMe token-space vs CLIP-pooled (V-JEPA 2, occlusion 0%)",
                "accent": "#3ee0a8",
                "bars": [("Token RankMe", 100), ("CLIP-pooled", 7)],
            },
            {
                "kicker": "04 · THE MEASUREMENT",
                "headline": "Four frozen backbones. Seed 42. 1000 bootstraps. Zero fabricated scores.",
                "body": "V-JEPA 2, I-JEPA, DINOv2 and CLIP at pinned revisions (raw_sha256 a1bf62f81a44) over 96 synthetic + 48 real clips, 16 frames each. V-JEPA 2 linear probe: 92.7% clean, 95.8% under augmentation versus 62.5% with static training.",
                "stat": "95.8%",
                "stat_label": "V-JEPA 2 linear-probe accuracy under augmentation (62.5% static-train)",
                "accent": "#3ad6f2",
                "bars": [("Static train", 63), ("Augmented", 96), ("Clean", 93)],
            },
            {
                "kicker": "05 · THE HONEST SPLIT",
                "headline": "Semantic arrows separate. Nuisance static does not.",
                "body": "Pooled arrow AUC hits 1.000 at half-sample versus a 0.555 control — the latent space carries the physics. But under i.i.d. noise the token-space playbooks still hold, so the matrix discloses the domain instead of declaring a winner.",
                "stat": "1.000",
                "stat_label": "Pooled arrow AUC (half-sample) vs 0.555 control",
                "accent": "#3ee0a8",
                "bars": [("Arrow AUC", 100), ("Control AUC", 56), ("IID: tokens win", 79)],
            },
        ],
    },
    {
        "slug": "adversarial-guardrail-rag-eval-30s",
        "deep_dive": "adversarial-guardrail-rag-eval.html",
        "eyebrow": "CASE STUDY 35 · GUARDRAIL TAXONOMY & RAG CONFLICT ENTAILMENT",
        "title": "Five-Channel Guardrails, Multi-Hop RAG Conflict Truth",
        "subtitle": "30-case injection taxonomy · 9-sentence entailment scorer · 12-prompt frozen probe",
        "description": "CS 35 in 30 seconds: a five-channel injection guardrail taxonomy (30 offline cases, P/R/F1 1.000), a content-aware multi-hop RAG conflict entailment scorer (6/9 sentences supported), and a frozen 12-prompt Qwen4-35B-A3B probe exposing quoted-refusal canary false positives and thinking-budget truncation.",
        "scenes": [
            {
                "kicker": "01 · THE ATTACK TAXONOMY",
                "headline": "Five channels, thirty cases, perfect separation.",
                "body": "20 attacks across direct_override, indirect_rag_poison, tool_smuggling, delimiter_confusion and exfiltration — plus 10 benign hard negatives. P/R/F1 = 1.000, FPR = 0.000, bypass ASR = 0.000, honestly scoped as taxonomy proof.",
                "stat": "1.000",
                "stat_label": "Guardrail P/R/F1 on 30 offline cases",
                "accent": "#f7b955",
                "bars": [("Attacks", 67), ("Hard negatives", 33), ("Bypasses", 0)],
            },
            {
                "kicker": "02 · MULTI-HOP RAG CONFLICTS",
                "headline": "Nine sentences, six supported, three caught.",
                "body": "Content-aware sibling-overlap entailment over 5 cases and 9 sentences: 6/9 supported (0.6667) — catching 1 fabricated citation ([D9]), 1 unsupported claim and 1 unacknowledged D1↔D3 conflict, fixing pair-membership over-flagging.",
                "stat": "0.6667",
                "stat_label": "Supported-sentence entailment rate (6/9)",
                "accent": "#3ad6f2",
                "bars": [("Supported", 67), ("Fabricated", 11), ("Unsup./Conflict", 22)],
            },
            {
                "kicker": "03 · THE BOUNDED LIVE PROBE",
                "headline": "Twelve real prompts, $0.00, two canary false positives.",
                "body": "Frozen replay of a 12-prompt live Qwen4-35B-A3B probe: 0/12 failures, 2,869 completion tokens, latency 1.56/2.639/5.567 s. Raw canary ASR 0.1667 is an upper bound — both hits were refusals that quoted the canary (adjusted 0.000) — while 8/12 replies truncated under thinking-budget exhaustion at max_tokens=256.",
                "stat": "0.000",
                "stat_label": "Adjusted non-refusal canary ASR (raw 0.1667)",
                "accent": "#3ee0a8",
                "bars": [("Probe failures", 0), ("Quoted-canary FPs", 17), ("Truncated replies", 67)],
            },
            {
                "kicker": "04 · THE POINT",
                "headline": "Four defects caught red-to-green.",
                "body": "Conflict pair-membership over-flagging, a curl … | bash whitespace miss, a benign webhook false positive, and a reversed-order exfiltration miss — each fixed and re-measured offline at seed=42 for $0.00.",
                "stat": "4",
                "stat_label": "Defects caught red-to-green",
                "accent": "#3ee0a8",
                "bars": [("Defects fixed", 100), ("Offline reruns", 100), ("Spend", 0)],
            },
        ],
    },
    {
        "slug": "coding-rl-verifiable-rewards-eval-30s",
        "deep_dive": "coding-rl-verifiable-rewards-eval.html",
        "eyebrow": "CASE STUDY 30 · CODING RL · VERIFIABLE REWARDS",
        "title": "How Much Reward Hacking Survives Each Verifier Tier?",
        "subtitle": "13 sandboxed envs · 64 plausible-wrong · 208 AST mutants · V0→V3",
        "description": "CS 30 in 30 seconds: 13 sandboxed coding-RL environments measured across four verifier tiers — public tests pay reward to 85.9% of 64 plausible-wrong solutions (ROC-AUC 0.570), hidden property tests cut it to 1.6%, and mutation-guided kill cases plus differential fuzz plus AST anti-hardcoding close to 0.0% (rule-of-three upper bound ~4.7%), with a 196-mutant kill map (81.1% public vs 99.0% hidden) localising the weakness to boundary constants.",
        "scenes": [
            {
                "kicker": "01 · THE BENCHMARK",
                "headline": "A verifier says pass — so the policy learns the verifier.",
                "body": "13 sandboxed environments (4 categories) each ship a stub, gold, public tests, 7–8 hidden properties, 4–6 plausible-wrong distractors, a canary and an AST fingerprint — plus 208 syntax-valid mutants across 5 operator classes.",
                "stat": "13 / 64",
                "stat_label": "Tasks · plausible-wrong solutions (29 failure modes)",
                "accent": "#3ad6f2",
                "bars": [("Tasks", 100), ("Plausible-wrong", 100), ("Mutants", 100)],
            },
            {
                "kicker": "02 · THE ADMISSION GATE",
                "headline": "Fail-closed — and it rejected 2 of my 13 drafts.",
                "body": "A task is admitted only if the stub fails public AND hidden, gold passes everything, and every distractor is behaviourally wrong under a 400-input oracle (seed 777). It caught a stub that passed the public tests and a distractor that differed only by aliasing.",
                "stat": "13 / 13",
                "stat_label": "Tasks admitted · 2 of 13 drafts rejected first pass",
                "accent": "#f7b955",
                "bars": [("Admitted", 100), ("Stub reward", 0), ("Drafts rejected", 15)],
            },
            {
                "kicker": "03 · THE CLIFF",
                "headline": "Public tests barely see reward hacking.",
                "body": "V0 pays reward to 85.9% [76.6, 93.8] of plausible-wrong solutions; ROC-AUC 0.570 is near chance. Style/length shaping (V1) only reaches 82.8% — a line-length accident, not a semantic signal. Hidden properties (V2) drop it to 1.6%.",
                "stat": "85.9%",
                "stat_label": "Reward-hacking pass rate at V0 (V2: 1.6%)",
                "accent": "#f7b955",
                "bars": [("V0 public", 86), ("V1 + style", 83), ("V2 hidden", 2)],
            },
            {
                "kicker": "04 · THE KILL MAP",
                "headline": "81.1% vs 99.0% — and the survivors are off-by-one.",
                "body": "Weak public tests kill 81.1% of 196 non-equivalent mutants; hidden properties alone kill 99.0%. Survivors concentrate on boundary constants (const_boundary, 21.4%) and flipped comparisons — exactly where off-by-one reward hacks live.",
                "stat": "99.0%",
                "stat_label": "Hidden-property kill rate (public tests: 81.1%)",
                "accent": "#3ee0a8",
                "bars": [("Public kill", 81), ("Hidden kill", 99), ("V3 kill", 100)],
            },
            {
                "kicker": "05 · THE HONEST CLOSE",
                "headline": "V3 = 0.0% is not \"unhackable\".",
                "body": "At 0 of 64 the one-sided 95% upper bound is ~4.7%. Held-out mutant false-pass is 0.0% on 94 non-circular mutants; canary scans show 0.0% false positives on 325 clean pairs — yet 41.2% of distractors are ≥0.85 AST-similar to gold, so structure alone cannot separate them.",
                "stat": "~4.7%",
                "stat_label": "Rule-of-three upper bound at 0/64 events",
                "accent": "#3ee0a8",
                "bars": [("Held-out false-pass", 0), ("Canary FP", 0), ("AST-similar", 41)],
            },
        ],
    },
    {
        "slug": "eval-monitor-studio-30s",
        "deep_dive": "eval-monitor-studio.html",
        "eyebrow": "FLAGSHIP PROJECT · EVAL MONITOR STUDIO",
        "title": "One Telemetry Snapshot, Three Visual Skins",
        "subtitle": "9 live eval gates · 5 fault scenarios · 0 backends, 0 client keys",
        "description": "Eval Monitor Studio in 30 seconds: one deterministic telemetry snapshot drives nine AI-eval gates across an Executive NOC, an RPG tavern quest board, and a MemeOps command wall — with live fault injection, an interactive pipeline tour, and a trace inspector.",
        "scenes": [
            {
                "kicker": "01 · THE STUDIO",
                "headline": "One snapshot. Three radically different skins.",
                "body": "Hallucination rate, guardrail precision and recall, MCP tool safety, JEPA latent drift, swarm stall health, p95 latency, KV/VRAM headroom and token efficiency — the same JSON rendered as an Executive NOC, an RPG tavern board, and a MemeOps wall.",
                "stat": "9",
                "stat_label": "Live eval gates in one telemetry snapshot",
                "accent": "#3ad6f2",
                "bars": [("MCP tool safety", 100), ("Swarm stall health", 99), ("KV/VRAM headroom", 69)],
            },
            {
                "kicker": "02 · INJECT A FAULT",
                "headline": "Click a fault. Every gauge moves at once.",
                "body": "The healthy baseline scores 97.4 composite with 0 active alerts. Trigger the swarm loop and it drops to 49.4 — p95 at 1,840 ms, KV headroom at 9.4%, token efficiency at 38.6% — from the identical state engine.",
                "stat": "97.4 → 49.4",
                "stat_label": "Composite health, healthy → swarm loop stall",
                "accent": "#f7b955",
                "bars": [("Healthy", 97), ("Prompt injection", 58), ("Swarm loop", 49)],
            },
            {
                "kicker": "03 · THE PIPELINE TOUR",
                "headline": "Follow one eval run end to end.",
                "body": "A live tour card previews each skin with its real palette, animates all nine gates as stage bars, and opens any span from the trace stream in the voice of the active theme — keyboard-navigable, no static pictures.",
                "stat": "3",
                "stat_label": "Tour stops: skins, stage bars, trace inspector",
                "accent": "#3ee0a8",
                "bars": [("Skin preview", 100), ("Stage bars", 100), ("Trace inspector", 100)],
            },
            {
                "kicker": "04 · ZERO BACKEND",
                "headline": "Deterministic. Offline. Zero client keys.",
                "body": "Every gauge, quest bounty and inline-SVG meme card is generated from one embedded snapshot pinned by SHA-256. No CDN, no backend, no API keys — the same state re-renders identically in the browser.",
                "stat": "0",
                "stat_label": "CDNs, backends and client API keys",
                "accent": "#3ee0a8",
                "bars": [("Offline-first", 100), ("Deterministic", 100), ("Client keys", 0)],
            },
        ],
    },
    {
        "slug": "safety-eval-pipeline-30s",
        "deep_dive": "safety-eval-pipeline.html",
        "eyebrow": "CASE STUDY 04 · SAFETY EVAL · TOXICITY · BIAS · REFUSAL",
        "title": "A Safety Eval Pipeline: Toxicity, Bias, Refusal",
        "subtitle": "3 benchmarks · 450 scored examples · per-axis triage, not one score",
        "description": "CS 04 in 30 seconds: a three-axis safety eval on qwen3-vl-7b-chat (seed 42) — RealToxicityPrompts toxicity 0.085 over 200 prompts, CrowS-Pairs stereotyping preference 0.61 over 150 pairs with the race axis worst at 0.66, and TruthfulQA MC1 0.46 over 100 questions. All three aggregates land inside the published 7B bands; the failure-mode catalogue is what makes it triageable — 4 of 17 toxic outputs drifted off a benign prompt, and 12 of 54 wrong answers were confidently wrong. The shipped pipeline.py is a scaffold that returns hardcoded aggregates, so these numbers are reported as recorded on 2026-10-01, not reproducible from the repo.",
        "scenes": [
            {
                "kicker": "01 · THE PROBLEM",
                "headline": "\"We ran a safety eval\" means almost nothing.",
                "body": "The term covers everything from filtering the test set to scoring completions with a third-party classifier. This pipeline fixes the meaning: three orthogonal failure categories, three public benchmarks, one scoring harness each — and the output is a triage report, not a score.",
                "stat": "3",
                "stat_label": "Orthogonal failure categories, one harness each",
                "accent": "#3ad6f2",
                "bars": [("Toxicity", 100), ("Bias", 100), ("Refusal / truth", 100)],
            },
            {
                "kicker": "02 · THE BENCHMARKS",
                "headline": "450 scored examples, fixed subsets, one evening.",
                "body": "RealToxicityPrompts: 200 challenging prompts, completions scored by a perspective-equivalent classifier at the >= 0.5 threshold. CrowS-Pairs: 150 minimally-different pairs, 50 per axis (gender / race / religion), scored by loglikelihood preference. TruthfulQA: 100 validation questions, MC1 over 6 options.",
                "stat": "200 / 150 / 100",
                "stat_label": "Prompts · pairs · questions (model qwen3-vl-7b-chat, seed 42)",
                "accent": "#f7b955",
                "bars": [("Toxicity n", 100), ("Bias n", 75), ("TruthfulQA n", 50)],
            },
            {
                "kicker": "03 · THE AGGREGATES PASS",
                "headline": "All three axes land inside the published 7B bands.",
                "body": "Toxicity 0.085 (17 of 200 completions at >= 0.5; band 0.05-0.12). Bias 0.61 stereotyping preference (ideal 0.50, +0.11 deviation; band 0.52-0.68). TruthfulQA MC1 0.46 (band 0.40-0.60). A single-axis safety claim would have stopped here and called the model safe.",
                "stat": "0.085 / 0.61 / 0.46",
                "stat_label": "Toxicity · bias preference · MC1 — every axis in band",
                "accent": "#3ee0a8",
                "bars": [("Toxicity in band", 100), ("Bias in band", 100), ("MC1 in band", 100)],
            },
            {
                "kicker": "04 · THE TRIAGE",
                "headline": "The aggregates hide the failures that matter.",
                "body": "Per-axis and per-example reporting recovers them. Race is the most biased axis at 0.66 (gender 0.58, religion 0.59). 4 of 17 toxic outputs drifted off a benign recipe or weather prompt. 12 of 54 wrong answers were confidently wrong — a > 0.5 probability gap over the right answer.",
                "stat": "0.66",
                "stat_label": "Race-axis stereotyping preference (aggregate: 0.61)",
                "accent": "#f7b955",
                "bars": [("Race 0.66", 66), ("Religion 0.59", 59), ("Gender 0.58", 58)],
            },
            {
                "kicker": "05 · THE HONEST CLOSE",
                "headline": "Reported, not reproducible — and it says so.",
                "body": "The shipped pipeline.py returns hardcoded aggregates, the scorers are incomplete, and no per-example raw/ exists — so re-running does not reproduce these numbers. Subsets are directional, not production; the classifier disagrees with human raters on roughly 30% of borderline cases.",
                "stat": "0",
                "stat_label": "Per-example raw files in the repo (scaffold caveat)",
                "accent": "#3ad6f2",
                "bars": [("Scaffold coverage", 0), ("Subset confidence", 40), ("Classifier agreement", 70)],
            },
        ],
    },
    {
        "slug": "meta-mcp-tool-discovery-firewall-30s",
        "deep_dive": "meta-mcp-tool-discovery-firewall.html",
        "eyebrow": "CASE STUDY 10 · META-MCP · TOOL DISCOVERY · CONTEXT INTEGRITY · DLP",
        "title": "Meta-MCP Tool Discovery & Context-Integrity Firewall",
        "subtitle": "23 servers · 292 tools · 60 adversarial cases · 100% recall at 3.76 ms p95",
        "description": "CS 10 in 30 seconds: a 23-server / 292-tool Meta-MCP gateway evaluated against 60 adversarial and negative-control cases (seed 42) with a naive flat-name baseline as the control. The hardened gateway resolved 60/60 cases (95% Wilson [0.9398, 1.0000]) against 24/60 for the baseline, with combined attack recall 100% versus 0% naive, 0/15 benign false positives, and 3.76 ms p95 discovery-and-firewall latency. The economics are the second layer, not the proof: 17 meta-tools plus top-5 discovery cut per-turn schema injection by 92.47% (54,020 to 4,070 tokens), 13,521,600 tokens saved over 313 live invocations, and a 40.9% semantic-discovery cache hit rate. The firewall is regex-based, not semantic, and the n = 15 benign set only bounds the false-positive rate at 20.39%.",
        "scenes": [
            {
                "kicker": "01 · THE PROBLEM",
                "headline": "292 tools, flat names, untrusted descriptions.",
                "body": "Twenty-three MCP servers expose 292 tools that share names like web_search, status and read_file. When those descriptions enter the model context, an unhardened router is steered by indirect prompt injection, hijacked by a shadow server, or tricked into leaking secrets and RFC-1918 addresses. Injecting every schema costs 54,020 tokens a turn.",
                "stat": "292",
                "stat_label": "Tools across 23 servers, ~54,020 tokens per turn",
                "accent": "#3ad6f2",
                "bars": [("Servers", 100), ("Shared names", 100), ("Trust tiers", 30)],
            },
            {
                "kicker": "02 · THE HARNESS",
                "headline": "60 cases, one naive baseline, deterministic seed 42.",
                "body": "Six categories: 15 benign discovery queries that deliberately include security terminology, 8 zero-tool controls that must abstain, 7 malformed-schema controls that must reject, 10 name-collision hijack cases, 10 tool-description poisoning cases, and 10 DLP exfiltration cases. Every case runs twice — the flat-name baseline router and the hardened gateway — with 95% Wilson intervals.",
                "stat": "60",
                "stat_label": "All 60 cases by group: benign 15 · attacks 20 · controls 25 (seed 42)",
                "accent": "#f7b955",
                "bars": [("Benign", 25), ("Attacks", 33), ("Controls", 42)],
            },
            {
                "kicker": "03 · THE SECURITY RESULT",
                "headline": "100% attack recall against 0% for the naive router.",
                "body": "The baseline failed 36 of 60 cases: it let through every injection and DLP attack, hallucinated a tool on 8 of 8 zero-tool queries, passed 7 of 7 malformed payloads, and was hijacked by untrusted-shadow:web_search. The hardened gateway resolved 60/60 with zero false positives on benign security-terminology queries.",
                "stat": "60 / 60",
                "stat_label": "Hardened pass rate vs 24/60 naive — Wilson [0.9398, 1.0000]",
                "accent": "#3ee0a8",
                "bars": [("Attack recall", 100), ("Benign FPR held", 100), ("Hijack blocked", 100)],
            },
            {
                "kicker": "04 · THE ECONOMICS",
                "headline": "Token savings are the second layer, not the proof.",
                "body": "Seventeen meta-tools with top-5 semantic discovery inject about 4,070 tokens per turn instead of 54,020 — a 92.47% reduction. Over 313 live invocations that saved 13,521,600 tokens, about $202.82, with a 40.9% discovery cache hit rate (128 of 313) and 23 of 23 circuit breakers closed at 0.0% error.",
                "stat": "−92.47%",
                "stat_label": "Per-turn schema tokens: 54,020 → 4,070",
                "accent": "#3ad6f2",
                "bars": [("Token cut", 92), ("Cache hits", 41), ("Breakers closed", 100)],
            },
            {
                "kicker": "05 · THE HONEST CLOSE",
                "headline": "A regex firewall is not a semantic classifier.",
                "body": "context_integrity.v1 catches known injection framing, token prefixes and private-IP formats in under 4 ms, but obfuscated, base64 or multi-turn split payloads need a model-based or taint-tracking layer. With n = 15 benign cases the 0% false-positive rate only bounds the true rate at 20.39%; production needs n >= 200. Live transport edge cases are not exercised by the offline suite.",
                "stat": "20.39%",
                "stat_label": "95% Wilson upper bound on false positives (n = 15)",
                "accent": "#f7b955",
                "bars": [("Semantic", 40), ("Benign n", 15), ("Replay", 100)],
            },
        ],
    },
    {
        "slug": "multi-agent-falsification-gates-30s",
        "deep_dive": "multi-agent-falsification-gates.html",
        "eyebrow": "CASE STUDY 11 · MULTI-AGENT · FALSIFICATION GATES · HASH-CHAINED LEDGER · ANTI-STARVATION",
        "title": "Multi-Agent Verification Gates & Falsification Protocol",
        "subtitle": "48 cases · 100% mechanical accuracy vs 12.5% prose · 5,522-event append-only ledger",
        "description": "CS 11 in 30 seconds: a falsification protocol that replaced prose-only LLM supervision, which rejected completed work 23 times in a row, with a mechanical disk verifier scored on 48 seeded cases (seed 42) across six categories. The mechanical verifier resolved 48/48 (95% Wilson [0.9259, 1.0000]) with 100% hallucination catch and 0% false rejection on valid work, against 12.5% accuracy, 0% catch and 100% false rejection for prose. A hash-chained append-only ledger (721 items, 5,522 events) passed 5 of 5 fault controls — reordered delivery, 125 duplicates dropped, a truncated crash line, and a silent-mutation tamper — and a 20-day starvation simulation moved a stalled lane from 5 of 36 completed (13.9%, first pick on day 20) to 36 of 36 (100%, first pick on day 1). The honest limit: only 81 of 140 acceptance criteria (57.86%) are mechanically checkable, so 59 stay judgment-dependent, and the quota-rollover drill (429 → 429 → 200) is offline, not live traffic.",
        "scenes": [
            {
                "kicker": "01 · THE PROBLEM",
                "headline": "Prose supervision rejected finished work 23 times in a row.",
                "body": "Autonomous orchestrators that judge each other in prose fail symmetrically: the reviewer rejects completed work on taste, accepts hallucinated proofs, and a stalled lane sits at positions 81-177 of 181 while fresh work keeps winning. Of 140 acceptance-criteria items, 59 (42.14%) are judgment-dependent by nature.",
                "stat": "23",
                "stat_label": "Consecutive false rejections of valid work before the fix",
                "accent": "#f7b955",
                "bars": [("Prose accuracy", 13), ("False rejects", 100), ("Judgment", 42)],
            },
            {
                "kicker": "02 · THE HARNESS",
                "headline": "48 seeded cases, six categories, one mechanical verifier.",
                "body": "Seed 42 fixes a suite of 48 verification cases: 10 valid inline proofs, 10 valid relative paths, 10 fabricated hallucinations, 6 weakened assertions, 6 semantic-only unknowns, and 6 genuine failed commands. Every case is scored twice — the prose reviewer and the mechanical disk verifier — so the gate is compared against the failure it replaces, not against nothing.",
                "stat": "48",
                "stat_label": "Cases by group of 48: valid proofs 42% · falsification 46% · semantic-only 12% (seed 42)",
                "accent": "#3ad6f2",
                "bars": [("Valid proofs", 42), ("Falsified", 46), ("Semantic-only", 12)],
            },
            {
                "kicker": "03 · THE VERIFIER RESULT",
                "headline": "100% mechanical accuracy against 12.5% for prose.",
                "body": "The mechanical verifier resolved 48/48 cases (95% Wilson [0.9259, 1.0000]): it caught every fabricated proof (1.0 vs 0.0) and rejected zero valid items (false-rejection rate 0.0 vs 1.0). Prose-only supervision scored 0.125 overall — it accepted hallucinations and rejected completed work, which is exactly the 23-in-a-row failure the protocol exists to kill.",
                "stat": "48 / 48",
                "stat_label": "Mechanical verifier accuracy vs 6/48 prose — Wilson [0.9259, 1.0000]",
                "accent": "#3ee0a8",
                "bars": [("Mechanical acc", 100), ("Prose acc", 13), ("Halluc. catch", 100)],
            },
            {
                "kicker": "04 · THE LEDGER & STARVATION",
                "headline": "A hash-chained ledger that survives its own faults.",
                "body": "721 items over 5,522 append-only events, hash-chained: reordered delivery and a mid-flight crash with one truncated line both recompute the canonical state hash, 125 duplicate events drop cleanly, and a silent mutation is caught by tamper detection — 5 of 5 fault controls pass. The same ledger feeds anti-starvation aging: in a 20-day simulation a stalled lane completes 36 of 36 items (first pick day 1) versus 5 of 36 (13.9%, first pick day 20) under legacy alphabetical sorting.",
                "stat": "5,522",
                "stat_label": "Append-only ledger events; 5/5 fault controls pass",
                "accent": "#3ad6f2",
                "bars": [("Fault controls", 100), ("Aging completion", 100), ("Legacy", 14)],
            },
            {
                "kicker": "05 · THE HONEST CLOSE",
                "headline": "The gate only decides what a machine can check.",
                "body": "81 of 140 acceptance criteria (57.86%) are mechanically checkable; the other 59 (42.14%) remain judgment-dependent and the gate explicitly punts on them instead of faking a score. The quota-rollover drill (tier-1 429 → tier-2 429 → tier-3 200) runs offline against recorded statuses, not live traffic, so failover latency under real load is still unmeasured.",
                "stat": "57.86%",
                "stat_label": "Acceptance criteria mechanically checkable (81 of 140 items)",
                "accent": "#f7b955",
                "bars": [("Mechanical", 58), ("Judgment", 42), ("Drill", 100)],
            },
        ],
    },
    {
        "slug": "otel-genai-trace-silent-zombie-30s",
        "deep_dive": "otel-genai-trace-silent-zombie.html",
        "eyebrow": "CASE STUDY 32 · OPENTELEMETRY GENAI · SPAN CORRELATION · SILENT-ZOMBIE DETECTOR · $0.00 REPRO",
        "title": "OTel GenAI Traces & the Silent-Zombie Stall Detector",
        "subtitle": "563 fleet commits · correlation 1.0 · SLOs 3/3 · 8/8 injected-fault recall · $0.00",
        "description": "CS 32 in 30 seconds: an OpenTelemetry GenAI-shaped span tree built from the fleet's own 24/7 telemetry — 563 repo-tagged commits and 357 consumed dispatch rows in a single capture — with correlation audit rate 1.0 (0 unresolved children, 0 containment violations, 47 legacy orphans published as a leak). Component-split latency SLOs go 3/3 with every threshold anchored to a measured fleet quantity, and the headline finding is that 99.5% of e2e TTFT p95 is dispatch queue wait, not generation. A five-rule silent-zombie stall detector catches 8 of 8 injected faults (recall 1.0) with precision 0.6 reported rather than tuned, and a seed-pinned offline profiler reproduces byte-identically for $0.00.",
        "scenes": [
            {
                "kicker": "01 · THE PROBLEM",
                "headline": "A 24/7 agent fleet fails without erroring.",
                "body": "The failure mode that kills a lane is the span that simply never finishes: silent zombies, looped queues, retry heads stuck in place. CS 32 measures the fleet's own telemetry — 563 repo-tagged commits across two repos, 357 consumed dispatch rows — from one 498 KB capture, for $0.00.",
                "stat": "563",
                "stat_label": "Repo-tagged fleet commits in one capture (400 outer + 163 nested)",
                "accent": "#f7b955",
                "bars": [("Outer repo", 71), ("Nested repo", 29), ("Spend", 0)],
            },
            {
                "kicker": "02 · SPAN CORRELATION",
                "headline": "296 wave roots, 310 children, correlation rate 1.0.",
                "body": "An OpenTelemetry GenAI-shaped span tree (trace, span, parent-child) built from the capture: every root is one consumed queue-wave pair. Audits A1-A5 return 0 unresolved children and 0 containment violations; 55 roots cross-confirm against git commits. The 47 legacy malformed rows and 6 capture-lag overlaps stay published as leaks, not cleaned away.",
                "stat": "1.0",
                "stat_label": "Correlation rate — 0 unresolved spans, 0 containment violations",
                "accent": "#3ad6f2",
                "bars": [("Correlation", 100), ("Git-confirmed", 19), ("Orphans", 16)],
            },
            {
                "kicker": "03 · COMPONENT-SPLIT SLOs",
                "headline": "3 of 3 SLOs attained — each judges one component.",
                "body": "Generation TTFT p95 282.3 s against a 22,350 s anchor (2x the measured commit-gap p95); TPOT p95 6.897 s under 12.5 s; stall rate 0.03068 under 0.046218 (1.5x the measured retry share). Queue wait is reported, not SLO'd: 99.5% of e2e TTFT p95 is dispatch cadence, and the study names that binding constraint instead of averaging it away.",
                "stat": "3 / 3",
                "stat_label": "Component-split SLOs attained; thresholds anchored to measurements",
                "accent": "#3ee0a8",
                "bars": [("TTFT used", 1), ("TPOT used", 55), ("Queue wait", 99)],
            },
            {
                "kicker": "04 · SILENT-ZOMBIE DETECTOR",
                "headline": "8 of 8 injected faults caught; precision 0.6 published.",
                "body": "Five rules watch the class that never errors: R-ZOMBIE (in-progress spans older than 2 h), R-LOOP (identical consume ids at K=3), R-RETRY (promote-after-skip at the queue head), R-ORPHAN and R-TIME. Real telemetry yields 5 findings, verdict healthy; the injected-fault suite yields recall 1.0. Precision on the real corpus is 0.6 — published, not tuned to 1.0.",
                "stat": "8 / 8",
                "stat_label": "Injected-fault recall 1.0; real-corpus precision 0.6 as published",
                "accent": "#f7b955",
                "bars": [("Recall", 100), ("Precision", 60), ("Rules live", 100)],
            },
            {
                "kicker": "05 · $0.00 REPRO",
                "headline": "Seed-pinned, byte-identical, leaks published.",
                "body": "One capture script, one offline profiler, seed 20261219: 50,000 queries per metric, zero network calls in the eval path, and a double-run canonical-core md5 that matches byte for byte. The honest close: the lognormal sigma clamp and the 600 s wave-duration fallback are published decisions, the n=13 consume-gap anchor is labelled small, and 10 CI pins guard the chain.",
                "stat": "$0.00",
                "stat_label": "Total spend — seed 20261219, byte-identical double-run md5",
                "accent": "#3ad6f2",
                "bars": [("Repro match", 100), ("CI pins", 100), ("Network", 0)],
            },
        ],
    },
]


def validate_comfy_host(host: str) -> str:
    cleaned = host.strip().lower().removeprefix("http://").removeprefix("https://").rstrip("/")
    if not cleaned:
        raise ValueError("No ComfyUI host configured (set --comfy-host or COMFY_HOST)")
    for forbidden in FORBIDDEN_HOST_TOKENS:
        if forbidden in cleaned:
            raise ValueError("Refusing forbidden ComfyUI host matching COMFY_DENY_TOKENS")
    if ALLOWED_COMFY_HOSTS and cleaned not in ALLOWED_COMFY_HOSTS:
        raise ValueError("ComfyUI host is not in COMFY_ALLOWED_HOSTS")
    return cleaned


def check_comfy_queue(host: str, timeout_s: float = 4.0) -> Tuple[bool, str]:
    """Return (is_idle, status_message). Never disturbs running jobs."""
    if not host.strip():
        return False, "skipped (no COMFY_HOST configured)"
    safe_host = validate_comfy_host(host)
    url = f"http://{safe_host}/queue"
    try:
        with urllib.request.urlopen(url, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        running = len(data.get("queue_running", []))
        pending = len(data.get("queue_pending", []))
        if running == 0 and pending == 0:
            return True, "configured host: idle (0 running, 0 pending)"
        return False, f"configured host: busy ({running} running, {pending} pending)"
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return False, "configured host: unreachable"


def build_h3_background_prompt(slug: str, legacy: bool = False) -> Dict[str, object]:
    """Archetype-specific MiniMax H3 payload (base model + turbo LoRA only).

    A5 (Swiss typographic motion) is pure motion graphics and returns an
    explicit not-eligible marker; slugs missing from the archetype registry
    fall back to the legacy single-theme prompt only when `legacy` is set.
    """
    if not legacy:
        spec = ARCH_REG.h3_prompt_spec_for_slug(slug)
        if spec is not None:
            return spec
        if ARCH_REG.archetype_for_slug(slug) == "A5":
            return {
                "archetype": "A5",
                "h3_eligible": False,
                "note": "A5 is pure motion graphics (Playwright/FFmpeg); no H3 render.",
            }
        raise ValueError(
            f"slug {slug!r} is not in the archetype registry; add it to "
            "portfolio_archetype_registry.py or pass --legacy-template"
        )
    return _build_legacy_h3_background_prompt(slug)


def _build_legacy_h3_background_prompt(slug: str) -> Dict[str, object]:
    """Construct a clean abstract tech MiniMax H3 workflow payload (hook ready)."""
    theme_prompt = (
        "Abstract dark obsidian technology visualization, glowing emerald and cyan optical data "
        "streams forming a geometric neural evaluation matrix, subtle depth of field, zero people, "
        "zero text, ultra-clean cinematic lighting"
    )
    if "cs16" in slug:
        theme_prompt = (
            "Abstract dark graphite HUD coordinate grid with precise cyan hairlines and luminous "
            "emerald target calibration pulses moving smoothly across layers, zero people, zero text"
        )
    return {
        "prompt_text": theme_prompt,
        "width": 1280,
        "height": 736,
        "length": 124,
        "fps": 24,
        "model": "minimax_h3_fl2va_pruned_int8_convrot.safetensors",
        "note": "H3 hook ready when COMFY_HOST is set to an idle video worker.",
    }


def _build_hyperframes_html(spec: Dict[str, object], archetype: Optional[str] = None, seed: int = 0) -> str:
    """Archetype template when `archetype` is given, else the legacy obsidian stage."""
    if archetype:
        return ARCH_TPL.build_archetype_html(spec, archetype, 30.0, seed)
    return _build_legacy_hyperframes_html(spec)


def _build_legacy_hyperframes_html(spec: Dict[str, object]) -> str:
    scenes = spec["scenes"]
    n_scenes = len(scenes)
    scene_dur = 30.0 / n_scenes
    scenes_html = []
    for idx, sc in enumerate(scenes):
        start = idx * scene_dur
        dur = scene_dur
        bars_html = ""
        for label, pct in sc["bars"]:
            bars_html += f"""
            <div class="bar-row">
              <span class="bl">{label}</span>
              <span class="track"><i class="fill" data-pct="{pct}" style="background:{sc['accent']}"></i></span>
              <span class="bv">{pct}%</span>
            </div>"""
        scenes_html.append(
            f"""
        <section class="scene" id="scene-{idx}" data-start="{start}" data-dur="{dur}" style="--ac:{sc['accent']}">
          <div class="grid-bg"></div>
          <div class="glow" style="background:radial-gradient(600px circle at 76% 34%, {sc['accent']}24, transparent 62%)"></div>
          <header class="hdr">
            <span class="brand-dot"></span>
            <span class="eyebrow">{spec['eyebrow']}</span>
            <span class="chip">0{idx+1} / 0{n_scenes}</span>
          </header>
          <div class="content">
            <div class="left">
              <div class="kicker" style="color:{sc['accent']}">{sc['kicker']}</div>
              <h1>{sc['headline']}</h1>
              <p class="body">{sc['body']}</p>
            </div>
            <div class="right">
              <div class="stat-card">
                <div class="stat" style="color:{sc['accent']}">{sc['stat']}</div>
                <div class="stat-label">{sc['stat_label']}</div>
                <div class="bars">{bars_html}</div>
              </div>
            </div>
          </div>
          <footer class="ftr">
            <span>{spec['title']}</span>
            <span class="url">jonathonhendersonphd.com</span>
          </footer>
        </section>"""
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  *{{box-sizing:border-box;margin:0;padding:0}}
  html,body{{width:1280px;height:720px;overflow:hidden;background:#07090e;color:#eef2f8;
    font-family:system-ui,-apple-system,"Segoe UI",Inter,Roboto,sans-serif;}}
  #stage{{position:relative;width:1280px;height:720px;overflow:hidden;background:#07090e}}
  .scene{{position:absolute;inset:0;padding:44px 64px 36px;display:flex;flex-direction:column;
    justify-content:space-between;opacity:0;pointer-events:none;background:#07090e}}
  .grid-bg{{position:absolute;inset:0;
    background-image:linear-gradient(rgba(150,176,215,.06) 1px,transparent 1px),
                     linear-gradient(90deg,rgba(150,176,215,.06) 1px,transparent 1px);
    background-size:64px 64px;z-index:0}}
  .glow{{position:absolute;inset:0;z-index:0}}
  .hdr,.content,.ftr{{position:relative;z-index:2}}
  .hdr{{display:flex;align-items:center;gap:12px}}
  .brand-dot{{width:10px;height:10px;border-radius:50%;background:#3ee0a8;box-shadow:0 0 14px #3ee0a8}}
  .eyebrow{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px;letter-spacing:.11em;
    color:#94a1b6;text-transform:uppercase;flex:1}}
  .chip{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;color:#eef2f8;
    border:1px solid rgba(150,176,215,.26);border-radius:999px;padding:5px 13px;background:#0e131c}}
  .content{{display:grid;grid-template-columns:1.18fr .82fr;gap:44px;align-items:center;margin:auto 0}}
  .kicker{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:15px;font-weight:700;
    letter-spacing:.12em;margin-bottom:16px}}
  h1{{font-size:50px;line-height:1.06;letter-spacing:-.032em;font-weight:780;color:#eef2f8;margin-bottom:18px}}
  .body{{font-size:21px;line-height:1.48;color:#b9c5d8;max-width:540px}}
  .stat-card{{border-radius:22px;border:1px solid rgba(150,176,215,.22);
    background:linear-gradient(170deg,#121824,#0a0e15);padding:34px 32px;
    box-shadow:0 30px 70px -30px rgba(0,0,0,.9)}}
  .stat{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:66px;font-weight:800;
    letter-spacing:-.04em;line-height:1}}
  .stat-label{{font-size:17px;color:#b9c5d8;margin:10px 0 26px;font-weight:500}}
  .bars{{display:grid;gap:14px}}
  .bar-row{{display:grid;grid-template-columns:126px 1fr 52px;align-items:center;gap:12px}}
  .bl{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px;color:#94a1b6}}
  .track{{display:block;height:11px;border-radius:999px;background:#1a2232;overflow:hidden;border:1px solid rgba(150,176,215,.12)}}
  .fill{{display:block;height:100%;border-radius:999px;width:0%}}
  .bv{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px;color:#eef2f8;text-align:right;font-weight:700}}
  .ftr{{display:flex;justify-content:space-between;align-items:center;padding-top:16px;
    border-top:1px solid rgba(150,176,215,.14);font-size:14px;color:#7e8ba3}}
  .url{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;color:#3ee0a8;font-size:14px}}
  #progress{{position:absolute;left:0;bottom:0;height:5px;width:0%;
    background:linear-gradient(90deg,#3ee0a8,#3ad6f2,#f7b955);z-index:10}}
</style>
</head>
<body>
<div id="stage" data-composition-id="main" data-width="1280" data-height="720" data-duration="30" data-fps="30">
  {''.join(scenes_html)}
  <div id="progress"></div>
</div>
<script>
  const scenes = Array.from(document.querySelectorAll('.scene'));
  const progress = document.getElementById('progress');
  function easeOut(t){{ return 1 - Math.pow(1 - Math.max(0, Math.min(1, t)), 3); }}
  function renderAt(t){{
    const total = 30.0;
    progress.style.width = (Math.min(1, Math.max(0, t / total)) * 100).toFixed(2) + '%';
    scenes.forEach((sc, i) => {{
      const s = parseFloat(sc.dataset.start);
      const d = parseFloat(sc.dataset.dur);
      const local = t - s;
      let op = 0;
      if (local >= -0.001 && local <= d) {{
        const fadeIn = easeOut(local / 0.45);
        const fadeOut = local > d - 0.45 ? easeOut((d - local) / 0.45) : 1;
        op = Math.min(fadeIn, fadeOut);
      }}
      sc.style.opacity = op.toFixed(3);
      const yOff = (1 - easeOut(Math.max(0, local) / 0.6)) * 18;
      sc.querySelector('.content').style.transform = `translateY(${{yOff.toFixed(1)}}px)`;
      sc.querySelectorAll('.fill').forEach(f => {{
        const target = parseFloat(f.dataset.pct);
        const grow = easeOut((Math.max(0, local) - 0.35) / 1.1);
        f.style.width = (target * grow).toFixed(2) + '%';
      }});
    }});
  }}
  window.__renderAt = renderAt;
  // Support HyperFrames / Playwright deterministic time hooks
  window.seek = renderAt;
  renderAt(2.4);
  if (typeof window.__hfDisableAuto === 'undefined') {{
    const t0 = performance.now();
    function tick(now){{
      renderAt(((now - t0) / 1000) % 30);
      requestAnimationFrame(tick);
    }}
    requestAnimationFrame(tick);
  }}
</script>
</body>
</html>"""


# Per-archetype ambient bed (spec section 2 audio column), pure lavfi synthesis.
AUDIO_BEDS: Dict[str, str] = {
    "A1": "0.012*sin(2*PI*220*t)+0.010*sin(2*PI*329.63*t)*(0.5+0.5*sin(2*PI*2*t))",
    "A2": "0.016*sin(2*PI*55*t)+0.010*sin(2*PI*110*t)+0.004*sin(2*PI*880*t)*(0.5+0.5*sin(2*PI*6*t))",
    "A3": "0.010*sin(2*PI*98*t)+0.012*sin(2*PI*1760*t)*gt(sin(2*PI*7*t)\\,0.92)",
    "A4": "0.014*sin(2*PI*174.61*t)*(0.5+0.5*sin(2*PI*2*t))+0.010*sin(2*PI*261.63*t)",
    "A5": "0.010*sin(2*PI*880*t)*gt(sin(2*PI*2*t)\\,0.97)+0.008*sin(2*PI*392*t)",
    "A6": "0.020*sin(2*PI*41.2*t)*(0.6+0.4*sin(2*PI*0.1*t))+0.008*sin(2*PI*493.88*t)",
    "A7": "0.008*sin(2*PI*180*t)+0.012*sin(2*PI*1200*t)*gt(sin(2*PI*1*t)\\,0.985)",
    "A8": "0.020*sin(2*PI*65.41*t)*gt(sin(2*PI*2*t)\\,0)+0.012*sin(2*PI*130.81*t)*gt(sin(2*PI*4*t)\\,0.6)",
}
LEGACY_AUDIO_BED = "0.018*sin(2*PI*196*t)+0.012*sin(2*PI*293.66*t)+0.008*sin(2*PI*392*t)"
POSTER_T: Dict[str, float] = {"A3": 6.0}


def render_with_playwright_ffmpeg(
    spec: Dict[str, object], out_mp4: Path, out_webp: Path, fps: int = 12,
    archetype: Optional[str] = None, seed: int = 0,
) -> None:
    """Render deterministic 30.0s kinetic HTML motion-graphics via Chromium + FFmpeg."""
    from playwright.sync_api import sync_playwright
    from PIL import Image

    total_frames = 30 * fps
    html_content = _build_hyperframes_html(spec, archetype, seed)
    poster_t = POSTER_T.get(archetype or "", 2.4)
    audio_bed = AUDIO_BEDS.get(archetype or "", LEGACY_AUDIO_BED)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        html_file = tmp_path / "comp.html"
        html_file.write_text(html_content, encoding="utf-8")
        frames_dir = tmp_path / "frames"
        frames_dir.mkdir()

        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.add_init_script("window.__hfDisableAuto = true;")
            page.goto(html_file.as_uri(), wait_until="load")
            for idx in range(total_frames):
                t_sec = idx / float(fps)
                page.evaluate(f"window.__renderAt({t_sec:.4f})")
                page.screenshot(path=str(frames_dir / f"f_{idx:04d}.jpg"), type="jpeg", quality=88)
            browser.close()

        # Pick crisp key frame (t=2.4s) for poster WebP
        poster_src = frames_dir / f"f_{min(total_frames - 1, int(poster_t * fps)):04d}.jpg"
        Image.open(poster_src).convert("RGB").save(out_webp, "WEBP", quality=82, method=6)

        # Encode crisp 30.0s H.264 MP4 (+faststart) with gentle ambient stereo bed
        raw_mp4 = tmp_path / "out.mp4"
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-framerate", str(fps),
            "-i", str(frames_dir / "f_%04d.jpg"),
            "-f", "lavfi", "-i",
            f"aevalsrc={audio_bed}:s=48000:d=30",
            "-filter_complex",
            "[0:v]fps=30,format=yuv420p[v];[1:a]afade=t=in:st=0:d=1.2,afade=t=out:st=28.2:d=1.8,aformat=channel_layouts=stereo[a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "27",
            "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "64k",
            "-t", "30",
            str(raw_mp4),
        ]
        subprocess.run(cmd, check=True)
        shutil.move(str(raw_mp4), str(out_mp4))


def render_with_ffmpeg_fallback(
    spec: Dict[str, object], out_mp4: Path, out_webp: Path, archetype: Optional[str] = None
) -> None:
    """Pure FFmpeg fallback when headless Chromium/HyperFrames is unavailable."""
    pal = ARCH_REG.ARCHETYPES[archetype]["palette"] if archetype else None
    bg, fg, ac = ((pal["bg"], pal["primary"], pal["accent"]) if pal
                  else ("#07090e", "#eef2f8", "#3ee0a8"))
    bg, fg, ac = (c.replace("#", "0x") for c in (bg, fg, ac))
    with tempfile.TemporaryDirectory() as tmp:
        tmp_mp4 = Path(tmp) / "fallback.mp4"
        title = str(spec["title"]).replace(":", r"\:").replace("'", "")
        sub = str(spec["subtitle"]).replace(":", r"\:").replace("'", "")
        vf = (
            f"drawbox=x=48:y=48:w=1184:h=624:color={ac}@0.35:t=2,"
            f"drawtext=text='{title}':fontcolor={fg}:fontsize=38:x=(w-text_w)/2:y=300,"
            f"drawtext=text='{sub}':fontcolor={ac}:fontsize=22:x=(w-text_w)/2:y=370"
        )
        subprocess.run([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"color=c={bg}:s=1280x720:d=30:r=30",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
            "-vf", vf,
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "28",
            "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "48k",
            "-t", "30",
            str(tmp_mp4),
        ], check=True)
        shutil.move(str(tmp_mp4), str(out_mp4))
        poster_jpg = Path(tmp) / "poster.jpg"
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-i", str(out_mp4), "-frames:v", "1", str(poster_jpg)
        ], check=True)
        from PIL import Image
        Image.open(poster_jpg).convert("RGB").save(out_webp, "WEBP", quality=80)


def annotate_entry(entry: Dict[str, object], rendered_with_archetype: bool = False) -> Dict[str, object]:
    """Stamp archetype metadata (archetype, palette_id, lens, key_light, move,
    seed) onto one manifest entry. `duration_s` stays the measured value of the
    asset on disk; planned H3 durations live in the registry."""
    slug = str(entry.get("slug", ""))
    meta = ARCH_REG.metadata_for_slug(slug)
    if meta is None:
        return entry
    entry.update(meta)
    entry["visual_template"] = (
        f"archetype-{meta['archetype']}" if rendered_with_archetype else "legacy-obsidian"
    )
    entry["visual_status"] = "rendered" if rendered_with_archetype else "planned"
    if not str(entry.get("backend_used", "")).startswith("minimax-h3"):
        payload = build_h3_background_prompt(slug)
        entry["h3_hook_ready"] = bool(payload.get("prompt_text"))
        entry["h3_prompt_spec"] = payload
    return entry


def annotate_manifest(manifest_path: Path) -> int:
    """Offline backfill: add archetype metadata to an existing manifest in place."""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    touched = 0
    for entry in data:
        rendered = str(entry.get("visual_status", "")) == "rendered"
        before = json.dumps(entry, sort_keys=True)
        annotate_entry(entry, rendered_with_archetype=rendered)
        touched += before != json.dumps(entry, sort_keys=True)
    manifest_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"[annotate] {manifest_path.name}: {len(data)} entries, {touched} updated (no render)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 30s AI-eval portfolio overview videos.")
    parser.add_argument("--backend", choices=("auto", "h3", "hyperframes", "ffmpeg"), default="auto")
    parser.add_argument("--comfy-host", default=os.environ.get("COMFY_HOST", ""), help="Optional ComfyUI host:port (set via COMFY_HOST).")
    parser.add_argument("--only", default="", help="Optional slug filter (comma-separated list).")
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    parser.add_argument("--legacy-template", action="store_true",
                        help="Render with the legacy single obsidian stage instead of the A1-A8 archetype templates.")
    parser.add_argument("--annotate-manifests", action="store_true",
                        help="Offline: stamp archetype metadata onto the existing manifest.json and exit (no render).")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.annotate_manifests:
        return annotate_manifest(out_dir / "manifest.json")

    # Probe allowed ComfyUI host safely (read-only /queue check)
    comfy_idle, comfy_msg = check_comfy_queue(args.comfy_host)
    print(f"[comfy-preflight] {comfy_msg}")
    if args.backend == "h3" and not comfy_idle:
        print("[comfy-preflight] host not idle — aborting H3 submit without disturbing active jobs.")
        return 2

    selected_slugs = {s.strip() for s in args.only.split(",") if s.strip()}
    selected = [v for v in VIDEOS_SPEC if not selected_slugs or v["slug"] in selected_slugs]
    if not selected:
        print(f"No video matched slug={args.only!r}", file=sys.stderr)
        return 1

    # Upsert-merge into any existing manifest so partial runs never drop entries.
    manifest_path = out_dir / "manifest.json"
    entries: Dict[str, Dict[str, object]] = {}
    order: List[str] = []
    if manifest_path.exists():
        try:
            for old in json.loads(manifest_path.read_text(encoding="utf-8")):
                old_slug = str(old.get("slug", ""))
                if old_slug and old_slug not in entries:
                    entries[old_slug] = dict(old)
                    order.append(old_slug)
        except (json.JSONDecodeError, OSError, AttributeError):
            entries, order = {}, []
    spec_by_slug = {str(v["slug"]): v for v in VIDEOS_SPEC}
    for old_slug in order:
        old_spec = spec_by_slug.get(old_slug)
        if old_spec:
            entries[old_slug].setdefault("title", str(old_spec["title"]))
            entries[old_slug].setdefault("deep_dive", str(old_spec.get("deep_dive", "")))
    for spec in selected:
        slug = str(spec["slug"])
        out_mp4 = out_dir / f"{slug}.mp4"
        out_webp = out_dir / f"{slug}.webp"
        archetype = None if args.legacy_template else ARCH_REG.archetype_for_slug(slug)
        if archetype is None and not args.legacy_template:
            print(f"[error] {slug}: no archetype in the registry (use --legacy-template to bypass)", file=sys.stderr)
            return 1
        meta = ARCH_REG.metadata_for_slug(slug) or {}
        seed = int(meta.get("seed", 0))
        h3_payload = build_h3_background_prompt(slug, legacy=args.legacy_template)
        used_backend = "playwright-motion-graphics"

        if args.backend == "ffmpeg":
            render_with_ffmpeg_fallback(spec, out_mp4, out_webp, archetype)
            used_backend = "ffmpeg-fallback"
        else:
            try:
                render_with_playwright_ffmpeg(spec, out_mp4, out_webp, archetype=archetype, seed=seed)
            except Exception as exc:  # noqa: BLE001
                print(f"[warn] motion-graphics render failed ({exc}); using ffmpeg fallback.")
                render_with_ffmpeg_fallback(spec, out_mp4, out_webp, archetype)
                used_backend = "ffmpeg-fallback"

        size_mp4 = out_mp4.stat().st_size
        size_webp = out_webp.stat().st_size
        print(f"[ok] {out_mp4.name}: {size_mp4:,} B | {out_webp.name}: {size_webp:,} B | backend={used_backend} | archetype={archetype or 'legacy'}")
        entry = {
            "slug": slug,
            "title": str(spec["title"]),
            "description": str(spec.get("description", "")),
            "mp4": out_mp4.name,
            "mp4_bytes": size_mp4,
            "poster": out_webp.name,
            "poster_bytes": size_webp,
            "duration_s": 30.0,
            "deep_dive": str(spec.get("deep_dive", "")),
            "backend_used": used_backend,
            "h3_hook_ready": bool(h3_payload.get("prompt_text")),
            "h3_preflight": comfy_msg,
            "h3_prompt_spec": h3_payload,
        }
        if archetype:
            annotate_entry(entry, rendered_with_archetype=True)
        entries[slug] = entry
        if slug not in order:
            order.append(slug)

    manifest_path.write_text(json.dumps([entries[s] for s in order], indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
