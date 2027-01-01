import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from rss_feed_builder import (  # noqa: E402
    FeedError, build_feed, format_rfc822, parse_date, parse_feed,
    validate_channel, validate_item,
)

CHANNEL = {"title": "L3 Portfolio Case Studies",
           "link": "https://example.org/case-studies",
           "description": "Verified eval case studies."}
ITEMS = [
    {"title": "Older <Study> & Notes", "link": "https://example.org/older",
     "published_at": "2026-12-01", "description": "Older & <grounded>.",
     "categories": ["Benchmarks"]},
    {"title": "Newer Study", "link": "https://example.org/newer",
     "published_at": "2027-01-01T10:30:00Z",
     "enclosure": {"url": "https://example.org/demo.mp4", "type": "video/mp4",
                   "length": 12345}},
]


def test_build_feed_newest_first_escaped_and_round_trip():
    xml_out = build_feed(CHANNEL, ITEMS)
    assert xml_out.startswith("<?xml version='1.0' encoding='utf-8'?>")
    assert xml_out.index("Newer Study") < xml_out.index("Older")
    assert "Older &lt;Study&gt; &amp; Notes" in xml_out
    assert "<pubDate>Fri, 01 Jan 2027 10:30:00 GMT</pubDate>" in xml_out
    assert '<enclosure url="https://example.org/demo.mp4" type="video/mp4" length="12345" />' in xml_out
    parsed = parse_feed(xml_out)
    assert parsed["channel"]["link"] == CHANNEL["link"]
    assert [i["title"] for i in parsed["items"]] == ["Newer Study", "Older <Study> & Notes"]
    assert parsed["items"][1]["description"] == "Older & <grounded>."
    assert build_feed(CHANNEL, ITEMS, max_items=1).count("<item>") == 1


def test_date_parsing_and_rfc822():
    assert format_rfc822("2026-12-01") == "Tue, 01 Dec 2026 00:00:00 GMT"
    assert format_rfc822("2027-01-01T12:00:00+02:00") == "Fri, 01 Jan 2027 10:00:00 GMT"
    assert parse_date("2027-01-01").tzinfo is not None
    for bad in ("2027-02-30", "01/01/2027", "2027-01-01 25:00", 42, None):
        with pytest.raises(FeedError):
            parse_date(bad)


def test_validation_rules():
    assert validate_channel({**CHANNEL, "language": "en-US"})["language"] == "en-US"
    assert validate_item(ITEMS[0])["guid"] == ITEMS[0]["link"]
    for bad_channel in ({**CHANNEL, "link": "http://example.org"},
                        {**CHANNEL, "title": "GlassThorn feed"},
                        {**CHANNEL, "language": "english"}, "nope"):
        with pytest.raises(FeedError):
            validate_channel(bad_channel)
    for bad_item in ({**ITEMS[0], "published": False},
                     {**ITEMS[0], "link": "http://example.org/x"},
                     {**ITEMS[0], "categories": ["L2 set"]},
                     {**ITEMS[0], "enclosure": {"url": "https://example.org/a",
                                                "type": "video/mp4", "length": -1}},
                     {k: v for k, v in ITEMS[0].items() if k != "published_at"}):
        with pytest.raises(FeedError):
            validate_item(bad_item)
    with pytest.raises(FeedError):
        build_feed(CHANNEL, ITEMS, max_items=0)
    with pytest.raises(FeedError):
        parse_feed("<rss></rss>")
    with pytest.raises(FeedError):
        parse_feed("not xml")


def test_empty_feed_and_guid_permalink_flag():
    empty = build_feed(CHANNEL, [])
    assert "<item>" not in empty and "<lastBuildDate>" not in empty
    custom = build_feed(CHANNEL, [{**ITEMS[0], "guid": "urn:example:older"}])
    assert '<guid isPermaLink="false">urn:example:older</guid>' in custom
