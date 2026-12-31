# Show HN & `r/LocalLLaMA` Technical Launch Posts: `h3-video-eval` (`v0.1.0`)

**Status:** Staged offline (`2026-12-23`) — **0 external posts published** (strictly owner-gated)  
**Package Path:** `l3-portfolio/oss-tools/h3-video-eval/`  
**Verified Metrics:** **`85 passed in 1.26s`** (`rc=0`, live-reverified; `72 passed` in the audited **`459 passed / 0 failed`** 8-package `SUITE-VERIFICATION-MATRIX.md` snapshot + 13 newly landed phase-shift, `ffmpeg` round-trip, and lag-shifted filmstrip compare-panel tests) · Stdlib-only Python >= 3.9 · MIT · 0 runtime deps  
**Strict L3 SFW Air-Gap:** Verified 100% SFW · 0 credentials · 0 private LAN IPs · 0 internal hostnames

---

## Part 1 — Hacker News (`Show HN`) Launch Kit

### Title Candidates (All Verified `<= 80` Chars)

| # | Candidate Title | Chars | Angle |
|---|---|---:|---|
| **1 (Primary)** | `Show HN: h3-video-eval – Zero-dep lip-sync lag & flicker/freeze filmstrip QA` | `76` | Direct, exact capability + zero-dep hook |
| **2** | `Show HN: h3-video-eval – Catch AI video lag, flicker, and freezes on CPU` | `72` | Highlights fast pure-CPU workflow |
| **3** | `Show HN: Offline HTML filmstrip QA for AI avatar lip-sync, flicker & freezes` | `76` | Leads with the zero-CDN HTML filmstrip artifact |

### Maker Comment (Post Immediately After Submitting Link)

> Hi HN—I built `h3-video-eval` after spending far too many hours manually scrubbing generated talking-head and avatar videos frame by frame to catch four recurring failure modes: 1–3 frame lip-sync lag, single-frame luminance flicker spikes, mid-speech frame freezes, and sudden mouth-seam warps.
>
> Heavyweight neural video benchmarks like VBench / VBench-2.0 (`https://arxiv.org/abs/2311.17982`, `https://arxiv.org/abs/2503.21755`), FVD, and neural sync models are great for model-level paper comparisons, and recent 2026 lightweight lip-sync work like LADDER (`https://arxiv.org/abs/2604.16808`) highlights how frame-rate handling and simple temporal dynamics already catch a huge share of sync failures on CPU—yet ITU-R BT.1359-1 human detectability thresholds (`+45 ms` audio lead to `-125 ms` lag) are only ~1–3 frames at 24 fps. I wanted an instant, deterministic, zero-dependency CPU pre-gate that emits one offline HTML filmstrip so you can see the exact bad frame in two seconds without loading a GPU model.
>
> `h3-video-eval` (`v0.1.0`, MIT, Python >= 3.9, stdlib only — `85 passed in 1.26s`, up from `72` in our audited `459/459` 8-tool eval suite after adding phase-recovery, `ffmpeg` round-trip, and lag-shifted compare-panel tests) consumes a PCM WAV (`8/16/24/32-bit`, stereo mixed down to mono) and P6 PPM frames (dumped via `ffmpeg -vsync 0`) and computes:
>
> 1. **Lip-sync lag (`lag_frames`, `lag_seconds`, `score`):** Normalized cross-correlation between per-frame audio RMS energy and mean absolute pixel change inside the mouth box (default lower-centre heuristic or `--mouth-box x0,y0,x1,y1`), with deterministic tie-breaking toward smaller `|lag|` and positive lag = mouth lags audio.
> 2. **Three canonical artifact detectors (`h3_video_eval.DETECTORS`):**
>    - `temporal_flicker`: whole-frame mean absolute delta `> mean + 3.0 * std` (**RED** badge)
>    - `frame_freeze`: inclusive spans of consecutive identical frames (**GREY** badge)
>    - `mouth_seam`: mouth-box delta `> mean + 3.0 * std` (**MAGENTA** badge)
> 3. **Silence utilities (`speech_segments`, `trim_silence`):** Exact contiguous `[start, end)` spans above `SILENCE_EPS = 0.01` with no silent gap merging.
>
> Live verified synthetic demo (`rc = 0`, `demo.wav = 48,044 B`, `filmstrip.html = 23,543 B` zero-CDN inline base64 PNGs):
>
> ```text
> h3-video-eval demo --out ./demo-out
> # demo: lag=2 frames (0.250 s), score=0.610, 24 frames, flicker=0 freeze_runs=3 seam=0 -> ./demo-out/filmstrip.html
> ```
>
> And machine-readable JSON mode on the exact same frames (`rc = 0`):
>
> ```text
> h3-video-eval analyze --audio demo-out/demo.wav --frames demo-out/frames/*.ppm --fps 8 --json
> # {"lag_frames": 2, "lag_seconds": 0.25, "score": 0.61003579383065, "n_frames": 24, "fps": 8.0, "mouth_box": [19, 24, 44, 38], "artifacts": {"flicker_spikes": [], "freeze_runs": [[0, 4], [8, 11], [16, 23]], "seam_spikes": []}}
> ```
>
> **Explicit scope boundary:** This is a deterministic signal-processing pre-gate, not a phoneme/viseme neural classifier. RMS-vs-pixel-motion cross-correlation works cleanly on front-facing talking-head/avatar clips with a reasonably steady camera, and will underperform SyncNet/landmark models under extreme camera shake, profile-angle turns, or loud background music.
>
> Two questions for anyone running local video-gen or avatar QA pipelines:
> 1. Would an optional `--mp4` convenience flag shelling out to `ffmpeg -vsync 0` be worth adding, or do you prefer keeping `h3-video-eval` strictly subprocess-free?
> 2. Which fast CPU-only artifact check would catch the most real renders for you next—exposure/white-balance drift, edge-ringing spikes, or audio-clipping detection?

