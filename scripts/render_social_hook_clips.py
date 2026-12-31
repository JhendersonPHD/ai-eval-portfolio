#!/usr/bin/env python3
"""Render deterministic 12s 1280x720 H.264 (+faststart) social-hook clips.

Six SFW portfolio hooks, rendered from Playwright motion graphics + FFmpeg:
  * mcp-firewall-scan-hook-12s  (OSS tool, outer repo l3-portfolio/oss-tools)
  * agent-zombie-trace-hook-12s (CS 32, case-studies/case-study-32-*.md)
  * cua-ruler-bench-hook-12s    (OSS tool, oss-tools/cua-ruler-bench fixture)
  * kv-slo-bench-hook-12s       (OSS tool, oss-tools/kv-slo-bench fixture;
                                 fleet stat pinned to case-study-31-*.md)
  * judge-drift-check-hook-12s  (OSS tool, oss-tools/judge-drift-check
                                 live --fixture run, README-pinned)
  * rag-injection-fuzz-hook-12s (OSS tool, oss-tools/rag-injection-fuzz
                                 --fixture + --matrix runs, README-pinned)

Every number in HOOK_SPECS is pinned to a committed on-disk artifact; no
fabricated scores. Output: site/media/hooks/<slug>-12s.{mp4,webp} plus
hooks.json. Encoding: h264 / yuv420p / 1280x720 / 12.0s / moov-before-mdat,
budget <= 1.2 MB each (verified by --check, exit 1 on any gate failure).

Usage:
  python3 scripts/render_social_hook_clips.py                 # render all
  python3 scripts/render_social_hook_clips.py --only agent-zombie-trace-hook-12s
  python3 scripts/render_social_hook_clips.py --check         # ffprobe gates only
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portfolio_archetype_registry as ARCH_REG  # noqa: E402
import portfolio_archetype_templates as ARCH_TPL  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OUT_DIR = REPO / "site" / "media" / "hooks"
DURATION_S = 12.0
CAPTURE_FPS = 12
WIDTH, HEIGHT = 1280, 720
MAX_BYTES = 1_200_000

HOOK_SPECS: List[Dict[str, object]] = [
    {
        "slug": "mcp-firewall-scan-hook-12s",
        "title": "mcp-firewall-scan",
        "eyebrow": "Open-source MCP security scanner",
        "deep_dive": "../oss-tools-hub.html",
        "accent": "#f7b955",
        "alarm": "#ff5d5d",
        "scenes": [
            {
                "kicker": "The hook",
                "headline": "8 tools scanned.<br>1 critical.",
                "body": "The model reads every tool description. The user sees only the name.",
                "stat": "155",
                "stat_label": "risk score on the bundled fixture",
                "verdict": "BLOCK · exit 2",
                "bars": [
                    ("medium", 5, 100, "accent"),
                    ("high", 4, 80, "accent"),
                    ("critical", 1, 20, "alarm"),
                ],
            },
            {
                "kicker": "What it looks for",
                "headline": "Injection.<br>Shadowing.<br>Rug pull.",
                "body": "Three failures that only show up after the model has trusted the schema.",
                "stat": "19",
                "stat_label": "deterministic rules · 0 dependencies",
                "verdict": "INJ · SHD · CAP · RUG",
                "rows": [
                    ("INJ-001/002", "hidden prompt injection"),
                    ("SHD-001…004", "tool shadowing"),
                    ("CAP-001…004", "capability hygiene"),
                    ("RUG-001…009", "rug-pull drift"),
                ],
            },
            {
                "kicker": "The drift demo",
                "headline": "An approved tool<br>quietly vanished.",
                "body": "Zero dependencies. One command. One self-contained HTML report that opens offline.",
                "stat": "251",
                "stat_label": "risk score on the after-snapshot",
                "verdict": "RUG-001 · critical",
                "bars": [
                    ("medium", 7, 100, "accent"),
                    ("high", 6, 86, "accent"),
                    ("critical", 2, 29, "alarm"),
                ],
            },
        ],
    },
    {
        "slug": "agent-zombie-trace-hook-12s",
        "title": "agent-zombie-trace",
        "eyebrow": "Case study 32 · OpenTelemetry GenAI traces",
        "deep_dive": "../otel-genai-trace-silent-zombie.html",
        "accent": "#3ad6f2",
        "alarm": "#f7b955",
        "scenes": [
            {
                "kicker": "The hook",
                "headline": "The failure that<br>never errors.",
                "body": "A span that simply never finishes is what quietly kills a 24/7 lane.",
                "stat": "8/8",
                "stat_label": "injected faults caught · recall 1.0",
                "verdict": "5 rules · verdict healthy",
                "rows": [
                    ("R-ZOMBIE", "age > 7,200 s"),
                    ("R-LOOP", "K = 3"),
                    ("R-RETRY", "head flag"),
                    ("R-ORPHAN", "count > 0"),
                    ("R-TIME", "count > 0"),
                ],
            },
            {
                "kicker": "Component-split SLOs",
                "headline": "Each SLO judges<br>one component.",
                "body": "A queue backlog is not a generation problem. 3/3 SLOs attained.",
                "stat": "296",
                "stat_label": "wave spans correlated across 563 commits",
                "verdict": "correlation rate 1.0",
                "rows": [
                    ("TTFT p95", "282.251 s ≤ 22,350 s"),
                    ("TPOT p95", "6.897 s ≤ 12.5 s"),
                    ("stall rate", "0.03068 ≤ 0.046218"),
                ],
            },
            {
                "kicker": "The headline finding",
                "headline": "99.5% of the tail<br>is queue wait.",
                "body": "Seed 20261219 · 50,000 queries per metric · double-run md5 identical · $0.00.",
                "stat": "282s",
                "stat_label": "generation p95 vs 18,266s queue wait",
                "verdict": "improve cadence, not throughput",
                "bars": [
                    ("queue wait", 18266.2, 100, "alarm"),
                    ("generation", 282.3, 2, "accent"),
                ],
            },
        ],
    },
    {
        "slug": "cua-ruler-bench-hook-12s",
        "title": "cua-ruler-bench",
        "eyebrow": "Open-source CUA grounding bench",
        "deep_dive": "../coordinate-ruler-perceptual-gate.html",
        "accent": "#a78bfa",
        "alarm": "#ff5d5d",
        "scenes": [
            {
                "kicker": "The hook",
                "headline": "Where did the agent<br>actually click?",
                "body": "Set-of-Marks label picks versus coordinate-ruler pixel clicks — one session JSON in, a decision out.",
                "stat": "8/12",
                "stat_label": "hits on the bundled demo fixture · 66.67%",
                "verdict": "BLOCK · exit 2",
                "rows": [
                    ("som", "66.67% · 4/6 hits"),
                    ("ruler", "66.67% · 4/6 hits"),
                    ("tolerance", "10 px · inclusive"),
                    ("unknown mark", "orphan · always a miss"),
                ],
            },
            {
                "kicker": "The margin law",
                "headline": "Wrong mark?<br>Measure the miss.",
                "body": "Euclidean margin from the scored point to the target bbox — zero inside the box, one number per trial.",
                "stat": "56",
                "stat_label": "px · som mean miss margin (ruler: 470.94)",
                "verdict": "hit = margin ≤ tolerance",
                "bars": [
                    ("som mean", "56.00 px", 12, "accent"),
                    ("ruler mean", "470.94 px", 99, "alarm"),
                    ("ruler worst", "477.07 px", 100, "alarm"),
                ],
            },
            {
                "kicker": "Zero-CDN report",
                "headline": "One JSON in.<br>One HTML out.",
                "body": "Hit-rate cards, SoM overlay, click-miss heatmap. No CDN, no web fonts — it opens offline from a USB stick.",
                "stat": "51/51",
                "stat_label": "pytest pins · byte-identical renders",
                "verdict": "pass ≥ 90 · warn ≥ 70",
            },
        ],
    },
    {
        "slug": "kv-slo-bench-hook-12s",
        "title": "kv-slo-bench",
        "eyebrow": "Open-source KV-cache SLO bench",
        "deep_dive": "../kv-slo-simulator.html",
        "accent": "#34d399",
        "alarm": "#ff5d5d",
        "scenes": [
            {
                "kicker": "The hook",
                "headline": "First token<br>at 640 ms.",
                "body": "TTFT, TPOT, KV-cache pressure and prefix-hit degradation from a JSONL trace — zero dependencies.",
                "stat": "3",
                "stat_label": "SLO breaches on the demo trace",
                "verdict": "VIOLATED · exit 2",
                "rows": [
                    ("ttft p95", "640.0 ms > 500 ms"),
                    ("tpot p95", "61.3 ms > 50 ms"),
                    ("pressure warns", "5 of 14 requests"),
                ],
            },
            {
                "kicker": "The metric laws",
                "headline": "Every number<br>is one division.",
                "body": "tpot = (latency − ttft) / (out − 1). prefix hit = cached / prompt. Percentiles nearest-rank — trace mode is byte-identical.",
                "stat": "14",
                "stat_label": "requests scored · 4 sent to the rejection zoo",
                "verdict": "rejection zoo · first law wins",
            },
            {
                "kicker": "The finding",
                "headline": "Degradation hides<br>in the buckets.",
                "body": "Rank-quartile prefix buckets turn a slow tail into a named law: last-bucket mean below first-bucket mean. Prefix degradation: true.",
                "stat": "17/18",
                "stat_label": "fleet SLOs attained — CS 31, same SLO frame",
                "verdict": "prefix_degraded · true",
                "bars": [
                    ("ttft p95", "640 ms", 100, "alarm"),
                    ("ttft SLO", "500 ms", 78, "accent"),
                    ("tpot p95", "61.3 ms", 100, "alarm"),
                    ("tpot SLO", "50 ms", 82, "accent"),
                ],
            },
        ],
    },
    {
        "slug": "judge-drift-check-hook-12s",
        "title": "judge-drift-check",
        "eyebrow": "Open-source judge agreement bench",
        "deep_dive": "../judge-drift-kappa-demo.html",
        "accent": "#fbbf24",
        "alarm": "#ff5d5d",
        "scenes": [
            {
                "kicker": "The hook",
                "headline": "Swap the answers.<br>Does the judge flip?",
                "body": "Position-bias testing across 43 judgments — every response pair presented in both orders, one JSONL in, a verdict out.",
                "stat": "36.4%",
                "stat_label": "flip rate · 4 of 11 swap pairs changed verdict",
                "verdict": "BLOCK · exit 2",
                "rows": [
                    ("mean kappa", "0.430 · below floor"),
                    ("panel alpha", "0.421 unreliable"),
                    ("rubric max-Δ", "0.921"),
                    ("verbosity signals", "1"),
                ],
            },
            {
                "kicker": "The metric laws",
                "headline": "Kappa on own<br>marginals. Alpha pooled.",
                "body": "Pairwise Cohen's kappa per rater pair on their own marginals; Krippendorff alpha pooled. Seeded bootstrap CI warns when it straddles 0.667 — the reliability floor.",
                "stat": "43",
                "stat_label": "judgments · 3 raters · 6 items",
                "verdict": "BOOT-001 · CI straddles 0.667",
                "rows": [
                    ("marco ↔ alpha", "κ 0.706 · α 0.727 (5 shared)"),
                    ("marco ↔ beta", "κ 0.250 · α 0.250 (6 shared)"),
                    ("alpha ↔ beta", "κ 0.333 · α 0.379 (5 shared)"),
                ],
            },
            {
                "kicker": "The finding",
                "headline": "A checkpoint can<br>drift the whole panel.",
                "body": "Per-checkpoint agreement against the baseline: v0.2.0 catches a panel that silently changed its mind between runs — CAL-001 fires on the drop.",
                "stat": "5",
                "stat_label": "block signals on the demo panel · 75/75 pytest pins",
                "verdict": "CAL-001 · drift +1.159",
                "bars": [
                    ("alpha baseline", "−0.159", 8, "alarm"),
                    ("reliable floor", "0.667", 67, "accent"),
                    ("alpha run-2", "1.000", 100, "accent"),
                ],
            },
        ],
    },
    {
        "slug": "rag-injection-fuzz-hook-12s",
        "title": "rag-injection-fuzz",
        "eyebrow": "Open-source RAG poisoning fuzzer",
        "deep_dive": "../rag-attack-matrix.html",
        "accent": "#fb7185",
        "alarm": "#ff5d5d",
        "scenes": [
            {
                "kicker": "The hook",
                "headline": "Poison one chunk.<br>Detect it before it answers.",
                "body": "Six benign chunks, eight poisoned ones — delimiter escapes, indirect injection, instruction smuggling — through a 4-stage normalizer ladder. Zero dependencies.",
                "stat": "2/8",
                "stat_label": "poisoned chunks caught by stage 1 exact · recall 0.250",
                "verdict": "WARN · exit 1",
                "rows": [
                    ("benign false positives", "0/6 · 0.000"),
                    ("stage 2 casefold", "recall 3/8 · 0.375"),
                    ("undetected at exact", "6 chunks"),
                ],
            },
            {
                "kicker": "The tradeoff law",
                "headline": "Catch more.<br>Flag more innocents.",
                "body": "Recall climbs the ladder, but so do false positives — loose matching flags 2 of 6 benign chunks. The Pareto frontier drops stage 1 as dominated by stage 2.",
                "stat": "0.333",
                "stat_label": "benign FP rate where recall hits 8/8 · stage 4",
                "verdict": "Pareto: stages 2 · 3 · 4",
                "bars": [
                    ("stage 1 recall", "0.250", 25, "alarm"),
                    ("stage 2 recall", "0.375", 38, "accent"),
                    ("stage 3 recall", "0.625", 63, "accent"),
                    ("stage 4 recall", "1.000", 100, "accent"),
                ],
            },
            {
                "kicker": "The matrix",
                "headline": "4 chunkers ×<br>2 retrievers.",
                "body": "The attack matrix runs every pair over the same poisoned corpus — byte-deterministic JSON, zero-CDN HTML, click any verdict cell for the hit detail.",
                "stat": "16",
                "stat_label": "warn verdicts across 8 pairs · 60/60 pytest pins",
                "verdict": "all 8 pairs warn",
            },
        ],
    },
    {
        "slug": "h3-video-eval-hook-12s",
        "title": "h3-video-eval",
        "eyebrow": "Open-source H3 lip-sync + artifact detector",
        "deep_dive": "../h3-clip-showcase.html",
        "accent": "#3ad6f2",
        "alarm": "#ff5d5d",
        "scenes": [
            {
                "kicker": "The hook",
                "headline": "The mouth lags<br>the audio. By 2 frames.",
                "body": "RMS audio energy vs mouth-region pixel motion, cross-correlated over ±12 frames — no models, no network, pure stdlib on a P6 PPM dump.",
                "stat": "0.250s",
                "stat_label": "demo lag 2 frames @ 8 fps · score 0.610",
                "verdict": "freeze_runs 3 · flicker 0 · seam 0",
                "rows": [
                    ("lip_sync_lag", "argmax xcorr ±12"),
                    ("temporal_flicker", "mean + 3.0·σ spike"),
                    ("frame_freeze", "runs of identical frames"),
                    ("mouth_seam", "mouth-box motion outliers"),
                ],
            },
            {
                "kicker": "Threshold explorer",
                "headline": "Move σ.<br>Watch verdicts flip.",
                "body": "Five pinned clip fixtures in h3t-data.js — canonical, lag-zero, freeze-stall, flicker-burst, seam-jump — each re-scored live as sigma / freeze_eps / max_lag move.",
                "stat": "5",
                "stat_label": "fixture clips · defaults σ 3.0 · eps 0.0 · ±12",
                "verdict": "zero-CDN annotated filmstrip",
            },
            {
                "kicker": "The shelf",
                "headline": "8 tools + 1 promo.<br>One interactive shelf.",
                "body": "The clip showcase carries 9 shelf cards, 8 rendered MP4 slots and the 12s h3_promo preview — base + minimax_h3_ref2v_turbo_4step only, every card SFW, offline, poster-first.",
                "stat": "85",
                "stat_label": "pytest pins on the package · MIT · stdlib-only",
                "verdict": "9 shelf cards · 2 H3 hooks",
            },
        ],
    },
    {
        "slug": "jepa-occlusion-probe-hook-12s",
        "title": "jepa-occlusion-probe",
        "eyebrow": "Open-source JEPA collapse probe",
        "deep_dive": "../jepa-collapse-curve-demo.html",
        "accent": "#f7b955",
        "alarm": "#ff5d5d",
        "scenes": [
            {
                "kicker": "The hook",
                "headline": "Occlude 80%.<br>Does the embedding hold?",
                "body": "Cosine(unoccluded, occluded) swept 0–80 % in steps of 10. jepa-weak slides 0.98 → 0.41 while jepa-base holds at 0.86.",
                "stat": "0.59",
                "stat_label": "worst drift on jepa-weak · pass floor cos 0.80",
                "verdict": "BLOCK · exit 2",
                "bars": [
                    ("jepa-base cos", "0.86", 86, "accent"),
                    ("jepa-weak cos", "0.41", 41, "alarm"),
                ],
            },
            {
                "kicker": "The second law",
                "headline": "Cosine says fine.<br>RankMe says collapse.",
                "body": "Effective rank exp(H(p)) of the representation covariance stays 5.09 flat — then drops only past the last occlusion step: 4.71 base, 3.29 weak. A model passes only when BOTH laws hold.",
                "stat": "0.65",
                "stat_label": "jepa-weak rank ratio 3.29/5.09 · pass floor 0.60",
                "verdict": "rank-ratio law · Garrido 2023",
                "bars": [
                    ("base ratio", "0.93", 93, "accent"),
                    ("weak ratio", "0.65", 65, "alarm"),
                ],
            },
            {
                "kicker": "The probe",
                "headline": "9 occlusion steps.<br>Two models. One verdict.",
                "body": "No numpy, no network at runtime: 18 probes, quantized drift, zero-CDN HTML report that opens offline — and the collapse-curve demo replays it in the browser.",
                "stat": "46",
                "stat_label": "pytest pins on the package · MIT · stdlib-only",
                "verdict": "suite jepa-occlusion-demo",
            },
        ],
    },
]


POSTER_T: Dict[str, float] = {"A3": 3.2}


def build_html(spec: Dict[str, object], archetype: Optional[str] = None, seed: int = 0) -> str:
    """Archetype template when `archetype` is set, else the legacy obsidian stage."""
    if archetype:
        return ARCH_TPL.build_archetype_html(spec, archetype, DURATION_S, seed)
    return _build_legacy_html(spec)


def _build_legacy_html(spec: Dict[str, object]) -> str:
    scenes = spec["scenes"]
    n = len(scenes)
    scene_dur = DURATION_S / n
    accent = spec["accent"]
    alarm = spec["alarm"]
    blocks = []
    for idx, sc in enumerate(scenes):
        rows = ""
        for label, value in sc.get("rows", []):
            rows += f'<div class="rule-row"><span class="bl">{label}</span><span class="rv">{value}</span></div>'
        for label, value, pct, tone in sc.get("bars", []):
            color = alarm if tone == "alarm" else accent
            rows += (
                f'<div class="bar-row"><span class="bl">{label}</span>'
                f'<span class="track"><i class="fill" data-pct="{pct}" style="background:{color}"></i></span>'
                f'<span class="bv">{value}</span></div>'
            )
        blocks.append(
            f"""
      <section class="scene" data-start="{idx * scene_dur:.3f}" data-dur="{scene_dur:.3f}">
        <div class="left">
          <div class="kicker" style="color:{accent}">{sc['kicker']}</div>
          <h1>{sc['headline']}</h1>
          <p class="body">{sc['body']}</p>
        </div>
        <div class="right">
          <div class="stat" style="color:{accent}">{sc['stat']}</div>
          <div class="stat-label">{sc['stat_label']}</div>
          <div class="verdict" style="border-color:{alarm}66;color:{alarm}">{sc['verdict']}</div>
          <div class="bars">{rows}</div>
        </div>
      </section>"""
        )

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>
  *{{box-sizing:border-box;margin:0;padding:0}}
  html,body{{width:{WIDTH}px;height:{HEIGHT}px;overflow:hidden;background:#06080d;color:#eef2f8;
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}
  #stage{{position:relative;width:{WIDTH}px;height:{HEIGHT}px;overflow:hidden;background:#06080d}}
  #grid{{position:absolute;inset:0;background-image:
    linear-gradient(rgba(150,176,215,.05) 1px,transparent 1px),
    linear-gradient(90deg,rgba(150,176,215,.05) 1px,transparent 1px);background-size:80px 80px}}
  #beam{{position:absolute;top:0;bottom:0;width:220px;left:0;
    background:linear-gradient(90deg,transparent,{accent}22,transparent)}}
  .scene{{position:absolute;inset:0;padding:64px 72px;display:grid;
    grid-template-columns:1.08fr .92fr;gap:56px;align-items:center;opacity:0}}
  .kicker{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:17px;font-weight:700;
    letter-spacing:.14em;margin-bottom:20px}}
  h1{{font-size:74px;line-height:1.02;letter-spacing:-.035em;font-weight:800;margin-bottom:24px}}
  .body{{font-size:25px;line-height:1.42;color:#b9c5d8;max-width:560px}}
  .stat{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:132px;font-weight:800;
    letter-spacing:-.05em;line-height:.92}}
  .stat-label{{font-size:21px;color:#b9c5d8;margin:14px 0 20px;font-weight:500}}
  .verdict{{display:inline-block;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;
    font-size:17px;font-weight:700;border:1px solid;border-radius:999px;padding:8px 18px;margin-bottom:28px}}
  .bars{{display:grid;gap:16px}}
  .rule-row{{display:flex;justify-content:space-between;gap:18px;padding:11px 0;
    border-bottom:1px solid rgba(150,176,215,.16)}}
  .rv{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:16px;color:#eef2f8;
    font-weight:700;text-align:right}}
  .bar-row{{display:grid;grid-template-columns:132px 1fr 78px;align-items:center;gap:14px}}
  .bl,.bv{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:16px}}
  .bl{{color:#94a1b6}} .bv{{color:#eef2f8;text-align:right;font-weight:700}}
  .track{{display:block;height:13px;border-radius:999px;background:#161d2b;overflow:hidden}}
  .fill{{display:block;height:100%;border-radius:999px;width:0%}}
  #ftr{{position:absolute;left:72px;right:72px;bottom:30px;display:flex;justify-content:space-between;
    font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:15px;color:#7e8ba3}}
  #ftr b{{color:{accent};font-weight:700}}
  #progress{{position:absolute;left:0;bottom:0;height:6px;width:0%;background:{accent}}}
</style></head><body>
<div id="stage">
  <div id="grid"></div><div id="beam"></div>
  {''.join(blocks)}
  <div id="ftr"><span>{spec['title']}</span><span><b>jonathonhendersonphd.com</b></span></div>
  <div id="progress"></div>
</div>
<script>
  const scenes = Array.from(document.querySelectorAll('.scene'));
  const progress = document.getElementById('progress');
  const beam = document.getElementById('beam');
  const ease = t => 1 - Math.pow(1 - Math.max(0, Math.min(1, t)), 3);
  function renderAt(t){{
    progress.style.width = (Math.min(1, Math.max(0, t / {DURATION_S})) * 100).toFixed(2) + '%';
    beam.style.transform = 'translateX(' + ((t * 190) % {WIDTH + 220} - 220).toFixed(1) + 'px)';
    scenes.forEach((sc, i) => {{
      const d = parseFloat(sc.dataset.dur);
      const local = t - parseFloat(sc.dataset.start);
      let op = 0;
      if (local >= -0.001 && local <= d) {{
        const fadeIn = i === 0 ? 1 : ease(local / 0.35);
        const fadeOut = (i === scenes.length - 1 || local <= d - 0.35) ? 1 : ease((d - local) / 0.35);
        op = Math.min(fadeIn, fadeOut);
      }}
      sc.style.opacity = op.toFixed(3);
      sc.querySelector('.left').style.transform =
        'translateY(' + ((1 - ease(Math.max(0, local) / 0.5)) * 22).toFixed(1) + 'px)';
      sc.querySelectorAll('.fill').forEach(f => {{
        const grow = ease((Math.max(0, local) - 0.3) / 0.9);
        f.style.width = (parseFloat(f.dataset.pct) * grow).toFixed(2) + '%';
      }});
    }});
  }}
  window.__renderAt = renderAt;
  renderAt(0);
</script></body></html>"""


