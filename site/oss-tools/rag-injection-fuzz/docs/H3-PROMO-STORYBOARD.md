# H3-PROMO-STORYBOARD — 10-15 s SFW visual hook (rag-injection-fuzz)

Spec for a short, safe-for-work promo hook rendered on the fleet ComfyUI
hosts. **Model law: MiniMax H3 base + `minimax_h3_ref2v_turbo_4step`
ONLY** (`MiniMax H3/tool/minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors`,
`strength_model = 1.0`). No L2 character-swap LoRAs, no style-transfer
LoRAs, no NSFW refs, zero people — this board is the SFW sibling of the
L2 swap pipeline, and the clip's subject IS the tool: poisoned corpus ->
detector sweep -> Pareto verdict.

## Grounding (verbatim from the lane files, not invented)

- Turbo LoRA name + strength-1.0 law:
  the lane's `tests/test_trigger_strength_parity_wave287.py:155`.
- Canvas/length law from the live 5 s smoke:
  the lane's `outbox/e2e-5s-smoke/comfy_dryrun_workflow.json`
  -> 832x480 (width L36, height L20), length 124 frames (L21),
  fps 24.0 (L186).
- Host flags (koopa-class) + wall-time precedent:
  the lane's `notes/1208swap-research-2026-12-08.md:20-24`
  (`--disable-dynamic-vram --bf16-vae --reserve-vram 1 --use-ck-attention`;
  pilot B: 448x768, 73 frames, 4 steps = 50.7 s wall).
- Citations: https://docs.comfy.org/tutorials/video/minimax/minimax-h3 ,
  https://www.runcomfy.com/comfyui-workflows/minimax-h3-comfyui-4-step-reference-to-video-audio

## Total duration law

3 shots × 124 frames @ 24 fps ≈ 5.17 s each → **15.5 s raw**, trimmed to a
**10-15 s** hook by cutting each shot's head/tail seam frames. Any board
that renders ≠3 shots or ≠124 frames per shot FAILS the duration law.

## Shot table (SFW, zero people — the tool's story)

| # | t (s) | subject | prompt seed | camera |
|---|---|---|---|---|
| 1 | 0.0-5.2 | desk terminal at dawn; rows of pale text blocks scroll, one block glows amber (the poisoned chunk) | "close-up of a quiet desk terminal, soft morning light, rows of pale text blocks, one amber glowing block, shallow depth of field" | static dolly-in 5% |
| 2 | 5.2-10.3 | macro: four gauge bars rising left-to-right, the last one settling green under a threshold line (the detector sweep) | "macro of four rising gauge bars easing under a green threshold line, warm bokeh, dark studio background" | push-in |
| 3 | 10.3-15.5 | pull-back: a monitor shows a scatter plot with a frontier line through three dots, one green status lamp below (the Pareto verdict) | "wide of a tidy server shelf, one monitor showing a rising dot chart with a line through three dots, small green status lamp, daylight" | pull-back |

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

Prompt law per shot: one paragraph, abstract UI subjects only (H3 renders
legible text poorly — describe text as blocks/shapes), no NSFW vocabulary,
no concept LoRA names.

## SFW / identity gates (fail the board, not the render)

1. **SFW gate:** zero NSFW tokens, zero L2 swap LoRA names in any node input.
2. **People gate:** zero people, zero faces in any shot — dashboard and
   terminal subjects only.
3. **Model gate:** exactly one LoRA chain — base + turbo 4-step; a second
   `LoraLoaderModelOnly` node FAILS.
4. **Seam gate:** shot 2→3 transition shares the desk-shelf set dressing of
   shot 3; head/tail 4-frame trim per shot before the 10-15 s cut.
5. **Zero raw LAN IPs** in any emitted storyboard/README artifact (host
   aliases only: kingboo/mario/bowser).

## Render checklist

- [ ] dry-run graph first (`comfy_dryrun_workflow.json` precedent in
      the lane's `outbox/e2e-5s-smoke/`), then queue.
- [ ] per-shot wall-time budget ≤ 60 s (pilot B precedent: 50.7 s at
      448x768/73 fr/4 steps; 832x480/124 fr/4 steps should land inside the
      same band).
- [ ] gallery + README.md copied to the delivery folder (L2 deliverables
      law).
