"""Wave 73 pins — Frame-Glitch & Lip-Sync Timeline Explorer (hglt).

Laws pinned (re-derived from the package + the committed island, never memory):

  P1  builder: --check rc 0 and a re-run is byte-idempotent.
  P2  island == sources: committed hglt-sim-data.js parses and equals
      scripts/build_hglt_timeline_data.build() exactly.
  P3  series laws: energy/motion length == n_frames for every clip.
  P4  xcorr law: mirroring core.best_lag in the test reproduces each clip's
      lag_frames and score exactly.
  P5  artifact laws: every flicker/seam index in range; freeze runs are
      contiguous, ordered and non-overlapping.
  P6  clip laws: canonical demo lag == 2 with energy hotset {3,4,5,10,11,12,13};
      mutations land: lag-zero lag 0; freeze-stall contains [14, 15];
      flicker-burst contains 18; seam-jump contains 20.
  P7  detector parity: island detectors tuple == package DETECTORS names.
  P8  page wiring + namespace: hglt.css/hglt.js/hglt-sim-data.js linked,
      #g-hglt section with #hglt-root; every selector in hglt.css is .hglt-*;
      island js/css load no remote asset.
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
PAGE = SITE / "oss-tools-hub.html"
BUILDER = REPO / "scripts" / "build_hglt_timeline_data.py"
PKG_SRC = REPO.parent / "oss-tools" / "h3-video-eval" / "src"


def _load_builder():
    spec = importlib.util.spec_from_file_location("hglt_builder", BUILDER)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _island() -> dict:
    src = (SITE / "hglt-sim-data.js").read_text(encoding="utf-8")
    body = re.sub(r"^window\.__HGLT_SIM__=", "", src, flags=re.S).rstrip().rstrip(";")
    return json.loads(body)


def _zero_mean(seq):
    mu = sum(seq) / len(seq)
    return [v - mu for v in seq]


def _best_lag(energy, motion, max_lag):
    n = min(len(energy), len(motion))
    best_k, best_score = 0, 0.0
    for k in range(-max_lag, max_lag + 1):
        lo, hi = max(0, -k), min(n, n - k)
        if hi - lo < 2:
            s = 0.0
        else:
            e = _zero_mean(energy[lo:hi])
            m = _zero_mean(motion[lo + k:hi + k])
            num = sum(a * b for a, b in zip(e, m))
            den = math.sqrt(sum(a * a for a in e) * sum(b * b for b in m))
            s = num / den if den > 0 else 0.0
        if s > best_score or (s == best_score and abs(k) < abs(best_k)):
            best_k, best_score = k, s
    return best_k, best_score


def test_p1_builder_check_and_idempotent():
    rc = subprocess.run([sys.executable, str(BUILDER), "--check"],
                        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stderr
    before = (SITE / "hglt-sim-data.js").read_bytes()
    subprocess.run([sys.executable, str(BUILDER)], capture_output=True, check=True)
    assert (SITE / "hglt-sim-data.js").read_bytes() == before


def test_p2_island_equals_builder():
    island = _island()
    assert island == _load_builder().build()


def test_p3_series_lengths():
    for c in _island()["clips"]:
        assert len(c["energy"]) == len(c["motion"]) == c["n_frames"]


def test_p4_xcorr_law():
    island = _island()
    for c in island["clips"]:
        k, s = _best_lag(c["energy"], c["motion"], island["max_lag"])
        assert (k, round(s, 6)) == (c["lag_frames"], round(c["score"], 6)), c["id"]


def test_p5_artifact_laws():
    n = None
    for c in _island()["clips"]:
        n = c["n_frames"]
        for idx in list(c["flicker"]) + list(c["seam"]):
            assert 0 <= idx < n
        runs = [tuple(r) for r in c["freeze"]]
        assert all(a <= b for a, b in runs)
        for (a0, b0), (a1, _b1) in zip(runs, runs[1:]):
            assert b0 < a1
        for a, b in runs:
            assert 0 <= a <= b < n


def test_p6_clip_laws():
    by = {c["id"]: c for c in _island()["clips"]}
    assert by["canonical-demo"]["lag_frames"] == 2
    hot = {i for i, v in enumerate(by["canonical-demo"]["energy"]) if v > 0}
    assert hot == {3, 4, 5, 10, 11, 12, 13}
    assert by["lag-zero"]["lag_frames"] == 0
    assert [14, 15] in by["freeze-stall"]["freeze"]
    assert 18 in by["flicker-burst"]["flicker"]
    assert 20 in by["seam-jump"]["seam"]


def test_p7_detector_parity():
    sys.path.insert(0, str(PKG_SRC))
    try:
        from h3_video_eval.detectors import DETECTORS
    finally:
        sys.path.pop(0)
    assert sorted(DETECTORS) == list(_island()["detectors"])


def test_p8_page_wiring_and_namespace():
    page = PAGE.read_text(encoding="utf-8")
    for needle in ('href="hglt.css"', 'src="hglt-sim-data.js"', 'src="hglt.js"',
                   'id="g-hglt"', 'id="hglt-root"'):
        assert needle in page, needle
    css = (SITE / "hglt.css").read_text(encoding="utf-8")
    js = (SITE / "hglt.js").read_text(encoding="utf-8")
    for m in re.finditer(r"^([.#][A-Za-z0-9_.\-#]+[^{]*)\{", css, flags=re.M):
        sel = m.group(1)
        for token in re.findall(r"[.#][A-Za-z0-9_\-]+", sel):
            assert token.lstrip(".#").startswith("hglt"), (sel, token)
    for body in (css, js):
        for needle in ('src="http', 'href="http', 'url(http'):
            assert needle not in body, needle
