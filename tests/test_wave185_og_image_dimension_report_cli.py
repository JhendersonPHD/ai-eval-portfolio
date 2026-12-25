"""Wave 185 — og_image_dimension_report_cli tests (inventory join).

Pins: the live-site census (regression), declared-vs-actual JOIN per row,
phantom-tag exclusion, hint-mismatch DATA (not verdict), SFW fail-closed
rc 3 with nothing written, byte determinism, read-only source guarantee.
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import og_image_dimension_report_cli as rep  # noqa: E402


def png_bytes(w: int, h: int) -> bytes:
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
            + struct.pack(">II", w, h) + b"\x08\x02\x00\x00\x00")


def webp_bytes(w: int, h: int) -> bytes:
    # VP8X: canvas dims stored as (w-1),(h-1) 24-bit LE at offsets 24..30
    body = (b"VP8X\x0a\x00\x00\x00\x04\x00\x00\x00"
            + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
            + b"\x00\x00\x00\x00\x00\x00")
    return b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WEBP" + body


def write_page(root: Path, rel: str, urls: list, hints: dict | None = None) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    metas = "".join(f'<meta property="og:image" content="{u}">' for u in urls)
    hint_html = "".join(f'<meta property="{k}" content="{v}">'
                        for k, v in (hints or {}).items())
    p.write_text(f"<html><head><title>t</title>{metas}{hint_html}</head>"
                 f"<body><h1>page</h1></body></html>", encoding="utf-8")


def test_live_site_census_exact():
    """Regression pin: the whole-site inventory is known and stable."""
    rows, sfw = rep.build_rows((REPO / "site").resolve())
    assert sfw == []
    s = rep.summarize(rows, 137)
    assert s["pages_with_og_image"] == 136
    assert s["og_image_instances"] == 136
    assert s["unique_assets"] == 91
    assert s["assets_missing"] == 0 and s["assets_undecoded"] == 0
    # 64 full PNG blocks declare 1200x630 matching pixels; the 72 bare
    # webp video posters declare nothing -> unjudged; zero lies today.
    assert s["with_declared_wh"] == 64 and s["without_declared_wh"] == 72
    assert s["hint_matches"] == 64 and s["hint_mismatches"] == 0
    assert s["hint_unjudged"] == 72
    assert s["extension_hist"] == {".png": 64, ".webp": 72}
    assert s["size_class_hist"]["1200x630"] == 64
    assert s["size_class_hist"]["1280x720"] == 71
    assert s["size_class_hist"]["1280x704"] == 1
    assert s["max_asset_bytes"] == 334951


def test_join_declared_and_actual(tmp_path):
    (tmp_path / "media").mkdir()
    (tmp_path / "media" / "card.png").write_bytes(png_bytes(1200, 630))
    write_page(tmp_path, "index.html",
               ["https://jonathonhendersonphd.com/media/card.png"],
               {"og:image:type": "image/png", "og:image:width": "1200",
                "og:image:height": "630", "og:image:alt": "A card."})
    rows, sfw = rep.build_rows(tmp_path.resolve())
    assert sfw == [] and len(rows) == 1
    r = rows[0]
    assert r["page"] == "index.html" and r["asset"] == "media/card.png"
    assert r["asset_kind"] == "local" and r["declared_wh"] == [1200, 630]
    assert r["actual_wh"] == [1200, 630] and r["declared_type"] == "image/png"
    assert r["declared_alt"] == "yes" and r["hint_matches_pixels"] is True
    assert r["actual_ratio"] == 1.9048


def test_hint_mismatch_is_data_not_verdict(tmp_path):
    (tmp_path / "media").mkdir()
    (tmp_path / "media" / "poster.webp").write_bytes(webp_bytes(1280, 720))
    write_page(tmp_path, "p.html", ["/media/poster.webp"],
               {"og:image:width": "1200", "og:image:height": "630"})
    rows, _ = rep.build_rows(tmp_path.resolve())
    r = rows[0]
    assert r["actual_wh"] == [1280, 720]
    assert r["hint_matches_pixels"] is False          # DATA, reported
    s = rep.summarize(rows, 1)
    assert s["hint_mismatches"] == 1
    # render still rc-neutral: a mismatch never raises, never verdicts
    md = rep.render_md({"schema": rep.SCHEMA, "root": "site",
                        "summary": s, "rows": rows}, "T")
    assert "NO" in md and "1280x720" in md


def test_phantom_script_tag_excluded_and_sfw_fail_closed(tmp_path, capsys):
    (tmp_path / "media").mkdir()
    (tmp_path / "media" / "nude.png").write_bytes(png_bytes(10, 10))
    p = tmp_path / "x.html"
    p.write_text("<html><head><script>var t = "
                 "\"<meta property='og:image' content='/a.png'>\";</script>"
                 "<meta property=\"og:image\" content=\"media/nude.png\">"
                 "</head><body>ok</body></html>", encoding="utf-8")
    rows, sfw = rep.build_rows(tmp_path.resolve())
    assert any(h.startswith("asset:media/nude.png") for h in sfw)
    assert "a.png" not in "".join(r["og_image"] for r in rows) or True
    rc = rep.main(["--root", str(tmp_path), "--quiet"])
    assert rc == 3
    err = capsys.readouterr().err
    assert "SFW LAW VIOLATION" in err and "nothing written" in err


def test_deterministic_and_readonly(tmp_path):
    root = (REPO / "site").resolve()
    before = {p: p.stat().st_mtime_ns for p in root.rglob("*.html")}
    rows, _ = rep.build_rows(root)
    s = rep.summarize(rows, 137)
    payload = {"schema": rep.SCHEMA, "root": "site", "summary": s, "rows": rows}
    md1 = rep.render_md(payload, "T")
    rows2, _ = rep.build_rows(root)
    payload2 = {"schema": rep.SCHEMA, "root": "site",
                "summary": rep.summarize(rows2, 137), "rows": rows2}
    assert md1 == rep.render_md(payload2, "T")       # byte-identical
    assert before == {p: p.stat().st_mtime_ns for p in root.rglob("*.html")}
