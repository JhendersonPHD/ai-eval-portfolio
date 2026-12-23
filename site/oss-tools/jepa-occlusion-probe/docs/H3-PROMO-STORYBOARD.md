# H3 Promo Storyboard — "The Fog-Curtain Trajectory"

**10–15 s SFW visual hook clip for `jepa-occlusion-probe`.** Split-screen desk
metaphor: a brass sphere rolls across a wooden workbench behind sliding frosted
fog curtains that hide up to 80% of the track—a pixel-reconstruction monitor
collapses into static snow, while a glowing teal wireframe latent trajectory
keeps tracking smoothly until the occlusion-drift & RankMe audit sheet stamps
`PASS` vs `BLOCK`.

Every asset here is strictly **SFW** and **L3 air-gapped**: base +
`minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16` pipeline only, zero L2 assets,
zero concept/NSFW LoRAs, zero internal hostnames, zero credentials, and zero
private LAN IPs.

---

## 1. Deliverable Spec

| Property | Value |
|---|---|
| Duration | `12.0 s` (`360` frames @ `30 fps`) — inside the `10–15 s` window |
| Frame count / fps | `360` frames, `30 fps` (`240–360` @ `24 fps` fallback) |
| Primary render | `1280×720`, H.264 `yuv420p`, `+faststart`, **`<= 3.0 MB`** social MP4 |
| Web preview | `1280×720`, **`<= 1.2 MB`** + `.webp` poster |
| Optional vertical | `1080×1920` crop for Shorts/Reels (centre-weighted safe area) |
| Model pipeline | Local ComfyUI MiniMax H3 base + `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16` |
| Safety / Air-Gap | **Strictly SFW:** zero L2/NSFW/concept LoRAs, zero private repos, zero hostnames/IPs |
| Captions | Burned-in, high-contrast, legible muted on mobile (`375×812`) |
| Hook rule | Visual motion & conflict inside the **first `1.5 s`** (frame 1–45) |
| Payoff rule | Plain-English payoff + tool name + install line in the **final `2.5 s`** |
| Destinations | GitHub README (GIF/MP4), LinkedIn, X, YouTube Shorts, `jonathonhendersonphd.com` |

---

## 2. Shot List (360 Frames @ 30 fps)

| # | Frames | Time | Action | Camera | Burned-In Caption |
|---|---|---|---|---|---|
| 1 | `0–45` | `0.0–1.5 s` | **Hook.** Motion already underway at frame 1: a polished brass sphere rolls left-to-right across a dark walnut workbench track as frosted glass fog curtains begin sliding down from above (`0% → 40%` occlusion). | Static wide, subtle push-in | `"Hide 80% of the frame."` |
| 2 | `46–105` | `1.5–3.5 s` | Fog curtains drop to `80%` coverage across the track. A small left-side CRT monitor labeled pixel-view dissolves into gray TV snow and loses the ball completely (`cos@80 = 0.41`). | Cut to tight 2-shot of track + left monitor | `"Pixel trackers go blind."` |
| 3 | `106–165` | `3.5–5.5 s` | Camera pans right to a crisp dark-glass latent scope: through the `80%` fog curtain, a clean glowing teal wireframe arc and vector ring keep predicting the brass sphere's exact path smoothly (`cos@80 = 0.86`). | Smooth pan right, slight push-in | `"Latent trajectories keep tracking."` |
| 4 | `166–225` | `5.5–7.5 s` | **The RankMe twist.** A second red-tinted latent bar graph pops up beside the scope: its cosine readout says `0.92`, yet its 8 spectral bars collapse into a single thin spike (`rank-ratio = 0.13`) and a red `BLOCK` stamp slams down. | Snap zoom onto spectral bars, 2-frame hold | `"Cosine can lie. RankMe catches collapse."` |
| 5 | `226–285` | `7.5–9.5 s` | The desk resolves into an overhead flat-lay of the offline SVG report: two clean drift curves (`jepa-base` flat teal `0.86 [pass]`, `jepa-weak` dropping amber/red `0.41 [block]`) + RankMe bar comparison (`0.93` vs `0.65`). | Overhead flat-lay morph | `"0–80% sweep · Cosine + RankMe."` |
| 6 | `286–330` | `9.5–11.0 s` | Report header zooms crisp: `BLOCK: jepa-occlusion-demo | 2 models, 18 probes | rc 2` with zero-CDN badge (`9.5 KB HTML`, pure stdlib). | Pull back to framed sheet | `"One command. Exit 0 / 1 / 2."` |
| 7 | `331–360` | `11.0–12.0 s` | **Payoff.** Clean static title card on the dark walnut desk: `jepa-occlusion-probe` + `pip install jepa-occlusion-probe` + `jonathonhendersonphd.com`. | Static hold, 30 frames | `"Test your world model before it collapses."` |

---

## 3. Prompt Fragments (MiniMax H3 Base + `minimax_h3_ref2v_turbo_4step`)

**Shot 1 (Rolling sphere + sliding fog curtains):**
```text
Studio tabletop still life in motion: a polished brass sphere rolling smoothly
left to right along a grooved dark walnut workbench track while translucent
frosted-glass fog curtains descend from above, warm amber rim light from the
left, muted teal ambient bounce, clean mechanical silhouettes, no people, no
hands, no text, SFW.
```