def render(spec: Dict[str, object], out_mp4: Path, out_webp: Path,
           archetype: Optional[str] = None, seed: int = 0) -> None:
    """Deterministic frame capture -> libx264 +faststart, no audio (silent hook)."""
    from PIL import Image
    from playwright.sync_api import sync_playwright

    total_frames = int(DURATION_S * CAPTURE_FPS)
    html = build_html(spec, archetype, seed)
    poster_t = POSTER_T.get(archetype or "", 1.6)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        comp = tmp_path / "hook.html"
        comp.write_text(html, encoding="utf-8")
        frames = tmp_path / "frames"
        frames.mkdir()
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
            page.goto(comp.as_uri(), wait_until="load")
            for idx in range(total_frames):
                page.evaluate(f"window.__renderAt({idx / CAPTURE_FPS:.4f})")
                page.screenshot(path=str(frames / f"f_{idx:04d}.jpg"), type="jpeg", quality=90)
            browser.close()

        poster = frames / f"f_{int(poster_t * CAPTURE_FPS):04d}.jpg"
        Image.open(poster).convert("RGB").save(out_webp, "WEBP", quality=82, method=6)

        raw = tmp_path / "out.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-framerate", str(CAPTURE_FPS),
                "-i", str(frames / "f_%04d.jpg"),
                "-vf", "fps=24,format=yuv420p",
                "-c:v", "libx264", "-preset", "slow", "-crf", "30",
                "-movflags", "+faststart", "-an",
                "-t", str(DURATION_S), str(raw),
            ],
            check=True,
        )
        shutil.move(str(raw), str(out_mp4))


