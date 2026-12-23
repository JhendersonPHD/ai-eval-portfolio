"""WAV energy envelope, mouth-region motion, and mouth-lag detection.

Pure stdlib: :mod:`wave` reads PCM WAV files, frames are P6 PPM bytes, and
alignment is a normalized cross-correlation over integer frame lags
(positive lag = the mouth lags the audio).
"""
from __future__ import annotations

import array
import math
import struct
import sys
import wave
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

__all__ = [
    "WavData", "Frame", "FrameStat", "LagResult", "ArtifactResult",
    "AnalysisResult", "read_wav", "write_wav", "read_ppm", "default_mouth_box",
    "energy_envelope", "mouth_motion", "frame_diff", "best_lag",
    "SILENCE_EPS", "speech_segments", "trim_silence",
    "flicker_spikes", "seam_spikes", "freeze_runs", "detect_artifacts",
    "analyze",
]


@dataclass(frozen=True)
class WavData:
    sample_rate_hz: int
    samples: Tuple[float, ...]  # mono, roughly [-1, 1]


@dataclass(frozen=True)
class Frame:
    width: int
    height: int
    rgb: bytes  # len == width * height * 3


@dataclass(frozen=True)
class FrameStat:
    index: int
    t_seconds: float
    energy: float
    motion: float


@dataclass(frozen=True)
class LagResult:
    lag_frames: int
    score: float
    scores: Tuple[Tuple[int, float], ...]  # (lag, correlation) for every candidate lag


@dataclass(frozen=True)
class ArtifactResult:
    """Temporal artifact detectors over one frame sequence.

    ``flicker_spikes`` / ``seam_spikes`` are frame indices whose whole-frame /
    mouth-region change is an outlier (mean + sigma*std of the series body);
    ``freeze_runs`` are inclusive ``(start, end)`` spans of identical
    consecutive frames.
    """
    flicker_spikes: Tuple[int, ...]
    freeze_runs: Tuple[Tuple[int, int], ...]
    seam_spikes: Tuple[int, ...]


@dataclass(frozen=True)
class AnalysisResult:
    fps: float
    n_frames: int
    lag: LagResult
    per_frame: Tuple[FrameStat, ...]
    mouth_box: Tuple[int, int, int, int] = (0, 0, 0, 0)
    frames: Tuple[Frame, ...] = ()
    artifacts: Optional[ArtifactResult] = None

    @property
    def lag_seconds(self) -> float:
        return self.lag.lag_frames / self.fps


# --------------------------------------------------------------------------
# WAV I/O
# --------------------------------------------------------------------------

def read_wav(path) -> WavData:
    """Read a PCM WAV (8/16/24/32-bit) and mix channels down to mono floats."""
    with wave.open(str(path), "rb") as wf:
        n_channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        sample_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    if sample_width not in (1, 2, 3, 4):
        raise ValueError("unsupported PCM sample width %d" % sample_width)
    values = _decode_pcm(raw, sample_width, n_frames * n_channels)
    if n_channels > 1:
        values = tuple(
            sum(values[i * n_channels:(i + 1) * n_channels]) / n_channels
            for i in range(n_frames)
        )
    return WavData(sample_rate_hz=sample_rate, samples=values)


def write_wav(path, samples, sample_rate_hz: int) -> None:
    """Write a mono 16-bit PCM WAV; ``samples`` are floats in [-1, 1]."""
    packed = struct.pack(
        "<%dh" % len(samples),
        *(int(round(max(-1.0, min(1.0, v)) * 32767)) for v in samples),
    )
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate_hz)
        wf.writeframes(packed)


