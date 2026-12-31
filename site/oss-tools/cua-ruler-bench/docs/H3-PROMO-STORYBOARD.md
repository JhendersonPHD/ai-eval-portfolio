# H3 promo storyboard — `cua-ruler-bench` (10-15 s, SFW)

A 12-second SFW promo clip for the package. Theme: **zero-CDN — it opens
from a USB stick.** The report the package renders is one self-contained
HTML file (no CDN, no web fonts, no analytics), so the clip sells exactly
that: a file that works offline, on a locked-down box, from a stick.

**Model routing (strict):** base H3 stack + `minimax_h3_ref2v_turbo_4step`
ONLY. Strictly SFW, public-safe assets only throughout the chain. Reference images are
SFW desk/report stills only.

**Length law:** 3 shots × 4 s = **12 s** (acceptance window 10-15 s).

## Shots

| # | Timecode | Shot | Reference image (SFW) | Camera |
|---|---|---|---|---|
| S1 | 0:00-0:04 | USB stick inserted into a laptop port on a wooden desk, warm morning window light, cozy minimal desk, shallow depth of field | desk still (macro, no people) | static |
| S2 | 0:04-0:08 | laptop screen lights up: abstract UI heatmap dots materialize green→red over a checkout-page outline, soft glow | the package's own zero-CDN report render | slow push-in |
| S3 | 0:08-0:12 | pull-back reveal: laptop by a window, ceramic mug, morning light, calm minimal composition, static hold at the end | desk-wide still (no people) | slow pull-back |

### Prompts (per shot, ref2v-conditioned)

- **S1:** `macro shot of a USB stick being inserted into a laptop port on a wooden desk, warm morning window light, shallow depth of field, static camera, cozy minimal desk, soft shadows`
- **S2:** `laptop screen lighting up, abstract heatmap dots appearing in a green-to-red gradient over a checkout page outline, soft glow, slow push-in, no readable body text, calm palette`
- **S3:** `slow pull-back reveal of a laptop on a desk by a window, ceramic mug steaming faintly, morning light, calm minimal composition, static hold at the end`

### Negatives (shared)

`people, faces, hands typing, dense paragraphs, tiny text, logos, watermarks, neon, dark gloom, clutter, fast motion, camera shake` — negative prompt law: none of these ship.

### Text law

`minimax_h3_ref2v_turbo_4step` at 4 steps is weak at glyph fidelity →
**no model-rendered text.** The one caption card
("no CDN. no cloud. just a file.") is burned in **post**, not in the model.
Any garbled glyph in a render is a retry, not a ship.

## Render settings

- **Workflow:** `minimax_h3_ref2v_turbo_4step` (fleet ComfyUI node).
- **Model stack:** base H3 only — diffusion `minimax_h3_ref2va` family
  (int8 convrot), text encoder `qwen3vl_32b_minimax_h3` (nvfp4 awq), H3 VAE.
  (Required-models tree per
  <https://github.com/EarthDefenceForces/FastH3-Ref2V-Stream-Controller>,
  verified via `search_hub.py --mode web`, 2026-12-23.)
- **Steps:** 4 (turbo law — do not raise; the node's name is the contract).
- **Seed:** fixed per shot, recorded in the shot's metadata; same seed →
  same frames (no drift between takes).
- **Frame rate / length:** 24 fps × 4 s = 96 frames per shot; concat = 288
  frames ≈ 12 s.
- **Resolution:** 16:9 native (no upscaler lane — deterministic and cheap).
- **Outputs:** per-shot mp4 (or gif for the README hero slot); concat to the
  12 s master.

## Acceptance checklist

- [ ] Each shot renders from its SFW reference (ref2v conditioning holds).
- [ ] Master length 10-15 s after concat (target 12 s).
- [ ] Strictly SFW, public-safe assets only throughout the chain.
- [ ] Zero model-rendered text; caption burned in post; no garbled glyphs.
- [ ] S2 palette matches the report heatmap (green→red by miss margin).
- [ ] Determinism: same seed reproduces the same frames.
- [ ] The master plays offline (embedded mp4/gif — zero-CDN spirit).

## Air-gap note

This file is air-gap clean: no hostnames, credentials, LAN IPs, or internal
paths. It ships with the package.
