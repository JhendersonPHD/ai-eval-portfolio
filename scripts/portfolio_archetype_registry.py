#!/usr/bin/env python3
"""Canonical visual-archetype registry for the portfolio video wave (A1..A8).

Single source of truth for the diverse-H3 upgrade described in
docs/PORTFOLIO-DIVERSE-H3-VIDEO-UPGRADE-2026-12-26.md:

  * Section 2  - eight archetypes (palette, lens/key/move matrices, forbidden
                 combinations, audio bed, H3 prompt skeleton).
  * Section 3  - the 24-project map (manifest order) and the 8-hook map
                 (hooks.json order), 0 adjacent archetype repeats.
  * Section 4  - H3 settings pinned by the base model + the single
                 ref2v_turbo_4step tool LoRA (no other LoRA, ever).
  * Section 5  - per-archetype (lens, key, move) rotation: clip n of an
                 archetype takes coordinate n % 4.
  * Section 6  - the mandatory SFW anti-sameness exclusion clause.

Pure stdlib, no I/O at import, no clock, no network, no GPU. Consumers:
generate_project_overview_videos.py, render_social_hook_clips.py,
portfolio_archetype_templates.py (renderers) and, from the workspace repo,
the anti-sameness linter and the 6-GPU batch planner.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

REGISTRY_SCHEMA = "l3-portfolio/archetype-registry/v1"
ARCHETYPE_IDS: Tuple[str, ...] = tuple(f"A{i}" for i in range(1, 9))
SEED_BASE = 760000
SEED_BLOCK = 1000
TURBO_LORA_ID = "minimax_h3_ref2v_turbo_4step"
TURBO_LORA_FILE = "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors"
H3_STEPS = 4
H3_FPS = 24.0
H3_LANDSCAPE = (1280, 704)
H3_PORTRAIT = (704, 1280)
MOTION_SIZE = (1280, 720)
LENGTH_GRID_BASE = 5
LENGTH_GRID_STEP = 17

# Section 6: appended verbatim to every H3 prompt (archetype exceptions below).
EXCLUSION_TERMS: Tuple[str, ...] = (
    "dark obsidian gradient background",
    "amber-cyan neon glow",
    "centered title card",
    "static locked-off frame",
    "slow push-in on a single floating object",
    "symmetrical studio void",
    "teal-and-orange color grade",
    "generic glowing neural network",
    "text",
    "watermark",
    "logos",
    "people",
    "hands",
    "cartoon mascots",
)

# Section 6 gate 3: legacy template substrings that may not repeat in more
# than two consecutive prompts (outside the exclusion clause itself).
LEGACY_PROMPT_PHRASES: Tuple[str, ...] = (
    "slow camera push-in",
    "clean studio lighting",
    "teal-and-orange",
    "warm amber rim light",
    "no people, no hands, no on-screen text",
)

LENS_TEXT: Dict[int, str] = {
    24: "24mm wide",
    28: "28mm",
    35: "35mm",
    40: "40mm",
    50: "50mm",
    70: "70mm",
    90: "90mm macro",
    100: "100mm macro",
}

KEY_TEXT: Dict[str, str] = {
    "north_window": "soft morning north-window daylight",
    "overcast_diffuse": "overcast diffuse daylight",
    "daylight_5600k": "5600K daylight",
    "raking_rim": "hard raking rim light",
    "desk_lamp": "warm desk-lamp practical light",
    "warm_3200k": "3200K warm practical light",
    "crt_glow": "green CRT monitor glow",
    "softbox_matched_4300k": "matched softbox light on both halves at 4300K",
    "softbox_matched_5600k": "matched softbox light on both halves at 5600K",
    "fog_shafts": "volumetric fog light shafts",
    "cool_6500k": "6500K cool volumetric light",
    "softbox_hair_rim": "single large softbox with a hair rim light",
    "neutral_4300k": "4300K studio neutral light with a soft rim",
    "strobe_edge": "hard strobe edge light",
    "strobe_8000k": "8000K strobe edge light",
    "flat_even_4300k": "flat even 4300K studio light",
    "flat_even_5600k": "flat even 5600K studio light",
}

MOVE_TEXT: Dict[str, str] = {
    "lateral_dolly": "slow lateral dolly",
    "static_hero": "camera settling to a steady hero frame at the payoff",
    "slow_crane": "slow crane rise",
    "orbit_15": "slow 15-degree orbit",
    "rack_focus": "rack focus",
    "handheld_drift": "subtle handheld drift",
    "tripod_fixed": "tripod-fixed camera while the action moves inside the frame",
    "hard_wipe": "hard vertical wipe at the midpoint",
    "crane_rise": "slow crane rise",
    "orbital_drift": "slow orbital drift",
    "shoulder_push_in": "slow shoulder-held push-in",
    "focus_sweep": "shallow-focus sweep across the objects",
    "whip_pan": "fast whip-pan between chart walls",
    "speed_ramp": "speed-ramp into impact frames",
    "grid_snap_zoom": "grid-snapped zoom",
}

_BASE_KEYS = ("lenses", "keys", "moves")


def _arch(**kw: Any) -> Dict[str, Any]:
    return kw


# Palette = (bg / primary / accent) exactly as in spec section 2. For A4 the
# bg is the cold-slate half, primary the warm-cream half and accent the divider.
ARCHETYPES: Dict[str, Dict[str, Any]] = {
    "A1": _arch(
        id="A1", name="Daylight architectural lab", palette_id="pal-a1-daylight",
        palette={"bg": "#f4f1ea", "primary": "#1d232b", "accent": "#d95d1a"},
        h3=True, aperture="f/4", grain="shallow grain",
        audio_bed="room tone + soft pencil-on-paper ticks",
        lenses=(35, 40, 50), keys=("north_window", "overcast_diffuse", "daylight_5600k"),
        moves=("lateral_dolly", "static_hero", "slow_crane"),
        coords=((35, "north_window"), (40, "overcast_diffuse"),
                (50, "daylight_5600k"), (40, "north_window")),
        forbidden_combination="dark background / neon",
        forbidden_moves=(), forbidden_keys=(),
        forbidden_body_terms=("neon", "dark background"),
        exclusion_extra=("dark background",), exclusion_drop=(),
        prompt=("bright airy architectural studio cutaway in {key}, {subject} arranged as a "
                "clean physical installation, measured callout lines, {move}, {lens} lens, "
                "natural shadows, no dark background, no neon"),
    ),
    "A2": _arch(
        id="A2", name="Macro hardware / GPU optics", palette_id="pal-a2-macro",
        palette={"bg": "#111417", "primary": "#8f9aa3", "accent": "#c56b3a"},
        h3=True, aperture="f/2.8", grain="clean digital",
        audio_bed="low mechanical hum + relay clicks",
        lenses=(100, 90), keys=("raking_rim", "desk_lamp", "warm_3200k"),
        moves=("orbit_15", "rack_focus"),
        coords=((100, "raking_rim"), (90, "desk_lamp"),
                (100, "warm_3200k"), (90, "raking_rim")),
        forbidden_combination="wide shot / flat lighting",
        forbidden_moves=(), forbidden_keys=("flat_even_4300k", "flat_even_5600k"),
        forbidden_body_terms=("wide shot", "flat lighting"),
        exclusion_extra=("wide shot",), exclusion_drop=(),
        prompt=("extreme macro photography of {subject} on a matte charcoal surface, {key}, "
                "copper heat pipe detail, {lens} lens, {move}, anamorphic bokeh, no text, "
                "no people"),
    ),
    "A3": _arch(
        id="A3", name="Live interactive terminal / eval-harness capture",
        palette_id="pal-a3-terminal",
        palette={"bg": "#0b0f14", "primary": "#7df2a4", "accent": "#ff5d5d"},
        h3=True, aperture="f/2.8", grain="CRT scanline",
        audio_bed="keyboard clacks + drive chatter + chime on pass",
        lenses=(35, 50), keys=("crt_glow", "desk_lamp"),
        moves=("handheld_drift", "tripod_fixed"),
        coords=((35, "crt_glow"), (50, "desk_lamp"), (35, "desk_lamp"), (50, "crt_glow")),
        forbidden_combination="daylight white background",
        forbidden_moves=(), forbidden_keys=("north_window", "daylight_5600k"),
        forbidden_body_terms=("daylight white background",),
        exclusion_extra=("crisp legible generated text",), exclusion_drop=(),
        prompt=("over-the-shoulder shot of a retro-futurist terminal workstation on a dark "
                "desk showing {subject}, soft illegible green phosphor glow on the screen "
                "with one red highlighted band, {key}, {move}, {lens} lens "
                "(screen content is composited in post, never generated as legible text)"),
    ),
    "A4": _arch(
        id="A4", name="Split-screen failure-vs-fix demo", palette_id="pal-a4-split",
        palette={"bg": "#1b2430", "primary": "#f6f0e4", "accent": "#e23d28"},
        h3=True, aperture="f/5.6", grain="clean digital",
        audio_bed="symmetric beat + vinyl wipe sound",
        lenses=(35, 40, 50), keys=("softbox_matched_4300k", "softbox_matched_5600k"),
        moves=("tripod_fixed", "hard_wipe"),
        coords=((35, "softbox_matched_4300k"), (40, "softbox_matched_5600k"),
                (50, "softbox_matched_4300k"), (40, "softbox_matched_4300k")),
        forbidden_combination="camera orbit across the divider",
        forbidden_moves=("orbit_15", "orbital_drift"), forbidden_keys=(),
        forbidden_body_terms=("orbit",),
        exclusion_extra=(), exclusion_drop=(),
        prompt=("clean split-screen studio demonstration, left half cool slate showing "
                "{failure}, right half warm cream showing {fixed}, red vertical divider, "
                "matching subject action on both sides, {key}, {move}, {lens} lens, no text"),
    ),
    "A5": _arch(
        id="A5", name="Clean Swiss typographic motion", palette_id="pal-a5-swiss",
        palette={"bg": "#fafaf7", "primary": "#111111", "accent": "#e2231a"},
        h3=False, aperture="n/a", grain="zero grain",
        audio_bed="minimal metronome tick + single synth note",
        lenses=(35, 50, 70), keys=("flat_even_4300k", "flat_even_5600k"),
        moves=("grid_snap_zoom",),
        coords=((50, "flat_even_4300k"), (35, "flat_even_5600k"),
                (70, "flat_even_4300k"), (35, "flat_even_4300k")),
        forbidden_combination="H3 render (pure motion graphics only)",
        forbidden_moves=(), forbidden_keys=(),
        forbidden_body_terms=(),
        exclusion_extra=("dark background",), exclusion_drop=(),
        prompt=None,
    ),
    "A6": _arch(
        id="A6", name="Volumetric latent-space physics", palette_id="pal-a6-volumetric",
        palette={"bg": "#0c0f26", "primary": "#7c5cff", "accent": "#e8ecff"},
        h3=True, aperture="f/1.8", grain="clean digital",
        audio_bed="deep sub-bass swell + airy pad",
        lenses=(24, 28), keys=("fog_shafts", "cool_6500k"),
        moves=("crane_rise", "orbital_drift"),
        coords=((24, "fog_shafts"), (28, "cool_6500k"), (28, "fog_shafts"), (24, "cool_6500k")),
        forbidden_combination="flat paper background",
        forbidden_moves=(), forbidden_keys=(),
        forbidden_body_terms=("flat paper background",),
        exclusion_extra=(), exclusion_drop=(),
        prompt=("abstract volumetric scene of {subject}, luminous ice-white particles and a "
                "violet vector field drifting through indigo fog, translucent curtain "
                "occluding a moving sphere, {move}, {lens} wide lens, {key}, caustic light, "
                "no people, no text"),
    ),
    "A7": _arch(
        id="A7", name="Documentary studio B-roll", palette_id="pal-a7-documentary",
        palette={"bg": "#d9d4cd", "primary": "#6b4a32", "accent": "#b08d57"},
        h3=True, aperture="f/2", grain="matte film",
        audio_bed="paper rustle + clock tick + room ambience",
        lenses=(50, 70), keys=("softbox_hair_rim", "neutral_4300k"),
        moves=("shoulder_push_in", "focus_sweep"),
        coords=((50, "softbox_hair_rim"), (70, "neutral_4300k"),
                (70, "softbox_hair_rim"), (50, "neutral_4300k")),
        forbidden_combination="strobe / black void",
        forbidden_moves=("whip_pan", "speed_ramp"), forbidden_keys=("strobe_edge", "strobe_8000k"),
        forbidden_body_terms=("strobe", "black void"),
        exclusion_extra=(), exclusion_drop=(),
        prompt=("documentary studio still-life on a walnut desk, {subject} arranged with brass "
                "tools and paper reports, {key}, {move}, {lens} lens with shallow focus, "
                "muted grey backdrop, no people, no text"),
    ),
    "A8": _arch(
        id="A8", name="High-contrast kinetic benchmarks", palette_id="pal-a8-kinetic",
        palette={"bg": "#000000", "primary": "#ffe600", "accent": "#00e5ff"},
        h3=True, aperture="f/8", grain="clean digital",
        audio_bed="punchy drum loop + impact hits on bar lock",
        lenses=(24, 28), keys=("strobe_edge", "strobe_8000k"),
        moves=("whip_pan", "speed_ramp"),
        coords=((24, "strobe_edge"), (28, "strobe_8000k"),
                (28, "strobe_edge"), (24, "strobe_8000k")),
        forbidden_combination="slow contemplative dolly",
        forbidden_moves=("lateral_dolly", "slow_crane", "shoulder_push_in"),
        forbidden_keys=(),
        forbidden_body_terms=("contemplative", "dolly"),
        exclusion_extra=(),
        exclusion_drop=("dark obsidian gradient background", "symmetrical studio void"),
        prompt=("bold high-contrast kinetic data scene of {subject}, glowing electric-yellow "
                "bar columns rising in a black void, cyan edge highlights, {move}, {lens} "
                "lens, {key}, no text"),
    ),
}


def archetype_index(arch_id: str) -> int:
    return ARCHETYPE_IDS.index(arch_id) + 1


def exclusion_clause(arch_id: str) -> str:
    """Section 6 clause with the per-archetype exception rules applied."""
    a = ARCHETYPES[arch_id]
    terms = [t for t in EXCLUSION_TERMS if t not in a["exclusion_drop"]]
    terms.extend(a["exclusion_extra"])
    return "avoid: " + ", ".join(terms)


def length_frames(duration_s: float, fps: float = H3_FPS) -> int:
    """Snap to the ref2v `length` grid 5 + 17*k (mirrors h3_clip_pipeline)."""
    k = round((duration_s * fps - LENGTH_GRID_BASE) / LENGTH_GRID_STEP)
    return LENGTH_GRID_BASE + LENGTH_GRID_STEP * k


def seed_for(arch_id: str, clip_index: int) -> int:
    return SEED_BASE + archetype_index(arch_id) * SEED_BLOCK + clip_index


# --- section 3: ordered maps ------------------------------------------------
# (slug, archetype, planned duration_s, portrait?, subject / failure+fixed)
_PROJECT_ROWS: Tuple[Tuple[Any, ...], ...] = (
    ("hero-project-overview-30s", "A1", 12.0, False,
     "long benches of calibrated evaluation instruments in a tall daylit lab"),
    ("cs16-cua-grounding-30s", "A4", 12.25, False,
     ("a probe tip drifting past a small round target", "the same probe landing dead-center on the target")),
    ("eval-benchmark-reproducibility-30s", "A5", 30.0, False, None),
    ("eval-pipeline-production-30s", "A3", 10.0, False,
     "a gate audit run with a green pass tree and one red failing branch"),
    ("lora-eval-on-domain-corpus-30s", "A6", 13.0, False,
     "an adapter specializing inside an embedding cloud"),
    ("test-time-compute-memory-eval-30s", "A8", 15.0, False,
     "completion, token and cost bar columns racing upward"),
    ("test-time-compute-verifier-eval-30s", "A7", 12.0, False,
     "a ledger, a brass scale and a stack of ranked answer sheets"),
    ("adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s", "A2", 13.0, True,
     "a silicon gate die with one highlighted filter lane"),
    ("unified-kv-vulkan-inference-recovery-30s", "A5", 30.0, False, None),
    ("rdna4-moe-speculative-inference-failover-30s", "A4", 10.0, False,
     ("a memory module stack overflowing and evicting blocks", "the same stack holding steady with a standby board taking over")),
    ("zero-flicker-viseme-motion-graph-avatar-30s", "A2", 12.25, False,
     "a lens-inspection rig examining a seam on a glossy ceramic bust"),
    ("streaming-voice-vision-taint-a11y-verification-30s", "A3", 13.0, False,
     "a streaming audio waveform pane beside an accessibility sweep tree"),
    ("qwen4-3toad-mtp-cache-agent914-30s", "A4", 15.0, False,
     ("an answer key leaking through a paper grader", "the same grader sealed behind a locked gate")),
    ("realtime-multimodal-agent-chat-and-fleet-orchestration-30s", "A1", 12.0, False,
     "a bright operations room with rows of rack-mounted accelerators"),
    ("jepa-world-model-latent-prediction-eval-30s", "A6", 12.25, True,
     "a predicted latent trajectory bending through a fog of vectors"),
    ("adversarial-guardrail-rag-eval-30s", "A8", 10.0, False,
     "five precision and recall columns on a leaderboard wall"),
    ("coding-rl-verifiable-rewards-eval-30s", "A7", 13.0, True,
     "tiered verifier cards, a brass magnifier and a notebook of test cases"),
    ("eval-monitor-studio-30s", "A5", 30.0, False, None),
    ("safety-eval-pipeline-30s", "A4", 12.0, False,
     ("an unfiltered conveyor of mixed parcels", "the same conveyor with a three-stage inspection gate")),
    ("meta-mcp-tool-discovery-firewall-30s", "A2", 10.0, False,
     "a connector header with hundreds of fine contact pins"),
    ("multi-agent-falsification-gates-30s", "A3", 12.25, False,
     "a multi-pane agent trace with a failing gate highlighted"),
    ("otel-genai-trace-silent-zombie-30s", "A8", 15.0, False,
     "loop-count and wasted-token leaderboard columns"),
    ("mcp-firewall-scan-h3-hook-12s", "A7", 12.0, False,
     "a brass lattice sieve, a paper schema report and a magnifier"),
    ("jepa-vs-llm-eval-translation-matrix-30s", "A4", 13.0, False,
     ("a token-space ruler measuring a latent shape poorly", "a latent-space gauge measuring the same shape exactly")),
)

_HOOK_ROWS: Tuple[Tuple[Any, ...], ...] = (
    ("agent-zombie-trace-hook-12s", "A3", 12.0, False,
     "a looping trace waterfall with one span that never closes"),
    ("cua-ruler-bench-hook-12s", "A4", 12.25, False,
     ("a cursor missing a tiny toggle", "the same cursor snapping to the toggle along a numbered ruler")),
    ("h3-video-eval-hook-12s", "A2", 13.0, True,
     "a macro inspection rig scanning a seam on a tiny glossy lip model"),
    ("jepa-occlusion-probe-hook-12s", "A6", 15.0, False,
     "a latent trajectory forming and collapsing behind a fog curtain"),
    ("judge-drift-check-hook-12s", "A8", 10.0, False,
     "agreement-score columns slamming into a scoreboard"),
    ("kv-slo-bench-hook-12s", "A5", 12.0, False, None),
    ("mcp-firewall-scan-hook-12s", "A7", 13.0, False,
     "a brass scanner, a printed risk report and a notebook of tool schemas"),
    ("rag-injection-fuzz-hook-12s", "A1", 12.25, False,
     "a bright test bench with labeled document chunks under inspection"),
)


def _build_section(rows: Tuple[Tuple[Any, ...], ...], section: str,
                   counters: Dict[str, int]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for pos, (slug, arch_id, duration, portrait, subject) in enumerate(rows, 1):
        a = ARCHETYPES[arch_id]
        n = counters.get(arch_id, 0)
        counters[arch_id] = n + 1
        lens, key = a["coords"][n % 4]
        move = a["moves"][n % len(a["moves"])]
        is_h3 = bool(a["h3"])
        if is_h3:
            w, h = H3_PORTRAIT if portrait else H3_LANDSCAPE
        else:
            w, h = MOTION_SIZE
        row: Dict[str, Any] = {
            "section": section,
            "position": pos,
            "slug": slug,
            "archetype": arch_id,
            "palette_id": a["palette_id"],
            "palette": dict(a["palette"]),
            "lens": lens,
            "key_light": key,
            "move": move,
            "seed": seed_for(arch_id, n),
            "clip_index": n,
            "duration_s": duration,
            "orientation": "portrait" if (portrait and is_h3) else "landscape",
            "width": w,
            "height": h,
            "backend": "minimax-h3-ref2v-turbo-4step" if is_h3 else "playwright-motion-graphics",
            "loras": [TURBO_LORA_ID] if is_h3 else [],
            "prompt": None,
        }
        if is_h3:
            frames = length_frames(duration)
            row["frames"] = frames
            row["actual_duration_s"] = round(frames / H3_FPS, 3)
            row["prompt"] = build_prompt(arch_id, subject, lens, key, move)
        out.append(row)
    return out


def build_prompt(arch_id: str, subject: Any, lens: int, key: str, move: str) -> str:
    a = ARCHETYPES[arch_id]
    if not a["h3"]:
        raise ValueError(f"{arch_id} is pure motion graphics; it has no H3 prompt")
    fields: Dict[str, str] = {
        "lens": LENS_TEXT[lens], "key": KEY_TEXT[key], "move": MOVE_TEXT[move],
    }
    if isinstance(subject, tuple):
        fields["failure"], fields["fixed"] = subject
        fields["subject"] = subject[0]
    else:
        fields["subject"] = str(subject)
    body = str(a["prompt"]).format(**fields)
    return f"{body}, {exclusion_clause(arch_id)}"


def clip_plan() -> Dict[str, List[Dict[str, Any]]]:
    """Deterministic plan: {"videos": 24 rows, "hooks": 8 rows}.

    Clip index within an archetype counts projects first, then hooks, so seeds
    and (lens, key, move) coordinates never collide across the two sections.
    """
    counters: Dict[str, int] = {}
    videos = _build_section(_PROJECT_ROWS, "videos", counters)
    hooks = _build_section(_HOOK_ROWS, "hooks", counters)
    return {"videos": videos, "hooks": hooks}


def _plan_by_slug() -> Dict[str, Dict[str, Any]]:
    plan = clip_plan()
    return {r["slug"]: r for sec in ("videos", "hooks") for r in plan[sec]}


def metadata_for_slug(slug: str) -> Optional[Dict[str, Any]]:
    """Manifest metadata fields (archetype, palette_id, lens, key_light, seed)."""
    row = _plan_by_slug().get(slug)
    if row is None:
        return None
    return {
        "archetype": row["archetype"],
        "palette_id": row["palette_id"],
        "lens": row["lens"],
        "key_light": row["key_light"],
        "move": row["move"],
        "seed": row["seed"],
    }


def archetype_for_slug(slug: str) -> Optional[str]:
    row = _plan_by_slug().get(slug)
    return None if row is None else row["archetype"]


def h3_prompt_spec_for_slug(slug: str) -> Optional[Dict[str, Any]]:
    """Archetype-specific H3 payload for a manifest entry (None for A5)."""
    row = _plan_by_slug().get(slug)
    if row is None or row["prompt"] is None:
        return None
    return {
        "prompt_text": row["prompt"],
        "width": row["width"],
        "height": row["height"],
        "length": row["frames"],
        "fps": int(H3_FPS),
        "steps": H3_STEPS,
        "seed": row["seed"],
        "loras": list(row["loras"]),
        "archetype": row["archetype"],
        "note": "H3 hook ready when a capability-checked idle video worker is configured.",
    }


def registry_snapshot() -> Dict[str, Any]:
    """JSON-serializable canonical registry (used by tests and the planner)."""
    return {
        "schema": REGISTRY_SCHEMA,
        "archetypes": {k: {kk: (list(vv) if isinstance(vv, tuple) else vv)
                           for kk, vv in v.items()} for k, v in ARCHETYPES.items()},
        "exclusion_terms": list(EXCLUSION_TERMS),
        "legacy_prompt_phrases": list(LEGACY_PROMPT_PHRASES),
        "plan": clip_plan(),
    }


if __name__ == "__main__":  # pragma: no cover - tiny inspection aid
    import json
    print(json.dumps(registry_snapshot(), indent=2, sort_keys=True))
