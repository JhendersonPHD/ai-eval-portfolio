#!/usr/bin/env python3
"""test_check_social_card_image_assets.py — targeted tests for the wave-237
social-card image ASSET auditor (scripts/check_social_card_image_assets.py).

Fixture-driven per violation kind (A1-A8) and per advisory (B1/B2/B4/B5), plus
the boundary laws of the X card ratio bands, the scoping laws (a page with no
card image, a fragment, a remote URL), and live relation laws over the real
site (every card-image asset exists, decodes, is a supported format, is under
the byte cap, and sits inside the pixel box).

Assets are synthesised as minimal valid headers — the auditor decodes only the
header, so a real encoder is never needed and the suite stays stdlib-only.
"""
from __future__ import annotations

import importlib.util
import json
import struct
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
SITE_BASE = "https://jonathonhendersonphd.com"


def _load():
    path = REPO / "scripts" / "check_social_card_image_assets.py"
    spec = importlib.util.spec_from_file_location(
        "check_social_card_image_assets_mod", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


# ------------------------------------------------------------ asset fixtures
def png_bytes(w: int, h: int, total: int = 0) -> bytes:
    """Minimal PNG header; ``total`` pads the file to exactly that many bytes."""
    head = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 8
            + struct.pack(">II", w, h) + b"\x00" * 8)
    if total > len(head):
        head += b"\x00" * (total - len(head))
    return head


def gif_bytes(w: int, h: int) -> bytes:
    return b"GIF89a" + struct.pack("<HH", w, h) + b"\x00" * 8


def webp_vp8x_bytes(w: int, h: int) -> bytes:
    return (b"RIFF" + b"\x00" * 4 + b"WEBP" + b"VP8X" + b"\x0a\x00\x00\x00"
            + b"\x00" * 4
            + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
            + b"\x00")


def webp_vp8l_bytes(w: int, h: int) -> bytes:
    bits = ((w - 1) & 0x3FFF) | (((h - 1) & 0x3FFF) << 14)
    return (b"RIFF" + b"\x00" * 4 + b"WEBP" + b"VP8L" + b"\x2f\x00\x00\x00"
            + b"\x00" + bits.to_bytes(4, "little") + b"\x00" * 4)


def jpeg_bytes(w: int, h: int) -> bytes:
    return (b"\xff\xd8" + b"\xff\xc0" + struct.pack(">H", 17) + b"\x08"
            + struct.pack(">HH", h, w) + b"\x00" * 16)


def svg_bytes() -> bytes:
    return b'<svg xmlns="http://www.w3.org/2000/svg" width="1200" ' \
           b'height="630"></svg>'


def _page(*, og_image=None, tw_image=None, card="summary_large_image",
          og_dims=None, body="") -> str:
    head = ["<title>Fixture</title>"]
    if card is not None:
        head.append(f'<meta name="twitter:card" content="{card}">')
    if og_image is not None:
        head.append(f'<meta property="og:image" content="{og_image}">')
    if og_dims is not None:
        head.append(f'<meta property="og:image:width" content="{og_dims[0]}">')
        head.append(f'<meta property="og:image:height" content="{og_dims[1]}">')
    if tw_image is not None:
        head.append(f'<meta name="twitter:image" content="{tw_image}">')
    return ("<!doctype html>\n<html><head>\n" + "\n".join(head)
            + f"\n</head><body>{body}</body></html>\n")


def _write_site(tmp_path: Path, assets: dict, pages: dict) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True)
    for rel, raw in assets.items():
        target = site / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    for name, src in pages.items():
        (site / name).write_text(src, encoding="utf-8")
    return site


def _audit(site: Path):
    return MOD.audit(site)


def _laws(rows, prefix="A"):
    return sorted({r["law"] for r in rows if r["law"].startswith(prefix)})


def _url(rel: str) -> str:
    return f"{SITE_BASE}/{rel}"


# ------------------------------------------------------------- A1 / A2 / A3
def test_a1_asset_missing(tmp_path):
    site = _write_site(tmp_path, {}, {
        "p.html": _page(og_image=_url("media/gone.png"))})
    data = _audit(site)
    assert _laws(data["findings"]) == ["A1 asset_missing"]
    assert data["findings"][0]["detail"].endswith("media/gone.png")


