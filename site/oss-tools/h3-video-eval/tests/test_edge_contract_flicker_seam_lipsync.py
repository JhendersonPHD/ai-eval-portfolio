"""Edge-case contract battery for flicker, mouth-seam and lip-sync boundaries.

Strict L3 fixture content only: synthetic grey PPM frames and a synthetic
square-wave WAV. Dual entry: ``python -m pytest`` or direct script run.
"""
from __future__ import annotations

import struct
import sys
import wave
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from h3_video_eval import cli, core, detectors  # noqa: E402

W, H = 40, 32


# --------------------------------------------------------------------------
# fixture helpers (self-contained: no cross-test imports)
# --------------------------------------------------------------------------

def _blank(w=W, h=H, bg=(30, 30, 30)):
    return bytearray(bg * (w * h))


def _paint(rgb, w, h, x0, y0, x1, y1, color):
    for y in range(y0, y1):
        for x in range(x0, x1):
            i = (y * w + x) * 3
            rgb[i:i + 3] = color


def _frame(rgb, w=W, h=H):
    return core.Frame(width=w, height=h, rgb=bytes(rgb))


def _write_wav(path, samples, sr=8000):
    packed = struct.pack("<%dh" % len(samples),
                         *(int(round(max(-1.0, min(1.0, v)) * 32767))
                           for v in samples))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(packed)


def _write_ppm(path, rgb, w=W, h=H):
    Path(path).write_bytes(b"P6\n%d %d\n255\n" % (w, h) + bytes(rgb))


def _e2e_lip_clip(tmp_path, lag, n=18, fps=8, sr=8000, energy_runs=((2,), (6, 7, 8), (12, 13))):
    """Clip where mouth motion starts exactly ``lag`` frames after energy.

    Positive lag -> mouth lags audio; 0 -> in sync; negative -> mouth leads.
    """
    spoken = set().union(*map(set, energy_runs))
    seg = sr // fps
    samples = []
    for i in range(n):
        amp = 0.6 if i in spoken else 0.0
        samples.extend(amp if j % 2 == 0 else -amp for j in range(seg))
    wav = tmp_path / "clip.wav"
    _write_wav(wav, samples, sr)
    bx0, by0, bx1, by1 = core.default_mouth_box(W, H)
    blob = (bx0 + 2, by0 + 2, bx1 - 2, by1 - 4)
    paths = []
    for i in range(n):
        rgb = _blank()
        if (i - lag) in spoken:
            dy = 2 if i % 2 else 0
            _paint(rgb, W, H, blob[0], blob[1] + dy, blob[2], blob[3] + dy, (235, 235, 235))
        p = tmp_path / ("f%03d.ppm" % i)
        _write_ppm(p, rgb)
        paths.append(p)
    return wav, paths


# --------------------------------------------------------------------------
# flicker boundaries
# --------------------------------------------------------------------------

def test_flicker_short_sequences_never_spike():
    base = _frame(_blank())
    rgb = _blank()
    _paint(rgb, W, H, 0, 0, W, H, (250, 250, 250))
    diff = _frame(rgb)
    assert core.flicker_spikes([base]) == []
    assert core.flicker_spikes([base, diff]) == []          # < 3 frames -> []
    assert detectors.temporal_flicker([base, diff]) == []


def test_flicker_zero_variance_identical_frames_no_spikes():
    flat = [_frame(_blank()) for _ in range(8)]
    assert core.frame_diff(flat) == [0.0] * 8
    assert core.flicker_spikes(flat, sigma=0.0) == []
    assert core.flicker_spikes(flat, sigma=3.0) == []


def test_flicker_frame_zero_is_never_flagged_even_with_extreme_sigma():
    # Frame 0 convention diff is 0.0 and excluded from stats; sigma=0.0 flags
    # every body value above the body mean, never index 0.
    frames = [_frame(_blank())]
    for _ in range(6):
        rgb = _blank()
        _paint(rgb, W, H, 0, 0, 2, 2, (200, 200, 200))  # small periodic motion
        frames.append(_frame(rgb))
    rgb = _blank()
    _paint(rgb, W, H, 0, 0, W, H, (255, 255, 255))      # full-frame flash
    frames.append(_frame(rgb))
    spikes = core.flicker_spikes(frames, sigma=0.0)
    assert 0 not in spikes
    assert len(frames) - 1 in spikes


