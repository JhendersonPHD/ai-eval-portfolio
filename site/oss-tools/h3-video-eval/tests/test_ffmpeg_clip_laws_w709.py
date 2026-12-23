"""Wave 709: FFmpeg-backed MP4+WAV end-to-end clip laws (strict L3 SFW).

Synthesizes a 24-frame 8 fps clip with a known 2-frame mouth lag and a
10-frame tail freeze, muxes it through ffmpeg (MP4 container, lossless
libx264rgb video + PCM audio), demuxes it back to P6 PPM frames + WAV, and
pins the measured lag and freeze-run timestamps end to end. Dual entry:
``python -m pytest`` or ``python tests/test_ffmpeg_clip_laws_w709.py``.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from h3_video_eval import core  # noqa: E402

# --------------------------------------------------------------------------
# clip design (all laws derived from core.py, pinned here as measurements)
# --------------------------------------------------------------------------

W, H = 64, 48
FPS = 8.0
SR = 8000
SEG = SR / FPS          # 1000 samples per video frame
N_FRAMES = 24
ENERGY_FRAMES = (3, 4, 10, 11)          # audio bursts (RMS ~0.6)
LAG = 2                                  # mouth moves 2 frames after audio
MOTION_FRAMES = tuple(i + LAG for i in ENERGY_FRAMES)  # (5, 6, 12, 13)
# motion support = frames whose mouth box CHANGED vs the predecessor:
# blob onsets (5, 12), dy-shifted intra-pair frames (6, 13), offsets (7, 14)
MOTION_DIFF_FRAMES = (5, 6, 7, 12, 13, 14)
# frames 0-4, 7-11 and 14-23 are plain background -> maximal
# diffs[i] == 0 chains per freeze_runs law (frame 0 never starts a run):
FREEZE_RUNS = ((0, 4), (7, 11), (14, 23))
TAIL_FREEZE = (14, 23)                    # the designed 10-frame stall


def _frame_rgb(i: int) -> bytes:
    """Plain background; mouth blob (oscillating dy) on MOTION_FRAMES only."""
    rgb = bytearray((30, 30, 30) * (W * H))
    if i in MOTION_FRAMES:
        bx0, by0, bx1, by1 = core.default_mouth_box(W, H)
        dy = 2 if i % 2 else 0
        x0, y0 = bx0 + 2, by0 + 2 + dy
        x1, y1 = bx1 - 2, by1 - 4 + dy
        for y in range(y0, y1):
            for x in range(x0, x1):
                k = (y * W + x) * 3
                rgb[k:k + 3] = (235, 235, 235)
    return bytes(rgb)


def _build_sources(tmp: Path) -> list[Path]:
    frames = tmp / "src"
    frames.mkdir()
    paths = []
    for i in range(N_FRAMES):
        p = frames / ("frame_%03d.ppm" % i)
        p.write_bytes(b"P6\n%d %d\n255\n" % (W, H) + _frame_rgb(i))
        paths.append(p)
    samples = []
    for i in range(N_FRAMES):
        amp = 0.6 if i in ENERGY_FRAMES else 0.0
        for j in range(int(SEG)):
            samples.append(amp if j % 2 == 0 else -amp)
    core.write_wav(tmp / "src.wav", samples, SR)
    return paths


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, "ffmpeg failed: %s\n%s" % (
        " ".join(cmd), proc.stderr[-400:])


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    """Source frames/WAV + ffmpeg round-tripped MP4 -> demuxed PPM + WAV."""
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not on PATH")
    tmp = tmp_path_factory.mktemp("w709_clip")
    src_frames = _build_sources(tmp)
    mp4 = tmp / "clip.mp4"
    mux = ["ffmpeg", "-y", "-framerate", "%g" % FPS,
           "-i", str(tmp / "src" / "frame_%03d.ppm"),
           "-i", str(tmp / "src.wav"),
           "-c:v", "libx264rgb", "-qp", "0"]
    # lossless PCM in MP4 when the container allows it, else AAC
    _run(mux + ["-c:a", "pcm_s16le", str(mp4)])
    rt_frames_dir = tmp / "rt"
    rt_frames_dir.mkdir()
    _run(["ffmpeg", "-y", "-i", str(mp4), "-vsync", "0",
          str(rt_frames_dir / "frame_%03d.ppm")])
    rt_wav = tmp / "rt.wav"
    _run(["ffmpeg", "-y", "-i", str(mp4), "-ac", "1", "-ar", "%d" % SR,
          str(rt_wav)])
    rt_frames = sorted(rt_frames_dir.glob("frame_*.ppm"))
    return {"src_frames": src_frames, "src_wav": tmp / "src.wav",
            "rt_frames": rt_frames, "rt_wav": rt_wav}


def test_design_preconditions_source_series():
    """The synthetic clip carries the designed supports before any ffmpeg."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        paths = _build_sources(Path(td))
        frames = [core.read_ppm(p) for p in paths]
        energy = core.energy_envelope(
            core.read_wav(Path(td) / "src.wav").samples, SR, N_FRAMES, FPS)
    box = core.default_mouth_box(W, H)
    motion = [i for i, v in enumerate(core.mouth_motion(frames, box)) if v > 0]
    assert motion == list(MOTION_DIFF_FRAMES)
    assert [i for i, v in enumerate(energy) if v > 0.1] == list(ENERGY_FRAMES)


# --------------------------------------------------------------------------
# pins
# --------------------------------------------------------------------------

def _analyze(clip: dict, which: str):
    return core.analyze(clip[which + "_wav"], clip[which + "_frames"],
                        fps=FPS)


def test_roundtrip_preserves_frame_count_and_recovers_exact_lag(clip):
    result = _analyze(clip, "rt")
    assert result.n_frames == N_FRAMES
    assert result.lag.lag_frames == LAG
    assert result.lag.score > 0.5


def test_roundtrip_freeze_timestamps_exact(clip):
    result = _analyze(clip, "rt")
    assert tuple(result.artifacts.freeze_runs) == FREEZE_RUNS
    # the designed stall is the longest run: 10 consecutive identical frames
    start, end = TAIL_FREEZE
    runs = {s: (e - s + 1) for s, e in result.artifacts.freeze_runs}
    assert runs[start] == end - start + 1 == 10
    assert runs[start] == max(runs.values())


def test_lossless_roundtrip_parity(clip):
    """libx264rgb qp0 + PCM: demuxed analysis equals source analysis.

    Motion series and artifacts must be EXACT (lossless video); the energy
    envelope may only differ by PCM round-trip quantization (<= 1e-3).
    """
    src = _analyze(clip, "src")
    rt = _analyze(clip, "rt")
    assert rt.lag.lag_frames == src.lag.lag_frames == LAG
    assert rt.artifacts == src.artifacts
    assert tuple(a.motion for a in rt.per_frame) == \
        tuple(a.motion for a in src.per_frame)
    assert all(abs(r.energy - s.energy) <= 1e-3
               for r, s in zip(rt.per_frame, src.per_frame))


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))