"""W1581: explainer poster / VideoObject / mobile-CWV gate."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_explainer_posters_w1581 as chk  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://jonathonhendersonphd.com/"


def _vo(name="Explainer", duration="PT30S", thumb="media/p.webp", mp4="media/p.mp4"):
    return {"@context": "https://schema.org", "@type": "VideoObject",
            "name": name, "description": "30s explainer",
            "thumbnailUrl": BASE + thumb, "contentUrl": BASE + mp4,
            "uploadDate": "2026-12-31", "duration": duration}


def _site(tmp_path: Path, index_html: str, videos_html: str = "") -> Path:
    (tmp_path / "media").mkdir(exist_ok=True)
    (tmp_path / "media" / "p.webp").write_bytes(b"x" * 100)
    (tmp_path / "media" / "p.mp4").write_bytes(b"x")
    (tmp_path / "index.html").write_text(index_html)
    if videos_html:
        (tmp_path / "videos.html").write_text(videos_html)
    return tmp_path


def _index(vo) -> str:
    return ('<script type="application/ld+json">' + json.dumps(vo) + "</script>"
            '<video poster="media/p.webp" preload="none" controls playsinline '
            'width="1280" height="720" style="aspect-ratio:1280/720">'
            '<source src="media/p.mp4"></video>'
            '<div class="tw" tabindex="0" role="region" aria-label="t">'
            "<table><tr><td>x</td></tr></table></div>")


def test_live_site_is_clean():
    assert chk.check() == []
    r = subprocess.run([sys.executable, "scripts/check_explainer_posters_w1581.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_clean_fixture_passes(tmp_path):
    assert chk.check(_site(tmp_path, _index(_vo()))) == []


def test_missing_poster_file_and_unwrapped_table(tmp_path):
    html = _index(_vo()).replace('poster="media/p.webp"', 'poster="media/gone.webp"')
    html = html.replace('<div class="tw" tabindex="0" role="region" aria-label="t">', "<div>")
    issues = chk.check(_site(tmp_path, html))
    assert any("gone.webp" in i for i in issues)
    assert any("not inside focusable .tw" in i for i in issues)


def test_video_tag_needs_preload_and_dimensions(tmp_path):
    html = _index(_vo()).replace(' preload="none"', "").replace(
        ' width="1280" height="720" style="aspect-ratio:1280/720"', "")
    issues = chk.check(_site(tmp_path, html))
    assert any('preload="none"' in i for i in issues)
    assert any("width=" in i for i in issues)


def test_videos_catalog_parity_and_duration(tmp_path):
    catalog = [{"slug": "p", "mp4": "media/p.mp4", "poster": "media/p.webp",
                "width": 1280, "height": 720, "duration_s": 30.0}]
    videos = ('<script type="application/json" id="videos-catalog">'
              + json.dumps(catalog) + "</script>"
              '<script type="application/ld+json">'
              + json.dumps({"@context": "https://schema.org", "@graph": [
                  {"@type": "CollectionPage", "mainEntity": {
                      "itemListElement": [{"item": _vo()}]}}]}) + "</script>")
    assert chk.check(_site(tmp_path, _index(_vo()), videos)) == []
    bad = json.loads(json.dumps(catalog))
    bad[0]["duration_s"] = 45.0
    videos = videos.replace(json.dumps(catalog), json.dumps(bad))
    issues = chk.check(_site(tmp_path, _index(_vo()), videos))
    assert any("duration drift" in i for i in issues)


def test_html_budget_caps(tmp_path):
    site = _site(tmp_path, _index(_vo()))
    (site / "big.html").write_bytes(b"x" * (91 * 1024))
    assert any("big.html" in i and "not allowlisted" in i for i in chk.check(site))
    (site / "index.html").write_bytes(b"x" * (311 * 1024))
    assert any("index.html" in i and "over cap" in i for i in chk.check(site))

def test_nested_case_study_budget_and_static_video_poster(tmp_path):
    site = _site(tmp_path, _index(_vo()))
    sub = site / "case-studies"
    sub.mkdir()
    (sub / "big.html").write_bytes(b"x" * (91 * 1024))
    (sub / "page.html").write_text(
        '<video src="media/p.mp4" preload="none" width="1280" height="720"></video>')
    issues = chk.check(site)
    assert any("case-studies/big.html" in i and "not allowlisted" in i for i in issues)
    assert any("case-studies/page.html" in i and "missing poster" in i for i in issues)
    # JS-managed modal video (videos.html pattern) is exempt from poster law.
    (sub / "page.html").write_text(
        '<video data-js-managed="true" preload="none" width="1280" height="720"></video>')
    assert not any("page.html" in i for i in chk.check(site))
