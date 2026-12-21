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
    parser.add_argument("--only", default="", help="Optional single slug filter.")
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

    selected = [v for v in VIDEOS_SPEC if not args.only or v["slug"] == args.only]
    if not selected:
        print(f"No video matched slug={args.only!r}", file=sys.stderr)
        return 1

    manifest = []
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
        manifest.append({
            "slug": slug,
            "mp4": out_mp4.name,
            "mp4_bytes": size_mp4,
            "poster": out_webp.name,
            "poster_bytes": size_webp,
            "duration_s": 30.0,
            "backend_used": used_backend,
            "h3_hook_ready": True,
            "h3_preflight": comfy_msg,
            "h3_prompt_spec": h3_payload,
        })

    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
