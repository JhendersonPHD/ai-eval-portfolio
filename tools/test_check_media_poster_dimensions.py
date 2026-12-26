"""Targeted tests for tools/check_media_poster_dimensions.py (W217).

Each test asserts a consumer-visible outcome: a law firing, a law staying
silent, an rc, or a census count. Fixtures build real byte-level headers
(WebP VP8X + ISO-BMFF tkhd) in tmp_path; no media libraries, no network.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import check_media_poster_dimensions as mpd  # noqa: E402


# ------------------------------------------------------------- fixtures ---
def webp_vp8x(path: Path, w: int, h: int) -> Path:
    """Minimal WebP with a VP8X extended-format header carrying w/h."""
    payload = b"\x00\x00\x00\x00" + (w - 1).to_bytes(3, "little") \
        + (h - 1).to_bytes(3, "little")
    body = b"VP8X" + struct.pack("<I", len(payload)) + payload
    path.write_bytes(b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WEBP" + body)
    return path


def mp4(path: Path, w: int, h: int, *, wide: bool = False) -> Path:
    """Minimal ISO-BMFF: ftyp + moov(trak(tkhd)) with 16.16 fixed dims."""
    if wide:  # v1: 64-bit creation/modification/duration -> dims at 88
        head = b"\x01\x00\x00\x00" + b"\x00" * (8 + 8 + 4 + 4 + 8 + 8) \
            + b"\x00" * (2 + 2 + 2 + 2 + 36)
    else:
        head = b"\x00\x00\x00\x00" + b"\x00" * (4 + 4 + 4 + 4 + 4 + 8) \
            + b"\x00" * (2 + 2 + 2 + 2 + 36)
    body = head + struct.pack(">II", w << 16, h << 16)
    tkhd = struct.pack(">I4s", 8 + len(body), b"tkhd") + body
    trak = struct.pack(">I4s", 8 + len(tkhd), b"trak") + tkhd
    moov = struct.pack(">I4s", 8 + len(trak), b"moov") + trak
    ftyp = struct.pack(">I4s", 16, b"ftyp") + b"isom\x00\x00\x00\x00"
    path.write_bytes(ftyp + moov)
    return path


def page(root: Path, name: str, poster: str, src: str) -> Path:
    p = root / name
    p.write_text(
        f'<html><body><video poster="{poster}"><source src="{src}">'
        f'</video></body></html>', encoding="utf-8")
    return p


@pytest.fixture()
def site(tmp_path: Path) -> Path:
    (tmp_path / "media").mkdir()
    return tmp_path


# ------------------------------------------------- header probe contract ---
def test_webp_vp8x_dims_roundtrip(tmp_path: Path) -> None:
    assert mpd.poster_dims(webp_vp8x(tmp_path / "a.webp", 1280, 720)) == (1280, 720)


def test_tkhd_v0_and_v1_agree_with_encoded_dims(tmp_path: Path) -> None:
    # The v0/v1 split is the parser's only real offset hazard: an off-by-twelve
    # silently yields garbage dims rather than an error.
    assert mpd.video_dims(mp4(tmp_path / "v0.mp4", 1280, 720)) == (1280, 720)
    assert mpd.video_dims(mp4(tmp_path / "v1.mp4", 1920, 1080,
                              wide=True)) == (1920, 1080)


def test_undecodable_video_is_none_not_guess(tmp_path: Path) -> None:
    p = tmp_path / "junk.mp4"
    p.write_bytes(b"not an iso-bmff container at all" * 8)
    assert mpd.video_dims(p) is None


# ------------------------------------------------------------- the laws ---
def test_matching_poster_is_clean(site: Path) -> None:
    webp_vp8x(site / "media" / "p.webp", 1280, 720)
    mp4(site / "media" / "v.mp4", 1280, 720)
    page(site, "index.html", "media/p.webp", "media/v.mp4")
    rc, payload, findings, advs = mpd.run(["--root", str(site), "--quiet"])
    assert (rc, findings, advs) == (0, [], [])
    assert payload["census"]["pairs_judged"] == 1


def test_ratio_drift_fires_f1(site: Path) -> None:
    # 1.78 ratio poster over a 2.35 video: same "roughly widescreen", still a
    # jump. Poster is not smaller in either axis, so F2 must stay silent.
    webp_vp8x(site / "media" / "p.webp", 1920, 1080)
    mp4(site / "media" / "v.mp4", 1920, 816)
    page(site, "index.html", "media/p.webp", "media/v.mp4")
    rc, payload, findings, _ = mpd.run(["--root", str(site), "--quiet"])
    assert rc == 1 and [f["kind"] for f in findings] == ["F1"]
    assert payload["totals"]["F1"] == 1


def test_ratio_within_tolerance_stays_silent(site: Path) -> None:
    webp_vp8x(site / "media" / "p.webp", 1281, 720)  # 0.08% drift, under 1% tol
    mp4(site / "media" / "v.mp4", 1280, 720)
    page(site, "index.html", "media/p.webp", "media/v.mp4")
    rc, _, findings, _ = mpd.run(["--root", str(site), "--quiet"])
    assert rc == 0 and findings == []


def test_smaller_poster_fires_f2_upscale(site: Path) -> None:
    webp_vp8x(site / "media" / "p.webp", 640, 360)
    mp4(site / "media" / "v.mp4", 1280, 720)
    page(site, "index.html", "media/p.webp", "media/v.mp4")
    _, _, findings, _ = mpd.run(["--root", str(site), "--quiet"])
    assert [f["kind"] for f in findings] == ["F2"]  # ratio is 16:9, so no F1


def test_larger_poster_is_advisory_not_finding(site: Path) -> None:
    webp_vp8x(site / "media" / "p.webp", 2560, 1440)
    mp4(site / "media" / "v.mp4", 1280, 720)
    page(site, "index.html", "media/p.webp", "media/v.mp4")
    rc, _, findings, advs = mpd.run(["--root", str(site), "--quiet"])
    assert (rc, findings) == (0, []) and [a["kind"] for a in advs] == ["A1"]


def test_shared_poster_over_two_frame_sizes_fires_f3(site: Path) -> None:
    webp_vp8x(site / "media" / "p.webp", 1280, 720)
    mp4(site / "media" / "v.mp4", 1280, 720)
    mp4(site / "media" / "w.mp4", 1920, 1080)
    page(site, "a.html", "media/p.webp", "media/v.mp4")
    page(site, "b.html", "media/p.webp", "media/w.mp4")
    _, _, findings, _ = mpd.run(["--root", str(site), "--quiet"])
    f3 = [f for f in findings if f["kind"] == "F3"]
    assert len(f3) == 2 and {f["page"] for f in f3} == {"a.html", "b.html"}


def test_posterless_video_is_a2_and_rc_neutral(site: Path) -> None:
    mp4(site / "media" / "v.mp4", 1280, 720)
    (site / "index.html").write_text(
        '<video><source src="media/v.mp4"></video>', encoding="utf-8")
    rc, payload, findings, advs = mpd.run(["--root", str(site), "--quiet"])
    assert rc == 0 and findings == [] and [a["kind"] for a in advs] == ["A2"]
    assert payload["census"]["posters_absent"] == 1


def test_strict_promotes_advisories_to_rc1(site: Path) -> None:
    mp4(site / "media" / "v.mp4", 1280, 720)
    (site / "index.html").write_text(
        '<video><source src="media/v.mp4"></video>', encoding="utf-8")
    assert mpd.run(["--root", str(site), "--quiet", "--strict"])[0] == 1


# ------------------------------------------------------------ boundaries ---
def test_unresolvable_poster_is_census_only(site: Path) -> None:
    mp4(site / "media" / "v.mp4", 1280, 720)
    page(site, "index.html", "media/gone.webp", "media/v.mp4")
    rc, payload, findings, _ = mpd.run(["--root", str(site), "--quiet"])
    assert rc == 0 and findings == []
    assert payload["census"]["poster_unresolved"] == 1


def test_escaping_reference_is_not_followed(site: Path, tmp_path: Path) -> None:
    # A poster outside --root must never be opened, even if it exists.
    outside = webp_vp8x(tmp_path / "outside.webp", 640, 360)
    mp4(site / "media" / "v.mp4", 1280, 720)
    page(site, "index.html", f"../{outside.name}", "media/v.mp4")
    rc, payload, findings, _ = mpd.run(["--root", str(site), "--quiet"])
    assert rc == 0 and findings == []
    assert payload["census"]["poster_unresolved"] == 1


def test_remote_poster_is_skipped(site: Path) -> None:
    mp4(site / "media" / "v.mp4", 1280, 720)
    page(site, "index.html", "https://example.invalid/p.webp", "media/v.mp4")
    _, payload, _, _ = mpd.run(["--root", str(site), "--quiet"])
    assert payload["census"]["poster_unresolved"] == 1


def test_missing_root_is_rc2(tmp_path: Path) -> None:
    rc, payload, _, _ = mpd.run(["--root", str(tmp_path / "nope"), "--quiet"])
    assert rc == 2 and "error" in payload


def test_banned_tree_is_refused() -> None:
    rc, payload, _, _ = mpd.run(["--root", "/home/jonathon/ZWork", "--quiet"])
    assert rc == 2 and "refused" in payload["error"]


def test_sfw_token_page_is_refused_not_reported(site: Path) -> None:
    webp_vp8x(site / "media" / "p.webp", 640, 360)
    mp4(site / "media" / "v.mp4", 1280, 720)
    page(site, "erotic-gallery.html", "media/p.webp", "media/v.mp4")
    rc, payload, findings, _ = mpd.run(["--root", str(site), "--quiet"])
    assert rc == 0 and findings == [] and payload["census"]["sfw_refusals"] == 1


# ------------------------------------------------------------- reporting ---
def test_json_out_is_deterministic_and_written_under_quiet(site: Path) -> None:
    webp_vp8x(site / "media" / "p.webp", 1280, 720)
    mp4(site / "media" / "v.mp4", 1920, 1080)
    page(site, "index.html", "media/p.webp", "media/v.mp4")
    out = site / "r.json"
    assert mpd.run(["--root", str(site), "--quiet", "--json-out", str(out)])[0] == 1
    first = out.read_bytes()
    mpd.run(["--root", str(site), "--quiet", "--json-out", str(out)])
    assert out.read_bytes() == first
    doc = json.loads(first)
    assert doc["schema"] == "l3-portfolio/media-poster-dimensions/v1"
    # Both 16:9, so no F1; the poster is half the frame in each axis -> F2.
    assert doc["totals"]["F1"] == 0 and doc["totals"]["F2"] == 1


def test_md_out_written_under_quiet(site: Path) -> None:
    webp_vp8x(site / "media" / "p.webp", 1280, 720)
    mp4(site / "media" / "v.mp4", 1280, 720)
    page(site, "index.html", "media/p.webp", "media/v.mp4")
    md = site / "r.md"
    mpd.run(["--root", str(site), "--quiet", "--md-out", str(md)])
    assert "pairs_judged=1" in md.read_text()