def test_a2_asset_unreadable(tmp_path, monkeypatch):
    site = _write_site(tmp_path, {"media/a.png": png_bytes(1200, 600)}, {
        "p.html": _page(og_image=_url("media/a.png"))})
    real = Path.read_bytes

    def boom(self):
        if self.name == "a.png":
            raise OSError(13, "Permission denied")
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", boom)
    data = _audit(site)
    assert _laws(data["findings"]) == ["A2 asset_unreadable"]


def test_a3_asset_undecodable(tmp_path):
    # PNG magic but truncated below the IHDR the decoder needs.
    site = _write_site(tmp_path, {"media/t.png": b"\x89PNG\r\n\x1a\n" + b"\x00"},
                       {"p.html": _page(og_image=_url("media/t.png"))})
    data = _audit(site)
    assert _laws(data["findings"]) == ["A3 asset_undecodable"]


# ------------------------------------------------------------------- A4
@pytest.mark.parametrize("name,raw", [
    ("media/a.svg", svg_bytes()),
    ("media/a.png", b"not-an-image-at-all"),
])
def test_a4_format_unsupported(tmp_path, name, raw):
    site = _write_site(tmp_path, {name: raw},
                       {"p.html": _page(og_image=_url(name))})
    data = _audit(site)
    assert _laws(data["findings"]) == ["A4 format_unsupported"]


def test_a4_svg_is_never_size_judged(tmp_path):
    """SVG yields no decodable card image, so no size law may fire beside A4."""
    site = _write_site(tmp_path, {"media/a.svg": svg_bytes()},
                       {"p.html": _page(og_image=_url("media/a.svg"))})
    data = _audit(site)
    assert _laws(data["findings"]) == ["A4 format_unsupported"]


# ------------------------------------------------------------------- A5
def test_a5_byte_cap_exceeded(tmp_path):
    cap = MOD.BYTE_CAP_BYTES
    site = _write_site(tmp_path, {
        "media/big.png": png_bytes(1200, 600, total=cap)}, {
        "p.html": _page(og_image=_url("media/big.png"),
                        og_dims=(1200, 600))})
    data = _audit(site)
    assert _laws(data["findings"]) == ["A5 byte_cap_exceeded"]
    assert str(cap) in data["findings"][0]["detail"]


def test_a5_cap_is_strictly_under(tmp_path):
    """Exactly at the ceiling is a finding; one byte under is clean."""
    cap = MOD.BYTE_CAP_BYTES
    site = _write_site(tmp_path, {
        "media/at.png": png_bytes(1200, 600, total=cap - 1)}, {
        "p.html": _page(og_image=_url("media/at.png"),
                        og_dims=(1200, 600))})
    data = _audit(site)
    assert data["findings"] == []
    assert data["clean"] is True


# ------------------------------------------------------------- A6 / A7
def test_a6_below_minimum_large(tmp_path):
    site = _write_site(tmp_path, {"media/s.png": png_bytes(300, 150)}, {
        "p.html": _page(og_image=_url("media/s.png"))})
    data = _audit(site)
    assert _laws(data["findings"]) == ["A6 below_minimum"]


def test_a6_below_minimum_summary(tmp_path):
    site = _write_site(tmp_path, {"media/s.png": png_bytes(143, 143)}, {
        "p.html": _page(og_image=_url("media/s.png"), card="summary")})
    data = _audit(site)
    assert _laws(data["findings"]) == ["A6 below_minimum"]


def test_a7_above_maximum(tmp_path):
    site = _write_site(tmp_path, {"media/huge.png": png_bytes(5000, 2500)}, {
        "p.html": _page(og_image=_url("media/huge.png"))})
    data = _audit(site)
    assert "A7 above_maximum" in _laws(data["findings"])


