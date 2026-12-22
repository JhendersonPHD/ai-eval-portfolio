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


def build_h3_background_prompt(slug: str) -> Dict[str, object]:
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


def _build_hyperframes_html(spec: Dict[str, object]) -> str:
    scenes = spec["scenes"]
    scenes_html = []
    for idx, sc in enumerate(scenes):
        start = idx * 7.5
        dur = 7.5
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
            <span class="chip">0{idx+1} / 04</span>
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


def render_with_playwright_ffmpeg(spec: Dict[str, object], out_mp4: Path, out_webp: Path, fps: int = 12) -> None:
    """Render deterministic 30.0s kinetic HTML motion-graphics via Chromium + FFmpeg."""
    from playwright.sync_api import sync_playwright
    from PIL import Image

    total_frames = 30 * fps
    html_content = _build_hyperframes_html(spec)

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
        poster_src = frames_dir / f"f_{min(total_frames - 1, int(2.4 * fps)):04d}.jpg"
        Image.open(poster_src).convert("RGB").save(out_webp, "WEBP", quality=82, method=6)

        # Encode crisp 30.0s H.264 MP4 (+faststart) with gentle ambient stereo bed
        raw_mp4 = tmp_path / "out.mp4"
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-framerate", str(fps),
            "-i", str(frames_dir / "f_%04d.jpg"),
            "-f", "lavfi", "-i",
            "aevalsrc=0.018*sin(2*PI*196*t)+0.012*sin(2*PI*293.66*t)+0.008*sin(2*PI*392*t):s=48000:d=30",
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


def render_with_ffmpeg_fallback(spec: Dict[str, object], out_mp4: Path, out_webp: Path) -> None:
    """Pure FFmpeg fallback when headless Chromium/HyperFrames is unavailable."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_mp4 = Path(tmp) / "fallback.mp4"
        title = str(spec["title"]).replace(":", r"\:").replace("'", "")
        sub = str(spec["subtitle"]).replace(":", r"\:").replace("'", "")
        vf = (
            f"drawbox=x=48:y=48:w=1184:h=624:color=0x3ee0a8@0.35:t=2,"
            f"drawtext=text='{title}':fontcolor=0xeef2f8:fontsize=38:x=(w-text_w)/2:y=300,"
            f"drawtext=text='{sub}':fontcolor=0x3ad6f2:fontsize=22:x=(w-text_w)/2:y=370"
        )
        subprocess.run([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "color=c=0x07090e:s=1280x720:d=30:r=30",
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 30s AI-eval portfolio overview videos.")
    parser.add_argument("--backend", choices=("auto", "h3", "hyperframes", "ffmpeg"), default="auto")
    parser.add_argument("--comfy-host", default=os.environ.get("COMFY_HOST", ""), help="Optional ComfyUI host:port (set via COMFY_HOST).")
    parser.add_argument("--only", default="", help="Optional slug filter (comma-separated list).")
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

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
        h3_payload = build_h3_background_prompt(slug)
        used_backend = "playwright-motion-graphics"

        if args.backend == "ffmpeg":
            render_with_ffmpeg_fallback(spec, out_mp4, out_webp)
            used_backend = "ffmpeg-fallback"
        else:
            try:
                render_with_playwright_ffmpeg(spec, out_mp4, out_webp)
            except Exception as exc:  # noqa: BLE001
                print(f"[warn] motion-graphics render failed ({exc}); using ffmpeg fallback.")
                render_with_ffmpeg_fallback(spec, out_mp4, out_webp)
                used_backend = "ffmpeg-fallback"

        size_mp4 = out_mp4.stat().st_size
        size_webp = out_webp.stat().st_size
        print(f"[ok] {out_mp4.name}: {size_mp4:,} B | {out_webp.name}: {size_webp:,} B | backend={used_backend}")
        entry = {
            "slug": slug,
            "title": str(spec["title"]),
            "mp4": out_mp4.name,
            "mp4_bytes": size_mp4,
            "poster": out_webp.name,
            "poster_bytes": size_webp,
            "duration_s": 30.0,
            "deep_dive": str(spec.get("deep_dive", "")),
            "backend_used": used_backend,
            "h3_hook_ready": True,
            "h3_preflight": comfy_msg,
            "h3_prompt_spec": h3_payload,
        }
        entries[slug] = entry
        if slug not in order:
            order.append(slug)

    manifest_path.write_text(json.dumps([entries[s] for s in order], indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