def _decode_pcm(raw: bytes, sample_width: int, count: int) -> Tuple[float, ...]:
    if sample_width == 1:
        return tuple((b - 128) / 128.0 for b in raw[:count])
    if sample_width == 2:
        buf = array.array("h")
        buf.frombytes(raw[: count * 2])
        if sys.byteorder == "big":
            buf.byteswap()
        return tuple(v / 32768.0 for v in buf)
    if sample_width == 3:
        out = []
        for i in range(count):
            v = raw[i * 3] | (raw[i * 3 + 1] << 8) | (raw[i * 3 + 2] << 16)
            if v & 0x800000:
                v -= 1 << 24
            out.append(v / 838864.0)
        return tuple(out)
    # 4 bytes: float32 when every value is finite and within [-1, 1], else int32.
    floats = struct.unpack("<%df" % count, raw[: count * 4])
    if all(math.isfinite(v) and -1.0 <= v <= 1.0 for v in floats):
        return floats
    ints = array.array("i")
    ints.frombytes(raw[: count * 4])
    if sys.byteorder == "big":
        ints.byteswap()
    return tuple(v / 2147483648.0 for v in ints)


# --------------------------------------------------------------------------
# PPM frames
# --------------------------------------------------------------------------

def read_ppm(path) -> Frame:
    """Read a binary P6 PPM (8-bit) frame."""
    with open(str(path), "rb") as fh:
        data = fh.read()
    tokens: List[bytes] = []
    pos = 0
    size = len(data)
    ws = (b" ", b"\t", b"\n", b"\r")
    while len(tokens) < 4 and pos < size:
        ch = data[pos:pos + 1]
        if ch in ws:
            pos += 1
            continue
        if ch == b"#":
            while pos < size and data[pos:pos + 1] not in (b"\n", b"\r"):
                pos += 1
            continue
        start = pos
        while pos < size and data[pos:pos + 1] not in ws + (b"#",):
            pos += 1
        tokens.append(data[start:pos])
    if len(tokens) != 4 or tokens[0] != b"P6":
        raise ValueError("%s: not a P6 PPM" % path)
    width = int(tokens[1])
    height = int(tokens[2])
    if int(tokens[3]) != 255:
        raise ValueError("%s: only 8-bit PPM (maxval 255) supported" % path)
    if pos < size and data[pos:pos + 1] in ws:
        pos += 1  # the single whitespace byte terminating the header
    want = width * height * 3
    rgb = data[pos:pos + want]
    if len(rgb) < want:
        raise ValueError("%s: truncated pixel data" % path)
    return Frame(width=width, height=height, rgb=rgb)


def default_mouth_box(width: int, height: int) -> Tuple[int, int, int, int]:
    """Lower-centre heuristic mouth box ``(x0, y0, x1, y1)``, half-open."""
    return (int(0.30 * width), int(0.50 * height),
            int(0.70 * width), int(0.80 * height))


# --------------------------------------------------------------------------
# series + lag
# --------------------------------------------------------------------------

def energy_envelope(samples, sample_rate_hz: int, n_frames: int,
                    fps: float) -> List[float]:
    """Per-video-frame RMS energy; audio is segmented contiguously and
    zero-padded when shorter than the frame sequence."""
    if n_frames <= 0:
        raise ValueError("n_frames must be positive")
    if fps <= 0:
        raise ValueError("fps must be positive")
    seg = sample_rate_hz / fps
    out: List[float] = []
    for i in range(n_frames):
        chunk = samples[int(round(i * seg)):int(round((i + 1) * seg))]
        if not chunk:
            out.append(0.0)
            continue
        out.append(math.sqrt(sum(v * v for v in chunk) / len(chunk)))
    return out


def mouth_motion(frames: Sequence[Frame],
                 box: Tuple[int, int, int, int]) -> List[float]:
    """Per-frame mean absolute pixel change (0..1) inside ``box``; frame 0 = 0."""
    return _region_motion(frames, box)


def frame_diff(frames: Sequence[Frame]) -> List[float]:
    """Per-frame mean absolute change over the WHOLE frame (0..1); frame 0 = 0.

    The temporal-flicker signal: a spike is a sudden global pixel change.
    """
    if not frames:
        raise ValueError("no frames given")
    dims = {(f.width, f.height) for f in frames}
    if len(dims) != 1:
        raise ValueError("all frames must share dimensions")
    w, h = frames[0].width, frames[0].height
    return _region_motion(frames, (0, 0, w, h))