# ------------------------------------------------------------------- A8
def test_a8_ratio_off_sixteen_nine(tmp_path):
    site = _write_site(tmp_path, {"media/v.png": png_bytes(1280, 720)}, {
        "p.html": _page(og_image=_url("media/v.png"))})
    data = _audit(site)
    assert _laws(data["findings"]) == ["A8 ratio_off"]


@pytest.mark.parametrize("w,h", [(1200, 600), (1200, 630), (1900, 1000),
                                 (2000, 1000)])
def test_large_band_accepts(tmp_path, w, h):
    site = _write_site(tmp_path, {"media/ok.png": png_bytes(w, h)}, {
        "p.html": _page(og_image=_url("media/ok.png"))})
    assert _audit(site)["findings"] == []


@pytest.mark.parametrize("w,h", [(1899, 1000), (2001, 1000), (1280, 720),
                                 (832, 480)])
def test_large_band_rejects(tmp_path, w, h):
    site = _write_site(tmp_path, {"media/bad.png": png_bytes(w, h)}, {
        "p.html": _page(og_image=_url("media/bad.png"))})
    assert _laws(_audit(site)["findings"]) == ["A8 ratio_off"]


def test_summary_band_is_square(tmp_path):
    ok = _write_site(tmp_path, {"media/sq.png": png_bytes(600, 600)}, {
        "p.html": _page(og_image=_url("media/sq.png"), card="summary")})
    assert _audit(ok)["findings"] == []
    wide = _write_site(tmp_path / "b", {"media/w.png": png_bytes(1280, 720)}, {
        "p.html": _page(og_image=_url("media/w.png"), card="summary")})
    assert _laws(_audit(wide)["findings"]) == ["A8 ratio_off"]


# -------------------------------------------------------------- advisories
def test_b1_declared_dims_missing(tmp_path):
    site = _write_site(tmp_path, {"media/ok.png": png_bytes(1200, 600)}, {
        "a.html": _page(og_image=_url("media/ok.png")),
        "b.html": _page(og_image=_url("media/ok.png"), og_dims=(1200, 600)),
    })
    data = _audit(site)
    rows = [r for r in data["advisories"]
            if r["law"] == "B1 declared_dims_missing"]
    assert [r["page"] for r in rows] == ["a.html"]
    assert data["findings"] == []


def test_b1_half_a_pair_still_advises(tmp_path):
    src = _page(og_image=_url("media/ok.png"))
    src = src.replace("</head>",
                      '<meta property="og:image:width" content="1200">'
                      "</head>")
    site = _write_site(tmp_path, {"media/ok.png": png_bytes(1200, 600)},
                       {"a.html": src})
    rows = [r for r in _audit(site)["advisories"]
            if r["law"] == "B1 declared_dims_missing"]
    assert len(rows) == 1


def test_b2_large_card_soft(tmp_path):
    site = _write_site(tmp_path, {"media/s.png": png_bytes(832, 416)}, {
        "p.html": _page(og_image=_url("media/s.png"),
                        og_dims=(832, 416))})
    data = _audit(site)
    assert data["findings"] == []          # 2:1 exactly, inside the band
    assert _laws(data["advisories"], "B") == ["B2 large_card_soft"]


def test_b4_remote_url_is_advisory_never_a_finding(tmp_path):
    site = _write_site(tmp_path, {}, {
        "p.html": _page(og_image="https://cdn.example.com/card.png",
                        og_dims=(1200, 600))})
    data = _audit(site)
    assert data["findings"] == []
    assert _laws(data["advisories"], "B") == ["B4 absolute_url_missing"]


def test_b4_relative_url_is_advisory(tmp_path):
    site = _write_site(tmp_path, {"media/a.png": png_bytes(1200, 600)}, {
        "p.html": _page(og_image="media/a.png", og_dims=(1200, 600))})
    data = _audit(site)
    assert data["findings"] == []
    assert _laws(data["advisories"], "B") == ["B4 absolute_url_missing"]


