"""Tests for asset_budget_linter.py (W253) — stdlib header probes + 5 laws.

Fixtures are tiny hand-built valid bytes written under pytest ``tmp_path``;
no real site files, no network, no clock. Six tests, driven through
``probe`` / ``lint`` / ``main`` so the assertions are observable behavior.
The fixture poster sits next to its manifest (as site/media/hooks does) so
manifest-relative path resolution is exercised the same way as production.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import asset_budget_linter as ab  # noqa: E402

PNG_2x3 = (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
           + struct.pack(">II", 2, 3) + b"\x08\x06\x00\x00\x00"
           + struct.pack(">I", 0) + b"\x00\x00\x00\x00")
GIF_4x5 = b"GIF89a" + struct.pack("<HH", 4, 5) + b"\x00" * 8
WEBP_VP8X_6x7 = (b"RIFF" + struct.pack("<I", 4 + 4 + 4 + 10) + b"WEBP"
                 + b"VP8X" + struct.pack("<I", 10) + b"\x00" * 4
                 + (5).to_bytes(3, "little") + (6).to_bytes(3, "little")
                 + b"\x00" * 4)
WEBP_VP8L_2x2 = (b"RIFF" + struct.pack("<I", 4 + 4 + 4 + 9) + b"WEBP"
                 + b"VP8L" + struct.pack("<I", 9) + b"\x2f"
                 + struct.pack("<I", (1 & 0x3FFF) | ((1 & 0x3FFF) << 14))
                 + b"\x00" * 4)
JPEG_8x6 = (b"\xff\xd8\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00"
            + b"\x01\x01\x00\x00\x01\x00\x01\x00\x00"
            + b"\xff\xc0" + struct.pack(">H", 17) + b"\x08"
            + struct.pack(">HH", 6, 8) + b"\x01\x11\x00" + b"\xff\xd9")


def site(root: Path, svg: str = '<svg viewBox="0 0 10 20" width="10" '
                                'height="20"/>', poster: bytes | None = None,
         manifest: list | None = None) -> Path:
    """Build root/site/media/{img.svg, videos/{manifest.json, poster.png}}."""
    media = root / "site" / "media"
    (media / "videos").mkdir(parents=True, exist_ok=True)
    (media / "img.svg").write_text(svg, encoding="utf-8")
    (media / "videos" / "poster.png").write_bytes(
        poster if poster is not None else PNG_2x3)
    (root / "reports").mkdir(exist_ok=True)
    entries = manifest if manifest is not None else [
        {"slug": "s1", "poster": "poster.png", "poster_bytes": len(PNG_2x3),
         "width": 2, "height": 3, "alt": "a poster"}]
    (media / "videos" / "manifest.json").write_text(json.dumps(entries),
                                                    encoding="utf-8")
    return root


def entry(**over) -> dict:
    base = {"slug": "s1", "poster": "poster.png",
            "poster_bytes": len(PNG_2x3), "width": 2, "height": 3,
            "alt": "a poster"}
    base.update(over)
    return {k: v for k, v in base.items() if v is not None}


def test_probe_png_gif_jpeg_webp_and_svg(tmp_path: Path) -> None:
    """Each header probe returns the encoded dims and fails closed on junk."""
    assert ab.probe_png(PNG_2x3) == (2, 3)
    assert ab.probe_gif(GIF_4x5) == (4, 5)
    assert ab.probe_jpeg(JPEG_8x6) == (8, 6)
    assert ab.probe_webp(WEBP_VP8X_6x7) == (6, 7)
    assert ab.probe_webp(WEBP_VP8L_2x2) == (2, 2)
    p = tmp_path / "a.png"
    p.write_bytes(PNG_2x3)
    assert ab.probe(p) == {"format": "png", "bytes": len(PNG_2x3),
                           "dims": (2, 3), "readable": True, "viewbox": False}
    assert ab.probe_png(PNG_2x3[:14]) is None              # truncated IHDR
    assert ab.probe_jpeg(b"\xff\xd8\xff\xd9") is None      # no SOF marker
    assert ab.probe_webp(b"RIFF\x00\x00\x00\x00WEBPXXXX") is None
    assert ab.probe_webp(WEBP_VP8L_2x2[:20] + b"\x00") is None  # no signature
    assert ab.probe_svg(b"<svg/>") is None                 # sized by nothing


def test_d1_oversized_asset_and_d2_header_unreadable(tmp_path: Path) -> None:
    """D1 fires only above --max-kib; D2 when bytes are not the image claimed."""
    fat = PNG_2x3 + b"\x00" * 4000          # valid PNG header, bloated body
    big = site(tmp_path / "big", poster=fat, manifest=[entry(poster_bytes=len(fat))])
    (big / "site" / "media" / "broken.png").write_bytes(b"\x89PNG\r\n\x1a\n"
                                                        + b"\x00" * 6)
    rep = ab.lint(big, "site/media/**/*", [], 2, ["site/media/**/manifest.json"])
    assert rep["law_counts"] == {"D1_oversized_asset": 1,
                                 "D2_header_unreadable": 1}
    by_asset = {f["law"]: f["asset"] for f in rep["findings"]}
    assert by_asset["D1_oversized_asset"].endswith("videos/poster.png")
    assert by_asset["D2_header_unreadable"].endswith("broken.png")
    d1 = next(f for f in rep["findings"] if f["law"] == "D1_oversized_asset")
    assert f"{len(fat)} bytes > budget 2 KiB" in d1["detail"]
    d2 = next(f for f in rep["findings"] if f["law"] == "D2_header_unreadable")
    assert "png header did not parse (14 bytes on disk)" in d2["detail"]
    assert [r["dims"] for r in rep["per_asset"]
            if r["path"].endswith("broken.png")] == [None]
    # raising the budget clears D1 but not D2: the header still will not parse
    assert ab.lint(big, "site/media/**/*", [], 900,
                   ["site/media/**/manifest.json"])["law_counts"] == {
                       "D2_header_unreadable": 1}


def test_d3_declared_bytes_drift(tmp_path: Path) -> None:
    """poster_bytes != on-disk size -> D3 naming both numbers and the delta."""
    root = site(tmp_path, manifest=[entry(poster_bytes=100)])
    rep = ab.lint(root, "site/media/**/*", [], 900,
                  ["site/media/**/manifest.json"])
    assert rep["law_counts"] == {"D3_declared_bytes_drift": 1}
    d = rep["findings"][0]
    assert f"poster_bytes=100 but 'poster.png' is {len(PNG_2x3)} bytes" \
        in d["detail"]
    assert "63.0% off" in d["detail"]


def test_d4_alt_missing_and_d5_dimension_mismatch(tmp_path: Path) -> None:
    """No alt + wrong dims on one entry -> both laws once; fixed -> zero."""
    root = site(tmp_path, manifest=[entry(alt=None, width=1920, height=1080)])
    rep = ab.lint(root, "site/media/**/*", [], 900,
                  ["site/media/**/manifest.json"])
    assert rep["law_counts"] == {"D4_alt_missing": 1, "D5_dimension_mismatch": 1}
    d5 = next(f for f in rep["findings"] if f["law"] == "D5_dimension_mismatch")
    assert "declares 1920x1080 but 'poster.png' header says 2x3" in d5["detail"]
    fixed = site(tmp_path / "b", manifest=[entry(alt_text="  a poster  ")])
    assert ab.lint(fixed, "site/media/**/*", [], 900,
                   ["site/media/**/manifest.json"])["law_counts"] == {}


def test_advisories_and_markdown(tmp_path: Path) -> None:
    """A1 attrs-only svg, A2 unreferenced file, A3 alt census; md renders."""
    root = site(tmp_path, svg='<svg width="30" height="40"/>')
    (root / "site" / "media" / "free.png").write_bytes(PNG_2x3)
    rep = ab.lint(root, "site/media/**/*", [], 900,
                  ["site/media/**/manifest.json"])
    assert rep["advisory_counts"] == {"A1_svg_no_viewBox": 1,
                                      "A2_orphan_asset": 2, "A3_alt_census": 1}
    assert next(a for a in rep["advisories"]
                if a["law"] == "A2_orphan_asset"
                and a["asset"].endswith("free.png"))["detail"] \
        == "no manifest entry references this file"
    assert "1/1 entries carry alt text" in next(
        a for a in rep["advisories"] if a["law"] == "A3_alt_census")["detail"]
    svg_rec = next(r for r in rep["per_asset"] if r["path"].endswith("img.svg"))
    assert svg_rec["dims"] == [30, 40] and svg_rec["viewbox"] is False
    assert rep["assets"] == 3 and rep["schema"] == ab.SCHEMA
    md = ab.to_md(rep)
    assert md.startswith("# Portfolio asset budget & manifest-alt linter")
    assert "|asset|fmt|bytes|dims|viewBox|" in md
    assert "assets=3 bytes=" in md


def test_cli_exit_codes_and_reports(tmp_path: Path,
                                    capsys: pytest.CaptureFixture) -> None:
    """rc2 + report files on findings; rc1 fail-closed; rc0 when clean."""
    root = site(tmp_path, manifest=[entry(poster_bytes=7)])
    assert ab.main(["--root", str(root), "--max-kib", "900",
                    "--md", "--quiet"]) == 2
    md = root / "reports" / "asset-budget-linter-audit.md"
    js = root / "reports" / "asset-budget-linter-audit.json"
    assert md.is_file() and js.is_file()
    assert "D3_declared_bytes_drift" in md.read_text(encoding="utf-8")
    assert json.loads(js.read_text(encoding="utf-8"))["schema"] == ab.SCHEMA
    assert ab.main(["--root", str(tmp_path / "nope")]) == 1
    assert ab.main(["--root", str(root), "--max-kib", "0"]) == 1
    assert ab.main(["--root", str(root), "--media-glob", "site/media/**/*.nope",
                    "--max-kib", "900"]) == 1
    assert ab.main(["--root", str(site(tmp_path / "c")), "--max-kib", "900",
                    "--manifest", "site/media/**/manifest.json",
                    "--quiet"]) == 0
    assert "must be positive" in capsys.readouterr().err
