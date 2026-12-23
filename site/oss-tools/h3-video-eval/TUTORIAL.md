# h3-video-eval tutorial

A hands-on walkthrough: install both ways, run the guided demo, build your
own synthetic fixtures in pure Python, read the results, and verify the
wheel + console script end to end.

Prerequisites: Python >= 3.9 (stdlib only — no runtime dependencies) and
`ffmpeg` if you want to QA real rendered clips. MIT licensed.

Companion docs:

- [`README.md`](README.md) — what the package measures.
- [`docs/QUICKSTART.md`](docs/QUICKSTART.md) — the 60-second smoke test.
- [`docs/COMFYUI-WORKFLOW-SPEC.md`](docs/COMFYUI-WORKFLOW-SPEC.md) — how to
  generate the 10-15 s SFW demo clips.
- [`docs/H3-PROMO-STORYBOARD.md`](docs/H3-PROMO-STORYBOARD.md) — the shot
  plan + per-shot QA expectations for promo clips.

## 1. Two run forms

**Installed (console script):**

```bash
cd h3-video-eval
pip install .
h3-video-eval demo --out ./demo-out
```

**In place (module form, no install):**

```bash
cd h3-video-eval
PYTHONPATH=src python3 -m h3_video_eval.cli demo --out ./demo-out
```

Both forms are equivalent. The console script is registered by
`pyproject.toml` (`h3-video-eval = h3_video_eval.cli:main`).

## 2. Guided demo

`demo` synthesizes a clip whose audio energy envelope and mouth-region
motion carry a **known 2-frame lag**, then measures it:

```bash
h3-video-eval demo --out ./demo-out
```

Expected output:

```text
demo: lag=2 frames (0.250 s), score=0.610, 24 frames, flicker=0 freeze_runs=3 seam=0 -> ./demo-out/filmstrip.html
```

A recovered non-zero lag proves the whole pipeline end to end: WAV reader,
PPM reader, segmentation, cross-correlation, artifact detectors, and the
filmstrip writer. The three freeze runs are expected — the synthetic
avatar is intentionally still during silent stretches.

Open `./demo-out/filmstrip.html` in any browser: one self-contained file,
zero CDN requests, works offline.

## 3. Build your own synthetic fixtures

No ffmpeg needed for fixtures. A WAV is one `wave` writer; a frame is one
P6 PPM. Speech-like energy bursts plus a moving mouth box:

```python
import struct, wave

# 2 s of bursty speech-like audio (8 kHz mono 16-bit)
rate = 8000
with wave.open("fixture.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
    pcm = bytearray()
    for i in range(rate * 2):
        t = i / rate
        amp = 12000 if int(t * 4) % 2 == 0 else 1500   # on/off bursts
        pcm += struct.pack("<h", int(amp * (0.6 + 0.4 * (i % 97) / 97)))
    w.writeframes(bytes(pcm))

def write_ppm(path, width, height, pixels):            # P6 binary
    with open(path, "wb") as f:
        f.write(b"P6\n%d %d\n255\n" % (width, height))
        f.write(pixels)                                # bytes, RGB
```

Render 8 frames (1 s @ 8 fps) where the mouth box moves only on even
frames, then measure:

```bash
h3-video-eval analyze --audio fixture.wav --frames frames/*.ppm --fps 8 --json
```

The JSON result carries `lag_frames`, `lag_seconds`, `score`, `n_frames`,
`fps`, `mouth_box`, `per_frame`, and the `artifacts` block
(`flicker_spikes`, `freeze_runs`, `seam_spikes`).

## 4. Analyze flags

| flag | meaning | default |
|---|---|---|
| `--mouth-box x0,y0,x1,y1` | mouth box as 0-1 fractions of the frame | lower-centre heuristic |
| `--max-lag K` | integer-frame lag search window | 12 |
| `--fps F` | frame rate (drives `lag_seconds`) | required |
| `--json` | machine-readable result instead of HTML | off |
| `--out PATH` | write the HTML filmstrip to PATH | stdout |

`--frames` takes file paths in render order (`frame_000.ppm` first).
Frames shorter than the audio are zero-padded; audio shorter than the
frames is truncated to the frame count. An empty/degenerate mouth box
falls back to the default lower-centre heuristic instead of dividing by
zero.

Exit codes (measured against the live CLI): `0` on success for both
`analyze` (HTML or `--json`) and `demo`. `2` on `OSError`/`ValueError` —
e.g. a missing `--audio` or `--frames` file prints
`h3-video-eval: [Errno 2] No such file or directory: '<path>'` to stderr —
and on argparse usage errors (no subcommand, or a missing required flag).
The console script and `python3 -m h3_video_eval.cli` both propagate
these codes.

## 5. Reading the detectors

| detector | law | what it flags |
|---|---|---|
| flicker | whole-frame mean-absolute change; spike = above mean + sigma*std of the series body (frame 0 excluded) | render instability, popping |
| freeze | runs of consecutive identical frames (inclusive spans) | stalled avatar, held frames |
| seam | mouth-region motion outliers (same law, mouth box only) | mouth-to-anchor seam jumps |

Interpretation cheat sheet:

- `freeze_runs` **inside** a speech stretch => the avatar stalled (the
  repeating-first-words signature in the Agent914 lane).
- `seam_spikes` at speech onset => mouth-box recalibration candidate.
- `flicker_spikes` scattered => check the render recipe (sigma shift,
  sampler, step count) before blaming the model.
- `lag_frames > 2` at 24 fps => mouth lags audio by more than ~83 ms;
  seam-gate blocker territory.

The filmstrip shows all three as per-frame badges: **red** = flicker
spike, **grey** = frame freeze, **magenta** = mouth-seam spike, plus
summary counts in the header.

## 6. Verify the wheel + console script

```bash
python3 -m pip wheel . -w /tmp/dist --no-deps
python3 -m venv /tmp/venv
/tmp/venv/bin/pip install --no-index /tmp/dist/h3_video_eval-0.1.0-py3-none-any.whl
/tmp/venv/bin/h3-video-eval demo --out /tmp/demo-out
```

The last line must print the `demo: lag=2 ...` line from a fresh venv —
that proves the packaged console script (not the module form) works.

## 7. Tests and lint

```bash
python -m pytest        # from the package root; 52 tests, stdlib only
ruff check src tests    # lint (optional; not a runtime dep)
```

## 8. Real clip dumps

```bash
ffmpeg -i clip.mp4 -ac 1 -ar 16000 clip.wav
mkdir frames && ffmpeg -i clip.mp4 -vsync 0 frames/frame_%03d.ppm
h3-video-eval analyze --audio clip.wav --frames frames/frame_*.ppm \
  --fps 24 --out filmstrip.html
```

`-vsync 0` keeps every frame; without it, VFR sources drop duplicates and
the freeze detector lies.