def test_b5_undeclared_card_skips_size_laws(tmp_path):
    """No twitter:card -> no band -> A6/A7/A8 must not be guessed."""
    site = _write_site(tmp_path, {"media/v.png": png_bytes(1280, 720)}, {
        "p.html": _page(og_image=_url("media/v.png"), card=None,
                        og_dims=(1280, 720))})
    data = _audit(site)
    assert data["findings"] == []
    assert _laws(data["advisories"], "B") == ["B5 card_type_undeclared"]


def test_b5_absent_card_still_judges_existence_and_format(tmp_path):
    """A1-A5 need no card type, so they still fire."""
    site = _write_site(tmp_path, {"media/a.svg": svg_bytes()}, {
        "p.html": _page(og_image=_url("media/a.svg"), card=None,
                        og_dims=(1200, 630))})
    data = _audit(site)
    assert _laws(data["findings"]) == ["A4 format_unsupported"]
    assert "B5 card_type_undeclared" in _laws(data["advisories"], "B")


# ----------------------------------------------------------- scoping laws
def test_page_without_card_image_is_silent(tmp_path):
    site = _write_site(tmp_path, {"media/a.png": png_bytes(1200, 600)},
                       {"p.html": _page()})
    data = _audit(site)
    assert data["findings"] == [] and data["advisories"] == []
    assert data["assets_judged"] == 0


def test_fragment_is_skipped(tmp_path):
    site = _write_site(tmp_path, {}, {"frag.html": "<div>no html tag</div>"})
    data = _audit(site)
    assert data["skipped"] == ["frag.html"]
    assert data["pages_scanned"] == 0
    assert data["findings"] == []


def test_twitter_fallback_judges_the_og_asset(tmp_path):
    """X falls back to og:image, so an og-only page is still judged."""
    site = _write_site(tmp_path, {"media/v.png": png_bytes(1280, 720)}, {
        "p.html": _page(og_image=_url("media/v.png"))})
    data = _audit(site)
    assert data["assets_judged"] == 1
    assert _laws(data["findings"]) == ["A8 ratio_off"]


def test_both_surfaces_are_judged_separately(tmp_path):
    site = _write_site(tmp_path, {
        "media/ok.png": png_bytes(1200, 600),
        "media/v.png": png_bytes(1280, 720),
    }, {"p.html": _page(og_image=_url("media/ok.png"),
                        tw_image=_url("media/v.png"))})
    data = _audit(site)
    assert data["assets_judged"] == 2
    assert data["distinct_assets"] == 2
    surfaces = {r["surface"] for r in data["findings"]}
    assert surfaces == {"twitter:image"}
    assert len(data["findings"]) == 1


def test_same_asset_on_both_surfaces_counts_once_as_distinct(tmp_path):
    site = _write_site(tmp_path, {"media/v.png": png_bytes(1280, 720)}, {
        "p.html": _page(og_image=_url("media/v.png"),
                        tw_image=_url("media/v.png"))})
    data = _audit(site)
    assert data["assets_judged"] == 2
    assert data["distinct_assets"] == 1
    assert len(data["findings"]) == 2


def test_path_traversal_is_not_local(tmp_path):
    outside = tmp_path / "secret.png"
    outside.write_bytes(png_bytes(1200, 600))
    site = _write_site(tmp_path, {}, {
        "p.html": _page(og_image=_url("../secret.png"), og_dims=(1200, 600))})
    data = _audit(site)
    assert data["findings"] == []
    assert _laws(data["advisories"], "B") == ["B4 absolute_url_missing"]


def test_query_string_does_not_break_resolution(tmp_path):
    site = _write_site(tmp_path, {"media/v.png": png_bytes(1280, 720)}, {
        "p.html": _page(og_image=_url("media/v.png?v=2"))})
    assert _laws(_audit(site)["findings"]) == ["A8 ratio_off"]


def test_first_occurrence_wins(tmp_path):
    src = _page(og_image=_url("media/v.png"))
    src = src.replace("</head>",
                      '<meta property="og:image" content="'
                      + _url("media/ok.png") + '"></head>')
    site = _write_site(tmp_path, {
        "media/v.png": png_bytes(1280, 720),
        "media/ok.png": png_bytes(1200, 600),
    }, {"p.html": src})
    data = _audit(site)
    assert data["assets_judged"] == 1
    assert data["assets_judged"] and len(data["findings"]) == 1


