#!/usr/bin/env python3
"""test_wave405_og_image_dims_pins.py — targeted pins for the W405 fast
site-wide og:image dimension + size validator (scripts/check_og_image_dims.py).

Fixture-driven per law (O1/O2/O3) and per advisory (B1/B2), plus the band
boundary laws (OG 1200x630 +/-1%, poster 16:9 +/-3%), the byte-ceiling
boundary (strictly under 5,000,000), the fragment/scope laws, live-site
relations over the real site/ tree, and determinism. Assets are synthesised
as minimal valid PNG headers — the reused W173 decoder reads only the header,
so no encoder is needed and the suite stays stdlib-only.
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
    mod = importlib.util.module_from_spec(spec)
    sys.modules["check_og_image_dims_mod"] = mod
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


def page(url: str) -> str:
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            f'<title>t</title><meta property="og:image" content="{url}">'
            '</head><body>x</body></html>')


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


# ----------------------------------------------------------------- P1 live
def test_p1_live_site_clean():
    """Every distinct og:image under the real site/ exists, hits the OG or
    poster band, and is under the byte ceiling (the census-proven law)."""
    data = MOD.audit(SITE)
    assert data["clean"], json.dumps(data["by_law"], indent=1)
    assert data["findings_total"] == 0
    assert data["distinct_assets"] >= 24  # census lower bound (W405 probe)
    assert data["reference_count"] >= data["distinct_assets"]
    for law in data["by_law"]:
        assert law not in ("O1 og_image_missing", "O2 og_ratio_off",
                           "O3 og_byte_cap_exceeded")


# ----------------------------------------------------------------- P2 bands
OG_PASS = [(1200, 630), (1180, 620), (1920, 1008)]   # 1.9048 / 1.9032 / 1.9048
POSTER_PASS = [(1280, 720), (832, 480), (1280, 704), (1920, 1080)]
OG_FAIL = [(1200, 600), (1000, 1000), (1200, 700), (800, 600)]


@pytest.mark.parametrize("w,h", OG_PASS + POSTER_PASS)
def test_p2a_bands_accept(tmp_path, w, h):
    root = make_site(tmp_path, {f"media/a{w}x{h}.png": png_bytes(w, h)})
    data = MOD.audit(root)
    assert data["clean"], json.dumps(data["findings"], indent=1)
    facts = next(iter(data["assets"].values()))
    assert (facts["width"], facts["height"]) == (w, h)


@pytest.mark.parametrize("w,h", OG_FAIL)
def test_p2b_bands_reject(tmp_path, w, h):
    root = make_site(tmp_path, {f"media/a{w}x{h}.png": png_bytes(w, h)})
    data = MOD.audit(root)
    assert not data["clean"]
    assert data["by_law"] == {"O2 og_ratio_off": 1}
    assert MOD.ratio_band_ok(w / h) is False


def test_p2c_band_boundaries_exact():
    """Band edges are relative-deviation bounds, not rounded pixels."""
    lo_og, hi_og = MOD.OG_BAND
    lo_p, hi_p = MOD.POSTER_BAND
    assert lo_og == pytest.approx(1200 / 630 * 0.99)
    assert hi_og == pytest.approx(1200 / 630 * 1.01)
    assert lo_p == pytest.approx(16 / 9 * 0.97)
    assert hi_p == pytest.approx(16 / 9 * 1.03)
    # inside the poster band but outside the OG band: poster-only acceptance
    assert MOD.ratio_band_ok(832 / 480) is True
    assert MOD.ratio_band_ok(1200 / 600) is False  # 2.0 in neither band
    assert MOD.ratio_band_ok(1280 / 704) is True   # census hook poster


# ----------------------------------------------------------------- P3 O1
def test_p3_missing_file_fires_o1(tmp_path):
    root = make_site(tmp_path, {}, urls=[f"{SITE_BASE}/media/gone.webp"])
    data = MOD.audit(root)
    assert data["by_law"] == {"O1 og_image_missing": 1}
    row = data["findings"][0]
    assert row["asset"] == "media/gone.webp" and "no file at site/" in row["detail"]


# ----------------------------------------------------------------- P4 O3
def test_p4_byte_ceiling_boundary(tmp_path):
    cap = MOD.BYTE_CAP_BYTES
    assert cap == 5_000_000
    root = make_site(tmp_path, {"media/over.png": png_bytes(1280, 720, total=cap),
                                "media/under.png": png_bytes(1280, 720, total=cap - 1)})
    data = MOD.audit(root)
    assert data["by_law"] == {"O3 og_byte_cap_exceeded": 1}
    row = data["findings"][0]
    assert row["asset"] == "media/over.png"
    assert "strictly under" in row["detail"]
    ok = next(f for f in data["assets"].values() if f["asset"] == "media/under.png")
    assert ok["bytes"] == cap - 1


# ----------------------------------------------------------------- P5 scope
def test_p5_advisories_and_fragment_scope(tmp_path):
    root = make_site(tmp_path, {"media/a.png": png_bytes(1280, 720)})
    (root / "rel.html").write_text(page("/media/a.png"), encoding="utf-8")
    (root / "remote.html").write_text(page("https://example.com/x.png"), encoding="utf-8")
    (root / "frag.html").write_text("<div>no html tag</div>", encoding="utf-8")
    data = MOD.audit(root)
    assert data["clean"]  # advisories never move rc
    laws = {r["law"] for r in data["advisories"]}
    assert "B1 og_url_not_absolute" in laws
    assert "B2 og_url_not_local" in laws
    assert "frag.html" in data["skipped"]
    assert not any(f["url"].startswith("/media/a.png") for f in data["findings"])


# ----------------------------------------------------------------- P6 stdlib
def test_p6_stdlib_only_and_deterministic():
    """No third-party imports, no sys.path bind, no clock; two audits identical."""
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
        for n in ast.walk(tree))  # no sys.path bind (code, not prose)
    a = json.dumps(MOD.audit(SITE), sort_keys=True)
    b = json.dumps(MOD.audit(SITE), sort_keys=True)
    assert a == b  # no timestamps, deterministic key order
    assert MOD.main(["--site", str(SITE), "--quiet"]) == 0
    assert MOD.main(["--site", str(tmp_missing := SITE / "nope"), "--quiet"]) == 1