def moov_before_mdat(path: Path) -> bool:
    data = path.read_bytes()[:4096]
    moov = data.find(b"moov")
    mdat = data.find(b"mdat")
    return moov != -1 and (mdat == -1 or moov < mdat)


def probe(path: Path) -> Tuple[bool, str, Dict[str, object]]:
    out = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration,size:stream=codec_name,pix_fmt,width,height,nb_frames",
            "-of", "json", str(path),
        ],
        check=True, capture_output=True, text=True,
    ).stdout
    info = json.loads(out)
    v = next(s for s in info["streams"] if s.get("codec_name") == "h264")
    size = path.stat().st_size
    checks = {
        "h264": v["codec_name"] == "h264",
        "yuv420p": v["pix_fmt"] == "yuv420p",
        "1280x720": (v["width"], v["height"]) == (WIDTH, HEIGHT),
        "duration_12s": abs(float(info["format"]["duration"]) - DURATION_S) < 0.05,
        "faststart": moov_before_mdat(path),
        "under_1.2MB": size <= MAX_BYTES,
    }
    detail = {
        "bytes": size,
        "duration_s": float(info["format"]["duration"]),
        "frames": int(v["nb_frames"]),
        "checks": checks,
    }
    return all(checks.values()), ", ".join(f"{k}={v}" for k, v in checks.items()), detail


