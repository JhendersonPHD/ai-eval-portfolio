# H3-PROMO-STORYBOARD — 10–15 s SFW visual hook (kv-slo-bench / fleet telemetry)

Spec for a short, safe-for-work promo hook rendered on the fleet ComfyUI
hosts. **Model law: MiniMax H3 base + `minimax_h3_ref2v_turbo_4step` ONLY**
(`MiniMax H3/tool/minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors`,
`strength_model = 1.0`). No L2 character-swap LoRAs, no style-transfer LoRA,
no NSFW refs — this board is the SFW sibling of the L2 swap pipeline.

## Grounding (verbatim from the lane, not invented)

- Turbo LoRA name + strength-1.0 law: the lane's `tests/test_trigger_strength_parity_wave287.py:155`.
- 4-step ref2v config precedent: the lane's `scripts/pilot_1208b_wave1.py`
  `C1_refpic_turbo4` = `guide="refvideo", steps=4, cfg=1.0, turbo=True`.
- Canvas/length law from the live 5 s smoke: the lane's `outbox/e2e-5s-smoke/comfy_dryrun_workflow.json`
  → 832x480, 24 fps, length 124 frames (≈5.17 s per shot).
- Host flags (koopa-class): `--disable-dynamic-vram --bf16-vae --reserve-vram 1 --use-ck-attention`
  (the lane's `notes/1208swap-research-2026-12-08.md`).
- Citations: https://docs.comfy.org/tutorials/video/minimax/minimax-h3 ,
  https://www.runcomfy.com/comfyui-workflows/minimax-h3-comfyui-4-step-reference-to-video-audio

## Total duration law

3 shots × 124 frames @ 24 fps ≈ 5.17 s each → **15.5 s raw**, trimmed to a
**10–15 s** hook by cutting each shot's head/tail seam frames. Any board that
renders ≠3 shots or ≠124 frames per shot FAILS the duration law.

## Shot table

| # | t (s) | subject (SFW only) | prompt seed | camera |
|---|---|---|---|---|
| 1 | 0.0–5.2 | a terminal window on a desk at dawn, green telemetry lines scrolling | "close-up of a quiet desk terminal, soft morning light, scrolling green log lines, shallow depth of field" | static dolly-in 5% |
| 2 | 5.2–10.3 | the same terminal zooms into a glowing SLO gauge needle settling under a threshold line | "macro of an analog gauge needle easing under a green threshold line, warm bokeh" | push-in |
| 3 | 10.3–15.5 | pull-back to the desk: three hosts' status lamps (windtoad/firetoad/mario) all green | "wide of a tidy server shelf, three small green status lamps, clean cable management, daylight" | pull-back |

Shared per-shot settings (all shots identical except prompt/camera):

```
model:        MiniMax H3 base (host default checkpoint)
lora:         MiniMax H3/tool/minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors
strength:     1.0
steps:        4
cfg:          1.0
size:         832x480
fps:          24
length:       124 frames
hosts:        kingboo / mario / bowser :8188 (live ComfyUI, native only)
```

## SFW / identity gates (fail the board, not the render)

1. **SFW gate:** zero NSFW tokens, zero L2 swap LoRA names in any node input.
2. **Model gate:** exactly one LoRA chain — base + turbo 4-step; a second
   `LoraLoaderModelOnly` node FAILS.
3. **Seam gate:** shot 2→3 transition shares the desk-shelf set dressing of
   shot 3; head/tail 4-frame trim per shot before the 10–15 s cut.
4. **Zero raw LAN IPs** in any emitted storyboard/README artifact (host
   aliases only: kingboo/mario/bowser).

## Render checklist

- [ ] dry-run graph first (`comfy_dryrun_workflow.json` precedent in
      the lane's `outbox/e2e-5s-smoke/`), then queue.
- [ ] per-shot wall-time budget ≤ 60 s (pilot B precedent: 448x768/73 fr/4
      steps = 50.7 s; 832x480/124 fr/4 steps should land inside the same band).
- [ ] gallery + README.md copied to the delivery folder (L2 deliverables law).