### Skeptical HN Comment Q&A Playbook (Pre-Drafted Replies)

1. **Q: *"Why make users dump WAV + P6 PPM frames with `ffmpeg` instead of reading MP4 directly?"***  
   **A:** Zero dependencies and zero binary wheel headaches. Reading PCM WAV (`wave` stdlib) and raw binary P6 PPM takes ~60 lines of pure Python, runs identically on Linux/macOS/Windows/CI without OpenCV, PyAV, or NumPy, and keeps the pipeline explicitly auditable. Two lines of `ffmpeg` (already installed on every video workstation) handle every codec on earth.

2. **Q: *"Why do you keep stressing `-vsync 0` on the `ffmpeg` command?"***  
   **A:** Variable-frame-rate (VFR) MP4s are everywhere in screen captures and generated exports. Without `-vsync 0`, `ffmpeg` can silently duplicate or drop frames to normalize cadence—which either fabricates false `freeze_runs` or erases the exact frozen frames you were trying to catch.

3. **Q: *"Isn't a fixed lower-centre mouth box too fragile if the speaker moves their head?"***  
   **A:** For large camera pans or off-center subjects, yes—pass `--mouth-box x0,y0,x1,y1` (normalized `[0..1]` fractions) to lock onto the actual face region, and inspect the annotated cyan box drawn directly onto every tile of `filmstrip.html` to confirm alignment in one glance. This is intentionally a fast pre-filter before heavier landmark/SyncNet checks.

4. **Q: *"How does audio RMS vs mouth-motion cross-correlation compare to SyncNet or viseme classifiers?"***  
   **A:** SyncNet understands phoneme-to-viseme shapes (e.g., `/p/` vs `/o/`), whereas `h3-video-eval` correlates speech burst energy envelopes against pixel motion energy inside the mouth box. It won't replace SyncNet for subtle co-articulation scoring, but it catches 1–12 frame global offsets, frozen jaws, and silence-vs-motion mismatches in milliseconds on CPU with zero model weights—and our `test_lipsync_phase_shift_w712.py` suite pins exact positive/negative phase recovery, tie-breaking, and `ffmpeg` round-trip phase preservation.

