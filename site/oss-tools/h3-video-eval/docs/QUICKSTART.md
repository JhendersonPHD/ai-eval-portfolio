# h3-video-eval quickstart

Measure whether the mouth in an avatar speech clip moves **with** the audio,
or lags/leads it — plus a zero-CDN annotated HTML filmstrip you can open
anywhere, offline.

Pure Python stdlib: no third-party runtime dependencies. MIT licensed.

Companion doc: [`COMFYUI-WORKFLOW-SPEC.md`](COMFYUI-WORKFLOW-SPEC.md) — how
to generate the 10-15 s SFW demo clips this tool QA-s.

## What it measures

1. **Audio energy envelope** — per-video-frame RMS of a mono WAV
   (8/16/24/32-bit PCM; stereo is mixed down to mono).
2. **Mouth-region motion** — per-frame mean absolute pixel change inside a
   mouth bounding box (default: lower-centre heuristic). Frames are P6 PPM.
3. **Lag** — the integer frame shift that maximizes the normalized
   cross-correlation of the two series. **Positive lag = the mouth lags the
   audio.** Ties resolve to the smaller |lag|; zero-variance series give 0.

## Install

```bash
cd h3-video-eval
pip install .
```

That installs the `h3-video-eval` console script. (Or run in place with
`PYTHONPATH=src python3 -m h3_video_eval.cli ...` — no install needed.)

## 60-second smoke test

Synthesizes a demo clip (a WAV whose energy envelope and PPM frame strips
carry a known 2-frame mouth lag) and writes `demo.wav`, `frames/`, and
`filmstrip.html` into the target directory:

```bash
h3-video-eval demo --out ./demo-out
xdg-open ./demo-out/filmstrip.html   # or any browser; zero CDN, works offline
```

Machine-readable instead of HTML:

```bash
PYTHONPATH=src python3 -m h3_video_eval.cli analyze \
  --audio ./demo-out/demo.wav --frames ./demo-out/frames/*.ppm --fps 8 --json
```

Expected: `lag_frames: 2`, `lag_seconds ≈ 0.25`, `score ≈ 0.61`,
`n_frames: 24`. A recovered non-zero lag proves the whole pipeline
(WAV reader, PPM reader, segmentation, cross-correlation) end to end.

## Analyze a real clip dump

Dump a rendered clip (e.g. from the kingboo:4173 Agent914 speech clips):

```bash
# 1. audio -> mono WAV at the render sample rate
ffmpeg -i clip.mp4 -ac 1 -ar 16000 clip.wav
# 2. frames -> P6 PPM strips at the render fps (here: 24 fps)
mkdir frames && ffmpeg -i clip.mp4 -vsync 0 frames/frame_%03d.ppm
# 3. measure
h3-video-eval analyze --audio clip.wav --frames frames/frame_*.ppm \
  --fps 24 --out filmstrip.html
```

Flags:

| flag | meaning | default |
|---|---|---|
| `--mouth-box x0,y0,x1,y1` | mouth box as 0-1 fractions of the frame | lower-centre heuristic |
| `--max-lag K` | search window for the lag (integer frames) | 12 |
| `--json` | machine-readable result instead of HTML | off |
| `--out PATH` | write the HTML filmstrip to PATH | stdout |

`--frames` takes file paths in render order (`frame_000.ppm` first).
Frames shorter than the audio are zero-padded; audio shorter than the
frames is truncated to the frame count.

## Reading the filmstrip

One self-contained HTML file: annotated PNG frames as inline base64 data
URIs — each cell draws the mouth-box outline, an audio-energy bar, and a
motion bar. Zero CDN requests, opens offline, prints fine.

## Interpreting lag

| result | meaning | typical action |
|---|---|---|
| `lag_frames == 0` | mouth in sync with audio | ship |
| `0 < lag_frames <= 2` | sub-frame-perceptible lag | ship (24 fps: 2 frames = 83 ms) |
| `lag_frames > threshold` | mouth lags audio | anchor re-time / seam-gate blocker |
| negative `lag_frames` | mouth leads audio | viseme pre-roll candidate |
| low `score` | correlation weak | re-render candidate |

Feed `lag_frames`/`score` into the lane's mouth-to-anchor seam gate; the
thresholds live there, not in this package.

## Tests

```bash
python -m pytest        # from the package root; 52 tests, stdlib only
ruff check src tests    # lint (optional; not a runtime dep)
```

## Troubleshooting

- **`lag_frames: 0` everywhere, `score ≈ 0`** — the WAV or frames are
  probably flat/zero-variance; check the clip actually has speech audio
  and that PPM files are real decoded frames (not thumbnails).
- **Frames missing at the end** — `ffmpeg -vsync 0` keeps every frame;
  without it, VFR sources drop duplicates.
- **Mouth box off** — pass `--mouth-box` from measured face crops; the
  default heuristic assumes a standard avatar framing (face centred,
  mouth in the lower-middle third).

## License

MIT — see [LICENSE](../LICENSE).
