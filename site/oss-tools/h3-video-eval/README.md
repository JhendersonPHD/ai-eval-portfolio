# h3-video-eval

WAV energy-envelope vs mouth-region motion lag detector for avatar speech
clips, with a zero-CDN annotated HTML filmstrip. Pure Python stdlib: no
third-party runtime dependencies.

## What it measures

1. **Audio energy envelope** — per-video-frame RMS of a mono WAV (`wave`
   module; 8/16/24/32-bit PCM, stereo mixed down to mono).
2. **Mouth-region motion** — per-frame mean absolute pixel change inside a
   mouth bounding box (default: lower-centre heuristic; frames are P6 PPM).
3. **Lag** — the integer frame shift that maximizes the normalized
   cross-correlation between the two series (ties resolve to the smaller
   |lag|). Positive lag = the mouth lags the audio.
4. **Temporal flicker** — whole-frame mean absolute change per frame; a
   spike is an outlier change (above mean + sigma·std of the series body).
5. **Frame freeze** — runs of consecutive identical frames (a stalled
   avatar shows up here).
6. **Mouth-seam spikes** — outliers of the mouth-region motion series
   (sudden seam jumps around the mouth box).
7. **Silence segments & trim** — ``speech_segments`` returns the contiguous
   half-open ``[start, end)`` sample spans with ``|sample| >= SILENCE_EPS``
   (0.01; NO gap merging — a breath pause splits one utterance in two);
   ``trim_silence`` strips lead/trail silence and returns
   ``(trimmed_samples, lead_n, trail_n)`` in samples.

All three are also callable by their canonical names through
``h3_video_eval.DETECTORS`` (``temporal_flicker``, ``frame_freeze``,
``mouth_seam``), so a tool can enumerate and run every detector by name:

```python
from h3_video_eval import DETECTORS

for name, detect in DETECTORS.items():
    print(name, len(detect(frames)))   # frames: Sequence[Frame]
```

The filmstrip is one self-contained HTML file: annotated PNG frames (mouth
box outline, audio-energy bar, motion bar, detector badges: red = flicker
spike, grey = frame freeze, magenta = mouth-seam spike) as inline base64
data URIs — zero CDN requests, works offline.

## Install

```bash
pip install .
```

## Usage

Synthetic demo (writes `demo.wav`, `frames/`, `filmstrip.html` into the
target dir):

```bash
h3-video-eval demo --out ./demo-out
```

Analyze a real clip dump:

```bash
h3-video-eval analyze \
  --audio clip.wav --frames frame_000.ppm frame_001.ppm ... \
  --fps 12 --out filmstrip.html
```

Optional flags: `--mouth-box x0,y0,x1,y1` (0-1 fractions of the frame),
`--max-lag K` (default 12), `--json` (machine-readable result instead of
HTML).

## Tests

```bash
python -m pytest
```

## License

MIT — see [LICENSE](LICENSE).
