# H3 clip storyboard — "The Looping Corridor"

**10–15 s SFW visual hook clip for `agent-zombie-trace`.** Looping-corridor
metaphor: a tiny courier robot keeps handing the exact same empty clipboard to
a receptionist — every handoff stamped `OK`, the token meter climbing, zero
output — until an alarm bell breaks the loop and the span waterfall appears.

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
| 1 | 0–45 | 0.0–1.5 s | **Hook.** A long quiet corridor, tiled floor in one-point perspective. A tiny courier robot is ALREADY mid-handoff at frame 1: it slides a blank clipboard across the receptionist's desk. The receptionist stamps it `OK` without looking. Motion at frame 1. | Static wide, slow push-in | "HTTP 200. Everything fine?" |
| 2 | 46–105 | 1.5–3.5 s | The same handoff repeats — identical clipboard, identical `OK` stamp, identical posture — three times in a jump-cut loop. A wall-mounted token meter climbs with every repeat: `800 · 1,600 · 2,400 · 3,200`. The clipboard stays blank; an `OUTPUT: 0` tag glows on it. | Locked-off repeating framing, jump cuts | "Four fetches. Zero output." |
| 3 | 106–165 | 3.5–5.5 s | **The alarm.** A small brass alarm bell rings overhead; a red shockwave breaks the corridor's symmetry. The robot freezes mid-handoff, clipboard tilted, `OK` stamp still wet. The receptionist looks UP for the first time. | Snap zoom on the robot, 2-frame hold | "Nothing errored. Nothing changed." |
| 4 | 166–225 | 5.5–7.5 s | The frozen handoffs transform into a span waterfall: four identical red bars stack on a timeline sheet, each labelled `tool.fetch_page ×4 — SILENT ZOMBIE LOOP`, a waste tag reads `3,200 tokens burned · 0 output`. | Overhead flat-lay morph | "Silent-zombie loop: 3,200 tokens wasted." |
| 5 | 226–285 | 7.5–9.5 s | Second beat on the same sheet: an amber retry row — two `ERROR` stamps then one `OK` — labelled `RETRY LOOP · 200 wasted`. Different verdict, same tool; the sheet keeps both visible. | Slow pan across the sheet | "Visible retries cost less — but they cost." |
| 6 | 286–330 | 9.5–11.0 s | The corridor dissolves into the full report: verdict banner `ZOMBIE`, summary cards (14 spans · 4,290 tokens in · 3,400 wasted), filter chips `All / Zombies / Retries`. The little robot and bell shrink into a watermark in the corner. | Pull back to flat-lay | "One trace. One zombie. rc 2." |
| 7 | 331–360 | 11.0–12.0 s | **Payoff.** Title card on the clean sheet: `agent-zombie-trace` + `pip install agent-zombie-trace` + `jonathonhendersonphd.com`. | Static hold, 30 frames | "Catch the loops that never error." |

## 3. Prompt fragments (for `minimax_h3_ref2v_turbo_4step`)

Shot 1 (base):

```
One-point-perspective corridor still life: a tiny friendly courier robot
slides a blank clipboard across a wooden receptionist desk while a bored
receptionist stamps it with an OK stamp, muted teal and warm amber palette,
soft single light source at the corridor's end, 1960s animation-budget
aesthetic, clean silhouettes, no people faces, SFW.
```

Shot 2 (the loop):

```
Identical repeating framing: a small courier robot hands the same empty
clipboard to a receptionist four times, a wall-mounted mechanical token
meter climbs with each handoff, a glowing tag on the clipboard reads
OUTPUT 0, jump-cut loop feel, muted corridor palette, no people, SFW.
```

Shot 3 (the alarm):

```
Macro three-quarter view of a tiny courier robot frozen mid-handoff, a brass
alarm bell ringing overhead casting a red shockwave across a tiled corridor,
clipboard tilted mid-slide, wet OK stamp, dust motes in one light shaft,
cinematic freeze-frame tension, no people, SFW.
```

Shot 4 (the waterfall):

```
Overhead flat-lay of an audit sheet on dark wood: four identical red span
bars stacked on a timeline, a stamp reading SILENT ZOMBIE LOOP, a small
tag reading 3200 tokens burned, the frozen courier robot faint as a
watermark in the corner, even studio light, no people, SFW.
```

Shot 6 (the report):

```
Flat-lay of a clean observability report sheet: a red ZOMBIE banner, summary
metric cards, a span waterfall with red amber and green bars, three filter
chips, tiny courier-robot and alarm-bell watermark in the corner, even
studio light, no people, SFW.
```

## 4. Caption timeline (burned-in, final text)

| t | Caption |
|---|---|
| 0.0–1.5 s | HTTP 200. Everything fine? |
| 1.5–3.5 s | Four fetches. Zero output. |
| 3.5–5.5 s | Nothing errored. Nothing changed. |
| 5.5–7.5 s | Silent-zombie loop: 3,200 tokens wasted. |
| 7.5–9.5 s | Visible retries cost less — but they cost. |
| 9.5–11.0 s | One trace. One zombie. rc 2. |
| 11.0–12.0 s | Catch the loops that never error. |

## 5. Render checklist

- [ ] 360 frames rendered, no duplicated/blank frames at the loop jump-cuts
- [ ] Captions legible at 1280×720 muted; no caption inside the first 12 frames
- [ ] Token meter digits climb monotonically across shot 2 (800 → 3,200)
- [ ] MP4 ≤ 3.0 MB, `yuv420p`, `+faststart`; web preview ≤ 1.2 MB + `.webp` poster
- [ ] Final 2.5 s holds the tool name + install line
- [ ] Zero L2 assets, zero hostnames, zero secrets in prompts and filenames
