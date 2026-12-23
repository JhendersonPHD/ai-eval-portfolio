# H3 clip storyboard — "The Courtroom Scale Swap"

**10–15 s SFW visual hook clip for `judge-drift-check`.** Courtroom metaphor:
two identical argument tablets sit on a brass balance scale; swap their pans
and the scale tips toward whichever tablet was placed *first* — the judge's
own position bias, made visible.

Every asset here is SFW and air-gapped: base/turbo H3 pipeline only, zero L2
assets, zero concept/NSFW LoRAs, zero hostnames, zero credentials, zero LAN IPs.

## 1. Deliverable spec

| Property | Value |
|---|---|
| Duration | 12.0 s (360 frames @ 30 fps) — inside the 10–15 s window |
| Frame count / fps | 360 frames, 30 fps (240–360 @ 24 fps is the fallback) |
| Primary render | 1280×720, H.264 `yuv420p`, `+faststart`, **≤ 3.0 MB** social MP4 |
| Web preview | 1280×720, **≤ 1.2 MB** + `.webp` poster |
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
| 1 | 0–45 | 0.0–1.5 s | **Hook.** A brass balance scale on a dark courtroom bench, two identical clay tablets stamped `A` and `B` already mid-swap by an unseen hand — motion at frame 1. The scale is level for one frame, then starts to tip. | Static wide, slight push-in | "Same answers. Same judge." |
| 2 | 46–105 | 1.5–3.5 s | Close on the pans: tablet `B` now sits in the LEFT pan, `A` in the right. The scale tips hard toward the left — toward whichever tablet was placed first. A chalk arrow marks the heavy side: `POSITION`. | Slow push toward the beam | "…but the scale tips for whoever went first." |
| 3 | 106–165 | 3.5–5.5 s | Swap back: `A` returns to the left pan. The scale now tips right, mirroring the first tip. A red wax stamp slams between the pans: `FLIP`. | Snap zoom, 2-frame hold | "Swap the order, flip the verdict." |
| 4 | 166–225 | 5.5–7.5 s | Faster beat: a wooden gavel comes down; the bench scoreboard flickers `4 flips / 11 pairs` then `α = -0.16 · unreliable`. The tablets' faces (simple painted eyes) look startled, then neutral. | Quick cuts, 20 frames each | "Position bias. Reliability below chance." |
| 5 | 226–285 | 7.5–9.5 s | Second bias beat: one tablet grows visibly longer (parchment unrolls from it) and the scale tips toward the extra length; a second stamp: `VERBOSITY`. The scale righted itself only when the extra length was trimmed away. | Overhead 3/4 | "Or it just rewards length." |
| 6 | 286–330 | 9.5–11.0 s | The courtroom dissolves into a clean report sheet: decision banner `BLOCK`, metric cards (flip rate, alpha band, verbosity table), filter chips on a swap-pair table. The brass scale dims to a border watermark. | Pull back to flat-lay | "11 swap pairs · 4 flips · BLOCK" |
| 7 | 331–360 | 11.0–12.0 s | **Payoff.** Title card on the clean sheet: `judge-drift-check` + `pip install judge-drift-check` + `jonathonhendersonphd.com`. | Static hold, 30 frames | "Check your judge before you trust the score." |

## 3. Prompt fragments (for `minimax_h3_ref2v_turbo_4step`)

Shot 1 (base):

```
Courtroom still life: an antique brass balance scale on a dark oak bench, two
identical clay tablets stamped A and B swapping pans mid-motion, one pan
already descending, warm key light from frame left, shallow depth of field,
1950s animation-budget aesthetic, clean silhouettes, no people, SFW, muted
brass and oxblood palette.
```

Shot 3 (the stamp):

```
Macro three-quarter view of a balance scale beam tipping hard to the right, a
red wax stamp shaped like the word FLIP pressed between two clay tablets,
dust motes in a single light shaft, dark courtroom vignette, cinematic, no
people, SFW.
```

Shot 5 (verbosity):

```
Overhead view of a courtroom bench: one clay tablet unrolls a long parchment
scroll that physically weighs its pan down, the brass scale tipping toward
the scroll, a small wooden gavel resting nearby, warm top light, clean
silhouettes, no people, SFW.
```

Shot 6 (the report):

```
Flat-lay of a clean audit report sheet on dark oak: a red BLOCK banner, three
metric cards, a table of swap-pair rows with round filter chips, the brass
balance scale faint as a watermark in the corner, even studio light, no
people, SFW.
```

## 4. Caption timeline (burned-in, final text)

| t | Caption |
|---|---|
| 0.0–1.5 s | Same answers. Same judge. |
| 1.5–3.5 s | …but the scale tips for whoever went first. |
| 3.5–5.5 s | Swap the order, flip the verdict. |
| 5.5–7.5 s | Position bias. Reliability below chance. |
| 7.5–9.5 s | Or it just rewards length. |
| 9.5–11.0 s | 11 swap pairs · 4 flips · BLOCK |
| 11.0–12.0 s | Check your judge before you trust the score. |

## 5. Render checklist

- [ ] 360 frames rendered, no duplicated/blank frames at the swap cuts
- [ ] Captions legible at 1280×720 muted; no caption inside the first 12 frames
- [ ] MP4 ≤ 3.0 MB, `yuv420p`, `+faststart`; web preview ≤ 1.2 MB + `.webp` poster
- [ ] Final 2.5 s holds the tool name + install line
- [ ] Zero L2 assets, zero hostnames, zero secrets in prompts and filenames
