#!/usr/bin/env python3
"""test_wave435_open_graph_image_dims_cli.py — W435 pins for open_graph_image_dims_cli.py.

Five targeted tests: InputLaw rc-2 family, clean pass across all three header
probes at the 1200x630 guidance (absolute/relative URL mapping, og:image:*
property non-matches), the exact H1-H4 laws (missing asset / undecidable /
below-guideline / aspect-mismatch), determinism + attribute-order flip +
og-meta-absent advisory, and output writes + schema + totals parity + rc law.
"""
from __future__ import annotations

import json
import struct
from importlib import util
from pathlib import Path

import pytest

CLI = Path(__file__).resolve().parent / "scripts" / "open_graph_image_dims_cli.py"


def _load_cli():
    spec = util.spec_from_file_location("open_graph_image_dims_cli", CLI)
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


def _page(root: Path, name: str, *metas: str) -> Path:
    p = root / name
    p.write_text("<html><head>" + "".join(metas) + "</head><body></body></html>",
                 encoding="utf-8")
    return p


def _og(url: str) -> str:
    return f'<meta property="og:image" content="{url}">'


def _asset(root: Path, name: str, data: bytes) -> None:
    f = root / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)


# ----------------------------------------------------------------------- tests

def test_t1_input_law_rc2(tmp_path: Path):
    assert cli.main(["--root", str(tmp_path / "nope")]) == 2
    f = tmp_path / "afile.html"
    f.write_text("<html></html>")
    assert cli.main(["--root", str(f)]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert cli.main(["--root", str(empty)]) == 2
    site = tmp_path / "site"
    site.mkdir()
    _page(site, "index.html", _og("a.png"))
    assert cli.main(["--root", str(site), "--tolerance", "-1"]) == 2


def test_t2_clean_pass_all_three_probes(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _asset(site, "a.png", png(1200, 630))
    _asset(site, "b.jpg", jpeg(1200, 630))
    _asset(site, "c.webp", webp(1200, 630))
    _page(site, "index.html",
          '<meta property="og:image" content="https://example.com/a.png">',
          '<meta content="b.jpg" property="og:image">',
          _og("c.webp"),
          '<meta property="og:image:width" content="1200">',
          '<meta property="og:image:secure_url" content="https://x/c.webp">')
    rc = cli.main(["--root", str(site)])
    assert rc == 0
    payload = cli.summarize(site, 0.01)
    s = payload["summary"]
    assert s["pages"] == 1 and s["pages_with_og"] == 1
    # og:image:width / og:image:secure_url are NOT og:image tags (exact match)
    assert s["og_tags_checked"] == 3
    assert s["findings"] == 0 and s["by_law"] == {} and s["clean"] is True
    # host-independent absolute mapping + page-relative resolution
    verdicts = [r["verdict"] for r in payload["pages"][0]["records"]]
    assert verdicts == ["ok", "ok", "ok"]


def test_t3_laws_exact(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _asset(site, "trunc.png", png(4, 4)[:16])   # signature+len+IHDR, no dims
    _asset(site, "small.webp", webp(600, 314))  # below both guideline dims
    _asset(site, "poster.webp", webp(1280, 720))  # 16:9 over 1.9048 guidance
    _page(site, "index.html",
          _og("/media/gone.webp"),      # root-relative, file absent -> H1
          _og("trunc.png"),             # undecidable -> H2
          _og("small.webp"),            # below_guideline -> H3
          _og("poster.webp"))           # aspect_mismatch -> H4
    rc = cli.main(["--root", str(site)])
    assert rc == 1
    payload = cli.summarize(site, 0.01)
    s = payload["summary"]
    assert s["by_law"] == {"aspect_mismatch": 1, "below_guideline": 1,
                          "dims_undecidable": 1, "og_asset_missing": 1}
    assert s["og_tags_checked"] == 4 and s["findings"] == 4
    f = {x["law"] if "law" in x else x["verdict"]: x for x in payload["findings"]}
    assert f["og_asset_missing"]["og_image"] == "/media/gone.webp"
    assert f["aspect_mismatch"]["rel_deviation"] == pytest.approx(0.066667, abs=1e-5)
    assert f["aspect_mismatch"]["actual_wh"] == [1280, 720]
    assert f["below_guideline"]["actual_wh"] == [600, 314]
    # tolerance law: 6% deviation passes at 0.07
    assert cli.summarize(site, 0.07)["summary"]["by_law"] == {
        "below_guideline": 1, "dims_undecidable": 1, "og_asset_missing": 1}


def test_t4_determinism_order_and_advisory(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _asset(site, "x.png", png(1200, 630))
    _asset(site, "y.webp", webp(1200, 630))
    _page(site, "a.html", _og("x.png"), _og("y.webp"))       # 2 tags, ordered
    _page(site, "b.html", '<meta content="x.png" property="og:image">')
    _page(site, "c.html", '<meta name="description" content="no og here">')
    p1 = cli.summarize(site, 0.01)
    p2 = cli.summarize(site, 0.01)
    assert p1 == p2
    assert cli.render_md(p1, "T") == cli.render_md(p2, "T")
    s = p1["summary"]
    assert s["og_tags_checked"] == 3 and s["og_meta_absent"] == 1
    # c.html advisory is rc-neutral
    assert any(a["page"] == "c.html" and a["law"] == "og_meta_absent"
               for a in p1["advisories"])
    assert s["pages_with_og"] == 2
    # document order preserved within a page
    lines = [r["line"] for r in p1["pages"][0]["records"]]
    assert lines == sorted(lines)


def test_t5_outputs_schema_parity_rc(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _asset(site, "good.png", png(1200, 630))
    _page(site, "clean.html", _og("good.png"))
    _page(site, "dirty.html", _og("poster.webp") if False else
          _og("https://example.com/absent.webp"))
    md_out = tmp_path / "audit.md"
    js_out = tmp_path / "audit.json"
    rc = cli.main(["--root", str(site), "--md-out", str(md_out),
                   "--json-out", str(js_out)])
    assert rc == 1
    md = md_out.read_text()
    payload = json.loads(js_out.read_text())
    assert payload["schema"] == "l3-portfolio/open-graph-image-dims/v1"
    assert payload["guideline"] == [1200, 630]
    s = payload["summary"]
    # totals parity: every record accounted for exactly once
    assert sum(len(r["records"]) for r in payload["pages"]) == s["og_tags_checked"]
    assert len(payload["findings"]) == s["findings"]
    assert "|page|line|law|og:image|actual|dev|" in md
    assert "## Per-page rollup" in md and "FINDINGS" in md
    # clean-only tree flips rc to 0
    site2 = tmp_path / "site2"
    site2.mkdir()
    _asset(site2, "good.png", png(1200, 630))
    _page(site2, "clean.html", _og("good.png"))
    assert cli.main(["--root", str(site2)]) == 0
