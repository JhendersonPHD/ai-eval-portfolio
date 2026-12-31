#!/usr/bin/env python3
"""Pinned verification for the Directive A intro-showcase rebuild (wave 135).

Runs against the BUILT artifact; ``scripts/rebuild_intro_showcase_video.py``
must have been run at least once. Checks: container/codec/size/duration/
faststart, audio byte-identity (``-c:a copy`` proof), Jonathon-presence intro
frames vs the archived original, the timing law (pure functions), refreshed
posters, archive md5, and the ``site/index.html`` VideoObject + data-intro-meta
wiring.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebuild_intro_showcase_video as rb  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
SITE = REPO / "site"
VIDEO = SITE / "media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4"
ARCHIVE = REPO / "media/archive/PORTFOLIO-INTRO-VIDEO-2026-12-10.orig.mp4"
POSTER_WEBP = SITE / "media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp"
POSTER_JPG = SITE / "media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg"
INDEX = SITE / "index.html"


def _run(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def _probe(path: Path) -> dict:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", str(path)],
        check=True, capture_output=True, text=True)
    return json.loads(proc.stdout)


def _extract_frame(video: Path, ts: float, out: Path) -> Path:
    _run("-ss", str(ts), "-i", str(video), "-frames:v", "1", str(out))
    return out


def _mean_abs_diff(a: Path, b: Path) -> float:
    import numpy as np
    ia = Image.open(a).convert("RGB")
    ib = Image.open(b).convert("RGB")
    assert ia.size == ib.size
    da = np.frombuffer(ia.tobytes(), dtype=np.uint8).astype(np.int16)
    db = np.frombuffer(ib.tobytes(), dtype=np.uint8).astype(np.int16)
    return float(np.abs(da - db).mean())


def test_video_container_pinned():
    assert VIDEO.exists(), "run scripts/rebuild_intro_showcase_video.py first"
    probe = _probe(VIDEO)
    streams = probe["streams"]
    v = next(s for s in streams if s["codec_type"] == "video")
    a = next((s for s in streams if s["codec_type"] == "audio"), None)
    assert v["width"] == 1920 and v["height"] == 1080
    assert v["codec_name"] == "h264"
    assert v["pix_fmt"] == "yuv420p"
    assert v["avg_frame_rate"] == "24/1"
    assert a is not None and a["codec_name"] == "aac"
    assert int(a["sample_rate"]) == 48000
    dur = float(probe["format"]["duration"])
    assert dur >= 85.0
    assert abs(dur - float(a["duration"])) <= 2.0
    size = VIDEO.stat().st_size
    assert size <= 12 * 1024 * 1024, f"video {size} B exceeds the 12 MiB cap"
    assert rb.moov_before_mdat(VIDEO), "+faststart: moov must precede mdat"


def test_archive_untouched_md5():
    assert ARCHIVE.exists(), "archived original missing (never delete it)"
    assert rb.md5_of(ARCHIVE) == rb.ORIG_MD5


def test_audio_stream_byte_identical(tmp_path):
    """-c:a copy proof: rebuilt AAC packets are byte-identical to the original."""
    new_aac = tmp_path / "new.aac"
    orig_aac = tmp_path / "orig.aac"
    _run("-i", str(VIDEO), "-map", "0:a", "-c", "copy", str(new_aac))
    _run("-i", str(ARCHIVE), "-map", "0:a", "-c", "copy", str(orig_aac))
    assert rb.md5_of(new_aac) == rb.md5_of(orig_aac)


def test_intro_jonathon_frames_preserved(tmp_path):
    """t=3.0s is inside the verbatim intro: rebuilt must match the original."""
    a = _extract_frame(VIDEO, 3.0, tmp_path / "new-3.png")
    b = _extract_frame(ARCHIVE, 3.0, tmp_path / "orig-3.png")
    assert _mean_abs_diff(a, b) <= 10.0


def test_no_talking_head_after_intro(tmp_path):
    """t=50s is Chapter 3 (hero metrics): must differ from the talking head."""
    a = _extract_frame(VIDEO, 50.0, tmp_path / "new-50.png")
    b = _extract_frame(ARCHIVE, 50.0, tmp_path / "orig-50.png")
    assert _mean_abs_diff(a, b) > 20.0


def test_posters_refreshed():
    for p in (POSTER_WEBP, POSTER_JPG):
        assert p.exists(), f"missing {p}"
        im = Image.open(p)
        assert im.size == (1920, 1080), f"{p} is {im.size}"


def test_timing_law():
    frames = rb.chapter_frames()
    assert frames == [384, 492, 540, 492, 317]
    assert rb.INTRO_F + sum(frames) - rb.N_CHAPTERS * rb.XFADE_F == rb.TOTAL_OUT_F
    assert rb.TOTAL_OUT_F / rb.FPS == pytest.approx(96.708333, abs=1e-6)
    assert rb.xfade_offsets_s() == pytest.approx([6.0, 21.5, 41.5, 63.5, 83.5])
    assert rb.full_visibility_starts_s() == pytest.approx(
        [6.5, 22.0, 42.0, 64.0, 84.0])


def test_index_html_video_wiring():
    html = INDEX.read_text()
    blocks = re.findall(r'\{"@type":"VideoObject"[^}]*\}', html)
    intro = [b for b in blocks if "PORTFOLIO-INTRO" in b]
    assert intro, "intro VideoObject JSON-LD missing from site/index.html"
    b0 = intro[0]
    cu = re.search(r'"contentUrl":"([^"]+)"', b0)
    tu = re.search(r'"thumbnailUrl":"([^"]+)"', b0)
    assert cu and tu
    for u in (cu.group(1), tu.group(1)):
        rel = u.split("jonathonhendersonphd.com/", 1)[-1]
        assert (SITE / rel).exists(), f"{u} -> {SITE / rel} missing on disk"
    assert "data-intro-meta" in html and "96.7s" in html