def test_flicker_sigma_monotonicity_subset_law():
    frames = []
    for i in range(18):
        rgb = _blank()
        # two flash levels on an otherwise gentle motion ramp
        delta = 10 + (i % 3)
        if i == 5:
            delta = 220
        if i == 12:
            delta = 120
        _paint(rgb, W, H, 0, 0, 4 + delta // 8, H, (30 + delta, 30 + delta, 30 + delta))
        frames.append(_frame(rgb))
    strict = set(core.flicker_spikes(frames, sigma=5.0))
    loose = set(core.flicker_spikes(frames, sigma=1.0))
    assert strict <= loose
    assert 5 in loose


def test_full_frame_change_outside_mouth_triggers_flicker_not_seam():
    bx0, by0, bx1, by1 = core.default_mouth_box(W, H)
    frames = [_frame(_blank()) for _ in range(10)]
    rgb = _blank()
    _paint(rgb, W, H, 0, 0, W, 2, (250, 250, 250))  # top strip, far above mouth box
    frames[4] = _frame(rgb)
    assert 4 in core.flicker_spikes(frames, sigma=0.5)
    assert core.seam_spikes(frames, (bx0, by0, bx1, by1), sigma=0.5) == []


# --------------------------------------------------------------------------
# seam boundaries
# --------------------------------------------------------------------------

def test_seam_empty_or_out_of_bounds_box_contract():
    frames = [_frame(_blank()) for _ in range(4)]
    with pytest.raises(ValueError, match="mouth box is empty"):
        core.mouth_motion(frames, (10, 10, 10, 20))
    with pytest.raises(ValueError, match="mouth box is empty"):
        core.mouth_motion(frames, (W + 5, 0, W + 10, H))   # fully outside frame
    with pytest.raises(ValueError, match="mouth box is empty"):
        core.seam_spikes(frames, (0, 0, 0, 0))
    # Partially out-of-bounds boxes are clamped, not rejected.
    assert core.mouth_motion(frames, (-5, -5, 5, 5)) == [0.0] * 4
    assert core.mouth_motion(frames, (W - 2, H - 2, W + 50, H + 50)) == [0.0] * 4


def test_detect_artifacts_falls_back_on_degenerate_box_and_rejects_empty_frames():
    frames = [_frame(_blank()) for _ in range(4)]
    art = core.detect_artifacts(frames, mouth_box=(5, 5, 5, 5))
    assert art.flicker_spikes == () and art.seam_spikes == ()
    assert art.freeze_runs == ((0, 3),)
    assert core.detect_artifacts(frames, mouth_box=(5, 5, 2, 2)).freeze_runs == ((0, 3),)
    with pytest.raises(ValueError, match="no frames given"):
        core.detect_artifacts([])


def test_seam_box_boundary_pixel_inclusion_is_half_open():
    frames = [_frame(_blank()) for _ in range(6)]
    rgb = _blank()
    # x1 is EXCLUSIVE: paint the single column x1 only -> no mouth motion.
    _paint(rgb, W, H, 20, 20, 21, 22, (255, 255, 255))
    frames[3] = _frame(rgb)
    box = (10, 18, 20, 24)
    assert core.mouth_motion(frames, box) == [0.0] * 6
    assert core.seam_spikes(frames, box, sigma=0.5) == []
    # Column x1-1 is inside -> motion fires only at frame 3.
    rgb2 = _blank()
    _paint(rgb2, W, H, 19, 20, 20, 22, (255, 255, 255))
    frames[3] = _frame(rgb2)
    motion = core.mouth_motion(frames, box)
    assert motion[3] > 0.0
    assert [i for i, v in enumerate(motion) if v > 0.0] == [3, 4]
    assert 3 in core.seam_spikes(frames, box, sigma=0.5)


def test_seam_sigma_monotonicity_and_zero_variance():
    box = (10, 18, 30, 26)
    static = [_frame(_blank()) for _ in range(5)]
    assert core.seam_spikes(static, box, sigma=0.0) == []
    frames = []
    for i in range(16):
        rgb = _blank()
        if i in (3, 9):
            _paint(rgb, W, H, box[0] + 1, box[1] + 1, box[2] - 1, box[3] - 1,
                   (200, 200, 200))
        elif i % 2 == 0:
            _paint(rgb, W, H, box[0] + 1, box[1] + 1, box[2] - 1, box[3] - 1,
                   (30, 30, 30))
        frames.append(_frame(rgb))
    strict = set(core.seam_spikes(frames, box, sigma=5.0))
    loose = set(core.seam_spikes(frames, box, sigma=1.0))
    assert strict <= loose


def test_freeze_runs_edge_contracts():
    assert core.freeze_runs([]) == []
    assert core.freeze_runs([0.0]) == []              # frame 0 convention alone
    assert core.freeze_runs([5.0, 0.0, 0.0, 5.0]) == [(0, 2)]
    assert core.freeze_runs([5.0, 0.1, 0.1, 5.0], eps=0.1) == [(0, 2)]
    assert core.freeze_runs([5.0, 0.2, 0.15, 5.0], eps=0.1) == []
    # adjacent distinct runs merge only through the end frame convention
    assert core.freeze_runs([9.0, 0.0, 0.0, 0.0, 9.0]) == [(0, 3)]


# --------------------------------------------------------------------------
# lip-sync boundary fixtures
# --------------------------------------------------------------------------

def test_lipsync_negative_lag_mouth_leads_directly():
    n = 40
    energy = [1.0 if i % 7 == 0 else 0.0 for i in range(n)]
    motion = energy[2:] + [0.0] * 2   # mouth leads the audio by 2 frames
    res = core.best_lag(energy, motion, max_lag=4)
    assert res.lag_frames == -2
    assert res.score == pytest.approx(1.0)


@pytest.mark.parametrize("lag", [0, 1, 2])
def test_lipsync_e2e_exact_lag_within_bounds(tmp_path, lag):
    wav, paths = _e2e_lip_clip(tmp_path, lag)
    res = core.analyze(wav, paths, fps=8.0)
    assert res.lag.lag_frames == lag
    assert res.lag.score > 0.7
    assert res.lag_seconds == pytest.approx(lag / 8.0)
    assert res.n_frames == len(paths)


def test_lipsync_max_lag_boundary_accepted_and_negative_rejected():
    n = 40
    energy = [1.0 if i % 7 == 0 else 0.0 for i in range(n)]
    motion = [0.0] * 12 + energy[:-12]   # mouth lags audio by exactly 12 frames
    res = core.best_lag(energy, motion, max_lag=12)
    assert res.lag_frames == 12
    assert res.score == pytest.approx(1.0)
    assert len(res.scores) == 25
    with pytest.raises(ValueError, match="max_lag must be non-negative"):
        core.best_lag(energy, motion, max_lag=-1)


def test_lipsync_max_lag_clamps_candidates_shorter_than_two_pairs():
    energy = [1.0, 0.0, 1.0, 0.0]
    motion = [0.0, 1.0, 0.0, 1.0]
    res = core.best_lag(energy, motion, max_lag=10)
    by_k = dict(res.scores)
    # Overlap < 2 pairs -> score 0.0, for both extremes
    assert by_k[4] == 0.0 or by_k[-4] == 0.0
    assert by_k[10] == 0.0 and by_k[-10] == 0.0
    assert res.lag_frames == -1


def test_lipsync_tie_breaks_to_smaller_abs_lag():
    energy = [1.0, 0.0] * 12
    motion = list(energy)   # k=0 and k=2 (and -2) all correlate perfectly
    res = core.best_lag(energy, motion, max_lag=4)
    assert res.score == pytest.approx(1.0)
    assert res.lag_frames == 0


def test_lipsync_flat_or_short_series_returns_zero_lag():
    flat_e = [0.0] * 10
    flat_m = [0.0] * 10
    res = core.best_lag(flat_e, flat_m, max_lag=3)
    assert res.lag_frames == 0 and res.score == 0.0
    assert all(s == 0.0 for _, s in res.scores)
    short = core.best_lag([1.0], [1.0], max_lag=5)
    assert short.lag_frames == 0 and short.scores == ()
    only0 = core.best_lag([1.0, 0.0, 1.0], [1.0, 0.0, 1.0], max_lag=0)
    assert only0.lag_frames == 0 and len(only0.scores) == 1


def test_lipsync_short_audio_zero_pads_tail_without_fake_lag(tmp_path):
    # 8 frames of video, audio only long enough for the first 4 frames.
    fps, sr = 8.0, 8000
    wav = tmp_path / "short.wav"
    samples = [0.6, -0.6] * (int(sr // fps) // 2) * 4
    _write_wav(wav, samples, sr)
    bx0, by0, bx1, by1 = core.default_mouth_box(W, H)
    blob = (bx0 + 2, by0 + 2, bx1 - 2, by1 - 4)
    paths = []
    spoken = {0, 1, 3}
    for i in range(8):
        rgb = _blank()
        if i in spoken:
            dy = 2 if i % 2 else 0
            _paint(rgb, W, H, blob[0], blob[1] + dy, blob[2], blob[3] + dy, (235, 235, 235))
        p = tmp_path / ("s%03d.ppm" % i)
        _write_ppm(p, rgb)
        paths.append(p)
    res = core.analyze(wav, paths, fps=fps)
    # Zero-padded tail must not produce a large bogus lag.
    assert abs(res.lag.lag_frames) <= 1
    energies = [f.energy for f in res.per_frame]
    assert all(e > 0.0 for e in energies[:3])
    assert energies[4:] == pytest.approx([0.0, 0.0, 0.0, 0.0])


def test_lipsync_single_frame_and_cli_invalid_max_lag(tmp_path, capsys):
    wav, paths = _e2e_lip_clip(tmp_path, 0, n=1)
    res = core.analyze(wav, paths, fps=8.0)
    assert res.n_frames == 1
    assert res.lag.lag_frames == 0 and res.lag.score == 0.0
    assert res.artifacts is not None
    assert res.artifacts.flicker_spikes == () and res.artifacts.seam_spikes == ()
    assert res.artifacts.freeze_runs == ()

    wav2, paths2 = _e2e_lip_clip(tmp_path, 0, n=8)
    rc = cli.main(["analyze", "--audio", str(wav2), "--frames",
                   *[str(p) for p in paths2], "--fps", "8", "--max-lag", "-1", "--json"])
    assert rc == 2
    assert "max_lag must be non-negative" in capsys.readouterr().err


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