def _region_motion(frames: Sequence[Frame],
                   box: Tuple[int, int, int, int]) -> List[float]:
    if not frames:
        raise ValueError("no frames given")
    dims = {(f.width, f.height) for f in frames}
    if len(dims) != 1:
        raise ValueError("all frames must share dimensions")
    w, h = frames[0].width, frames[0].height
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(w, x1), min(h, y1)
    if x1 <= x0 or y1 <= y0:
        raise ValueError("mouth box is empty")
    idx = [(y * w + x) * 3 + c
           for y in range(y0, y1) for x in range(x0, x1) for c in range(3)]
    out: List[float] = [0.0]
    for prev, cur in zip(frames, frames[1:]):
        pb, cb = prev.rgb, cur.rgb
        total = 0
        for i in idx:
            d = cb[i] - pb[i]
            total += d if d >= 0 else -d
        out.append(total / (len(idx) * 255.0))
    return out


def _zero_mean(seq: Sequence[float]) -> List[float]:
    mu = sum(seq) / len(seq)
    return [v - mu for v in seq]


def best_lag(energy, motion, max_lag: int = 12) -> LagResult:
    """Integer frame shift maximizing the normalized cross-correlation.

    Candidate ``k`` aligns ``motion[i + k]`` with ``energy[i]``; positive
    ``k`` means the mouth lags the audio. Ties resolve to the smaller
    ``|k|``; a zero-variance series scores 0.
    """
    if max_lag < 0:
        raise ValueError("max_lag must be non-negative")
    n = min(len(energy), len(motion))
    if n < 2:
        return LagResult(lag_frames=0, score=0.0, scores=())
    scores: List[Tuple[int, float]] = []
    for k in range(-max_lag, max_lag + 1):
        lo = max(0, -k)
        hi = min(n, n - k)
        if hi - lo < 2:
            scores.append((k, 0.0))
            continue
        e = _zero_mean(energy[lo:hi])
        m = _zero_mean(motion[lo + k:hi + k])
        num = sum(a * b for a, b in zip(e, m))
        den = math.sqrt(sum(a * a for a in e) * sum(b * b for b in m))
        scores.append((k, num / den if den > 0 else 0.0))
    best_k, best_score = max(scores, key=lambda t: (t[1], -abs(t[0])))
    return LagResult(lag_frames=best_k, score=best_score, scores=tuple(scores))


# --------------------------------------------------------------------------
# silence segments + trim (wave 750)
# --------------------------------------------------------------------------

SILENCE_EPS = 0.01  # |sample| threshold; below this counts as silence


def speech_segments(samples: Sequence[float],
                    eps: float = SILENCE_EPS) -> List[Tuple[int, int]]:
    """Contiguous ``[start, end)`` sample-index spans where ``|v| >= eps``.

    Half-open spans (the sample at ``end`` is the first non-speech sample);
    NO gap merging — every silence run splits the spans, so one utterance
    interrupted by a breath pause yields two spans. ``eps < 0`` raises
    ``ValueError``; empty input yields ``[]``.
    """
    if eps < 0:
        raise ValueError("eps must be non-negative")
    spans: List[Tuple[int, int]] = []
    start: Optional[int] = None
    for i, v in enumerate(samples):
        if abs(v) >= eps:
            if start is None:
                start = i
        elif start is not None:
            spans.append((start, i))
            start = None
    if start is not None:
        spans.append((start, len(samples)))
    return spans


def trim_silence(samples: Sequence[float],
                 eps: float = SILENCE_EPS
                 ) -> Tuple[Tuple[float, ...], int, int]:
    """Strip lead + trail silence: ``(trimmed, lead_n, trail_n)`` in SAMPLES.

    ``trimmed`` is ``samples[first_spoken:last_spoken_end]``; internal gaps
    are kept verbatim. All-silence input yields ``((), len(samples), 0)``;
    all-speech yields ``(tuple(samples), 0, 0)``.
    """
    spans = speech_segments(samples, eps)
    if not spans:
        return (), len(samples), 0
    trimmed = tuple(samples[spans[0][0]:spans[-1][1]])
    return trimmed, spans[0][0], len(samples) - spans[-1][1]


# --------------------------------------------------------------------------
# artifact detectors (temporal flicker / frame freeze / mouth-seam spikes)
# --------------------------------------------------------------------------

