# Launch Content Pack: `h3-video-eval` (`v0.1.0`)

**Cadence Slot:** Roadmap Days 1–4 (`2026-12-23` draft — **0 external posts published**, owner-gated)  
**Package Path:** `l3-portfolio/oss-tools/h3-video-eval/`  
**H3 Storyboard & Spec Sources:** `l3-portfolio/oss-tools/h3-video-eval/docs/H3-PROMO-STORYBOARD.md` · `l3-portfolio/h3-clips/specs/h3ve_lipsync_seam_flicker_hud.spec.json`  
**Verified Local Test Suite:** `32 passed in 0.19s` core suite (stdlib-only Python >= 3.9, MIT, zero runtime dependencies)  
**Strict L3 SFW Air-Gap:** Verified 100% SFW · 0 credentials · 0 private LAN IPs · 0 internal hostnames

---

## Part 1 — Long-Form Technical Tutorial

### How to Pinpoint the Exact Frame AI Video Fails (Without Scrubbing)

Generated talking-head and avatar videos rarely fail loudly. A clip can look crisp at thumbnail scale, pass a global VBench or FVD summary score (`https://arxiv.org/html/2607.06401`, `https://github.com/GenRender-Hub/Awesome-Generative-Renderers`), and still feel subtly uncanny the second you press play:

- **Audio-visual lip-sync lag:** Under ITU-R BT.1359-1 (`https://en.wikipedia.org/wiki/Audio-to-video_synchronization`), expert viewers detect lip-sync drift as tight as **+45 ms audio lead to −125 ms audio lag**. A September 2026 empirical evaluation of AI-generated speech video (`https://www.mdpi.com/1424-8220/26/24/8074`) found that ITU-R BT.1359-1 detectability thresholds were exceeded in **60.9–88.4% of trials** and acceptability thresholds in **31.6–59.4% of trials**. At 24 fps, even a 3-frame lag is `125 ms`—already at the edge of viewer discomfort.
- **Temporal luminance flicker:** A single unstable denoising step pops whole-frame brightness for one frame and vanishes before a human reviewer can pause on it.
- **Mid-speech frame freezes:** The avatar stalls on identical frames while the voice track keeps talking—invisible in single-frame aesthetic metrics.
- **Mouth-to-anchor seam spikes:** Sudden pixel jumps restricted to the mouth bounding box when the avatar transitions into or out of speech.

You do not always need a multi-gigabyte neural SyncNet or GPU vision model just to catch these four mechanical defects before human review. I built **`h3-video-eval`** (`v0.1.0`): a pure-Python standard-library CLI (zero third-party runtime dependencies) that measures WAV energy-envelope vs mouth-region motion cross-correlation lag, flags temporal flicker, frame freezes, and mouth-seam spikes, and renders **one self-contained, zero-CDN annotated HTML filmstrip** with inline base64 PNG frames and color-coded defect badges.

---

### 1. Install & 10-Second Verified Guided Demo

```bash
pip install -e .        # or once on PyPI: uv tool install h3-video-eval
h3-video-eval demo --out ./demo-out
```

`demo` synthesizes a 24-frame (`3.0 s @ 8 fps`), 8 kHz mono 16-bit WAV + P6 PPM sequence with a **known 2-frame mouth lag**, analyzes it end to end, and writes `./demo-out/filmstrip.html` (`~23.5 KB`, zero CDN). Exact verified output (`rc = 0`):

```text
demo: lag=2 frames (0.250 s), score=0.610, 24 frames, flicker=0 freeze_runs=3 seam=0 -> ./demo-out/filmstrip.html
```

Now run `analyze --json` directly on the generated clip dump to inspect the deterministic machine-readable payload (`rc = 0`):

```bash
h3-video-eval analyze \
  --audio ./demo-out/demo.wav \
  --frames ./demo-out/frames/frame_*.ppm \
  --fps 8 \
  --json
```

Verified JSON summary fields:

| Field | Verified Value | What It Means |
|---|---|---|
| `fps` / `n_frames` | `8.0` / `24` | 3.0 s clip (`demo.wav` `48,044 B`) |
| `lag_frames` / `lag_seconds` | `2` / `0.25` | Positive lag = mouth trails audio by `2` frames (`250 ms`) |
| `score` | `0.610` (`0.61003579383065`) | Peak normalized cross-correlation at `k = +2` |
| `mouth_box` | `[19, 24, 44, 38]` | Default lower-centre heuristic on `64×48` frames |
| `artifacts.flicker_spikes` | `[]` | Zero whole-frame luminance pops |
| `artifacts.freeze_runs` | `[[0, 4], [8, 11], [16, 23]]` | Expected silent holds before, between, and after speech bursts |
| `artifacts.seam_spikes` | `[]` | Zero mouth-region outlier jumps |

