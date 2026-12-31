#!/usr/bin/env python3
"""W466 tests: VideoObject <-> file truth gate (duration-vs-file, poster
aspect, uploadDate, table scroll, relative-path HTML budget)."""
from __future__ import annotations

import importlib.util
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "w466", HERE / "scripts" / "check_video_poster_jsonld_w466.py")
w466 = importlib.util.module_from_spec(SPEC)
sys.modules["w466"] = w466
SPEC.loader.exec_module(w466)

BASE = "https://jonathonhendersonphd.com/"


def _mvhd_mp4(path: Path, seconds: float, timescale: int = 1000) -> None:
    """Minimal mp4 carrying only an mvhd atom with the given duration."""
    du = int(round(seconds * timescale))
    box = struct.pack(">I4s", 8 + 100, b"mvhd") + bytes([0, 0, 0, 0]) + b"\x00" * 96
    box = struct.pack(">I4s", 8 + 100, b"mvhd") + bytes([0, 0, 0, 0])
    box += struct.pack(">II", 0, 0) + struct.pack(">I", timescale) + struct.pack(">I", du)
    box += b"\x00" * (100 - 16)
    path.write_bytes(box)


def _webp(path: Path, w: int, h: int) -> None:
    """Minimal VP8X WebP declaring the given canvas (stdlib header only)."""
    body = b"\x00" * 4 + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little") + b"\x00" * 4
    chunk = b"VP8X" + struct.pack("<I", len(body)) + body
    path.write_bytes(b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk)


def _page(vo: dict) -> str:
    return ('<html><head><script type="application/ld+json">'
            + json.dumps({"@context": "https://schema.org", "@type": "VideoObject", **vo})
            + '</script></head><body></body></html>')


def _site(tmp_path: Path, vo: dict, *, mp4_s: float = 30.0, poster_wh=(1280, 720)) -> Path:
    site = tmp_path / "site"
    (site / "media").mkdir(parents=True)
    _mvhd_mp4(site / "media" / "clip-30s.mp4", mp4_s)
    _webp(site / "media" / "clip-30s.webp", *poster_wh)
    (site / "videos.html").write_text(
        '<script type="application/json" id="videos-catalog">'
        + json.dumps([{"mp4": "media/clip-30s.mp4", "width": 1280, "height": 720}])
        + "</script>", encoding="utf-8")
    (site / "page.html").write_text(_page(vo), encoding="utf-8")
    return site


def _vo(**over):
    vo = {
        "name": "30-Second Explainer",
        "description": "d",
        "thumbnailUrl": BASE + "media/clip-30s.webp",
        "contentUrl": BASE + "media/clip-30s.mp4",
        "uploadDate": "2026-12-23",
        "duration": "PT30S",
    }
    vo.update(over)
    return vo


def test_duration_vs_file_clean(tmp_path):
    site = _site(tmp_path, _vo())
    assert w466.check(site) == []


def test_duration_drift_caught(tmp_path):
    site = _site(tmp_path, _vo(duration="PT1M30S"))  # file is 30s
    issues = w466.check(site)
    assert any("duration drift" in i for i in issues), issues


def test_poster_aspect_vs_paired_video(tmp_path):
    # 832x480 poster on a 1280x720 (catalog) video must fail; 16:9 default
    # would have passed a naive law — the paired law is the point.
    site = _site(tmp_path, _vo(), poster_wh=(832, 480))
    issues = w466.check(site)
    assert any("poster aspect" in i for i in issues), issues


def test_upload_date_format(tmp_path):
    site = _site(tmp_path, _vo(uploadDate="Dec 23, 2026"))
    assert any("uploadDate" in i for i in w466.check(site))


def test_table_scroll_and_budget(tmp_path):
    site = _site(tmp_path, _vo())
    (site / "page.html").write_text(
        _page(_vo()) + "<table><tr><td>x</td></tr></table>", encoding="utf-8")
    assert any("table" in i for i in w466.check(site))
    (site / "big.html").write_text("x" * (91 * 1024), encoding="utf-8")
    assert any("big.html" in i for i in w466.check(site))


def test_real_hero_duration_matches_file():
    hero = HERE / "site" / "media" / "PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4"
    assert abs(w466.mp4_duration(hero) - 96.71) < 0.05
    assert w466.iso_duration_s("PT96.71S") == 96.71
    assert w466.iso_duration_s("PT1M30S") == 90.0
