"""Command-line interface: ``h3-video-eval analyze`` and ``h3-video-eval demo``."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from . import __version__
from .core import AnalysisResult, analyze, default_mouth_box, read_ppm, write_wav
from .filmstrip import filmstrip_html

__all__ = ["main"]

_DEMO_FPS = 8.0
_DEMO_SR = 8000
_DEMO_N = 24
_DEMO_W, _DEMO_H = 64, 48
_DEMO_ENERGY = {3, 4, 5, 10, 11, 12, 13}
_DEMO_LAG = 2


def _parse_mouth_box(text: str, width: int, height: int):
    parts = [float(v) for v in text.split(",")]
    if len(parts) != 4:
        raise ValueError("--mouth-box needs x0,y0,x1,y1 fractions")
    x0, y0, x1, y1 = parts
    return (int(x0 * width), int(y0 * height),
            int(x1 * width), int(y1 * height))


def _artifacts_json(result: AnalysisResult) -> dict:
    art = result.artifacts
    if art is None:
        return {"flicker_spikes": [], "freeze_runs": [], "seam_spikes": []}
    return {
        "flicker_spikes": list(art.flicker_spikes),
        "freeze_runs": [list(run) for run in art.freeze_runs],
        "seam_spikes": list(art.seam_spikes),
    }


def _artifact_counts(result: AnalysisResult) -> str:
    art = result.artifacts
    if art is None:
        return "flicker=0 freeze_runs=0 seam=0"
    return "flicker=%d freeze_runs=%d seam=%d" % (
        len(art.flicker_spikes), len(art.freeze_runs), len(art.seam_spikes))


def _result_to_json(result: AnalysisResult) -> str:
    return json.dumps({
        "fps": result.fps,
        "n_frames": result.n_frames,
        "lag_frames": result.lag.lag_frames,
        "lag_seconds": result.lag_seconds,
        "score": result.lag.score,
        "mouth_box": list(result.mouth_box),
        "artifacts": _artifacts_json(result),
        "per_frame": [
            {"index": s.index, "t_seconds": s.t_seconds,
             "energy": s.energy, "motion": s.motion}
            for s in result.per_frame
        ],
    }, allow_nan=False)


def _cmd_analyze(args) -> int:
    frame_paths = [Path(p) for p in args.frames]
    box = None
    if args.mouth_box:
        probe = read_ppm(frame_paths[0])
        box = _parse_mouth_box(args.mouth_box, probe.width, probe.height)
    result = analyze(args.audio, frame_paths, fps=args.fps,
                     mouth_box=box, max_lag=args.max_lag)
    if args.json:
        print(_result_to_json(result))
        return 0
    if args.out:
        out = Path(args.out)
        if out.parent and not out.parent.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(filmstrip_html(result, result.frames))
        print("wrote %s: lag=%d frames (%.3f s), score=%.3f, "
              "%d frames @ %g fps, %s"
              % (out, result.lag.lag_frames, result.lag_seconds,
                 result.lag.score, result.n_frames, result.fps,
                 _artifact_counts(result)))
    else:
        print("lag=%d frames (%.3f s), score=%.3f, %d frames @ %g fps, %s"
              % (result.lag.lag_frames, result.lag_seconds,
                 result.lag.score, result.n_frames, result.fps,
                 _artifact_counts(result)))
    return 0


def _demo_frame_rgb(i: int) -> bytes:
    """Mouth blob oscillates inside the box while the (lagged) speech runs."""
    rgb = bytearray((30, 30, 30) * (_DEMO_W * _DEMO_H))
    if (i - _DEMO_LAG) in _DEMO_ENERGY:
        bx0, by0, bx1, by1 = default_mouth_box(_DEMO_W, _DEMO_H)
        dy = 2 if i % 2 else 0
        x0, y0 = bx0 + 2, by0 + 2 + dy
        x1, y1 = bx1 - 2, by1 - 4 + dy
        for y in range(y0, y1):
            for x in range(x0, x1):
                k = (y * _DEMO_W + x) * 3
                rgb[k:k + 3] = (235, 235, 235)
    return bytes(rgb)


def _cmd_demo(args) -> int:
    out = Path(args.out)
    frames_dir = out / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    wav_path = out / "demo.wav"
    seg = _DEMO_SR // int(_DEMO_FPS)
    samples: List[float] = []
    for i in range(_DEMO_N):
        amp = 0.6 if i in _DEMO_ENERGY else 0.0
        for j in range(seg):
            samples.append(amp if j % 2 == 0 else -amp)
    write_wav(wav_path, samples, _DEMO_SR)
    paths = []
    for i in range(_DEMO_N):
        p = frames_dir / ("frame_%03d.ppm" % i)
        p.write_bytes(b"P6\n%d %d\n255\n" % (_DEMO_W, _DEMO_H)
                      + _demo_frame_rgb(i))
        paths.append(p)
    result = analyze(wav_path, paths, fps=_DEMO_FPS)
    html_path = out / "filmstrip.html"
    html_path.write_text(filmstrip_html(result, result.frames))
    print("demo: lag=%d frames (%.3f s), score=%.3f, %d frames, %s -> %s"
          % (result.lag.lag_frames, result.lag_seconds, result.lag.score,
             result.n_frames, _artifact_counts(result), html_path))
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="h3-video-eval",
        description="Mouth-motion lag vs audio-energy detector with "
                    "temporal-flicker / frame-freeze / mouth-seam artifact "
                    "detectors and a zero-CDN HTML filmstrip.")
    parser.add_argument(
        "--version",
        action="version",
        version=f"h3-video-eval {__version__}",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("analyze", help="measure mouth-motion lag for a clip dump")
    a.add_argument("--audio", required=True)
    a.add_argument("--frames", nargs="+", required=True)
    a.add_argument("--fps", type=float, required=True)
    a.add_argument("--mouth-box", default=None,
                   help="x0,y0,x1,y1 fractions (0-1); default lower-centre heuristic")
    a.add_argument("--max-lag", type=int, default=12)
    a.add_argument("--out", default=None, help="write the HTML filmstrip here")
    a.add_argument("--json", action="store_true",
                   help="print JSON instead of HTML")
    d = sub.add_parser("demo", help="synthesize a demo clip + filmstrip")
    d.add_argument("--out", default=".", help="directory to write demo files into")
    args = parser.parse_args(argv)
    try:
        if args.command == "analyze":
            return _cmd_analyze(args)
        return _cmd_demo(args)
    except (OSError, ValueError) as exc:
        print("h3-video-eval: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