Look at `per_frame`: audio energy jumps to `0.600` on frames `3..5` and `10..13`, while mouth motion peaks on frames `5..8` and `12..16`—exactly `+2` frames later.

---

### 2. The Six Deterministic Measurements

| Signal | Exact Algorithm (Pure Stdlib) | Filmstrip Badge & Threshold |
|---|---|---|
| **Audio energy envelope** | Per-video-frame RMS of mono PCM WAV (`wave` module; 8/16/24/32-bit PCM, stereo mixed down to mono) | Green bottom bar per frame |
| **Mouth-region motion** | Mean absolute RGB pixel delta inside `--mouth-box x0,y0,x1,y1` (default: lower-centre heuristic) | Cyan bottom bar per frame |
| **Cross-correlation lag** | Integer shift `k ∈ [-max_lag, +max_lag]` maximizing normalized cross-correlation of `motion[i + k]` vs `energy[i]` (ties resolve to smaller `|k|`) | Header summary (`> 2` frames @ 24 fps = `> 83 ms`) |
| **Temporal flicker** (`temporal_flicker`) | Whole-frame mean absolute pixel delta; flags frames exceeding `mean + 3.0 * std` (frame 0 excluded) | **Red** badge on filmstrip |
| **Frame freeze** (`frame_freeze`) | Maximal inclusive `[start, end]` runs of consecutive identical frames (`diff <= 0.0`) | **Grey** badge on filmstrip |
| **Mouth-seam spikes** (`mouth_seam`) | Mouth-box motion outliers exceeding `mean + 3.0 * std` (frame 0 excluded) | **Magenta** badge on filmstrip |

**Subtle diagnostic detail verified live:** a single-frame brightness flash at frame `14` on a smooth 24-frame sequence (`lag=0 frames (0.000 s), score=0.360, 24 frames @ 24 fps, flicker=2 freeze_runs=0 seam=0`) flags **`flicker_spikes: [14, 15]`**—both the sudden jump *into* the flash (`13 -> 14`) and the sudden snap *back* (`14 -> 15`). Seeing an adjacent pair in `flicker_spikes` immediately tells you it was a 1-frame pop rather than a sustained scene cut.

---

### 3. Auditing Real MP4 Clips (Watch Out for `-vsync 0`)

Dump mono WAV + P6 PPM frames with `ffmpeg` and pass them straight into `h3-video-eval analyze`:

```bash
ffmpeg -i clip.mp4 -ac 1 -ar 16000 clip.wav
mkdir -p frames && ffmpeg -i clip.mp4 -vsync 0 frames/frame_%03d.ppm

h3-video-eval analyze \
  --audio clip.wav \
  --frames frames/frame_*.ppm \
  --fps 24 \
  --mouth-box 0.30,0.52,0.70,0.82 \
  --out filmstrip.html
```

**Why `-vsync 0` is mandatory:** on variable-frame-rate (VFR) MP4s, omitting `-vsync 0` lets `ffmpeg` drop duplicate frames—silently hiding the exact `freeze_runs` you are trying to catch.

For Python pipelines or custom QA gates, all three artifact detectors are also exposed in one canonical registry:

```python
from h3_video_eval import DETECTORS, read_ppm

frames = [read_ppm(p) for p in sorted(frame_paths)]
counts = {name: len(fn(frames)) for name, fn in DETECTORS.items()}
# keys: 'frame_freeze', 'mouth_seam', 'temporal_flicker'
```

### 4. Practical Triage Cheat Sheet & Honest Scope Boundary

| Observation | Diagnosis | Next Fix |
|---|---|---|
| `freeze_runs` inside an active speech stretch | Avatar stalled mid-sentence | Re-render segment; check audio conditioning / seed |
| `seam_spikes` right at speech onset | Mouth-to-anchor seam jump | Re-time anchor frame or tune `--mouth-box` |
| `flicker_spikes` paired (`[k, k+1]`) or scattered | Denoising pop / sampler instability | Check sigma shift, step count, or turbo LoRA strength |
| `lag_frames > 2` at `24 fps` (`> 83 ms`) | Perceptible lip-sync lag | Re-align audio offset before publishing |

