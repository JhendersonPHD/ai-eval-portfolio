"""Unit tests for h3_video_eval: WAV envelope, mouth motion, lag, PNG, filmstrip, CLI.

Dual entry: ``python -m pytest`` or ``python tests/test_h3_video_eval.py``.
"""
from __future__ import annotations

import json
import struct
import sys
import wave
import zlib
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from h3_video_eval import cli, core, filmstrip  # noqa: E402


# --------------------------------------------------------------------------
# fixture helpers
# --------------------------------------------------------------------------

def write_wav(path, samples, sr=8000, nchannels=1):
    """Write a PCM WAV; ``samples`` are floats in [-1, 1] (interleaved if stereo)."""
    packed = []
    for s in samples:
        v = int(round(max(-1.0, min(1.0, s)) * 32767))
        packed.extend([v] * nchannels)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(nchannels)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(struct.pack("<%dh" % len(packed), *packed))


def blank_frame(w, h, bg=(30, 30, 30)):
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


def build_e2e_fixture(tmp_path, n=16, fps=8, sr=8000, w=48, h=36, lag=2,
                      runs=((2,), (5, 6, 7), (11, 12))):
    """Synthetic speech clip: energy runs in the WAV, mouth blob opens ``lag`` frames later."""
    energy = set().union(*[set(r) for r in runs])
    wav = tmp_path / "speech.wav"
    seg = sr // int(fps)
    samples = []
    for i in range(n):
        amp = 0.6 if i in energy else 0.0
        for j in range(seg):
            samples.append(amp if j % 2 == 0 else -amp)
    write_wav(wav, samples, sr)
    bx0, by0, bx1, by1 = core.default_mouth_box(w, h)
    blob = (bx0 + 2, by0 + 2, bx1 - 2, by1 - 4)  # inset; dy in {0, 2} stays inside the box
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(exist_ok=True)
    paths = []
    for i in range(n):
        rgb = blank_frame(w, h)
        if (i - lag) in energy:
            dy = 2 if i % 2 else 0  # oscillation => frame-to-frame motion while open
            paint(rgb, w, h, blob[0], blob[1] + dy, blob[2], blob[3] + dy, (235, 235, 235))
        p = frames_dir / ("f%03d.ppm" % i)
        write_ppm(p, w, h, rgb)
        paths.append(p)
    return wav, paths


# --------------------------------------------------------------------------
# read_wav
# --------------------------------------------------------------------------

def test_read_wav_int16_mono_roundtrip(tmp_path):
    p = tmp_path / "t.wav"
    write_wav(p, [0.0, 0.5, -0.5, 0.25], sr=8000)
    wav = core.read_wav(p)
    assert wav.sample_rate_hz == 8000
    assert len(wav.samples) == 4
    assert wav.samples[0] == pytest.approx(0.0, abs=1e-3)
    assert wav.samples[1] == pytest.approx(0.5, abs=1e-3)
    assert wav.samples[2] == pytest.approx(-0.5, abs=1e-3)
    assert wav.samples[3] == pytest.approx(0.25, abs=1e-3)


