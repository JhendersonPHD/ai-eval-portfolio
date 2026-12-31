#!/usr/bin/env python3
"""Wave 77 (mm2, 2026-12-23) — build site/h3-clip-showcase-data.js.

Curates the 8 OSS eval tools from site/oss-tools-hub.html into one SFW
showcase shelf: 12s H3 hooks, rendered explainer MP4s, and storyboard-only
slots (graceful poster fallback). Deterministic; --check verifies bytes.
Strict L3 SFW air-gap: base + minimax_h3_ref2v_turbo_4step only, zero L2 refs.
"""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
OUT = SITE / "h3-clip-showcase-data.js"
HOOKS = json.loads((SITE / "media/hooks/hooks.json").read_text(encoding="utf-8"))
# Wave 79 (mm2): the rendered H3 promo preview. Not in hooks.json (that file
# is owned by the social-hook renderer, 723cdd1); declared here so the shelf
# stays a single generated artefact. Bytes are read from disk, never hardcoded.
PROMO = {
    "tool_id": "h3-promo-w351",
    "kind": "promo-preview",
    "mp4": "media/hooks/h3-promo-w351-preview-12s.mp4",
    "poster": "media/hooks/h3-promo-w351-preview-12s.webp",
    "title": "H3 Promo Preview (w351)",
    "description": "Rendered MiniMax H3 promo preview: circuit-board calculator bot assembles from schematic shards under an amber laser-grid scan.",
    "duration_s": 12.0,
    "backend": "minimax_h3_ref2v_turbo_4step",
    "deep_dive": "oss-tools-hub.html",
    "beats": [
        ("0.0-3.0", "hook", "A glowing circuit-board calculator bot assembles itself from floating schematic shards over a dark glass UI", "single-subject motion · slow push-in"),
        ("3.0-6.0", "mechanism", "An amber laser-grid scan sweeps across the holographic panel while the keypad tiles settle into place", "teal + amber accent lighting"),
        ("6.0-9.0", "metric", "High-contrast studio lighting holds the assembled bot against the dark glass console", "no on-screen text"),
        ("9.0-12.0", "decision", "The camera push-in resolves on the finished bot as the scan completes", "12s preview · 1280x720 · 24 fps"),
    ],
}
MANIFEST = {d["slug"]: d for d in json.loads((SITE / "media/videos/manifest.json").read_text(encoding="utf-8"))}


