#!/usr/bin/env python3
"""W224 — emit ``site/h3t-data.js`` for the h3-video-eval threshold explorer.

SCHEMA ``l3-portfolio/h3-threshold-explorer/1``. Pure stdlib + the
``oss-tools/h3-video-eval`` package itself; no network.

Why this exists: ``site/hglt-sim-data.js`` (wave 73) emits the DETECTOR
VERDICTS at the package defaults. A threshold explorer needs the raw
per-frame series instead, because all three detectors are pure functions of
those series and of their thresholds:

    flicker_spikes  = _outlier_spikes(frame_diff(frames), sigma)
    seam_spikes     = _outlier_spikes(mouth_motion(frames, box), sigma)
    freeze_runs     = freeze_runs(frame_diff(frames), freeze_eps)
    best_lag        = best_lag(energy, motion, max_lag)

So this builder emits ``energy``, ``motion``, ``diffs`` (whole-frame change)
and ``mouth`` (mouth-region change) per clip, and the island re-derives all
four results client-side for whatever thresholds the visitor drags to.

Clip synthesis is NOT duplicated: the clip table and frame painter are
imported from ``scripts/build_hglt_timeline_data.py`` by unique importlib
spec, so both islands describe the same five fixture clips.

Laws asserted here (fail-closed, rc 2 on any violation):

  T1  package defaults reproduce: re-running the package's own
      ``flicker_spikes`` / ``seam_spikes`` / ``freeze_runs`` / ``best_lag``
      over the emitted series equals the verdict the package reported when
      it analysed the synthesized clip. The client mirror is therefore
      pinned to the real detectors, not to a hand-written table.
  T2  series length == n_frames for all four series; frame 0 == 0.0 for
      diffs and mouth (package convention).
  T3  sigma monotonicity: for every clip, the spike sets at sigma=6.0 are a
      subset of the sets at sigma=3.0, which are a subset of the sets at
      sigma=1.0 (a stricter threshold can only remove spikes).
  T4  freeze_eps monotonicity: the runs at eps=0.0 are a subset of the runs
      at eps=0.01, which are a subset of the runs at eps=1.0; and at eps=1.0
      the whole clip is one run covering every index 0..n-1 (a run's start
      is ``i-1``, so index 0 is legitimately inside a run). (eps=0.05 does
      NOT cover every frame: a flicker frame's whole-frame change is ~0.667,
      far above it.)
  T5  max_lag bound: |lag| <= max_lag for every max_lag in 0..12, and
      max_lag=0 yields lag 0.

Usage:
    python3 scripts/build_h3t_data.py            # write site/h3t-data.js
    python3 scripts/build_h3t_data.py --check    # rc 1 if on-disk file differs
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "site" / "h3t-data.js"
SCHEMA = "l3-portfolio/h3-threshold-explorer/1"

DEFAULT_SIGMA = 3.0
DEFAULT_FREEZE_EPS = 0.0
DEFAULT_MAX_LAG = 12


class LawError(RuntimeError):
    """A pinned law failed; the emitted data would be wrong."""


def _load_sibling():
    """Import the wave-73 builder by unique spec (no sys.path binding)."""
    path = REPO / "scripts" / "build_hglt_timeline_data.py"
    spec = importlib.util.spec_from_file_location("w224_hglt_builder", path)
    if spec is None or spec.loader is None:
        raise LawError("sibling_builder_missing")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _outlier_spikes(series, sigma):
    """Mirror of core._outlier_spikes (frame 0 excluded from the stats)."""
    vals = list(series)
    if len(vals) < 3:
        return []
    body = vals[1:]
    mu = sum(body) / len(body)
    sd = math.sqrt(sum((v - mu) ** 2 for v in body) / len(body))
    if sd <= 0.0:
        return []
    return [i for i in range(1, len(vals)) if vals[i] > mu + sigma * sd]


def _freeze_runs(diffs, eps):
    """Mirror of core.freeze_runs."""
    n = len(diffs)
    runs = []
    i = 1
    while i < n:
        if diffs[i] <= eps:
            start = i - 1
            end = i
            while end + 1 < n and diffs[end + 1] <= eps:
                end += 1
            runs.append([start, end])
            i = end + 1
        else:
            i += 1
    return runs


def _best_lag(energy, motion, max_lag):
    """Mirror of core.best_lag (ties -> smaller |k|)."""
    n = min(len(energy), len(motion))
    if n < 2:
        return 0, 0.0
    best_k, best_score = 0, 0.0
    for k in range(-max_lag, max_lag + 1):
        lo = max(0, -k)
        hi = min(n, n - k)
        if hi - lo < 2:
            continue
        e = energy[lo:hi]
        m = motion[lo + k:hi + k]
        me = sum(e) / len(e)
        mm = sum(m) / len(m)
        e = [v - me for v in e]
        m = [v - mm for v in m]
        num = sum(a * b for a, b in zip(e, m))
        den = math.sqrt(sum(a * a for a in e) * sum(b * b for b in m))
        s = num / den if den > 0 else 0.0
        if s > best_score or (s == best_score and abs(k) < abs(best_k)):
            best_k, best_score = k, s
    return best_k, best_score


def build() -> dict:
    sib = _load_sibling()
    from h3_video_eval.core import (  # noqa: E402  (path set by sibling)
        analyze,
        default_mouth_box,
        frame_diff,
        mouth_motion,
        read_ppm,
        write_wav,
    )

    clips = []
    with tempfile.TemporaryDirectory(prefix="w224-h3t-") as td:
        tmp = Path(td)
        for cid, label, opts in sib.CLIPS:
            n = 24
            seg = sib.SR // int(sib.FPS)
            energy_set = opts.get("energy", sib.ENERGY)
            samples = []
            for i in range(n):
                amp = 0.6 if i in energy_set else 0.0
                for j in range(seg):
                    samples.append(amp if j % 2 == 0 else -amp)
            wav = tmp / f"{cid}.wav"
            write_wav(wav, samples, sib.SR)
            paths = []
            for i in range(n):
                p = tmp / f"{cid}_{i:03d}.ppm"
                p.write_bytes(
                    b"P6\n%d %d\n255\n" % (sib.W, sib.H) + sib._frame_rgb(i, opts)
                )
                paths.append(p)

            res = analyze(wav, paths, fps=sib.FPS, max_lag=sib.MAX_LAG)
            frames = [read_ppm(p) for p in paths]
            box = res.mouth_box
            if box[2] <= box[0] or box[3] <= box[1]:
                box = default_mouth_box(frames[0].width, frames[0].height)
            diffs = frame_diff(frames)
            mouth = mouth_motion(frames, box)
            energy = [s.energy for s in res.per_frame]
            motion = [s.motion for s in res.per_frame]

            # T2 — series shape.
            for name, series in (
                ("energy", energy),
                ("motion", motion),
                ("diffs", diffs),
                ("mouth", mouth),
            ):
                if len(series) != res.n_frames:
                    raise LawError(f"T2_length:{cid}:{name}")
            if diffs[0] != 0.0 or mouth[0] != 0.0:
                raise LawError(f"T2_frame0:{cid}")

            # T1 — the client mirror must reproduce the package verdict.
            if _outlier_spikes(diffs, DEFAULT_SIGMA) != list(res.artifacts.flicker_spikes):
                raise LawError(f"T1_flicker:{cid}")
            if _outlier_spikes(mouth, DEFAULT_SIGMA) != list(res.artifacts.seam_spikes):
                raise LawError(f"T1_seam:{cid}")
            if _freeze_runs(diffs, DEFAULT_FREEZE_EPS) != [
                list(r) for r in res.artifacts.freeze_runs
            ]:
                raise LawError(f"T1_freeze:{cid}")
            lag, score = _best_lag(energy, motion, DEFAULT_MAX_LAG)
            if lag != res.lag.lag_frames or abs(score - res.lag.score) > 1e-12:
                raise LawError(f"T1_lag:{cid}")

            # T3 — a stricter sigma can only remove spikes.
            for series in (diffs, mouth):
                s6 = set(_outlier_spikes(series, 6.0))
                s3 = set(_outlier_spikes(series, DEFAULT_SIGMA))
                s1 = set(_outlier_spikes(series, 1.0))
                if not (s6 <= s3 <= s1):
                    raise LawError(f"T3_sigma_monotonic:{cid}")

            # T4 — a looser freeze_eps can only grow the frozen set.
            def _frozen(eps):
                return {i for a, b in _freeze_runs(diffs, eps) for i in range(a, b + 1)}

            f0, f1, f2 = _frozen(0.0), _frozen(0.01), _frozen(1.0)
            if not f0 <= f1 <= f2:
                raise LawError(f"T4_freeze_monotonic:{cid}")
            if f2 != set(range(0, n)):
                raise LawError(f"T4_freeze_cover:{cid}")

            # T5 — lag stays inside the search window.
            for max_lag in range(0, DEFAULT_MAX_LAG + 1):
                k, _ = _best_lag(energy, motion, max_lag)
                if abs(k) > max_lag:
                    raise LawError(f"T5_lag_bound:{cid}:{max_lag}")
            if _best_lag(energy, motion, 0)[0] != 0:
                raise LawError(f"T5_lag_zero:{cid}")

            clips.append(
                {
                    "id": cid,
                    "label": label,
                    "fps": res.fps,
                    "n_frames": res.n_frames,
                    "mouth_box": list(box),
                    "energy": energy,
                    "motion": motion,
                    "diffs": diffs,
                    "mouth": mouth,
                    "package_defaults": {
                        "flicker": list(res.artifacts.flicker_spikes),
                        "seam": list(res.artifacts.seam_spikes),
                        "freeze": [list(r) for r in res.artifacts.freeze_runs],
                        "lag_frames": res.lag.lag_frames,
                        "lag_seconds": res.lag_seconds,
                        "score": res.lag.score,
                    },
                }
            )

    return {
        "schema": SCHEMA,
        "package": "l3-portfolio/oss-tools/h3-video-eval (stdlib-only MIT)",
        "source": "scripts/build_hglt_timeline_data.py clip table + package detectors",
        "detectors": {
            "temporal_flicker": "outlier spikes over whole-frame change (diffs)",
            "mouth_seam": "outlier spikes over mouth-region change (mouth)",
            "frame_freeze": "runs of diffs[i] <= freeze_eps for i >= 1",
            "lip_sync_lag": "argmax normalized xcorr of motion vs energy within +/- max_lag",
        },
        "defaults": {
            "sigma": DEFAULT_SIGMA,
            "freeze_eps": DEFAULT_FREEZE_EPS,
            "max_lag": DEFAULT_MAX_LAG,
        },
        "clips": clips,
    }


def render(data: dict) -> str:
    body = json.dumps(data, indent=1, ensure_ascii=False)
    return (
        "/* GENERATED by scripts/build_h3t_data.py — do not hand-edit. */\n"
        "window.__H3T__ = " + body + ";\n"
    )


def main(argv: list[str]) -> int:
    try:
        data = build()
    except (LawError, json.JSONDecodeError, KeyError, AttributeError) as exc:
        print(f"BLOCK {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    text = render(data)
    if "--check" in argv:
        if not OUT.is_file():
            print(f"BLOCK out_missing: {OUT}", file=sys.stderr)
            return 1
        if OUT.read_text(encoding="utf-8") != text:
            print(f"BLOCK out_stale: {OUT}", file=sys.stderr)
            return 1
        print(f"OK {OUT.relative_to(REPO)} up to date")
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(
        f"wrote {OUT.relative_to(REPO)}: clips={len(data['clips'])} "
        f"frames={sum(c['n_frames'] for c in data['clips'])} "
        f"bytes={len(text)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
