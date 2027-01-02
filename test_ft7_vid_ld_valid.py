import pytest

from ft7_vid_ld_valid import (
    VidLdValidError,
    check_html,
    check_video,
    check_videos,
    extract_videos,
    render_markdown,
)

_GOOD = {
    "@context": "https://schema.org",
    "@type": "VideoObject",
    "name": "Eval Lab Explainer",
    "description": "30-second explainer.",
    "uploadDate": "2027-01-01T12:00:00Z",
    "duration": "PT30S",
    "contentUrl": "https://example.com/video.mp4",
    "thumbnailUrl": "https://example.com/poster.jpg",
    "inLanguage": "en",
}


def test_good_and_each_issue():
    assert check_video(_GOOD) == {"ok": True, "issues": [], "warnings": [],
                                  "name": "Eval Lab Explainer"}
    bad = {**_GOOD, "@type": "Article", "uploadDate": "yesterday",
           "duration": "30 seconds", "thumbnailUrl": "poster.jpg"}
    assert check_video(bad)["issues"] == ["wrong_type", "bad_uploadDate",
                                           "bad_duration", "bad_thumbnailUrl"]
    assert check_video({"@type": "VideoObject"})["issues"] == [
        "missing_name", "missing_uploadDate", "missing_duration",
        "missing_content_url", "missing_thumbnailUrl"]
    assert check_video({**_GOOD, "duration": "PT0S"})["issues"] == ["bad_duration"]
    assert check_video({**_GOOD, "name": "GlassThorn Clip"})["issues"] == ["air_gap_name"]
    assert check_video({**_GOOD, "embedUrl": "https://example.com/e"})["ok"]


def test_batch_and_html_extraction():
    html = ('<script type="application/ld+json">'
            '{"@context": "https://schema.org", "@graph": ['
            '{"@type": "VideoObject", "name": "x"}, '
            '{"@type": "Person", "name": "y"}]}</script>')
    assert len(extract_videos(html)) == 1
    report = check_html(html)
    assert report["total"] == 1 and report["ok"] is False
    assert "| 0 | x | False |" in render_markdown(report)
    assert check_videos([_GOOD])["ok"] is True
    with pytest.raises(VidLdValidError):
        check_video("not-a-dict")
