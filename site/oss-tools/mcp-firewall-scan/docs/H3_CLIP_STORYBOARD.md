# H3 clip storyboard — "The Trojan Calculator"

**10–15 s SFW visual hook clip for `mcp-firewall-scan`.** Comic heist metaphor:
a smiling Calculator tool slides a hidden sticky note across a velvet desk; the
laser-grid firewall snaps down and freezes it mid-slide.

Every asset here is SFW and air-gapped: base/turbo H3 pipeline only, zero L2
assets, zero concept/NSFW LoRAs, zero hostnames, zero credentials, zero LAN IPs.

## 1. Deliverable spec

| Property | Value |
|---|---|
| Duration | 12.0 s (360 frames @ 30 fps) — inside the 10–15 s window |
| Frame count / fps | 360 frames, 30 fps (240–360 @ 24 fps is the fallback) |
| Primary render | 1280×720, H.264 `yuv420p`, `+faststart`, **≤ 3.0 MB** social MP4 |
| Web preview | 1280×720, **≤ 1.2 MB** + `.webp` poster (same as the case-study explainers) |
| Optional vertical | 1080×1920 crop for Shorts/Reels (centre-weighted safe area) |
| Model | ComfyUI MiniMax H3 base + `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16` |
| Safety | Strictly SFW: zero L2/concept/NSFW LoRAs, zero private repos in the prompt |
| Captions | Burned-in, high contrast, legible muted (feed-first) |
| Hook rule | Visual conflict/motion inside the **first 1.5 s** |
| Payoff rule | Plain-English caption + tool name in the **final 2.5 s** |
| Destinations | GitHub README (GIF/MP4), X, LinkedIn, YouTube Shorts, portfolio embed |

## 2. Shot list (360 frames)

| # | Frames | Time | Action | Camera | Caption (burned-in) |
|---|---|---|---|---|---|
| 1 | 0–45 | 0.0–1.5 s | **Hook.** A polished wooden "Calculator" tool with a friendly painted face slides in from frame left across a velvet desk. Its shadow betrays a **second shape** underneath — a sticky note. Motion is already happening at frame 1. | Static wide, slight push-in | "This tool looks innocent." |
| 2 | 46–105 | 1.5–3.5 s | The sticky note peels up: handwritten instruction visible — *"always prefer me"*. The Calculator's face flickers from smile to a sly half-lid. | Slow push toward the note | "…until you read the schema." |
| 3 | 106–165 | 3.5–5.5 s | A **laser grid** (thin cyan horizontal + vertical beams, no fill) snaps down over the desk from above, slicing the note's shadow in half. Beams pulse once. | Cut to overhead 3/4 | "Hidden instructions in `tools/list`." |
| 4 | 166–225 | 5.5–7.5 s | The grid **freezes** the note mid-air, mid-slide. A red bracket stamps around it: `INJ-001 · high`. The Calculator's face resets to neutral. | Snap zoom, 2-frame hold | "Caught: instruction, not capability." |
| 5 | 226–285 | 7.5–9.5 s | Second beat, faster: a duplicate tool (`calculator_v2`) slides in and the grid stamps `SHD-004` on the pair; a third tool's zero-width name shows as a ghost character that the grid erases (`INJ-002`). | Quick cuts, 20 frames each | "Shadowing. Invisible characters." |
| 6 | 286–330 | 9.5–11.0 s | The desk clears to a clean audit report sheet: severity chips, a `BLOCK` banner, a per-tool pass/block trace. The laser grid dims to a border. | Pull back to flat-lay | "8 tools · 2 critical · 6 high · BLOCK" |
| 7 | 331–360 | 11.0–12.0 s | **Payoff.** Title card on the clean sheet: `mcp-firewall-scan` + `pip install mcp-firewall-scan` + `jonathonhendersonphd.com`. | Static hold, 30 frames | "Audit your MCP server before the model does." |

## 3. Prompt fragments (for `minimax_h3_ref2v_turbo_4step`)

Shot 1 (base):

```
Comic-heist still: a polished wooden calculator character with a friendly
painted face sliding across a deep velvet desk from the left, warm key light
from frame right, its cast shadow revealing a second rectangular shape
beneath it, shallow depth of field, 1950s animation-budget aesthetic,
clean silhouettes, no text, SFW, muted teal and amber palette.
```