# --------------------------------------------------------- decoder coverage
@pytest.mark.parametrize("raw,w,h", [
    (png_bytes(1200, 600), 1200, 600),
    (gif_bytes(1200, 600), 1200, 600),
    (webp_vp8x_bytes(1280, 720), 1280, 720),
    (webp_vp8l_bytes(832, 480), 832, 480),
    (jpeg_bytes(1200, 630), 1200, 630),
])
def test_every_supported_format_decodes(tmp_path, raw, w, h):
    ext = {b"\x89PNG": ".png", b"GIF8": ".gif", b"RIFF": ".webp",
           b"\xff\xd8\xff\xc0": ".jpg"}[raw[:4]]
    site = _write_site(tmp_path, {f"media/a{ext}": raw},
                       {"p.html": _page(og_image=_url(f"media/a{ext}"),
                                        card=None)})
    data = _audit(site)
    assert data["findings"] == []
    assert len(data["assets"]) == 1
    facts = data["assets"][0]
    assert (facts["width"], facts["height"]) == (w, h)
    assert facts["bytes"] == len(raw)


# ------------------------------------------------------------- CLI contract
def test_cli_rc_laws(tmp_path, capsys):
    clean = _write_site(tmp_path, {"media/ok.png": png_bytes(1200, 600)}, {
        "p.html": _page(og_image=_url("media/ok.png"))})
    assert MOD.main(["--site", str(clean), "--quiet"]) == 0
    dirty = _write_site(tmp_path / "d", {"media/v.png": png_bytes(1280, 720)}, {
        "p.html": _page(og_image=_url("media/v.png"))})
    assert MOD.main(["--site", str(dirty), "--quiet"]) == 2
    assert MOD.main(["--site", str(tmp_path / "missing"), "--quiet"]) == 1
    empty = tmp_path / "empty"
    empty.mkdir()
    assert MOD.main(["--site", str(empty), "--quiet"]) == 1


def test_md_report_is_deterministic(tmp_path):
    site = _write_site(tmp_path, {"media/v.png": png_bytes(1280, 720)}, {
        "p.html": _page(og_image=_url("media/v.png"))})
    first = MOD.render_md(_audit(site))
    second = MOD.render_md(_audit(site))
    assert first == second
    assert "A8 ratio_off" in first


def test_json_payload_is_sorted_and_stable(tmp_path):
    site = _write_site(tmp_path, {"media/v.png": png_bytes(1280, 720)}, {
        "a.html": _page(og_image=_url("media/v.png")),
        "b.html": _page(og_image=_url("media/v.png")),
    })
    data = _audit(site)
    keys = [(r["page"], r["law"], r["surface"], r["url"])
            for r in data["findings"]]
    assert keys == sorted(keys)
    assert json.dumps(data, sort_keys=True) == json.dumps(
        _audit(site), sort_keys=True)


# ---------------------------------------------------------- live relation
@pytest.mark.skipif(not SITE.is_dir(), reason="site root not present")
def test_live_card_images_exist_decode_and_fit_the_envelope():
    """Live law: every card image the site names must exist, decode, be a
    supported format, sit under the byte cap, and stay inside the pixel box.
    Ratio is deliberately NOT pinned here — the 16:9 card fleet is a known
    open defect, and freezing its count would make the test a snapshot."""
    data = MOD.audit(SITE)
    assert data["pages_scanned"] > 0
    broken = [r for r in data["findings"]
              if not r["law"].startswith("A8")]
    assert broken == [], f"unexpected live card-image defects: {broken}"
    assert data["assets_judged"] >= data["distinct_assets"] > 0
    assert data["skipped"] == ["page.html"]


@pytest.mark.skipif(not SITE.is_dir(), reason="site root not present")
def test_live_finding_laws_are_declared():
    data = MOD.audit(SITE)
    assert {r["law"] for r in data["findings"]} <= set(MOD.LAWS)
    assert {r["law"] for r in data["advisories"]} <= set(MOD.ADVISORIES)
