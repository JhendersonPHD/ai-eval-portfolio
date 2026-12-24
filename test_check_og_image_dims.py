"""MM2 W101 — pins for scripts/check_og_image_dims.py.

og:image dimension audit: header-probe dims (PNG/GIF/JPEG/WebP/SVG), laws
G1-G9, fail-closed SFW gate. Synthetic tmp_path fixtures only; stdlib byte
builders (struct), no network, no third-party image libs.
"""
from __future__ import annotations

import importlib.util
import json
import struct
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_og_image_dims_w101",
        REPO / "scripts" / "check_og_image_dims.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


OG = _load()


# ------------------------------------------------------------- byte builders

def png(w: int, h: int) -> bytes:
    return (b"\x89PNG\r\n\x1a\n" + b"\x00" * 4 + b"IHDR"
            + struct.pack(">II", w, h) + b"\x00" * 4)


def webp_vp8x(w: int, h: int) -> bytes:
    # VP8X payload = 4B flags + 3B width-1 + 3B height-1 (probe reads 24:30)
    wm, hm = w - 1, h - 1
    return (b"RIFF" + b"\x00" * 4 + b"WEBP" + b"VP8X" + b"\x0a\x00\x00\x00"
            + b"\x00" * 4 + wm.to_bytes(3, "little") + hm.to_bytes(3, "little")
            + b"\x00" * 8)


def jpg(w: int, h: int) -> bytes:
    return (b"\xff\xd8" + b"\xff\xc0" + b"\x00\x11" + b"\x08"
            + struct.pack(">HH", h, w) + b"\x03" + b"\x00" * 17)


def svg(w: int, h: int) -> bytes:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">'
            f'</svg>').encode()


def page(url: str, extra: str = "") -> str:
    return ('<!doctype html><html><head>'
            f'<meta property="og:image" content="{url}">{extra}'
            "</head><body><p>body</p></body></html>")


def _mk(tmp_path: Path, files: dict) -> Path:
    site = tmp_path / "site"
    site.mkdir(exist_ok=True)
    for rel, data in files.items():
        p = site / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            p.write_bytes(data)
        else:
            p.write_text(data, encoding="utf-8")
    return site


def _laws(site: Path, **kw):
    return [f["law"] for f in OG.judge_site(site, **kw)["findings"]]


# ---------------------------------------------------------------- dim probes

def test_png_webp_jpeg_svg_probes():
    assert OG.png_dims(png(1200, 630)) == (1200, 630)
    assert OG.webp_dims(webp_vp8x(1200, 627)) == (1200, 627)
    assert OG.jpeg_dims(jpg(1200, 630)) == (1200, 630)
    assert OG.svg_dims(svg(1200, 630).decode()) == (1200, 630)
    assert OG.png_dims(b"garbage") is None
    assert OG.gif_dims(b"GIF89a" + struct.pack("<HH", 640, 320)) == (640, 320)


# ---------------------------------------------------------------- G1/G2

def test_g1_missing_meta(tmp_path):
    site = _mk(tmp_path, {"p.html": "<html><head></head><body>x</body></html>"})
    assert _laws(site) == ["G1 og_meta_missing"]


def test_g2_duplicate_meta(tmp_path):
    body = page("/media/og.png",
                '<meta property="og:image" content="/media/og.png">')
    site = _mk(tmp_path, {"p.html": body, "media/og.png": png(1200, 630)})
    assert _laws(site) == ["G2 og_duplicate"]


# ---------------------------------------------------------------- G3/G4

def test_g3_asset_missing(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/ghost.png")})
    assert _laws(site) == ["G3 og_asset_missing"]


def test_g3_external_url_not_resolvable(tmp_path):
    site = _mk(tmp_path, {"p.html": page("https://elsewhere.example/og.png")})
    assert _laws(site) == ["G3 og_asset_missing"]


def test_g4_dims_unreadable(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/junk.png"),
                          "media/junk.png": b"not really a png"})
    assert _laws(site) == ["G4 og_dims_unreadable"]


# ---------------------------------------------------------------- G5-G7

