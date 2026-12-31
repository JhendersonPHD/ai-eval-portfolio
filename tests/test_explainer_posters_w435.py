"""Wave 435: 30s explainer duration parity + site-wide table/video hygiene."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_explainer_posters_w1581 as chk  # noqa: E402

BASE = "https://jonathonhendersonphd.com/"


def _vo(name="30-Second Explainer: Demo", duration="PT30S", thumb="media/p.webp", mp4="media/p.mp4"):
    return {"@context": "https://schema.org", "@type": "VideoObject",
            "name": name, "description": "30s explainer",
            "thumbnailUrl": BASE + thumb, "contentUrl": BASE + mp4,
            "uploadDate": "2026-12-31", "duration": duration}


def _site(tmp_path: Path, index_html: str) -> Path:
    (tmp_path / "media").mkdir(exist_ok=True)
    (tmp_path / "media" / "p.webp").write_bytes(b"x" * 100)
    (tmp_path / "media" / "p.mp4").write_bytes(b"x")
    (tmp_path / "index.html").write_text(index_html)
    return tmp_path


def _index(vo) -> str:
    return ('<script type="application/ld+json">' + json.dumps(vo) + "</script>"
            '<video poster="media/p.webp" preload="none" controls playsinline '
            'width="1280" height="720" style="aspect-ratio:1280/720">'
            '<source src="media/p.mp4"></video>'
            '<div class="tw" tabindex="0" role="region" aria-label="t">'
            "<table><tr><td>x</td></tr></table></div>")


def test_live_site_clean_after_wave435():
    assert chk.check() == []


def test_30s_explainer_duration_drift(tmp_path):
    issues = chk.check(_site(tmp_path, _index(_vo(duration="PT45S"))))
    assert any("30-Second Explainer duration drift" in i for i in issues)
    assert chk.check(_site(tmp_path, _index(_vo(duration="PT30S")))) == []
    # Non-explainer titles are not duration-gated.
    assert chk.check(_site(tmp_path, _index(_vo(name="90-Second Showcase", duration="PT1M30S")))) == []


def test_single_quote_tw_wrapper_accepted(tmp_path):
    html = _index(_vo()).replace(
        '<div class="tw" tabindex="0" role="region" aria-label="t">',
        "<div class='tw' tabindex='0' role='region' aria-label='t'>")
    assert chk.check(_site(tmp_path, html)) == []


def test_site_wide_static_video_needs_preload_and_dims(tmp_path):
    html = _index(_vo()).replace(' preload="none"', "").replace(' width="1280" height="720"', "")
    issues = chk.check(_site(tmp_path, html))
    assert any('static <video> missing preload="none"' in i for i in issues)
    assert any("static <video> missing width=" in i for i in issues)
