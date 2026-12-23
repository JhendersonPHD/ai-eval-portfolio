"""Wave 750 pins: multi-speaker dialogue lip-sync lag + silence-trim laws
for h3_video_eval (l3-portfolio, strict SFW air-gap).

Dual entry: ``python -m pytest`` or ``python tests/test_dialogue_lag_trim_w750.py``.
"""
from __future__ import annotations

import json
import struct
import sys
import wave
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from h3_video_eval import cli, core  # noqa: E402


# --------------------------------------------------------------------------
# dialogue fixture: 3 speaker turns (distinct amplitudes) with lead /
# inter-turn / trail silence. 8 kHz @ 8 fps => 1000 samples per frame,
# 24 frames, 23200 samples total.
# --------------------------------------------------------------------------

SR = 8000
FPS = 8
SEG = SR // FPS  # 1000 samples per frame
W, H = 48, 36
LEAD, TRAIL = 4000, 3200
TURNS = ((0.30, 4000, 8000), (0.20, 10000, 14000), (0.25, 16000, 20000))
TOTAL = 20000 + TRAIL  # 23200


def dialogue_samples():
    """Square-wave 10 Hz speech per turn (|v| = turn amplitude), zeros elsewhere."""
    out = [0.0] * TOTAL
    for amp, s, e in TURNS:
        for j in range(s, e):
            out[j] = amp if (j % 800) < 400 else -amp
    return out


def write_wav(path, samples, sr=SR):
    packed = struct.pack(
        "<%dh" % len(samples),
        *(int(round(max(-1.0, min(1.0, s)) * 32767)) for s in samples))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(packed)


def blank_frame(w=W, h=H, bg=(30, 30, 30)):
    return bytearray(bg * (w * h))


def paint(rgb, w, h, x0, y0, x1, y1, color):
    for y in range(y0, y1):
        for x in range(x0, x1):
            i = (y * w + x) * 3
            rgb[i:i + 3] = color


def write_ppm(path, w, h, rgb):
    assert len(rgb) == w * h * 3
    with open(path, "wb") as fh:
        fh.write(b"P6\n%d %d\n255\n" % (w, h))
        fh.write(bytes(rgb))