**Scope boundary:** `h3-video-eval` is a deterministic signal-processing pre-gate, not a perceptual semantics judge. It will not tell you whether a face matches a celebrity likeness or whether hands have six fingers—it runs in milliseconds on CPU with zero dependencies so broken lip-sync, freezes, and flicker never waste human review time.

---

## Part 2 — 10–15s SFW H3 Visual-Hook Clip Script ("The Glitch-Freeze Eval HUD")

- **Asset Spec:** `12.0s` (`288 frames @ 24 fps`; `360 frames @ 30 fps` optional), `1280×720` H.264 `yuv420p` `+faststart`, `<= 3.0 MB` social MP4 (`<= 1.2 MB` web preview + `.webp` poster), optional `1080×1920` vertical center-safe crop for Shorts/Reels.
- **Model & Air-Gap Law:** Local ComfyUI MiniMax H3 base + `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16` (**100% SFW, zero L2/NSFW assets, zero concept LoRAs, zero internal hostnames or credentials**).
- **Hook Timing (`0.0–1.5s`, motion at frame 1):** A holographic dark-glass evaluation HUD glides across a warm backlit filmstrip; on frame 1, a cyan audio waveform and mouth-motion trace visibly separate out of phase while a red marker snaps onto a flickering frame cell.

### Shot-by-Shot Script & Muted-Feed Caption Timeline

| Shot | Frames (24 fps) | Time | Visual Action & Camera | Burned-In Caption (Muted Feed) |
|---|---:|---|---|---|
| 1 | `0–35` | `0.0–1.5s` | **Hook.** Slow camera push-in over dark-glass eval HUD floating above a warm filmstrip. Cyan audio wave peaks two cells ahead of the mouth-motion pulse—immediate motion at frame 1. | `Spot the 2-frame lip-sync lag.` |
| 2 | `36–83` | `1.5–3.5s` | HUD caliper locks between waveform peak (`f=3`) and mouth-motion peak (`f=5`), stamping `LAG +2f (250 ms)`. | `Audio leads mouth by 250 ms.` |
| 3 | `84–131` | `3.5–5.5s` | Filmstrip advances; an amber flicker heatmap spikes sharply across a bright flashing cell (`f=14–15`), snapping a **RED** `FLICKER` tag onto the cell. | `One-frame flicker? Caught.` |
| 4 | `132–179` | `5.5–7.5s` | Three consecutive cells lock identically under a **GREY** `FREEZE` bracket while the green audio track keeps moving beneath them. | `Avatar stalled mid-speech? Caught.` |
| 5 | `180–215` | `7.5–9.0s` | Magnifier zooms on the lower-centre mouth bounding box; a **MAGENTA** `SEAM` ping marks an abrupt mouth-box jump. | `Mouth-seam pop? Pinpointed.` |
| 6 | `216–251` | `9.0–10.5s` | Pull back to the real self-contained HTML filmstrip: base64 PNG thumbnails with bounding boxes, energy/motion bars, and red/grey/magenta badges (`0 CDN`). | `One offline HTML filmstrip. Zero deps.` |
| 7 | `252–287` | `10.5–12.0s` | **Payoff.** Clean hold: `h3-video-eval` + `pip install h3-video-eval` + `jonathonhendersonphd.com`. | `Stop scrubbing AI video frame by frame.` |

### ComfyUI MiniMax H3 Base Prompt Anchor (Aligned with `h3ve_lipsync_seam_flicker_hud.spec.json`)

> *"Evaluation HUD visual hook, cinematic 2.5D stylized render, dark glass UI over a warm film-strip backdrop: a glowing cyan waveform lip-sync track and an amber flicker heatmap scroll across a holographic HUD panel; red seam markers snap onto film-strip cells one by one, localizing the defects; single-subject motion, slow camera push-in, teal-and-amber accent lighting, high contrast, clean studio lighting, no on-screen text, SFW."*

- **QA Window Map for Avatar Demo Clips (`docs/H3-PROMO-STORYBOARD.md`):** For live talking-head QA demos (`288 frames @ 24 fps`), treat `0–35` (`0.0–1.5s`) as settle (leading `freeze_runs` allowed), `36–251` (`1.5–10.5s`) as active speech (`lag_frames <= 2`, zero `flicker_spikes`, zero `freeze_runs`), and `252–287` (`10.5–12.0s`) as neutral outro hold.