def test_read_wav_stereo_mixdown(tmp_path):
    p = tmp_path / "st.wav"
    with wave.open(str(p), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(8000)
        wf.writeframes(struct.pack("<4h", 16384, -16384, 8192, -8192))
    wav = core.read_wav(p)
    assert len(wav.samples) == 2
    assert all(abs(v) < 1e-3 for v in wav.samples)


# --------------------------------------------------------------------------
# energy_envelope
# --------------------------------------------------------------------------

def test_energy_envelope_per_frame_rms():
    sr, fps, n = 8000, 8, 8  # 1000 samples per frame
    samples = [0.0] * (sr * n // fps)
    for i in range(2000, 3000):  # loud square block inside frame segment 2
        samples[i] = 0.5 if i % 2 == 0 else -0.5
    env = core.energy_envelope(samples, sr, n, fps)
    assert len(env) == n
    assert env[2] == pytest.approx(0.5, abs=0.01)
    assert all(env[i] < 0.01 for i in (0, 1, 3, 4, 5, 6, 7))


def test_energy_envelope_pads_short_audio():
    env = core.energy_envelope([0.5] * 800, 8000, 8, 8)  # only 0.1 s of audio
    assert len(env) == 8
    assert env[0] == pytest.approx(0.5)
    assert env[1] == 0.0  # second segment has no samples


def test_energy_envelope_rejects_bad_args():
    with pytest.raises(ValueError):
        core.energy_envelope([0.1] * 100, 8000, 0, 8)
    with pytest.raises(ValueError):
        core.energy_envelope([0.1] * 100, 8000, 4, 0.0)


# --------------------------------------------------------------------------
# mouth_motion
# --------------------------------------------------------------------------

def test_mouth_motion_fires_inside_box_and_ignores_static_and_outside():
    w = h = 32
    box = (8, 16, 24, 28)
    f0 = blank_frame(w, h)
    f1 = blank_frame(w, h)
    paint(f1, w, h, box[0] + 1, box[1] + 1, box[2] - 1, box[3] - 1, (240, 240, 240))
    motion = core.mouth_motion([core.Frame(w, h, bytes(f0)),
                                core.Frame(w, h, bytes(f1)),
                                core.Frame(w, h, bytes(f1))], box)
    assert motion[0] == 0.0
    assert motion[1] > 0.0
    assert motion[2] == 0.0  # identical frames => no motion


def test_mouth_motion_ignores_change_outside_box():
    w = h = 32
    box = (8, 16, 24, 28)
    f0 = blank_frame(w, h)
    f1 = blank_frame(w, h)
    paint(f1, w, h, 2, 2, 10, 8, (240, 240, 240))  # top-left corner, outside box
    motion = core.mouth_motion([core.Frame(w, h, bytes(f0)),
                                core.Frame(w, h, bytes(f1))], box)
    assert motion[1] == 0.0


def test_mouth_motion_rejects_mixed_sizes():
    f = core.Frame(32, 32, bytes(32 * 32 * 3))
    g = core.Frame(16, 16, bytes(16 * 16 * 3))
    with pytest.raises(ValueError):
        core.mouth_motion([f, g], (0, 0, 8, 8))
    with pytest.raises(ValueError):
        core.mouth_motion([], (0, 0, 8, 8))


# --------------------------------------------------------------------------
# best_lag
# --------------------------------------------------------------------------

def test_best_lag_finds_positive_shift():
    n = 24
    energy = [1.0 if i in (0, 5, 11, 17) else 0.0 for i in range(n)]
    motion = [energy[i - 3] if i >= 3 else 0.0 for i in range(n)]  # mouth lags by 3
    res = core.best_lag(energy, motion, max_lag=6)
    assert res.lag_frames == 3
    assert res.score == pytest.approx(1.0, abs=1e-6)
    assert res.scores  # full score table exposed


def test_best_lag_finds_negative_shift():
    n = 24
    energy = [1.0 if i in (0, 5, 11, 17) else 0.0 for i in range(n)]
    motion = [energy[i + 2] if i + 2 < n else 0.0 for i in range(n)]  # mouth leads by 2
    res = core.best_lag(energy, motion, max_lag=6)
    assert res.lag_frames == -2


def test_best_lag_flat_series_is_zero():
    res = core.best_lag([0.2] * 10, [0.7] * 10, max_lag=4)
    assert res.lag_frames == 0
    assert res.score == 0.0


# --------------------------------------------------------------------------
# analyze (end to end)
# --------------------------------------------------------------------------

def test_analyze_end_to_end_finds_two_frame_lag(tmp_path):
    wav, paths = build_e2e_fixture(tmp_path)
    res = core.analyze(wav, paths, fps=8.0)
    assert res.n_frames == 16
    assert len(res.per_frame) == 16
    assert res.lag.lag_frames == 2
    assert res.lag_seconds == pytest.approx(0.25)
    assert res.per_frame[4].motion > 0.0  # mouth opens at frame 4
    assert res.per_frame[4].energy == pytest.approx(0.0, abs=0.05)


def test_analyze_rejects_empty_frame_list(tmp_path):
    wav, _ = build_e2e_fixture(tmp_path)
    with pytest.raises(ValueError):
        core.analyze(wav, [], fps=8.0)


# --------------------------------------------------------------------------
# PNG + filmstrip
# --------------------------------------------------------------------------

def test_png_bytes_roundtrips_pixels():
    w, h = 4, 3
    rgb = bytes((x * 29 + y * 57) % 251
                for y in range(h) for x in range(w) for _ in range(3))
    data = filmstrip.png_bytes(w, h, rgb)
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (w, h)  # IHDR
    idat = bytearray()
    pos = 8
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        if tag == b"IDAT":
            idat += data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    assert len(raw) == h * (1 + w * 3)
    for y in range(h):
        row = raw[y * (1 + w * 3):(y + 1) * (1 + w * 3)]
        assert row[0] == 0  # filter type 0
        assert row[1:] == rgb[y * w * 3:(y + 1) * w * 3]


def _manual_result(n=3, lag=2, score=0.87, fps=8.0):
    frames = [core.Frame(32, 24, bytes(32 * 24 * 3)) for _ in range(n)]
    per = tuple(core.FrameStat(i, i / fps, 0.1 * (i + 1), 0.05 * (i + 1))
                for i in range(n))
    result = core.AnalysisResult(fps=fps, n_frames=n,
                                 lag=core.LagResult(lag, score, ()), per_frame=per)
    return result, frames


def test_filmstrip_html_is_zero_cdn_and_annotated():
    result, frames = _manual_result()
    html = filmstrip.filmstrip_html(result, frames)
    assert html.count("data:image/png;base64,") == 3
    assert "http" not in html  # zero CDN: no external URL anywhere
    assert "<style>" in html  # inline CSS only
    assert "2 frames" in html and "lags" in html  # lag summary + direction
    assert "mouth" in html.lower()  # annotation legend


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def test_cli_analyze_writes_filmstrip(tmp_path):
    wav, paths = build_e2e_fixture(tmp_path)
    out = tmp_path / "strip.html"
    rc = cli.main(["analyze", "--audio", str(wav),
                   "--frames", *[str(p) for p in paths],
                   "--fps", "8", "--out", str(out)])
    assert rc == 0
    html = out.read_text()
    assert html.count("data:image/png;base64,") == 16
    assert "http" not in html


def test_cli_analyze_json_prints_result(tmp_path, capsys):
    wav, paths = build_e2e_fixture(tmp_path)
    rc = cli.main(["analyze", "--audio", str(wav),
                   "--frames", *[str(p) for p in paths],
                   "--fps", "8", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["lag_frames"] == 2
    assert data["n_frames"] == 16
    assert len(data["per_frame"]) == 16


def test_cli_analyze_missing_audio_returns_2(tmp_path, capsys):
    rc = cli.main(["analyze", "--audio", str(tmp_path / "nope.wav"),
                   "--frames", str(tmp_path / "x.ppm"), "--fps", "8"])
    assert rc == 2
    assert capsys.readouterr().err.strip()


def test_cli_demo_writes_package(tmp_path):
    rc = cli.main(["demo", "--out", str(tmp_path)])
    assert rc == 0
    assert (tmp_path / "demo.wav").exists()
    frames = sorted((tmp_path / "frames").glob("*.ppm"))
    assert len(frames) == 24
    assert (tmp_path / "filmstrip.html").exists()
    assert "http" not in (tmp_path / "filmstrip.html").read_text()


def test_write_wav_roundtrips(tmp_path):
    p = tmp_path / "rt.wav"
    core.write_wav(p, [0.0, 0.5, -0.25], 8000)
    wav = core.read_wav(p)
    assert wav.sample_rate_hz == 8000
    assert wav.samples[0] == pytest.approx(0.0, abs=1e-3)
    assert wav.samples[1] == pytest.approx(0.5, abs=1e-3)
    assert wav.samples[2] == pytest.approx(-0.25, abs=1e-3)


# --------------------------------------------------------------------------
# artifact detectors (temporal flicker / frame freeze / mouth-seam spikes)
# --------------------------------------------------------------------------

def test_frame_diff_is_zero_for_static_and_fires_on_change():
    w, h = 32, 24
    a = bytes(blank_frame(w, h))
    b = bytearray(blank_frame(w, h))
    paint(b, w, h, 4, 4, 12, 12, (235, 235, 235))
    frames = [core.Frame(w, h, a), core.Frame(w, h, a),
              core.Frame(w, h, bytes(b))]
    diffs = core.frame_diff(frames)
    assert diffs[0] == 0.0 and diffs[1] == 0.0
    assert diffs[2] > 0.0


def test_frame_diff_rejects_mixed_sizes():
    with pytest.raises(ValueError):
        core.frame_diff([core.Frame(8, 8, bytes(8 * 8 * 3)),
                         core.Frame(9, 9, bytes(9 * 9 * 3))])


def test_freeze_runs_finds_identical_frame_spans():
    w, h = 32, 24
    a = bytes(blank_frame(w, h))
    b = bytes(blank_frame(w, h, bg=(200, 30, 30)))
    frames = [core.Frame(w, h, a), core.Frame(w, h, a), core.Frame(w, h, b),
              core.Frame(w, h, b), core.Frame(w, h, b), core.Frame(w, h, b)]
    assert core.freeze_runs(core.frame_diff(frames)) == [(0, 1), (2, 5)]


def test_flicker_spikes_flags_a_single_outlier_frame():
    w, h = 32, 24
    a = bytes(blank_frame(w, h))
    noisy = bytes(blank_frame(w, h, bg=(90, 90, 90)))
    frames = ([core.Frame(w, h, a), core.Frame(w, h, a)]
              + [core.Frame(w, h, noisy) for _ in range(6)])
    assert core.flicker_spikes(frames, sigma=1.5) == [2]


def test_flat_series_has_no_spikes_and_one_long_freeze():
    w, h = 32, 24
    same = bytes(blank_frame(w, h))
    frames = [core.Frame(w, h, same) for _ in range(5)]
    assert core.flicker_spikes(frames) == []
    assert core.freeze_runs(core.frame_diff(frames)) == [(0, 4)]


def test_seam_spikes_flags_mouth_region_jump():
    w, h = 32, 24
    a = blank_frame(w, h)
    b = blank_frame(w, h)
    box = core.default_mouth_box(w, h)
    bx0, by0, bx1, by1 = box
    paint(b, w, h, bx0 + 1, by0 + 1, bx1 - 1, by1 - 1, (235, 235, 235))
    frames = ([core.Frame(w, h, bytes(a)) for _ in range(4)]
              + [core.Frame(w, h, bytes(b)) for _ in range(4)])
    assert core.seam_spikes(frames, box, sigma=1.5) == [4]


def test_detect_artifacts_combines_all_three():
    w, h = 32, 24
    a = bytes(blank_frame(w, h))
    noisy = bytes(blank_frame(w, h, bg=(90, 90, 90)))
    frames = ([core.Frame(w, h, a), core.Frame(w, h, a)]
              + [core.Frame(w, h, noisy) for _ in range(6)])
    art = core.detect_artifacts(frames, sigma=1.5)
    assert art.flicker_spikes == (2,)
    assert art.freeze_runs == ((0, 1), (2, 7))  # frames 2-7 identical noise
    assert art.seam_spikes == (2,)


def test_detect_artifacts_falls_back_when_box_is_empty():
    frames = [core.Frame(32, 24, bytes(32 * 24 * 3)) for _ in range(3)]
    art = core.detect_artifacts(frames, mouth_box=(0, 0, 0, 0))
    assert art.freeze_runs == ((0, 2),)
    assert art.flicker_spikes == () and art.seam_spikes == ()


def test_analyze_exposes_artifacts(tmp_path):
    wav, paths = build_e2e_fixture(tmp_path)
    result = core.analyze(wav, paths, fps=8)
    art = result.artifacts
    assert art is not None
    assert isinstance(art.flicker_spikes, tuple)
    assert all(isinstance(r, tuple) and len(r) == 2 for r in art.freeze_runs)
    assert isinstance(art.seam_spikes, tuple)


def test_cli_json_includes_artifacts(tmp_path, capsys):
    wav, paths = build_e2e_fixture(tmp_path)
    rc = cli.main(["analyze", "--audio", str(wav),
                   "--frames", *[str(p) for p in paths],
                   "--fps", "8", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert set(data["artifacts"]) == {"flicker_spikes", "freeze_runs",
                                      "seam_spikes"}


def test_cli_analyze_text_reports_detector_counts(tmp_path, capsys):
    wav, paths = build_e2e_fixture(tmp_path)
    rc = cli.main(["analyze", "--audio", str(wav),
                   "--frames", *[str(p) for p in paths], "--fps", "8"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "flicker=" in out and "freeze_runs=" in out and "seam=" in out


def test_filmstrip_html_annotates_detector_events():
    w, h = 32, 24
    a = bytes(blank_frame(w, h))
    noisy = bytes(blank_frame(w, h, bg=(90, 90, 90)))
    frames = ([core.Frame(w, h, a), core.Frame(w, h, a)]
              + [core.Frame(w, h, noisy) for _ in range(12)])
    result = _manual_result(n=14)[0]
    html = filmstrip.filmstrip_html(result, frames)
    assert "badge flicker" in html   # frame 2 = outlier whole-frame change
    assert "badge freeze" in html    # frames 0-1 identical
    assert "badge seam" in html      # mouth-region motion outlier
    assert "http" not in html        # still zero CDN
    assert "Flicker spikes" in html and "Freeze runs" in html


# --------------------------------------------------------------------------
# filmstrip filter toolbar + lag-aligned compare panel (w707)
# --------------------------------------------------------------------------

def test_filmstrip_html_filter_toolbar_zero_cdn():
    result, frames = _manual_result()
    html = filmstrip.filmstrip_html(result, frames)
    for f in ("all", "lag", "flicker", "freeze", "seam"):
        assert "data-filter=\"%s\"" % f in html
    assert "<script>" in html and "aria-pressed" in html
    assert "http" not in html  # toolbar + inline script still zero CDN
    assert 'body.f-lag figure:not([data-lag="1"])' in html
    assert 'body.f-flicker figure:not([data-flicker="1"])' in html


def test_filmstrip_figure_data_attributes_and_lag_alignment():
    result, frames = _manual_result(n=6, lag=2)
    html = filmstrip.filmstrip_html(result, frames)
    # per-frame energy/motion grow with the index (always > 0), so a frame is
    # lag-aligned iff a mouth frame exists lag frames back: indices 2..5 hit
    assert html.count('data-lag="1"><img') == 4
    assert html.count('data-lag="0"><img') == 2
    assert html.count('<figure data-flicker=') == 6
    assert html.count('<figure data-flicker="1"') == 0  # no artifacts attached


def test_filmstrip_compare_panel_is_lag_shifted():
    result, frames = _manual_result(n=6, lag=2)
    html = filmstrip.filmstrip_html(result, frames)
    assert '<section class="compare"' in html
    assert html.count('class="cmp-cell audio"') == 6
    assert html.count('class="cmp-cell mouth"') == 4  # columns i >= lag
    assert html.count('class="cmp-cell gap"') == 2    # i < lag: no mouth frame
    # bottom row shows mouth motion shifted by the best lag; titles carry the
    # provenance of each aligned pair
    assert 'title="mouth of frame 0 aligned to audio frame 2' in html
    assert 'title="mouth of frame 3 aligned to audio frame 5' in html


def test_filmstrip_compare_panel_handles_negative_lag():
    result, frames = _manual_result(n=6, lag=-1)
    html = filmstrip.filmstrip_html(result, frames)
    # lag -1: column i shows the mouth of frame i+1; only the last column gaps
    assert html.count('class="cmp-cell gap"') == 1
    assert html.count('class="cmp-cell mouth"') == 5
    assert 'title="mouth of frame 1 aligned to audio frame 0' in html


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