def build_dialogue(tmp_path, n=24, lag=2):
    """Synthetic 3-turn dialogue; the mouth blob opens ``lag`` frames after
    each turn's energy frames (oscillation dy in {0, 2} while open)."""
    wav = tmp_path / "dialogue.wav"
    write_wav(wav, dialogue_samples(), SR)
    bx0, by0, bx1, by1 = core.default_mouth_box(W, H)
    blob = (bx0 + 2, by0 + 2, bx1 - 2, by1 - 4)  # inset; dy stays inside the box
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(exist_ok=True)
    paths = []
    for i in range(n):
        rgb = blank_frame()
        if any(s // SEG <= i - lag < e // SEG for _, s, e in TURNS):
            dy = 2 if i % 2 else 0  # oscillation => frame-to-frame motion while open
            paint(rgb, W, H, blob[0], blob[1] + dy, blob[2], blob[3] + dy,
                  (235, 235, 235))
        p = frames_dir / ("f%03d.ppm" % i)
        write_ppm(p, W, H, rgb)
        paths.append(p)
    return wav, paths


def _analyze(tmp_path, n=24, lag=2):
    wav, frames = build_dialogue(tmp_path, n=n, lag=lag)
    return wav, frames, core.analyze(wav, frames, fps=FPS)


# --------------------------------------------------------------------------
# T01 — segment census: exact spans, durations, inter-turn gaps
# --------------------------------------------------------------------------

def test_t01_dialogue_segment_census(tmp_path):
    wav, _ = build_dialogue(tmp_path)
    samples = core.read_wav(wav).samples
    segs = core.speech_segments(samples)
    assert segs == [(4000, 8000), (10000, 14000), (16000, 20000)]
    durations = [e - s for s, e in segs]
    assert durations == [4000, 4000, 4000]  # 0.5 s of speech per turn at 8 kHz
    gaps = [segs[i + 1][0] - segs[i][1] for i in range(len(segs) - 1)]
    assert gaps == [2000, 2000]  # inter-turn gaps survive (no-gap-merge law)
    assert len(samples) == TOTAL == 23200


# --------------------------------------------------------------------------
# T02 — per-speaker energy distinctness; silence frames exactly zero
# --------------------------------------------------------------------------

def test_t02_per_speaker_energy_distinctness(tmp_path):
    _, _, res = _analyze(tmp_path)
    e = [s.energy for s in res.per_frame]
    assert e[4] == pytest.approx(0.30, abs=1e-3)   # speaker A turn
    assert e[10] == pytest.approx(0.20, abs=1e-3)  # speaker B turn
    assert e[16] == pytest.approx(0.25, abs=1e-3)  # speaker C turn
    assert len({round(e[4], 3), round(e[10], 3), round(e[16], 3)}) == 3
    for idx in (0, 3, 8, 9, 14, 15, 20, 23):
        assert e[idx] == 0.0  # lead / gaps / trail frames


# --------------------------------------------------------------------------
# T03 — multi-turn lag recovery through the full analyze pipeline
# --------------------------------------------------------------------------

def test_t03_multi_turn_lag_recovery(tmp_path):
    _, _, res = _analyze(tmp_path)
    assert res.n_frames == 24
    assert res.lag.lag_frames == 2  # mouth lags audio by 2 frames
    assert res.lag_seconds == pytest.approx(0.25)  # 2 frames / 8 fps
    assert res.lag.score > 0.5


# --------------------------------------------------------------------------
# T04 — negative lag: motion LEADS the audio by 2 frames
# --------------------------------------------------------------------------

def test_t04_negative_lag_motion_leads():
    n = TOTAL // SEG  # 24 frames
    energy = [0.0] * n
    motion = [0.0] * n
    for _, s, e in TURNS:
        for i in range(s // SEG, e // SEG):
            energy[i] = 0.3
        for i in range(s // SEG - 2, e // SEG - 2):  # motion 2 frames EARLIER
            motion[i] = 0.5
    lag = core.best_lag(energy, motion, 12)
    assert lag.lag_frames == -2
    assert lag.score == pytest.approx(1.0)


# --------------------------------------------------------------------------
# T05 — trim accuracy: exact lead/trail sample counts
# --------------------------------------------------------------------------

def test_t05_trim_accuracy(tmp_path):
    wav, _ = build_dialogue(tmp_path)
    samples = core.read_wav(wav).samples
    trimmed, lead_n, trail_n = core.trim_silence(samples)
    assert (lead_n, trail_n) == (LEAD, TRAIL)  # (4000, 3200)
    assert len(trimmed) == 16000  # exactly 2.0 s of speech at 8 kHz
    assert trimmed == tuple(samples[4000:20000])


# --------------------------------------------------------------------------
# T06 — trim idempotence
# --------------------------------------------------------------------------

def test_t06_trim_idempotent(tmp_path):
    wav, _ = build_dialogue(tmp_path)
    samples = core.read_wav(wav).samples
    trimmed, _, _ = core.trim_silence(samples)
    again, lead_n, trail_n = core.trim_silence(trimmed)
    assert (lead_n, trail_n) == (0, 0)
    assert again == trimmed


# --------------------------------------------------------------------------
# T07 — all-silence edge
# --------------------------------------------------------------------------

def test_t07_all_silence_edge():
    assert core.speech_segments((0.0,) * 500) == []
    trimmed, lead_n, trail_n = core.trim_silence((0.0,) * 500)
    assert trimmed == ()
    assert (lead_n, trail_n) == (500, 0)


# --------------------------------------------------------------------------
# T08 — all-speech edge
# --------------------------------------------------------------------------

def test_t08_all_speech_edge():
    data = tuple(0.1 if i % 2 == 0 else -0.1 for i in range(10))
    assert core.speech_segments(data) == [(0, 10)]
    trimmed, lead_n, trail_n = core.trim_silence(data)
    assert trimmed == data
    assert (lead_n, trail_n) == (0, 0)


# --------------------------------------------------------------------------
# T09 — eps boundaries and rejection
# --------------------------------------------------------------------------

def test_t09_eps_boundaries_and_rejection():
    data = (0.0, 0.02, -0.02, 0.0)
    assert core.speech_segments(data, eps=0.0) == [(0, 4)]  # |v| >= 0 always
    assert core.speech_segments(data, eps=1.0) == []  # above every amplitude
    with pytest.raises(ValueError):
        core.speech_segments(data, eps=-0.1)
    with pytest.raises(ValueError):
        core.trim_silence(data, eps=-1.0)


# --------------------------------------------------------------------------
# T10 — trim-aware PER-TURN lag: trimmed audio + cropped frames keep every
#        turn's motion plateau exactly 2 frames after its energy plateau
#        (w748-C/w750-A lineage: the trim decision must not break the law)
# --------------------------------------------------------------------------

def test_t10_trim_aware_per_turn_lag_survives(tmp_path):
    wav, frames = build_dialogue(tmp_path)
    wd = core.read_wav(wav)
    trimmed, lead, trail = core.trim_silence(wd.samples)
    assert (lead, trail) == (4000, 3200)
    trimmed_wav = tmp_path / "trimmed.wav"
    core.write_wav(trimmed_wav, trimmed, wd.sample_rate_hz)
    res = core.analyze(trimmed_wav, frames[4:20], fps=FPS)
    assert res.n_frames == 16
    pf = res.per_frame
    n = len(pf)
    e_starts = [i for i in range(n)
                if pf[i].energy > 0 and (i == 0 or pf[i - 1].energy == 0)]
    m_starts = [i for i in range(n)
                if pf[i].motion > 0 and (i == 0 or pf[i - 1].motion == 0)]
    # Per-turn sync law survives the trim: every energy plateau (0, 6, 12)
    # is followed by its motion plateau exactly lag=2 frames later (2, 8,
    # 14). The GLOBAL NCC alone locks onto a plateau-equivalent shift
    # (k=-10 pairs turnC energy with turnA mouth; both are unit plateaus,
    # score 1.0) — the motivation for w750-A's per-turn windowed lag.
    assert e_starts == [0, 6, 12]
    assert m_starts == [2, 8, 14]
    assert m_starts == [s + 2 for s in e_starts]
    assert res.lag.score == pytest.approx(1.0)


# --------------------------------------------------------------------------
# T11 — half-open span boundary law
# --------------------------------------------------------------------------

def test_t11_half_open_span_boundaries():
    segs = core.speech_segments((0.0, 0.5, 0.0, -0.4, 0.01, 0.0))
    assert segs == [(1, 2), (3, 5)]  # end sample excluded; |−0.4| >= eps
    assert core.speech_segments((0.2,)) == [(0, 1)]  # single-sample run
    assert core.speech_segments(()) == []


# --------------------------------------------------------------------------
# T12 — write/read roundtrip law on the dialogue fixture
# --------------------------------------------------------------------------

def test_t12_write_read_roundtrip_law(tmp_path):
    wav, _ = build_dialogue(tmp_path)
    wd = core.read_wav(wav)
    assert wd.sample_rate_hz == SR
    assert len(wd.samples) == TOTAL
    assert wd.samples[4000] == pytest.approx(9830 / 32768, abs=1e-6)  # +0.30 int16


# --------------------------------------------------------------------------
# T13 — analyze determinism
# --------------------------------------------------------------------------

def test_t13_analyze_determinism(tmp_path):
    wav, frames = build_dialogue(tmp_path)
    r1 = core.analyze(wav, frames, fps=FPS)
    r2 = core.analyze(wav, frames, fps=FPS)
    assert r1.lag.lag_frames == r2.lag.lag_frames
    assert r1.lag.score == r2.lag.score
    assert [s.energy for s in r1.per_frame] == [s.energy for s in r2.per_frame]
    assert r1.artifacts == r2.artifacts


# --------------------------------------------------------------------------
# T14 — freeze law: blanks + lag-closed gap stalls; NOT the open audio gaps
# --------------------------------------------------------------------------

def test_t14_freeze_runs_mark_blank_and_gap_stalls(tmp_path):
    _, frames = build_dialogue(tmp_path)
    loaded = [core.read_ppm(p) for p in frames]
    runs = core.freeze_runs(core.frame_diff(loaded))
    assert runs == [(0, 5), (10, 11), (16, 17), (22, 23)]
    # law: a freeze run = consecutive blank (mouth-CLOSED) frames: the lead
    # blanks 0-5 (frames 4-5 precede turnA's mouth, which opens at 6 under
    # lag 2), the inter-turn mouth-closed stalls 10-11 and 16-17, and the
    # trail 22-23. The audio-gap frames 8-9 and 14-15 are NOT frozen — the
    # lagged mouth is OPEN (oscillating) there.


# --------------------------------------------------------------------------
# T15 — CLI analyze --json on the dialogue fixture
# --------------------------------------------------------------------------

def test_t15_cli_analyze_json(tmp_path, capsys):
    wav, frames = build_dialogue(tmp_path)
    rc = cli.main(["analyze", "--audio", str(wav),
                   "--frames", *[str(p) for p in frames],
                   "--fps", str(FPS), "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["lag_frames"] == 2
    assert data["n_frames"] == 24
    assert data["fps"] == 8
    assert len(data["per_frame"]) == 24


# --------------------------------------------------------------------------
# T16 — trimmed write -> read -> segments keeps the internal gaps
# --------------------------------------------------------------------------

def test_t16_trimmed_roundtrip_keeps_internal_gaps(tmp_path):
    wav, _ = build_dialogue(tmp_path)
    wd = core.read_wav(wav)
    trimmed, _, _ = core.trim_silence(wd.samples)
    out = tmp_path / "trimmed.wav"
    core.write_wav(out, trimmed, wd.sample_rate_hz)
    back = core.read_wav(out)
    assert back.sample_rate_hz == SR
    assert len(back.samples) == 16000
    segs = core.speech_segments(back.samples)
    assert segs == [(0, 4000), (6000, 10000), (12000, 16000)]  # 2 internal gaps kept


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
