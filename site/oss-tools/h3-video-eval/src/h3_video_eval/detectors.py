"""Canonical artifact-detector names, mapped onto detector callables.

:mod:`h3_video_eval.core` implements the three detectors under function
names (``flicker_spikes`` / ``freeze_runs`` / ``seam_spikes``); this module
exposes the same three under the names the README, the filmstrip legend and
the wave docs use, so a caller or tool can enumerate and run every detector
by name without knowing the module layout::

    from h3_video_eval import DETECTORS

    for name, detect in DETECTORS.items():
        hits = detect(frames)          # frames: Sequence[Frame]

Signatures (``frames`` is always a non-empty :class:`~h3_video_eval.Frame`
sequence)::

    temporal_flicker(frames, sigma=3.0)      -> List[int]
    frame_freeze(frames, eps=0.0)            -> List[Tuple[int, int]]
    mouth_seam(frames, box=None, sigma=3.0)  -> List[int]

``mouth_seam`` falls back to :func:`~h3_video_eval.core.default_mouth_box`
when no box is given, matching ``detect_artifacts``.
"""
from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

from .core import (Frame, default_mouth_box, flicker_spikes, frame_diff,
                   freeze_runs, seam_spikes)

__all__ = ["DETECTORS", "frame_freeze", "mouth_seam", "temporal_flicker"]


def temporal_flicker(frames: Sequence[Frame],
                     sigma: float = 3.0) -> List[int]:
    """Whole-frame change outliers (temporal flicker)."""
    return flicker_spikes(frames, sigma)


def frame_freeze(frames: Sequence[Frame],
                 eps: float = 0.0) -> List[Tuple[int, int]]:
    """Inclusive spans of consecutive identical frames (frame freeze)."""
    return freeze_runs(frame_diff(frames), eps)


def mouth_seam(frames: Sequence[Frame],
               box: Optional[Tuple[int, int, int, int]] = None,
               sigma: float = 3.0) -> List[int]:
    """Mouth-region motion outliers (mouth-seam spikes)."""
    if box is None:
        box = default_mouth_box(frames[0].width, frames[0].height)
    return seam_spikes(frames, box, sigma)


#: Canonical detector name -> detector callable, frozen declaration order.
DETECTORS = {
    "temporal_flicker": temporal_flicker,
    "frame_freeze": frame_freeze,
    "mouth_seam": mouth_seam,
}