---

## Part 3 — Social Launch Thread Drafts (Staged Offline — 0 External Posts)

### A. LinkedIn Post Draft (Attach 12s SFW H3 Clip: "The Glitch-Freeze Eval HUD")

> Manual frame-by-frame scrubbing is the quiet tax on every AI video pipeline.
>
> A talking-head clip passes thumbnail inspection and looks smooth—until viewers notice the mouth trailing the audio past ITU-R BT.1359's detectability window, a 1-frame luminance pop, a stalled mid-speech freeze, or a mouth-seam jump.
>
> So I built **`h3-video-eval` (`v0.1.0`)**: a zero-dependency, pure-Python stdlib CLI that measures audio-vs-mouth lag and flags temporal flicker, frame freezes, and mouth-seam spikes—then writes ONE offline annotated HTML filmstrip.
>
> Verified 10-second smoke run (`h3-video-eval demo --out ./demo-out`, `rc = 0`):
> `demo: lag=2 frames (0.250 s), score=0.610, 24 frames, flicker=0 freeze_runs=3 seam=0 -> ./demo-out/filmstrip.html`
>
> What it computes with zero GPU and zero pip dependencies:
> - **WAV RMS energy envelope** (8/16/24/32-bit PCM, stereo auto-mixed to mono)
> - **Mouth-region motion** inside a configurable `--mouth-box` (default lower-centre heuristic)
> - **Normalized cross-correlation lag** (exact frame shift + seconds)
> - **Three named detectors** (`temporal_flicker`, `frame_freeze`, `mouth_seam`) exposed via `h3_video_eval.DETECTORS`
> - **One compact zero-CDN HTML filmstrip** (`~23.5 KB` for the 24-frame demo) with inline base64 PNG frames, mouth box, energy/motion bars, and red/grey/magenta defect badges
>
> Repo, `ffmpeg -vsync 0` recipe, and full tutorial in the first comment.
>
> `#AIVideo` `#ComputerVision` `#MultimodalAI` `#AIEvaluation` `#Python` `#OpenSource`

**First comment (owner-gated once repo is public):**
> Repo & walkthrough: `https://github.com/JhendersonPHD/h3-video-eval`  
> Quickstart: `h3-video-eval demo --out ./demo-out`  
> Full tutorial on `jonathonhendersonphd.com`.

---

### B. X / Twitter Thread Draft (6 Posts, Every Post <= 280 Chars)

**Post 1 (Attach 12s SFW H3 Clip: "The Glitch-Freeze Eval HUD"):**
> Stop scrubbing AI avatar videos frame by frame to catch lip-sync lag, 1-frame flicker, freezes, and mouth-seam pops.
>
> I built `h3-video-eval` v0.1.0: pure Python stdlib, 0 runtime deps, outputs ONE offline annotated HTML filmstrip. 🧵

**Post 2:**
> 10-second demo (synthesizes a 24-frame clip with a known 2-frame lag, then measures it):
>
> `h3-video-eval demo --out ./demo-out`
>
> Verified output:
> `demo: lag=2 frames (0.250 s), score=0.610, 24 frames, flicker=0 freeze_runs=3 seam=0 -> ./demo-out/filmstrip.html`

**Post 3:**
> How it catches lip-sync drift without a GPU:
> • Computes per-frame RMS energy from mono/stereo PCM WAV (`wave` stdlib)
> • Measures mean absolute RGB delta inside `--mouth-box`
> • Maximizes normalized cross-correlation over `[-max_lag, +max_lag]`

**Post 4:**
> Three deterministic artifact detectors (`h3_video_eval.DETECTORS`):
> • `temporal_flicker`: whole-frame delta > `mean + 3σ` (RED badge)
> • `frame_freeze`: consecutive identical frames (GREY badge)
> • `mouth_seam`: mouth-box motion > `mean + 3σ` (MAGENTA badge)

**Post 5:**
> Pro tip when auditing real MP4s with `ffmpeg`:
> Always dump frames with `-vsync 0`. Without it, variable-frame-rate sources silently drop duplicate frames—hiding the exact `freeze_runs` you are trying to catch.

