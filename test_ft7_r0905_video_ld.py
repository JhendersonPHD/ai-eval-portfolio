import json
from datetime import date, datetime, timezone

import pytest

from ft7_r0905_video_ld import (
    VideoLdError, build_video_object, build_videos, format_duration,
    normalize_upload_date, parse_duration, render_markdown,
    to_json_ld_script,
)

TODAY = date(2027, 1, 2)
GOOD = dict(name="Eval demo walkthrough", upload_date="2026-12-20",
            duration=95, thumbnail_url="https://example.com/thumb.jpg",
            content_url="https://example.com/video.mp4")


def test_duration_round_trip_and_format():
    assert parse_duration("PT1H2M3.5S") == 3723.5
    assert parse_duration(95) == 95.0
    assert format_duration(95) == "PT1M35S"
    assert format_duration(3600) == "PT1H0M"
    assert format_duration(3723.5) == "PT1H2M3.5S"
    assert format_duration("PT45S") == "PT45S"
    with pytest.raises(VideoLdError):
        parse_duration("PT")
    with pytest.raises(VideoLdError):
        format_duration(0)


def test_upload_date_normalization():
    assert normalize_upload_date("2026-12-20", today=TODAY) == \
        "2026-12-20T00:00:00Z"
    assert normalize_upload_date("2026-12-20T03:00:00+02:00", today=TODAY) == \
        "2026-12-20T01:00:00Z"
    assert normalize_upload_date(datetime(2026, 12, 20, tzinfo=timezone.utc),
                                 today=TODAY) == "2026-12-20T00:00:00Z"
    with pytest.raises(VideoLdError):
        normalize_upload_date("2027-01-03", today=TODAY)


def test_build_video_object():
    node = build_video_object(**GOOD, today=TODAY)
    assert node["@type"] == "VideoObject"
    assert node["duration"] == "PT1M35S"
    assert node["uploadDate"] == "2026-12-20T00:00:00Z"
    assert list(node)[:2] == ["@context", "@type"]
    with pytest.raises(VideoLdError):
        build_video_object(**{**GOOD, "content_url": None}, today=TODAY)
    with pytest.raises(VideoLdError):
        build_video_object(**{**GOOD, "thumbnail_url": "https://example.com/t.txt"},
                           today=TODAY)
    with pytest.raises(VideoLdError):
        build_video_object(**{**GOOD, "thumbnail_url": "http://example.com/t.jpg"},
                           today=TODAY)
    with pytest.raises(VideoLdError):
        build_video_object(**{**GOOD, "name": "GlassThorn intro"}, today=TODAY)


def test_build_videos_and_script():
    nodes = build_videos([{**GOOD, "description": "Walkthrough </script> demo"},
                          {**GOOD, "name": "Second", "duration": "PT30S",
                           "embed_url": "https://example.com/embed/1"}],
                         today=TODAY)
    assert len(nodes) == 2 and nodes[1]["duration"] == "PT30S"
    script = to_json_ld_script(nodes)
    assert script.startswith('<script type="application/ld+json">')
    assert "</script>" in script and "<\\/script>" in script  # escaped inner close
    parsed = json.loads(script.split("\n", 1)[1].rsplit("\n</script>", 1)[0])
    assert parsed[0]["name"] == "Eval demo walkthrough"
    with pytest.raises(VideoLdError):
        build_videos([{**GOOD, "duration": 10, "content_url": None}], today=TODAY)  # no media URL