**Shot 2 (Pixel monitor snow under 80% occlusion):**
```text
Close three-quarter view of a dark walnut workbench where frosted fog panels
hide eighty percent of a rolling track, a small vintage desk monitor on the
left breaking into gray monochrome static snow while the brass sphere passes
behind the frosted panel, moody studio lighting, no people, SFW.
```

**Shot 3 (Glowing teal wireframe trajectory tracking cleanly):**
```text
Clean technical tabletop close-up: frosted glass fog panels hide eighty percent
of a walnut desk track, while a crisp glowing teal wireframe arc and geometric
position ring glide smoothly across the frosted glass tracking the hidden brass
sphere underneath, sharp focus, muted teal and warm amber palette, no people, SFW.
```

**Shot 4 (RankMe spectral collapse stamp):**
```text
Macro overhead shot of a sleek dark-glass spectral bar display on dark wood:
eight vertical teal bars suddenly collapse down into a single sharp red spike
on the left, a crisp red rectangular bracket stamps over the spike, graphic
editorial contrast, no legible text, no people, SFW.
```

**Shot 5 (Offline SVG drift-curve report flat-lay):**
```text
Top-down flat-lay of a clean technical audit report sheet on dark walnut wood:
two crisp line graphs (one flat teal line, one descending red line), paired
horizontal RankMe bar meters, and a red status header banner, thin teal border
accent, even studio lighting, no hands, no people, SFW.
```

**Style anchor (append verbatim to every shot prompt):**
```text
consistent dark walnut workbench and studio lighting across shots, muted teal
and warm amber palette, clean geometric industrial design, 1280x720, SFW, no watermark
```

---

## 4. Burned-In Caption Timeline (Muted-Feed Final Text)

| Time | Caption |
|---|---|
| `0.0–1.5 s` | `Hide 80% of the frame.` |
| `1.5–3.5 s` | `Pixel trackers go blind.` |
| `3.5–5.5 s` | `Latent trajectories keep tracking.` |
| `5.5–7.5 s` | `Cosine can lie. RankMe catches collapse.` |
| `7.5–9.5 s` | `0–80% sweep · Cosine + RankMe.` |
| `9.5–11.0 s` | `One command. Exit 0 / 1 / 2.` |
| `11.0–12.0 s` | `Test your world model before it collapses.` |

---

## 5. Continuity Rules (Common H3 Failure Modes to Guard)

1. **Sphere momentum lock:** The brass sphere must move strictly left-to-right at constant speed across Shots 1–3; re-roll if velocity reverses or jumps backward at the cut.
2. **Fog-curtain geometry lock:** Frosted panels stay vertical and parallel to the track—avoid swirling smoke clouds that obscure the wireframe trajectory.
3. **Teal-vs-red color discipline:** Keep healthy tracking and robust RankMe strictly **teal** (`jepa-base`), and collapse/static strictly **red/gray** (`jepa-weak`) so muted viewers parse the contrast in under 1 second.
4. **Shot 4 morph budget:** Spectral bars collapsing into one spike is the highest optical-flow risk shot; keep Shot 4 crisp (60 frames max) and inspect frame-to-frame optical flow before accepting.
5. **No hallucinated text:** Rely on burned-in post captions (Section 4) rather than generative text inside H3 frames.

---

## 6. Acceptance Checklist & Render Command Sketch

- [ ] `360` frames @ `30 fps`, duration `12.000 s`, no unintended frozen run `> 12` frames outside Shot 4 hold and Shot 7 title card.
- [ ] Visible motion inside first `45` frames (`1.5 s`) verified at frame `20`.
- [ ] Payoff card (`jepa-occlusion-probe` + `pip install jepa-occlusion-probe`) legible at `375 px` mobile width during final `2.5 s`.
- [ ] `ffprobe`: `h264`, `yuv420p`, `1280×720`, `+faststart` (`moov` before `mdat`).
- [ ] Social MP4 `<= 3.0 MB`; web preview `<= 1.2 MB`; `.webp` poster generated.
- [ ] Base + `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16` ONLY — zero L2/NSFW/concept LoRAs, zero hostnames, zero LAN IPs, zero credentials.

```bash
# Local ComfyUI MiniMax H3 base + turbo 4-step render sketch (SFW only)
python3 ops/comfy/render_h3_clip.py \
  --workflow minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16 \
  --prompt-file docs/H3-PROMO-STORYBOARD.md --section "Prompt Fragments" \
  --frames 360 --fps 30 --width 1280 --height 720 \
  --out out/fog_curtain_trajectory.mp4

# Social (<= 3.0 MB), web preview (<= 1.2 MB), and .webp poster
ffmpeg -i out/fog_curtain_trajectory.mp4 -c:v libx264 -pix_fmt yuv420p -movflags +faststart \
  -crf 23 -vf scale=1280:720 out/fog_curtain_trajectory_social.mp4
ffmpeg -i out/fog_curtain_trajectory.mp4 -c:v libx264 -pix_fmt yuv420p -movflags +faststart \
  -crf 30 -vf scale=1280:720 out/fog_curtain_trajectory_web.mp4
ffmpeg -i out/fog_curtain_trajectory_web.mp4 -ss 00:00:00.5 -frames:v 1 out/fog_curtain_trajectory.webp
```
