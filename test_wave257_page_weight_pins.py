"""Wave 257 pins — scripts/check_page_weight.py (page-weight & image-dimension
budget checker).

Every rule gets a red fixture AND a green fixture in a tiny ``tmp_path`` site:
missing width/height (with and without an aspect-ratio escape), missing alt
(``alt=""`` passes), oversized bytes, oversized pixels, declared-vs-intrinsic
mismatch, missing local file, srcset handling, external/data refs skipped,
page-weight budget, deterministic ordering, and CLI exit codes (0 clean /
2 violations / --json parses). Plus one real-site smoke (49 pages, budgets
default).
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "scripts"))

import check_page_weight as cpw  # noqa: E402


def png(path: Path, w: int, h: int, pad_bytes: int = 0) -> None:
    """Minimal real PNG (IHDR only) of w x h, optionally padded so the file
    exceeds a byte budget."""
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    body = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + struct.pack(">I", 0)
    path.write_bytes(body + b"\x00" * pad_bytes)


@pytest.fixture
def site(tmp_path: Path) -> Path:
    d = tmp_path / "site"
    (d / "media").mkdir(parents=True)
    return d


def run(site: Path, html: str, name: str = "page.html", **kw):
    (site / name).write_text(html, encoding="utf-8")
    opts = {"max_image_kb": 256, "max_dim_px": 1920, "max_page_kb": 20480}
    opts.update(kw)
    violations, stats = cpw.check_site(site, **opts)
    return violations, stats


# ---------------------------------------------------------------------------
# L1 — img dimension reservation (CLS law)
# ---------------------------------------------------------------------------
def test_missing_width_height_is_a_violation(site):
    png(site / "media" / "a.png", 100, 50)
    v, _ = run(site, '<img src="media/a.png" alt="x">')
    assert [x["rule"] for x in v] == ["img_missing_dimensions"]


def test_width_height_matching_intrinsic_is_clean(site):
    png(site / "media" / "a.png", 100, 50)
    v, _ = run(site, '<img src="media/a.png" alt="x" width="100" height="50">')
    assert v == []


def test_aspect_ratio_escape_hatch_passes(site):
    png(site / "media" / "a.png", 100, 50)
    v, _ = run(site, '<img src="media/a.png" alt="x" style="aspect-ratio:2/1">')
    assert v == []


def test_declared_dimensions_mismatching_intrinsic_flagged(site):
    png(site / "media" / "a.png", 100, 50)
    v, _ = run(site, '<img src="media/a.png" alt="x" width="640" height="480">')
    assert [x["rule"] for x in v] == ["img_dimension_mismatch"]
    assert "100x50" in v[0]["detail"]


# ---------------------------------------------------------------------------
# L2 — alt text
# ---------------------------------------------------------------------------
def test_missing_alt_flagged_empty_alt_passes(site):
    png(site / "media" / "a.png", 10, 10)
    v, _ = run(site, '<img src="media/a.png" width="10" height="10">')
    assert [x["rule"] for x in v] == ["img_missing_alt"]
    v2, _ = run(site, '<img src="media/a.png" alt="" width="10" height="10">')
    assert v2 == []


# ---------------------------------------------------------------------------
# L3 — byte & pixel budgets
# ---------------------------------------------------------------------------
def test_oversized_bytes_flagged(site):
    png(site / "media" / "big.png", 100, 100, pad_bytes=300 * 1024)
    v, _ = run(site, '<img src="media/big.png" alt="x" width="100" height="100">',
               max_image_kb=256)
    assert [x["rule"] for x in v] == ["img_oversized_bytes"]


def test_oversized_pixels_flagged(site):
    png(site / "media" / "wide.png", 3000, 800)
    v, _ = run(site, '<img src="media/wide.png" alt="x" width="3000" height="800">',
               max_dim_px=1920)
    assert [x["rule"] for x in v] == ["img_oversized_pixels"]


# ---------------------------------------------------------------------------
# L4 — missing files, srcset, external refs
# ---------------------------------------------------------------------------
def test_missing_local_file_flagged(site):
    v, _ = run(site, '<img src="media/nope.png" alt="x" width="10" height="10">')
    assert [x["rule"] for x in v] == ["media_missing_on_disk"]


def test_srcset_first_url_is_checked(site):
    png(site / "media" / "a.png", 100, 50)
    png(site / "media" / "b.png", 100, 50)
    v, _ = run(site,
               '<img srcset="media/b.png 2x, media/a.png 1x" src="media/a.png" '
               'alt="x" width="100" height="50">')
    assert v == []  # both files exist, declared dims match, alt present
    # srcset-only img (no src): the FIRST srcset URL drives the file check
    (site / "media" / "a.png").unlink()
    v2, _ = run(site,
                '<img srcset="media/b.png 2x, media/gone.png 1x" '
                'alt="x" width="100" height="50">')
    assert [x["rule"] for x in v2] == []  # first URL (b.png) exists
    v3, _ = run(site,
                '<img srcset="media/gone.png 1x" alt="x" width="100" height="50">')
    assert [x["rule"] for x in v3] == ["media_missing_on_disk"]


# ---------------------------------------------------------------------------
# L5 — page-weight budget
# ---------------------------------------------------------------------------
def test_page_weight_over_budget_flagged(site):
    png(site / "media" / "a.png", 100, 100, pad_bytes=500 * 1024)
    v, _ = run(site, '<img src="media/a.png" alt="x" width="100" height="100">',
               max_page_kb=100, max_image_kb=1024)
    assert [x["rule"] for x in v] == ["page_weight_over_budget"]


# ---------------------------------------------------------------------------
# L6 — determinism + CLI contract
# ---------------------------------------------------------------------------
def test_violation_order_is_deterministic(site):
    png(site / "media" / "a.png", 10, 10)
    html = ('<img src="media/a.png" width="10" height="10">'
            '<img src="media/gone.png" alt="x" width="10" height="10">')
    v1, s1 = run(site, html, name="one.html")
    v2, s2 = run(site, html, name="one.html")
    assert [dict(x) for x in v1] == [dict(x) for x in v2]
    assert s1 == s2


def test_cli_exit_codes_and_json(site, capsys):
    png(site / "media" / "a.png", 10, 10)
    rc_clean = cpw.main(["--site-dir", str(site)])
    (site / "bad.html").write_text('<img src="media/a.png">')
    rc_bad = cpw.main(["--site-dir", str(site)])
    assert rc_clean == 0
    assert rc_bad == 2
    capsys.readouterr()  # flush the two human-mode runs above
    cpw.main(["--site-dir", str(site), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert report["pages_checked"] == 1  # only bad.html exists in this fixture
    assert report["violation_count"] >= 1
    assert set(report["budgets"]) == {"max_image_kb", "max_dim_px", "max_page_kb"}


# ---------------------------------------------------------------------------
# L7 — real-site smoke
# ---------------------------------------------------------------------------
def test_real_site_smoke():
    violations, stats = cpw.check_site(cpw.DEFAULT_SITE)
    assert len(stats) == 49  # every site page accounted for
    assert all(s["asset_kb"] >= 0 for s in stats)
    rules = {v["rule"] for v in violations}
    assert rules <= {
        "img_missing_dimensions", "img_missing_alt", "img_oversized_bytes",
        "img_oversized_pixels", "img_dimension_mismatch", "media_missing_on_disk",
        "page_weight_over_budget",
    }