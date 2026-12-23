# H3 promo storyboard — 10-15 s SFW clip

Shot-level storyboard for the promo clips this package QA-s. **Model law:
MiniMax H3 base + `minimax_h3_ref2v_turbo_4step` LoRA only — zero L2/NSFW
refs, zero concept LoRAs.** The node graph, turbo recipe, and length math
live in [`COMFYUI-WORKFLOW-SPEC.md`](COMFYUI-WORKFLOW-SPEC.md); this doc is
the shot plan and the per-shot QA expectations that map onto the artifact
detectors.

## Format laws

- Duration: 10-15 s; **12 s recommended** (`length: 288` @ 24 fps; 10 s =
  240, 15 s = 360).
- 480 px height; h264 mp4, crf 16 (`CreateVideo`/`SaveVideo`).
- Single subject, static or slow camera, mouth region clear and
  unobstructed — the clip exists to be lag-measured.
- SFW law: wardrobe/scene/posture stay SFW; persona identity comes from
  `refs/<persona>_face.png` + `refs/<persona>_body.png`, not the prompt.
- Fixed `noise_seed` per persona for reproducible demos.

## Shot table (12 s demo, 288 frames @ 24 fps)

| shot | time | frames | action | QA expectation |
|---|---|---|---|---|
| S1 settle | 0.0-1.5 s | 0-35 | persona settles into framing, mouth closed | `freeze_runs` may start at frame 0; seam quiet |
| S2 speech | 1.5-10.5 s | 36-251 | one natural sentence, moderate hand motion, mouth clearly visible | `lag_frames <= 2`; `flicker_spikes` empty; **no `freeze_runs` inside the stretch** |
| S3 outro hold | 10.5-12.0 s | 252-287 | settle to neutral hold | trailing `freeze_runs` expected; no seam spikes |

Prompt law per shot: one paragraph, single subject, register matches the
cinematic live-action photoreal precedent; no NSFW vocabulary, no concept
LoRA names. The three shots are ONE render (the graph runs the full
`length`); the table is the QA window map, not three separate graphs.

## Per-shot QA mapping (detector semantics)

Run `h3-video-eval analyze --fps 24 --json` on the dumped clip (mono WAV +
P6 PPM frames, see QUICKSTART), then read the `artifacts` block against
the shot windows:

| observation | window | diagnosis | action |
|---|---|---|---|
| `freeze_runs` inside S2 | 36-251 | stalled avatar (repeating-first-words signature) | re-render; check Fish S3 tag profile |
| `seam_spikes` at 36-40 | S2 onset | mouth-to-anchor seam jump | mouth-box recalibration or anchor re-time |
| `flicker_spikes` scattered | any | render instability | verify turbo recipe: sigma shift 12/3, euler, steps 4, strength 1.0 |
| `lag_frames > 2` | S2 | mouth lags audio > ~83 ms | seam-gate blocker; anchor re-time |
| `score` near 0 | any | correlation weak | flat audio or dead frames; re-dump with `-vsync 0` |

## Citations (live, 2026-12-23)

Storyboard practice (search_hub web):

- https://www.powerproduction.com/blog/quicktips-the-10-second-storyboard/
  — 10-second storyboards: fewer beats, one idea per shot.
- https://ltx.studio/blog/storyboard-techniques — 2026 storyboard
  techniques for short-form film.
- https://superpixel.sg/blog/how-to-storyboard-an-animation/ — beat-level
  clarity and readability as the storyboard's job.

Model/turbo law citations are inherited from
[`COMFYUI-WORKFLOW-SPEC.md`](COMFYUI-WORKFLOW-SPEC.md) §Citations
(docs.comfy.org turbo step counts; aicu.ai five-changes/4.17x;
comfyui-wiki v0.1 LoRA card; Comfy-Org official ref2v template).
