"""Wave 712: lip-sync phase-shift synthetic fixtures + detector regression
pins (strict L3 SFW air-gap).

A deterministic fixture family: ONE fixed audio burst pattern, and the mouth
blob phase-shifted by a signed integer lag k (positive k = the mouth lags the
audio, matching :func:`h3_video_eval.core.best_lag`). Regression-pinned laws:

* phase-shift argmax law — the true lag is the correlation maximum;
* tie-break law — periodic ties resolve to the smaller |k|;
* zero-variance law — flat series score 0.0 and never shift;
* exact phase recovery for k in {0, 2, 3} and the negative sign law
  (measured band law: k = -2 recovers -1, the smaller |k| of the {-2, -1}
  leads band);
* ffmpeg round-trip — a k = 3 clip survives lossless mux/demux with its
  phase intact (module fixture, skipif no ffmpeg, w709 pattern).

Dual entry: ``python -m pytest`` or ``python tests/test_lipsync_phase_shift_w712.py``.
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
# fixture design (laws derived from core.py, pinned here as measurements)
# --------------------------------------------------------------------------

W, H = 64, 48
FPS = 8.0
SR = 8000
SEG = SR / FPS          # 1000 samples per video frame
N_FRAMES = 24
ENERGY_FRAMES = (3, 7, 11, 15)   # fixed audio bursts (identical for every k)
BG = (30, 30, 30)
BLOB = (235, 235, 235)
# single-frame blobs sit at (e + k) per burst; well-separated bursts keep the
# motion diff support disjoint (onset e+k, offset e+1+k), w709 pattern.


def _blob_frames(k: int) -> set[int]:
    """Single-frame mouth blobs at (e + k) for every burst e."""
    return {e + k for e in ENERGY_FRAMES}


def _diff_support(k: int) -> tuple[int, ...]:
    """Frames whose mouth box CHANGED vs the predecessor (measured law)."""
    blob = _blob_frames(k)
    return tuple(sorted(i for i in range(1, N_FRAMES)
                        if (i in blob) != ((i - 1) in blob)
                        or (i in blob and (i - 1) in blob)))


def _frame_rgb(i: int, k: int) -> bytes:
    rgb = bytearray(BG * (W * H))
    blob = _blob_frames(k)
    if i in blob:
        bx0, by0, bx1, by1 = core.default_mouth_box(W, H)
        x0, y0 = bx0 + 2, by0 + 2
        x1, y1 = bx1 - 2, by1 - 4
        for y in range(y0, y1):
            for x in range(x0, x1):
                idx = (y * W + x) * 3
                rgb[idx:idx + 3] = BLOB
    return bytes(rgb)


def _frames_for(k: int) -> list[core.Frame]:
    return [core.Frame(W, H, _frame_rgb(i, k)) for i in range(N_FRAMES)]


def _samples() -> list[float]:
    """Fixed audio: square-wave bursts at ENERGY_FRAMES, silence elsewhere."""
    samples: list[float] = []
    for i in range(N_FRAMES):
        amp = 0.6 if i in ENERGY_FRAMES else 0.0
        for _ in range(int(SEG)):
            samples.append(amp)
    return samples


def _series_for(k: int) -> tuple[list[float], list[float]]:
    energy = core.energy_envelope(_samples(), SR, N_FRAMES, FPS)
    motion = core.mouth_motion(_frames_for(k), core.default_mouth_box(W, H))
    return energy, motion

def test_p01_design_preconditions_energy_and_motion_support():
    """Every phase variant shares the fixed audio support; the motion diff
    support is exactly the phase-shifted onset/offset frame pairs."""
    for k in (-2, 0, 2, 3):
        energy, motion = _series_for(k)
        assert [i for i, v in enumerate(energy) if v > 0.1] == list(ENERGY_FRAMES)
        assert [i for i, v in enumerate(motion) if v > 0.0] == list(_diff_support(k))


def test_p02_exact_phase_recovery_positive_lags():
    """best_lag recovers each designed mouth lag exactly, score > 0.5."""
    for k in (0, 2, 3):
        energy, motion = _series_for(k)
        lag = core.best_lag(energy, motion)
        assert lag.lag_frames == k, "k=%d -> %d" % (k, lag.lag_frames)
        assert lag.score > 0.5


def test_p03_sign_law_mouth_leads_audio():
    """Negative k: the mouth LEADS the audio -> negative recovered lag.
    Measured band law: the leads pair {-2, -1} both align (2-frame-wide
    support hits at both), window clipping breaks the near-tie by < 0.01
    and the recovered lag is -1 (smaller |k| of the band)."""
    energy, motion = _series_for(-2)
    lag = core.best_lag(energy, motion)
    scores = dict(lag.scores)
    assert lag.lag_frames == -1
    assert lag.score > 0.5
    assert abs(scores[-1] - scores[-2]) < 0.01
    assert scores[-2] > 0.5


def test_p04_argmax_at_true_phase():
    """The true lag is the correlation maximum over every candidate lag."""
    for k in (0, 2, 3):
        energy, motion = _series_for(k)
        lag = core.best_lag(energy, motion)
        scores = dict(lag.scores)
        assert max(scores, key=lambda kk: (scores[kk], -abs(kk))) == k


def test_p05_tie_break_smaller_abs_k_wins():
    """Periodic series with exact ties at k = 0, +/-4, +/-8... resolves to
    the smallest |k| (best_lag key (score, -abs(k)))."""
    periodic = [1.0, 1.0, 0.0, 0.0] * 6
    lag = core.best_lag(periodic, periodic)
    assert lag.lag_frames == 0
    assert lag.score == pytest.approx(1.0)
    tied = dict(lag.scores)
    assert all(tied[kk] == pytest.approx(lag.score)
               for kk in (-8, -4, 0, 4, 8))


def test_p06_zero_variance_law():
    """Flat series: every candidate scores 0.0 and the lag never shifts."""
    lag = core.best_lag([0.5] * 10, [0.2] * 10)
    assert lag.lag_frames == 0
    assert lag.score == 0.0
    assert all(s == 0.0 for _, s in lag.scores)


def test_p07_max_lag_clamp_law():
    """max_lag bounds the candidate window: the true lag 3 is recoverable
    only at max_lag >= 3; smaller windows clamp to 0 (measured: the -1/0
    tie band at equal hit counts resolves to |k| = 0)."""
    energy, motion = _series_for(3)
    assert core.best_lag(energy, motion, max_lag=0).lag_frames == 0
    assert core.best_lag(energy, motion, max_lag=1).lag_frames == 0
    assert core.best_lag(energy, motion, max_lag=2).lag_frames == 0
    assert core.best_lag(energy, motion, max_lag=3).lag_frames == 3


def test_p08_degenerate_n_lt_2():
    lag = core.best_lag([1.0], [1.0])
    assert (lag.lag_frames, lag.score, lag.scores) == (0, 0.0, ())


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, "ffmpeg failed: %s\n%s" % (
        " ".join(cmd), proc.stderr[-400:])


@pytest.fixture(scope="module")
def phase3_clip(tmp_path_factory):
    """k = 3 clip: source frames/WAV + lossless ffmpeg round-tripped copies."""
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not on PATH")
    tmp = tmp_path_factory.mktemp("w712_phase3")
    k = 3
    frames_dir = tmp / "src"
    frames_dir.mkdir()
    paths = []
    for i in range(N_FRAMES):
        p = frames_dir / ("frame_%03d.ppm" % i)
        p.write_bytes(b"P6\n%d %d\n255\n" % (W, H) + _frame_rgb(i, k))
        paths.append(p)
    src_wav = tmp / "src.wav"
    core.write_wav(src_wav, _samples(), SR)
    mp4 = tmp / "clip.mp4"
    _run(["ffmpeg", "-y", "-framerate", "%g" % FPS,
          "-i", str(frames_dir / "frame_%03d.ppm"),
          "-i", str(src_wav), "-c:v", "libx264rgb", "-qp", "0",
          "-c:a", "pcm_s16le", str(mp4)])
    rt_dir = tmp / "rt"
    rt_dir.mkdir()
    _run(["ffmpeg", "-y", "-i", str(mp4), "-vsync", "0",
          str(rt_dir / "frame_%03d.ppm")])
    rt_wav = tmp / "rt.wav"
    _run(["ffmpeg", "-y", "-i", str(mp4), "-ac", "1", "-ar", "%d" % SR,
          str(rt_wav)])
    return {"src_frames": paths, "src_wav": src_wav,
            "rt_frames": sorted(rt_dir.glob("frame_*.ppm")), "rt_wav": rt_wav}


def test_p09_ffmpeg_roundtrip_preserves_phase(phase3_clip):
    """k = 3 phase survives lossless mux/demux: src and rt both recover
    lag 3 with score > 0.5, and lag_seconds == 3/8."""
    src = core.analyze(phase3_clip["src_wav"], phase3_clip["src_frames"], fps=FPS)
    rt = core.analyze(phase3_clip["rt_wav"], phase3_clip["rt_frames"], fps=FPS)
    assert src.lag.lag_frames == 3 and src.lag.score > 0.5
    assert rt.lag.lag_frames == 3 and rt.lag.score > 0.5
    assert rt.lag_seconds == pytest.approx(3.0 / FPS)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))