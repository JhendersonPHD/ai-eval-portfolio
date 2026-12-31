#!/usr/bin/env python3
"""test_wave433_video_poster_dims_cli.py — W433 pins for video_poster_dims_cli.py.

Five targeted tests: InputLaw rc-2 family, clean pass (PNG attribute-declared,
JPEG style-declared, WebP attribute-declared), aspect-mismatch + poster-missing
findings, undecidable-header + rc-neutral advisory + posters-absent skip, and
byte-determinism/schema plus the ratio-not-absolute-dims law.
"""
from __future__ import annotations

import json
import struct
from importlib import util
from pathlib import Path

import pytest

CLI = Path(__file__).resolve().parent / "scripts" / "video_poster_dims_cli.py"


def _load_cli():
    spec = util.spec_from_file_location("video_poster_dims_cli", CLI)
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cli = _load_cli()


# ------------------------------------------------------------- fixtures (bytes)

def png(w: int, h: int) -> bytes:
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
            + struct.pack(">II", w, h))


def jpeg(w: int, h: int) -> bytes:
    return (b"\xff\xd8\xff\xc0" + b"\x00\x11\x08" + struct.pack(">HH", h, w)
            + b"\x00\x00\x00\x00" + b"\xff\xd9")


def webp(w: int, h: int) -> bytes:
    return (b"RIFF" + struct.pack("<I", 30) + b"WEBP" + b"VP8X"
            + struct.pack("<I", 10) + b"\x00\x00\x00\x00"
            + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little"))


def _page(root: Path, name: str, *videos: str) -> Path:
    p = root / name
    p.write_text("<html><body>" + "".join(videos) + "</body></html>",
                 encoding="utf-8")
    return p


def _asset(root: Path, name: str, data: bytes) -> str:
    (root / name).write_bytes(data)
    return name


# ----------------------------------------------------------------------- tests

def test_t1_input_law_rc2(tmp_path: Path):
    assert cli.main(["--root", str(tmp_path / "nope")]) == 2
    f = tmp_path / "afile.html"
    f.write_text("<html></html>")
    assert cli.main(["--root", str(f)]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert cli.main(["--root", str(empty)]) == 2


def test_t2_clean_pass_all_three_formats(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _asset(site, "a.png", png(1280, 720))
    _asset(site, "b.jpg", jpeg(640, 360))
    _asset(site, "c.webp", webp(1280, 720))
    _page(site, "index.html",
          '<video poster="a.png" width="1280" height="720"></video>',
          '<video poster="b.jpg" style="aspect-ratio:640/360"></video>',
          '<video poster="c.webp" width="1280" height="720"'
          ' style="aspect-ratio:1280/720"></video>')
    md = tmp_path / "out.md"
    rc = cli.main(["--root", str(site), "--md-out", str(md)])
    assert rc == 0
    text = md.read_text()
    assert "CLEAN" in text
    summary = cli.summarize(site, cli.DEFAULT_TOLERANCE)["summary"]
    assert summary["clean"] is True
    assert summary["videos_checked"] == 3
    assert summary["findings"] == 0


def test_t3_mismatch_and_missing_poster(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _asset(site, "wrong.png", png(1000, 720))
    _page(site, "index.html",
          '<video poster="wrong.png" width="1280" height="720"></video>',
          '<video poster="gone.png" width="1280" height="720"></video>')
    rc = cli.main(["--root", str(site)])
    assert rc == 1
    payload = cli.summarize(site, cli.DEFAULT_TOLERANCE)
    laws = {f["verdict"] for f in payload["findings"]}
    assert laws == {"aspect_mismatch", "poster_missing"}
    mm = next(f for f in payload["findings"] if f["verdict"] == "aspect_mismatch")
    # |1000/720 - 1280/720| / (1280/720) == 280/1280
    assert mm["rel_deviation"] == pytest.approx(0.21875)
    assert mm["declared_source"] == "width/height-attrs"


def test_t4_undecidable_advisory_rc_neutral_and_absent(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _asset(site, "junk.bin", b"\x00" * 64)
    _asset(site, "ok.webp", webp(1280, 720))
    _page(site, "index.html",
          '<video poster="junk.bin" width="1280" height="720"></video>',
          '<video poster="ok.webp"></video>',          # A1 advisory only
          '<video src="no-poster.mp4"></video>')       # skipped, counted absent
    rc = cli.main(["--root", str(site)])
    assert rc == 1  # dims_undecidable is a V2 finding; it flips rc
    payload = cli.summarize(site, cli.DEFAULT_TOLERANCE)
    assert [f["verdict"] for f in payload["findings"]] == ["dims_undecidable"]
    assert payload["summary"]["by_law"] == {"dims_undecidable": 1}
    assert len(payload["advisories"]) == 1
    assert payload["advisories"][0]["verdict"] == "no_declared_dims"
    assert payload["summary"]["posters_absent"] == 1
    # advisory alone (no junk) keeps rc 0
    site2 = tmp_path / "site2"
    site2.mkdir()
    _asset(site2, "ok.webp", webp(1280, 720))
    _page(site2, "index.html", '<video poster="ok.webp"></video>')
    assert cli.main(["--root", str(site2)]) == 0


def test_t5_determinism_schema_and_ratio_not_dims(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _asset(site, "big.webp", webp(1280, 720))
    # architecture-map law: 640x360 DECLARED over a 1280x720 poster passes —
    # the contract is the aspect ratio, not absolute dimensions.
    _page(site, "index.html",
          '<video poster="big.webp" width="640" height="360"></video>')
    p1 = cli.summarize(site, cli.DEFAULT_TOLERANCE)
    p2 = cli.summarize(site, cli.DEFAULT_TOLERANCE)
    assert p1["schema"] == "l3-portfolio/video-poster-dims/v1"
    md1 = cli.render_md(p1, "T")
    md2 = cli.render_md(p2, "T")
    assert md1 == md2
    assert json.dumps(p1, sort_keys=True) == json.dumps(p2, sort_keys=True)
    assert p1["summary"]["clean"] is True
    assert p1["summary"]["videos_checked"] == 1
    assert p1["summary"]["by_law"] == {}