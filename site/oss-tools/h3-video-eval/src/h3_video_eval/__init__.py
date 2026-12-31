"""h3-video-eval — WAV energy vs mouth-motion lag detection, artifact
detectors, zero-CDN filmstrip."""
from .core import (AnalysisResult, ArtifactResult, Frame, FrameStat,
                   LagResult, SILENCE_EPS, WavData, analyze, best_lag,
                   default_mouth_box, detect_artifacts, energy_envelope,
                   frame_diff, flicker_spikes, freeze_runs, mouth_motion,
                   read_ppm, read_wav, seam_spikes, speech_segments,
                   trim_silence, write_wav)
from .detectors import DETECTORS, frame_freeze, mouth_seam, temporal_flicker
from .filmstrip import annotate_frame, filmstrip_html, png_bytes

__version__ = "0.1.0"

__all__ = [
    "AnalysisResult", "ArtifactResult", "Frame", "FrameStat", "LagResult",
    "SILENCE_EPS", "WavData", "analyze", "best_lag", "default_mouth_box",
    "detect_artifacts", "energy_envelope", "frame_diff", "flicker_spikes",
    "freeze_runs", "mouth_motion", "read_ppm", "read_wav", "seam_spikes",
    "speech_segments", "trim_silence", "write_wav",
    "DETECTORS", "frame_freeze", "mouth_seam", "temporal_flicker",
    "annotate_frame", "filmstrip_html", "png_bytes",
    "__version__",
]
