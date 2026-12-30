# ComfyUI workflow spec — 10-15 s SFW demo clip (MiniMax H3 ref2v turbo)

Spec for generating the demo clips this package QA-s: **10-15 seconds,
base model + `ref2v_turbo_4step` LoRA only — Strictly SFW, public-safe
assets only.** Node graph mirrors the lane's working precedent
(`outbox/e2e-5s-w383-*/comfy_dryrun_workflow.json`, ComfyUI API format)
with the official Turbo recipe applied.

## Model table

| slot | file | notes |
|---|---|---|
| UNET (base) | `MiniMax H3/base model/minimax_h3_fl2va_pruned_int8_convrot.safetensors` | `weight_dtype: default` |
| LoRA (tool) | `MiniMax H3/tool/minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors` | `LoraLoaderModelOnly`, `strength_model: 1.0`. The `ref2v`+`comfyui` file — NOT the `fl2v` variant (easy silent-mistake walk-in) |
| CLIP | `qwen3vl_32b_minimax_h3_int8_convrot.safetensors` | `device: default`, `type: minimax` |
| VAE (video) | `minimax_h3_video_vae_fp16.safetensors` | |
| VAE (audio) | `minimax_h3_audio_vae_fp32.safetensors` | |

## Node graph (ComfyUI API JSON)

| id | class_type | key inputs |
|---|---|---|
| 1 | `UNETLoader` | `unet_name` = base model; `weight_dtype: default` |
| 2 | `LoraLoaderModelOnly` | `lora_name` = ref2v_turbo_4step; `model: ["1", 0]`; `strength_model: 1.0` |
| 3 | `CLIPLoader` | `clip_name` = qwen3vl; `type: minimax` |
| 4 | `VAELoader` | video VAE fp16 |
| 5 | `VAELoader` | audio VAE fp32 |
| 10 | `MiniMaxH3ReferenceToVideo` | `model` chain via 21; `clip: ["3",0]`; `vae: ["4",0]`; `audio_vae: ["5",0]`; `ref_image_1: ["50",0]`; `ref_image_2: ["51",0]`; `ref_image_size: "max"`; `height: 480`; `length`: see below; `prompt`: SFW law below |
| 20 | `MiniMaxH3SigmaShift` | `model: ["2", 0]`; `shift_video: 12.0`; `shift_audio: 3.0` |
| 21 | `BasicGuider` | `conditioning: ["10", 0]`; `model: ["20", 0]` |
| 22 | `KSamplerSelect` | `sampler_name: "euler"` |
| 23 | `RandomNoise` | `noise_seed`: fixed integer for reproducible demos |
| 24 | `BasicScheduler` | `model: ["20", 0]`; `scheduler: "simple"`; `denoise: 1.0`; `steps: 4` |
| 25 | `SamplerCustomAdvanced` | `guider: ["21",0]`; `latent_image: ["10",1]`; `noise: ["23",0]`; `sampler: ["22",0]`; `sigmas: ["24",0]` |
| 31 | `VAEDecode` | `samples: ["25",0]`; `vae: ["4",0]` |
| 32 | `VAEDecodeAudio` | `samples: ["25",0]`; `vae: ["5",0]` |
| 34 | `CreateVideo` | `images: ["31",0]`; `audio: ["32",0]`; `fps: 24.0` |
| 35 | `SaveVideo` | `codec: h264`, `format: mp4`, `crf: 16`; `filename_prefix` per demo persona |
| 50 | `LoadImage` | `refs/<persona>_face.png` |
| 51 | `LoadImage` | `refs/<persona>_body.png` |

**No nodes 2b/2c** (the precedent's two extra concept LoRAs) — this spec
is SFW-only, and the SigmaShift takes its `model` input straight from
node 2 (the turbo LoRA), not from a concept-LoRA chain.

## Length math (10-15 s @ 24 fps)

`length` in `MiniMaxH3ReferenceToVideo` is a FRAME count; `CreateVideo.fps`
is 24.0. So:

| target duration | `length` |
|---|---|
| 10 s | 240 |
| 12 s (recommended demo) | 288 |
| 15 s | 360 |

The 5 s precedent (`e2e-5s-*`) used `length: 124` (~5.2 s); the turbo
spec's 288 frames keeps the same 480 px height.

## Turbo recipe — five changes, not one

Per the official Turbo LoRA write-up (citations below), adding the LoRA and
dropping steps is NOT enough:

1. `LoraLoaderModelOnly` at **strength 1.0** (the `ref2v`+`comfyui` file).
2. `MiniMaxH3SigmaShift` with **video 12 / audio 3**. Without it you are
   running a 20-step schedule that stops early — output looks like a bad
   LoRA but isn't.
3. Steps **20 → 4** (`BasicScheduler.steps: 4`).
4. Sampler **res_multistep → euler** (`KSamplerSelect`).
5. Rewire **UNETLoader → LoRA → SigmaShift → BasicGuider**.

Measured speedups: 4.74x (RTX 4070, 384x672, kamimoto) and 4.17x
(1344x768, aicu.ai re-run) — the speedup survives higher resolution.

## SFW prompt law

- Cinematic live-action photoreal register is allowed (matches precedent
  style prefix); wardrobe/scene/posture must remain Strictly SFW, public-safe
  assets only.
- Persona identity comes from the two reference images (`refs/*_face.png`,
  `refs/*_body.png`), not from the prompt.
- One paragraph, single subject, static/slow camera; the demo exists to be
  lag-measured, so keep body motion moderate and the mouth region clear.

## Verification loop

1. Dry-run the graph as ComfyUI API JSON (same shape as the lane's
   `comfy_dryrun_workflow.json` files) before any render.
2. Render the 12 s SFW demo clip.
3. Dump + measure with this package (see `QUICKSTART.md`):
   `ffmpeg` → mono WAV + PPM frames @ 24 fps → `h3-video-eval analyze
   --fps 24 --json`.
4. Success criteria: `lag_frames` within the seam-gate tolerance (≤ 2
   frames ≈ 83 ms), `score` clearly above zero, filmstrip opens offline.

## Citations (live, 2026-12-23)

- https://docs.comfy.org/tutorials/video/minimax/minimax-h3 — step counts:
  turbo on → **4** for R2V/Multiframe/Fun ControlNet, 8 for T2V/I2V.
- https://aicu.ai/comfy/blog/2026-08-18-h3-turbo-lora — the five changes;
  4.17x at 1344x768; sigma-shift failure mode.
- https://comfyui-wiki.com/en/news/2026-08-13-minimax-h3-turbo-ref2v —
  v0.1 LoRA card (Ref2VA, 544p mixed-AR training, shifts 12/…, 4 NFE).
- https://github.com/Comfy-Org/workflow_templates/blob/main/templates/video_minimax_h3_r2v.json —
  official ref2v template.
- https://comfy.org/hub/workflows/minimax-h3-reference-to-video-46a303cbccf9 —
  hub workflow (turbo 4-step toggle).
- Lane precedent (files are truth): the lane's `outbox/e2e-5s-w383-*/comfy_dryrun_workflow.json`
  and its `config/comfyui_model_inventory.json`.