5. **Q: *"Why does `demo` report `freeze_runs=3` on its own synthetic fixture?"***  
   **A:** That's intentional and verified (`freeze_runs: [[0, 4], [8, 11], [16, 23]]`): the synthetic 24-frame avatar speaks in bursts and holds still during the three silent stretches, exercising both the lag cross-correlator (`lag=2 frames`, `0.250 s`) and the `frame_freeze` detector in one smoke run.

6. **Q: *"How fast is pure Python stdlib on real 10–15 second `720p` clips?"***  
   **A:** Because pixel diffs only need luma/RGB intensity changes, downscaling during the `ffmpeg` PPM dump (`-vf scale=320:-2`) keeps a 12-second 24 fps clip (`288` frames) under ~1 second of pure CPU time and keeps the embedded inline-PNG HTML filmstrip lightweight enough to attach directly to a PR or Slack thread.

---

## Part 2 — `r/LocalLLaMA` Technical Launch Post

- **Recommended Flair:** `Resources` (or `Discussion`)
- **Title:** `Built a zero-dependency Python CLI (h3-video-eval) to catch local AI video lip-sync lag, flicker spikes, frame freezes, and mouth-seam jumps with an offline HTML filmstrip`

### Body (Copy-Paste Ready Markdown)

If you batch-generate talking-head or avatar clips locally (ComfyUI, MiniMax H3, I2V/T2V workflows), the worst bottleneck isn't always GPU render time—it's manually scrubbing 20 takes to spot a 2-frame audio-vs-mouth lag, a 1-frame luminance pop, a 5-frame mid-speech freeze, or a mouth-seam jump.

I built **`h3-video-eval` (`v0.1.0`)** — a pure-Python stdlib CLI (`0` pip dependencies, zero PyTorch/OpenCV/NumPy, MIT, Python >= 3.9, **`85 passed in 1.26s`** live-verified, part of an audited `459/459`-test 8-tool AI evaluation suite) that inspects WAV + PPM frame dumps on CPU and writes **one self-contained offline HTML filmstrip** (inline base64 PNGs, zero CDN, zero JS) or `--json` for batch scripts.

#### 10-Second Smoke Test (Zero Setup, No `ffmpeg` Needed)

```bash
pip install .   # or: PYTHONPATH=src python3 -m h3_video_eval.cli demo --out ./demo-out
h3-video-eval demo --out ./demo-out
```

Exact verified output (`rc = 0`, `filmstrip.html` = `23,543 B`, `demo.wav` = `48,044 B`):

```text
demo: lag=2 frames (0.250 s), score=0.610, 24 frames, flicker=0 freeze_runs=3 seam=0 -> ./demo-out/filmstrip.html
```

#### Machine-Readable `--json` Mode (For Batch QA Scripts)

```bash
h3-video-eval analyze --audio demo-out/demo.wav --frames demo-out/frames/*.ppm --fps 8 --json
```

Exact verified output (`rc = 0`):

```json
{
  "lag_frames": 2,
  "lag_seconds": 0.25,
  "score": 0.61003579383065,
  "n_frames": 24,
  "fps": 8.0,
  "mouth_box": [19, 24, 44, 38],
  "artifacts": {
    "flicker_spikes": [],
    "freeze_runs": [[0, 4], [8, 11], [16, 23]],
    "seam_spikes": []
  }
}
```

#### Auditing Any Real Local MP4 (Keep `-vsync 0`!)

```bash
ffmpeg -i clip.mp4 -ac 1 -ar 16000 clip.wav
mkdir -p frames && ffmpeg -i clip.mp4 -vsync 0 -vf scale=320:-2 frames/frame_%03d.ppm
h3-video-eval analyze --audio clip.wav --frames frames/frame_*.ppm --fps 24 --out filmstrip.html
```

*(Why `-vsync 0` matters: on variable-frame-rate MP4s, omitting it lets `ffmpeg` drop or duplicate frames before analysis—hiding real `freeze_runs` or inventing fake ones.)*

#### What Each Filmstrip Tile Shows (Offline, Zero CDN)