def _outlier_spikes(series: Sequence[float], sigma: float) -> List[int]:
    """Indices i >= 1 whose value exceeds mean + sigma * std of the series
    body (frame 0 is a 0.0 convention and is excluded from the stats).
    A zero-variance body produces no spikes."""
    vals = list(series)
    if len(vals) < 3:
        return []
    body = vals[1:]
    mu = sum(body) / len(body)
    sd = math.sqrt(sum((v - mu) ** 2 for v in body) / len(body))
    if sd <= 0.0:
        return []
    return [i for i in range(1, len(vals)) if vals[i] > mu + sigma * sd]


def flicker_spikes(frames: Sequence[Frame], sigma: float = 3.0) -> List[int]:
    """Temporal-flicker spikes: frame indices whose WHOLE-frame change is an
    outlier (mean + sigma*std of the diff-series body)."""
    return _outlier_spikes(frame_diff(frames), sigma)


def seam_spikes(frames: Sequence[Frame],
                box: Tuple[int, int, int, int],
                sigma: float = 3.0) -> List[int]:
    """Mouth-seam spikes: frame indices whose mouth-region motion is an
    outlier (mean + sigma*std of the motion-series body)."""
    return _outlier_spikes(mouth_motion(frames, box), sigma)


def freeze_runs(diffs: Sequence[float],
                eps: float = 0.0) -> List[Tuple[int, int]]:
    """Inclusive ``(start, end)`` spans of consecutive identical frames.

    ``diffs[0] == 0.0`` is a convention (no predecessor) and never starts a
    run; each maximal chain of ``diffs[i] <= eps`` with ``i >= 1`` yields the
    run frames ``start..end``.
    """
    n = len(diffs)
    runs: List[Tuple[int, int]] = []
    i = 1
    while i < n:
        if diffs[i] <= eps:
            start = i - 1
            end = i
            while end + 1 < n and diffs[end + 1] <= eps:
                end += 1
            runs.append((start, end))
            i = end + 1
        else:
            i += 1
    return runs


def detect_artifacts(frames: Sequence[Frame],
                     mouth_box: Optional[Tuple[int, int, int, int]] = None,
                     sigma: float = 3.0,
                     freeze_eps: float = 0.0) -> ArtifactResult:
    """Run all three artifact detectors over one frame sequence."""
    if not frames:
        raise ValueError("no frames given")
    box = (mouth_box if mouth_box is not None
           else default_mouth_box(frames[0].width, frames[0].height))
    if box[2] <= box[0] or box[3] <= box[1]:
        box = default_mouth_box(frames[0].width, frames[0].height)
    diffs = frame_diff(frames)
    return ArtifactResult(
        flicker_spikes=tuple(_outlier_spikes(diffs, sigma)),
        freeze_runs=tuple(freeze_runs(diffs, freeze_eps)),
        seam_spikes=tuple(_outlier_spikes(mouth_motion(frames, box), sigma)),
    )


def analyze(wav_path, frame_paths, fps: float,
            mouth_box: Optional[Tuple[int, int, int, int]] = None,
            max_lag: int = 12) -> AnalysisResult:
    """Full pipeline: WAV + PPM frames -> per-frame stats, best mouth lag,
    and the temporal-flicker / frame-freeze / mouth-seam artifact detectors."""
    wav = read_wav(wav_path)
    frames = [read_ppm(p) for p in frame_paths]
    if not frames:
        raise ValueError("no frames given")
    box = (mouth_box if mouth_box is not None
           else default_mouth_box(frames[0].width, frames[0].height))
    energy = energy_envelope(wav.samples, wav.sample_rate_hz, len(frames), fps)
    motion = mouth_motion(frames, box)
    lag = best_lag(energy, motion, max_lag)
    artifacts = detect_artifacts(frames, box)
    per_frame = tuple(
        FrameStat(index=i, t_seconds=i / fps, energy=energy[i], motion=motion[i])
        for i in range(len(frames))
    )
    return AnalysisResult(fps=float(fps), n_frames=len(frames), lag=lag,
                          per_frame=per_frame, mouth_box=box,
                          frames=tuple(frames), artifacts=artifacts)
