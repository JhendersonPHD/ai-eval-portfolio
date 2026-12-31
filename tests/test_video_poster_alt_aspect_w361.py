import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_video_poster_alt_aspect_w361 import check_file, main, webp_dimensions

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


def _vp8x(path: Path, w: int, h: int):
    # Minimal VP8X WebP header: canvas dims are (value-1) in 24-bit LE.
    data = b"RIFF" + struct.pack("<I", 30) + b"WEBP" + b"VP8X" + struct.pack("<I", 10)
    data += b"\x00" * 4
    data += (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
    path.write_bytes(data)


def _page(poster="p.webp", label="Poster frame for the demo eval video", w="1280", h="720"):
    attrs = f' poster="{poster}" preload="none" controls playsinline'
    if label is not None:
        attrs += f' aria-label="{label}"'
    if w:
        attrs += f' width="{w}" height="{h}"'
    return f"<video{attrs}><source src=\"v.mp4\"></video>"


def test_real_site_clean():
    assert main(["--dir", str(SITE)]) == 0


def test_webp_dimensions_vp8x(tmp_path):
    p = tmp_path / "p.webp"
    _vp8x(p, 832, 480)
    assert webp_dimensions(p) == (832, 480)


def test_good_fixture_clean(tmp_path):
    _vp8x(tmp_path / "p.webp", 1280, 720)
    assert check_file(_write(tmp_path, _page())) == []


def test_same_aspect_different_resolution_ok(tmp_path):
    _vp8x(tmp_path / "p.webp", 1280, 720)
    assert check_file(_write(tmp_path, _page(w="640", h="360"))) == []


def test_aspect_mismatch_and_missing_alt(tmp_path):
    _vp8x(tmp_path / "p.webp", 1280, 720)
    assert check_file(_write(tmp_path, _page(label=None, w="832", h="480"))) == [
        "x.html:0:POSTER_ALT_MISSING_OR_GENERIC:",
        "x.html:0:ASPECT_MISMATCH:declared 832x480 poster 1280x720",
    ]


def test_missing_dims_and_poster(tmp_path):
    assert check_file(_write(tmp_path, _page(w=None))) == [
        "x.html:0:DECLARED_DIMS_MISSING"]
    assert check_file(_write(tmp_path, _page(poster="nope.webp"))) == [
        "x.html:0:POSTER_FILE_MISSING:nope.webp"]


def test_cli_missing_dir():
    assert main(["--dir", "/nonexistent-w361"]) == 2


def _write(tmp_path, text):
    p = tmp_path / "x.html"
    p.write_text(text, encoding="utf-8")
    return p