| Signal / Detector | How It's Computed | Filmstrip Visual Cue |
|---|---|---|
| **Lip-sync lag** | Normalized cross-correlation of WAV RMS vs mouth-box pixel motion (`--max-lag 12` default) | Lag-shifted compare panel + audio/motion bars |
| **`temporal_flicker`** | Whole-frame mean abs delta `> mean + 3σ` | **RED** corner badge |
| **`frame_freeze`** | Consecutive identical frames | **GREY** corner badge |
| **`mouth_seam`** | Mouth-box mean abs delta `> mean + 3σ` | **MAGENTA** corner badge |
| **`speech_segments` / `trim_silence`** | Contiguous `[start, end)` spans with `|sample| >= 0.01` (no gap merge) | Library helpers for silence-aware batch scoring |

You can also invoke all three detectors by canonical name from Python (`from h3_video_eval import DETECTORS`) in a ComfyUI post-render hook.

#### Honest Scope Limits

This is a fast CPU signal-processing pre-gate, not a neural SyncNet or VBench replacement: it works best on front-facing talking-head/avatar takes without heavy camera shakes or loud music overpowering speech bursts. For non-centered faces, pass `--mouth-box x0,y0,x1,y1` (0–1 fractions) and verify the cyan box overlay on `filmstrip.html`.

**Repo:** `[OWNER_REPO_LINK]` (MIT, zero runtime deps, `85` unit tests including positive/negative phase-shift recovery and `ffmpeg` round-trip verification).

What other zero-GPU video QA checks (optical-flow warp spikes, exposure flicker, audio clipping, direct `--mp4` wrapper) would save you the most manual scrubbing in local ComfyUI/I2V pipelines?

### Pre-Drafted `r/LocalLLaMA` Follow-Up Comment Replies

1. **If asked *"How do I wire this into a batch ComfyUI render folder?"***  
   > Loop over your output MP4s, dump `320px`-wide PPMs + `16 kHz` mono WAV to a temp dir with `-vsync 0`, run `h3-video-eval analyze ... --json`, and quarantine any take where `abs(lag_frames) > 1` or `len(artifacts["flicker_spikes"]) > 0` before you ever open a video player.

2. **If asked *"Can I adjust the mouth box for off-center portraits or vertical `9:16` Shorts?"***  
   > Yes—pass `--mouth-box x0,y0,x1,y1` as `[0..1]` fractions of frame width/height (e.g., `--mouth-box 0.35,0.45,0.65,0.60`), and open `filmstrip.html` once to confirm the drawn bounding box sits cleanly around the mouth.

3. **If asked *"What else is in the 8-tool eval suite?"***  
   > All 8 packages are MIT-licensed, pure-Python stdlib CLIs (`459/459` audited pytest baseline across the suite) covering AI video QA (`h3-video-eval`), MCP `tools/list` firewalling (`mcp-firewall-scan`), agent silent-zombie trace detection, RAG prompt-injection fuzzing, LLM-judge swap drift, CUA click-margin benchmarking, KV-cache prefix SLO cliffs, and JEPA occlusion RankMe collapse.

---

## Part 3 — Owner Pre-Publish Checklist

- [ ] Confirm `github.com/JhendersonPHD/h3-video-eval` is public, MIT-licensed, and tagged `v0.1.0` with README GIF/MP4 embedded.
- [ ] Replace `[OWNER_REPO_LINK]` with the live public URL before submitting.
- [ ] Re-verify locally in 2 seconds:
  ```bash
  cd l3-portfolio/oss-tools/h3-video-eval
  PYTHONPATH=src python3 -m pytest -q -p no:cacheprovider tests/
  PYTHONPATH=src python3 -m h3_video_eval.cli demo --out /tmp/h3_demo_check
  ```
- [ ] Preferred posting cadence: Weekday `08:00–10:30 PT` for `Show HN`; `24–48h` later for `r/LocalLLaMA` (attaching `filmstrip.html` screenshot or the 12s SFW H3 clip *"The Glitch-Freeze Eval HUD"*).
