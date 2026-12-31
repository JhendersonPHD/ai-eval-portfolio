"""Wave 73 — build the Frame-Glitch & Lip-Sync Timeline island for the OSS hub.

Data source: ``l3-portfolio/oss-tools/h3-video-eval`` (stdlib-only MIT
package). The builder SYNTHESSES five deterministic clip variants with the
package's own primitives (``write_wav`` / ``read_ppm`` / ``analyze`` /
``DETECTORS``) so every number on the page comes from the real detectors,
not from hand-typed tables:

  canonical-demo  the package demo clip verbatim (energy {3,4,5,10,11,12,13},
                  mouth lag 2 frames @ 8 fps).
  lag-zero        mouth in phase with audio -> measured lag 0.
  freeze-stall    canonical + one duplicated frame -> a frame-freeze run.
  flicker-burst   canonical + one inverted-background frame -> flicker spike.
  seam-jump       canonical + one oversized mouth blob -> mouth-seam spike.

Laws asserted (and re-pinned by test_wave73_hglt_timeline_pins.py):

  L1  per-frame series length == n_frames and t_seconds == i / fps.
  L2  lag law: best_lag(energy, motion) recomputed from the emitted series
      equals the reported lag_frames (ties -> smaller |lag|).
  L3  artifact law: flicker/seam indices inside [0, n); freeze runs sorted,
      contiguous, non-overlapping, inside range.
  L4  canonical clip: lag_frames == 2 and energy > 0 exactly on the demo
      energy set.
  L5  mutation law: lag-zero lag == 0; freeze clip contains run (14, 15);
      flicker clip spikes contain 18; seam clip spikes contain 20.

Emits ``site/hglt-sim-data.js`` (``window.__HGLT_SIM__``, sort_keys,
indent=1, ensure_ascii). ``--check`` re-emits and compares bytes.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PKG_SRC = REPO.parent / "oss-tools" / "h3-video-eval" / "src"
OUT = REPO / "site" / "hglt-sim-data.js"

FPS = 8.0
SR = 8000
W, H = 64, 48
MAX_LAG = 12
ENERGY = {3, 4, 5, 10, 11, 12, 13}
DEMO_LAG = 2

PROVENANCE = [
    {"url": "https://github.com/bbc/waveform-data.js/",
     "why": "zero-CDN waveform rendering reference (bbc waveform-data.js)"},
    {"url": "https://en.wikipedia.org/wiki/Lip_sync",
     "why": "lip-sync offset vocabulary (lag/lead) used by the readouts"},
    {"url": "https://www.mathworks.com/help/matlab/ref/xcorr.html",
     "why": "xcorr lag sign depends on the definition; core.py defines it: positive k = mouth lags audio"},
]

sys.path.insert(0, str(PKG_SRC))
from h3_video_eval import DETECTORS  # noqa: E402
from h3_video_eval.core import analyze, default_mouth_box, write_wav  # noqa: E402

CLIPS = [
    ("canonical-demo", "Canonical demo clip (package default)", {}),
    ("lag-zero", "Lag-zero: mouth in phase with audio", {"phase": 0}),
    ("freeze-stall", "Freeze stall: one duplicated frame", {"freeze_at": 14}),
    ("flicker-burst", "Flicker burst: inverted background frame", {"flicker_at": 18}),
    ("seam-jump", "Seam jump: sustained mouth blob with a size jump (silent audio)", {"seam_at": 20, "seam_sustain": [19, 21], "energy": frozenset(), "blob_energy": frozenset()}),
]


def _mouth_box_for(w: int, h: int) -> tuple:
    return default_mouth_box(w, h)


def _frame_rgb(i: int, opts: dict) -> bytes:
    """Package demo frame + per-clip mutation (same primitives as cli.py)."""
    bg = (30, 30, 30)
    if opts.get("flicker_at") == i:
        bg = (200, 200, 200)
    rgb = bytearray(bg * (W * H))
    phase = opts.get("phase", DEMO_LAG)
    sus = opts.get("seam_sustain")
    if (i - phase) in opts.get("blob_energy", ENERGY) or (sus and sus[0] <= i <= sus[1]):
        bx0, by0, bx1, by1 = _mouth_box_for(W, H)
        if sus and sus[0] <= i <= sus[1]:
            dy = 0
            if i == opts.get("seam_at"):
                x0, y0, x1, y1 = bx0, by0, bx1, by1
            else:
                x0, y0, x1, y1 = bx0 + 8, by0 + 5, bx1 - 8, by1 - 5
        else:
            dy = 2 if i % 2 else 0
            if opts.get("freeze_at") is not None and i == opts["freeze_at"] + 1:
                dy = 2 if opts["freeze_at"] % 2 else 0
            x0, y0 = bx0 + 2, by0 + 2 + dy
            x1, y1 = bx1 - 2, by1 - 4 + dy
        for y in range(y0, y1):
            for x in range(x0, x1):
                k = (y * W + x) * 3
                rgb[k:k + 3] = (235, 235, 235)
    return bytes(rgb)


def _build_clip(cid: str, label: str, opts: dict, tmp: Path) -> dict:
    n = 24
    seg = SR // int(FPS)
    samples = []
    energy_set = opts.get("energy", ENERGY)
    for i in range(n):
        amp = 0.6 if i in energy_set else 0.0
        for j in range(seg):
            samples.append(amp if j % 2 == 0 else -amp)
    wav = tmp / (cid + ".wav")
    write_wav(wav, samples, SR)
    paths = []
    for i in range(n):
        p = tmp / ("%s_%03d.ppm" % (cid, i))
        p.write_bytes(b"P6\n%d %d\n255\n" % (W, H) + _frame_rgb(i, opts))
        paths.append(p)
    res = analyze(wav, paths, fps=FPS, max_lag=MAX_LAG)
    art = res.artifacts
    return {
        "id": cid,
        "label": label,
        "fps": res.fps,
        "n_frames": res.n_frames,
        "lag_frames": res.lag.lag_frames,
        "lag_seconds": res.lag_seconds,
        "score": round(res.lag.score, 6),
        "mouth_box": list(res.mouth_box),
        "energy": [round(s.energy, 6) for s in res.per_frame],
        "motion": [round(s.motion, 6) for s in res.per_frame],
        "flicker": list(art.flicker_spikes),
        "freeze": [list(r) for r in art.freeze_runs],
        "seam": list(art.seam_spikes),
    }


def _xcorr_lag(energy, motion, max_lag: int):
    """Mirror of core.best_lag over the EMITTED series (pin law L2)."""
    n = min(len(energy), len(motion))

    def zm(s):
        mu = sum(s) / len(s)
        return [v - mu for v in s]

    best_k, best_s = 0, -2.0
    for k in range(-max_lag, max_lag + 1):
        lo, hi = max(0, -k), min(n, n - k)
        if hi - lo < 2:
            sc = 0.0
        else:
            e, m = zm(energy[lo:hi]), zm(motion[lo + k:hi + k])
            den = math.sqrt(sum(a * a for a in e) * sum(b * b for b in m))
            sc = sum(a * b for a, b in zip(e, m)) / den if den > 0 else 0.0
        if (sc, -abs(k)) > (best_s, -abs(best_k)):
            best_k, best_s = k, sc
    return best_k


def check_laws(island: dict) -> None:
    for c in island["clips"]:
        n = c["n_frames"]
        assert len(c["energy"]) == n and len(c["motion"]) == n, c["id"]
        assert abs(c["lag_seconds"] - c["lag_frames"] / c["fps"]) < 1e-9, c["id"]
        assert _xcorr_lag(c["energy"], c["motion"], MAX_LAG) == c["lag_frames"], c["id"]
        for i in c["flicker"] + c["seam"]:
            assert 0 <= i < n, (c["id"], i)
        prev_end = -1
        for a, b in c["freeze"]:
            assert 0 <= a <= b < n and a > prev_end, (c["id"], a, b)
            prev_end = b
    by = {c["id"]: c for c in island["clips"]}
    canon = by["canonical-demo"]
    assert canon["lag_frames"] == DEMO_LAG
    hot = {i for i, e in enumerate(canon["energy"]) if e > 0}
    assert hot == ENERGY, hot
    assert by["lag-zero"]["lag_frames"] == 0
    assert [14, 15] in by["freeze-stall"]["freeze"]
    assert 18 in by["flicker-burst"]["flicker"]
    assert 20 in by["seam-jump"]["seam"]
    assert set(DETECTORS) == {"temporal_flicker", "frame_freeze", "mouth_seam"}


def build() -> dict:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        clips = [_build_clip(cid, label, opts, tmp) for cid, label, opts in CLIPS]
    island = {
        "schema": "mm2.hglt_timeline/1",
        "fps": FPS,
        "max_lag": MAX_LAG,
        "clips": clips,
        "detectors": sorted(DETECTORS),
        "package": "l3-portfolio/oss-tools/h3-video-eval (stdlib-only MIT)",
        "provenance": PROVENANCE,
    }
    check_laws(island)
    return island


def emit(island: dict) -> str:
    body = json.dumps(island, sort_keys=True, indent=1, ensure_ascii=True)
    return "window.__HGLT_SIM__=" + body + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = emit(build())
    if a.check:
        ok = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("hglt-sim-data --check: %s (%d B)" % ("OK" if ok else "DRIFT", len(text)))
        return 0 if ok else 1
    OUT.write_text(text, encoding="utf-8")
    print("wrote %s (%d B, %d clips)" % (OUT.name, len(text), len(build()["clips"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