**Post 6:**
> Output: ONE compact zero-CDN HTML filmstrip (inline base64 PNGs + bars + badges) or `--json` for CI pipelines.
>
> 32 core tests in 0.19s · MIT · Python >=3.9 · stdlib only: `[OWNER_REPO_LINK]`

---

### C. Hacker News (`Show HN`) Draft

**Title:**
> Show HN: h3-video-eval – Zero-dependency lip-sync lag and flicker/freeze filmstrip QA

**Maker Comment:**
> Hi HN—I built `h3-video-eval` after spending too much time scrubbing generated talking-head and avatar videos frame by frame to find subtle lip-sync lag, 1-frame luminance pops, mid-speech frame freezes, and mouth-seam jumps.
>
> A 2026 study on AI-generated audio-visual sync (MDPI Sensors 26/24/8074) found that ITU-R BT.1359-1 detectability thresholds (+45 ms lead to −125 ms lag) were exceeded in 60.9–88.4% of trials. Heavyweight neural evaluators (SyncNet, FVD, VBench) are great for benchmarks, but I wanted a fast, deterministic, pure-CPU pre-gate with zero runtime dependencies.
>
> `h3-video-eval` (`v0.1.0`, MIT, Python >= 3.9, stdlib only) takes a PCM WAV and P6 PPM frames (dumped via `ffmpeg -vsync 0`) and computes:
> - **Audio RMS energy envelope vs mouth-region motion cross-correlation lag** (exact integer frame shift + seconds)
> - **Temporal flicker spikes** (whole-frame delta `> mean + 3.0 * std`)
> - **Frame freeze runs** (inclusive spans of consecutive identical frames)
> - **Mouth-seam spikes** (mouth-box delta `> mean + 3.0 * std`)
>
> `h3-video-eval demo --out ./demo-out` synthesizes a 24-frame clip with a known 2-frame lag and prints:
> `demo: lag=2 frames (0.250 s), score=0.610, 24 frames, flicker=0 freeze_runs=3 seam=0 -> ./demo-out/filmstrip.html`
>
> The HTML filmstrip embeds every annotated PNG frame inline as base64 data URIs (~23.5 KB for the 24-frame demo, zero CDN/JS/fonts), drawing the mouth bounding box, audio/motion bars, and red/grey/magenta defect badges directly on each tile.
>
> Would love feedback on whether an optional `--ffmpeg` direct-MP4 wrapper or automated silence-trimmed speech-window lag scoring would be most useful next.

---

### D. Reddit Launch Draft (`r/LocalLLaMA` / `r/StableDiffusion` / `r/MLOps`)

**Title:**
> Built a zero-dependency Python CLI (`h3-video-eval`) to catch AI avatar lip-sync lag, flicker spikes, frame freezes, and mouth-seam jumps with an offline HTML filmstrip

**Body:**
> If you render talking-head or avatar clips locally (ComfyUI / MiniMax H3 / I2V pipelines), you know how frustrating it is to scrub dozens of takes looking for a 2-frame audio lag, a 1-frame flicker pop, or a mid-speech stall.
>
> **`h3-video-eval` (`v0.1.0`)** is a pure-Python stdlib CLI (0 pip dependencies, MIT, 32 core tests in 0.19s) that reads a WAV + PPM frame dump and outputs either `--json` or one self-contained offline HTML filmstrip with red (flicker), grey (freeze), and magenta (mouth-seam) badges drawn straight onto each frame.
>
> Try the built-in synthetic 2-frame-lag demo in 10 seconds:
>
> ```bash
> h3-video-eval demo --out ./demo-out
> # -> demo: lag=2 frames (0.250 s), score=0.610, 24 frames, flicker=0 freeze_runs=3 seam=0 -> ./demo-out/filmstrip.html
> ```
>
> And on any real MP4 (important: keep `-vsync 0` so VFR MP4s don't drop duplicate frames before freeze detection):
>
> ```bash
> ffmpeg -i clip.mp4 -ac 1 -ar 16000 clip.wav
> mkdir -p frames && ffmpeg -i clip.mp4 -vsync 0 frames/frame_%03d.ppm
> h3-video-eval analyze --audio clip.wav --frames frames/frame_*.ppm --fps 24 --out filmstrip.html
> ```
>
> Curious what other fast CPU-only video QA checks (optical-flow warp spikes, aspect/crop drift, audio clipping) ComfyUI video builders would want in v0.2.
