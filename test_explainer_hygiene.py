import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from explainer_hygiene import audit_explainer_page, build_videoobject, wrap_tables  # noqa: E402

ENTRY = {"slug": "demo-30s", "mp4": "demo-30s.mp4", "poster": "demo-30s.webp",
         "duration_s": 30.0, "title": "Demo (30-Second Explainer)",
         "description": "Synthetic demo.", "uploadDate": "2026-12-22"}
BASE = "https://example.com/"

GOOD_PAGE = """
<html><head><script type="application/ld+json">
{"@type": "VideoObject", "contentUrl": "https://example.com/media/videos/demo-30s.mp4",
 "thumbnailUrl": "https://example.com/media/videos/demo-30s.webp", "duration": "PT30S"}
</script></head><body>
<video src="media/videos/demo-30s.mp4" poster="media/videos/demo-30s.webp"></video>
<div class="table-scroll"><table><tr><td>x</td></tr></table></div>
</body></html>"""

def test_wrap_tables_wraps_bare_and_is_idempotent():
    bare = "<p>a</p><table><tr><td>x</td></tr></table><p>b</p>"
    wrapped = wrap_tables(bare)
    assert wrapped == ('<p>a</p><div class="table-scroll">'
                       '<table><tr><td>x</td></tr></table></div><p>b</p>')
    assert wrap_tables(wrapped) == wrapped  # idempotent
    assert wrap_tables(GOOD_PAGE) == GOOD_PAGE  # already wrapped

def test_wrap_tables_rejects_non_string():
    with pytest.raises(ValueError):
        wrap_tables(42)

def test_build_videoobject_from_manifest_entry():
    obj = build_videoobject(ENTRY, BASE)
    assert obj["@context"] == "https://schema.org" and obj["@type"] == "VideoObject"
    assert obj["contentUrl"] == "https://example.com/media/videos/demo-30s.mp4"
    assert obj["thumbnailUrl"] == "https://example.com/media/videos/demo-30s.webp"
    assert obj["duration"] == "PT30S" and obj["uploadDate"] == "2026-12-22"
    assert json.loads(json.dumps(obj)) == obj  # JSON-serializable
    minimal = build_videoobject({"slug": "s", "mp4": "s.mp4", "poster": "s.webp",
                                 "duration_s": 30.5}, "https://example.com")
    assert minimal["duration"] == "PT30.5S" and "description" not in minimal
    for bad in ({}, {**ENTRY, "duration_s": 0}, {**ENTRY, "duration_s": True}, "nope"):
        with pytest.raises(ValueError):
            build_videoobject(bad, BASE)

def test_audit_good_page_ok():
    assert audit_explainer_page(GOOD_PAGE, ENTRY) == {"findings": [], "ok": True}

def test_audit_flags_poster_videoobject_and_table():
    page = GOOD_PAGE.replace('poster="media/videos/demo-30s.webp"', "")
    assert "video_missing_poster" in [f["kind"] for f in audit_explainer_page(page, ENTRY)["findings"]]
    page = GOOD_PAGE.replace('"duration": "PT30S"', '"duration": "PT96.71S"')
    assert "videoobject_duration_off" in [f["kind"] for f in audit_explainer_page(page, ENTRY)["findings"]]
    page = GOOD_PAGE.replace('<div class="table-scroll">', "<div>")
    assert "table_not_scroll_wrapped" in [f["kind"] for f in audit_explainer_page(page, ENTRY)["findings"]]
    page = GOOD_PAGE.replace("demo-30s.mp4", "other.mp4")
    kinds = [f["kind"] for f in audit_explainer_page(page, ENTRY)["findings"]]
    assert "video_missing" in kinds and "videoobject_missing" in kinds

def test_audit_budget_and_air_gap():
    big = GOOD_PAGE + "<!--" + "x" * 92_000 + "-->"
    assert "html_over_budget" in [f["kind"] for f in audit_explainer_page(big, ENTRY)["findings"]]
    page = GOOD_PAGE.replace("</body>", "<p>Consulting services.</p></body>")
    assert "consulting_copy" in [f["kind"] for f in audit_explainer_page(page, ENTRY)["findings"]]
    with pytest.raises(ValueError):
        audit_explainer_page("", ENTRY)
    with pytest.raises(ValueError):
        audit_explainer_page(GOOD_PAGE, {"mp4": "x.mp4"})

def test_wrap_then_audit_roundtrip(tmp_path):
    bare = GOOD_PAGE.replace('<div class="table-scroll">', "<div>")
    fixed = wrap_tables(bare)
    assert audit_explainer_page(fixed, ENTRY)["ok"] is True
    (tmp_path / "fixed.html").write_text(fixed)  # tiny tmp_path fixture only
    assert (tmp_path / "fixed.html").stat().st_size < 90 * 1024