def test_perfect_1200x630_is_clean(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/og.png"),
                          "media/og.png": png(1200, 630)})
    payload = OG.judge_site(site)
    assert payload["clean"] and payload["clean_strict"]
    assert payload["assets"][0] == {"asset": "media/og.png", "exists": True,
                                    "w": 1200, "h": 630, "pages": 1}


def test_g5_below_200_floor(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/tiny.png"),
                          "media/tiny.png": png(120, 120)})
    assert "G5 og_below_hard_floor" in _laws(site)


def test_g6_small_but_above_floor(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/med.png"),
                          "media/med.png": png(400, 210)})
    assert _laws(site) == ["G6 og_small"]


def test_g7_not_hi_res(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/mid.png"),
                          "media/mid.png": png(800, 419)})
    assert _laws(site) == ["G7 og_not_hi_res"]


# ---------------------------------------------------------------- G8/G9

def test_g8_ratio_drift_tall(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/tall.png"),
                          "media/tall.png": png(1200, 2400)})
    assert _laws(site) == ["G8 og_ratio_drift"]


def test_g8_square_is_inside_square_band(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/sq.png"),
                          "media/sq.png": png(1200, 1200)})
    assert _laws(site) == []          # square safe per FB minimum band


def test_g9_gif_extension(tmp_path):
    gif = b"GIF89a" + struct.pack("<HH", 1200, 630) + b"\x00" * 4
    site = _mk(tmp_path, {"p.html": page("/media/og.gif"),
                          "media/og.gif": gif})
    assert _laws(site) == ["G9 og_bad_extension"]


# ---------------------------------------------------------------- assets

def test_unique_asset_dedup_and_counts(tmp_path):
    site = _mk(tmp_path, {"a.html": page("/media/og.png"),
                          "b.html": page(
                              "https://jonathonhendersonphd.com/media/og.png"),
                          "media/og.png": png(1200, 630)})
    payload = OG.judge_site(site)
    assert payload["unique_assets"] == 1
    assert payload["og_tags"] == 2
    assert payload["clean_strict"]


# ---------------------------------------------------------------- sfw gate

def test_sfw_scan_path_token():
    assert OG.sfw_scan("media_erotic_card_png") == "erotic"
    assert OG.sfw_scan("hero-project-overview-30s-webp") is None


def test_judge_sfw_raises_before_payload(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/erotic_og.png"),
                          "media/erotic_og.png": png(1200, 630)})
    with pytest.raises(OG.SfwViolation):
        OG.judge_site(site)


# ---------------------------------------------------------------- main / rc

def test_main_rc0_and_files_written(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/og.webp"),
                          "media/og.webp": webp_vp8x(1200, 630)})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    assert OG.main(["--site", str(site), "--md-out", str(md),
                    "--json-out", str(js)]) == 0
    assert md.exists()
    assert json.loads(js.read_text())["schema"] == OG.SCHEMA


def test_main_rc1_on_errors(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/ghost.png")})
    assert OG.main(["--site", str(site)]) == 1


def test_main_advisory_zero_but_strict_one(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/mid.png"),
                          "media/mid.png": png(800, 419)})
    assert OG.main(["--site", str(site)]) == 0
    assert OG.main(["--site", str(site), "--strict-advisories"]) == 1


def test_main_rc2_bad_site_and_tol(tmp_path):
    assert OG.main(["--site", str(tmp_path / "nope")]) == 2
    site = _mk(tmp_path, {"p.html": page("/a.png"), "a.png": png(1200, 630)})
    assert OG.main(["--site", str(site), "--ratio-tol", "0"]) == 2


def test_main_rc3_sfw_writes_nothing(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/porn_card.png")})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    rc = OG.main(["--site", str(site), "--md-out", str(md),
                  "--json-out", str(js)])
    assert rc == 3 and not md.exists() and not js.exists()


def test_single_page_determinism(tmp_path):
    site = _mk(tmp_path, {"p.html": page("/media/ghost.png"),
                          "q.html": page("/media/og.png"),
                          "media/og.png": png(1200, 630)})
    a = json.dumps(OG.judge_site(site, pages=[site / "q.html"]), indent=1)
    b = json.dumps(OG.judge_site(site, pages=[site / "q.html"]), indent=1)
    assert a == b and str(tmp_path) not in a
    payload = json.loads(a)
    assert payload["pages"] == 1 and payload["clean_strict"]