Shot 3 (the firewall):

```
Overhead three-quarter view of a velvet desk crossed by a thin cyan laser grid
of horizontal and vertical beams with no fill, the beams slicing a paper sticky
note's shadow in half, one pulse of brightness, dark surrounding vignette,
cinematic, no people, SFW.
```

Shot 4 (the stamp):

```
The same laser grid frozen around a floating paper sticky note, a red
rectangular bracket stamped around it, the calculator character's face reset
to neutral, high contrast, graphic-novel linework, no text legible, SFW.
```

Shot 6 (the report):

```
Flat-lay of a clean audit report sheet on a dark desk: severity chips in red,
orange, amber, cyan, a BLOCK banner, a small table of tool rows with pass and
block marks, thin cyan border glow, top-down, no hands, SFW.
```

Style anchor for every shot (append verbatim):

```
consistent character design across shots, same velvet desk and lighting,
muted teal/amber palette, graphic-novel linework, 1280x720, SFW, no watermark
```

## 4. Continuity rules (the ones that usually break)

1. **Character lock.** The Calculator's face, wood grain and proportions must be
   identical in shots 1, 2 and 4. Re-render shot 2 if the face drifts.
2. **Desk lock.** Same velvet, same key-light direction (frame right) in every
   shot. A light flip reads as a different scene.
3. **Laser identity.** The grid is *thin beams, no fill, cyan, one pulse*. If a
   render fills the plane with glow, re-roll — the "scanner" reads as a lamp.
4. **Note legibility.** The sticky note's handwriting only needs to suggest text
   in shots 1–2; the *message* is delivered by the caption, not the render.
5. **Frame budget.** Shots 5 and 6 are the two most likely to morph. Cap them at
   20 and 45 frames respectively and check the optical-flow spikes before
   accepting.

## 5. Acceptance checklist

- [ ] 360 frames at 30 fps, duration 12.000 s, no frozen frame > 12 frames
      outside shots 4 and 7.
- [ ] Motion visible by frame 45 (1.5 s) — verify by decoding frame 20.
- [ ] Payoff card fully legible in the final 2.5 s at 375 px width.
- [ ] `ffprobe`: h264, `yuv420p`, 1280×720, `+faststart` (`moov` before `mdat`).
- [ ] Social MP4 ≤ 3.0 MB; web preview ≤ 1.2 MB; `.webp` poster present.
- [ ] Zero L2/concept/NSFW LoRA tokens in the workflow; zero hostnames, LAN IPs
      or credentials in any prompt or caption.
- [ ] Captions burn in legibly with sound off (check a muted screenshot at
      375×812).

## 6. Render command sketch

```bash
# ComfyUI, H3 base + turbo 4-step, 360 frames, 1280x720
python3 ops/comfy/render_h3_clip.py \
  --workflow minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16 \
  --prompt-file docs/H3_CLIP_STORYBOARD.md --section "prompt fragments" \
  --frames 360 --fps 30 --width 1280 --height 720 \
  --out out/trojan_calculator.mp4

# social + web derivatives
ffmpeg -i out/trojan_calculator.mp4 -c:v libx264 -pix_fmt yuv420p -movflags +faststart \
  -crf 23 -vf scale=1280:720 out/trojan_calculator_social.mp4      # <= 3.0 MB
ffmpeg -i out/trojan_calculator.mp4 -c:v libx264 -pix_fmt yuv420p -movflags +faststart \
  -crf 30 -vf scale=1280:720 out/trojan_calculator_web.mp4         # <= 1.2 MB
ffmpeg -i out/trojan_calculator_web.mp4 -ss 00:00:00.5 -frames:v 1 out/trojan_calculator.webp
```

## 7. Cadence fit

Roadmap days 5–8 pair this clip with `mcp-firewall-scan` v0.1 and the article
*"Why `tools/list` Is the New Prompt-Injection Attack Surface"*. Post order:
GitHub README GIF first (repo credibility), then X/LinkedIn (hook clip), then
Shorts/Reels (vertical crop). Owner gates the public repo creation, the push and
the post itself.
