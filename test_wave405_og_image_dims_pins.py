#!/usr/bin/env python3
"""test_wave405_og_image_dims_pins.py — targeted pins for the site-wide
og:image dimension + ratio + SFW validator (scripts/check_og_image_dims.py).

Aligned to the current ``l3-portfolio/og-image-dims/v1`` API (introduced in
W101 / ``1bdd698``):
  * ``judge_site(site, *, pages=..., ratio_tol=...)`` -> schema v1 payload
  * Error laws ``G1``–``G5`` (missing meta, duplicate meta, missing asset,
    unreadable header, below 200px hard floor)
  * Advisory laws ``G6``–``G9`` (below 600x314 min usable, below 1200x630
    hi-res, aspect ratio drift outside 1.91 +/- tol & safe bands, crawler-
    unfriendly extension)
  * Fail-closed SFW gate (``SfwViolation`` / CLI exit code 3)
  * Live-site full-document cleanliness, stdlib-only imports, determinism,
    and CLI exit code contract.

Assets are synthesised as minimal valid PNG/GIF/SVG headers — stdlib-only,
zero network, zero third-party image libraries.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import struct
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
MOD_PATH = REPO / "scripts" / "check_og_image_dims.py"
SITE_BASE = "https://jonathonhendersonphd.com"


def _load():
    spec = importlib.util.spec_from_file_location("check_og_image_dims_mod", MOD_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["check_og_image_dims_mod"] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


# ------------------------------------------------------------ asset fixtures
def png_bytes(w: int, h: int) -> bytes:
    """Minimal valid PNG IHDR header (24 bytes)."""
    return (
        b"\x89PNG\r\n\x1a\n"
        + b"\x00\x00\x00\x0d"
        + b"IHDR"
        + struct.pack(">II", w, h)
    )


def gif_bytes(w: int, h: int) -> bytes:
    return b"GIF89a" + struct.pack("<HH", w, h) + b"\x00\x00\x00\x00"


def page(url: str, extra: str = "") -> str:
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f'<title>t</title><meta property="og:image" content="{url}">{extra}'
        "</head><body>x</body></html>"
    )


def make_site(tmp_path: Path, assets: dict, urls: list | None = None) -> Path:
    root = tmp_path / "site"
    root.mkdir(parents=True, exist_ok=True)
    for rel, raw in assets.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
    srcs = urls if urls is not None else [f"{SITE_BASE}/{rel}" for rel in assets]
    for i, u in enumerate(srcs):
        (root / f"p{i}.html").write_text(page(u), encoding="utf-8")
    return root


def _live_html_documents() -> list[Path]:
    """Every full HTML document under site/ (excludes bare non-<html> fragments)."""
    return [
        p for p in sorted(SITE.rglob("*.html"))
        if "<html" in p.read_text(encoding="utf-8", errors="replace").lower()
    ]


# ----------------------------------------------------------------- P1 live
def test_p1_live_site_clean():
    """Every full HTML document under site/ carries one resolvable, hi-res,
    ratio-safe, crawler-safe og:image (0 errors and 0 advisories)."""
    docs = _live_html_documents()
    assert len(docs) >= 80
    data = MOD.judge_site(SITE, pages=docs)
    assert data["schema"] == MOD.SCHEMA == "l3-portfolio/og-image-dims/v1"
    assert data["clean"], json.dumps(data["findings"], indent=1)
    assert data["clean_strict"], json.dumps(data["findings"], indent=1)
    assert data["summary"]["errors"] == 0
    assert data["summary"]["advisories"] == 0
    assert data["summary"]["findings"] == 0
    assert data["unique_assets"] >= 24
    assert data["og_tags"] >= data["unique_assets"]


# ----------------------------------------------------------------- P2 bands
HI_RES_PASS = [
    (1200, 630),   # 1.9048 (canonical OG hi-res)
    (1206, 630),   # 1.9143 (within 1.91 +/- 0.15, >= 1200x630)
    (1920, 1008),  # 1.9048 (hi-res 1.91:1)
    (1280, 720),   # 1.7778 (within 1.91 +/- 0.15)
    (1920, 1080),  # 1.7778 (within 1.91 +/- 0.15)
    (1200, 1200),  # 1.0000 (square-safe band 1.0..1.05)
]
RATIO_DRIFT = [
    (1200, 2400),  # 0.50 (tall portrait)
    (1200, 800),   # 1.50 (between square and wide bands)
    (1600, 640),   # 2.50 (ultra-wide > 2.05 and > 1.91 + 0.15)
]


@pytest.mark.parametrize("w,h", HI_RES_PASS)
def test_p2a_hi_res_bands_accept(tmp_path, w, h):
    root = make_site(tmp_path, {f"media/a{w}x{h}.png": png_bytes(w, h)})
    data = MOD.judge_site(root)
    assert data["clean"] and data["clean_strict"], json.dumps(data["findings"], indent=1)
    asset = data["assets"][0]
    assert (asset["w"], asset["h"]) == (w, h)
    assert asset["exists"] is True and asset["pages"] == 1


@pytest.mark.parametrize("w,h", RATIO_DRIFT)
def test_p2b_ratio_drift_flags_g8(tmp_path, w, h):
    root = make_site(tmp_path, {f"media/a{w}x{h}.png": png_bytes(w, h)})
    data = MOD.judge_site(root)
    assert data["clean"] is True  # G8 is advisory, not hard error
    assert data["clean_strict"] is False
    assert data["summary"]["by_law"] == {"G8 og_ratio_drift": 1}


def test_p2c_threshold_constants_and_size_ladder(tmp_path):
    """Exact v1 constants and the G5 -> G6 -> G7 -> clean size ladder."""
    assert MOD.HI_RES == (1200, 630)
    assert MOD.MIN_USABLE == (600, 314)
    assert MOD.HARD_FLOOR == 200
    assert MOD.IDEAL_RATIO == pytest.approx(1.91)
    assert MOD.RATIO_BANDS == ((1.0, 1.05), (1.8, 2.05))
    assert MOD.OG_EXT_OK == {"png", "jpg", "jpeg", "webp"}

    # G5 hard floor (< 200px) -> error
    r5 = MOD.judge_site(make_site(tmp_path / "g5", {"media/t.png": png_bytes(199, 199)}))
    assert not r5["clean"] and r5["summary"]["by_law"] == {"G5 og_below_hard_floor": 1}

    # G6 small (< 600x314, >= 200px) -> advisory
    r6 = MOD.judge_site(make_site(tmp_path / "g6", {"media/s.png": png_bytes(500, 262)}))
    assert r6["clean"] and not r6["clean_strict"]
    assert r6["summary"]["by_law"] == {"G6 og_small": 1}

    # G7 not hi-res + G8 ratio drift (e.g. legacy 832x480 hook poster)
    r78 = MOD.judge_site(make_site(tmp_path / "g78", {"media/m.png": png_bytes(832, 480)}))
    assert r78["clean"] and not r78["clean_strict"]
    assert r78["summary"]["by_law"] == {"G7 og_not_hi_res": 1, "G8 og_ratio_drift": 1}


# ----------------------------------------------------------------- P3 G1-G4
def test_p3_error_laws_g1_g2_g3_g4(tmp_path):
    # G1: missing og:image
    s1 = tmp_path / "g1"
    s1.mkdir()
    (s1 / "empty.html").write_text("<!doctype html><html><head></head><body></body></html>", encoding="utf-8")
    d1 = MOD.judge_site(s1)
    assert not d1["clean"] and d1["summary"]["by_law"] == {"G1 og_meta_missing": 1}

    # G2: duplicate og:image
    s2 = make_site(tmp_path / "g2", {"media/ok.png": png_bytes(1200, 630)}, urls=[])
    (s2 / "dup.html").write_text(
        page(f"{SITE_BASE}/media/ok.png", f'<meta property="og:image" content="{SITE_BASE}/media/ok.png">'),
        encoding="utf-8",
    )
    d2 = MOD.judge_site(s2)
    assert not d2["clean"] and d2["summary"]["by_law"] == {"G2 og_duplicate": 1}

    # G3: missing asset on disk
    s3 = make_site(tmp_path / "g3", {}, urls=[f"{SITE_BASE}/media/gone.webp"])
    d3 = MOD.judge_site(s3)
    assert not d3["clean"] and d3["summary"]["by_law"] == {"G3 og_asset_missing": 1}
    assert "no file: media/gone.webp" in d3["findings"][0]["detail"]

    # G4: unreadable image header
    s4 = make_site(tmp_path / "g4", {"media/corrupt.png": b"not-a-valid-png"})
    d4 = MOD.judge_site(s4)
    assert not d4["clean"] and d4["summary"]["by_law"] == {"G4 og_dims_unreadable": 1}


# ----------------------------------------------------------------- P4 G9 & SFW
def test_p4_bad_extension_g9_and_sfw_fail_closed(tmp_path):
    root = make_site(tmp_path / "gif", {"media/card.gif": gif_bytes(1200, 630)})
    data = MOD.judge_site(root)
    assert data["clean"] and not data["clean_strict"]
    assert data["summary"]["by_law"] == {"G9 og_bad_extension": 1}

    sfw_root = make_site(tmp_path / "sfw", {"media/nsfw_erotic_card.png": png_bytes(1200, 630)})
    with pytest.raises(MOD.SfwViolation):
        MOD.judge_site(sfw_root)
    md_out, js_out = tmp_path / "sfw.md", tmp_path / "sfw.json"
    rc = MOD.main(["--site", str(sfw_root), "--md-out", str(md_out), "--json-out", str(js_out)])
    assert rc == 3 and not md_out.exists() and not js_out.exists()


# ----------------------------------------------------------------- P5 scope
def test_p5_url_resolution_and_page_scope(tmp_path):
    root = make_site(tmp_path, {"media/a.png": png_bytes(1200, 630)})
    (root / "rel.html").write_text(page("/media/a.png"), encoding="utf-8")
    (root / "datauri.html").write_text(page("data:image/png;base64,AAAA"), encoding="utf-8")

    # Root-relative and absolute URLs deduplicate to the same local asset
    res_ok = MOD.judge_site(root, pages=[root / "p0.html", root / "rel.html"])
    assert res_ok["clean_strict"] is True
    assert res_ok["unique_assets"] == 1 and res_ok["og_tags"] == 2

    # data: URI is unresolvable -> G3 error
    res_bad = MOD.judge_site(root, pages=[root / "datauri.html"])
    assert not res_bad["clean"]
    assert res_bad["summary"]["by_law"] == {"G3 og_asset_missing": 1}


# ----------------------------------------------------------------- P6 stdlib
def test_p6_stdlib_only_deterministic_and_cli_rc(tmp_path):
    """No third-party imports, no sys.path bind, deterministic payload, exact CLI rcs."""
    tree = ast.parse(MOD_PATH.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in sys.stdlib_module_names, alias.name
        elif isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] in sys.stdlib_module_names
    assert not any(
        isinstance(n, ast.Attribute) and n.attr == "path"
        and isinstance(n.value, ast.Name) and n.value.id == "sys"
        for n in ast.walk(tree)
    )
    docs = _live_html_documents()
    a = json.dumps(MOD.judge_site(SITE, pages=docs), sort_keys=True)
    b = json.dumps(MOD.judge_site(SITE, pages=docs), sort_keys=True)
    assert a == b

    # CLI exit codes: 0 clean, 0/1 advisory vs strict, 1 error, 2 bad site
    clean_site = make_site(tmp_path / "clean", {"media/a.png": png_bytes(1200, 630)})
    adv_site = make_site(tmp_path / "adv", {"media/m.png": png_bytes(800, 419)})
    err_site = make_site(tmp_path / "err", {}, urls=[f"{SITE_BASE}/media/missing.png"])
    assert MOD.main(["--site", str(clean_site), "--json"]) == 0
    assert MOD.main(["--site", str(adv_site), "--json"]) == 0
    assert MOD.main(["--site", str(adv_site), "--strict-advisories", "--json"]) == 1
    assert MOD.main(["--site", str(err_site), "--json"]) == 1
    assert MOD.main(["--site", str(tmp_path / "nope")]) == 2