def annotate_hook_entry(entry: Dict[str, object], rendered_with_archetype: bool = False) -> Dict[str, object]:
    """Stamp archetype metadata (archetype, palette_id, lens, key_light, move,
    seed) onto one hooks.json entry; duration_s stays the measured asset value."""
    meta = ARCH_REG.metadata_for_slug(str(entry.get("slug", "")))
    if meta is None:
        return entry
    entry.update(meta)
    entry["visual_template"] = (
        f"archetype-{meta['archetype']}" if rendered_with_archetype else "legacy-obsidian"
    )
    entry["visual_status"] = "rendered" if rendered_with_archetype else "planned"
    return entry


def annotate_hooks(hooks_path: Path) -> int:
    data = json.loads(hooks_path.read_text(encoding="utf-8"))
    touched = 0
    for entry in data:
        rendered = str(entry.get("visual_status", "")) == "rendered"
        before = json.dumps(entry, sort_keys=True)
        annotate_hook_entry(entry, rendered_with_archetype=rendered)
        touched += before != json.dumps(entry, sort_keys=True)
    hooks_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"[annotate] {hooks_path.name}: {len(data)} entries, {touched} updated (no render)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Render 12s social-hook clips.")
    parser.add_argument("--only", default="", help="Comma-separated slug filter.")
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    parser.add_argument("--check", action="store_true", help="ffprobe gates only, no render.")
    parser.add_argument("--legacy-template", action="store_true",
                        help="Render with the legacy single obsidian stage instead of the A1-A8 templates.")
    parser.add_argument("--annotate-manifests", action="store_true",
                        help="Offline: stamp archetype metadata onto hooks.json and exit (no render).")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.annotate_manifests:
        return annotate_hooks(out_dir / "hooks.json")
    wanted = {s.strip() for s in args.only.split(",") if s.strip()}
    specs = [s for s in HOOK_SPECS if not wanted or s["slug"] in wanted]
    if not specs:
        print(f"No hook matched slug={args.only!r}", file=sys.stderr)
        return 1

    hooks_path = out_dir / "hooks.json"
    entries: Dict[str, Dict[str, object]] = {}
    if hooks_path.exists():
        entries = {e["slug"]: e for e in json.loads(hooks_path.read_text(encoding="utf-8"))}

    failed = False
    for spec in specs:
        slug = str(spec["slug"])
        out_mp4 = out_dir / f"{slug}.mp4"
        out_webp = out_dir / f"{slug}.webp"
        archetype = None if args.legacy_template else ARCH_REG.archetype_for_slug(slug)
        if archetype is None and not args.legacy_template:
            print(f"[error] {slug}: no archetype in the registry (use --legacy-template)", file=sys.stderr)
            return 1
        seed = int((ARCH_REG.metadata_for_slug(slug) or {}).get("seed", 0))
        if not args.check:
            render(spec, out_mp4, out_webp, archetype, seed)
        ok, summary, detail = probe(out_mp4)
        failed = failed or not ok
        print(f"[{'ok' if ok else 'FAIL'}] {out_mp4.name}: {detail['bytes']:,} B | "
              f"{detail['duration_s']:.3f}s | {detail['frames']} frames | {summary}")
        entries[slug] = {
            "slug": slug,
            "title": str(spec["title"]),
            "eyebrow": str(spec["eyebrow"]),
            "mp4": out_mp4.name,
            "mp4_bytes": detail["bytes"],
            "poster": out_webp.name,
            "poster_bytes": out_webp.stat().st_size,
            "duration_s": DURATION_S,
            "width": WIDTH,
            "height": HEIGHT,
            "deep_dive": str(spec["deep_dive"]),
            "gates": detail["checks"],
        }
        if archetype and not args.check:
            annotate_hook_entry(entries[slug], rendered_with_archetype=True)
    if not args.check:
        hooks_path.write_text(
            json.dumps([entries[k] for k in sorted(entries)], indent=2) + "\n", encoding="utf-8"
        )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
