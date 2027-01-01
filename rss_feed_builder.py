"""Static RSS 2.0 feed builder from verified case-study metadata (pure Python).

Builds a well-formed, XML-escaped ``<rss version="2.0">`` document with
ElementTree, so titles/descriptions need no manual escaping. Channel and
items require https links; item dates accept ISO dates/datetimes and are
emitted as RFC 822 ``pubDate`` in UTC, newest first. Items must be
published (``published`` defaults to True; explicit False is rejected).
Strict L3 air-gap on titles, descriptions and categories.
"""
import re
from datetime import date, datetime, timezone
from email.utils import format_datetime
from xml.etree import ElementTree as ET

SCHEMA = "l3-portfolio/rss-feed/v1"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?(\.\d+)?(Z|[+-]\d{2}:?\d{2})?$")
_URL_RE = re.compile(r"^https://\S+$")


class FeedError(ValueError):
    pass


def _air_gap(value, field):
    if isinstance(value, str) and re.search(r"\bL2\b|GlassThorn", value, re.I):
        raise FeedError(f"{field} breaks the strict L3 air-gap")


def _text_field(data, field, *, required=True):
    value = data.get(field)
    if value is None:
        if required:
            raise FeedError(f"{field} is required")
        return None
    if not isinstance(value, str) or not value.strip():
        raise FeedError(f"{field} must be a non-empty string")
    _air_gap(value, field)
    return value.strip()


def _https_field(data, field, *, required=True):
    value = _text_field(data, field, required=required)
    if value is not None and not _URL_RE.match(value):
        raise FeedError(f"{field} must be an https URL")
    return value


def parse_date(value):
    """Parse an ISO date/datetime (or date/datetime object) to aware UTC datetime."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = datetime(value.year, value.month, value.day)
    elif isinstance(value, str):
        text = value.strip()
        if _DATE_RE.match(text):
            try:
                parsed = datetime.fromisoformat(text)
            except ValueError:
                raise FeedError(f"published_at must be a real date: {value!r}")
        elif _DATETIME_RE.match(text):
            try:
                parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            except ValueError:
                raise FeedError(f"published_at must be a real datetime: {value!r}")
        else:
            raise FeedError("published_at must be YYYY-MM-DD or an ISO datetime")
    else:
        raise FeedError("published_at must be a date, datetime, or ISO string")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_rfc822(value):
    """Format a date/datetime/ISO string as an RFC 822 UTC date."""
    return format_datetime(parse_date(value), usegmt=True)


def validate_channel(channel):
    """Return a normalized channel dict or raise FeedError."""
    if not isinstance(channel, dict):
        raise FeedError("channel must be an object")
    out = {"title": _text_field(channel, "title"),
           "link": _https_field(channel, "link"),
           "description": _text_field(channel, "description")}
    language = channel.get("language")
    if language is not None:
        if not isinstance(language, str) or not re.match(r"^[a-z]{2}(-[A-Z]{2})?$", language.strip()):
            raise FeedError("language must look like 'en' or 'en-US'")
        out["language"] = language.strip()
    return out


def validate_item(item):
    """Return a normalized item dict (with parsed ``published_at``) or raise FeedError."""
    if not isinstance(item, dict):
        raise FeedError("item must be an object")
    if item.get("published", True) is not True:
        raise FeedError("item must be published")
    out = {"title": _text_field(item, "title"),
           "link": _https_field(item, "link"),
           "published_at": parse_date(item.get("published_at"))}
    description = _text_field(item, "description", required=False)
    if description is not None:
        out["description"] = description
    guid = _text_field(item, "guid", required=False)
    out["guid"] = guid or out["link"]
    categories = item.get("categories")
    if categories is not None:
        if isinstance(categories, str):
            categories = [categories]
        if not isinstance(categories, (list, tuple)) or not categories:
            raise FeedError("categories must be a non-empty list")
        cleaned = []
        for category in categories:
            if not isinstance(category, str) or not category.strip():
                raise FeedError("categories must be non-empty strings")
            _air_gap(category, "categories")
            cleaned.append(category.strip())
        out["categories"] = cleaned
    enclosure = item.get("enclosure")
    if enclosure is not None:
        if not isinstance(enclosure, dict):
            raise FeedError("enclosure must be an object")
        length = enclosure.get("length")
        if isinstance(length, bool) or not isinstance(length, int) or length < 0:
            raise FeedError("enclosure length must be a non-negative integer")
        out["enclosure"] = {"url": _https_field(enclosure, "url"),
                            "type": _text_field(enclosure, "type"),
                            "length": length}
    return out


def _add(parent, tag, text, **attrs):
    element = ET.SubElement(parent, tag, attrs)
    element.text = text
    return element


def build_feed(channel, items, *, max_items=20):
    """Render an RSS 2.0 XML string, newest items first, capped at ``max_items``."""
    if isinstance(max_items, bool) or not isinstance(max_items, int) or max_items < 1:
        raise FeedError("max_items must be a positive integer")
    if not isinstance(items, (list, tuple)):
        raise FeedError("items must be a list")
    channel = validate_channel(channel)
    normalized = sorted((validate_item(item) for item in items),
                        key=lambda i: i["published_at"], reverse=True)[:max_items]
    rss = ET.Element("rss", {"version": "2.0"})
    chan = ET.SubElement(rss, "channel")
    _add(chan, "title", channel["title"])
    _add(chan, "link", channel["link"])
    _add(chan, "description", channel["description"])
    if "language" in channel:
        _add(chan, "language", channel["language"])
    if normalized:
        _add(chan, "lastBuildDate", format_datetime(normalized[0]["published_at"], usegmt=True))
    for item in normalized:
        node = ET.SubElement(chan, "item")
        _add(node, "title", item["title"])
        _add(node, "link", item["link"])
        _add(node, "guid", item["guid"], isPermaLink="true" if item["guid"] == item["link"] else "false")
        _add(node, "pubDate", format_datetime(item["published_at"], usegmt=True))
        if "description" in item:
            _add(node, "description", item["description"])
        for category in item.get("categories", []):
            _add(node, "category", category)
        if "enclosure" in item:
            enc = item["enclosure"]
            _add(node, "enclosure", None, url=enc["url"], type=enc["type"], length=str(enc["length"]))
    return ET.tostring(rss, encoding="unicode", xml_declaration=True)


def parse_feed(xml_text):
    """Parse a built feed back to ``{channel, items}`` (round-trip check)."""
    if not isinstance(xml_text, str) or not xml_text.strip():
        raise FeedError("xml_text must be a non-empty string")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise FeedError(f"invalid XML: {exc}")
    if root.tag != "rss" or root.get("version") != "2.0":
        raise FeedError("root must be <rss version=\"2.0\">")
    channel_node = root.find("channel")
    if channel_node is None:
        raise FeedError("missing <channel>")

    def text_of(node, tag):
        element = node.find(tag)
        return element.text if element is not None else None

    items = []
    for node in channel_node.findall("item"):
        item = {"title": text_of(node, "title"), "link": text_of(node, "link"),
                "guid": text_of(node, "guid"), "pubDate": text_of(node, "pubDate")}
        if text_of(node, "description") is not None:
            item["description"] = text_of(node, "description")
        items.append(item)
    return {"channel": {"title": text_of(channel_node, "title"),
                        "link": text_of(channel_node, "link"),
                        "description": text_of(channel_node, "description")},
            "items": items}
