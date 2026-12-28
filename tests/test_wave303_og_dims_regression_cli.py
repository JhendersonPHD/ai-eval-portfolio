"""Wave 218 — og_dims_regression_cli tests (baseline-vs-now diff laws).

Pins: R1 surplus / R2 removal / R3 match->mismatch / R4 area drop / R5
coverage drop, clean-diff rc 0, missing baseline -> note + rc 0, rc 2 on
corrupt baseline and missing root, rc 3 fail-closed (banned token page,
banned tree path) with nothing written, byte determinism, page_status
worst-wins, the live W185 baseline diff (regression pin of today's truth).
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import og_dims_regression_cli as reg  # noqa: E402
import og_image_dimension_report_cli as rep  # noqa: E402


def png_bytes(w: int, h: int) -> bytes:
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
            + struct.pack(">II", w, h) + b"\x08\x02\x00\x00\x00")


def webp_bytes(w: int, h: int) -> bytes:
    body = (b"VP8X\x0a\x00\x00\x00\x04\x00\x00\x00"
            + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
            + b"\x00\x00\x00\x00\x00\x00")
    return b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WEBP" + body


def write_page(root: Path, rel: str, urls: list,
               hints: dict | None = None) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    metas = "".join(f'<meta property="og:image" content="{u}">' for u in urls)
    hint_html = "".join(f'<meta property="{k}" content="{v}">'
                        for k, v in (hints or {}).items())
    p.write_text(f"<html><head><title>t</title>{metas}{hint_html}</head>"
                 f"<body><h1>page</h1></body></html>", encoding="utf-8")


def make_site(root: Path) -> None:
    (root / "media").mkdir(parents=True, exist_ok=True)
    (root / "media" / "card.png").write_bytes(png_bytes(1200, 630))
    write_page(root, "index.html", ["/media/card.png"],
               {"og:image:width": "1200", "og:image:height": "630"})


def payload_for(root: Path) -> dict:
    rows, sfw = rep.build_rows(root)
    assert sfw == []
    pages = sum(1 for p in root.rglob("*.html") if p.is_file())
    return {"schema": rep.SCHEMA, "tool": "og-image-dimension-report",
            "root": root.name, "rows": rows,
            "summary": rep.summarize(rows, pages)}


def disk_pages(root: Path) -> list:
    return sorted(p.relative_to(root).as_posix()
                  for p in root.rglob("*.html") if p.is_file())


# ------------------------------------------------------------------ unit laws

def test_clean_diff_no_findings(tmp_path):
    make_site(tmp_path / "s")
    inv = payload_for((tmp_path / "s").resolve())
    payload = reg.build_diff(inv, inv, disk_pages((tmp_path / "s").resolve()))
    assert payload["findings"] == []
    assert payload["summary"]["errors"] == 0
    assert payload["summary"]["advisories"] == 0


def test_r3_match_to_mismatch_and_r4_area_drop(tmp_path):
    s = tmp_path / "s"
    make_site(s)
    base = payload_for(s.resolve())
    # og:image swapped to a smaller misdeclared video poster
    (s / "media" / "poster.webp").write_bytes(webp_bytes(832, 480))
    write_page(s, "index.html", ["/media/poster.webp"],
               {"og:image:width": "1200", "og:image:height": "630"})
    cur = payload_for(s.resolve())
    payload = reg.build_diff(base, cur, disk_pages(s.resolve()))
    laws = {(f["law"], f["page"]) for f in payload["findings"]}
    assert ("R3", "index.html") in laws
    assert ("R4", "index.html") in laws
    assert payload["summary"]["errors"] == 1  # only R3 errors


def test_r2_page_removed_with_og(tmp_path):
    s = tmp_path / "s"
    make_site(s)
    write_page(s, "extra.html", ["/media/card.png"],
               {"og:image:width": "1200", "og:image:height": "630"})
    base = payload_for(s.resolve())
    (s / "extra.html").unlink()
    cur = payload_for(s.resolve())
    payload = reg.build_diff(base, cur, disk_pages(s.resolve()))
    assert any(f["law"] == "R2" and f["page"] == "extra.html"
               for f in payload["findings"])


def test_r1_no_og_surplus_and_r5_coverage(tmp_path):
    s = tmp_path / "s"
    make_site(s)
    base = payload_for(s.resolve())
    # new cardless page -> no-og count 1 > baseline tolerance 0
    write_page(s, "lab-new.html", [])
    cur = payload_for(s.resolve())
    payload = reg.build_diff(base, cur, disk_pages(s.resolve()))
    r1 = [f for f in payload["findings"] if f["law"] == "R1"]
    assert len(r1) == 1 and r1[0]["severity"] == "error"
    assert "`lab-new.html`" in r1[0]["detail"]
    assert any(f["law"] == "R5" for f in payload["findings"])


def test_page_status_worst_wins():
    rows = [
        {"page": "a.html", "hint_matches_pixels": False},
        {"page": "a.html", "hint_matches_pixels": True},
        {"page": "b.html", "hint_matches_pixels": True},
        {"page": "b.html", "hint_matches_pixels": None},
        {"page": "c.html", "hint_matches_pixels": None},
    ]
    assert reg.page_status(rows) == {"a.html": "mismatch",
                                     "b.html": "match",
                                     "c.html": "unknown"}


# ----------------------------------------------------------------- main + rc

def test_main_clean_rc0(tmp_path):
    s = tmp_path / "s"
    make_site(s)
    base_f = tmp_path / "baseline.json"
    base_f.write_text(json.dumps(payload_for(s.resolve())), encoding="utf-8")
    md, js = tmp_path / "out.md", tmp_path / "out.json"
    rc = reg.main(["--site", str(s), "--baseline", str(base_f),
                   "--md-out", str(md), "--json-out", str(js), "--quiet"])
    assert rc == 0
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["schema"] == reg.SCHEMA and payload["findings"] == []
    assert "no regressions vs baseline" in md.read_text(encoding="utf-8")


def test_main_missing_baseline_rc0_note(tmp_path):
    s = tmp_path / "s"
    make_site(s)
    md = tmp_path / "out.md"
    rc = reg.main(["--site", str(s),
                   "--baseline", str(tmp_path / "nope.json"),
                   "--md-out", str(md), "--quiet"])
    assert rc == 0
    assert "no baseline" in md.read_text(encoding="utf-8")


def test_main_corrupt_baseline_rc2(tmp_path):
    s = tmp_path / "s"
    make_site(s)
    bad = tmp_path / "bad.json"
    bad.write_text("this is not json {{{", encoding="utf-8")
    rc = reg.main(["--site", str(s), "--baseline", str(bad), "--quiet"])
    assert rc == 2


def test_main_wrong_shape_baseline_rc2(tmp_path):
    s = tmp_path / "s"
    make_site(s)
    bad = tmp_path / "shape.json"
    bad.write_text(json.dumps([1, 2, 3]), encoding="utf-8")
    rc = reg.main(["--site", str(s), "--baseline", str(bad), "--quiet"])
    assert rc == 2


def test_main_missing_root_rc2(tmp_path):
    rc = reg.main(["--site", str(tmp_path / "ghost"),
                   "--baseline", str(REPO / reg.DEFAULT_BASELINE), "--quiet"])
    assert rc == 2


def test_sfw_token_fail_closed_no_write(tmp_path):
    s = tmp_path / "s"
    make_site(s)
    base = payload_for(s.resolve())
    base_f = tmp_path / "baseline.json"
    base_f.write_text(json.dumps(base), encoding="utf-8")
    # a banned-vocabulary page ships into the SFW site
    write_page(s, "pornographic.html", ["/media/card.png"],
               {"og:image:width": "1200", "og:image:height": "630"})
    md, js = tmp_path / "out.md", tmp_path / "out.json"
    rc = reg.main(["--site", str(s), "--baseline", str(base_f),
                   "--md-out", str(md), "--json-out", str(js), "--quiet"])
    assert rc == 3
    assert not md.exists() and not js.exists()


def test_banned_tree_output_rc3(tmp_path):
    s = tmp_path / "s"
    make_site(s)
    base_f = tmp_path / "baseline.json"
    base_f.write_text(json.dumps(payload_for(s.resolve())), encoding="utf-8")
    rc = reg.main(["--site", str(s), "--baseline", str(base_f),
                   "--md-out", "/home/jonathon/ZWork/leak.md", "--quiet"])
    assert rc == 3
    assert not Path("/home/jonathon/ZWork/leak.md").exists()


def test_deterministic_bytes(tmp_path):
    s = tmp_path / "s"
    make_site(s)
    base = payload_for(s.resolve())
    base_f = tmp_path / "baseline.json"
    base_f.write_text(json.dumps(base), encoding="utf-8")
    write_page(s, "second.html", ["/media/card.png"],
               {"og:image:width": "1200", "og:image:height": "630"})
    for name in ("a", "b"):
        rc = reg.main(["--site", str(s), "--baseline", str(base_f),
                       "--md-out", str(tmp_path / f"{name}.md"),
                       "--json-out", str(tmp_path / f"{name}.json"),
                       "--quiet"])
        assert rc == 0
    assert (tmp_path / "a.md").read_bytes() == (tmp_path / "b.md").read_bytes()
    assert (tmp_path / "a.json").read_bytes() == (tmp_path / "b.json").read_bytes()

def test_write_baseline_roundtrip(tmp_path):
    s = tmp_path / "s"
    make_site(s)
    base_f = tmp_path / "baseline.json"
    base_f.write_text(json.dumps(payload_for(s.resolve())), encoding="utf-8")
    write_page(s, "second.html", ["/media/card.png"],
               {"og:image:width": "1200", "og:image:height": "630"})
    rc = reg.main(["--site", str(s), "--baseline", str(base_f),
                   "--write-baseline", "--quiet"])
    assert rc == 0
    refreshed = json.loads(base_f.read_text(encoding="utf-8"))
    assert refreshed["schema"] == rep.SCHEMA
    assert "second.html" in {r["page"] for r in refreshed["rows"]}
    # diffing against the refreshed baseline is now clean
    rc2 = reg.main(["--site", str(s), "--baseline", str(base_f), "--quiet"])
    assert rc2 == 0


# ------------------------------------------------------------- live baseline

def test_live_diff_against_w185_baseline():
    """The 2026-12-28 truth: exactly the two known card swaps fire R3."""
    site = (REPO / "site").resolve()
    baseline = json.loads(
        (REPO / reg.DEFAULT_BASELINE).read_text(encoding="utf-8"))
    current, sfw, disk, _ = reg.current_inventory(site)
    assert sfw == []
    payload = reg.build_diff(baseline, current, disk)
    errs = {(f["law"], f["page"]) for f in payload["findings"]
            if f["severity"] == "error"}
    assert ("R3", "index.html") in errs
    assert ("R3", "mcp-firewall-scan-walkthrough.html") in errs
    assert payload["summary"]["errors"] == 2  # R1/R2 silent: no surplus
    rc = reg.main(["--site", str(REPO / "site"),
                   "--baseline", str(REPO / reg.DEFAULT_BASELINE), "--quiet"])
    assert rc == 1
