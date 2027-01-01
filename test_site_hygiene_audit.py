import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from site_hygiene_audit import audit_site

MANIFEST = [{
    "slug": "demo-30s", "mp4": "demo-30s.mp4", "poster": "demo-30s.webp",
    "duration_s": 30.0,
}]

GOOD_PAGE = """
<html><head><script type="application/ld+json">
{"@type": "VideoObject", "contentUrl": "https://example.com/media/videos/demo-30s.mp4",
 "thumbnailUrl": "https://example.com/media/videos/demo-30s.webp", "duration": "PT30S"}
</script></head><body>
<video src="media/videos/demo-30s.mp4" poster="media/videos/demo-30s.webp"></video>
<div class="table-scroll"><table><tr><td>x</td></tr></table></div>
</body></html>"""

GOOD_SIZES = {"site/media/videos/demo-30s.webp": 30_000,
              "site/media/videos/demo-30s.mp4": 600_000,
              "site/demo.html": 50_000}


def test_good_page_is_ok():
    out = audit_site({"demo.html": GOOD_PAGE}, MANIFEST, GOOD_SIZES)
    assert out == {"findings": [], "counts": {}, "pages": 1,
                   "manifest_entries": 1, "ok": True}


def test_poster_laws():
    page = GOOD_PAGE.replace('poster="media/videos/demo-30s.webp"', "")
    assert "video_missing_poster" in audit_site(
        {"demo.html": page}, MANIFEST, GOOD_SIZES)["counts"]
    page = GOOD_PAGE.replace('poster="media/videos/demo-30s.webp"',
                             'poster="media/videos/demo-30s.jpg"')
    assert "poster_not_webp" in audit_site(
        {"demo.html": page}, MANIFEST, GOOD_SIZES)["counts"]
    big = {**GOOD_SIZES, "site/media/videos/demo-30s.webp": 300_000}
    assert "poster_over_budget" in audit_site(
        {"demo.html": GOOD_PAGE}, MANIFEST, big)["counts"]
    big_mp4 = {**GOOD_SIZES, "site/media/videos/demo-30s.mp4": 1_300_000}
    assert "mp4_over_budget" in audit_site(
        {"demo.html": GOOD_PAGE}, MANIFEST, big_mp4)["counts"]


def test_videoobject_parity_laws():
    page = GOOD_PAGE.replace('"duration": "PT30S"', '"duration": "PT45S"')
    assert "videoobject_duration_off" in audit_site(
        {"demo.html": page}, MANIFEST, GOOD_SIZES)["counts"]
    page = GOOD_PAGE.replace("demo-30s.webp", "other.webp")
    assert "videoobject_thumbnail_mismatch" in audit_site(
        {"demo.html": page}, MANIFEST, GOOD_SIZES)["counts"]
    page = GOOD_PAGE.replace(
        '<script type="application/ld+json">', '<script type="text/plain">')
    assert "videoobject_missing" in audit_site(
        {"demo.html": page}, MANIFEST, GOOD_SIZES)["counts"]


def test_table_scroll_html_budget_and_air_gap():
    page = GOOD_PAGE.replace('<div class="table-scroll">', "<div>")
    assert "table_not_scroll_wrapped" in audit_site(
        {"demo.html": page}, MANIFEST, GOOD_SIZES)["counts"]
    big_html = {**GOOD_SIZES, "site/demo.html": 93_000}
    assert "html_over_budget" in audit_site(
        {"demo.html": GOOD_PAGE}, MANIFEST, big_html)["counts"]
    page = GOOD_PAGE.replace("</body>", "<p>Consulting services.</p></body>")
    assert "consulting_copy" in audit_site(
        {"demo.html": page}, MANIFEST, GOOD_SIZES)["counts"]


def test_validation():
    with pytest.raises(ValueError):
        audit_site({}, MANIFEST, GOOD_SIZES)
    with pytest.raises(ValueError):
        audit_site({"demo.html": GOOD_PAGE}, [], GOOD_SIZES)
    with pytest.raises(ValueError):
        audit_site({"demo.html": 42}, MANIFEST, GOOD_SIZES)