def load_storyboards() -> dict:
    out = {}
    for f in sorted((ROOT / "notes").glob("video-storyboard*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for sb in d.get("storyboards", d):
            out[sb["slug"]] = (f.name, sb)
    return out


STORYBOARDS = load_storyboards()


def sb_shots(slug: str) -> tuple[str, list]:
    fname, sb = STORYBOARDS[slug]
    shots = []
    for s in sb["shot_list"]:
        shots.append({
            "shot": s["shot"], "window_s": s["window_s"], "role": s["role"],
            "visual": s["visual"], "on_screen": s["on_screen"], "motion": s.get("motion", ""),
        })
    return fname, shots


def custom_beats(beats: list[tuple[str, str, str, str]]) -> list:
    return [{"shot": i + 1, "window_s": w, "role": role, "visual": vis, "on_screen": scr, "motion": ""}
            for i, (w, role, vis, scr) in enumerate(beats)]


CUSTOM_RAG = custom_beats([
    ("0.0-3.0", "hook", "Benign and poisoned retrieval chunks stream into one glowing context window while an emerald scanner grid sweeps across them", "6 benign · 8 poisoned chunks"),
    ("3.0-6.0", "mechanism", "Four sanitizer stages stack as prism filters — exact, casefold, norm, loose — each catching a different obfuscation", "exact → casefold → norm → loose"),
    ("6.0-9.0", "metric", "A recall-versus-FPR scatter draws the Pareto frontier while benign chunks trigger false positives", "recall 100% · FPR 33.3% · NOISY"),
    ("9.0-12.0", "decision", "The scanner disables loose matching and precision climbs while recall drops, exposing the trade-off", "toggle rules · 62.5% recall · 16.7% FPR"),
])
CUSTOM_CUA = custom_beats([
    ("0.0-3.0", "hook", "A raw coordinate click lands beside a target button on a dark HUD grid", "raw pixel click vs Set-of-Marks"),
    ("3.0-6.0", "mechanism", "A hairline coordinate ruler and target crosshair measure the click hit margin", "hit margin per strategy"),
    ("6.0-9.0", "metric", "A click-miss heatmap blooms around the target center", "zero-CDN click-miss heatmap"),
    ("9.0-12.0", "decision", "A numbered Set-of-Marks label snaps cleanly to the target center", "per-strategy hit-margin statistics"),
])
CUSTOM_JUDGE = custom_beats([
    ("0.0-3.0", "hook", "Two judge prompt variants flank a fixed pair corpus on an obsidian console", "11 swap pairs · 4 flips (36.4%)"),
    ("3.0-6.0", "mechanism", "Decision arrows flip between A and B as the prompt wording changes", "decision-flip rate"),
    ("6.0-9.0", "metric", "Verbosity gauges creep upward on the longer verdicts", "verbosity drift"),
    ("9.0-12.0", "verdict", "A reliability dial falls into the unreliable band and a BLOCK gate seals the run", "alpha 0.421 · score 164 · BLOCK"),
])

SPECS = [
    {"tool_id": "mcp-firewall-scan", "kind": "h3-12s", "hook": "mcp-firewall-scan-hook-12s",
     "storyboard_slug": "mcp-reliability-30s", "deep_dive": "meta-mcp-tool-discovery-firewall.html"},
    {"tool_id": "agent-zombie-trace", "kind": "h3-12s", "hook": "agent-zombie-trace-hook-12s",
     "storyboard_slug": "cs32-otel-silent-zombie-30s", "deep_dive": "otel-genai-trace-silent-zombie.html"},
    {"tool_id": "rag-injection-fuzz", "kind": "explainer-30s",
     "video_slug": "adversarial-guardrail-rag-eval-30s", "custom": ("rag-injection-fuzz-12s", CUSTOM_RAG),
     "deep_dive": "rag-fuzz-playground.html"},
    {"tool_id": "kv-slo-bench", "kind": "explainer-30s",
     "video_slug": "unified-kv-vulkan-inference-recovery-30s", "storyboard_slug": "cs21-unified-kv-30s",
     "deep_dive": "kv-slo-simulator.html"},
    {"tool_id": "cua-ruler-bench", "kind": "explainer-30s",
     "video_slug": "cs16-cua-grounding-30s", "custom": ("cua-ruler-bench-12s", CUSTOM_CUA),
     "deep_dive": "coordinate-ruler-perceptual-gate.html"},
    {"tool_id": "judge-drift-check", "kind": "h3-12s", "hook": "judge-drift-check-hook-12s",
     "custom": ("judge-drift-check-12s", CUSTOM_JUDGE), "deep_dive": "judge-drift-kappa-demo.html"},
    {"tool_id": "jepa-occlusion-probe", "kind": "explainer-30s",
     "video_slug": "jepa-world-model-latent-prediction-eval-30s", "storyboard_slug": "cs27-jepa-world-models-30s",
     "deep_dive": "jepa-world-model-latent-prediction-eval.html"},
    {"tool_id": "h3-video-eval", "kind": "explainer-30s",
     "video_slug": "zero-flicker-viseme-motion-graph-avatar-30s", "storyboard_slug": "cs23-zero-flicker-avatar-30s",
     "deep_dive": "vlm-computer-use-grounding.html"},
]

TITLES = {
    "mcp-firewall-scan": ("MCP Firewall Scan", "Scans MCP tool schemas for hidden injection, shadowing and rug-pull drift."),
    "agent-zombie-trace": ("Agent Zombie Trace", "Reads OTel spans and flags silent-zombie loops that burn tokens with no output."),
    "rag-injection-fuzz": ("RAG Injection Fuzz", "Fuzzes benign vs poisoned retrieval chunks across four sanitizer stages."),
    "kv-slo-bench": ("KV SLO Bench", "Benchmarks TTFT, TPOT and KV-cache pressure with per-family SLO gates."),
    "cua-ruler-bench": ("CUA Ruler Bench", "Scores coordinate-ruler pixel clicks against Set-of-Marks label picks."),
    "judge-drift-check": ("Judge Drift Check", "Swaps judge prompt variants and measures decision flips and verbosity drift."),
    "jepa-occlusion-probe": ("JEPA Occlusion Probe", "Occlusion-cosine drift and RankMe dimensional-collapse probe for JEPA encoders."),
    "h3-video-eval": ("H3 Video Eval", "WAV energy envelope vs mouth-region motion lag with an annotated filmstrip."),
}


def build() -> dict:
    hooks = {h["slug"]: h for h in HOOKS}
    clips = []
    for spec in SPECS:
        tid = spec["tool_id"]
        title, desc = TITLES[tid]
        mp4 = poster = None
        duration = None
        backend = None
        mp4_bytes = poster_bytes = 0
        if spec["kind"] == "h3-12s":
            h = hooks[spec["hook"]]
            mp4 = "media/hooks/" + h["mp4"]
            poster = "media/hooks/" + h["poster"]
            duration, backend = h["duration_s"], "minimax_h3_ref2v_turbo_4step"
            mp4_bytes, poster_bytes = h["mp4_bytes"], h["poster_bytes"]
        elif spec["kind"] == "explainer-30s":
            m = MANIFEST[spec["video_slug"]]
            mp4 = "media/videos/" + m["mp4"]
            poster = "media/videos/" + m["poster"]
            duration, backend = m["duration_s"], m["backend_used"]
            mp4_bytes, poster_bytes = m["mp4_bytes"], m["poster_bytes"]
        if spec.get("storyboard_slug"):
            src_file, shots = sb_shots(spec["storyboard_slug"])
            sb_slug = spec["storyboard_slug"]
            sb_title = STORYBOARDS[sb_slug][1]["title"]
        else:
            sb_slug, shots = spec["custom"]
            src_file = "shelf-authored"
            sb_title = title + " — 12s storyboard"
        clip = {
            "tool_id": tid, "title": title, "description": desc, "kind": spec["kind"],
            "mp4": mp4, "poster": poster, "duration_s": duration, "backend": backend,
            "mp4_bytes": mp4_bytes, "poster_bytes": poster_bytes,
            "deep_dive": spec["deep_dive"],
            "storyboard": {"slug": sb_slug, "title": sb_title, "source": src_file, "shots": shots},
        }
        for rel in (mp4, poster):
            if rel:
                p = SITE / rel
                assert p.is_file(), f"missing {p}"
                assert p.stat().st_size > 0
        clips.append(clip)

    # Wave 79: the rendered H3 promo preview shelf card (bytes measured on disk).
    promo_mp4 = SITE / PROMO["mp4"]
    promo_poster = SITE / PROMO["poster"]
    assert promo_mp4.is_file() and promo_mp4.stat().st_size > 0
    assert promo_poster.is_file() and promo_poster.stat().st_size > 0
    clips.append({
        "tool_id": PROMO["tool_id"], "title": PROMO["title"], "description": PROMO["description"],
        "kind": PROMO["kind"], "mp4": PROMO["mp4"], "poster": PROMO["poster"],
        "duration_s": PROMO["duration_s"], "backend": PROMO["backend"],
        "mp4_bytes": promo_mp4.stat().st_size, "poster_bytes": promo_poster.stat().st_size,
        "deep_dive": PROMO["deep_dive"],
        "storyboard": {
            "slug": PROMO["tool_id"] + "-12s",
            "title": PROMO["title"] + " — 12s storyboard",
            "source": "shelf-authored (h3-clips/specs/h3_promo_w351.spec.json)",
            "shots": custom_beats(PROMO["beats"]),
        },
    })
    return {
        "schema": "l3-portfolio/h3-clip-showcase-data/v1",
        "generated_from": "site/media/hooks/hooks.json + site/media/videos/manifest.json + notes/video-storyboards*.json + h3_promo_w351 preview",
        "air_gap": "strict L3 SFW: base + minimax_h3_ref2v_turbo_4step only; zero off-policy references; abstract tech visuals",
        "counts": {
            "tools": len(clips),
            "h3_12s": sum(c["kind"] == "h3-12s" for c in clips),
            "explainer_30s": sum(c["kind"] == "explainer-30s" for c in clips),
            "storyboard_only": sum(c["kind"] == "storyboard-only" for c in clips),
            "promo_preview": sum(c["kind"] == "promo-preview" for c in clips),
            "storyboard_shots": sum(len(c["storyboard"]["shots"]) for c in clips),
        },
        "clips": clips,
    }


def to_js(d: dict) -> str:
    body = json.dumps(d, ensure_ascii=False, indent=1)
    return ("/* GENERATED by scripts/build_h3_clip_showcase_data.py — do not edit. */\n"
            "window.H3_SHOWCASE_DATA = " + body + ";\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    js = to_js(build())
    if a.check:
        if not OUT.is_file() or OUT.read_text(encoding="utf-8") != js:
            print("STALE: " + str(OUT), file=sys.stderr)
            return 1
        print(f"OK {OUT.name} {len(js.encode('utf-8'))} bytes")
        return 0
    OUT.write_text(js, encoding="utf-8")
    print(f"wrote {OUT.name} {len(js.encode('utf-8'))} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
